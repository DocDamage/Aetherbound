"""Place the five-warrior reunion in the coastal hometown."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import ACTORS, LEVELS, place, world_for


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
GATHERING_LABEL = "Watch Bell Gathering"


def commission(place_additional_actors=None):
    world = world_for(HOMETOWN)
    yield
    kind = unreal.load_class(None, "/Script/Aetherbound.ABOpeningGathering")
    if not kind:
        raise RuntimeError("The native opening-gathering class is missing. Build the editor target first.")
    scene = place(kind, GATHERING_LABEL, unreal.Vector(0, 0, 0), unreal.Rotator())
    if not scene.configure_cast():
        raise RuntimeError("The opening scene needs all five rigs and their stance clips.")

    starts = [
        start for start in ACTORS.get_all_level_actors()
        if isinstance(start, unreal.PlayerStart)
        and str(start.get_editor_property("player_start_tag")) == "DefaultArrival"
    ]
    if len(starts) != 1:
        raise RuntimeError("The hometown must have one DefaultArrival.")
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 175)
    marks = scene.get_components_by_class(unreal.SkeletalMeshComponent)
    prompt = scene.get_editor_property("interaction_bounds").get_world_location()
    start = nav.project_navigation_point(world, starts[0].get_actor_location(), extent)
    goal = nav.project_navigation_point(world, prompt, extent)
    if start is None or goal is None:
        raise RuntimeError("The player start or the fountain approach is off the navmesh.")
    path = nav.find_navigation_path(world, start, goal)
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError("The player start cannot reach the gathering.")
    if len(marks) != 5:
        raise RuntimeError("Set the reunion for all five warriors.")
    for mark in marks:
        feet = mark.get_world_location()
        floor = nav.project_navigation_point(world, feet, extent)
        if floor is None or (floor - feet).length2d() > 35 or abs(floor.z - feet.z) > 20:
            raise RuntimeError(f"{mark.get_name()} is too far from the authored square floor.")
    if place_additional_actors:
        place_additional_actors(world)
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the coastal hometown gathering.")
    unreal.log(f"AB_OPENING_GATHERING_COMMISSIONED cast={len(marks)} approach_cm={path.get_path_length():.1f}")


def main(place_additional_actors=None):
    operation = commission(place_additional_actors)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration:
            pass
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
