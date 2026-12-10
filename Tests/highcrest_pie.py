"""Play Highcrest's terraces and its reciprocal links in the real game mode."""

import json
import os
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, wait, wait_until,
)
from commission_highcrest import FAYMERE, PLAZA, STAIR_FOOT, TERRACE, UPPER_LANDING

RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
CORE_ONLY = os.environ.get("AB_HIGHCREST_CORE_ONLY") == "1"
NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(75, 75, 175)


def navigate(world, pc, pawn, target, *, climb=False):
    start = NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT)
    finish = NAV.project_navigation_point(world, unreal.Vector(*target), EXTENT)
    require(start is not None and finish is not None, f"District navigation missed {target}")
    path = NAV.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"No complete Highcrest path to {target}")
    length = path.get_path_length()
    movement = pawn.get_editor_property("character_movement")
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    onset = time.monotonic()
    heights = []
    while True:
        current = pawn.get_actor_location()
        require(time.monotonic() - onset < 40, f"The pawn stopped at {current} on the way to {finish}")
        if movement.is_moving_on_ground():
            heights.append(current.z)
            if (current - finish).length2d() <= 65 and abs(current.z - half_height - finish.z) <= 55:
                break
        yield
    pc.stop_movement()
    movement.stop_movement_immediately()
    rise = heights[-1] - heights[0]
    bands = {int((height - heights[0]) / 110) for height in heights}
    if climb:
        require(rise >= 450 and {1, 2, 3, 4}.issubset(bands), f"The player skipped the terrace stairs: {rise}, {bands}")
    return {"path_cm": round(length, 1), "rise_cm": round(rise, 1), "height_bands": sorted(bands)}


def shot(world, pc, name):
    if RENDERED:
        yield from wait(world, .8)
        yield from capture(world, pc, f"{name}.png")
        require((OUTPUT / f"{name}.png").exists(), f"Missing rendered capture for {name}")


def travel(player, exit_id, level, tag, key):
    walk = yield from depart(*player, exit_id, key)
    destination = yield from wait_until(lambda: get_player(level), 180, f"Could not reach {level} via {exit_id}")
    arrival = yield from check_arrival(destination[0], destination[2], tag)
    return destination, {"exit_id": exit_id, **walk, **arrival}


def play():
    player = yield from wait_until(lambda: get_player("L_Faymere"), 180, "Faymere did not start")
    require("UEDPIE_" in player[0].get_path_name(), "The test requires PIE")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    clock = actors(player[0], "ABEnvironmentController")[0].get_world_clock()
    player, first = yield from travel(player, "faymere.to-highcrest", "L_Highcrest", "Highcrest.FromFaymere", "E")
    environment, = actors(player[0], "ABEnvironmentController")
    require(environment.get_world_clock() == clock and str(environment.get_region()) == "L_Highcrest",
            "Highcrest did not use the regional clock")
    framing = {"city_gate": camera_framing(player[0], player[2], "Highcrest City Gate", (17, 35))}
    yield from shot(*player[:2], "HighcrestCityGate")
    approach = yield from navigate(*player, STAIR_FOOT)
    stairs = yield from navigate(*player, UPPER_LANDING, climb=True)
    plaza = yield from navigate(*player, PLAZA)
    yield from wait(player[0], .85)
    framing["plaza"] = camera_framing(player[0], player[2], "Highcrest Terrace Plaza", (17, 35))
    yield from shot(*player[:2], "HighcrestTerracePlaza")
    vista = yield from navigate(*player, TERRACE)
    yield from shot(*player[:2], "HighcrestCrownfallTerrace")
    links = [first]
    destinations = [
        ("crownfall", "crownfall", "L_Crownfall", "Crownfall.FromHighcrest", "Highcrest.FromCrownfall"),
        ("overworld", "overworld", "L_EldervaleOverworld", "Overworld.FromHighcrest", "Highcrest.FromOverworld"),
    ]
    if not CORE_ONLY:
        destinations[:0] = [
            ("castle", "highcrest-castle", "L_HighcrestCastle", "HighcrestCastle.FromHighcrest", "Highcrest.FromCastle"),
            ("zeppelin", "zeppelin", "L_ZeppelinStation", "ZeppelinStation.FromHighcrest", "Highcrest.FromZeppelin"),
        ]
    for outbound, inbound, level, arrival, back in destinations:
        player, leg = yield from travel(player, f"highcrest.to-{outbound}", level, arrival, "Gamepad_FaceButton_Left")
        links.append(leg)
        region, = actors(player[0], "ABEnvironmentController")
        require(region.get_world_clock() == clock, f"{level} replaced the world clock")
        if outbound in {"castle", "zeppelin"}:
            height_range = (15, 45) if outbound == "castle" else (25, 69)
            framing[outbound] = camera_framing(player[0], player[2], f"{level} arrival", height_range)
            yield from shot(*player[:2], level.removeprefix("L_") + "Arrival")
        player, leg = yield from travel(player, f"{inbound}.to-highcrest", "L_Highcrest", back, "E")
        links.append(leg)
    player, last = yield from travel(player, "highcrest.to-faymere", "L_Faymere",
                                     "Faymere.FromHighcrest", "Gamepad_FaceButton_Left")
    links.append(last)
    report = {"rendered": RENDERED, "core_only": CORE_ONLY, "approach": approach, "stairs": stairs,
              "plaza": plaza, "vista": vista, "framing": framing, "travel": links}
    (OUTPUT / "HighcrestPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_HIGHCREST_PIE_OK {report}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(FAYMERE), "Could not open Faymere")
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
