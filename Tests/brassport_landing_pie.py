"""Walk the Brassport berth, cargo gangway and café with the normal exploration camera."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, get_player, require, tap, wait, wait_until,
)
from commission_brassport_landing import (
    BOARDING_GATE, BRASSPORT, CAFE_DOOR, DISCOVERY_ID, EXIT_ID, GANGWAY, LEDGER, RETURN_TAG,
)


SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def follow(world, pc, pawn, landmark, point, preview=None):
    nav = unreal.WBLevelTools
    target = unreal.Vector(*point)
    extent = unreal.Vector(60, 60, 180)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    finish = nav.project_navigation_point(world, target + unreal.Vector(0, 0, 94), extent)
    require(start is not None and finish is not None, f"No Recast projection for {landmark}")
    path = nav.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"The route to {landmark} is disconnected")
    movement = pawn.get_editor_property("character_movement")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    yield from wait_until(lambda: (pawn.get_actor_location() - finish).length2d() < 59.0 and
                          movement.is_moving_on_ground(), 45, f"The explorer did not reach {landmark}")
    pc.stop_movement()
    movement.stop_movement_immediately()
    position = pawn.get_actor_location()
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    hit = unreal.SystemLibrary.line_trace_single(world, position, position - unreal.Vector(0, 0, half_height + 85),
        unreal.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], unreal.DrawDebugTrace.NONE, True)
    feet_z = position.z - half_height
    require(hit is not None and abs(hit.to_tuple()[5].z - feet_z) < 19,
            f"The explorer's feet are away from the local floor at {landmark}")
    report = {"path_cm": round(path.get_path_length(), 2), "feet_z_cm": round(feet_z, 2),
              "floor_z_cm": round(hit.to_tuple()[5].z, 2)}
    if preview:
        yield from wait(world, .75)
        report["camera"] = camera_framing(world, pawn, landmark, (15, 50))
        if RENDERED:
            yield from capture(world, pc, preview)
    return report


def check_boarding_threshold(world):
    gate, = [item for item in actors(world, "ABTravelExit") if str(item.get_editor_property("exit_id")) == EXIT_ID]
    require(str(gate.get_editor_property("destination_start")) == RETURN_TAG, "The return gate points to the wrong station arrival")
    posts = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor, "Brassport.BoardingGate.Post")
    require(len(posts) == 2, "The boarding gate has no physical uprights")
    positions = [unreal.SystemLibrary.get_component_bounds(post.static_mesh_component)[0] for post in posts]
    require(((positions[0] + positions[1]) / 2 - gate.get_actor_location()).length2d() < 5.0,
            "The return trigger is outside the boarding arch")
    return gate


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_BrassportLanding"), 180, "Brassport did not start")
    require("UEDPIE_" in world.get_path_name(), "Expected the real Brassport PIE world")
    yield from check_arrival(world, pawn, "DefaultArrival")
    require(len(actors(world, "ABEnvironmentController")) == 1, "Expected one Brassport environment controller")
    gate = check_boarding_threshold(world)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {}
    berth = (BOARDING_GATE[0] + 348, BOARDING_GATE[1], BOARDING_GATE[2])
    report["berth"] = yield from follow(world, pc, pawn, "boarding berth", berth, "BrassportLandingBerth.png")
    require(not pc.find_travel_exit(), "The arrival is inside the boarding trigger")
    outboard = (BOARDING_GATE[0] - 140, BOARDING_GATE[1], BOARDING_GATE[2])
    report["gangplank"] = yield from follow(world, pc, pawn, "outboard gangplank", outboard)
    yield from follow(world, pc, pawn, "boarding gate threshold", BOARDING_GATE)
    require(pc.find_travel_exit() == gate, "The return prompt did not appear inside the physical gateway")

    report["ramp_head"] = yield from follow(world, pc, pawn, "cargo ramp head", GANGWAY[0])
    report["ramp_mid"] = yield from follow(world, pc, pawn, "cargo ramp midpoint", GANGWAY[1], "BrassportLandingRamp.png")
    report["ramp_foot"] = yield from follow(world, pc, pawn, "cargo ramp foot", GANGWAY[2])
    require(report["ramp_head"]["feet_z_cm"] - report["ramp_foot"]["feet_z_cm"] > 315.0,
            "The cargo ramp did not descend from the gantry to the concourse")
    report["concourse"] = yield from follow(world, pc, pawn, "workers' concourse", (631, 147, 0),
                                            "BrassportLandingConcourse.png")
    report["cafe_door"] = yield from follow(world, pc, pawn, "café door", CAFE_DOOR)
    report["cafe"] = yield from follow(world, pc, pawn, "boiler log", LEDGER, "BrassportLandingCafe.png")

    marker, = [entry for entry in actors(world, "ABDiscoveryMarker")
               if str(entry.get_editor_property("discovery_id")) == DISCOVERY_ID]
    require(pc.find_discovery() == marker, "The arriving explorer cannot interact with the café ledger")
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and pc.has_discovered(DISCOVERY_ID), "The boiler log did not enter the journal")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The boiler log did not write its isolated save")
    report["discovery_saved"] = True
    (OUTPUT / "BrassportLandingPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_BRASSPORT_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundBrassportPIE_[0-9a-f]{32}", SLOT), "Supply a fresh isolated Brassport slot")
    require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The Brassport test save already exists")
    require(LEVELS.load_level(BRASSPORT), "Could not open the canon Brassport Landing map")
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
