"""Traverse the ruined watch wall with all five heroes and verify its secret."""

import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, WORLDS, actors, capture, command, get_player, require, tap, wait, wait_until
from eldervale_discoveries_pie import interact_with_discovery
from highcrest_castle_pie import walk
from commission_crownfall_watch_walk import (
    BLOCKED_GRIP, BROKEN_BAY, DECK_Z, FACE_Y, HANDRAIL_EXTENSION, LADDER, LADDER_BASE,
    LADDER_HALF_WIDTH, LADDER_TOP, RUINS, SIGHTING, SLATE,
)


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
SLOT = "AetherboundCrownfallWatchWalkPIE"
ROSTER = ("DragonMaster", "ArmedTurtle", "GalanMonster", "Panda", "GodBeing")
NAV = unreal.WBLevelTools
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def grounded(pawn, z):
    movement = pawn.get_editor_property("character_movement")
    height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    return movement.is_moving_on_ground() and abs(pawn.get_actor_location().z - height - z) < 8


def hold(pc, key, condition, error):
    require(NAV.send_pie_key(pc, key, True), f"Could not press {key}")
    try:
        yield from wait_until(condition, 12, error)
    finally:
        NAV.send_pie_key(pc, key, False)


def step_to_traversal(player, point):
    world, pc, pawn = player
    target = unreal.Vector(point[0], point[1], 0)
    if not grounded(pawn, point[2]) or (pawn.get_actor_location() - unreal.Vector(*point)).length2d() > 67:
        yield from walk(*player, point)
    movement = pawn.get_editor_property("character_movement")
    deadline = unreal.GameplayStatics.get_time_seconds(world) + 5
    while True:
        at = pawn.get_actor_location()
        offset = target - unreal.Vector(at.x, at.y, 0)
        if offset.length2d() < 17 and movement.is_moving_on_ground():
            movement.stop_movement_immediately()
            return
        require(unreal.GameplayStatics.get_time_seconds(world) < deadline, f"Could not line up traversal at {point}, pawn at {at}")
        pawn.add_movement_input(offset.normal(), .48)
        yield


def locations(pawn):
    mesh = pawn.get_component_by_class(unreal.SkeletalMeshComponent)
    names = [mesh.get_bone_name(index) for index in range(mesh.get_num_bones())]
    return [mesh.get_socket_location(next(name for name in names if str(name).lower().endswith(suffix)))
            for suffix in ("lefthand", "righthand", "leftfoot", "rightfoot")]


def wall_grips(pawn):
    gaps = [round(math.hypot(point.y - (FACE_Y - 6), point.z - (DECK_Z + 3)), 2)
            for point in locations(pawn)[:2]]
    require(max(gaps) < 12, f"Wall hand contact missed by {gaps} cm")
    return gaps


def ladder_grips(pawn):
    gaps = []
    for index, point in enumerate(locations(pawn)):
        hand = index < 2
        offset = 1 if hand else 6
        rung = 14 + min(6, max(0, round((point.z - offset - 14) / 32))) * 32
        outside = max(0, abs(point.x - LADDER[0]) - LADDER_HALF_WIDTH)
        gap = math.hypot(outside, point.y - (LADDER[1] + (35 if hand else 29)), point.z - rung - offset)
        if hand:
            stile = LADDER[0] + (LADDER_HALF_WIDTH if index == 0 else -LADDER_HALF_WIDTH)
            z = min(DECK_Z + HANDRAIL_EXTENSION, max(206, point.z))
            gap = min(gap, math.hypot(point.x - stile, point.y - (LADDER[1] + 35), point.z - z))
        gaps.append(round(gap, 2))
    require(max(gaps) < 12, f"Ladder hand or foot contact missed by {gaps} cm")
    return gaps


def state(world, pc, discovered):
    reveal, = [actor for actor in actors(world, "ABDiscoveryPresentation")
               if str(actor.get_editor_property("discovery_id")) == SIGHTING]
    emitter, = reveal.get_editor_property("effects_after_discovery")
    light, = reveal.get_editor_property("after_discovery")
    require(pc.has_discovered(SIGHTING) == discovered and reveal.is_after_discovery() == discovered,
            "The watch signal did not follow the saved discovery")
    require(emitter.get_editor_property("hidden") != discovered and light.get_editor_property("hidden") != discovered,
            "The beacon or its warm light appeared at the wrong time")
    if RENDERED:
        require(emitter.get_component_by_class(unreal.NiagaraComponent).is_active() == discovered,
                "Beacon flame appeared at the wrong time")


def exercise(player, member):
    world, pc, pawn = player
    require(str(pc.get_field_representative()) == member, f"Expected {member}")
    yield from step_to_traversal(player, BLOCKED_GRIP)
    yield from tap(world, pc, "E")
    yield from wait(world, .65)
    require(pawn.is_on_ledge(), f"{member} failed to catch the watch wall at {pawn.get_actor_location()}: {pawn.get_traversal_prompt()}")
    require("Shimmy to an opening" in str(pawn.get_traversal_prompt()), "Blocked parapet did not give a useful hint")
    under_parapet = pawn.get_actor_location()
    grip = wall_grips(pawn)
    yield from tap(world, pc, "SpaceBar")
    yield from wait(world, .30)
    require(pawn.is_on_ledge() and (pawn.get_actor_location() - under_parapet).length() < 1,
            f"{member} passed through the intact parapet")
    if RENDERED and member == "DragonMaster":
        yield from capture(world, pc, "CrownfallWatchWalkParapetFinal.png")

    yield from hold(pc, "D", lambda: pawn.get_actor_location().x < -1145, f"{member} could not find the broken bay")
    yield from wait(world, .72)
    moved = under_parapet.x - pawn.get_actor_location().x
    require(moved > 210 and "W / Space Climb" in str(pawn.get_traversal_prompt()),
            "The broken bay did not allow the top-out")
    shimmy = wall_grips(pawn)
    if RENDERED and member == "DragonMaster":
        yield from capture(world, pc, "CrownfallWatchWalkLedgeFinal.png")
    yield from tap(world, pc, "SpaceBar")
    yield from wait_until(lambda: grounded(pawn, DECK_Z) and not pawn.is_on_ledge(), 8,
                          f"{member} could not mantle onto the wall walk")

    if not pc.has_discovered(SIGHTING):
        yield from interact_with_discovery(player, SIGHTING, "E")
        state(world, pc, True)
        if RENDERED:
            yield from wait(world, .35)
            yield from capture(world, pc, "CrownfallWatchWalkBeaconFinal.png")

    yield from step_to_traversal(player, BROKEN_BAY)
    yield from tap(world, pc, "E")
    yield from wait(world, 1.02)
    require(pawn.is_on_ledge(), f"{member} could not lower down from the broken bay")
    lowering = wall_grips(pawn)
    yield from tap(world, pc, "E")
    yield from wait_until(lambda: grounded(pawn, 0) and not pawn.is_on_ledge(), 8,
                          f"{member} did not drop safely into the cloister")

    yield from step_to_traversal(player, LADDER_BASE)
    yield from tap(world, pc, "E")
    require(pawn.is_on_ladder(), f"{member} could not mount the watch ladder")
    yield from hold(pc, "W", lambda: pawn.get_actor_location().z > 208, "Ladder ascent stalled")
    yield from wait(world, .2)
    ascent = ladder_grips(pawn)
    if RENDERED and member == "Panda":
        yield from capture(world, pc, "CrownfallWatchWalkLadderFinal.png")
    yield from hold(pc, "W", lambda: not pawn.is_on_ladder(), "Upper ladder dismount stalled")
    yield from wait_until(lambda: grounded(pawn, DECK_Z), 8, "Ladder failed to land on the watch walk")

    yield from step_to_traversal(player, LADDER_TOP)
    yield from tap(world, pc, "E")
    require(pawn.is_on_ladder(), f"{member} could not start descending")
    yield from hold(pc, "S", lambda: pawn.get_actor_location().z < 208, "Ladder descent stalled")
    yield from wait(world, .2)
    descent = ladder_grips(pawn)
    yield from hold(pc, "S", lambda: not pawn.is_on_ladder(), "Lower ladder dismount stalled")
    yield from wait_until(lambda: grounded(pawn, 0), 8, "Ladder failed to land in the cloister")
    result = {"blocked_parapet": True, "shimmy_cm": round(moved, 1), "wall_grip_cm": grip,
              "shimmy_grip_cm": shimmy, "lowering_grip_cm": lowering,
              "ascending_ladder_grip_cm": ascent, "descending_ladder_grip_cm": descent}
    unreal.log(f"AB_CROWNFALL_WATCH_HERO_OK {member} {result}")
    return result


def verify():
    world, pc, _ = yield from wait_until(lambda: get_player("L_CoastalHometown"), 100, "Could not start the hometown")
    yield from wait_until(pc.is_field_selection_open, 8, "Could not open initial party selection")
    yield from wait(world, .55)
    yield from tap(world, pc, "Gamepad_FaceButton_Bottom")
    yield from wait_until(lambda: not pc.is_field_selection_open(), 12, "Could not choose DragonMaster")
    command(world, pc, f"open {RUINS}")
    player = yield from wait_until(lambda: get_player("L_CrownfallRuins"), 95, "Could not reach Crownfall Ruins")
    world, pc, pawn = player
    state(world, pc, False)
    results = {}
    for index, member in enumerate(ROSTER):
        if index:
            yield from tap(world, pc, "Tab")
            require(pc.is_field_selection_open(), "Could not open the field representative selector")
            yield from tap(world, pc, "Down")
            yield from tap(world, pc, "Enter")
            yield from wait(world, .2)
        results[member] = yield from exercise(player, member)
    command(world, pc, f"open {RUINS}")
    restored = yield from wait_until(lambda: get_player("L_CrownfallRuins") if WORLDS.get_game_world() != world else None,
                                     95, "Could not reload the cloister")
    state(restored[0], restored[1], True)
    (OUTPUT / "CrownfallWatchWalkPIE.json").write_text(json.dumps({"heroes": results, "beacon_persisted": True}, indent=2)
                                                      + "\n", encoding="utf-8")
    unreal.log("AB_CROWNFALL_WATCH_WALK_PIE_OK all five heroes, blocked parapet, safe climbs, persistent beacon")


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


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SLOT, f"Use the dedicated {SLOT} save slot")
if unreal.GameplayStatics.does_save_game_exist(SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SLOT, 0), "Could not reset the watch-walk test save")
require(LEVELS.load_level(HOMETOWN), "Could not open Coastal Hometown")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
