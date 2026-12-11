"""Exercise the dispatch loft ladder and wall with each playable representative."""

import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS), str(TESTS.parent / "Scripts")]
from commission_brassport_freight_office import (
    LOFT_HANDRAIL_EXTENSION, LOFT_LADDER, LOFT_LADDER_HALF_WIDTH, LOFT_LEDGE, LOFT_NOTE, LOFT_NOTE_POINT, MAP,
)
from region_pie_helpers import LEVELS, OUTPUT, capture, command, get_player, require, tap, wait, wait_until


ROSTER = ("DragonMaster", "ArmedTurtle", "GalanMonster", "Panda", "GodBeing")
HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
SLOT = os.environ["AB_BUILDING_PIE_SAVE_SLOT"]
NAV = unreal.WBLevelTools


def walk(world, pawn, x, y, radius=14):
    movement = pawn.get_editor_property("character_movement")
    target = unreal.Vector(x, y, 0)
    deadline = unreal.GameplayStatics.get_time_seconds(world) + 8.0
    while True:
        location = pawn.get_actor_location()
        offset = target - unreal.Vector(location.x, location.y, 0)
        if offset.length2d() < radius and movement.is_moving_on_ground():
            movement.stop_movement_immediately()
            return
        require(unreal.GameplayStatics.get_time_seconds(world) < deadline, f"Could not walk {location} to {target}")
        pawn.add_movement_input(offset.normal(), 0.55)
        yield


def held(world, pc, key, done, failure):
    require(NAV.send_pie_key(pc, key, True), key)
    try:
        yield from wait_until(done, 12, failure)
    finally:
        NAV.send_pie_key(pc, key, False)


def grounded(pawn, height):
    return (abs(pawn.get_actor_location().z - (height + 90.15)) < 7 and
            pawn.get_editor_property("character_movement").is_moving_on_ground())


def grip_points(pawn):
    mesh = pawn.get_component_by_class(unreal.SkeletalMeshComponent)
    suffixes = ("lefthand", "righthand", "leftfoot", "rightfoot")
    bones = {suffix: next(mesh.get_bone_name(i) for i in range(mesh.get_num_bones()) if
                          str(mesh.get_bone_name(i)).casefold().endswith(suffix)) for suffix in suffixes}
    return [mesh.get_socket_location(bones[suffix]) for suffix in suffixes]


def ladder_gaps(pawn):
    result = []
    for index, point in enumerate(grip_points(pawn)):
        is_hand = index < 2
        center_x, center_y = LOFT_LADDER[:2]
        rung_offset = 1 if is_hand else 6
        rung = 14 + min(6, max(0, round((point.z - rung_offset - 14) / 32))) * 32
        side_overhang = max(0, abs(point.x - center_x) - LOFT_LADDER_HALF_WIDTH)
        reach = math.hypot(side_overhang, point.y - (center_y + (35 if is_hand else 29)), point.z - rung - rung_offset)
        if is_hand:
            rail_x = center_x + (LOFT_LADDER_HALF_WIDTH if index == 0 else -LOFT_LADDER_HALF_WIDTH)
            rail_z = min(220 + LOFT_HANDRAIL_EXTENSION, max(206, point.z))
            rail_reach = math.hypot(point.x - rail_x, point.y - (center_y + 35), point.z - rail_z)
            reach = min(reach, rail_reach)
        result.append(round(reach, 2))
    return result


def ledge_gaps(pawn):
    return [round(math.hypot(point.y - 1444, point.z - (LOFT_LEDGE[2] + 3)), 2) for point in grip_points(pawn)[:2]]


def expect_grip(pawn, report, name, contacts, limit):
    report[name] = contacts(pawn)
    require(max(report[name]) < limit, f"{name} contact missed by {report[name]} cm at {grip_points(pawn)}")


def exercise(world, pc, pawn, member):
    report = {}
    require(str(pc.get_field_representative()) == member, f"Expected {member}")
    ladder_base = (LOFT_LADDER[0], LOFT_LADDER[1] - 85)
    yield from walk(world, pawn, *ladder_base)
    yield from tap(world, pc, "E")
    require(pawn.is_on_ladder(), f"{member} could not mount the ladder")
    yield from held(world, pc, "W", lambda: pawn.get_actor_location().z > 211, "Ladder ascent stalled")
    yield from wait(world, 0.18)
    expect_grip(pawn, report, "ascending_grip_cm", ladder_gaps, 12)
    paused = pawn.get_actor_location()
    yield from wait(world, 0.3)
    require((pawn.get_actor_location() - paused).length() < 1, f"{member} slipped on the ladder")
    if os.environ.get("AB_TRAVERSAL_PREVIEWS"):
        yield from capture(world, pc, f"{member}-ladder.png")
    yield from held(world, pc, "W", lambda: not pawn.is_on_ladder(), "Upper ladder dismount stalled")
    yield from wait_until(lambda: grounded(pawn, 220), 5, "Ladder did not land on the loft")

    yield from walk(world, pawn, LOFT_LADDER[0], LOFT_LADDER[1] + 132)
    yield from tap(world, pc, "E")
    yield from held(world, pc, "S", lambda: pawn.get_actor_location().z < 208, "Ladder descent stalled")
    yield from wait(world, .18)
    expect_grip(pawn, report, "descending_grip_cm", ladder_gaps, 12)
    yield from held(world, pc, "S", lambda: not pawn.is_on_ladder(), "Lower ladder dismount stalled")
    yield from wait_until(lambda: grounded(pawn, 0), 5, "Ladder did not land on the ground")

    yield from walk(world, pawn, LOFT_LEDGE[0], 1350)
    yield from tap(world, pc, "E")
    require(pawn.is_on_ledge(), f"{member} could not catch the ledge")
    yield from wait(world, .73)
    expect_grip(pawn, report, "hanging_grip_cm", ledge_gaps, 12)
    if os.environ.get("AB_TRAVERSAL_PREVIEWS"):
        yield from capture(world, pc, f"{member}-ledge.png")
    start = pawn.get_actor_location().x
    yield from held(world, pc, "D", lambda: pawn.get_actor_location().x < start - 100, "Right shimmy stalled")
    yield from wait(world, .78)
    right = pawn.get_actor_location().x
    expect_grip(pawn, report, "right_shimmy_grip_cm", ledge_gaps, 12)
    yield from held(world, pc, "A", lambda: pawn.get_actor_location().x > right + 99, "Left shimmy stalled")
    yield from wait(world, .78)
    report["shimmy_right_cm"] = round(start - right, 1)
    report["shimmy_left_cm"] = round(pawn.get_actor_location().x - right, 1)
    if member == "DragonMaster":
        yield from held(world, pc, "A", lambda: pawn.get_actor_location().x > LOFT_LEDGE[0] + 210,
                        "Could not reach the ledge limit")
        yield from wait(world, .7)
        require(pawn.get_actor_location().x <= LOFT_LEDGE[0] + 219, "Shimmy crossed the end of the wall")
    yield from tap(world, pc, "SpaceBar")
    yield from wait_until(lambda: grounded(pawn, 220) and not pawn.is_on_ledge(), 6, "Mantle did not land at the loft")
    yield from walk(world, pawn, LOFT_NOTE_POINT[0], LOFT_NOTE_POINT[1])
    if not pc.has_discovered(LOFT_NOTE):
        marker = pc.find_discovery()
        require(marker and str(marker.get_editor_property("discovery_id")) == LOFT_NOTE, "Could not read the loft dispatch")
        yield from tap(world, pc, "E")
        require(pc.has_discovered(LOFT_NOTE), "Dispatch did not enter the journal")
        yield from tap(world, pc, "J")
    yield from walk(world, pawn, LOFT_LEDGE[0], 1545)
    yield from tap(world, pc, "E")
    require(pawn.is_on_ledge(), f"{member} could not lower off the loft")
    yield from wait(world, 1.05)
    expect_grip(pawn, report, "lowering_grip_cm", ledge_gaps, 12)
    yield from tap(world, pc, "E")
    yield from wait_until(lambda: grounded(pawn, 0) and not pawn.is_on_ledge(), 6, "Releasing the ledge did not land safely")
    report["ground_cm"] = round(pawn.get_actor_location().z, 2)
    return report


def play():
    world, pc, _ = yield from wait_until(lambda: get_player("L_CoastalHometown"), 100, "Could not start the hometown")
    yield from wait_until(pc.is_field_selection_open, 8, "The starting party selection did not open")
    yield from tap(world, pc, "Enter")
    require(str(pc.get_field_representative()) == ROSTER[0], "The starting representative was not selected")
    command(world, pc, f"open {MAP}")
    world, pc, pawn = yield from wait_until(lambda: get_player("L_BrassportFreightOffice"), 100, "Could not start the loft map")
    mesh = pawn.get_component_by_class(unreal.SkeletalMeshComponent)
    mesh.set_editor_property(
        "visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES
    )
    yield from wait(world, .45)
    yield from walk(world, pawn, (-244), -618)
    yield from walk(world, pawn, (-245), 402)
    yield from walk(world, pawn, (157), 831)
    yield from walk(world, pawn, (158), 1174)
    results = {}
    for index, member in enumerate(ROSTER):
        if index:
            yield from tap(world, pc, "Tab")
            require(pc.is_field_selection_open(), "Party selection was unavailable")
            yield from tap(world, pc, "Down")
            yield from tap(world, pc, "Enter")
            yield from wait(world, .12)
        results[member] = yield from exercise(world, pc, pawn, member)
        unreal.log(f"AB_HERO_TRAVERSAL_RIG_OK {member} {results[member]}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "HeroTraversalPIE.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    unreal.log("AB_HERO_TRAVERSAL_PIE_OK all five heroes")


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


require(SLOT.startswith("AetherboundHeroTraversalPIE_") and not unreal.GameplayStatics.does_save_game_exist(SLOT, 0),
        "Use a fresh AB_BUILDING_PIE_SAVE_SLOT")
require(LEVELS.load_level(HOMETOWN), "Could not load Coastal Hometown")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = play()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
