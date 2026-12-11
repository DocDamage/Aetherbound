"""Export the installed Free Ladder Animation Set takes for the Furious Five rigs."""

import os
from pathlib import Path
import traceback

import unreal


SOURCE = "/Game/FreeLadderAnimationSet/Animations"


def export():
    output = Path(os.environ["AB_LADDER_FBX"])
    output.mkdir(parents=True, exist_ok=True)
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([SOURCE])
    options = unreal.FbxExportOption()
    options.set_editor_property("ascii", False)
    options.set_editor_property("export_preview_mesh", False)
    assets = [row.get_asset() for row in registry.get_assets_by_path(SOURCE)]
    takes = [asset for asset in assets if isinstance(asset, unreal.AnimSequence)]
    if not takes:
        raise RuntimeError(f"No ladder sequences installed under {SOURCE}")
    for clip in takes:
        task = unreal.AssetExportTask()
        task.set_editor_property("object", clip)
        task.set_editor_property("filename", str(output / f"{clip.get_name()}.fbx"))
        task.set_editor_property("exporter", unreal.AnimSequenceExporterFBX())
        task.set_editor_property("options", options)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_identical", True)
        if not unreal.Exporter.run_asset_export_task(task):
            raise RuntimeError(f"Could not export {clip.get_path_name()}")
    unreal.log(f"AB_LADDER_FBX_OK {len(takes)} takes")


if __name__ == "__main__":
    try:
        export()
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.SystemLibrary.quit_editor()
