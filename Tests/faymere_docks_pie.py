"""Play the Faymere docks round trip through real field movement and interactions."""

import json
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, tap, wait,
    wait_until,
)
from commission_faymere_docks import FAYMERE, GATE_TAG, LEDGER, ROUTE, gate_basis, path_length


FERRY_TALLY = "eldervale.faymere.ferry"
OLD_EXITS = {"faymere.to-whisperwood", "faymere.to-overworld", "faymere.to-highcrest"}
WEST = "Gamepad_FaceButton_Left"
RENDERED = "-abcapturefaymeredocks" in unreal.SystemLibrary.get_command_line().casefold().split()


def position(player, label, sample):
    world, pc, pawn = player
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 160)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    finish = nav.project_navigation_point(world, sample, extent)
    require(start is not None and finish is not None and (finish - sample).length2d() < 55,
            f"Recast missed {label}")
    path = nav.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"Recast could not reach {label}")
    unreal.log(f"AB_FAYMERE_DOCKS_WALK {label} {path.get_path_length():.1f} cm")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    yield from wait_until(lambda: (pawn.get_actor_location() - finish).length2d() < 110 and
                          abs(pawn.get_actor_location().z - finish.z - 94) < 55,
                          28, f"Field pawn stopped before {label} at {finish}")
    pc.stop_movement()
    movement = pawn.get_editor_property("character_movement")
    movement.stop_movement_immediately()
    yield from wait(world, 0.26)
    require(movement.is_moving_on_ground(), f"The pawn is airborne at {label}")
    return {"walk_cm": round(path.get_path_length(), 1), "floor_z_cm": round(finish.z, 1)}


def read_marker(player, discovery_id, key):
    world, pc, _ = player
    marker, = [marker for marker in actors(world, "ABDiscoveryMarker")
               if str(marker.get_editor_property("discovery_id")) == discovery_id]
    yield from position(player, discovery_id, marker.get_actor_location())
    require(pc.find_discovery() == marker, f"The field prompt for {discovery_id} was unavailable")
    before = pc.get_discovery_count()
    yield from tap(world, pc, key)
    require(pc.is_journal_open() and str(pc.get_journal_selection()) == discovery_id and
            pc.has_discovered(discovery_id) and pc.get_discovery_count() == before + 1,
            f"The journal did not record {discovery_id}")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "The journal did not return control to the field")


def assert_village(world):
    routes = {str(gate.get_editor_property("exit_id")) for gate in actors(world, "ABTravelExit")}
    require(OLD_EXITS | {"faymere.to-docks"} <= routes, f"Missing existing Faymere exits: {OLD_EXITS - routes}")
    starts = [str(start.get_editor_property("player_start_tag"))
              for start in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)]
    require("Waystation.faymere" in starts and len(actors(world, "ABWaystation")) == 1,
            "The Faymere waystation or its named checkpoint was lost")
    return sorted(routes)


def verify_weather(world, clock):
    controller, = actors(world, "ABEnvironmentController")
    require(controller.get_world_clock() == clock, "Travel replaced the shared world clock")
    require(controller.get_weather() == unreal.ABWeather.RAIN, "Faymere's morning rain did not carry to the docks")
    return controller


def inspect_entrance(player, gate_id, preview):
    world, pc, pawn = player
    gate, = [gate for gate in actors(world, "ABTravelExit") if str(gate.get_editor_property("exit_id")) == gate_id]
    meshes = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
    left, right, lintel = [next(actor for actor in meshes if actor.actor_has_tag(f"{GATE_TAG}{tag}"))
                            for tag in ("Left", "Right", "Lintel")]
    center = gate.get_actor_location()
    opening = (left.get_actor_location() + right.get_actor_location()) / 2
    require((center - opening).length2d() <= 5 and (center - lintel.get_actor_location()).length2d() <= 5,
            f"{gate_id} was offset from its physical doorway")
    inward, side = gate_basis(gate.get_actor_rotation().yaw)
    pawn_position = pawn.get_actor_location()
    step = pawn_position - center
    depth = step.x * inward.x + step.y * inward.y
    lateral = step.x * side.x + step.y * side.y
    facing = unreal.MathLibrary.get_forward_vector(pawn.get_actor_rotation())
    require(300 <= depth <= 450 and abs(lateral) <= 10 and facing.x * inward.x + facing.y * inward.y >= .95,
            f"{gate_id} did not land directly inside the entrance facing inward: pawn {pawn_position}, facing {facing}")
    require(pc.find_travel_exit() is None, f"{gate_id} arrived inside its return trigger")
    distance = path_length(world, pawn_position, center)
    require(distance is not None and 300 <= distance <= 495, f"{gate_id} cannot return directly: {distance} cm")
    yield from wait(world, .45)
    framing = camera_framing(world, pawn, gate_id, height_range=(12, 50))
    if RENDERED:
        yield from capture(world, pc, preview)
    outside = yield from position(player, f"Outside {gate_id}", center - inward * 205)
    outside_depth = pawn.get_actor_location() - center
    require(outside_depth.x * inward.x + outside_depth.y * inward.y < -80,
            f"Pawn could not physically walk through {gate_id}")
    yield from position(player, f"Inside {gate_id}", pawn_position)
    return {"arrival_depth_cm": round(depth, 1), "reverse_walk_cm": round(distance, 1),
            "doorway_crossing_cm": outside["walk_cm"], **framing}


def play():
    village = yield from wait_until(lambda: get_player("L_Faymere"), 150, "Faymere did not start in PIE")
    world, pc, pawn = village
    require("UEDPIE_" in world.get_path_name(), "Expected a real PIE world")
    start = yield from check_arrival(world, pawn, "DefaultArrival")
    old_routes = assert_village(world)
    weather, = actors(world, "ABEnvironmentController")
    clock = weather.get_world_clock()
    clock.set_hour(9.5)
    verify_weather(world, clock)
    yield from read_marker(village, FERRY_TALLY, "E")
    outbound = yield from depart(world, pc, pawn, "faymere.to-docks", "E")

    waterfront = yield from wait_until(lambda: get_player("L_FaymereDocks"), 150, "The docks trail did not travel")
    world, pc, pawn = waterfront
    outbound.update((yield from check_arrival(world, pawn, "FaymereDocks.FromFaymere")))
    controller = verify_weather(world, clock)
    require(controller.get_rain_amount() >= .99, "The waterfront did not start with rain active")
    require(pc.has_discovered(FERRY_TALLY) and not pc.has_discovered(LEDGER), "Outbound travel lost Faymere's discovery")
    outbound["entrance"] = yield from inspect_entrance(waterfront, "faymere-docks.to-faymere",
                                                       "FaymereDocksEntranceFromRoad.png")
    route = {}
    for label, xyz in ROUTE:
        stats = yield from position(waterfront, label, unreal.Vector(*xyz))
        if label in ("Market", "North pier", "Ledger overlook", "Ferry landing"):
            stats.update(camera_framing(world, pawn, label, height_range=(12, 50)))
        route[label] = stats
        if label == "Ledger overlook":
            if RENDERED:
                yield from capture(world, pc, "FaymereRiverDocksRain.png")
            yield from read_marker(waterfront, LEDGER, "E")
        if RENDERED and label == "Ferry landing":
            controller.preview_weather(unreal.ABWeather.CLEAR)
            yield from wait_until(lambda: controller.get_rain_amount() < .01, 30, "The clear preview kept raining")
            yield from capture(world, pc, "FaymereRiverDocksClear.png")
    require(route["Market"]["floor_z_cm"] - route["Lower quay"]["floor_z_cm"] >= 110,
            "The player missed the ferry stairs onto the lower deck")
    require(9.5 < clock.get_hour() < 12, "The shared clock jumped while exploring the docks")
    inbound = yield from depart(world, pc, pawn, "faymere-docks.to-faymere", WEST)

    village = yield from wait_until(lambda: get_player("L_Faymere"), 150, "The trail did not return to Faymere")
    world, pc, pawn = village
    inbound.update((yield from check_arrival(world, pawn, "Faymere.FromDocks")))
    verify_weather(world, clock)
    require(assert_village(world) == old_routes and pc.get_discovery_count() == 2 and
            all(pc.has_discovered(entry) for entry in (LEDGER, FERRY_TALLY)),
            "The round trip lost an existing route or a recorded discovery")
    inbound["entrance"] = yield from inspect_entrance(village, "faymere.to-docks", "FaymereVillageEntranceFromDocks.png")
    report = {"rendered": RENDERED, "starting_village": start, "outbound": outbound, "waterfront_route": route,
              "return": inbound, "preserved_routes": old_routes, "journal_entries": [FERRY_TALLY, LEDGER],
              "weather_continuity": "Rain", "hour_after_round_trip": round(clock.get_hour(), 2)}
    (OUTPUT / "FaymereDocksPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_FAYMERE_DOCKS_PIE_OK {report}")


def main():
    require(LEVELS.load_level(FAYMERE), "Could not open Faymere")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    OUTPUT.mkdir(parents=True, exist_ok=True)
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
