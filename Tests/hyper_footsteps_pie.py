"""Verify contact-driven Hyper sound cues on the playable hometown route."""

import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coastal_party_pie import HOMETOWN, ROSTER, press_to_complete_gathering
from highcrest_castle_pie import walk
from region_pie_helpers import LEVELS, check_arrival, get_player, require, tap, wait, wait_until


SLOT = "AetherboundHyperFootstepsPIE"
LOG = Path(os.environ["AB_HYPER_PIE_LOG"])
CUES = "/Game/Hyper/ResourcePack/Sounds/Footsteps/"
COURT = ((-655, 390, 0), (734, 390, 0))
NAV = unreal.WBLevelTools


def walking_audio(world, pc, pawn, goal):
    offset = LOG.stat().st_size
    next_probe = 0.0
    route = walk(world, pc, pawn, goal)
    while True:
        try:
            next(route)
        except StopIteration as finished:
            motion, _ = finished.value
            break
        now = unreal.GameplayStatics.get_time_seconds(world)
        if now >= next_probe:
            require(NAV.log_active_sound_cues(world, CUES), "PIE has no active audio device")
            next_probe = now + .055
        yield
    yield from wait(world, .25)
    with LOG.open("rb") as stream:
        stream.seek(offset)
        results = stream.read().decode("utf-8", errors="replace")
    contacts = re.findall(r"Hyper contact member=(\w+) foot=(\w+) gait=(\w+)", results)
    cues = set(re.findall(r"AB_PIE_ACTIVE_SOUND (/Game/Hyper/ResourcePack/Sounds/Footsteps/[^\s]+)", results))
    return contacts, cues, motion


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_CoastalHometown"), 120,
                                           "The hometown did not start in PIE")
    yield from check_arrival(world, pawn, "DefaultArrival")
    require(pc.is_field_selection_open(), "The initial party selector did not appear")
    yield from tap(world, pc, "E")
    yield from press_to_complete_gathering(world, pc, pawn)
    yield from walk(world, pc, pawn, COURT[0])
    movement = pawn.get_editor_property("character_movement")
    normal_speed = movement.get_editor_property("max_walk_speed")
    for index, (warrior, _) in enumerate(ROSTER):
        require(str(pc.get_field_representative()) == warrior, f"Expected to test {warrior}")
        movement.set_editor_property("max_walk_speed", 135.0 if index == 0 else normal_speed)
        contacts, cues, motion = yield from walking_audio(world, pc, pawn, COURT[(index + 1) % 2])
        feet = {foot for member, foot, gait in contacts if member == warrior}
        required_gait = "walk" if index == 0 else "run"
        require(feet == {"foot_l", "foot_r"} and any(gait == required_gait for _, _, gait in contacts),
                f"{warrior} did not send both native foot contacts and the expected gait: {contacts}")
        require(any("/rock/" in cue.casefold() for cue in cues), f"{warrior} did not play a Hyper rock cue: {cues}")
        unreal.log(f"AB_HYPER_RIG_PIE {warrior} contacts={len(contacts)} gait={required_gait} cues={sorted(cues)} {motion}")
        if index < len(ROSTER) - 1:
            yield from tap(world, pc, "Tab")
            require(pc.is_field_selection_open(), "The field switchover menu did not open")
            yield from tap(world, pc, "Down")
            yield from tap(world, pc, "E")
    movement.set_editor_property("max_walk_speed", normal_speed)
    contacts, cues, motion = yield from walking_audio(world, pc, pawn, (-1660, 281, -96))
    require(contacts and any("/wood/" in cue.casefold() for cue in cues), f"Pier walk never played Hyper wood: {cues}")
    unreal.log(f"AB_HYPER_PIER_PIE contacts={len(contacts)} sounds={sorted(cues)} {motion}")
    offset = LOG.stat().st_size
    yield from wait(world, 1.2)
    with LOG.open("rb") as stream:
        stream.seek(offset)
        require(b"Hyper contact" not in stream.read(), "The stationary field pawn kept emitting footfalls")
    unreal.log("AB_HYPER_FOOTSTEPS_PIE_OK five fields rigs, genuine rock and wood sound cues, silence at rest")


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


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SLOT, "Use the isolated footsteps PIE save slot")
if unreal.GameplayStatics.does_save_game_exist(SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SLOT, 0), "Could not reset the footsteps test save")
require(LEVELS.load_level(HOMETOWN), "The hometown level did not load")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = play()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
