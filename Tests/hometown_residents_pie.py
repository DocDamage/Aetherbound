"""Walk to both residents, exercise Cometforge, and verify its campaign save."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coastal_hometown_pie import HOMETOWN, WEST, walk
from region_pie_helpers import LEVELS, OUTPUT, actors, capture, get_player, require, tap, wait, wait_until


MARA = "hometown.mara"
ORREN = "hometown.orren"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
MODE = os.environ.get("AB_RESIDENT_PIE_MODE", "Play")


def open_conversation(player, resident, button):
    world, pc, pawn = player
    location = resident.get_actor_location()
    yield from walk(player, (location.x, location.y, location.z))
    require(pc.find_town_resident() == resident, f"Cannot talk to {resident.get_actor_label()} from the path")
    approach = pawn.get_actor_location()
    pawn.set_actor_location(unreal.Vector(location.x, location.y, approach.z), True, False)
    require((pawn.get_actor_location() - location).length2d() >= 56,
            f"The player capsule walked through {resident.get_actor_label()}")
    pawn.set_actor_location(approach, False, True)
    yield from tap(world, pc, button)
    require(pc.get_active_resident() == resident, f"Interact did not start {resident.get_actor_label()}'s conversation")
    return str(pc.get_resident_reply())


def play():
    player = yield from wait_until(lambda: get_player("L_CoastalHometown"), 150, "Hometown did not start in PIE")
    world, pc, pawn = player
    instance = unreal.GameplayStatics.get_game_instance(world)
    brain = next((item for item in unreal.ObjectIterator(unreal.CometforgeSubsystem)
                  if item.get_outer() == instance), None)
    require(brain is not None, "Cometforge is missing from the running game")
    residents = {str(resident.get_editor_property("resident_id")): resident
                 for resident in actors(world, "ABTownResident")}
    require(set(residents) == {MARA, ORREN}, "Both authored residents must be present in the map")
    for resident in residents.values():
        mesh = resident.get_editor_property("mesh")
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(mesh)
        feet = center.z - extent.z
        require(mesh.get_skeletal_mesh_asset() and mesh.is_visible() and 70 <= extent.z <= 95 and
                abs(feet - resident.get_actor_location().z) < 8,
                f"{resident.get_actor_label()} is not standing on the scene floor. Mesh bottom Z={feet:.1f}")
    if MODE == "Fresh":
        require(not pc.has_completed_opening() and not brain.get_memory_snapshot().get_editor_property("npcs"),
                "A new campaign slot inherited the other slot's quest or resident memory")
        unreal.log("AB_HOMETOWN_RESIDENTS_FRESH_OK no memory carried into a new slot")
        return
    if MODE == "Reload":
        require(pc.has_completed_opening(), "The reunion state was lost on restart")
        require(brain.has_story_flag(MARA, "met") and brain.has_story_flag(ORREN, "met") and
                brain.has_story_flag(MARA, "oath-sworn"), "The save lost the residents' independent story flags")
        snapshot = brain.get_memory_snapshot().get_editor_property("npcs")
        require(MARA in snapshot and ORREN in snapshot, "The save lost the residents' conversations")
        memory = [str(record.get_editor_property("content")).lower()
                  for record in snapshot[MARA].get_editor_property("records")]
        require(any("morning on the quay" in line for line in memory), "The save lost Mara's model conversation")
        greeting = yield from open_conversation(player, residents[MARA], "E")
        require(greeting.startswith("Good to see you again"), "Mara delivered her first greeting after reloading")
        require(not brain.is_model_loaded(), "Reloading and greeting should keep the model unloaded")
        if RENDERED:
            at = residents[MARA].get_actor_location()
            side = unreal.Vector(at.x + 20, at.y - 102, pawn.get_actor_location().z)
            require(pawn.set_actor_location(side, True, False), "Could not frame Mara beside the field leader")
            yield from wait(world, 0.65)
            OUTPUT.mkdir(parents=True, exist_ok=True)
            yield from capture(world, pc, "HometownMaraGreeting.png")
        unreal.log("AB_HOMETOWN_RESIDENTS_RELOAD_OK memory, greetings and oath survived restart")
        return
    require(not brain.is_model_loaded() and not brain.has_story_flag(MARA, "met"), "Use a fresh hometown test slot")
    yield from wait_until(pc.is_field_selection_open, 15, "Expected to select a field leader")
    yield from tap(world, pc, "Down")
    yield from tap(world, pc, "Enter")
    require(str(pc.get_field_representative()) == "ArmedTurtle", "Choosing the field leader failed")
    gold = pc.get_party_gold()
    oath_before = pc.has_completed_opening()
    require(not oath_before, "Use a save from before the reunion")
    greeting = yield from open_conversation(player, residents[MARA], "E")
    require(greeting.startswith("Mind the wet boards"), "Mara did not deliver her first greeting")
    require(brain.has_story_flag(MARA, "met") and not brain.has_story_flag(ORREN, "met"),
            "The first greeting leaked into another resident's memory")
    yield from tap(world, pc, "Enter")
    require("three days" in str(pc.get_resident_reply()), "The authored eclipse account did not play")
    yield from tap(world, pc, "Down")
    yield from tap(world, pc, WEST)
    require("Meet the others" in str(pc.get_resident_reply()) and "may take the inland road" not in brain.get_active_canon(MARA),
            "The early route reply contained post-oath information")
    require(not brain.is_model_loaded() and not pc.has_completed_opening(), "The early topics loaded the model or changed the quest")
    rejected = brain.check_reply(MARA, "We should ask the Abyssal Reaper.")
    require("Abyssal Reaper" not in rejected, "Mara's late-game spoiler guard did not deflect the reply")
    yield from tap(world, pc, "Gamepad_DPad_Down")
    yield from tap(world, pc, WEST)
    yield from wait_until(lambda: str(pc.get_resident_reply()) not in ("", "Thinking…"), 100,
                          "Mara's local model did not return a reply")
    reply = str(pc.get_resident_reply())
    require(brain.is_model_loaded() and reply and not reply.startswith("[Cometforge]") and
            "We mend the nets before the boats come in." not in reply,
            f"Mara did not return a generated answer: {reply}")
    require(not any(term in reply.casefold() for term in ("abyssal reaper", "calamity heart", "nerathis", "as an ai", "the five")),
            "Mara's generated answer included blocked content")
    if RENDERED:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        yield from capture(world, pc, "HometownMaraDialogue.png")
    unreal.log(f"AB_HOMETOWN_RESIDENT_LOCAL_REPLY {reply}")
    yield from tap(world, pc, "Escape")
    require(not pc.get_active_resident() and not pc.has_completed_opening() and pc.get_party_gold() == gold,
            "Mara's dialogue changed the quest or wallet")

    greeting = yield from open_conversation(player, residents[ORREN], WEST)
    require(greeting.startswith("Orren. I look after the road"), "Orren's first greeting did not play")
    require(brain.has_story_flag(ORREN, "met"), "Orren's greeting did not update his own memory")
    yield from tap(world, pc, "Gamepad_FaceButton_Right")
    require(not pc.get_active_resident(), "Controller cancel did not dismiss the conversation")

    reunion, = [scene for scene in actors(world, "ABOpeningGathering")
                if str(scene.get_editor_property("story_discovery")) == "None"]
    entrance = reunion.get_editor_property("interaction_bounds").get_world_location()
    yield from walk(player, (entrance.x, entrance.y, entrance.z))
    require(pc.find_opening_gathering() == reunion, "Townsfolk interrupted the opening reunion prompt")
    yield from tap(world, pc, "E")
    require(reunion.is_open_for(pc), "The reunion did not start")
    for _ in range(12):
        if not reunion.is_open_for(pc):
            break
        yield from wait(world, 0.10)
        yield from tap(world, pc, WEST)
    require(pc.has_completed_opening(), "The authored reunion did not complete")
    yield from open_conversation(player, residents[MARA], "E")
    yield from tap(world, pc, "Down")
    yield from tap(world, pc, "Enter")
    require("sworn the oath" in str(pc.get_resident_reply()) and brain.has_story_flag(MARA, "oath-sworn") and
            "may take the inland road" in brain.get_active_canon(MARA),
            "Mara did not use the post-oath script and canon after the reunion")
    require(pawn.get_controller() == pc and pc.get_party_gold() == gold, "The resident dialogue changed party state")
    unreal.log("AB_HOMETOWN_RESIDENTS_PIE_OK 2 residents, local model, protected reunion and saved memory")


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


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "").startswith("AetherboundResidentPIE"),
        "Use an isolated AetherboundResidentPIE save slot")
require(LEVELS.load_level(HOMETOWN), f"Could not load {HOMETOWN}")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
