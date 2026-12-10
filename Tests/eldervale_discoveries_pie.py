"""Walk Eldervale's discovery trail, then reload its journal from the save slot."""

import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, capture, check_arrival, depart, get_player, require, tap, wait, wait_until,
)
from commission_eldervale_discoveries import LANDMARKS

SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RELOAD_ONLY = os.environ.get("AB_ELDERVALE_DISCOVERY_RELOAD_ONLY") == "1"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
ELDERBOOM = LANDMARKS[0].level
TRAIL = tuple(landmark.id for landmark in LANDMARKS[:4])
ALL = {landmark.id for landmark in LANDMARKS}
WEST = "Gamepad_FaceButton_Left"
VIEW = "Gamepad_Special_Left"


def interact_with_discovery(player, discovery_id, key):
    world, pc, pawn = player
    marker, = [actor for actor in actors(world, "ABDiscoveryMarker")
               if str(actor.get_editor_property("discovery_id")) == discovery_id]
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 170)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    target = nav.project_navigation_point(world, marker.get_actor_location(), extent)
    require(start is not None and target is not None, f"No walkable approach for {discovery_id}")
    path = nav.find_navigation_path(pawn, start, target)
    require(path and path.is_valid() and not path.is_partial(), f"Disconnected discovery {discovery_id}")
    distance = path.get_path_length()
    unreal.AIHelperLibrary.simple_move_to_location(pc, target)
    yield from wait_until(lambda: pc.find_discovery() == marker, 45, f"The player could not reach {discovery_id}")
    unreal.log(f"Reached discovery {discovery_id} via {distance:.0f} cm of Recast path")
    pc.stop_movement()
    pawn.get_editor_property("character_movement").stop_movement_immediately()
    old_count = pc.get_discovery_count()
    was_found = pc.has_discovered(discovery_id)
    yield from tap(world, pc, key)
    require(pc.is_journal_open() and str(pc.get_journal_selection()) == discovery_id,
            f"The discovery did not open its journal entry {discovery_id}")
    require(pc.has_discovered(discovery_id) and pc.get_discovery_count() == old_count + int(not was_found),
            f"The discovery count was wrong after reading {discovery_id}")
    if RENDERED:
        yield from capture(world, pc, discovery_id.replace(".", "-") + ".png")
    yield from tap(world, pc, VIEW if key == WEST else "J")
    require(not pc.is_journal_open(), "The journal did not close")
    return {"id": discovery_id, "path_cm": round(distance, 1), "reread": was_found}


def travel(player, exit_id, target_map, start_tag, key):
    previous_count = player[1].get_discovery_count()
    walked = yield from depart(*player, exit_id, key)
    next_player = yield from wait_until(lambda: get_player(target_map), 150, f"{exit_id} did not open {target_map}")
    arrived = yield from check_arrival(next_player[0], next_player[2], start_tag)
    require(next_player[1].get_discovery_count() == previous_count, f"Travel lost discoveries at {exit_id}")
    require(next_player[1].has_visited_building("elderboom.inn"), "Travel lost a pre-existing building visit")
    unreal.log(f"Traveled through {exit_id} to {start_tag}")
    return next_player, {"exit": exit_id, **walked, **arrived}


def trail_progress(pc, count):
    require(pc.get_eldervale_trail_total() == len(TRAIL) and pc.get_eldervale_trail_count() == count,
            f"The main trail has the wrong progress. Expected {count}, got {pc.get_eldervale_trail_count()}.")


def visit_inn(player, *, set_lamp):
    world, pc, pawn = player
    door, = [actor for actor in actors(world, "ABBuildingDoor")
             if str(actor.get_editor_property("building_id")) == "elderboom.inn"]
    # Use the existing tavern fixture for legacy save-state coverage.
    require(pawn.set_actor_location(door.get_actor_location(), False, True), "Could not begin at the inn")
    yield from wait(world, .22)
    require(pc.find_building_door() == door, "The inn interaction is unavailable")
    yield from tap(world, pc, "E")
    lamp = yield from wait_until(lambda: next(iter(actors(world, "ABRoomLamp")), None), 18, "The inn did not load")
    yield from wait(world, .25)
    exit_door, = [actor for actor in actors(world, "ABBuildingDoor")
                  if actor.get_editor_property("interior_exit")]
    require(pc.has_visited_building("elderboom.inn"), "The inn visit was not recorded")

    def approach(target_actor, found):
        limit = time.monotonic() + 16
        while found() != target_actor:
            require(time.monotonic() < limit, f"The player could not reach {target_actor}")
            delta = target_actor.get_actor_location() - pawn.get_actor_location()
            delta.z = 0
            if delta.length() > 1:
                pawn.add_movement_input(delta / delta.length(), 1.0)
            yield

    if set_lamp:
        require(lamp.is_lit(), "The fresh inn lamp should be on")
        yield from approach(lamp, pc.find_interior_lamp)
        yield from tap(world, pc, "E")
    require(not lamp.is_lit(), "The inn lamp did not keep its saved setting")
    yield from approach(exit_door, pc.find_building_door)
    yield from tap(world, pc, WEST)
    yield from wait_until(lambda: not actors(world, "ABRoomLamp"), 18, "The inn did not unload")


def check_saved_state(pc):
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The isolated exploration save was not written")
    require(pc.get_discovery_count() == len(ALL) and all(pc.has_discovered(item) for item in ALL),
            "The controller does not contain the exact seven discoveries")


def check_journal_on_load(player):
    world, pc, pawn = player
    check_saved_state(pc)
    trail_progress(pc, len(TRAIL))
    yield from tap(world, pc, VIEW)
    require(pc.is_journal_open() and str(pc.get_journal_selection()) == TRAIL[0], "View did not open the journal")
    yield from tap(world, pc, "PageDown")
    require(str(pc.get_journal_selection()) == TRAIL[1], "Page Down did not advance the journal")
    yield from tap(world, pc, "Gamepad_LeftShoulder")
    require(str(pc.get_journal_selection()) == TRAIL[0], "Left Shoulder did not turn back")
    if RENDERED:
        yield from capture(world, pc, "EldervaleJournalComplete.png")
        require((OUTPUT / "EldervaleJournalComplete.png").is_file(), "The journal capture was not saved")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "J did not close the journal")
    yield from visit_inn(player, set_lamp=False)
    result = {"trail": len(TRAIL), "unique_discoveries": len(ALL), "inn_visited": True, "inn_lamp_lit": False}
    (OUTPUT / "EldervaleDiscoveryReload.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def play():
    player = yield from wait_until(lambda: get_player("L_Elderboom"), 180, "Elderboom did not start")
    require("UEDPIE_" in player[0].get_path_name(), "Expected the real project in PIE")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    if RELOAD_ONLY:
        yield from check_journal_on_load(player)
        unreal.log("AB_ELDERVALE_DISCOVERY_RELOAD_OK")
        return

    trail_progress(player[1], 0)
    yield from tap(player[0], player[1], "J")
    require(player[1].is_journal_open() and str(player[1].get_journal_selection()) == TRAIL[0],
            "The fresh journal did not show the first clue")
    yield from tap(player[0], player[1], "Gamepad_RightShoulder")
    require(str(player[1].get_journal_selection()) == TRAIL[1], "Right Shoulder did not turn the clue page")
    yield from tap(player[0], player[1], VIEW)
    require(not player[1].is_journal_open(), "The clue journal did not close")
    yield from visit_inn(player, set_lamp=True)

    first = yield from interact_with_discovery(player, TRAIL[0], "E")
    duplicate = yield from interact_with_discovery(player, TRAIL[0], WEST)
    require(duplicate["reread"], "Rereading the same marker did not preserve its identity")
    discoveries = [first, duplicate]
    legs = []
    for count, (outbound, map_name, arrival, discovery_id) in enumerate((
        ("elderboom.to-whisperwood", "L_Whisperwood", "Whisperwood.FromElderboom", TRAIL[1]),
        ("whisperwood.to-faymere", "L_Faymere", "Faymere.FromWhisperwood", TRAIL[2]),
        ("faymere.to-highcrest", "L_Highcrest", "Highcrest.FromFaymere", TRAIL[3]),
    ), 2):
        player, leg = yield from travel(player, outbound, map_name, arrival, "E" if count % 2 else WEST)
        legs.append(leg)
        discoveries.append((yield from interact_with_discovery(player, discovery_id, "E" if count % 2 else WEST)))
        trail_progress(player[1], count)

    for index, (outbound, level, arrival, discovery_id) in enumerate((
        ("highcrest.to-crownfall", "L_Crownfall", "Crownfall.FromHighcrest", ""),
        ("crownfall.to-catacombs", "L_ForgottenCatacombs", "Catacombs.FromCrownfall", LANDMARKS[4].id),
        ("catacombs.to-crownfall", "L_Crownfall", "Crownfall.FromCatacombs", ""),
        ("crownfall.to-highcrest", "L_Highcrest", "Highcrest.FromCrownfall", ""),
        ("highcrest.to-castle", "L_HighcrestCastle", "HighcrestCastle.FromHighcrest", ""),
        ("highcrest-castle.to-keep", "L_HighcrestKeep", "HighcrestKeep.FromCastle", LANDMARKS[5].id),
        ("highcrest-keep.to-castle", "L_HighcrestCastle", "HighcrestCastle.FromKeep", ""),
        ("highcrest-castle.to-highcrest", "L_Highcrest", "Highcrest.FromCastle", ""),
        ("highcrest.to-zeppelin", "L_ZeppelinStation", "ZeppelinStation.FromHighcrest", ""),
        ("zeppelin.to-cabin", "L_ZeppelinCabin", "ZeppelinCabin.FromStation", LANDMARKS[6].id),
        ("zeppelin-cabin.to-station", "L_ZeppelinStation", "ZeppelinStation.FromCabin", ""),
    )):
        key = WEST if index % 2 else "E"
        player, leg = yield from travel(player, outbound, level, arrival, key)
        legs.append(leg)
        if discovery_id:
            discoveries.append((yield from interact_with_discovery(player, discovery_id, key)))
            trail_progress(player[1], len(TRAIL))

    check_saved_state(player[1])
    report = {"rendered": RENDERED, "trail": player[1].get_eldervale_trail_count(),
              "unique_discoveries": player[1].get_discovery_count(), "discoveries": discoveries,
              "travel": legs, "legacy_building_state_retained": True}
    (OUTPUT / "EldervaleDiscoveriesPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ELDERVALE_DISCOVERY_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundDiscoveriesPIE_[0-9a-f]{32}", SLOT), "Supply an isolated discovery save slot")
    if RELOAD_ONLY:
        require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "Run the route before testing its saved journal")
    else:
        require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The isolated slot already exists")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(ELDERBOOM), "Could not open the Elderboom start map")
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
