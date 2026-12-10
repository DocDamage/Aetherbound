"""Walk Verdanth in PIE, read every discovery, and return through the paired thresholds."""

import json
import os
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, camera_framing, check_arrival, command, depart, get_player, require, tap, wait, wait_until
from verdanth_layout import CANOPY, DISTRICTS, SALTWIND, SUNSPIRE, WATCH, discovery_id


OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve()/"Verdanth"
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
EXTERNAL = os.environ.get("AB_VERDANTH_PIE_EXTERNAL") == "1"
RENDER = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
NAV = unreal.WBLevelTools
NAV_EXTENT = unreal.Vector(63, 63, 165)


def identify(world, kind, field, value):
    matches = [actor for actor in actors(world, kind) if str(actor.get_editor_property(field)) == value]
    require(len(matches) == 1, f"Expected one {value}, found {len(matches)}")
    return matches[0]


def floor_to(player, at, ready):
    world, pc, pawn = player
    movement = pawn.get_editor_property("character_movement")
    start = NAV.project_navigation_point(world, pawn.get_actor_location(), NAV_EXTENT)
    goal = NAV.project_navigation_point(world, at, NAV_EXTENT)
    require(start is not None and goal is not None, f"No Verdanth navigation at {at}")
    path = NAV.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial(), f"Disconnected detour at {at}")
    if not ready():
        unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
        deadline = time.monotonic()+38
        while not (ready() and movement.is_moving_on_ground()):
            require(time.monotonic() < deadline,
                    f"Could not walk to {at} from {start}. Pawn is at {pawn.get_actor_location()}")
            yield
    pc.stop_movement()
    movement.stop_movement_immediately()
    require(movement.is_moving_on_ground(), f"Pawn airborne at {at}")
    return round(path.get_path_length())


def at_court(player, coordinates):
    target = unreal.Vector(*coordinates)
    pawn = player[2]
    half = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    pelvis = target+unreal.Vector(0, 0, half)

    def ready():
        return (pawn.get_actor_location()-pelvis).length2d() < 65 and abs(pawn.get_actor_location().z-pelvis.z) < 28

    return (yield from floor_to(player, pelvis, ready))


def read(player, identifier):
    world, pc, pawn = player
    marker = identify(world, "ABDiscoveryMarker", "discovery_id", identifier)
    walked = yield from floor_to(player, marker.get_actor_location(), lambda: pawn.is_overlapping_actor(marker))
    require(pc.find_discovery() == marker, f"Reached {identifier}, but this build did not make it interactive")
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and pc.has_discovered(identifier) and str(pc.get_journal_selection()) == identifier,
            f"{identifier} did not enter the journal through its in-world marker")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "Journal did not close")
    return walked


def transfer(player, origin, destination):
    exit_id = origin.exit_to(destination)
    at = destination.from_place(origin)
    walk = yield from depart(*player, exit_id, "E")
    target = yield from wait_until(lambda: get_player(f"L_{destination.key}"), 120, f"{exit_id} did not load")
    arrival = yield from check_arrival(target[0], target[2], at)
    start = identify_player_start(target[0], at)
    delta = (target[2].get_actor_rotation().yaw-start.get_actor_rotation().yaw+180) % 360-180
    require(abs(delta) < 5 and arrival["offset_cm"] < 1 and target[1].find_travel_exit() is None,
            f"{at} did not arrive facing into the trail and outside the return trigger")
    unreal.log(f"AB_VERDANTH_TRAVEL_OK {exit_id} → {at}")
    return target, {"exit_id": exit_id, **walk, **arrival, "heading_error_degrees": round(abs(delta), 2)}


def identify_player_start(world, at):
    matches = [start for start in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
               if str(start.get_editor_property("player_start_tag")) == at]
    require(len(matches) == 1, f"Expected one arrival at {at}")
    return matches[0]


def shot(player, name):
    world, pc, pawn = player
    yield from wait(world, .35)
    framing = camera_framing(world, pawn, name, height_range=(16, 69))
    if RENDER:
        path = OUTPUT/f"{name}.png"
        command(world, pc, f'HighResShot 1280x720 filename="{path.as_posix()}"')
        yield from wait(world, .65)
        yield from wait_until(path.is_file, 12, f"Missing PIE preview for {name}")
    return framing


def speed(player):
    player[2].get_editor_property("character_movement").set_editor_property("max_walk_speed", 910)


def run():
    report = {"discoveries": {}, "travel": [], "previews": {}}

    def write():
        (OUTPUT/"PIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")

    player = yield from wait_until(lambda: get_player(f"L_{CANOPY.key}"), 65, "Canopy Road did not open in PIE")
    require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "Verdanth test slot must begin empty")
    speed(player)
    if EXTERNAL:
        player, entry = yield from transfer(player, CANOPY, SUNSPIRE)
        report["travel"].append(entry)
        player, entry = yield from transfer(player, SUNSPIRE, CANOPY)
        report["travel"].append(entry)
    for i, district in enumerate(DISTRICTS):
        speed(player)
        for j, side in enumerate(district.side_areas):
            identifier = discovery_id(district, side)
            before = yield from at_court(player, district.main[side.connects[0]])
            entry_walk = yield from read(player, identifier)
            require(entry_walk >= 700, f"{side.title} is not a meaningful detour from its junction")
            if j == 1:
                report["previews"][district.place.key] = yield from shot(player, district.place.key)
            departure = yield from at_court(player, district.main[side.connects[1]])
            previous = {"junction_walk_cm": before, "into_detour_cm": entry_walk, "out_of_detour_cm": departure}
            report["discoveries"][identifier] = previous
            unreal.log(f"AB_VERDANTH_DISCOVERY_OK {identifier} {previous}")
            write()
        if i+1 < len(DISTRICTS):
            player, entry = yield from transfer(player, district.place, DISTRICTS[i+1].place)
            report["travel"].append(entry)
            write()
    if EXTERNAL:
        player, entry = yield from transfer(player, WATCH, SALTWIND)
        report["travel"].append(entry)
        player, entry = yield from transfer(player, SALTWIND, WATCH)
        report["travel"].append(entry)
    for i in range(len(DISTRICTS)-1, 0, -1):
        speed(player)
        player, entry = yield from transfer(player, DISTRICTS[i].place, DISTRICTS[i-1].place)
        report["travel"].append(entry)
        write()
    require(len(report["discoveries"]) == 15 and len(report["travel"]) == (12 if EXTERNAL else 8), "Verdanth coverage incomplete")
    require(all(player[1].has_discovered(entry) for entry in report["discoveries"]), "Round-trip travel lost discoveries")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "Verdanth discoveries were never written to a save")
    report["all_saved_after_return"] = True
    write()
    unreal.log(f"AB_VERDANTH_PIE_OK {len(report['discoveries'])} discoveries and {len(report['travel'])} arrivals")


def main():
    require(SLOT.startswith("AetherboundVerdanthPIE_"), "Use an isolated AetherboundVerdanthPIE_ save slot")
    require(LEVELS.load_level(CANOPY.path), "Could not open Canopy Road")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = run()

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
