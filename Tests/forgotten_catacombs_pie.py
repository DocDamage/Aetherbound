"""Play the Forgotten Catacombs from Crownfall and return via the shortcut."""

import json
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, OVERWORLD_LEVEL, actors, capture, check_arrival, depart, get_player,
    require, tap, wait, wait_until,
)
from commission_forgotten_catacombs import (
    CROWNFALL, CRYPT_DEPTH, LADDER_FOOT, LADDER_TOP, MEMORIAL, PASSAGE_TURN, RAMP_FOOT,
)

NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(65, 65, 125)
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def floor_path(world, pawn, target):
    nav_start = NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT)
    nav_target = NAV.project_navigation_point(world, unreal.Vector(*target), EXTENT)
    require(nav_start is not None and nav_target is not None and abs(nav_target.z - target[2]) < 35,
            f"No navigation at the authored floor near {target}")
    path = NAV.find_navigation_path(pawn, nav_start, nav_target)
    require(path and path.is_valid() and not path.is_partial(), f"Disconnected route to {target}")
    return nav_target, path.get_path_length()


def walk(world, pc, pawn, target, *, ramp=False):
    goal, distance = floor_path(world, pawn, target)
    movement = pawn.get_editor_property("character_movement")
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    deadline = time.monotonic() + 35.0
    grounded_bands = set()
    fall_top = None
    max_drop = 0
    while True:
        pos = pawn.get_actor_location()
        feet_z = pos.z - half_height
        require(time.monotonic() < deadline, f"Player could not walk from {pos} to {goal}")
        if movement.is_moving_on_ground():
            if fall_top is not None:
                max_drop = max(max_drop, fall_top - feet_z)
                fall_top = None
            if ramp and 560 < pos.x < 1740:
                grounded_bands.add(int(6 * abs(feet_z) / CRYPT_DEPTH))
            if (pos - goal).length2d() < 66 and abs(feet_z - goal.z) < 35:
                break
        elif fall_top is None:
            fall_top = feet_z
        yield
    pc.stop_movement()
    movement.stop_movement_immediately()
    require(max_drop < 45, f"Unexpected fall of {max_drop:.1f} cm on the way to {target}")
    if ramp:
        require({1, 2, 3, 4}.issubset(grounded_bands), "The player skipped the grounded slope")
    return {"path_cm": round(distance, 1), "feet_z_cm": round(feet_z, 1),
            "max_fall_cm": round(max_drop, 1), "grounded_bands": sorted(grounded_bands)}


def ladder_trip(world, pc, pawn, key, *, up):
    started_at = pawn.get_actor_location().z
    yield from tap(world, pc, key)
    require(pawn.is_on_ladder(), f"{key} did not mount the Catacombs ladder at {pawn.get_actor_location()}")
    key = "W" if up else "S"
    require(NAV.send_pie_key(pc, key, True), f"Could not hold {key}")
    yield from wait_until(lambda: not pawn.is_on_ladder(), 10, f"{key} did not complete the climb")
    require(NAV.send_pie_key(pc, key, False), f"Could not release {key}")
    yield from wait(world, 0.2)
    height = pawn.get_actor_location().z - started_at
    require(pawn.get_editor_property("character_movement").is_moving_on_ground() and
            abs(height - (CRYPT_DEPTH if up else -CRYPT_DEPTH)) < 12,
            f"The ladder did not land safely: rise {height:.1f} cm")
    return round(height, 1)


def shot(world, pc, filename):
    if RENDERED:
        yield from wait(world, .75)
        yield from capture(world, pc, filename)
        require((OUTPUT / filename).is_file(), f"Unreal did not capture {filename}")


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Crownfall"), 180, "Crownfall did not start")
    require("UEDPIE_" in world.get_path_name(), "Expected a PIE world")
    yield from check_arrival(world, pawn, "DefaultArrival")
    cathedral_weather, = actors(world, "ABEnvironmentController")
    clock = cathedral_weather.get_world_clock()
    approach = yield from depart(world, pc, pawn, "crownfall.to-catacombs", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_ForgottenCatacombs"), 120,
                                           "Crownfall's west aisle exit did not open the Catacombs")
    arrival = yield from check_arrival(world, pawn, "Catacombs.FromCrownfall")
    crypt_weather, = actors(world, "ABEnvironmentController")
    require(crypt_weather.get_world_clock() == clock, "The Catacombs replaced the regional clock")
    require(crypt_weather.get_editor_property("sun") is None and crypt_weather.get_rain_amount() == 0,
            "Exterior lighting or rain reached the Catacombs")
    crypt_hour = clock.get_hour()
    yield from shot(world, pc, "CatacombsEntrance.png")
    slope = yield from walk(world, pc, pawn, RAMP_FOOT, ramp=True)
    memorial = yield from walk(world, pc, pawn, MEMORIAL)
    yield from shot(world, pc, "CatacombsMemorial.png")
    turn = yield from walk(world, pc, pawn, PASSAGE_TURN)
    service = yield from walk(world, pc, pawn, LADDER_FOOT)
    ladder, = actors(world, "ABTraversalLadder")
    require(ladder.get_editor_property("rise") == CRYPT_DEPTH, "The shortcut has the wrong vertical span")
    _, long_way_cm = floor_path(world, pawn, LADDER_TOP)
    require(long_way_cm > 6000, f"The stair route is unexpectedly short at {long_way_cm:.0f} cm")
    yield from shot(world, pc, "CatacombsShortcut.png")

    up = yield from ladder_trip(world, pc, pawn, "Gamepad_FaceButton_Left", up=True)
    down = yield from ladder_trip(world, pc, pawn, "E", up=False)
    second_up = yield from ladder_trip(world, pc, pawn, "E", up=True)
    hours_underneath = clock.get_hour() - crypt_hour
    require(hours_underneath > 0.01, "The regional clock stopped underground")
    exit_walk = yield from depart(world, pc, pawn, "catacombs.to-crownfall", "Gamepad_FaceButton_Left")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Crownfall"), 130,
                                           "The return door did not open Crownfall")
    return_arrival = yield from check_arrival(world, pawn, "Crownfall.FromCatacombs")
    cathedral_weather, = actors(world, "ABEnvironmentController")
    require(cathedral_weather.get_world_clock() == clock, "Returning to Crownfall replaced the clock")
    yield from shot(world, pc, "CrownfallCatacombsReturn.png")

    old_exit = yield from depart(world, pc, pawn, "crownfall.to-overworld", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player(OVERWORLD_LEVEL), 120,
                                           "Crownfall's original overworld exit did not open")
    overworld = yield from check_arrival(world, pawn, "Overworld.FromCrownfall")
    report = {
        "rendered": RENDERED, "entry": {**approach, **arrival}, "slope": slope, "memorial": memorial,
        "service_turn": turn, "service_walk": service, "walking_detour_cm": round(long_way_cm, 1),
        "simulation_hours_in_catacombs": round(hours_underneath, 4),
        "ladder_rises_cm": [up, down, second_up], "cathedral_return": {**exit_walk, **return_arrival},
        "original_overworld_exit": {**old_exit, **overworld},
    }
    (OUTPUT / "CatacombsPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_CATACOMBS_PIE_OK {report}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(CROWNFALL), "Could not load Crownfall")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play()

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
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
