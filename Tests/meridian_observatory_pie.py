"""Walk Meridian's rail and observatory thresholds with the normal gameplay camera."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brassport_landing_pie import follow
from region_pie_helpers import LEVELS, OUTPUT, actors, check_arrival, get_player, require, tap, wait, wait_until
from commission_meridian_observatory import (
    ARRIVAL, ARRIVAL_TAG, CAR_VESTIBULE, CHAMBER, CHART, DISCOVERY_ID, DOOR, EXIT_ID, GATE, MERIDIAN,
    RETURN_TAG, STAIR_FOOT, STAIR_HEAD, STAIR_MID, TELESCOPE,
)


SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")


def verify_thresholds(world):
    gate, = [item for item in actors(world, "ABTravelExit") if str(item.get_editor_property("exit_id")) == EXIT_ID]
    require(str(gate.get_editor_property("destination_start")) == RETURN_TAG, "Meridian uses the wrong return arrival")
    posts = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor, "Meridian.Boarding.Post")
    require(len(posts) == 2, "The boarding interaction has no defined gateway")
    positions = [unreal.SystemLibrary.get_component_bounds(post.static_mesh_component)[0] for post in posts]
    require(((positions[0] + positions[1]) / 2 - gate.get_actor_location()).length2d() < 6,
            "The rail transfer trigger is outside the physical threshold")
    starts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
    start, = [item for item in starts if str(item.get_editor_property("player_start_tag")) == ARRIVAL_TAG]
    delta = start.get_actor_location() - gate.get_actor_location()
    require(350 <= delta.x <= 370 and abs(delta.y) < 8 and abs(start.get_actor_rotation().yaw) < 3,
            "The named arrival does not face inland just inside the return gate")
    return gate


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_MeridianObservatory"), 180, "Meridian did not start")
    require("UEDPIE_" in world.get_path_name(), "Expected the real Meridian PIE world")
    yield from check_arrival(world, pawn, "DefaultArrival")
    require(len(actors(world, "ABEnvironmentController")) == 1, "Expected one Meridian environment controller")
    gate = verify_thresholds(world)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {}
    report["train_arrival_approach"] = yield from follow(world, pc, pawn, "train arrival", ARRIVAL, "MeridianRailArrival.png")
    require(not pc.find_travel_exit(), "The inboard arrival starts in the return zone")
    yield from follow(world, pc, pawn, "outbound boarding threshold", GATE)
    require(pc.find_travel_exit() == gate, "The Stormrail return prompt did not appear at the boarding threshold")
    report["train_vestibule"] = yield from follow(world, pc, pawn, "railcar vestibule", CAR_VESTIBULE,
                                                   "MeridianStormrailCar.png")
    require(not pc.find_travel_exit(), "The boarding trigger extends into the stopped railcar")
    yield from follow(world, pc, pawn, "inbound boarding threshold", GATE)
    require(pc.find_travel_exit() == gate, "The same boarding threshold is unavailable from the railcar")

    report["stair_foot"] = yield from follow(world, pc, pawn, "stair foot", STAIR_FOOT)
    report["stair_middle"] = yield from follow(world, pc, pawn, "observatory steps", STAIR_MID, "MeridianObservatorySteps.png")
    report["stair_head"] = yield from follow(world, pc, pawn, "stair head", STAIR_HEAD)
    require(report["stair_head"]["floor_z_cm"] - report["stair_foot"]["floor_z_cm"] > 110,
            "The stairs did not lift the explorer to the observatory terrace")
    report["observatory_door"] = yield from follow(world, pc, pawn, "main observatory door", DOOR)
    yield from follow(world, pc, pawn, "open observatory chamber", CHAMBER)
    require(len(unreal.GameplayStatics.get_all_actors_of_class_with_tag(
        world, unreal.StaticMeshActor, "Meridian.Telescope")) >= 5, "The observatory has no built telescope")
    report["telescope"] = yield from follow(world, pc, pawn, "telescope approach", TELESCOPE, "MeridianObservatoryChamber.png")
    report["chart"] = yield from follow(world, pc, pawn, "eclipse chart", CHART, "MeridianEclipseChart.png")
    marker, = [entry for entry in actors(world, "ABDiscoveryMarker")
               if str(entry.get_editor_property("discovery_id")) == DISCOVERY_ID]
    require(pc.find_discovery() == marker, "The eclipse chart cannot be read from its approach")
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and pc.has_discovered(DISCOVERY_ID), "The eclipse chart did not enter the journal")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The eclipse chart did not write its saved discovery")
    yield from wait(world, .1)
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "The journal did not return control")
    yield from follow(world, pc, pawn, "observatory exit", DOOR)
    yield from follow(world, pc, pawn, "descending stairs", STAIR_MID)
    yield from follow(world, pc, pawn, "return rail threshold", GATE)
    require(pc.find_travel_exit() == gate and pc.has_discovered(DISCOVERY_ID), "The return route lost the chart or its exit")
    report["chart_saved_and_returned"] = True
    (OUTPUT / "MeridianObservatoryPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_MERIDIAN_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundMeridianPIE_[0-9a-f]{32}", SLOT), "Supply a fresh isolated Meridian slot")
    require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The Meridian test save already exists")
    require(LEVELS.load_level(MERIDIAN), "Could not open the canonical Meridian map")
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
