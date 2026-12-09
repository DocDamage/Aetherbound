"""Walk the AB-WORLD-006 trailheads and verify building state across travel."""

import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from eldervale_overworld_layout import BRIDGE_HALF_WIDTH, BRIDGE_X, BRIDGE_Y

TOWN = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
OVERWORLD_LEVEL = "L_EldervaleOverworld"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
VISIT_FAYMERE = os.environ.get("AB_PIE_FAYMERE_TRAVEL") == "1"
VISIT_OVERWORLD = os.environ.get("AB_PIE_OVERWORLD_TRAVEL") == "1"
BUILDINGS = {"elderboom.inn": False, "elderboom.brewhouse": True}


def require(condition, description):
    if not condition:
        raise AssertionError(description)


def wait_until(condition, timeout, description):
    deadline = time.monotonic() + timeout
    while not (result := condition()):
        require(time.monotonic() < deadline, description)
        yield
    return result


def wait(world, seconds):
    end = unreal.GameplayStatics.get_time_seconds(world) + seconds
    yield from wait_until(lambda: unreal.GameplayStatics.get_time_seconds(world) >= end,
                          45, "The PIE world stopped ticking")


def command(world, pc, text):
    unreal.SystemLibrary.execute_console_command(world, text, pc)


def tap(world, pc, key):
    require(unreal.WBLevelTools.send_pie_key(pc, key, True), f"Could not press {key}")
    yield from wait(world, 0.15)
    require(unreal.WBLevelTools.send_pie_key(pc, key, False), f"Could not release {key}")


def get_player(level):
    world = WORLDS.get_game_world()
    if world and unreal.GameplayStatics.get_current_level_name(world) == level:
        pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
        pc = unreal.GameplayStatics.get_player_controller(world, 0)
        if pawn and pc:
            return world, pc, pawn
    return None


def actors(world, native_class):
    kind = unreal.load_class(None, f"/Script/Aetherbound.{native_class}")
    return unreal.GameplayStatics.get_all_actors_of_class(world, kind)


def check_arrival(world, pawn, tag):
    starts = [start for start in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
              if str(start.get_editor_property("player_start_tag")) == tag]
    require(len(starts) == 1, f"Expected one arrival marker for {tag}")
    yield from wait(world, 0.45)
    position = pawn.get_actor_location()
    error = (position - starts[0].get_actor_location()).length2d()
    require(error <= 45 and pawn.get_editor_property("character_movement").is_moving_on_ground(),
            f"{tag} did not land safely at its named entrance, offset {error:.1f} cm")
    require(unreal.WBLevelTools.project_navigation_point(world, position, unreal.Vector(65, 65, 175)),
            f"{tag} is outside navigation")
    return {"arrival_tag": tag, "offset_cm": error, "pawn_cm": [position.x, position.y, position.z]}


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


def depart(world, pc, pawn, exit_id, key):
    gate, = [gate for gate in actors(world, "ABTravelExit") if str(gate.get_editor_property("exit_id")) == exit_id]
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 180)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    finish = nav.project_navigation_point(world, gate.get_actor_location(), extent)
    require(start is not None and finish is not None, f"{exit_id} has no navigable approach")
    path = nav.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"{exit_id} was disconnected")
    length = path.get_path_length()
    require(length >= 250, f"Expected a walk to {exit_id}, got {length:.1f} cm")
    unreal.log(f"Walking {length:.0f} cm to {exit_id}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    bridge_x = BRIDGE_X * 100
    expect_bridge = (unreal.GameplayStatics.get_current_level_name(world) == OVERWORLD_LEVEL and
                     (start.x > bridge_x) != (finish.x > bridge_x))
    bridge_crossing = None
    previous = pawn.get_actor_location()
    deadline = time.monotonic() + 60
    while pc.find_travel_exit() != gate:
        position = pawn.get_actor_location()
        if time.monotonic() >= deadline:
            raise AssertionError(f"The pawn could not walk to {exit_id}. Position {position}, goal {finish}, "
                                 f"overlapping exit {pawn.is_overlapping_actor(gate)}")
        if expect_bridge and (position.x > bridge_x) != (previous.x > bridge_x):
            fraction = (bridge_x - previous.x) / (position.x - previous.x)
            bridge_crossing = previous.y + (position.y - previous.y) * fraction
        previous = position
        yield
    approach = {"approach_cm": length}
    if expect_bridge:
        require(bridge_crossing is not None and abs(bridge_crossing - BRIDGE_Y * 100) <= BRIDGE_HALF_WIDTH * 100,
                f"The pawn did not cross the bridge on the way to {exit_id}")
        approach["bridge_crossing_y_cm"] = bridge_crossing
    pc.stop_movement()
    unreal.log(f"Using {key} at {exit_id}")
    release_at = unreal.GameplayStatics.get_time_seconds(world) + 0.15
    require(unreal.WBLevelTools.send_pie_key(pc, key, True), f"Could not press {key}")
    yield from wait_until(lambda: WORLDS.get_game_world() != world or
                          unreal.GameplayStatics.get_time_seconds(world) >= release_at,
                          45, "The exit interaction stopped ticking")
    if WORLDS.get_game_world() == world:
        require(unreal.WBLevelTools.send_pie_key(pc, key, False), f"Could not release {key}")
    return approach


def capture(world, pc, filename):
    command(world, pc, f'HighResShot 1280x720 filename="{(OUTPUT / filename).as_posix()}"')
    yield from wait(world, 0.8)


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
