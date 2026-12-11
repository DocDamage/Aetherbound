"""Walk Ridgehold Forge in PIE, claim the reserve and reopen both doors."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, WORLDS, actors, camera_framing, capture, check_arrival, command, get_player, require, tap, wait, wait_until,
)
from eldervale_discoveries_pie import interact_with_discovery
from highcrest_castle_pie import walk
from verify_bellkeepers_undercroft_pie import press
from commission_ridgehold_forge import (
    ANVIL_AISLE, COURT_DOOR, COURT_TAG, DELIVERY_DOOR, DELIVERY_TAG, HATCH_DOOR, HATCH_IN, HATCH_OUT, HOLD,
    MAIN_DOOR, MAIN_IN, MAIN_OUT, MAIN_TAG, MAP, RESERVE, RESERVE_AT, RESERVE_TAG, TALLY,
)

SAVE_SLOT = "AetherboundRidgeholdForgePIE"
HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def scene(world, key):
    return next(actor for actor in actors(world, "ABDiscoveryPresentation")
                if str(actor.get_editor_property("discovery_id")) == key)


def check_panel(world, key, opened):
    state = scene(world, key)
    barriers = state.get_editor_property("collision_before_discovery")
    require(state.is_after_discovery() == opened and barriers, f"{key} has the wrong discovery state")
    require(all(actor.get_editor_property("hidden") == opened and actor.get_actor_enable_collision() != opened
                for actor in barriers), f"{key} has the wrong cover or collision state")
    require(all(actor.get_editor_property("hidden") != opened for actor in state.get_editor_property("after_discovery")),
            f"{key} showed its concealed furnishings at the wrong time")


def approach_exit(player, at, identifier):
    world, pc, _ = player
    path, _ = yield from walk(*player, at)
    gate, = [actor for actor in actors(world, "ABTravelExit") if str(actor.get_editor_property("exit_id")) == identifier]
    yield from wait_until(lambda: pc.find_travel_exit() == gate, 8, f"{identifier} did not expose its interaction")
    return path


def cross(player, at, identifier, destination, arrival, key="E"):
    approach = yield from approach_exit(player, at, identifier)
    yield from press(player[1], key)
    next_player = yield from wait_until(lambda: get_player(destination.rsplit("/", 1)[-1]), 95,
                                        f"{identifier} did not open {destination}")
    landed = yield from check_arrival(next_player[0], next_player[2], arrival)
    return next_player, {"walk": approach, "arrival": landed}


def open_reserve(player):
    world, pc, _ = player
    reserve, = [actor for actor in actors(world, "ABOpeningGathering")
                if str(actor.get_editor_property("story_discovery")) == RESERVE]
    yield from walk(*player, RESERVE_AT)
    yield from tap(world, pc, "E")
    yield from wait_until(lambda: reserve.is_open_for(pc), 8, "The watch reserve coffer did not open")
    yield from tap(world, pc, "Gamepad_FaceButton_Bottom")
    yield from wait_until(lambda: reserve.is_completed() and pc.has_discovered(RESERVE), 8, "The coffer did not award the reserve")
    require(str(reserve.get_editor_property("reward_gear")) == "frostheim.oathguard", "Wrong watch reserve reward")
    save_path = Path(unreal.Paths.project_saved_dir()) / "SaveGames" / f"{SAVE_SLOT}.sav"
    token = "frostheim.oathguard"
    payload = save_path.read_bytes()
    require(token.encode() in payload or token.encode("utf-16-le") in payload, "The watch mail was not written to the save")


def verify():
    world, pc, _ = yield from wait_until(lambda: get_player("L_CoastalHometown"), 100, "Could not start the hometown")
    yield from wait_until(pc.is_field_selection_open, 8, "The player selection did not open")
    yield from wait(world, .5)
    yield from tap(world, pc, "Gamepad_FaceButton_Bottom")
    yield from wait_until(lambda: not pc.is_field_selection_open() and str(pc.get_field_representative()) == "DragonMaster",
                          12, "Could not choose DragonMaster for the Forge visit")
    command(world, pc, f"open {HOLD}")
    court = yield from wait_until(lambda: get_player("L_Ridgehold"), 100, "Ridgehold did not load")
    check_panel(court[0], RESERVE, False)
    yield from approach_exit(court, DELIVERY_DOOR, HATCH_IN)
    yield from tap(court[0], court[1], "E")
    yield from wait(court[0], .55)
    require(WORLDS.get_game_world() == court[0], "The delivery hatch was usable before the bolt was released")

    forge, front_in = yield from cross(court, COURT_DOOR, MAIN_IN, MAP, MAIN_TAG)
    world, pc, pawn = forge
    check_panel(world, TALLY, False)
    check_panel(world, RESERVE, False)
    shelter, = actors(world, "ABEnvironmentController")
    require(shelter.get_rain_amount() == 0, "Outdoor weather entered the forge")
    forge_walk, _ = yield from walk(*forge, ANVIL_AISLE)
    yield from wait(world, .55)
    framing = camera_framing(world, pawn, "Forge working aisle", height_range=(16, 72))
    if RENDERED:
        emitters = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.NiagaraActor)
        require(any(actor.get_component_by_class(unreal.NiagaraComponent).is_active() for actor in emitters),
                "The furnace fire was inactive")
        yield from capture(world, pc, "RidgeholdForgeWorkFloorReviewed.png")

    tally = yield from interact_with_discovery(forge, TALLY, "E")
    check_panel(world, TALLY, True)
    check_panel(world, RESERVE, False)
    yield from open_reserve(forge)
    check_panel(world, RESERVE, True)
    yield from wait(world, .55)
    if RENDERED:
        yield from capture(world, pc, "RidgeholdForgeWatchReserveReviewed.png")

    court, rear_out = yield from cross(forge, HATCH_DOOR, HATCH_OUT, HOLD, DELIVERY_TAG)
    check_panel(court[0], RESERVE, True)
    report_reload = {"tally": court[1].has_discovered(TALLY), "reserve": court[1].has_discovered(RESERVE)}
    require(all(report_reload.values()), "The reserve discovery was lost on return to Ridgehold")
    forge, rear_in = yield from cross(court, DELIVERY_DOOR, HATCH_IN, MAP, RESERVE_TAG, "Gamepad_FaceButton_Left")
    check_panel(forge[0], TALLY, True)
    check_panel(forge[0], RESERVE, True)
    court, front_out = yield from cross(forge, MAIN_DOOR, MAIN_OUT, HOLD, COURT_TAG)
    require(court[1].has_discovered(RESERVE), "The main door lost the reserve discovery")
    report = {"front_entry": front_in, "working_aisle": forge_walk, "tally": tally, "camera": framing,
              "delivery_exit": rear_out, "delivery_entry": rear_in, "front_exit": front_out,
              "persisted": report_reload, "reward": "frostheim.oathguard"}
    (OUTPUT / "RidgeholdForgePIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_RIDGEHOLD_FORGE_PIE_OK working forge, concealed reserve, gear reward and both persistent routes")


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
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Run with the {SAVE_SLOT} save slot")
if unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SAVE_SLOT, 0), "Could not reset the dedicated forge test save")
require(LEVELS.load_level(HOMETOWN), "Could not open the starting village")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
