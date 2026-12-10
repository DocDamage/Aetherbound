"""Stage the first party encounter on the coastal hometown's working pier."""

import sys
from pathlib import Path
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import LEVELS, place, world_for

HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
ENCOUNTER_ID = "hometown.tide-wisp"


def prop(label, package, foot, height):
    actor = place(unreal.StaticMeshActor, label, foot, unreal.Rotator(yaw=110))
    mesh = actor.static_mesh_component
    asset = unreal.load_asset(package)
    if asset is None:
        raise RuntimeError(f"Missing pier encounter asset {package}")
    mesh.set_static_mesh(asset)
    mesh.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(mesh, False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(mesh)
    scale = height / (2 * extent.z)
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    origin, extent, _ = unreal.SystemLibrary.get_component_bounds(mesh)
    actor.set_actor_location(actor.get_actor_location() + foot - origin + unreal.Vector(0, 0, extent.z), False, True)


def place_encounter(world):
    floor = unreal.WBLevelTools.project_navigation_point(
        world, unreal.Vector(-1870, 281, -96), unreal.Vector(65, 65, 165))
    if floor is None or abs(floor.z + 96) > 45:
        raise RuntimeError("The working pier encounter does not project onto its deck")
    cls = unreal.load_class(None, "/Script/Aetherbound.ABPartyBattleEncounter")
    encounter = place(cls, "Tideglass Sentinel Encounter", floor + unreal.Vector(0, 0, 88), unreal.Rotator())
    encounter.set_editor_property("encounter_id", ENCOUNTER_ID)
    encounter.set_editor_property("use_battle_camera", True)
    camera = encounter.get_editor_property("battle_camera")
    camera_offset = unreal.Vector(495, -510, 260)
    focus_offset = unreal.Vector(-135, 35, -5)
    camera.set_relative_location(camera_offset, False, True)
    camera.set_relative_rotation(unreal.MathLibrary.find_look_at_rotation(camera_offset, focus_offset), False, True)
    camera.set_field_of_view(53)
    prop("Tideglass Sentinel Effigy", "/Game/Crownfall/Assets/KnightSet/SM_S_KnightPosed",
         floor + unreal.Vector(-215, 12, -4), 203)
    prop("Tideglass Sentinel Pier Shard", "/Game/Fantasy_Crystal_Cave/Meshes/Crystals/SM_crystal_02",
         floor + unreal.Vector(-227, 96, -4), 76)
    unreal.log(f"AB_COASTAL_PARTY_ENCOUNTER_OK {encounter.get_actor_location()}")


def main():
    world = world_for(HOMETOWN)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        unreal.unregister_slate_post_tick_callback(handle)
        try:
            place_encounter(world)
            if not LEVELS.save_current_level():
                raise RuntimeError("Could not save the coastal party encounter")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
