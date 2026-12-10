"""Board at Zeppelin Station, walk Brassport and return with both journal entries in PIE."""

import json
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
from commission_zeppelin_ironreach import (
    ARRIVAL, BRASSPORT_ARRIVAL, GANGWAY_END, GATE_TAG, HATCH_TAG, INBOUND_ID, OUTBOUND_ID, STATION, STATION_ARRIVAL,
)
from commission_zeppelin_station import LANDMARKS


STATION_LEVEL = "L_ZeppelinStation"
BRASSPORT_LEVEL = "L_BrassportLanding"
PILOT_CHART = "eldervale.zeppelin.chart"
BOILER_LOG = "ironreach.brassport.boiler-log"
WEST = "Gamepad_FaceButton_Left"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().casefold().split()
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")


def mesh_name(player):
    skin = player[2].get_component_by_class(unreal.SkeletalMeshComponent)
    mesh = skin.get_skeletal_mesh_asset()
    return mesh.get_name() if mesh else ""


def clock_in(world):
    controller, = actors(world, "ABEnvironmentController")
    clock = controller.get_world_clock()
    require(clock is not None, "The environment did not bind the shared world clock")
    return clock


def hours(clock):
    return clock.get_day() * 24.0 + clock.get_hour()


def gate_in(world, exit_id):
    gate, = [actor for actor in actors(world, "ABTravelExit") if str(actor.get_editor_property("exit_id")) == exit_id]
    return gate


def route_shape(world):
    gates = {str(gate.get_editor_property("exit_id")) for gate in actors(world, "ABTravelExit")}
    require({"zeppelin.to-highcrest", "zeppelin.to-cabin", OUTBOUND_ID} <= gates, "An existing station exit was lost")
    return sorted(gates), len(actors(world, "ABTraversalLift"))


def walk(player, sample, name, *, predicate=None, tolerance=62):
    world, pc, pawn = player
    nav = unreal.WBLevelTools
    extent = unreal.Vector(55, 55, 153)
    first = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    last = nav.project_navigation_point(world, sample, extent)
    require(first is not None and last is not None and (last - sample).length2d() < 45,
            f"Recast did not project {name}")
    path = nav.find_navigation_path(pawn, first, last)
    require(path and path.is_valid() and not path.is_partial(), f"Recast did not connect {name}")
    length = path.get_path_length()
    unreal.log(f"AB_ZEPPELIN_IRONREACH_WALK {name} {length:.1f} cm")
    movement = pawn.get_editor_property("character_movement")
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, last)

    def reached():
        at = pawn.get_actor_location()
        return (movement.is_moving_on_ground() and abs(at.z - last.z - half_height) < 38 and
                ((at - last).length2d() < tolerance or (predicate is not None and predicate())))

    yield from wait_until(reached, 42, f"The player did not physically walk to {name}")
    pc.stop_movement()
    movement.stop_movement_immediately()
    yield from wait(world, .2)
    return round(length, 1), round(last.z, 1)


def discover(player, discovery_id):
    world, pc, _ = player
    marker, = [actor for actor in actors(world, "ABDiscoveryMarker")
               if str(actor.get_editor_property("discovery_id")) == discovery_id]
    length, floor = yield from walk(player, marker.get_actor_location(), discovery_id,
                                    predicate=lambda: pc.find_discovery() == marker)
    require(pc.find_discovery() == marker and not pc.has_discovered(discovery_id),
            f"The new journal interaction {discovery_id} was unavailable")
    before = pc.get_discovery_count()
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and str(pc.get_journal_selection()) == discovery_id and
            pc.has_discovered(discovery_id) and pc.get_discovery_count() == before + 1,
            f"The journal did not record {discovery_id}")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "The journal stopped field input after closing")
    return {"walk_cm": length, "floor_z_cm": floor}


def arrival(player, tag, gate_id, heading):
    world, pc, pawn = player
    saved = yield from check_arrival(world, pawn, tag)
    gate = gate_in(world, gate_id)
    point = gate.get_actor_location()
    direction = unreal.MathLibrary.get_forward_vector(pawn.get_actor_rotation())
    offset = pawn.get_actor_location() - point
    require(offset.x * heading >= 305 and offset.x * heading <= 450 and abs(offset.y) < 45 and
            direction.x * heading > .94 and pc.find_travel_exit() is None,
            f"{tag} did not face inward beyond its doorstep: {direction=}, {offset=}")
    saved["inward_depth_cm"] = round(offset.x * heading, 1)
    saved["heading_x"] = round(direction.x, 3)
    return saved, gate


def crossing(player, gate, outside, name):
    world, _, pawn = player
    inside = pawn.get_actor_location()
    length, floor = yield from walk(player, outside, f"{name} outside the gate", tolerance=60)
    center = gate.get_actor_location()
    require((pawn.get_actor_location().x - center.x) * (outside.x - center.x) > 0,
            f"The player did not physically pass through {name}")
    yield from walk(player, inside, f"{name} back through the gate")
    return {"gangway_path_cm": length, "floor_z_cm": floor}


def assert_party(player, representative, expected_mesh):
    require(str(player[1].get_field_representative()) == representative and mesh_name(player) == expected_mesh,
            "The isolated field representative or its actual mesh changed during travel")


def play():
    station = yield from wait_until(lambda: get_player(STATION_LEVEL), 150, "Zeppelin Station did not start in PIE")
    world, pc, pawn = station
    require("UEDPIE_" in world.get_path_name(), "Expected real PIE")
    initial = yield from check_arrival(world, pawn, "DefaultArrival")
    original_routes, original_lifts = route_shape(world)
    clock = clock_in(world)
    before = hours(clock)
    representative = str(pc.get_field_representative())
    expected_mesh = mesh_name(station)
    require(expected_mesh, "The field pawn did not start with a mesh")

    stairs_cm, gallery_floor = yield from walk(station, unreal.Vector(*LANDMARKS["stair_landing"]),
                                               "existing station stair landing")
    require(gallery_floor - initial["pawn_cm"][2] > 700, "The approach did not reach the original upper station deck")
    cabin_out = yield from depart(*station, "zeppelin.to-cabin", "E")
    cabin = yield from wait_until(lambda: get_player("L_ZeppelinCabin"), 150, "The passenger cabin no longer opens")
    cabin_out.update((yield from check_arrival(cabin[0], cabin[2], "ZeppelinCabin.FromStation")))
    require(clock_in(cabin[0]) == clock, "The passenger cabin replaced the shared clock")
    pilot = yield from discover(cabin, PILOT_CHART)
    cabin_back = yield from depart(*cabin, "zeppelin-cabin.to-station", WEST)
    station = yield from wait_until(lambda: get_player(STATION_LEVEL), 150, "The cabin did not return to the station")
    world, pc, pawn = station
    cabin_back.update((yield from check_arrival(world, pawn, "ZeppelinStation.FromCabin")))
    require(pc.has_discovered(PILOT_CHART), "The pilot's chart did not persist when disembarking")
    yield from walk(station, unreal.Vector(*ARRIVAL), "station boarding approach")
    if RENDERED:
        yield from capture(world, pc, "ZeppelinBrassportBoarding.png")
    out = yield from depart(*station, OUTBOUND_ID, "E")

    brassport = yield from wait_until(lambda: get_player(BRASSPORT_LEVEL), 150, "The station did not arrive at Brassport")
    world, pc, pawn = brassport
    out["arrival"], gate = yield from arrival(brassport, BRASSPORT_ARRIVAL, INBOUND_ID, 1)
    require(pc.has_discovered(PILOT_CHART), "Brassport lost the existing journal entry")
    yield from tap(world, pc, "J")
    require(pc.is_journal_open(), "The journal is unavailable in Ironreach")
    yield from wait(world, .08)
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "The Ironreach journal did not return control to the field")
    require(clock_in(world) == clock and hours(clock) >= before, "Ironreach replaced or reset the shared clock")
    assert_party(brassport, representative, expected_mesh)
    if RENDERED:
        out["arrival"]["camera"] = camera_framing(world, pawn, "Brassport arrival", height_range=(10, 76))
        yield from capture(world, pc, "BrassportArrivalFromZeppelin.png")
    return_point = gate.get_actor_location()
    out["threshold"] = yield from crossing(brassport, gate, return_point - unreal.Vector(145, 0, 0), "Brassport boarding")
    log = yield from discover(brassport, BOILER_LOG)
    require(out["threshold"]["floor_z_cm"] - log["floor_z_cm"] > 340,
            "The walk to the boiler log missed Brassport's elevated landing and cargo ramp")
    if RENDERED:
        yield from capture(world, pc, "BrassportBoilerLog.png")
    back = yield from depart(*brassport, INBOUND_ID, WEST)

    station = yield from wait_until(lambda: get_player(STATION_LEVEL), 150, "Brassport did not return to the station")
    world, pc, pawn = station
    back["arrival"], gate = yield from arrival(station, STATION_ARRIVAL, OUTBOUND_ID, -1)
    fixtures = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
    lintel, = [actor for actor in fixtures if actor.actor_has_tag(GATE_TAG)]
    hatch, = [actor for actor in fixtures if actor.actor_has_tag(HATCH_TAG)]
    require((lintel.get_actor_location() - gate.get_actor_location()).length2d() < 15,
            "The station's travel trigger was outside the framed gate")
    require(hatch.get_actor_location().x > GANGWAY_END[0] + 70 and
            str(hatch.static_mesh_component.get_collision_profile_name()) == "NoCollision",
            "The hatch must frame the far end without blocking the gangway")
    if RENDERED:
        back["arrival"]["camera"] = camera_framing(world, pawn, "station return", height_range=(12, 70))
        yield from capture(world, pc, "ZeppelinArrivalFromBrassport.png")
    back["threshold"] = yield from crossing(station, gate, unreal.Vector(*GANGWAY_END), "Zeppelin boarding")
    require(route_shape(world) == (original_routes, original_lifts), "The region trip changed existing station routes or lifts")
    require(pc.has_discovered(PILOT_CHART) and pc.has_discovered(BOILER_LOG), "The region trip lost a journal entry")
    require(clock_in(world) == clock and hours(clock) >= before + .025, "The world clock did not advance across the route")
    assert_party(station, representative, expected_mesh)
    route = {"rendered": RENDERED, "station_start": initial, "representative": representative, "mesh": expected_mesh,
             "existing_station_exits": original_routes, "existing_station_lifts": original_lifts,
             "station_stair_walk_cm": stairs_cm, "station_upper_floor_z_cm": gallery_floor, "cabin_out": cabin_out,
             "pilot_record": pilot, "cabin_back": cabin_back, "to_brassport": out, "brassport_journal_available": True,
             "boiler_log": log,
             "to_station": back, "world_hours_elapsed": round(hours(clock) - before, 5)}
    (OUTPUT / "ZeppelinIronreachPIE.json").write_text(json.dumps(route, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ZEPPELIN_IRONREACH_PIE_OK {route}")


def main():
    require(re.fullmatch(r"AetherboundZeppelinIronreachPIE_[0-9a-f]{32}", SLOT),
            "Provide an isolated AB_BUILDING_PIE_SAVE_SLOT")
    require(LEVELS.load_level(STATION), "Could not load Zeppelin Station")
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
