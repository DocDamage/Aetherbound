"""Walk the Keep's kitchen route and unlock its return stair through normal PIE input."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eldervale_discoveries_pie import interact_with_discovery
from highcrest_castle_pie import walk
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, command, depart, get_player, require, tap, wait,
    wait_until,
)
from commission_highcrest_service_wing import (
    ACCOUNT, ACCOUNT_DESK, BUTTERY, COUNCIL_TAG, DOCKET, EAST_TAG, GALLERY_TAG, KEEP, KEEP_COUNCIL, KEEP_GALLERY,
    WEST_TAG, WING_COUNCIL, WING_GALLERY,
)


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
SAVE_SLOT = "AetherboundHighcrestServiceWingPIE"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def cross(player, exit_id, level, arrival, key="E"):
    approach = yield from depart(*player, exit_id, key)
    landed = yield from wait_until(lambda: get_player(level), 95, f"{exit_id} did not open {level}")
    grounded = yield from check_arrival(landed[0], landed[2], arrival)
    return landed, {**approach, **grounded}


def check_panel(world, journal_id, open_state):
    state, = [actor for actor in actors(world, "ABDiscoveryPresentation")
              if str(actor.get_editor_property("discovery_id")) == journal_id]
    reveal, = state.get_editor_property("collision_before_discovery")
    require(state.is_after_discovery() == open_state and reveal.get_editor_property("hidden") == open_state
            and reveal.get_actor_enable_collision() != open_state, f"{journal_id} did not update the door")


def verify():
    world, pc, _ = yield from wait_until(lambda: get_player("L_CoastalHometown"), 120, "Could not start the journey")
    yield from wait_until(pc.is_field_selection_open, 8, "The field representative selector did not open")
    yield from wait(world, .5)
    yield from tap(world, pc, "Gamepad_FaceButton_Bottom")
    yield from wait_until(lambda: not pc.is_field_selection_open() and str(pc.get_field_representative()) == "DragonMaster",
                          12, "Could not start the journey as DragonMaster")
    command(world, pc, f"open {KEEP}")
    keep = yield from wait_until(lambda: get_player("L_HighcrestKeep"), 105, "The Keep did not open")
    check_panel(keep[0], ACCOUNT, False)
    wing, gallery_in = yield from cross(keep, KEEP_GALLERY, "L_HighcrestServiceWing", WEST_TAG)
    check_panel(wing[0], DOCKET, False)
    check_panel(wing[0], ACCOUNT, False)
    keep, gallery_out = yield from cross(wing, WING_GALLERY, "L_HighcrestKeep", GALLERY_TAG)
    wing, _ = yield from cross(keep, KEEP_GALLERY, "L_HighcrestServiceWing", WEST_TAG, "Gamepad_FaceButton_Left")
    world, pc, pawn = wing
    shelter, = actors(world, "ABEnvironmentController")
    require(shelter.get_rain_amount() == 0, "Outdoor rain reached the service wing")
    slate, _ = yield from walk(world, pc, pawn, (-548, 432, 0))
    tableau = {}
    yield from wait(world, .65)
    tableau["kitchen"] = camera_framing(world, pawn, "Kitchen", height_range=(17, 72))
    if RENDERED:
        fire = [actor.get_component_by_class(unreal.NiagaraComponent)
                for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.NiagaraActor)]
        require(any(emitter.is_active() and emitter.get_asset().get_name() == "NS_Fire_System" for emitter in fire),
                "The kitchen hearth VFX did not start")
        yield from capture(world, pc, "HighcrestServiceWingKitchenReviewed.png")

    docket = yield from interact_with_discovery(wing, DOCKET, "E")
    check_panel(world, DOCKET, True)
    check_panel(world, ACCOUNT, False)
    buttery, _ = yield from walk(world, pc, pawn, BUTTERY)
    yield from wait(world, .65)
    tableau["buttery"] = camera_framing(world, pawn, "Buttery", height_range=(17, 72))
    if RENDERED:
        yield from capture(world, pc, "HighcrestServiceWingButteryReviewed.png")

    account = yield from interact_with_discovery(wing, ACCOUNT, "E")
    require(abs(pawn.get_actor_location().z - ACCOUNT_DESK[2] - 88) < 24 and
            pawn.get_editor_property("character_movement").is_moving_on_ground(),
            "The player did not reach the lower cellar on foot")
    check_panel(world, ACCOUNT, True)
    yield from wait(world, .65)
    tableau["vault"] = camera_framing(world, pawn, "Account cellar", height_range=(17, 72))
    if RENDERED:
        yield from capture(world, pc, "HighcrestServiceWingCellarReviewed.png")
    keep, council_out = yield from cross(wing, WING_COUNCIL, "L_HighcrestKeep", COUNCIL_TAG)
    check_panel(keep[0], ACCOUNT, True)
    wing, council_in = yield from cross(keep, KEEP_COUNCIL, "L_HighcrestServiceWing", EAST_TAG)
    check_panel(wing[0], DOCKET, True)
    check_panel(wing[0], ACCOUNT, True)
    require(wing[1].has_discovered(DOCKET) and wing[1].has_discovered(ACCOUNT),
            "The steward's docket or the ration book disappeared on reload")
    keep, final_return = yield from cross(wing, WING_GALLERY, "L_HighcrestKeep", GALLERY_TAG)
    require(keep[1].has_discovered(ACCOUNT), "Returning to the Gallery lost the ration book")
    report = {"gallery_in": gallery_in, "gallery_out": gallery_out, "kitchen_path": slate, "buttery_path": buttery,
              "docket": docket, "ration_book": account, "council_out": council_out, "council_in": council_in,
              "final_gallery_return": final_return, "camera_framing": tableau}
    (OUTPUT / "HighcrestServiceWingPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_HIGHCREST_SERVICE_WING_PIE_OK both doors, workrooms, cellar and persistent stair unlock")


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


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Run the test with {SAVE_SLOT}")
if unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SAVE_SLOT, 0), "Could not reset the test save")
OUTPUT.mkdir(parents=True, exist_ok=True)
require(LEVELS.load_level(HOMETOWN), "Could not open Coastal Hometown")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
