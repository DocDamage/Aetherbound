"""Import the staged soundtrack and sound effects as SoundWave assets in Unreal."""

import json
import os
from pathlib import Path

import unreal


ROOT = "/Game/Aetherbound/Marketplace/Audio"
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def asset_location(record):
    file = Path(record["file"])
    return f"{ROOT}/{file.parent.as_posix()}", file.stem


def task_for(staging, record, folder):
    task = unreal.AssetImportTask()
    for prop, value in (
        ("filename", str(staging / record["file"])), ("destination_path", folder),
        ("automated", True), ("save", False), ("replace_existing", False),
    ):
        task.set_editor_property(prop, value)
    return task


def import_batch(staging, records, results):
    pending = {}
    for record in records:
        folder, stem = asset_location(record)
        package = f"{folder}/{stem}"
        if not ASSETS.does_asset_exist(package):
            pending[package] = task_for(staging, record, folder)
    if pending:
        TOOLS.import_asset_tasks(list(pending.values()))
    for record in records:
        folder, stem = asset_location(record)
        package = f"{folder}/{stem}"
        wave = ASSETS.load_asset(package)
        if not isinstance(wave, unreal.SoundWave):
            raise RuntimeError(f"No SoundWave imported for {record['file']}")
        duration = wave.get_editor_property("duration")
        if duration <= 0.0:
            raise RuntimeError(f"SoundWave has no audio for {record['file']}")
        if record["kind"] == "music":
            wave.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.PRIME_ON_LOAD)
        if not ASSETS.save_loaded_asset(wave, True):
            raise RuntimeError(f"Could not save {package}")
        results[record["file"]] = {"asset": wave.get_path_name(), "duration": duration, "source": record["source"]}


def main():
    staging = Path(os.environ["AB_AUDIO_INTAKE"]).resolve()
    records = json.loads((staging / "AudioSources.json").read_text(encoding="utf-8"))
    report = staging / "AudioImport.json"
    results = {}
    for offset in range(0, len(records), 16):
        import_batch(staging, records[offset:offset + 16], results)
        report.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        unreal.log(f"AB_AUDIO_IMPORT_PROGRESS {len(results)} / {len(records)}")
        unreal.SystemLibrary.collect_garbage()
    unreal.log(f"AB_AUDIO_IMPORT_OK {len(results)}")


if __name__ == "__main__":
    try:
        main()
    finally:
        unreal.SystemLibrary.quit_editor()
