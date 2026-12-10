"""Walk Ironreach stairs, the locked gates, and the pressure-valve return routes in PIE."""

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
from commission_boiler_stormrail import (
    BOILER_DOOR, BOILER_START, BRASSPORT_DOOR, CAPSULE_OFFSET, CLEARANCE, FOUNDRY_DOOR, NORTH_EAST,
    NORTH_WEST, PLATFORM, PRESSURE_ID, RAMP_BOTTOM, RAMP_MID, RAMP_TOP, SOUTH_EAST, SOUTH_WEST,
    STORMRAIL, STORMRAIL_DOOR, TICKET_HALL, TRAIN_DOOR, VALVE, tread_point,
)

NAV = unreal.WBLevelTools
VISIBILITY = unreal.TraceTypeQuery.ECC_VISIBILITY
NO_DEBUG = unreal.DrawDebugTrace.NONE
EXTENT = unreal.Vector(68, 68, 139)
STATION_NAME = "L_StormrailStation"
BOILER_NAME = "L_BoilerTunnels"
FOUNDRY_NAME = "L_IronreachFoundry"
BRASSPORT_NAME = "L_BrassportLanding"
MERIDIAN_NAME = "L_MeridianObservatory"
SAVE_SLOT = "AetherboundBoilerStormrailPIE"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def ray(player, start, end):
    world, _, pawn = player
    return unreal.SystemLibrary.line_trace_single(world, start, end, VISIBILITY, False, [pawn], NO_DEBUG, True)


def project(world, at):
    point = NAV.project_navigation_point(world, at, EXTENT)
    require(point is not None and (point-at).length2d() < 49, f"No Recast point at {at}")
    return point


def walk(player, at):
    world, pc, pawn = player
    initial = pawn.get_actor_location()
    start = project(world, initial)
    goal = project(world, unreal.Vector(*at))
    path = NAV.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial(), f"No path from {initial} to {at}")
    movement = pawn.get_editor_property("character_movement")
    half = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    # Raised doorways connect through the zero-height halls. Some straight Recast
    # paths report only their endpoints even when the floor dips between them.
    floor_limit = min(initial.z-half, at[2], 0.0, *(point.z for point in path.path_points))-60
    ground_frames = air_frames = 0
    treads = set()
    limit = time.monotonic()+45
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    while True:
        position = pawn.get_actor_location()
        feet = position-unreal.Vector(0, 0, half)
        require(time.monotonic() < limit and feet.z > floor_limit, f"Player stalled or fell at {position}, walking to {at}")
        if movement.is_moving_on_ground():
            ground_frames += 1
            floor = ray(player, feet+unreal.Vector(0, 0, 28), feet-unreal.Vector(0, 0, 28))
            if floor and (base := floor.to_tuple()[9]):
                treads.update(str(tag) for tag in base.get_editor_property("tags") if str(tag).startswith("IronreachTread."))
            if (position-goal).length2d() < 64 and abs(feet.z-at[2]) < 33:
                break
        else:
            air_frames += 1
        yield
    pc.stop_movement()
    movement.stop_movement_immediately()
    fraction = ground_frames/(ground_frames+air_frames)
    require(fraction >= .95, f"The route to {at} was only {fraction:.1%} grounded")
    return {"path_cm": round(path.get_path_length(), 1), "grounded_pct": round(fraction*100, 1),
            "feet_z_cm": round(feet.z, 1), "rise_cm": round(position.z-initial.z, 1), "treads": sorted(treads)}


def exit_actor(player, identifier):
    gate, = [door for door in actors(player[0], "ABTravelExit") if str(door.get_editor_property("exit_id")) == identifier]
    return gate


def check_door(player, door, steps=0):
    gate = exit_actor(player, door.exit_id)
    point = unreal.Vector(*door.threshold)
    require((gate.get_actor_location() - point).length2d() < 1, f"{door.name} trigger moved off the threshold")
    require(str(gate.get_editor_property("required_discovery")) == (PRESSURE_ID if door.locked else "None"),
            f"Unexpected prerequisite on {door.name}")
    edge = ray(player, point+unreal.Vector(0, 0, 203), point+unreal.Vector(0, 0, CLEARANCE+20))
    require(edge and edge.to_tuple()[9].actor_has_tag(f"IronreachDoorLintel.{door.name}") and
            abs(edge.to_tuple()[5].z-point.z-CLEARANCE) < 1, f"{door.name} has insufficient headroom")
    world, _, pawn = player
    capsule = pawn.get_editor_property("capsule_component")
    half = capsule.get_scaled_capsule_half_height()
    radius = capsule.get_scaled_capsule_radius()
    rise = unreal.Vector(0, 0, half+8)
    sweep = unreal.SystemLibrary.capsule_trace_single(world, unreal.Vector(*door.at(113))+rise,
        unreal.Vector(*door.at(-41))+rise, radius, half, VISIBILITY, False, [pawn], NO_DEBUG, True)
    require(not sweep, f"{door.name} blocks a standing player at the threshold")
    for index in range(steps):
        center = unreal.Vector(*tread_point(door, index))
        floor = ray(player, center+unreal.Vector(0, 0, 70), center-unreal.Vector(0, 0, 25))
        require(floor and floor.to_tuple()[9].actor_has_tag(f"IronreachTread.{door.name}.{index+1}") and
                abs(floor.to_tuple()[5].z-center.z) < 1, f"Invalid blocking tread on {door.name}, index {index+1}")
        project(world, center)
    return {"headroom_cm": CLEARANCE, "stairs": steps, "required_pressure": bool(door.locked)}


def at_threshold(player, identifier, expected=None):
    world, pc, _ = player
    gate = exit_actor(player, identifier)
    at = gate.get_actor_location()-CAPSULE_OFFSET
    walked = yield from walk(player, expected or (at.x, at.y, at.z))
    require(pc.find_travel_exit() == gate, f"Player did not physically reach {identifier}")
    return walked


def take(player, identifier, destination, tag, *, expected=None, incoming=None, key="E"):
    world, pc, _ = player
    walked = yield from at_threshold(player, identifier, expected)
    require(NAV.send_pie_key(pc, key, True), f"Could not press {key} at {identifier}")
    release = unreal.GameplayStatics.get_time_seconds(world)+.15
    yield from wait_until(lambda: WORLDS.get_game_world() != world or
                          unreal.GameplayStatics.get_time_seconds(world) > release, 32, f"{identifier} stopped ticking")
    if WORLDS.get_game_world() == world:
        require(NAV.send_pie_key(pc, key, False), f"Could not release {key}")
    arrived = yield from wait_until(lambda: get_player(destination), 160, f"{identifier} did not load {destination}")
    check = yield from check_arrival(arrived[0], arrived[2], tag)
    require(check["offset_cm"] < 1, f"{identifier} missed its tagged arrival")
    yaw = arrived[2].get_actor_rotation().yaw
    if incoming:
        require(abs(math.remainder(yaw-incoming.yaw, 360)) < 5.0 and arrived[1].find_travel_exit() is None,
                f"{incoming.name} did not return facing away from the threshold")
    return arrived, {"exit": identifier, "heading": yaw, "approach": walked, **check}


def reject(player, door):
    world, pc, _ = player
    require(not pc.has_discovered(PRESSURE_ID), "Expected a fresh regulator state")
    yield from at_threshold(player, door.exit_id, door.threshold)
    yield from tap(world, pc, "E")
    yield from wait(world, .34)
    require(WORLDS.get_game_world() == world and pc.find_travel_exit() == exit_actor(player, door.exit_id),
            f"{door.exit_id} opened before boiler pressure was restored")


def shot(player, name):
    if RENDERED:
        yield from wait(player[0], .66)
        yield from capture(*player[:2], name + ".png")
        require((OUTPUT/f"{name}.png").is_file(), f"No screenshot for {name}")


def play():
    player = yield from wait_until(lambda: get_player(STATION_NAME), 130, "Stormrail Station did not start in PIE")
    require("UEDPIE_" in player[0].get_path_name(), "Expected a PIE world")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    clock = actors(player[0], "ABEnvironmentController")[0].get_world_clock()
    paths = {}
    transfers = []
    geometry = {door.name: check_door(player, door, steps) for door, steps in ((BOILER_DOOR, 6), (TRAIN_DOOR, 0))}
    for side in (-1, 1):
        point = unreal.Vector(RAMP_MID[0], 0, RAMP_MID[2]+65)
        hit = ray(player, point, point+unreal.Vector(0, side*260, 0))
        require(hit and hit.to_tuple()[9].actor_has_tag("IronreachStormrailGangwayGuard"),
                "One side of the boarding ramp is missing blocking protection")
    for title, point in (("hall", TICKET_HALL), ("platform", PLATFORM), ("ramp_bottom", RAMP_BOTTOM),
                         ("ramp_mid", RAMP_MID), ("ramp_top", RAMP_TOP)):
        paths[title] = yield from walk(player, point)
        if title in ("hall", "ramp_mid"):
            yield from shot(player, "StormrailTicketHall" if title == "hall" else "StormrailProtectedBoardingRamp")
    require(130 <= paths["ramp_top"]["feet_z_cm"]-paths["ramp_bottom"]["feet_z_cm"] <= 154,
            "Stormrail boarding did not use the elevated ramp")
    yield from reject(player, TRAIN_DOOR)
    yield from shot(player, "StormrailPressureLock")

    player, transfer = yield from take(player, BOILER_DOOR.exit_id, BOILER_NAME, STORMRAIL_DOOR.local_tag,
                                      expected=BOILER_DOOR.threshold, incoming=STORMRAIL_DOOR, key="Gamepad_FaceButton_Left")
    transfers.append(transfer)
    for door, count in ((FOUNDRY_DOOR, 8), (STORMRAIL_DOOR, 0), (BRASSPORT_DOOR, 0)):
        geometry[door.name] = check_door(player, door, count)
    for title, point in (("south_east", SOUTH_EAST), ("machine_gallery", (320, -405, 0)), ("south_west", SOUTH_WEST)):
        paths[title] = yield from walk(player, point)
        if title == "machine_gallery":
            yield from shot(player, "BoilerGuardedMachinery")
    yield from reject(player, BRASSPORT_DOOR)
    yield from shot(player, "BoilerBrassportBypassLocked")

    paths["foundry_stair_foot"] = yield from walk(player, BOILER_START)
    paths["foundry_treads"] = yield from walk(player, FOUNDRY_DOOR.arrival)
    yield from shot(player, "BoilerFoundryStair")
    player, transfer = yield from take(player, FOUNDRY_DOOR.exit_id, FOUNDRY_NAME, FOUNDRY_DOOR.remote_tag,
                                      expected=FOUNDRY_DOOR.threshold)
    transfers.append(transfer)
    player, transfer = yield from take(player, "ironreach-foundry.to-boiler-tunnels", BOILER_NAME,
                                      FOUNDRY_DOOR.local_tag, incoming=FOUNDRY_DOOR)
    transfers.append(transfer)
    paths["foundry_stair_descent"] = yield from walk(player, BOILER_START)
    for title, point in (("north_west", NORTH_WEST), ("pressure_regulator", VALVE)):
        paths[title] = yield from walk(player, point)
    discovery = player[1].find_discovery()
    require(discovery and str(discovery.get_editor_property("discovery_id")) == PRESSURE_ID and
            str(discovery.get_editor_property("interaction_label")) == "Restore boiler pressure", "The valve prompt is missing")
    framing = camera_framing(player[0], player[2], "Pressure regulator", (18, 48))
    yield from shot(player, "BoilerPressureValve")
    yield from tap(*player[:2], "E")
    require(player[1].is_journal_open() and player[1].has_discovered(PRESSURE_ID), "The valve did not restore pressure")
    yield from shot(player, "BoilerPressureJournal")
    yield from tap(*player[:2], "J")
    require(not player[1].is_journal_open(), "The journal did not close")

    paths["boiler_shortcut_approach"] = yield from walk(player, BRASSPORT_DOOR.arrival)
    player, transfer = yield from take(player, BRASSPORT_DOOR.exit_id, BRASSPORT_NAME, BRASSPORT_DOOR.remote_tag,
                                      expected=BRASSPORT_DOOR.threshold)
    transfers.append(transfer)
    require(player[1].has_discovered(PRESSURE_ID), "The shortcut lost saved boiler pressure")
    player, transfer = yield from take(player, "brassport.to-boiler-tunnels", BOILER_NAME, BRASSPORT_DOOR.local_tag,
                                      incoming=BRASSPORT_DOOR, key="Gamepad_FaceButton_Left")
    transfers.append(transfer)
    paths["north_east"] = yield from walk(player, NORTH_EAST)
    player, transfer = yield from take(player, STORMRAIL_DOOR.exit_id, STATION_NAME, BOILER_DOOR.local_tag,
                                      expected=STORMRAIL_DOOR.threshold, incoming=BOILER_DOOR)
    transfers.append(transfer)
    require(player[1].has_discovered(PRESSURE_ID), "Stormrail did not restore boiler pressure")
    paths["station_stairs_return"] = yield from walk(player, TICKET_HALL)
    paths["boarding_return"] = yield from walk(player, TRAIN_DOOR.arrival)
    yield from shot(player, "StormrailMeridianBoarding")
    player, transfer = yield from take(player, TRAIN_DOOR.exit_id, MERIDIAN_NAME, TRAIN_DOOR.remote_tag,
                                      expected=TRAIN_DOOR.threshold)
    transfers.append(transfer)
    require(player[1].has_discovered(PRESSURE_ID), "The Observatory did not restore boiler pressure")
    player, transfer = yield from take(player, "meridian.to-stormrail", STATION_NAME, TRAIN_DOOR.local_tag,
                                      incoming=TRAIN_DOOR, key="Gamepad_FaceButton_Left")
    transfers.append(transfer)
    require(player[1].has_discovered(PRESSURE_ID) and actors(player[0], "ABEnvironmentController")[0].get_world_clock() == clock,
            "The return lost boiler pressure or the shared world clock")
    treads = {tread for walk_result in (*paths.values(), *(entry["approach"] for entry in transfers)) for tread in walk_result["treads"]}
    require(len(treads) >= 12, f"The player skipped a physical stair run: {treads}")
    report = {"rendered": RENDERED, "geometry": geometry, "treads_walked": len(treads), "walks": paths,
              "transfers": transfers, "locked_before_valve": [TRAIN_DOOR.exit_id, BRASSPORT_DOOR.exit_id],
              "saved_pressure": PRESSURE_ID, "framing": framing}
    (OUTPUT/"BoilerStormrailPIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log(f"AB_BOILER_STORMRAIL_PIE_OK {report}")


def main():
    require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT and
            not unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0), "Use a fresh profile and the isolated Boiler/Stormrail save slot")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    world = WORLDS.get_editor_world()
    if not world or world.get_path_name().split(".", 1)[0] != STORMRAIL:
        require(LEVELS.load_level(STORMRAIL), "Stormrail did not open in the editor")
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
