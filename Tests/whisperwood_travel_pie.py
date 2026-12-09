"""Walk the AB-WORLD-006 trailheads and verify building state across travel."""

import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, OVERWORLD_LEVEL, actors, capture, check_arrival, depart,
                                get_player, require, tap, wait, wait_until)

TOWN = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
VISIT_FAYMERE = os.environ.get("AB_PIE_FAYMERE_TRAVEL") == "1"
VISIT_OVERWORLD = os.environ.get("AB_PIE_OVERWORLD_TRAVEL") == "1"
BUILDINGS = {"elderboom.inn": False, "elderboom.brewhouse": True}


def visit(world, pc, pawn, building, record_state):
    door = next(door for door in actors(world, "ABBuildingDoor")
                if str(door.get_editor_property("building_id")) == building)
    require(pawn.set_actor_location(door.get_actor_location(), False, True), f"Could not begin at {building}")
    yield from wait(world, 0.22)
    require(pc.find_building_door() == door, f"The interaction at {building} was unavailable")
    yield from tap(world, pc, "E")
    lamp = yield from wait_until(lambda: next(iter(actors(world, "ABRoomLamp")), None),
                                 18, f"{building} did not stream in")
    yield from wait(world, 0.25)
    require(pc.has_visited_building(building), f"{building} visit was missing indoors")
    if record_state and lamp.is_lit() != BUILDINGS[building]:
        target = lamp.get_actor_location()
        while_limit = time.monotonic() + 12
        while pc.find_interior_lamp() != lamp:
            require(time.monotonic() < while_limit, f"The {building} lamp was unreachable")
            delta = target - pawn.get_actor_location()
            delta.z = 0
            if delta.length() > 1:
                pawn.add_movement_input(delta / delta.length(), 1.0, False)
            yield
        yield from tap(world, pc, "E")
    require(lamp.is_lit() == BUILDINGS[building], f"{building} lamp did not match its own saved setting")

    exit_door = next(actor for actor in actors(world, "ABBuildingDoor")
                     if actor.get_editor_property("interior_exit"))
    deadline = time.monotonic() + 12
    while pc.find_building_door() != exit_door:
        require(time.monotonic() < deadline, f"The interior exit at {building} was unreachable")
        delta = exit_door.get_actor_location() - pawn.get_actor_location()
        delta.z = 0
        if delta.length() > 1:
            pawn.add_movement_input(delta / delta.length(), 1.0, False)
        yield
    yield from tap(world, pc, "E")
    yield from wait_until(lambda: not actors(world, "ABRoomLamp"), 10, f"{building} did not unload after returning")
    return {"building": building, "visited": True, "lamp_lit": BUILDINGS[building]}


def verify_visits(pc, expected_ids, map_name):
    require({key for key in expected_ids if pc.has_visited_building(key)} == BUILDINGS.keys(),
            f"{map_name} did not reload the exact set of visits")


def cross(world, pc, pawn, exit_id, key, level, arrival_tag, expected_ids, screenshot):
    approach = yield from depart(world, pc, pawn, exit_id, key)
    player = yield from wait_until(lambda: get_player(level), 90, f"{exit_id} did not open {level}")
    world, pc, pawn = player
    arrival = yield from check_arrival(world, pawn, arrival_tag)
    verify_visits(pc, expected_ids, level)
    if level == "L_Faymere":
        yield from wait(world, 2.0)
    if level == OVERWORLD_LEVEL:
        camera = unreal.GameplayStatics.get_player_camera_manager(world, 0)
        distance = (camera.get_camera_location() - pawn.get_actor_location()).length()
        require(distance >= 4000, "The overworld did not adopt its wide travel camera")
        arrival["camera_distance_cm"] = distance
    yield from capture(world, pc, screenshot)
    return player, {"input": key, **approach, **arrival}


def overworld_round_trip(player, expected_ids):
    west_button = "Gamepad_FaceButton_Left"
    legs = (
        ("elderboom.to-overworld", "E", OVERWORLD_LEVEL, "Overworld.FromElderboom", "OverworldFromElderboom.png"),
        ("overworld.to-whisperwood", west_button, "L_Whisperwood", "Whisperwood.FromOverworld", "WhisperwoodFromOverworld.png"),
        ("whisperwood.to-overworld", "E", OVERWORLD_LEVEL, "Overworld.FromWhisperwood", "OverworldFromWhisperwood.png"),
        ("overworld.to-faymere", west_button, "L_Faymere", "Faymere.FromOverworld", "FaymereFromOverworld.png"),
        ("faymere.to-overworld", "E", OVERWORLD_LEVEL, "Overworld.FromFaymere", "OverworldFromFaymere.png"),
        ("overworld.to-elderboom", west_button, "L_Elderboom", "Elderboom.FromOverworld", "ElderboomFromOverworld.png"),
    )
    results = {}
    for exit_id, key, level, tag, screenshot in legs:
        player, results[exit_id] = yield from cross(*player, exit_id, key, level, tag, expected_ids, screenshot)
    return player, results


def direct_round_trip(player, expected_ids):
    player, forward = yield from cross(*player, "elderboom.to-whisperwood", "E", "L_Whisperwood",
                                       "Whisperwood.FromElderboom", expected_ids, "WhisperwoodArrival.png")

    regional_legs = {}
    if VISIT_FAYMERE:
        player, regional_legs["to_faymere"] = yield from cross(
            *player, "whisperwood.to-faymere", "E", "L_Faymere",
            "Faymere.FromWhisperwood", expected_ids, "FaymereFromWhisperwood.png")
        player, regional_legs["from_faymere"] = yield from cross(
            *player, "faymere.to-whisperwood", "Gamepad_FaceButton_Left", "L_Whisperwood",
            "Whisperwood.FromFaymere", expected_ids, "WhisperwoodFromFaymere.png")

    player, backward = yield from cross(*player, "whisperwood.to-elderboom", "Gamepad_FaceButton_Left",
        "L_Elderboom", "Elderboom.FromWhisperwood", expected_ids, "ElderboomFromWhisperwood.png")
    return player, {"outbound": forward, **regional_legs, "return": backward}


def play():
    player = yield from wait_until(lambda: get_player("L_Elderboom"), 150, "Initial Elderboom world did not start")
    world, pc, pawn = player
    yield from check_arrival(world, pawn, "DefaultArrival")
    expected_ids = {str(door.get_editor_property("building_id")) for door in actors(world, "ABBuildingDoor")}
    require(BUILDINGS.keys() <= expected_ids and not any(pc.has_visited_building(key) for key in expected_ids),
            "The test requires a fresh building save and both tavern doors")
    for key in reversed(BUILDINGS):
        yield from visit(world, pc, pawn, key, record_state=True)

    round_trip = overworld_round_trip if VISIT_OVERWORLD else direct_round_trip
    (world, pc, pawn), legs = yield from round_trip(player, expected_ids)
    checked = []
    for key in BUILDINGS:
        checked.append((yield from visit(world, pc, pawn, key, record_state=False)))

    report = {**legs, "building_state_after_round_trip": checked}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    location = "Overworld" if VISIT_OVERWORLD else "Faymere" if VISIT_FAYMERE else "Whisperwood"
    (OUTPUT / f"{location}TravelPIE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_{location.upper()}_TRAVEL_PIE_OK {report}")


def tick(_delta):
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
    unreal.GameplayStatics.delete_game_in_slot(SLOT, 0)
    unreal.SystemLibrary.quit_editor()


require(re.fullmatch(r"AetherboundTravelPIE_[0-9a-f]{32}", SLOT), "Supply a fresh AB_BUILDING_PIE_SAVE_SLOT")
require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The isolated PIE slot already exists")
require(LEVELS.load_level(TOWN), f"Could not load {TOWN}")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
