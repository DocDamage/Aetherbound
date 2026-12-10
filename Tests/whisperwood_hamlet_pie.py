"""Walk both directions through Splitbank Hamlet and verify the linked arrivals."""

import json
import math
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, tap, wait,
    wait_until,
)
from commission_whisperwood_hamlet import BRIDGE, FOREST, GATE_LANDING_DEPTH, TALLY_ID

SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
FOREST_LEVEL = "L_Whisperwood"
HAMLET_LEVEL = "L_WhisperwoodHamlet"
NATIVE_NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(65, 65, 180)


def floor_route(world, pawn, finish):
    start = NATIVE_NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT)
    end = NATIVE_NAV.project_navigation_point(world, finish, EXTENT)
    require(start is not None and end is not None, "The requested walk is outside Recast")
    path = NATIVE_NAV.find_navigation_path(pawn, start, end)
    require(path and path.is_valid() and not path.is_partial(), "The measured walk is disconnected")
    return path, end


def threshold(world, gate, side):
    prefix = f"Splitbank.Gate.{side}."
    posts = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor, prefix + "Post")
    lintels = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor, prefix + "Lintel")
    require(len(posts) == 2 and len(lintels) == 1, f"Missing the matching {side} entrance")
    posts = [unreal.SystemLibrary.get_component_bounds(post.static_mesh_component)[0] for post in posts]
    midpoint = (posts[0] + posts[1]) / 2
    center = gate.get_actor_location()
    require((midpoint - center).length2d() <= 10, f"{side} interaction is outside its gateway")
    require(300 < (posts[0] - posts[1]).length2d() < 340, f"{side} entrance has wrong post clearance")
    bounds = gate.get_editor_property("interaction_bounds").get_unscaled_box_extent()
    require(bounds.x <= 76 and bounds.y <= 109, f"{side} entrance interaction spilled past the gate")
    return center


def linked_arrival(level, tag, side, gate_id, reciprocal_tag, preview):
    world, pc, pawn = yield from wait_until(lambda: get_player(level), 120, f"{level} did not open for {tag}")
    starts = [start for start in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
              if str(start.get_editor_property("player_start_tag")) == tag]
    require(len(starts) == 1, f"Expected one arrival marker for {tag}")
    movement = pawn.get_editor_property("character_movement")
    try:
        yield from wait_until(lambda: movement.is_moving_on_ground() and
                              NATIVE_NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT),
                              120, f"{tag} did not settle onto Recast")
    except AssertionError:
        unreal.log(f"Arrival {tag}: pawn {pawn.get_actor_location()}, paused "
                   f"{unreal.GameplayStatics.is_game_paused(world)}, "
                   f"game time {unreal.GameplayStatics.get_time_seconds(world):.2f}")
        raise
    position = pawn.get_actor_location()
    offset = (position - starts[0].get_actor_location()).length2d()
    require(offset <= 45, f"{tag} missed its named entrance by {offset:.1f} cm")
    return_gate, = [gate for gate in actors(world, "ABTravelExit")
                    if str(gate.get_editor_property("exit_id")) == gate_id]
    require(str(return_gate.get_editor_property("destination_start")) == reciprocal_tag,
            f"{gate_id} does not return to its matching {side} gateway")
    delta = position - threshold(world, return_gate, side)
    expected_yaw = 0 if side == "West" else 180
    inward = delta.x if side == "West" else -delta.x
    require(abs(inward - GATE_LANDING_DEPTH) <= 45 and abs(delta.y) <= 40 and not pc.find_travel_exit(),
            f"{tag} is not just inside its return threshold: {delta}")
    yaw = pawn.get_actor_rotation().yaw
    heading_error = abs(math.remainder(yaw - expected_yaw, 360))
    require(heading_error <= 10, f"{tag} faces away from the onward path by {heading_error:.1f} degrees")
    unreal.log(f"Grounded at {tag}, offset {offset:.1f} cm, {inward:.1f} cm inside the gate, yaw {yaw:.1f}")
    if RENDERED:
        yield from wait(world, .65)
        yield from capture(world, pc, preview)
    return world, pc, pawn, {"arrival_tag": tag, "offset_cm": offset, "pawn_cm": [position.x, position.y, position.z],
                            "inward_from_gate_cm": inward, "heading_deg": yaw, "heading_error_deg": heading_error,
                            "return_exit_id": gate_id}


def bridge(world, pc, pawn, side):
    path, finish = floor_route(world, pawn, unreal.Vector(*BRIDGE))
    require(abs(finish.z - BRIDGE[2]) < 18.0, "Recast did not select the elevated deck")
    movement = pawn.get_editor_property("character_movement")
    capsule = pawn.get_editor_property("capsule_component")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    yield from wait_until(lambda: movement.is_moving_on_ground() and
                          (pawn.get_actor_location() - finish).length2d() < 63.0,
                          35, f"The explorer could not reach the deck from the {side}")
    pc.stop_movement()
    movement.stop_movement_immediately()
    feet = pawn.get_actor_location().z - capsule.get_scaled_capsule_half_height()
    require(abs(feet - BRIDGE[2]) <= 13, f"The walker landed below the bridge from the {side}")
    yield from wait(world, .25)
    framing = camera_framing(world, pawn, f"Splitbank bridge from {side}", (15, 48))
    if RENDERED and side == "west":
        yield from capture(world, pc, "WhisperwoodHamletBridge.png")
    return {"feet_z_cm": feet, "path_cm": path.get_path_length(), "framing": framing}


def record_tally(world, pc, pawn):
    tally, = [marker for marker in actors(world, "ABDiscoveryMarker")
              if str(marker.get_editor_property("discovery_id")) == TALLY_ID]
    _, floor = floor_route(world, pawn, tally.get_actor_location())
    unreal.AIHelperLibrary.simple_move_to_location(pc, floor)
    yield from wait_until(lambda: pc.find_discovery() == tally, 30, "The bridge tally is unreachable")
    pc.stop_movement()
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and pc.has_discovered(TALLY_ID), "The bridge tally did not save")
    yield from wait(world, .1)
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "Field movement did not resume after reading the tally")


def check_existing_forest_routes(world, pawn):
    for gate_id in ("whisperwood.to-elderboom", "whisperwood.to-faymere", "whisperwood.to-overworld"):
        target, = [exit for exit in actors(world, "ABTravelExit") if str(exit.get_editor_property("exit_id")) == gate_id]
        floor_route(world, pawn, target.get_actor_location())
    for kind, field, value in (
        ("ABWaystation", "station_id", "whisperwood"),
        ("ABDiscoveryMarker", "discovery_id", "eldervale.whisperwood.birch-trail"),
    ):
        target, = [actor for actor in actors(world, kind) if str(actor.get_editor_property(field)) == value]
        floor_route(world, pawn, target.get_actor_location())


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player(FOREST_LEVEL), 180, "Whisperwood did not start")
    require("UEDPIE_" in world.get_path_name(), "Expected a real Whisperwood PIE world")
    yield from check_arrival(world, pawn, "DefaultArrival")
    forest_clock, = actors(world, "ABEnvironmentController")
    clock = forest_clock.get_world_clock()
    report = {"forest_west": (yield from depart(world, pc, pawn, "whisperwood.to-hamlet-west", "E"))}
    world, pc, pawn, report["hamlet_west"] = yield from linked_arrival(
        HAMLET_LEVEL, "Hamlet.FromWhisperwoodWest", "West", "hamlet.to-whisperwood-west",
        "Whisperwood.FromHamletWest", "SplitbankHamletWestBirchGate.png")
    hamlet_clock, = actors(world, "ABEnvironmentController")
    require(hamlet_clock.get_world_clock() == clock, "Splitbank broke the session clock")
    east_gate, = [exit for exit in actors(world, "ABTravelExit")
                  if str(exit.get_editor_property("exit_id")) == "hamlet.to-whisperwood-east"]
    path, _ = floor_route(world, pawn, east_gate.get_actor_location())
    report["hamlet_through_cm"] = path.get_path_length()
    yield from record_tally(world, pc, pawn)
    report["west_bridge"] = yield from bridge(world, pc, pawn, "west")
    report["hamlet_east_exit"] = yield from depart(world, pc, pawn, "hamlet.to-whisperwood-east",
                                                   "Gamepad_FaceButton_Left")
    world, pc, pawn, report["forest_east"] = yield from linked_arrival(
        FOREST_LEVEL, "Whisperwood.FromHamletEast", "East", "whisperwood.to-hamlet-east",
        "Hamlet.FromWhisperwoodEast", "SplitbankWhisperwoodEastCreekGate.png")
    require(pc.has_discovered(TALLY_ID), "The tally disappeared when returning to Whisperwood")
    check_existing_forest_routes(world, pawn)
    west_gate, = [exit for exit in actors(world, "ABTravelExit")
                  if str(exit.get_editor_property("exit_id")) == "whisperwood.to-hamlet-west"]
    path, _ = floor_route(world, pawn, west_gate.get_actor_location())
    report["forest_through_cm"] = path.get_path_length()
    require(report["hamlet_through_cm"] < .8 * report["forest_through_cm"],
            "The branch must be a shorter walking route than the original trail")
    report["forest_east_exit"] = yield from depart(world, pc, pawn, "whisperwood.to-hamlet-east",
                                                   "Gamepad_FaceButton_Left")
    world, pc, pawn, report["hamlet_east"] = yield from linked_arrival(
        HAMLET_LEVEL, "Hamlet.FromWhisperwoodEast", "East", "hamlet.to-whisperwood-east",
        "Whisperwood.FromHamletEast", "SplitbankHamletEastCreekGate.png")
    report["east_bridge"] = yield from bridge(world, pc, pawn, "east")
    report["hamlet_west_exit"] = yield from depart(world, pc, pawn, "hamlet.to-whisperwood-west", "E")
    world, pc, pawn, report["west_return"] = yield from linked_arrival(
        FOREST_LEVEL, "Whisperwood.FromHamletWest", "West", "whisperwood.to-hamlet-west",
        "Hamlet.FromWhisperwoodWest", "SplitbankWhisperwoodWestBirchGate.png")
    require(pc.has_discovered(TALLY_ID), "West return did not retain the tally")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The optional entry did not write a save")
    report["tally_retained"] = True
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "WhisperwoodHamletPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_WHISPERWOOD_HAMLET_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundSplitbankPIE_[0-9a-f]{32}", SLOT), "Supply an isolated Splitbank test slot")
    require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The Splitbank slot must start fresh")
    require(LEVELS.load_level(FOREST), "Could not open Whisperwood")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play()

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
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
