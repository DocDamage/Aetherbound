"""Run inside Unreal Editor with -ExecutePythonScript and AB_ELDERBOOM_GLB set."""
import os
import traceback
import unreal


MAP_PATH = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
ASSET_ROOT = "/Game/ElderBoomHollow"


def run():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if assets.does_asset_exist(MAP_PATH) or assets.does_directory_exist(ASSET_ROOT):
        raise RuntimeError("Import destination already exists. Use a fresh work area before importing again.")

    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.new_level(MAP_PATH, False):
        raise RuntimeError(f"Could not create {MAP_PATH}")

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    source = unreal.InterchangeManager.create_source_data(os.environ["AB_ELDERBOOM_GLB"])
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    parameters = unreal.ImportAssetParameters()
    parameters.set_editor_property("is_automated", True)
    parameters.set_editor_property("import_level", unreal.EditorLevelUtils.get_levels(world)[0])
    if not manager.import_scene(ASSET_ROOT, source, parameters):
        raise RuntimeError("Interchange scene import failed")

    if not assets.save_directory(ASSET_ROOT, True, True):
        raise RuntimeError("Could not save ElderBoom payload")
    if not levels.save_current_level():
        raise RuntimeError("Could not save ElderBoom level")
    unreal.log(f"AB_ELDERBOOM_IMPORT_OK {MAP_PATH}")


try:
    run()
except Exception:
    unreal.log_error(traceback.format_exc())
finally:
    unreal.SystemLibrary.quit_editor()
