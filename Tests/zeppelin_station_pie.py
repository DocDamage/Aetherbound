"""Walk the Zeppelin Station boarding gallery and verify both legs to Highcrest in PIE."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart,
                                get_player, require, wait, wait_until)
from commission_zeppelin_station import HIGHCREST, LANDMARKS

HIGHCREST_LEVEL = "L_Highcrest"
STATION_LEVEL = "L_ZeppelinStation"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def walk(world, pc, pawn, landmark):
    x, y, floor_z = LANDMARKS[landmark]
    target = unreal.Vector(x, y, floor_z)
    project = unreal.WBLevelTools.project_navigation_point
    extent = unreal.Vector(65, 65, 150)
    initial = pawn.get_actor_location()
    start, goal = project(world, initial, extent), project(world, target, extent)
    require(start is not None and goal is not None and abs(goal.z - floor_z) <= 50,
            f"{landmark} is outside the authored station deck")
    path = unreal.WBLevelTools.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial(), f"No complete PIE path to {landmark}")
    length = path.get_path_length()
    require(length > 250, f"The approach to {landmark} was shorter than expected")
    movement = pawn.get_editor_property("character_movement")
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    deadline = unreal.GameplayStatics.get_time_seconds(world) + 35
    previous = initial
    largest_fall = 0.0
    airborne_top = None
    while True:
        require(unreal.GameplayStatics.get_time_seconds(world) < deadline,
                f"Could not walk to {landmark}. Pawn at {previous}")
        current = pawn.get_actor_location()
        grounded = movement.is_moving_on_ground()
        if grounded:
            if airborne_top is not None:
                largest_fall = max(largest_fall, airborne_top - current.z)
            airborne_top = None
        elif airborne_top is None:
            airborne_top = previous.z
        if grounded and (current - goal).length2d() < 70 and abs(current.z - goal.z - 85) < 45:
            break
        previous = current
        yield
    pc.stop_movement()
    require(largest_fall < 65, f"Unexpected fall of {largest_fall:.1f} cm on the way to {landmark}")
    return {"path_cm": round(length, 1), "pawn_cm": [current.x, current.y, current.z],
            "largest_fall_cm": round(largest_fall, 1)}


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player(HIGHCREST_LEVEL), 120, "Highcrest did not start in PIE")
    require("UEDPIE_" in world.get_path_name(), "Station test must run in PIE")
    capital_controllers = actors(world, "ABEnvironmentController")
    shared_clock = capital_controllers[0].get_world_clock() if capital_controllers else None
    to_station = yield from depart(world, pc, pawn, "highcrest.to-zeppelin", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player(STATION_LEVEL), 130, "The station did not load")
    arrival = yield from check_arrival(world, pawn, "ZeppelinStation.FromHighcrest")
    station_controllers = actors(world, "ABEnvironmentController")
    require(len(station_controllers) == 1, "The station needs one environment controller")
    station_clock = station_controllers[0].get_world_clock()
    require(station_clock is not None and (shared_clock is None or station_clock == shared_clock),
            "The station did not keep Eldervale's clock")
    time_before = station_clock.get_day() * 24.0 + station_clock.get_hour()
    yield from wait(world, 1.1)
    framing = {"arrival": camera_framing(world, pawn, "arrival")}

    walks = {}
    for landmark in LANDMARKS:
        walks[landmark] = yield from walk(world, pc, pawn, landmark)
        yield from wait(world, 1.1)
        framing[landmark] = camera_framing(world, pawn, landmark)
        if RENDERED and landmark in ("ticket_hall", "observation"):
            yield from capture(world, pc, f"Zeppelin_{landmark}.png")

    high = walks["observation"]["pawn_cm"][2] - walks["ticket_hall"]["pawn_cm"][2]
    require(780 < high < 875, f"Expected about 830 cm of ascent to the native observation deck, got {high:.1f} cm")
    clock_advanced = station_clock.get_day() * 24.0 + station_clock.get_hour() - time_before
    require(clock_advanced > 0.01, "Eldervale's clock stopped during station exploration")
    to_highcrest = yield from depart(world, pc, pawn, "zeppelin.to-highcrest", "Gamepad_FaceButton_Left")
    world, pc, pawn = yield from wait_until(lambda: get_player(HIGHCREST_LEVEL), 120, "Highcrest did not reload")
    returned = yield from check_arrival(world, pawn, "Highcrest.FromZeppelin")
    report = {"outbound": to_station, "station_arrival": arrival, "walking_legs": walks,
              "deck_rise_cm": round(high, 1), "time_hours": round(clock_advanced, 5),
              "framing": framing, "return": to_highcrest, "highcrest_arrival": returned, "rendered": RENDERED}
    (OUTPUT / "ZeppelinPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ZEPPELIN_PIE_OK {report}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(HIGHCREST), "Could not load Highcrest")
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
