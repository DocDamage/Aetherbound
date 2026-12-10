"""Walk the paired Crownfall doors and cloister in an isolated PIE profile.

Set AB_BUILDING_PIE_SAVE_SLOT to AetherboundCrownfallRuinsPIE before launch.
To exercise a non-default quest state, copy a successful ABCatacombsTest
save to Saved/SaveGames/AetherboundCrownfallRuinsPIE.sav in that UserDir.
"""

import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, WORLDS, actors, camera_framing, capture, check_arrival,
                                get_player, require, tap, wait, wait_until)
from commission_crownfall_ruins import (
    CAPSULE_OFFSET, CATHEDRAL, CATHEDRAL_EXIT, CATHEDRAL_TAG, DISCOVERY_ID, DOOR_HEIGHT, EAST_DOOR, FORECOURT,
    NORTH_ARCADE, NORTH_BEND, NORTH_EXIT, RUIN_DOOR, RUINS_EXIT, RUINS_TAG, SOUTH_BEND, SOUTH_EXIT,
    SOUTH_WALK, START, STEP_COUNT, STEP_HEIGHT, TABLET, TRIGGER_HALF_DEPTH,
)

NAV = unreal.WBLevelTools
VISIBILITY = unreal.TraceTypeQuery.ECC_VISIBILITY
NO_DEBUG = unreal.DrawDebugTrace.NONE
EXTENT = unreal.Vector(62, 62, 135)
CATHEDRAL_NAME = "L_Crownfall"
RUINS_NAME = "L_CrownfallRuins"
SAVE_SLOT = "AetherboundCrownfallRuinsPIE"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def pawn_dimensions(pawn):
    component = pawn.get_editor_property("capsule_component")
    half = component.get_scaled_capsule_half_height()
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(pawn.get_editor_property("mesh"))
    feet = pawn.get_actor_location().z-half
    return half, component.get_scaled_capsule_radius(), max(2*half, center.z+extent.z-feet)


def trace(world, pawn, point, start, end):
    return unreal.SystemLibrary.line_trace_single(world, point+unreal.Vector(0, 0, start),
        point+unreal.Vector(0, 0, end), VISIBILITY, False, [pawn], NO_DEBUG, True)


def nav_point(world, point):
    result = NAV.project_navigation_point(world, point, EXTENT)
    require(result is not None and (result-point).length2d() < 47, f"No Recast coverage at {point}")
    return result


def route(world, pawn, destination):
    start = nav_point(world, pawn.get_actor_location())
    goal = nav_point(world, unreal.Vector(*destination))
    path = NAV.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial(), f"Could not path from {start} to {goal}")
    return goal, path.get_path_length()


def inspect_door(player, door, exit_id):
    world, _, pawn = player
    threshold = unreal.Vector(*door.threshold)
    gate, = [gate for gate in actors(world, "ABTravelExit") if str(gate.get_editor_property("exit_id")) == exit_id]
    shape = gate.get_editor_property("interaction_bounds").get_scaled_box_extent()
    require((gate.get_actor_location()-threshold).length2d() < 1 and abs(shape.x-TRIGGER_HALF_DEPTH) < 1,
            f"{door.key} interaction is away from the doorway")
    crown, = [actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
              if actor.actor_has_tag(f"CrownfallRuinsCrown.{door.key}")]
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(crown.static_mesh_component)
    require(abs(center.z-extent.z-threshold.z-DOOR_HEIGHT) <= 1, f"{door.key} arch is too low")
    half, radius, standing_height = pawn_dimensions(pawn)
    hit = trace(world, pawn, threshold, standing_height+10, DOOR_HEIGHT+19)
    require(hit and hit.to_tuple()[9].actor_has_tag(f"CrownfallRuinsLintel.{door.key}") and
            abs(hit.to_tuple()[5].z-threshold.z-DOOR_HEIGHT) <= 1, f"{door.key} lintel height is unsafe: {hit}")
    offset = unreal.Vector(0, 0, half+7)
    crossing = unreal.SystemLibrary.capsule_trace_single(world, unreal.Vector(*door.at(106))+offset,
        unreal.Vector(*door.at(-22))+offset, radius, half, VISIBILITY, False, [pawn], NO_DEBUG, True)
    require(not crossing, f"{door.key} aperture blocks the player capsule: {crossing}")
    for step in range(STEP_COUNT):
        point = unreal.Vector(*door.tread(step))
        contact = trace(world, pawn, point, 99, -23)
        require(contact and contact.to_tuple()[9].actor_has_tag(f"CrownfallRuinsStep.{door.key}.{step+1}") and
                abs(contact.to_tuple()[5].z-point.z) < 1, f"No blocking tread {step+1} on {door.key}: {contact}")
        nav_point(world, point)
    return {"steps": STEP_COUNT, "rise_cm": STEP_COUNT*STEP_HEIGHT, "opening_cm": DOOR_HEIGHT,
            "clearance_above_standing_mesh_cm": round(DOOR_HEIGHT-standing_height, 1)}


def walk(player, destination, door=None):
    world, pc, pawn = player
    goal, length = route(world, pawn, destination)
    move = pawn.get_editor_property("character_movement")
    half, _, height = pawn_dimensions(pawn)
    deadline = time.monotonic()+42
    first_z = pawn.get_actor_location().z-half
    ground, other = 0, 0
    treads = set()
    last = None
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    while True:
        position = pawn.get_actor_location()
        feet = position-unreal.Vector(0, 0, half)
        require(time.monotonic() < deadline and feet.z > -40, f"Walking stopped near {position}, target {destination}")
        if move.is_moving_on_ground():
            ground += 1
            if door and (last is None or (last-position).length2d() >= 15):
                last = position
                tread = trace(world, pawn, feet, STEP_HEIGHT+8, -(STEP_HEIGHT+8))
                if tread and (actor := tread.to_tuple()[9]):
                    tags = actor.get_editor_property("tags")
                    treads.update(str(tag) for tag in tags if str(tag).startswith(f"CrownfallRuinsStep.{door.key}."))
                overhead = trace(world, pawn, feet, 2*half-28, height+28)
                require(not overhead, f"The moving character hits overhead geometry at {feet}: {overhead}")
            if (position-goal).length2d() < 62 and abs(feet.z-destination[2]) < 31:
                break
        else:
            other += 1
        yield
    pc.stop_movement()
    move.stop_movement_immediately()
    fraction = ground/(ground+other)
    require(fraction >= .95, f"The character left the floor on the route to {destination}: {fraction:.1%}")
    return {"distance_cm": round(length, 1), "height_change_cm": round(feet.z-first_z, 1),
            "grounded_pct": round(100*fraction, 1), "treads": sorted(treads)}


def cross(player, door, exit_id, level, other_door, arrival_tag, key):
    world, pc, _ = player
    walked = yield from walk(player, door.threshold, door)
    gate = pc.find_travel_exit()
    require(gate and str(gate.get_editor_property("exit_id")) == exit_id, f"Missed the {door.key} door trigger")
    release = unreal.GameplayStatics.get_time_seconds(world)+.15
    require(NAV.send_pie_key(pc, key, True), f"Could not use {door.key}")
    yield from wait_until(lambda: WORLDS.get_game_world() != world or
                          unreal.GameplayStatics.get_time_seconds(world) >= release,
                          35, "The door stopped ticking")
    if WORLDS.get_game_world() == world:
        require(NAV.send_pie_key(pc, key, False), f"Could not release {key} at {door.key}")
    arrived = yield from wait_until(lambda: get_player(level), 120, f"The {door.key} threshold did not travel")
    result = yield from check_arrival(arrived[0], arrived[2], arrival_tag)
    pawn = arrived[2]
    half, _, _ = pawn_dimensions(pawn)
    position = pawn.get_actor_location()
    yaw = pawn.get_actor_rotation().yaw
    require((position-unreal.Vector(*other_door.arrival)).length2d() < 1 and result["offset_cm"] < 1 and
            abs(position.z-half-other_door.threshold[2]) < 5 and arrived[1].find_travel_exit() is None,
            f"The character did not land at {other_door.key} clear of the return trigger")
    require(abs(math.remainder(yaw-other_door.yaw, 360)) < 4, f"The arrival is facing into the doorway: {yaw}")
    return arrived, {"exit": exit_id, "heading": yaw, "walk": walked, **result}


def shot(player, name, eye=None):
    if not RENDERED:
        return
    world, pc, pawn = player
    if eye:
        camera, = [cam for cam in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
                   if cam.actor_has_tag(f"CrownfallRuinsView.{eye.key}")]
        pc.set_view_target_with_blend(camera, 0)
    try:
        yield from wait(world, .75)
        yield from capture(world, pc, name + ".png")
        require((OUTPUT/f"{name}.png").is_file(), f"No screenshot for {name}")
    finally:
        if eye:
            pc.set_view_target_with_blend(pawn, 0)


def check_state(player, quest_state):
    require(player[1].get_catacombs_progress() == quest_state, "The ruins route changed the saved Catacombs quest")


def play(preseeded):
    player = yield from wait_until(lambda: get_player(CATHEDRAL_NAME), 130, "Crownfall Cathedral did not open in PIE")
    require("UEDPIE_" in player[0].get_path_name(), "Expected a PIE world")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    quest_state = player[1].get_catacombs_progress()
    cathedral, = actors(player[0], "ABEnvironmentController")
    clock = cathedral.get_world_clock()
    require(clock, "Crownfall's regional clock is missing")
    entries = {"cathedral": inspect_door(player, EAST_DOOR, CATHEDRAL_EXIT)}
    transitions = []
    paths = {}

    paths["cathedral_approach"] = yield from walk(player, EAST_DOOR.approach)
    paths["cathedral_stair_first_half"] = yield from walk(player, EAST_DOOR.tread(3), EAST_DOOR)
    yield from shot(player, "CrownfallRuinsCathedralStair")
    paths["cathedral_stair_second_half"] = yield from walk(player, EAST_DOOR.arrival, EAST_DOOR)
    yield from shot(player, "CrownfallRuinsCathedralDoorway", EAST_DOOR)
    player, result = yield from cross(player, EAST_DOOR, CATHEDRAL_EXIT, RUINS_NAME, RUIN_DOOR, RUINS_TAG, "E")
    transitions.append(result)
    check_state(player, quest_state)
    entries["ruins"] = inspect_door(player, RUIN_DOOR, RUINS_EXIT)
    yield from shot(player, "CrownfallRuinsReturnDoorway", RUIN_DOOR)
    player, result = yield from cross(player, RUIN_DOOR, RUINS_EXIT, CATHEDRAL_NAME, EAST_DOOR,
                                     CATHEDRAL_TAG, "Gamepad_FaceButton_Left")
    transitions.append(result)
    check_state(player, quest_state)
    player, result = yield from cross(player, EAST_DOOR, CATHEDRAL_EXIT, RUINS_NAME, RUIN_DOOR, RUINS_TAG, "E")
    transitions.append(result)

    paths["ruin_stair_descent"] = yield from walk(player, RUIN_DOOR.approach, RUIN_DOOR)
    yield from shot(player, "CrownfallRuinsArrivalStair")
    for label, point in (("west_start", START), ("north_bend", NORTH_BEND), ("north_arcade", NORTH_ARCADE),
                         ("north_exit", NORTH_EXIT), ("forecourt", FORECOURT), ("first_eclipse_tablet", TABLET)):
        paths[label] = yield from walk(player, point)
        if label == "north_arcade":
            yield from shot(player, "CrownfallRuinsCloister")
    yield from wait(player[0], .4)
    framing = camera_framing(player[0], player[2], "First Eclipse Tablet", (16, 44))
    yield from shot(player, "CrownfallRuinsFirstEclipseTablet")
    discovery = player[1].find_discovery()
    require(discovery and str(discovery.get_editor_property("discovery_id")) == DISCOVERY_ID,
            "The First Eclipse Tablet is outside interaction range")
    yield from tap(*player[:2], "E")
    require(player[1].is_journal_open() and player[1].has_discovered(DISCOVERY_ID), "The tablet did not open its journal entry")
    yield from shot(player, "CrownfallRuinsJournal")
    yield from tap(*player[:2], "J")
    require(not player[1].is_journal_open(), "The journal did not close")
    for label, point in (("return_forecourt", FORECOURT), ("south_exit", SOUTH_EXIT), ("south_walk", SOUTH_WALK),
                         ("south_bend", SOUTH_BEND), ("loop_end", START), ("return_approach", RUIN_DOOR.approach)):
        paths[label] = yield from walk(player, point)
    paths["ruin_stair_ascent"] = yield from walk(player, RUIN_DOOR.arrival, RUIN_DOOR)
    player, result = yield from cross(player, RUIN_DOOR, RUINS_EXIT, CATHEDRAL_NAME, EAST_DOOR,
                                     CATHEDRAL_TAG, "Gamepad_FaceButton_Left")
    transitions.append(result)
    paths["cathedral_stair_descent"] = yield from walk(player, EAST_DOOR.approach, EAST_DOOR)
    check_state(player, quest_state)
    world, pc, pawn = player
    require(pc.has_discovered(DISCOVERY_ID), "Returning to the cathedral lost the tablet")
    require(actors(world, "ABEnvironmentController")[0].get_world_clock() == clock,
            "The ruins trip replaced the world clock")
    old_ids = {"crownfall.to-catacombs", "crownfall.to-highcrest", "crownfall.to-overworld"}
    found = set()
    for gate in actors(world, "ABTravelExit"):
        key = str(gate.get_editor_property("exit_id"))
        if key in old_ids:
            at = gate.get_actor_location()
            require(route(world, pawn, (at.x, at.y, at.z-CAPSULE_OFFSET.z))[1] > 0, f"The route to {key} disappeared")
            found.add(key)
    require(found == old_ids, "An existing Cathedral exit is missing")
    stayed_on = {name for values in paths.values() for name in values["treads"]}
    for door in (EAST_DOOR, RUIN_DOOR):
        require(sum(tag.startswith(f"CrownfallRuinsStep.{door.key}.") for tag in stayed_on) >= STEP_COUNT-1,
                f"The player skipped the physical {door.key} stairs")
    report = {"rendered": RENDERED, "entrances": entries, "transitions": transitions, "walks": paths,
              "framing": framing, "saved_discovery": DISCOVERY_ID, "preserved_exits": sorted(found),
              "restored_quest": str(quest_state),
              "native_save_fixture": preseeded and quest_state != unreal.ABCatacombsProgress.NOT_STARTED}
    (OUTPUT/"CrownfallRuinsPIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log(f"AB_CROWNFALL_RUINS_PIE_OK {report}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Set AB_BUILDING_PIE_SAVE_SLOT={SAVE_SLOT}")
    preseeded = unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0)
    editor_world = WORLDS.get_editor_world()
    if not editor_world or editor_world.get_path_name().split(".", 1)[0] != CATHEDRAL:
        require(LEVELS.load_level(CATHEDRAL), "Could not load Crownfall Cathedral")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play(preseeded)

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
