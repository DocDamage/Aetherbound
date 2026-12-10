"""Exercise Meridian's story lock and every reciprocal rail-outpost transfer in PIE."""

import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, WORLDS, actors, check_arrival, depart, get_player, require, tap, wait, wait_until
from commission_far_side_route import (
    COUNCIL_ID, CREW_DIRECTIONS_ID, DISPATCHER_MESH, MECHANIC_MESH, MERIDIAN_GATE, OUTPOST_GATES, RAVINE_BRIDGE,
    RIDGE_FOOT, RIDGE_HEAD, ROUTE_GATES, basis,
)
from commission_ironreach_story import COUNCIL_PROMPT
from commission_meridian_observatory import DISCOVERY_ID, MERIDIAN
from ironreach_industry_pie import clock, discovery, photo, walk


SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
WEST = "Gamepad_FaceButton_Left"
SAFE_RIDGE_WALK = ((-245, -687, 0), (1265, -687, 0))


def get_gate(world, site):
    gate, = [a for a in actors(world, "ABTravelExit") if str(a.get_editor_property("exit_id")) == site.exit_id]
    beams = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor,
                                                                   f"FarSideGate.{site.exit_id}")
    require(len(beams) == 1 and (beams[0].get_actor_location() - gate.get_actor_location()).length2d() < 8,
            f"{site.label} does not put the travel trigger at the physical frame")
    return gate


def land(player, site, clock_ref):
    world, pc, pawn = player
    report = yield from check_arrival(world, pawn, site.local_tag)
    require(clock(world) == clock_ref and pc.has_discovered(COUNCIL_ID), f"Travel lost the world clock or party council")
    gate = get_gate(world, site)
    inward, perpendicular = basis(site.yaw)
    delta = pawn.get_actor_location() - gate.get_actor_location()
    actual = unreal.MathLibrary.get_forward_vector(pawn.get_actor_rotation())
    depth = inward.x * delta.x + inward.y * delta.y
    sidestep = perpendicular.x * delta.x + perpendicular.y * delta.y
    heading = actual.x * inward.x + actual.y * inward.y
    require(347 <= depth <= 395 and abs(sidestep) < 13 and heading > .94 and pc.find_travel_exit() is None,
            f"{site.local_tag} does not land safely inside its frame facing onward")
    report.update(inward_cm=round(depth, 2), heading_dot=round(heading, 3))
    return report


def cross_frame(player, site):
    world, _, pawn = player
    gate = get_gate(world, site)
    center = gate.get_actor_location()
    direction, _ = basis(site.yaw)
    outside = center - direction * 178
    first = yield from walk(player, outside, f"outside {site.label}", proximity=58)
    delta = pawn.get_actor_location() - center
    require(delta.x * direction.x + delta.y * direction.y < -84,
            f"The character did not walk through {site.label}")
    second = yield from walk(player, unreal.Vector(*site.arrival), f"inside {site.label}")
    return {"outward_cm": first["walk_cm"], "inward_cm": second["walk_cm"]}


def travel(player, exit_id, target, key):
    approach = yield from depart(*player, exit_id, key)
    arrived = yield from wait_until(lambda: get_player(target), 160, f"{exit_id} did not open {target}")
    return arrived, approach


def unlock_meridian(player):
    world, pc, pawn = player
    gate = get_gate(world, MERIDIAN_GATE)
    require(str(gate.get_editor_property("required_discovery")) == COUNCIL_ID and not pc.has_discovered(COUNCIL_ID),
            "Meridian should require the council in a fresh slot")
    yield from depart(*player, MERIDIAN_GATE.exit_id, "E")
    yield from wait(world, .5)
    require(get_player("L_MeridianObservatory") and not pc.has_discovered(COUNCIL_ID),
            "The Far-Side gate opened before the Meridian council")
    yield from discovery(player, DISCOVERY_ID)
    scene, = [scene for scene in actors(world, "ABOpeningGathering")
              if str(scene.get_editor_property("story_discovery")) == COUNCIL_ID]
    yield from walk(player, unreal.Vector(*COUNCIL_PROMPT), "Meridian telescope council",
                    prompt=lambda: pc.find_opening_gathering() == scene)
    require(pc.find_opening_gathering() == scene, "The council prompt is unavailable after reading the chart")
    yield from tap(world, pc, "E")
    require(scene.is_open_for(pc), "The Meridian party council did not open")
    pages = 0
    while scene.is_open_for(pc):
        require(pages < 12, "The Meridian council did not finish")
        pages += 1
        yield from wait(world, .08)
        yield from tap(world, pc, WEST if pages % 2 else "E")
    require(pc.has_discovered(COUNCIL_ID), "The party council did not save its unlock")
    return {"locked_before_council": True, "council_pages": pages}


def ridge_walk(player, reverse):
    if reverse:
        stops = (RIDGE_HEAD, RIDGE_FOOT, *reversed(SAFE_RIDGE_WALK), RAVINE_BRIDGE)
    else:
        stops = (RAVINE_BRIDGE, *SAFE_RIDGE_WALK, RIDGE_FOOT, RIDGE_HEAD)
    result = []
    for point in stops:
        result.append((yield from walk(player, unreal.Vector(*point), f"Ridge trail at x={point[0]}")))
        if not reverse and point == RAVINE_BRIDGE:
            yield from photo(player, "FarSideRouteRavineBridge")
    expected = result[0]["nav_floor_z_cm"] - result[-1]["nav_floor_z_cm"] if reverse else (
        result[-1]["nav_floor_z_cm"] - result[0]["nav_floor_z_cm"])
    require(175 < expected < 212, "The player did not traverse the authored 1.92 m outpost grade")
    return {"legs": result, "grade_rise_cm": round(expected, 1)}


def check_crew(world):
    actors_here = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.SkeletalMeshActor,
                                                                        "FarSideOutpost.Crew")
    meshes = {}
    for actor in actors_here:
        component = actor.get_component_by_class(unreal.SkeletalMeshComponent)
        model = component.get_skeletal_mesh_asset()
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        require(not actor.get_editor_property("hidden") and component.is_visible() and model and
                155 <= 2 * extent.z <= 200 and abs(center.z - extent.z) < 10,
                "The outpost crew is not a grounded, human-scale skeletal actor")
        meshes[model.get_path_name()] = round(2 * extent.z, 1)
    require(set(meshes) == {DISPATCHER_MESH, MECHANIC_MESH}, "The outpost could not render both local crew rigs")
    return meshes


def play():
    meridian = yield from wait_until(lambda: get_player("L_MeridianObservatory"), 160, "Meridian did not start")
    world, pc, pawn = meridian
    require("UEDPIE_" in world.get_path_name(), "Expected real PIE")
    yield from check_arrival(world, pawn, "DefaultArrival")
    retained = clock(world)
    start_hour = retained.get_hour()
    report = {"lock": (yield from unlock_meridian(meridian))}
    yield from walk(meridian, unreal.Vector(*MERIDIAN_GATE.arrival), "Meridian service gallery")
    yield from photo(meridian, "MeridianFarSideServiceGate")
    route, report["meridian_to_route"] = yield from travel(meridian, MERIDIAN_GATE.exit_id, "L_FarSideRoute", "E")
    report["meridian_to_route"]["arrival"] = yield from land(route, ROUTE_GATES[0], retained)
    report["route_west_frame"] = yield from cross_frame(route, ROUTE_GATES[0])
    report["outward_ridge"] = yield from ridge_walk(route, False)
    outpost, report["route_to_outpost"] = yield from travel(route, ROUTE_GATES[1].exit_id, "L_FarSideOutpost", WEST)
    report["route_to_outpost"]["arrival"] = yield from land(outpost, OUTPOST_GATES[0], retained)
    yield from photo(outpost, "FarSideOutpostArrival")
    report["outpost_ridge_frame"] = yield from cross_frame(outpost, OUTPOST_GATES[0])
    report["crew_rigs"] = check_crew(outpost[0])
    report["crew_directions"] = yield from discovery(outpost, CREW_DIRECTIONS_ID)
    yield from photo(outpost, "FarSideOutpostRailCrew")
    observatory, report["outpost_to_observatory"] = yield from travel(outpost, OUTPOST_GATES[1].exit_id,
                                                                   "L_FarSideObservatory", "E")
    report["outpost_to_observatory"]["arrival"] = yield from check_arrival(
        observatory[0], observatory[2], "FarSideObservatory.FromOutpost")
    require(observatory[1].has_discovered(CREW_DIRECTIONS_ID), "Crew directions disappeared in the observatory")
    outpost, report["observatory_to_outpost"] = yield from travel(observatory, "far-side-observatory.to-outpost",
                                                                   "L_FarSideOutpost", WEST)
    report["observatory_to_outpost"]["arrival"] = yield from land(outpost, OUTPOST_GATES[1], retained)
    report["outpost_observatory_frame"] = yield from cross_frame(outpost, OUTPOST_GATES[1])
    route, report["outpost_to_route"] = yield from travel(outpost, OUTPOST_GATES[0].exit_id, "L_FarSideRoute", "E")
    report["outpost_to_route"]["arrival"] = yield from land(route, ROUTE_GATES[1], retained)
    report["route_east_frame"] = yield from cross_frame(route, ROUTE_GATES[1])
    report["inward_ridge"] = yield from ridge_walk(route, True)
    meridian, report["route_to_meridian"] = yield from travel(route, ROUTE_GATES[0].exit_id, "L_MeridianObservatory", WEST)
    report["route_to_meridian"]["arrival"] = yield from land(meridian, MERIDIAN_GATE, retained)
    report["meridian_frame"] = yield from cross_frame(meridian, MERIDIAN_GATE)
    require(meridian[1].has_discovered(CREW_DIRECTIONS_ID) and start_hour < retained.get_hour(),
            "The final return lost the crew directions or stopped the shared clock")
    (OUTPUT / "FarSideRoutePIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_FAR_SIDE_ROUTE_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundFarSideRoutePIE_[0-9a-f]{32}", SLOT), "Provide a fresh isolated Far-Side GUID slot")
    require(LEVELS.load_level(MERIDIAN), "Could not load Meridian Observatory")
    OUTPUT.mkdir(parents=True, exist_ok=True)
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
        close_after = time.monotonic() + 3

        def close_editor(_):
            if WORLDS.get_game_world() or time.monotonic() < close_after:
                return
            unreal.unregister_slate_post_tick_callback(close_handle)
            unreal.SystemLibrary.quit_editor()

        close_handle = unreal.register_slate_post_tick_callback(close_editor)

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
