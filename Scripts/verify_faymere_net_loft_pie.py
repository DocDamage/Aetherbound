"""Walk into Faymere's net loft, visit the shop and unlock the hidden record."""

import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Tests"))
from commission_faymere_net_loft import (
    CLUE, COUNTER, DISTRICT, DOCK_ENTRY, DOCK_RETURN, INNER_START, LEVELS, LOFT_EXIT, MAP, PACKET, SECRET, WORK_BAY,
)
from verify_bellkeepers_undercroft_pie import approach, player_at, point, press
from verify_brassport_freight_office_pie import discovery_at, exit_at
from region_pie_helpers import OUTPUT, WORLDS, capture, wait_until


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"


def check_landing(pawn, expected):
    actual = point(pawn)
    assert (unreal.Vector(*actual) - unreal.Vector(*expected)).length2d() < 45, actual
    assert pawn.get_editor_property("character_movement").is_moving_on_ground(), actual


def check_music():
    log = os.environ.get("AB_SCORE_PIE_LOG")
    if not log:
        return
    report = Path(log).read_text(encoding="utf-8", errors="replace")
    tracks = re.findall(r"Music Moonfall_Kingdom/M_(\d+) scene=(\d+) start=([\d.]+)", report)
    shop = next(i for i, track in enumerate(tracks) if track[:2] == ("04", "2"))
    resumed_shop, secret, resumed_secret = tracks[shop + 1:shop + 4]
    assert resumed_shop[:2] == ("07", "0") and float(resumed_shop[2]) > 0.5, tracks
    assert secret[:2] == ("13", "9"), tracks
    assert resumed_secret[:2] == ("07", "0") and float(resumed_secret[2]) > float(resumed_shop[2]), tracks
    unreal.log(f"AB_FAYMERE_SCORE_OK resumed at {resumed_shop[2]} s after shopping and {resumed_secret[2]} s after discovery")


def verify(progress):
    controller, _ = yield from player_at(HOMETOWN)
    yield from wait_until(controller.is_field_selection_open, 6, "Could not choose the expedition's field leader")
    for _ in range(3):
        yield from press(controller, "Down")
    yield from press(controller, "Enter")
    assert str(controller.get_field_representative()) == "Panda"
    unreal.SystemLibrary.execute_console_command(WORLDS.get_game_world(), f"open {DISTRICT}", controller)
    controller, pawn = yield from player_at(DISTRICT)
    yield from approach(pawn, progress, "quay to net loft", [DOCK_RETURN, (-1470, 496, 0)])
    exit_at(controller, DOCK_ENTRY)
    yield from press(controller, "E")
    controller, pawn = yield from player_at(MAP)
    check_landing(pawn, INNER_START)
    assert str(controller.get_field_representative()) == "Panda"

    yield from approach(pawn, progress, "inside counter", [(20, -180, 0), COUNTER])
    yield from press(controller, "E")
    assert controller.is_move_input_ignored(), "The counter did not open its shop"
    yield from press(controller, "I")
    assert not controller.is_move_input_ignored(), "Closing the shop did not restore movement"
    if os.environ.get("AB_NET_LOFT_PREVIEW"):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        yield from capture(WORLDS.get_game_world(), controller, "FaymereNetLoft-Outfitter.png")

    yield from approach(pawn, progress, "concealed lid", [INNER_START, WORK_BAY, SECRET])
    assert not controller.find_discovery(), "The record appeared before the order board was read"
    yield from approach(pawn, progress, "order board", [WORK_BAY, (144, -24, 0), (-120, -23, 0)])
    discovery_at(controller, CLUE)
    yield from press(controller, "E")
    assert controller.has_discovered(CLUE)
    yield from press(controller, "J")
    yield from approach(pawn, progress, "unlocked lid", [(144, -24, 0), WORK_BAY, SECRET])
    discovery_at(controller, PACKET)
    yield from press(controller, "E")
    assert controller.has_discovered(PACKET)
    yield from press(controller, "J")
    if os.environ.get("AB_NET_LOFT_PREVIEW"):
        yield from capture(WORLDS.get_game_world(), controller, "FaymereNetLoft-RiggingBay.png")

    yield from approach(pawn, progress, "net loft to quay", [WORK_BAY, INNER_START, (140, -219, 0)])
    exit_at(controller, LOFT_EXIT)
    yield from press(controller, "E")
    controller, pawn = yield from player_at(DISTRICT)
    check_landing(pawn, DOCK_RETURN)
    assert str(controller.get_field_representative()) == "Panda"
    assert controller.has_discovered(CLUE) and controller.has_discovered(PACKET)
    check_music()
    unreal.log(f"AB_FAYMERE_NET_LOFT_PIE_OK shop, hidden record and return at {point(pawn)}")


if __name__ == "__main__":
    slot = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
    assert slot.startswith("AetherboundFaymereNetLoftPIE_")
    assert not unreal.GameplayStatics.does_save_game_exist(slot, 0)
    assert LEVELS.load_level(HOMETOWN)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    progress = {}
    operation = verify(progress)
    deadline = time.monotonic() + 100

    def tick(_):
        if operation.gi_running:
            return
        try:
            assert time.monotonic() < deadline, f"Net loft PIE timed out at {progress}"
            next(operation)
            return
        except StopIteration:
            pass
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(callback)
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    callback = unreal.register_slate_post_tick_callback(tick)
    LEVELS.editor_request_begin_play()
