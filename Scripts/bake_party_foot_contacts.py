"""Bake paired foot contacts onto the playable warrior walk and run loops."""

import json
import math
from pathlib import Path
import shutil

import unreal


ROSTER = {
    "DragonMaster": "dragon-master",
    "ArmedTurtle": "armed-turtle",
    "GalanMonster": "galan-monster",
    "Panda": "panda",
    "GodBeing": "god-being",
}


def main():
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport"
    output.mkdir(parents=True, exist_ok=True)
    project = Path(unreal.Paths.project_content_dir())
    backup = output / "FootContactOriginals"
    backup.mkdir(exist_ok=True)
    report = {}
    for warrior, stem in ROSTER.items():
        for motion in ("Walk", "Run"):
            name = f"{stem}-locomotion{motion}"
            relative = f"Aetherbound/Characters/FuriousFive/{warrior}/{name}"
            clip = unreal.EditorAssetLibrary.load_asset(f"/Game/{relative}")
            if not isinstance(clip, unreal.AnimSequence):
                raise RuntimeError(f"Missing playable locomotion clip {relative}")
            original = backup / f"{name}.uasset"
            if not original.exists():
                shutil.copy2(project / f"{relative}.uasset", original)
            left, right = unreal.WBLevelTools.bake_foot_contacts(clip, True, 9.0, 145.0)
            frames = math.ceil(clip.get_play_length() * 60) + 1
            if not (2 <= left < frames-1 and 2 <= right < frames-1):
                raise RuntimeError(f"{name} did not produce two changing contact tracks: {left}, {right}, {frames}")
            if not unreal.EditorAssetLibrary.save_loaded_asset(clip):
                raise RuntimeError(f"Could not save foot contact curves on {name}")
            report[name] = {"asset": clip.get_path_name(), "samples": frames, "left_contact": left, "right_contact": right}
            unreal.log(f"AB_FOOT_CONTACTS_SAVED {name} left={left} right={right} frames={frames}")
    (output / "PartyFootContactCurves.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log("AB_FOOT_CONTACTS_OK")


if __name__ == "__main__":
    try:
        main()
    finally:
        unreal.SystemLibrary.quit_editor()
