"""Traverse the castle link, visit the archive and dais, and return to the rampart."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, wait, wait_until,
)
from highcrest_castle_pie import walk
from commission_highcrest_keep import (
    ARCHIVE, CASTLE, CASTLE_ARRIVAL, CASTLE_RETURN, DAIS, KEEP_ARRIVAL, KEEP_ENTRANCE, LOOP,
)

RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_HighcrestCastle"), 120, "Castle did not start")
    require("UEDPIE_" in world.get_path_name(), "Expected a PIE world")
    yield from check_arrival(world, pawn, "DefaultArrival")
    environment, = actors(world, "ABEnvironmentController")
    clock = environment.get_world_clock()
    entrance = yield from depart(world, pc, pawn, KEEP_ENTRANCE, "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_HighcrestKeep"), 120, "The Keep did not open")
    entered = yield from check_arrival(world, pawn, KEEP_ARRIVAL)
    environment, = actors(world, "ABEnvironmentController")
    require(environment.get_world_clock() == clock, "The Keep replaced the shared regional clock")
    require(environment.get_editor_property("sun") is None and environment.get_rain_amount() == 0,
            "Outside precipitation or sunlight reached the sheltered interior")
    before = clock.get_hour()
    report = {"rendered": RENDERED, "entrance": {**entrance, **entered}, "walk": []}
    for point in LOOP:
        result, _ = yield from walk(world, pc, pawn, point)
        if point in (ARCHIVE, DAIS):
            name = "Archive" if point == ARCHIVE else "Dais"
            yield from wait(world, 0.75)
            result["camera"] = camera_framing(world, pawn, name, height_range=(17, 70))
            if RENDERED:
                yield from capture(world, pc, f"HighcrestKeep{name}.png")
            if point == ARCHIVE:
                position = pawn.get_actor_location()
                require((position-unreal.Vector(*ARCHIVE)).length2d() < 80, "The archive desk cannot be approached")
                report["archive_floor_cm"] = ARCHIVE
        report["walk"].append(result)

    report["elapsed_keep_hours"] = round((clock.get_hour()-before) % 24, 5)
    require(0.01 < report["elapsed_keep_hours"] < 2.0, "The regional clock stopped or jumped inside the Keep")
    departure = yield from depart(world, pc, pawn, CASTLE_RETURN, "Gamepad_FaceButton_Left")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_HighcrestCastle"), 120,
                                           "The Keep exit did not reopen the Castle")
    returned = yield from check_arrival(world, pawn, CASTLE_ARRIVAL)
    environment, = actors(world, "ABEnvironmentController")
    require(environment.get_world_clock() == clock, "Returning to the rampart replaced the clock")
    report["return"] = {**departure, **returned}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "HighcrestKeepPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_KEEP_PIE_OK {report}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(CASTLE), "Could not load Highcrest Castle")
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
