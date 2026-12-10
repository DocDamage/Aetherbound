"""Exercise the authored Crownfall mantle, ladder and lift with normal PIE input."""

import json
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, OVERWORLD_LEVEL, actors, check_arrival, depart, get_player,
                               require, tap, wait, wait_until)

CROWN_FALL = "/Game/Aetherbound/World/Eldervale/Crownfall/L_Crownfall"
NAV = unreal.WBLevelTools


def navigate(world, pc, pawn, target):
    origin = pawn.get_actor_location()
    start = NAV.project_navigation_point(world, origin, unreal.Vector(50, 50, 135))
    end = NAV.project_navigation_point(world, target, unreal.Vector(40, 40, 120))
    require(start is not None and end is not None, f"No navigation between {origin} and {target}")
    path = NAV.find_navigation_path(pawn, start, end)
    require(path and path.is_valid() and not path.is_partial(), f"No path between {origin} and {end}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, end)
    movement = pawn.get_editor_property("character_movement")
    yield from wait_until(lambda: (pawn.get_actor_location() - end).length2d() <= 46 and
                          movement.is_moving_on_ground(), 30, f"Could not walk to {end}")
    pc.stop_movement()
    movement.stop_movement_immediately()


def step(world, pawn, x, y, *, tolerance=9):
    movement = pawn.get_editor_property("character_movement")
    target = unreal.Vector(x, y, 0)
    deadline = unreal.GameplayStatics.get_time_seconds(world) + 4.0
    while True:
        here = pawn.get_actor_location()
        offset = target - unreal.Vector(here.x, here.y, 0.0)
        if offset.length2d() <= tolerance and movement.is_moving_on_ground():
            movement.stop_movement_immediately()
            return
        require(unreal.GameplayStatics.get_time_seconds(world) < deadline, f"Could not step from {here} to {target}")
        if offset.length2d() > tolerance:
            pawn.add_movement_input(offset.normal(), 0.36)
        yield


def ground_at(pawn, minimum, maximum):
    position = pawn.get_actor_location()
    require(minimum <= position.z <= maximum and pawn.get_editor_property("character_movement").is_moving_on_ground(),
            f"The pawn did not finish grounded between {minimum} and {maximum} cm: {position}")
    return round(position.z, 2)


def hold_climb(pc, key, done, message):
    require(NAV.send_pie_key(pc, key, True), f"Could not press {key}")
    yield from wait_until(done, 20, message)
    require(NAV.send_pie_key(pc, key, False), f"Could not release {key}")


def ride(world, pc, pawn, lift, key, upper):
    platform = lift.get_editor_property("platform")
    movement = pawn.get_editor_property("character_movement")
    start = pawn.get_actor_location().z
    yield from tap(world, pc, key)
    require(lift.is_moving(), "Using the platform did not start the lift")
    bands = set()
    max_gap = 0
    deadline = unreal.GameplayStatics.get_time_seconds(world) + 10
    while lift.is_moving():
        z = pawn.get_actor_location().z
        gap = abs(z - platform.get_world_location().z - 102.4)
        max_gap = max(gap, max_gap)
        require(movement.is_moving_on_ground() and gap < 15, f"The lift lost its rider at z={z:.1f} cm")
        bands.add(int(abs(start - z) / 220))
        require(unreal.GameplayStatics.get_time_seconds(world) < deadline, "The lift stalled with the rider aboard")
        yield
    require({1, 2, 3, 4}.issubset(bands), "The player did not remain on the lift at intermediate elevations")
    end = ground_at(pawn, 1200 if upper else 100, 1230 if upper else 113)
    return {"rise_cm": round(end - start, 2), "largest_platform_gap_cm": round(max_gap, 2)}


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Crownfall"), 150, "Crownfall did not start")
    yield from check_arrival(world, pawn, "DefaultArrival")
    lift, = actors(world, "ABTraversalLift")
    ladder, = actors(world, "ABTraversalLadder")
    gate = lift.get_editor_property("upper_gate")
    require(ladder.get_editor_property("rise") == 1120, "The nave ladder has no gallery endpoint")

    yield from navigate(world, pc, pawn, unreal.Vector(151, 1460, 92))
    yield from step(world, pawn, 124, 1460, tolerance=3)
    # Face the ledge from outside capsule contact so the vertical mantle sweep has room.
    yield from step(world, pawn, 168, 1460, tolerance=3)
    yield from tap(world, pc, "SpaceBar")
    yield from wait_until(lambda: not pawn.is_mantling() and pawn.get_actor_location().z > 195,
                          8, f"Mantle did not reach the 120 cm ledge. Pawn {pawn.get_actor_location()}")
    mantle_z = ground_at(pawn, 204, 214)

    yield from step(world, pawn, 421, 1460)
    yield from step(world, pawn, 421, 1510)
    yield from tap(world, pc, "E")
    require(pawn.is_on_ladder(), f"E did not grab the ladder from {pawn.get_actor_location()}")
    yield from hold_climb(pc, "W", lambda: pawn.get_actor_location().z > 360, "W did not climb")
    yield from wait(world, 0.2)
    paused = pawn.get_actor_location().z
    yield from wait(world, 0.4)
    require(abs(pawn.get_actor_location().z - paused) < 3, "The player slid while paused on the ladder")
    yield from hold_climb(pc, "W", lambda: not pawn.is_on_ladder(), "The upper ladder dismount was blocked")
    ladder_up_z = ground_at(pawn, 1200, 1218)

    # Walk through to the existing gallery before using its lift call station.
    yield from step(world, pawn, 1000, 1510)
    ground_at(pawn, 1185, 1200)
    yield from step(world, pawn, 1000, 1720)
    yield from step(world, pawn, 723, 1720)
    require(gate.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION, "The absent lift left its upper gate open")
    yield from tap(world, pc, "E")
    require(lift.is_moving(), "The upper call button did not summon the lift")
    yield from wait_until(lambda: not lift.is_moving(), 20, "The lift never arrived at the gallery")
    require(gate.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION, "The upper gate did not open on arrival")
    ground_at(pawn, 1200, 1218)
    yield from step(world, pawn, 505, 1720)
    down = yield from ride(world, pc, pawn, lift, "Gamepad_FaceButton_Left", False)
    require(gate.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION, "The gate stayed open after descent")
    yield from step(world, pawn, 302, 1720)
    ground_at(pawn, 86, 95)
    yield from step(world, pawn, 507, 1720)
    up = yield from ride(world, pc, pawn, lift, "E", True)
    yield from step(world, pawn, 720, 1720)

    yield from step(world, pawn, 720, 1510)
    yield from step(world, pawn, 658, 1510)
    yield from tap(world, pc, "Gamepad_FaceButton_Left")
    require(pawn.is_on_ladder(), "The ladder could not be mounted from the gallery")
    yield from hold_climb(pc, "S", lambda: not pawn.is_on_ladder(), "The lower ladder dismount was blocked")
    ladder_down_z = ground_at(pawn, 86, 95)
    yield from step(world, pawn, 421, 1575)
    yield from step(world, pawn, 215, 1575)

    yield from depart(world, pc, pawn, "crownfall.to-overworld", "E")
    world, pc, pawn = yield from wait_until(lambda: get_player(OVERWORLD_LEVEL), 100, "The Crownfall return exit failed")
    returned = yield from check_arrival(world, pawn, "Overworld.FromCrownfall")
    report = {"mantle_arrival_z_cm": mantle_z, "ladder_gallery_z_cm": ladder_up_z,
              "ladder_nave_z_cm": ladder_down_z, "lift_down": down, "lift_up": up, "return": returned}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "CrownfallVerticalPIE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_CROWNFALL_VERTICAL_PIE_OK {report}")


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


require(LEVELS.load_level(CROWN_FALL), "Could not open the Crownfall map")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
