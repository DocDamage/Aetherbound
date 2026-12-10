"""Walk both castle ramps and exercise reciprocal gate travel in PIE."""

import json
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, capture, check_arrival, depart, get_player, require, wait, wait_until,
)
from commission_highcrest_castle import CASTLE, LOOP, RAMP_END, RAMP_SIDE, RAMP_START

NAV = unreal.WBLevelTools
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def walk(world, pc, pawn, point):
    extent = unreal.Vector(65, 65, 140)
    start = NAV.project_navigation_point(world, pawn.get_actor_location(), extent)
    goal = NAV.project_navigation_point(world, unreal.Vector(*point), extent)
    require(start is not None and goal is not None, f"No route surface at {point}")
    path = NAV.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial(), f"No complete route from {start} to {goal}")
    length = round(path.get_path_length(), 1)
    movement = pawn.get_editor_property("character_movement")
    capsule_half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    deadline = time.monotonic() + 37.0
    ramp_samples = []
    fall_origin = None
    max_fall = 0
    while True:
        location = pawn.get_actor_location()
        feet = round(location.z - capsule_half_height, 1)
        grounded = movement.is_moving_on_ground()
        require(time.monotonic() < deadline, f"Castle pawn stopped at {location} en route to {goal}")
        if grounded:
            if fall_origin is not None:
                max_fall = max(max_fall, fall_origin - feet)
                fall_origin = None
            if RAMP_START + 70 < location.x < RAMP_END - 70:
                ramp_samples.append((round(location.y), feet))
            if (location-goal).length2d() < 68 and abs(feet-point[2]) < 35:
                break
        elif fall_origin is None:
            fall_origin = feet
        yield
    pc.stop_movement()
    movement.stop_movement_immediately()
    require(max_fall < 34, f"Castle route dropped the player {max_fall:.1f} cm")
    return {"path_cm": length, "feet_z_cm": feet, "max_fall_cm": round(max_fall, 1)}, ramp_samples


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_HighcrestCastle"), 120,
                                           "Highcrest Castle did not start")
    require("UEDPIE_" in world.get_path_name(), "Expected a PIE world")
    start = yield from check_arrival(world, pawn, "DefaultArrival")
    weather, = actors(world, "ABEnvironmentController")
    clock = weather.get_world_clock()
    hour_before = clock.get_hour()
    if RENDERED:
        yield from wait(world, 1)
        yield from capture(world, pc, "HighcrestCastleGate.png")
    report = {"rendered": RENDERED, "start": start, "loop": []}
    for index, point in enumerate(LOOP):
        stats, samples = yield from walk(world, pc, pawn, point)
        if index in (2, 5):
            expected_y = RAMP_SIDE if index == 2 else -RAMP_SIDE
            target_rise = (45, 265)
            require(samples and all(abs(y-expected_y) < 220 for y, _ in samples) and
                    min(z for _, z in samples) < target_rise[0] + 35 and
                    max(z for _, z in samples) > target_rise[1] - 35,
                    "The castle circuit did not follow its two distinct walkable ramps")
            stats["grounded_ramp_samples"] = len(samples)
        if index == 3 and RENDERED:
            yield from wait(world, 1)
            yield from capture(world, pc, "HighcrestCastleRampart.png")
        report["loop"].append(stats)

    out = yield from depart(world, pc, pawn, "highcrest-castle.to-highcrest", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Highcrest"), 120,
                                           "The Castle gate did not reopen Highcrest")
    returned = yield from check_arrival(world, pawn, "Highcrest.FromCastle")
    back = yield from depart(world, pc, pawn, "highcrest.to-castle", "Gamepad_FaceButton_Left")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_HighcrestCastle"), 120,
                                           "The Highcrest gate did not reopen Castle")
    arrived = yield from check_arrival(world, pawn, "HighcrestCastle.FromHighcrest")
    weather, = actors(world, "ABEnvironmentController")
    require(weather.get_world_clock() == clock, "Crossing the capital gate replaced the world clock")
    elapsed = (clock.get_hour() - hour_before) % 24
    require(0.01 < elapsed < 2.0, "The shared time stopped or jumped during the castle loop")
    report["castle_to_highcrest"] = {**out, **returned}
    report["highcrest_to_castle"] = {**back, **arrived}
    report["elapsed_world_hours"] = round(elapsed, 5)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "HighcrestCastlePIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_CASTLE_PIE_OK {report}")


def main():
    require(LEVELS.load_level(CASTLE), "Could not load Highcrest Castle")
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
