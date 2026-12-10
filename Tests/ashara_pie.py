"""Walk Ashara in both directions and record all fifteen side-space discoveries."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brassport_landing_pie import follow
from coastal_party_pie import approach
from region_pie_helpers import LEVELS, OUTPUT, actors, capture, check_arrival, depart, get_player, require, tap, wait, wait_until
from commission_ashara import ARRIVAL_DEPTH, REGIONS


SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
BOUNDARIES = os.environ.get("AB_ASHARA_BOUNDARIES") == "1"
WEST = "Gamepad_FaceButton_Left"


def nav_arrival(player, tag, side):
    world, pc, pawn = player
    starts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
    marker, = [start for start in starts if str(start.get_editor_property("player_start_tag")) == tag]
    movement = pawn.get_editor_property("character_movement")
    yield from wait_until(lambda: movement.is_moving_on_ground() and
                          unreal.WBLevelTools.project_navigation_point(world, pawn.get_actor_location(), unreal.Vector(65, 65, 175)),
                          115, f"{tag} did not land on Recast")
    pos = pawn.get_actor_location()
    offset = (pos - marker.get_actor_location()).length2d()
    yaw_error = abs((pawn.get_actor_rotation().yaw - marker.get_actor_rotation().yaw + 180) % 360 - 180)
    require(offset < 1.0 and yaw_error < 2.0 and not pc.find_travel_exit(), f"{tag} missed its named landing or heading")
    posts = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor, f"Ashara.{side}.Gate.Post")
    require(len(posts) == 2, f"{tag} has no physical matching arch")
    first, second = [post.get_actor_location() for post in posts]
    center = (first + second) / 2
    crossing = (pos - center).length2d()
    require(abs(crossing - ARRIVAL_DEPTH) < 4.0, f"{tag} is away from its paired gate: {crossing:.1f} cm")
    return {"arrival_tag": tag, "xy_error_cm": offset, "heading_error_deg": yaw_error,
            "gate_inboard_cm": crossing}


def get_clock(player):
    controllers = actors(player[0], "ABEnvironmentController")
    require(len(controllers) == 1, f"{player[0].get_name()} has multiple weather/clock controllers")
    clock = controllers[0].get_world_clock()
    require(clock is not None, f"{player[0].get_name()} did not initialize its clock")
    return clock


def transfer(player, source_key, target_key, target_tag, level, key):
    exit_id = f"{source_key}.to-{target_key}"
    travel = yield from depart(*player, exit_id, key)
    destination = yield from wait_until(lambda: get_player(level), 155, f"{exit_id} did not open {level}")
    return destination, {"exit_id": exit_id, "walk_cm": travel["approach_cm"], "expected_arrival": target_tag}


def read_site(player, region, site, *, screenshot=False):
    world, pc, pawn = player
    key = f"ashara.{region.key}.{site.key}"
    marker, = [actor for actor in actors(world, "ABDiscoveryMarker") if str(actor.get_editor_property("discovery_id")) == key]
    route = yield from approach(world, pc, pawn, marker.get_actor_location(), lambda: pc.find_discovery() == marker)
    require(not pc.has_discovered(key), f"{key} was present before this visit")
    if RENDERED and screenshot:
        yield from wait(world, .52)
        yield from capture(world, pc, f"Ashara{region.tag}.png")
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and pc.has_discovered(key), f"{key} did not write into the journal")
    yield from wait(world, .11)
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), f"Journal did not restore movement at {site.name}")
    return {"discovery": key, "walk_cm": route}


def cross_outer(worlds_clock, player, index, neighbor_key, neighbor_tag, neighbor_side, key):
    region = REGIONS[index]
    outward_tag = f"{neighbor_tag}.From{region.tag}"
    inward_tag = f"{region.tag}.From{neighbor_tag}"
    neighbor, outward = yield from transfer(player, region.key, neighbor_key, outward_tag, f"L_{neighbor_tag}", key)
    outward.update((yield from check_arrival(neighbor[0], neighbor[2], outward_tag)))
    require(get_clock(neighbor) == worlds_clock, f"{neighbor_tag} broke the shared world clock")
    player, inward = yield from transfer(neighbor, neighbor_key, region.key, inward_tag, f"L_{region.tag}", "E" if key == WEST else WEST)
    inward.update((yield from nav_arrival(player, inward_tag, neighbor_side)))
    require(get_clock(player) == worlds_clock, f"Returning to {region.name} replaced the clock")
    return player, [outward, inward]


def play():
    first = REGIONS[0]
    player = yield from wait_until(lambda: get_player(f"L_{first.tag}"), 200, "Ashara did not open in real PIE")
    require("UEDPIE_" in player[0].get_path_name(), "Expected a real Ashara PIE world")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    clock = get_clock(player)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {"outbound_edges": [], "return_edges": [], "side_spaces": {}, "outside_boundaries": {}}
    if BOUNDARIES:
        player, report["outside_boundaries"]["underdeep"] = yield from cross_outer(clock, player, 0, "deepway-gate", "DeepwayGate", "West", "E")
    visited = []
    for i, region in enumerate(REGIONS):
        route = []
        for j, site in enumerate(region.sites):
            entry = yield from read_site(player, region, site, screenshot=j == 1 and i != 4)
            route.append(entry)
            visited.append(entry["discovery"])
        report["side_spaces"][region.key] = route
        if i == 4:
            report["crossing_camera"] = yield from follow(*player, "Sunspire bridge", (35, 0, 0), "AsharaSunspireCrossing.png")
        if i < len(REGIONS) - 1:
            next_region = REGIONS[i + 1]
            tag = f"{next_region.tag}.From{region.tag}"
            player, travel = yield from transfer(player, region.key, next_region.key, tag, f"L_{next_region.tag}", "E" if i % 2 == 0 else WEST)
            travel.update((yield from nav_arrival(player, tag, "West")))
            report["outbound_edges"].append(travel)
            require(get_clock(player) == clock and all(player[1].has_discovered(key) for key in visited),
                    f"{next_region.name} lost the journal or clock on arrival")
    if BOUNDARIES:
        player, report["outside_boundaries"]["verdanth"] = yield from cross_outer(clock, player, len(REGIONS) - 1,
                                                                                 "canopy-road", "CanopyRoad", "East", WEST)
    for i in range(len(REGIONS) - 1, 0, -1):
        current, previous = REGIONS[i], REGIONS[i - 1]
        tag = f"{previous.tag}.From{current.tag}"
        player, travel = yield from transfer(player, current.key, previous.key, tag, f"L_{previous.tag}", WEST if i % 2 == 0 else "E")
        travel.update((yield from nav_arrival(player, tag, "East")))
        report["return_edges"].append(travel)
        require(get_clock(player) == clock and all(player[1].has_discovered(key) for key in visited),
                f"Returning to {previous.name} lost a discovery or clock")
    require(len(visited) == 15 and unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "Ashara did not save all fifteen optional spaces")
    report["saved_discoveries"] = len(visited)
    (OUTPUT / "AsharaPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ASHARA_PIE_OK regions={len(REGIONS)} discoveries={len(visited)} boundaries={BOUNDARIES}")


def main():
    require(re.fullmatch(r"AetherboundAsharaPIE_[0-9a-f]{32}", SLOT), "Use a fresh isolated Ashara slot")
    require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The Ashara session has an old save")
    require(LEVELS.load_level(REGIONS[0].map), "Unable to load Dustgate Pass")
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
    try:
        main()
    except Exception:
        unreal.log_error(traceback.format_exc())
        unreal.SystemLibrary.quit_editor()
