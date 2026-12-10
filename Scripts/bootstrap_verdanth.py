"""Create Verdanth’s map packages before authoring its reciprocal travel links."""

import os

import unreal


VERDANTH = "/Game/Aetherbound/World/Verdanth"
MAPS = tuple(f"{VERDANTH}/{name}/L_{name}" for name in (
    "CanopyRoad", "Rainmarket", "VinewaterBasin", "RootTemple", "EstuaryWatch",
))


def main():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    related = tuple(filter(None, os.environ.get("AB_VERDANTH_BOOTSTRAP_RELATED", "").split(";")))
    try:
        for path in MAPS+related:
            if not assets.does_asset_exist(path):
                if not levels.new_level(path, False) or not levels.save_current_level():
                    raise RuntimeError(f"Could not create {path}")
            unreal.log(f"AB_VERDANTH_BOOTSTRAP_MAP {path}")
        unreal.log("AB_VERDANTH_BOOTSTRAP_OK")
    finally:
        unreal.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
