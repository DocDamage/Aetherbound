"""Walk both travel links and verify that the manifest permanently opens the records room."""

import os
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_brassport_freight_office import (
    ARCHIVE, BRASSPORT, DESK, INNER_ARRIVAL, INNER_DOOR, INNER_EXIT, LEVELS, MANIFEST, MAP,
    OUTER_ARRIVAL, OUTER_DOOR, OUTER_EXIT, RAIL, RECORDS,
)
from verify_bellkeepers_undercroft_pie import approach, player_at, point, press, walk


def exit_at(controller, key):
    exit_actor = controller.find_travel_exit()
    assert exit_actor and str(exit_actor.get_editor_property("exit_id")) == key, key


def discovery_at(controller, key):
    marker = controller.find_discovery()
    assert marker and str(marker.get_editor_property("discovery_id")) == key, key


def record_state(pawn):
    flags = unreal.GameplayStatics.get_all_actors_of_class(pawn, unreal.ABDiscoveryPresentation)
    return next(flag for flag in flags if str(flag.get_editor_property("discovery_id")) == MANIFEST)


def travel_test(progress):
    controller, pawn = yield from player_at(BRASSPORT)
    yield from approach(pawn, progress, "airship berth to the freight office",
                        [(-850, 0, 432), (-373, 0, 224), (30, 0, 0), (710, -245, 0),
                         (1520, -270, 0), (1940, -270, 0), OUTER_ARRIVAL, OUTER_DOOR])
    exit_at(controller, OUTER_EXIT)
    yield from press(controller, "E")

    controller, pawn = yield from player_at(MAP)
    landed = point(pawn)
    assert abs(landed[0] - INNER_ARRIVAL[0]) < 45 and abs(landed[1] - INNER_ARRIVAL[1]) < 45, landed
    assert not controller.has_discovered(MANIFEST)
    shutter = record_state(pawn)
    assert not shutter.is_after_discovery()
    yield from approach(pawn, progress, "loading shed to the locked shutter",
                        [(-249, -620, 0), (-249, 648, 0), (-407, 648, 0)])
    locked = time.monotonic() + .8
    while time.monotonic() < locked:
        assert not walk(pawn, ARCHIVE), "The locked shutter was walkable"
        yield
    assert point(pawn)[0] > -530, point(pawn)
    assert not controller.find_discovery(), "The records were reachable through a locked shutter"

    yield from approach(pawn, progress, "locked shutter to the manifest",
                        [(-246, 650, 0), (-242, -250, 0), DESK])
    discovery_at(controller, MANIFEST)
    yield from press(controller, "E")
    assert controller.has_discovered(MANIFEST), "Reading the manifest did not record the discovery"
    assert shutter.is_after_discovery(), "The discovery did not clear the iron shutter"
    yield from press(controller, "J")
    yield from approach(pawn, progress, "manifest to the hidden dispatches",
                        [(-239, -254, 0), (-245, 649, 0), ARCHIVE])
    discovery_at(controller, RECORDS)
    yield from press(controller, "E")
    assert controller.has_discovered(RECORDS)
    yield from press(controller, "J")

    yield from approach(pawn, progress, "records to the lowered rail lane",
                        [(-245, 648, 0), (-238, 417, 0), (483, 417, 0), RAIL])
    rail = point(pawn)
    assert 30 < landed[2] - rail[2] < 40, (landed, rail)
    yield from approach(pawn, progress, "rail lane back to the landing door",
                        [(481, 417, 0), (-256, 416, 0), (-246, -641, 0), (-580, -680, 0), INNER_DOOR])
    exit_at(controller, INNER_EXIT)
    yield from press(controller, "E")

    controller, pawn = yield from player_at(BRASSPORT)
    returned = point(pawn)
    assert abs(returned[0] - OUTER_ARRIVAL[0]) < 45 and abs(returned[1] - OUTER_ARRIVAL[1]) < 45, returned
    assert controller.has_discovered(MANIFEST) and controller.has_discovered(RECORDS)
    yield from approach(pawn, progress, "return arrival back to freight office", [OUTER_DOOR])
    exit_at(controller, OUTER_EXIT)
    yield from press(controller, "E")
    controller, pawn = yield from player_at(MAP)
    assert record_state(pawn).is_after_discovery()
    assert controller.has_discovered(MANIFEST) and controller.has_discovered(RECORDS)
    unreal.log(f"AB_FREIGHT_OFFICE_PIE_OK rail={rail} return={returned} records persisted")


def main():
    assert os.environ.get("AB_BUILDING_PIE_SAVE_SLOT"), "Use an isolated PIE save slot"
    assert LEVELS.load_level(BRASSPORT)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    progress = {}
    task = travel_test(progress)
    deadline = time.monotonic() + 170

    def tick(_):
        if task.gi_running:
            return
        try:
            assert time.monotonic() < deadline, f"Freight office PIE timed out at {progress}"
            next(task)
            return
        except StopIteration:
            pass
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
    LEVELS.editor_request_begin_play()


if __name__ == "__main__":
    main()
