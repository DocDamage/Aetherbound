"""Enter Crownfall from Eldervale, walk the spiral both ways, and exit in PIE."""

import json
from pathlib import Path
import sys
import time
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, OVERWORLD_LEVEL, capture, check_arrival, depart, get_player,
                                require, wait, wait_until)

ELDERBOOM = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
EXTENT = unreal.Vector(75, 75, 150)
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def capture_view(world, pc, filename):
    if RENDERED:
        yield from capture(world, pc, filename)


def walk(world, pc, pawn, target, description, *, stairs=False):
    nav = unreal.WBLevelTools
    origin = pawn.get_actor_location()
    start = nav.project_navigation_point(world, origin, EXTENT)
    finish = nav.project_navigation_point(world, target, EXTENT)
    require(start is not None and finish is not None, f"{description} is outside navigation")
    path = nav.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"{description} has no complete path")
    length = path.get_path_length()
    unreal.log(f"Walking {length:.0f} cm to {description}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)

    movement = pawn.get_editor_property("character_movement")
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    low_z, high_z = sorted((origin.z, finish.z + half_height))
    sampled_bands = set()
    fall_start = None
    largest_drop = 0.0
    deadline = time.monotonic() + 60
    while True:
        current = pawn.get_actor_location()
        require(time.monotonic() < deadline, f"Could not reach {description}. Pawn {current}, goal {finish}")
        feet_z = current.z - half_height
        if movement.is_moving_on_ground():
            if fall_start is not None:
                largest_drop = max(largest_drop, fall_start - current.z)
                fall_start = None
            if stairs and low_z < current.z < high_z:
                band = int(6 * (current.z - low_z) / (high_z - low_z))
                if 1 <= band <= 4:
                    sampled_bands.add(band)
                    require(current.x > 800 and current.y > 2040,
                            f"The pawn changed elevation outside the east stair tower at {current}")
            if (current - finish).length2d() < 70 and abs(feet_z - finish.z) < 50:
                break
        elif fall_start is None:
            fall_start = current.z
        else:
            largest_drop = max(largest_drop, fall_start - current.z)
        yield

    pc.stop_movement()
    movement.stop_movement_immediately()
    require(largest_drop < 85, f"{description} involved an uncontrolled drop of {largest_drop:.1f} cm")
    if stairs:
        require(sampled_bands == {1, 2, 3, 4}, f"{description} skipped grounded stair elevations")
        require(abs(current.z - origin.z) >= 1000, f"{description} did not change floors")
    return {"path_cm": length, "start_z_cm": origin.z, "arrival_z_cm": current.z,
            "maximum_fall_cm": largest_drop, "grounded_stair_bands": sorted(sampled_bands)}


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Elderboom"), 180, "Elderboom did not start")
    yield from check_arrival(world, pawn, "DefaultArrival")
    yield from depart(world, pc, pawn, "elderboom.to-overworld", "E")
    player = yield from wait_until(lambda: get_player(OVERWORLD_LEVEL), 120, "The Eldervale overworld did not open")
    yield from check_arrival(player[0], player[2], "Overworld.FromElderboom")
    approach = yield from depart(*player, "overworld.to-crownfall", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Crownfall"), 160, "The Crownfall entrance did not open")
    arrival = yield from check_arrival(world, pawn, "Crownfall.FromOverworld")
    yield from wait(world, 1.8)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    yield from capture_view(world, pc, "CrownfallNave.png")

    east_foot = unreal.Vector(1200, 1910, 93)
    gallery = unreal.Vector(1130, 1440, 1192)
    yield from walk(world, pc, pawn, east_foot, "the east stair entrance")
    ascent = yield from walk(world, pc, pawn, gallery, "the upper gallery", stairs=True)
    yield from wait(world, 0.9)
    yield from capture_view(world, pc, "CrownfallUpperGallery.png")
    descent = yield from walk(world, pc, pawn, east_foot, "the nave", stairs=True)

    return_approach = yield from depart(world, pc, pawn, "crownfall.to-overworld", "Gamepad_FaceButton_Left")
    world, pc, pawn = yield from wait_until(lambda: get_player(OVERWORLD_LEVEL), 100, "The Cathedral return exit failed")
    returned = yield from check_arrival(world, pawn, "Overworld.FromCrownfall")
    yield from capture_view(world, pc, "OverworldFromCrownfall.png")
    report = {"rendered": RENDERED, "cathedral_entrance": {**approach, **arrival}, "ascent": ascent, "descent": descent,
              "overworld_return": {**return_approach, **returned}}
    (OUTPUT / "CrownfallPIE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_CROWNFALL_PIE_OK {report}")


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


require(LEVELS.load_level(ELDERBOOM), "Could not open the Elderboom startup map")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
