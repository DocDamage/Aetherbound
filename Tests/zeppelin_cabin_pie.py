"""Verify boarding, chart and bow access, and the return to Zeppelin Station in PIE."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart,
                                get_player, require, wait, wait_until)
from commission_zeppelin_cabin import CHART_APPROACH, OBSERVATION, STATION

RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def approach(world, pc, pawn, destination, landmark):
    nav = unreal.WBLevelTools.project_navigation_point
    extent = unreal.Vector(65, 65, 170)
    start = nav(world, pawn.get_actor_location(), extent)
    goal = nav(world, unreal.Vector(*destination), extent)
    require(start is not None and goal is not None and (goal - unreal.Vector(*destination)).length2d() < 48,
            f"{landmark} did not project near its authored cabin floor")
    path = unreal.WBLevelTools.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial() and path.get_path_length() > 70,
            f"No complete walk to {landmark}")

    movement = pawn.get_editor_property("character_movement")
    capsule = pawn.get_editor_property("capsule_component")
    half_height = capsule.get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    yield from wait_until(lambda: (pawn.get_actor_location() - goal).length2d() < 64
                          and abs(pawn.get_actor_location().z - goal.z - half_height) < 35
                          and movement.is_moving_on_ground(), 22, f"Could not walk to {landmark}")
    pc.stop_movement()
    yield from wait(world, 1)
    at = pawn.get_actor_location()
    return {"path_cm": round(path.get_path_length(), 1), "pawn_cm": [at.x, at.y, at.z],
            "framing": camera_framing(world, pawn, landmark, height_range=(27, 71))}


def world_clock(world):
    weather = actors(world, "ABEnvironmentController")
    require(len(weather) == 1 and weather[0].get_world_clock() is not None,
            "Each moored-zeppelin location needs the regional clock")
    return weather[0].get_world_clock()


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_ZeppelinStation"), 120,
                                             "Zeppelin Station did not start in PIE")
    require("UEDPIE_" in world.get_path_name(), "Cabin test must run in PIE")
    clock = world_clock(world)
    outbound = yield from depart(world, pc, pawn, "zeppelin.to-cabin", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_ZeppelinCabin"), 120, "Cabin did not load")
    arrived = yield from check_arrival(world, pawn, "ZeppelinCabin.FromStation")
    require(world_clock(world) == clock, "The cabin changed the Eldervale clock")
    time_before = clock.get_day() * 24 + clock.get_hour()
    yield from wait(world, 1)
    arrival_framing = camera_framing(world, pawn, "cabin arrival", height_range=(27, 71))

    chart = yield from approach(world, pc, pawn, CHART_APPROACH, "chart table")
    if RENDERED:
        yield from capture(world, pc, "ZeppelinCabinChart.png")
    bow = yield from approach(world, pc, pawn, OBSERVATION, "forward observation")
    if RENDERED:
        yield from capture(world, pc, "ZeppelinCabinObservation.png")
    hours = clock.get_day() * 24 + clock.get_hour() - time_before
    require(hours > 0.01, "Eldervale's clock stopped while exploring the cabin")

    inbound = yield from depart(world, pc, pawn, "zeppelin-cabin.to-station", "Gamepad_FaceButton_Left")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_ZeppelinStation"), 120,
                                             "Station did not reload after disembarking")
    returned = yield from check_arrival(world, pawn, "ZeppelinStation.FromCabin")
    require(world_clock(world) == clock, "The station clock changed on the way back")
    result = {"outbound": outbound, "cabin_arrival": arrived, "arrival_framing": arrival_framing,
              "chart": chart, "observation": bow, "advanced_hours": round(hours, 4),
              "inbound": inbound, "station_arrival": returned, "rendered": RENDERED}
    (OUTPUT / "ZeppelinCabinPIE.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ZEPPELIN_CABIN_PIE_OK {result}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(STATION), "Could not open Zeppelin Station")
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
