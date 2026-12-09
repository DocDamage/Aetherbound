"""Import the prepared Faymere scene into its local Unreal map."""

import os
import traceback

import unreal


MAP = "/Game/Aetherbound/World/Eldervale/Faymere/L_Faymere"
PAYLOAD = "/Game/FaymereRiverVillage"
GROUND_COVER = ["cimen", "sgyvB_tier", "xeoocabdw_tier", "S_Crownbeard"]


def run():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    worlds = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if assets.does_asset_exist(MAP) or assets.does_directory_exist(PAYLOAD):
        raise RuntimeError("Faymere already exists. Import into a fresh project content directory.")
    if not levels.new_level(MAP, False):
        raise RuntimeError(f"Could not create {MAP}")

    world = worlds.get_editor_world()
    level = unreal.EditorLevelUtils.get_levels(world)[0]
    source = unreal.InterchangeManager.create_source_data(os.environ["AB_FAYMERE_GLB"])
    params = unreal.ImportAssetParameters()
    params.set_editor_property("is_automated", True)
    params.set_editor_property("import_level", level)
    if not unreal.InterchangeManager.get_interchange_manager_scripted().import_scene(PAYLOAD, source, params):
        raise RuntimeError("Faymere scene import failed")

    count = unreal.WBLevelTools.compact_ground_cover(level, GROUND_COVER)
    if not assets.save_directory(PAYLOAD, True, True) or not levels.save_current_level():
        raise RuntimeError("Could not save the Faymere map and imported assets")
    unreal.log(f"AB_FAYMERE_IMPORT_OK {MAP}, {count} ground-cover instances")


try:
    run()
except Exception:
    unreal.log_error(traceback.format_exc())
finally:
    unreal.SystemLibrary.quit_editor()
