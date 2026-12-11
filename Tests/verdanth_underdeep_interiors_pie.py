"""Walk the Rainmarket and Lantern Camp interiors through their real doorways in PIE."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, check_arrival, command, depart, get_player, require, tap, wait, wait_until


ROOT = "/Game/Aetherbound/World"
MARKET = f"{ROOT}/Verdanth/Rainmarket/L_Rainmarket"
CAMP = f"{ROOT}/Underdeep/LanternCamp/L_LanternCamp"
CAMP_CLUE = "underdeep.lantern-camp.bunk-roll"
DYEBOARD = "rainmarket.dyehouse.batch-board"
DYE_RECORD = "rainmarket.dyehouse.flood-marks"
DRY_RECORD = "underdeep.lantern-dry-room.watch-token"


def walk(world, pc, pawn, target, ready, label):
    nav = unreal.WBLevelTools
    extent = unreal.Vector(70, 70, 160)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    finish = nav.project_navigation_point(world, target, extent)
    require(start is not None and finish is not None, f"Recast could not project {label}")
    path = nav.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"Incomplete route to {label}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    try:
        yield from wait_until(ready, 32, f"Could not reach {label}")
    except AssertionError as error:
        raise AssertionError(f"{error}. Pawn {pawn.get_actor_location()}, destination {finish}") from error
    pc.stop_movement()


def find(world, actor_kind, key, field):
    item, = [actor for actor in actors(world, actor_kind) if str(actor.get_editor_property(field)) == key]
    return item


def read(world, pc, pawn, key):
    marker = find(world, "ABDiscoveryMarker", key, "discovery_id")
    yield from walk(world, pc, pawn, marker.get_actor_location(), lambda: pc.find_discovery() == marker, key)
    yield from tap(world, pc, "E")
    require(pc.has_discovered(key), f"{key} was not saved")
    yield from tap(world, pc, "J")


def preview(world, pc, pawn, filename):
    if output := os.environ.get("AB_INTERIORS_PREVIEWS"):
        outlook = unreal.Vector(110, 48, 91)
        yield from walk(world, pc, pawn, outlook, lambda: (pawn.get_actor_location() - outlook).length2d() < 48, "workshop view")
        destination = Path(output) / filename
        command(world, pc, f'HighResShot 1280x720 filename="{destination.as_posix()}"')
        yield from wait(world, 0.9)


def verify():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Rainmarket"), 100, "Rainmarket did not start")
    require(not any(pc.has_discovered(key) for key in (CAMP_CLUE, DYEBOARD, DYE_RECORD, DRY_RECORD)),
            "The test slot already contains workshop discoveries")
    if os.environ.get("AB_INTERIORS_PREVIEWS"):
        require(str(pc.get_field_representative()) == "Panda", "Use a fresh Panda loadout fixture for the previews")
    yield from depart(world, pc, pawn, "rainmarket.to-dyehouse", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_RainmarketDyehouse"), 80, "Dyehouse did not load")
    yield from check_arrival(world, pawn, "Dyehouse.FromRainmarket")
    hidden = find(world, "ABDiscoveryMarker", DYE_RECORD, "discovery_id")
    yield from walk(world, pc, pawn, hidden.get_actor_location(), lambda: pawn.is_overlapping_actor(hidden), DYE_RECORD)
    require(pc.find_discovery() != hidden, "The sample chest was available before reading the batch board")
    yield from read(world, pc, pawn, DYEBOARD)
    yield from read(world, pc, pawn, DYE_RECORD)
    yield from preview(world, pc, pawn, "Rainmarket-Dyehouse.png")
    yield from depart(world, pc, pawn, "dyehouse.to-rainmarket", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Rainmarket"), 80, "Dyers' Court did not load")
    yield from check_arrival(world, pawn, "Rainmarket.FromDyehouse")
    require(pc.has_discovered(DYE_RECORD), "The sample chest entry disappeared on return")
    unreal.log("AB_RAINMARKET_DYEHOUSE_PIE_OK doorway round trip and concealed flood samples")

    command(world, pc, f"open {CAMP}")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_LanternCamp"), 80, "Lantern Camp did not load")
    exterior = find(world, "ABTravelExit", "lantern-camp.to-dry-room", "exit_id")
    state = find(world, "ABDiscoveryPresentation", CAMP_CLUE, "discovery_id")
    yield from walk(world, pc, pawn, exterior.get_actor_location(), lambda: pc.find_travel_exit() == exterior, "concealed door")
    yield from tap(world, pc, "E")
    require(WORLDS.get_game_world() == world and not state.is_after_discovery(), "The door opened before reading the bunk roll")
    yield from read(world, pc, pawn, CAMP_CLUE)
    require(state.is_after_discovery(), "The bunk roll did not reveal its door")
    yield from depart(world, pc, pawn, "lantern-camp.to-dry-room", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_LanternDryRoom"), 80, "The Dry Room did not load")
    yield from check_arrival(world, pawn, "DryRoom.FromLanternCamp")
    yield from read(world, pc, pawn, DRY_RECORD)
    yield from preview(world, pc, pawn, "Lantern-Camp-Dry-Room.png")
    yield from depart(world, pc, pawn, "lantern-dry-room.to-lantern-camp", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_LanternCamp"), 80, "The Resting Bay did not load")
    yield from check_arrival(world, pawn, "LanternCamp.FromDryRoom")
    require(pc.has_discovered(CAMP_CLUE) and pc.has_discovered(DRY_RECORD) and pc.has_discovered(DYE_RECORD),
            "Journal entries did not persist between interiors and regions")
    require(find(world, "ABDiscoveryPresentation", CAMP_CLUE, "discovery_id").is_after_discovery(), "The return door concealed itself again")
    unreal.log("AB_LANTERN_DRY_ROOM_PIE_OK entrance unlock, doorway round trip and saved night watch slip")


def tick(_):
    if operation.gi_running:
        return
    try:
        next(operation)
        return
    except StopIteration:
        unreal.log("AB_VERDANTH_UNDERDEEP_INTERIORS_PIE_OK")
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


slot = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
require(slot.startswith("AetherboundNewInteriorsPIE_"), "Use a fresh slot dedicated to the new interiors test")
require(LEVELS.load_level(MARKET), "Could not open Rainmarket")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
