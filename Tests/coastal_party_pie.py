"""Verify five cosmetic leaders, the reunion, and a turn-based battle through input in PIE."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, actors, capture, check_arrival, get_player, require, tap, wait_until
from commission_coastal_party_encounter import ENCOUNTER_ID, HOMETOWN

SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RELOAD = os.environ.get("AB_COASTAL_PARTY_RELOAD") == "1"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
WEST = "Gamepad_FaceButton_Left"
SOUTH = "Gamepad_FaceButton_Bottom"
DOWN = "Gamepad_DPad_Down"
ROSTER = (
    ("DragonMaster", "dragon-master-hand-plants"),
    ("ArmedTurtle", "armed-turtle-hand-plants"),
    ("GalanMonster", "galan-monster-hand-plants"),
    ("Panda", "panda-hand-plants"),
    ("GodBeing", "god-being-hand-plants"),
)


def appearance(pawn):
    skin = pawn.get_component_by_class(unreal.SkeletalMeshComponent)
    mesh = skin.get_skeletal_mesh_asset()
    return mesh.get_name() if mesh else ""


def movement_limits(pawn):
    capsule = pawn.get_component_by_class(unreal.CapsuleComponent)
    movement = pawn.get_editor_property("character_movement")
    return [capsule.get_scaled_capsule_radius(), capsule.get_scaled_capsule_half_height(),
            movement.get_editor_property("max_walk_speed")]


def approach(world, pc, pawn, position, predicate):
    nav = unreal.WBLevelTools
    extent = unreal.Vector(60, 60, 170)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    end = nav.project_navigation_point(world, position, extent)
    require(start is not None and end is not None, f"No navigable approach near {position}")
    path = nav.find_navigation_path(pawn, start, end)
    require(path and path.is_valid() and not path.is_partial(), f"Disconnected approach near {position}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, end)
    yield from wait_until(predicate, 42, f"Player did not reach the interaction near {position}")
    pc.stop_movement()
    pawn.get_editor_property("character_movement").stop_movement_immediately()
    return round(path.get_path_length(), 1)


def press_to_complete_gathering(world, pc, pawn):
    scene, = actors(world, "ABOpeningGathering")
    trigger = scene.get_editor_property("interaction_bounds")
    length = yield from approach(world, pc, pawn, trigger.get_world_location(),
                                 lambda: pc.find_opening_gathering() == scene)
    yield from tap(world, pc, "E")
    require(scene.is_open_for(pc) and scene.get_visible_cast_count() == 5,
            "The gathering did not show the whole party")
    if RENDERED:
        yield from capture(world, pc, "CoastalPartyReunion.png")
    pages = 0
    while scene.is_open_for(pc):
        require(pages < 12, "The opening did not complete")
        yield from tap(world, pc, SOUTH if pages % 2 else WEST)
        pages += 1
    require(pc.has_completed_opening() and pc.get_view_target() == pawn,
            "Completing the reunion did not restore the field")
    return {"approach_cm": length, "pages": pages}


def pier_encounter(world):
    encounter, = [candidate for candidate in actors(world, "ABPartyBattleEncounter")
                   if str(candidate.get_editor_property("encounter_id")) == ENCOUNTER_ID]
    return encounter


def first_battle(world, pc, pawn):
    encounter = pier_encounter(world)
    length = yield from approach(world, pc, pawn, encounter.get_actor_location(),
                                 lambda: pc.find_party_encounter() == encounter)
    yield from tap(world, pc, WEST)
    battle = pc.get_party_battle()
    require(battle.is_battle_open() and pc.get_view_target() == encounter, "The dock battle camera did not open")
    require(encounter.get_visible_party_count() == 5, "The new dock stage did not show the five warriors")
    require(battle.get_acting_member() == 0, "The chosen field leader changed battle order")
    health = [battle.get_member_health(i) for i in range(5)]
    require(all(hp > 0 for hp in health), "The battle did not open with all five able to act")
    yield from tap(world, pc, DOWN)
    require(battle.get_selected_command() == unreal.ABPartyBattleCommand.GUARD, "D-pad did not select Guard")
    yield from tap(world, pc, SOUTH)
    require(battle.get_acting_member() == 1, "One confirm did not advance exactly one warrior")
    if RENDERED:
        yield from capture(world, pc, "CoastalPartyBattle.png")
    turns = 1
    while battle.get_phase() != unreal.ABPartyBattlePhase.RESULT:
        require(turns < 26, "The pier battle did not resolve")
        yield from tap(world, pc, "Enter" if turns % 2 else SOUTH)
        yield from wait_until(lambda: battle.get_phase() != unreal.ABPartyBattlePhase.EXECUTING_ATTACK, 45,
                              "The pier attack did not finish")
        turns += 1
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY,
            "The expected strikes did not defeat the Sentinel")
    yield from tap(world, pc, "Enter")
    require(not battle.is_battle_open() and encounter.is_cleared() and pc.get_view_target() == pawn,
            "Victory did not restore the field view and clear the encounter")
    return {"approach_cm": length, "starting_party_hp": health, "actions": turns}


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_CoastalHometown"), 165, "Hometown did not start")
    yield from check_arrival(world, pawn, "DefaultArrival")
    if RELOAD:
        require(not pc.is_field_selection_open() and str(pc.get_field_representative()) == ROSTER[4][0],
                "The saved field representative was not restored")
        require(appearance(pawn) == ROSTER[4][1] and pc.has_completed_opening(),
                "The prior mesh or completed reunion was lost")
        encounter = pier_encounter(world)
        require(encounter.is_cleared(), "The Sentinel victory was lost")
        limits = movement_limits(pawn)
        yield from tap(world, pc, "Gamepad_Special_Right")
        require(pc.is_field_selection_open(), "Menu did not open the field-leader selector")
        yield from tap(world, pc, DOWN)
        yield from tap(world, pc, SOUTH)
        require(str(pc.get_field_representative()) == ROSTER[0][0] and appearance(pawn) == ROSTER[0][1] and
                movement_limits(pawn) == limits and pc.has_completed_opening() and encounter.is_cleared(),
                "Swapping the active field appearance changed the party's exploration or combat progress")
        unreal.log("AB_COASTAL_PARTY_RELOAD_OK")
        return
    require(pc.is_field_selection_open() and not pc.has_completed_opening(), "Startup skipped the field choice")
    limits = movement_limits(pawn)
    for index, (name, mesh) in enumerate(ROSTER):
        require(appearance(pawn) == mesh, f"The selector did not preview {name}: {appearance(pawn)}")
        require(movement_limits(pawn) == limits, f"Changing the field model changed movement for {name}")
        if index < len(ROSTER) - 1:
            yield from tap(world, pc, DOWN if index % 2 else "Down")
    if RENDERED:
        yield from capture(world, pc, "CoastalPartySelector.png")
    yield from tap(world, pc, SOUTH)
    require(not pc.is_field_selection_open() and str(pc.get_field_representative()) == ROSTER[4][0],
            "South did not commit the starting leader")
    yield from tap(world, pc, "Tab")
    yield from tap(world, pc, DOWN)
    require(appearance(pawn) == ROSTER[0][1], "Field switching did not wrap to the first member")
    yield from tap(world, pc, "Gamepad_FaceButton_Right")
    require(appearance(pawn) == ROSTER[4][1] and not pc.is_field_selection_open(),
            "Cancel did not restore the selected warrior")
    gathering = yield from press_to_complete_gathering(world, pc, pawn)
    battle = yield from first_battle(world, pc, pawn)
    require(str(pc.get_field_representative()) == ROSTER[4][0] and movement_limits(pawn) == limits,
            "Story or combat changed the field representative or movement")
    report = {"leader": str(pc.get_field_representative()), "appearance_count": len(ROSTER),
              "shared_movement": limits, "gathering": gathering, "battle": battle}
    (OUTPUT / "CoastalPartyPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_COASTAL_PARTY_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundCoastalPIE_[0-9a-f]{32}", SLOT), "Supply an isolated coastal party slot")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0) == RELOAD, "Slot state did not match the test")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(HOMETOWN), "Could not open the hometown")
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
