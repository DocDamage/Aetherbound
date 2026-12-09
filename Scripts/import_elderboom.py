"""Run inside Unreal Editor with -ExecutePythonScript and AB_ELDERBOOM_GLB set."""
import os
import traceback
import unreal


ELDERBOOM = "/Game/Aetherbound/World/Eldervale/Elderboom"
DESTINATIONS = {
    "arrival": (f"{ELDERBOOM}/L_Elderboom", "/Game/ElderBoomHollow"),
    "town": (f"{ELDERBOOM}/L_ElderboomTownExterior", "/Game/ElderBoomHollowTown"),
}


def run():
    mode = os.environ.get("AB_ELDERBOOM_IMPORT", "arrival")
    map_path, asset_root = DESTINATIONS[mode]
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if assets.does_asset_exist(map_path) or assets.does_directory_exist(asset_root):
        raise RuntimeError("Import destination already exists. Use a fresh work area before importing again.")

    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.new_level(map_path, False):
        raise RuntimeError(f"Could not create {map_path}")

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    source = unreal.InterchangeManager.create_source_data(os.environ["AB_ELDERBOOM_GLB"])
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    parameters = unreal.ImportAssetParameters()
    parameters.set_editor_property("is_automated", True)
    level = unreal.EditorLevelUtils.get_levels(world)[0]
    parameters.set_editor_property("import_level", level)
    if not manager.import_scene(asset_root, source, parameters):
        raise RuntimeError("Interchange scene import failed")
    if mode == "town":
        count = unreal.WBLevelTools.compact_ground_cover(level, ["S_Grass_Clumps", "flower_", "SM_vmcobd0ja_VarC"])
        unreal.log(f"AB_ELDERBOOM_GROUND_COVER {count} instances")

    if not assets.save_directory(asset_root, True, True):
        raise RuntimeError("Could not save ElderBoom payload")
    if not levels.save_current_level():
        raise RuntimeError("Could not save ElderBoom level")
    unreal.log(f"AB_ELDERBOOM_IMPORT_OK {map_path}")


try:
    run()
except Exception:
    unreal.log_error(traceback.format_exc())
finally:
    unreal.SystemLibrary.quit_editor()
