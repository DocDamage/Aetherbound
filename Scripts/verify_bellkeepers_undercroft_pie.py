"""Walk the hidden stair and both storerooms, using the normal interaction key."""

import os
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Tests"))
from commission_bellkeepers_undercroft import (
    CLUE_ID, INNER_ARRIVAL, INNER_GATE, LEDGER, LEDGER_ID, LEVELS, MAP, NAV, PANTRY,
    RETURN_DOOR, RUIN_ARRIVAL, RUIN_CLUE, RUIN_DOOR, RUIN_GATE, RUINS, WORLDS,
)
from highcrest_castle_pie import walk
from region_pie_helpers import check_arrival, get_player, wait_until


def point(pawn):
    location = pawn.get_actor_location()
    return tuple(round(value, 1) for value in (location.x, location.y, location.z))


def press(controller, key):
    assert NAV.send_pie_key(controller, key, True), f"Failed to press {key} through PIE input"
    release_at = time.monotonic() + .10
    while time.monotonic() < release_at:
        yield
    world = WORLDS.get_game_world()
    current = unreal.GameplayStatics.get_player_controller(world, 0) if world else None
    if current:
        NAV.send_pie_key(current, key, False)
    handled_at = time.monotonic() + .08
    while time.monotonic() < handled_at:
        yield


def player_at(map_path):
    name = map_path.rsplit("/", 1)[-1]
    return (yield from wait_until(lambda: get_player(name), 90, f"{name} did not start"))


def travel_test(progress):
    player = yield from player_at(RUINS)
    world, controller, pawn = player
    yield from check_arrival(world, pawn, "DefaultArrival")
    yield from approach(player, progress, "ruins to locked threshold",
                        [(-960, 885, 0), (290, 932, 0), (1250, 925, 0), RUIN_ARRIVAL, RUIN_DOOR])
    assert not controller.has_discovered(CLUE_ID), "The PIE save slot must be fresh"
    assert str(controller.find_travel_exit().get_editor_property("exit_id")) == RUIN_GATE
    yield from press(controller, "E")
    until = time.monotonic() + .6
    while time.monotonic() < until:
        assert WORLDS.get_game_world().get_name().endswith("L_CrownfallRuins"), "Gate opened before reading the clue"
        yield

    yield from approach(player, progress, "locked threshold to marks", [RUIN_ARRIVAL, RUIN_CLUE])
    assert str(controller.find_discovery().get_editor_property("discovery_id")) == CLUE_ID
    yield from press(controller, "E")
    assert controller.has_discovered(CLUE_ID), "Reading the marks did not record the clue"
    yield from press(controller, "J")
    yield from approach(player, progress, "marks to service stair", [RUIN_ARRIVAL, RUIN_DOOR])
    assert str(controller.find_travel_exit().get_editor_property("exit_id")) == RUIN_GATE
    yield from press(controller, "E")

    player = yield from player_at(MAP)
    _, controller, pawn = player
    arrival = point(pawn)
    assert abs(arrival[0] - INNER_ARRIVAL[0]) < 45 and abs(arrival[1]) < 45, arrival
    assert controller.has_discovered(CLUE_ID)
    yield from approach(player, progress, "arrival down stairs and into pantry",
                        [(-975, 0, PANTRY[2]), (307, 0, PANTRY[2]), PANTRY])
    pantry = point(pawn)
    assert arrival[2] - pantry[2] > 95, (arrival, pantry)
    volume = pawn.get_overlapping_actors(unreal.ABFloorVisibilityVolume)
    assert any(len(item.get_editor_property("floors")[0].get_editor_property("geometry")) == 6 for item in volume)
    yield from approach(player, progress, "pantry to ledger", [(307, 0, LEDGER[2]), LEDGER])
    assert str(controller.find_discovery().get_editor_property("discovery_id")) == LEDGER_ID
    yield from press(controller, "E")
    assert controller.has_discovered(LEDGER_ID)
    yield from press(controller, "J")
    yield from approach(player, progress, "ledger up stairs to return door",
                        [(307, 0, LEDGER[2]), (-975, 0, LEDGER[2]), RETURN_DOOR])
    assert abs(point(pawn)[2] - arrival[2]) < 4, point(pawn)
    assert str(controller.find_travel_exit().get_editor_property("exit_id")) == INNER_GATE
    yield from press(controller, "E")

    _, controller, pawn = yield from player_at(RUINS)
    returned = point(pawn)
    assert abs(returned[0] - RUIN_ARRIVAL[0]) < 45 and abs(returned[1] - RUIN_ARRIVAL[1]) < 45, returned
    assert controller.has_discovered(CLUE_ID) and controller.has_discovered(LEDGER_ID)
    unreal.log(f"AB_BELLKEEPERS_PIE_OK arrival={arrival} pantry={pantry} return={returned}")


def approach(player, progress, label, points):
    for target in points:
        progress.update(leg=label, target=target, start=point(player[2]))
        result, _ = yield from walk(*player, target)
        unreal.log(f"AB_BELLKEEPERS_WALK {label} {target} {result}")


def main():
    assert os.environ.get("AB_BUILDING_PIE_SAVE_SLOT"), "Use an isolated PIE save slot"
    assert LEVELS.load_level(RUINS)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    progress = {}
    operation = travel_test(progress)
    deadline = time.monotonic() + 250

    def tick(_):
        if operation.gi_running:
            return
        try:
            assert time.monotonic() < deadline, f"Undercroft PIE timed out at {progress}"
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


if __name__ == "__main__":
    main()
