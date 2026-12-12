"""Repair authored walkway boundaries in the hometown and Cloudhaven."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_coastal_hometown import HOMETOWN, LEVELS, path_length, place_hometown_sky, protect_coastal_walkways
from commission_campaign_finale import SKYREACH, cloudhaven_parapets, ruins
from regional_trailheads import ACTORS, wait_for_navigation, world_for


def verify(world):
    checks = 0
    for sign in (-1, 1):
        for x in range(870, 2800, 75):
            for y in (336, 410, 492, 554, 578):
                hit = trace(world, (x, sign*y, 115), (x, sign*y, -11))
                if not hit:
                    raise RuntimeError(f"Missing road shoulder at {x}, {sign*y}")
                checks += 1
        for x in range(-1470, 2750, 115):
            if not trace(world, (x, sign*2560, 65), (x, sign*2750, 65)):
                raise RuntimeError(f"Open bluff boundary at {x}, {sign*2660}")
            checks += 1
        for y in range(690, 2550, 115):
            for inner, outer in ((-1490, -1640), (2770, 2940)):
                if not trace(world, (inner, sign*y, 65), (outer, sign*y, 65)):
                    raise RuntimeError(f"Open bluff end near {outer}, {sign*y}")
                checks += 1
    return checks


def trace(world, start, end):
    return unreal.SystemLibrary.line_trace_single(world, unreal.Vector(*start), unreal.Vector(*end),
        unreal.TraceTypeQuery.ECC_VISIBILITY, False, [], unreal.DrawDebugTrace.NONE, True)


def repair_hometown():
    world = world_for(HOMETOWN)
    yield
    protect_coastal_walkways()
    place_hometown_sky()
    checks = verify(world)
    yield from wait_for_navigation(world)
    actors = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    arrival = actors["Hometown Arrival"].get_actor_location()
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(actors["Hometown Navigation"], arrival)
    if not tiles or not projected:
        raise RuntimeError("Missing Recast tiles at the hometown arrival")
    routes = [path_length(world, arrival, unreal.Vector(*target)) for target in
              ((440, 0, 90), (-1920, 281, -5), (2260, 0, 94))]
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the repaired hometown")
    unreal.log(f"AB_HOMETOWN_WALKWAYS_OK collision_checks={checks} tiles={tiles} paths_cm={routes}")


def repair_cloudhaven():
    world = world_for(SKYREACH)
    yield
    cloudhaven_parapets(ruins.trim())
    bridges = ("Rising Gondola Ramp", "Belfry Windbridge", "Windward Spire Bridge", "Watch Stair Landing")
    actors = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    for name in bridges:
        for side in (-1, 1):
            actor = actors[f"{name} Parapet {side}"]
            position, scale = actor.get_actor_location(), actor.get_actor_scale3d()
            # The original rail is 66 cm high. Set a repeatable height without touching the ramp floor.
            position.z += (1.38 - scale.z)*50 - (7 if scale.z < 1 else 0)
            scale.z = 1.38
            actor.set_actor_location(position, False, True)
            actor.set_actor_scale3d(scale)
    checks = [((-3710, 0, 70), (-3880, 0, 70)), ((660, -392, 480), (660, -560, 480)),
              ((3380, 125, 485), (3560, 125, 485)), ((-1120, 1840, 280), (-1120, 1990, 280))]
    if not all(trace(world, *points) for points in checks):
        raise RuntimeError("A Cloudhaven terrace still has an open perimeter")
    routes = (
        ((-3080, 0, 0), (-3500, 0, 0)), ((-3080, 0, 0), (748, 125, 416)),
        ((748, 125, 416), (2570, 125, 416)), ((2570, 125, 416), (3290, 125, 416)),
        ((-3080, 0, 0), (-1120, 1510, 208)),
    )
    yield from ruins.rebuild(world, "L_Cloudhaven Navigation", (-100, 625, 145), (7970, 2960, 1400), routes)
    unreal.log("AB_CLOUDHAVEN_WALKWAYS_OK")


def repair():
    options = unreal.SystemLibrary.get_command_line().casefold().split()
    if "-abcloudhavenonly" not in options:
        yield from repair_hometown()
    if "-abhometownonly" not in options:
        yield from repair_cloudhaven()


if __name__ == "__main__":
    operation = repair()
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
