"""Walk the wreck gangway and cargo hold, then verify the hidden ledger survives travel."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, WORLDS, actors, camera_framing, capture, check_arrival, command, get_player, require, tap, wait, wait_until,
)
from eldervale_discoveries_pie import interact_with_discovery
from highcrest_castle_pie import walk
from verify_bellkeepers_undercroft_pie import press
from commission_nerathis_survey_hold import (
    CLUE, HATCH, HOLD_DOOR, HOLD_EXIT, HOLD_TAG, LANDING, LANDING_EXIT, LANDING_TAG, MAP, POCKET, PUMP, SECRET,
)


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
SAVE_SLOT = "AetherboundSurveyHoldPIE"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
AUDIO_LOG = Path(os.environ["AB_SURVEY_HOLD_AUDIO_LOG"])


def heard_after(offset, cue):
    def heard():
        with AUDIO_LOG.open("rb") as log:
            log.seek(offset)
            return cue.encode("utf-8") in log.read()

    yield from wait_until(heard, 9, f"Missing Survey Hold audio cue {cue}")


def cross(player, at, exit_id, package, tag):
    approach, _ = yield from walk(*player, at)
    world, pc, _ = player
    gate, = [item for item in actors(world, "ABTravelExit") if str(item.get_editor_property("exit_id")) == exit_id]
    yield from wait_until(lambda: pc.find_travel_exit() == gate, 8, f"{exit_id} did not have an interaction prompt")
    yield from press(pc, "E")
    arrived = yield from wait_until(lambda: get_player(package.rsplit("/", 1)[-1]), 105, f"Could not use {exit_id}")
    yield from check_arrival(arrived[0], arrived[2], tag)
    unreal.log(f"AB_SURVEY_HOLD_TRAVEL {exit_id} to {tag} via {approach['path_cm']:.0f} cm")
    return arrived


def check_lid(world, opened):
    state, = [actor for actor in actors(world, "ABDiscoveryPresentation")
              if str(actor.get_editor_property("discovery_id")) == SECRET]
    closed_lid, = state.get_editor_property("before_discovery")
    removed_lid, = state.get_editor_property("after_discovery")
    require(state.is_after_discovery() == opened and closed_lid.get_editor_property("hidden") == opened
            and removed_lid.get_editor_property("hidden") != opened, "The strongbox lid is in the wrong state")


def play():
    world, pc, _ = yield from wait_until(lambda: get_player("L_CoastalHometown"), 120, "Hometown did not start")
    yield from wait_until(pc.is_field_selection_open, 8, "Missing character selection")
    yield from wait(world, 0.5)
    yield from tap(world, pc, "Gamepad_FaceButton_Bottom")
    yield from wait_until(lambda: not pc.is_field_selection_open(), 10, "Could not confirm the representative")
    command(world, pc, f"open {LANDING}")
    landing = yield from wait_until(lambda: get_player("L_WreckLanding"), 110, "Wreck Landing did not load")
    yield from check_arrival(landing[0], landing[2], "DefaultArrival")
    if RENDERED:
        yield from walk(*landing, (-1530, 326, 0))
        yield from capture(landing[0], landing[1], "SurveyHoldGangway.png")
    audio_offset = AUDIO_LOG.stat().st_size
    hold = yield from cross(landing, HATCH, LANDING_EXIT, MAP, HOLD_TAG)
    yield from heard_after(audio_offset, "Music Tideborn/M_10 scene=0")
    world, pc, pawn = hold
    check_lid(world, False)
    shelter, = actors(world, "ABEnvironmentController")
    require(shelter.get_rain_amount() == 0, "The sheltered hold played outdoor rain")

    lower_walk, _ = yield from walk(*hold, POCKET)
    require(lower_walk["feet_z_cm"] < -90, "The player did not reach the lower deck")
    marker, = [actor for actor in actors(world, "ABDiscoveryMarker")
               if str(actor.get_editor_property("discovery_id")) == SECRET]
    require(pc.find_discovery() != marker and not pc.has_discovered(SECRET), "The ledger was available without the pump clue")
    yield from walk(*hold, PUMP)
    yield from wait(world, 0.4)
    camera_framing(world, pawn, "Survey Hold pump", height_range=(10, 52))
    if RENDERED:
        emitters = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.NiagaraActor)
        require(any(actor.get_component_by_class(unreal.NiagaraComponent).is_active() for actor in emitters),
                "The dust motes under the hull breach did not activate")
        yield from capture(world, pc, "SurveyHoldPump.png")
    yield from interact_with_discovery(hold, CLUE, "E")
    check_lid(world, False)
    audio_offset = AUDIO_LOG.stat().st_size
    yield from interact_with_discovery(hold, SECRET, "E")
    yield from heard_after(audio_offset, "Music Tideborn/M_13 scene=9")
    yield from heard_after(audio_offset, "Effect Objects/S_fx_impact_one_shot_interactive_object_open_chest_")
    check_lid(world, True)
    if RENDERED:
        yield from capture(world, pc, "SurveyHoldStrongbox.png")

    landing = yield from cross(hold, HOLD_DOOR, HOLD_EXIT, LANDING, LANDING_TAG)
    require(landing[1].has_discovered(CLUE) and landing[1].has_discovered(SECRET), "Returning ashore lost the findings")
    hold = yield from cross(landing, HATCH, LANDING_EXIT, MAP, HOLD_TAG)
    check_lid(hold[0], True)
    require(hold[1].has_discovered(SECRET), "The reopened room lost its journal entry")
    unreal.log("AB_SURVEY_HOLD_PIE_OK both hatches, navigable cargo ramp, locked ledger and persistent open strongbox")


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


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Run with the {SAVE_SLOT} test slot")
if unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SAVE_SLOT, 0), "Could not reset the dedicated Survey Hold save")
require(LEVELS.load_level(HOMETOWN), "Could not open Coastal Hometown")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
