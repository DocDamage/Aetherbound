"""Play the River Dispatch, then restart at the saved Terrace Waystation."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, actors, capture, check_arrival, depart, get_player, require, tap, wait, wait_until
from commission_eldervale_waystations import STATIONS

SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RELOAD = os.environ.get("AB_WAYSTATION_RELOAD_ONLY") == "1"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
COURIER_PAGE = "eldervale.river-dispatch"
WEST = "Gamepad_FaceButton_Left"
NORTH = "Gamepad_FaceButton_Top"
VIEW = "Gamepad_Special_Left"


def environment(world):
    return next(iter(actors(world, "ABEnvironmentController")), None)


def hours(clock):
    return clock.get_day() * 24 + clock.get_hour()


def approach(player, target, can_interact):
    world, pc, pawn = player
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 175)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    goal = nav.project_navigation_point(world, target.get_actor_location(), extent)
    require(start is not None and goal is not None, f"No walkable approach to {target}")
    route = nav.find_navigation_path(pawn, start, goal)
    require(route and route.is_valid() and not route.is_partial(), f"No connected path to {target}")
    if can_interact() != target:
        unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
        yield from wait_until(lambda: can_interact() == target, 55, f"The player could not reach {target}")
        pc.stop_movement()
        pawn.get_editor_property("character_movement").stop_movement_immediately()
    return round(route.get_path_length(), 1)


def reach_station(player, station):
    pc = player[1]
    target, = [actor for actor in actors(player[0], "ABWaystation")
               if str(actor.get_editor_property("station_id")) == station.id]
    distance = yield from approach(player, target, pc.find_waystation)
    unreal.log(f"AB_WAYSTATION_WALK {station.id} {distance} cm")
    return distance


def check_in(player, station, key, progress, *, opens_journal):
    world, pc, _ = player
    distance = yield from reach_station(player, station)
    yield from tap(world, pc, key)
    require(str(pc.get_checkpoint_arrival()) == station.arrival, f"Check-in did not save {station.arrival}")
    require(pc.get_courier_progress() == progress, f"Incorrect dispatch stage after {station.name}")
    require(pc.is_journal_open() == opens_journal, f"Dispatch page opened at the wrong time in {station.name}")
    if opens_journal:
        require(str(pc.get_journal_selection()) == COURIER_PAGE, "Check-in did not open the dispatch page")
        if RENDERED:
            yield from capture(world, pc, f"RiverDispatch-{station.id}.png")
        yield from tap(world, pc, VIEW)
        require(not pc.is_journal_open(), "View did not close the dispatch page")
    return {"station": station.id, "arrival": station.arrival, "path_cm": distance, "progress": str(progress)}


def rest(player, station, clock, key, hour, expected_progress):
    world, pc, _ = player
    yield from reach_station(player, station)
    clock.set_hour(hour)
    target_day = clock.get_day() + 1
    yield from tap(world, pc, key)
    require(clock.get_day() == target_day and 6.0 <= clock.get_hour() < 6.05, "Rest did not advance to the next dawn")
    require(str(pc.get_checkpoint_arrival()) == station.arrival, "Rest did not record the waystation")
    require(pc.get_courier_progress() == expected_progress and not pc.is_journal_open(),
            "Rest should preserve the dispatch stage")
    return {"station": station.id, "day": clock.get_day(), "hour": clock.get_hour(), "input": key}


def cross(player, exit_id, map_name, tag, key, expected, clock):
    before = hours(clock)
    walk = yield from depart(*player, exit_id, key)
    new = yield from wait_until(lambda: get_player(map_name), 150, f"{exit_id} did not open {map_name}")
    arrival = yield from check_arrival(new[0], new[2], tag)
    env = yield from wait_until(lambda: environment(new[0]), 18, "No regional environment")
    require(env.get_world_clock() == clock and hours(clock) >= before, f"{exit_id} reset the session clock")
    require(new[1].get_courier_progress() == expected, f"{exit_id} did not preserve the dispatch")
    unreal.log(f"AB_WAYSTATION_TRAVEL {exit_id} -> {tag}")
    return new, {"exit": exit_id, **walk, **arrival}


def reload_save():
    expected = json.loads((OUTPUT / "EldervaleWaystationPIE.json").read_text(encoding="utf-8"))
    player = yield from wait_until(lambda: get_player("L_Highcrest"), 130, "Elderboom did not resume the Terrace checkpoint")
    arrival = yield from check_arrival(player[0], player[2], STATIONS[-1].arrival)
    world, pc, _ = player
    env = yield from wait_until(lambda: environment(world), 18, "No environment after resume")
    restored = hours(env.get_world_clock())
    require(abs(restored - expected["saved_hours"]) < 0.08, f"World time restored to the wrong hour {restored}")
    require(str(env.get_weather()) == expected["saved_weather"], "The regional forecast changed on reload")
    require(pc.get_courier_progress() == unreal.ABCourierProgress.DELIVERED, "The dispatch was lost after restart")
    require(str(pc.get_checkpoint_arrival()) == STATIONS[-1].arrival, "The saved checkpoint changed after resuming")
    yield from tap(world, pc, "J")
    require(pc.is_journal_open(), "J did not open the saved journal")
    for _ in range(pc.get_eldervale_trail_total()):
        yield from tap(world, pc, "PageDown")
    require(str(pc.get_journal_selection()) == COURIER_PAGE, "The completed dispatch was missing from the journal")
    if RENDERED:
        yield from capture(world, pc, "RiverDispatchComplete.png")
        require((OUTPUT / "RiverDispatchComplete.png").exists(), "The journal preview was not captured")
    yield from tap(world, pc, VIEW)
    _, coach = yield from cross(player, "highcrest.coach-to-elderboom", "L_Elderboom", STATIONS[0].arrival,
                                WEST, unreal.ABCourierProgress.DELIVERED, env.get_world_clock())
    report = {"checkpoint": arrival, "restored_hours": restored, "restored_forecast": expected["saved_weather"],
              "coach_after_reload": coach}
    (OUTPUT / "EldervaleWaystationReload.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_ELDERVALE_WAYSTATION_RELOAD_OK")


def play():
    player = yield from wait_until(lambda: get_player("L_Elderboom"), 150, "Elderboom did not start")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    world, pc, _ = player
    states = unreal.ABCourierProgress
    env = yield from wait_until(lambda: environment(world), 18, "No startup environment")
    clock = env.get_world_clock()
    require(clock.get_day() == 0 and 9.5 <= clock.get_hour() < 9.8, "A fresh slot should start on the first morning")
    require(pc.get_courier_progress() == states.UNSTARTED, "The request should wait for the first check-in")

    coach, = [actor for actor in actors(world, "ABTravelExit")
              if str(actor.get_editor_property("exit_id")) == "elderboom.coach-to-highcrest"]
    locked_walk = yield from approach(player, coach, pc.find_travel_exit)
    yield from tap(world, pc, "E")
    yield from wait(world, 0.4)
    require(get_player("L_Elderboom") and pc.get_courier_progress() == states.UNSTARTED, "The coach opened early")
    unreal.log("AB_WAYSTATION_COACH_LOCKED")

    elderboom, birchwood, faymere, terrace = STATIONS
    changes = [(yield from check_in(player, elderboom, "E", states.CARRYING_DISPATCH, opens_journal=True))]
    rests = [(yield from rest(player, elderboom, clock, "R", 23.5, states.CARRYING_DISPATCH))]
    travel = []
    player, leg = yield from cross(player, "elderboom.to-whisperwood", "L_Whisperwood", "Whisperwood.FromElderboom",
                                   WEST, states.CARRYING_DISPATCH, clock)
    travel.append(leg)
    rests.append((yield from rest(player, birchwood, clock, NORTH, 16.0, states.CARRYING_DISPATCH)))
    player, leg = yield from cross(player, "whisperwood.to-faymere", "L_Faymere", "Faymere.FromWhisperwood",
                                   "E", states.CARRYING_DISPATCH, clock)
    travel.append(leg)
    changes.append((yield from check_in(player, faymere, WEST, states.STAMPED_AT_FAYMERE, opens_journal=True)))
    player, leg = yield from cross(player, "faymere.to-highcrest", "L_Highcrest", "Highcrest.FromFaymere",
                                   WEST, states.STAMPED_AT_FAYMERE, clock)
    travel.append(leg)
    changes.append((yield from check_in(player, terrace, "E", states.DELIVERED, opens_journal=True)))
    player, leg = yield from cross(player, "highcrest.coach-to-elderboom", "L_Elderboom", elderboom.arrival,
                                   WEST, states.DELIVERED, clock)
    travel.append(leg)
    player, leg = yield from cross(player, "elderboom.coach-to-highcrest", "L_Highcrest", terrace.arrival,
                                   "E", states.DELIVERED, clock)
    travel.append(leg)
    clock.set_hour(15.25)
    yield from check_in(player, terrace, WEST, states.DELIVERED, opens_journal=False)
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The waypoint save slot was not written")
    data = {"check_ins": changes, "rests": rests, "travel": travel, "locked_coach_path_cm": locked_walk,
            "saved_hours": hours(clock), "saved_weather": str(environment(player[0]).get_weather())}
    (OUTPUT / "EldervaleWaystationPIE.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_ELDERVALE_WAYSTATION_PIE_OK")


def main():
    require(re.fullmatch(r"AetherboundWaystationPIE_[0-9a-f]{32}", SLOT), "Supply an isolated waystation save slot")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0) == RELOAD,
            "Start the route with a fresh slot, then reuse it for the restart test")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(STATIONS[0].level), "Could not open Elderboom")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = reload_save() if RELOAD else play()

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
