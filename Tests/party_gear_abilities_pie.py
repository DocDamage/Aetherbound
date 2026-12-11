"""Exercise equipment effects in real Frostheim and Nerathis encounters."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, command, get_player, require, wait_until


ROOT = "/Game/Aetherbound/World"
VAULT = f"{ROOT}/Frostheim/GlacierVault/L_GlacierVault"
PASS = f"{ROOT}/Frostheim/SnowlinePass/L_SnowlinePass"
SANCTUM = f"{ROOT}/Nerathis/LanternSanctum/L_LanternSanctum"
CRUCIBLE = f"{ROOT}/Ashlands/EclipseCrucible/L_EclipseCrucible"
CHECK_MELEE_TRACE = os.environ.get("AB_PARTY_CONTACT_MELEE_TRACE") == "1"
TARGET_ONLY = os.environ.get("AB_PARTY_CONTACT_MELEE_TRACE") == "target-only"
Phase = unreal.ABPartyBattlePhase
Command = unreal.ABPartyBattleCommand
DRAGON, GALAN, PANDA, GOD = 0, 2, 3, 4


def battle_ready(battle, phase, round_number, warrior=None):
    return (battle.get_phase() == phase and battle.get_round() == round_number and
            (warrior is None or battle.get_acting_member() == warrior))


def ready(battle, phase, round_number, warrior=None):
    yield from wait_until(lambda: battle_ready(battle, phase, round_number, warrior), 60,
                          f"Expected {phase} in round {round_number}, warrior {warrior}")


def guard(battle, round_number, first, stop=5):
    for warrior in range(first, stop):
        yield from ready(battle, Phase.PARTY_TURN, round_number, warrior)
        battle.move_selection(1)
        require(battle.get_selected_command() == Command.GUARD, "Could not choose Guard")
        battle.confirm_selection()


def encounter(world, pc, key):
    target, = [actor for actor in actors(world, "ABPartyBattleEncounter")
               if str(actor.get_editor_property("encounter_id")) == key]
    battle = pc.get_party_battle()
    require(battle.start_encounter(target), f"Could not start {key}")
    require(battle.get_visible_party_count() == 5 and battle.get_enemy_count() == 1, f"Unexpected formation for {key}")
    return battle, target


def verify_selected_foe():
    world, pc, _ = yield from wait_until(lambda: get_player("L_EclipseCrucible"), 80, "The Eclipse Crucible did not load")
    stage, = [actor for actor in actors(world, "ABPartyBattleEncounter")
              if str(actor.get_editor_property("encounter_id")) == "ashlands.grey-ford.cinder-sentinel"]
    battle = pc.get_party_battle()
    require(battle.start_encounter(stage) and battle.get_visible_party_count() == 5 and battle.get_enemy_count() == 2,
            "Expected the Cinder Sentinel and its watch against the full party")
    health = [battle.get_enemy_health_at(slot) for slot in range(2)]
    battle.confirm_selection()
    require(battle.get_phase() == Phase.CHOOSING_TARGET, "The two-foe encounter did not offer target selection")
    battle.move_selection(1)
    require(battle.get_target_enemy() == 1, "Could not select the Cinder watch")
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 1, 1)
    require(stage.was_last_contact_traced() and stage.did_last_contact_trace_hit(), "The trace did not confirm the Cinder watch")
    require(battle.get_enemy_health_at(0) == health[0] and battle.get_enemy_health_at(1) < health[1],
            "The strike did not damage only the selected second foe")
    unreal.log("AB_MELEE_TRACE_SELECTION_PIE_OK second enemy hit, first enemy health unchanged")


def verify():
    world, pc, _ = yield from wait_until(lambda: get_player("L_GlacierVault"), 100, "Glacier Vault did not load")
    require(str(pc.get_equipped_gear("DragonMaster", True)) == "gear.sharkhookspear", "The Sharkhook spear fixture was not loaded")
    require(str(pc.get_equipped_off_hand("Panda")) == "frostheim.oath-shield", "Panda's Oath shield was not loaded")
    require(pc.get_party_rank() == 1, "The fixture's rank changed")
    battle, dragon = encounter(world, pc, "frostheim.glacier-vault.frostbound-dragon")
    foe_before = battle.get_enemy_health()
    dragon_before = battle.get_member_health(DRAGON)
    battle.move_selection(-1)
    battle.move_selection(-1)
    require(battle.get_selected_command() == Command.JUMP, "Could not select DragonMaster's Jump")
    battle.confirm_selection()
    require(battle.is_member_airborne(DRAGON) and battle.get_enemy_health() == foe_before, "Jump damaged the foe during launch")
    yield from guard(battle, 1, 1)
    yield from ready(battle, Phase.ENEMY_TURN, 1)
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 2, 1)
    require(battle.get_member_health(DRAGON) == dragon_before, "DragonMaster took damage while airborne")
    require(foe_before - battle.get_enemy_health() == 34, "Sharkhook's landing did not include its gear bonus")
    if CHECK_MELEE_TRACE:
        require(dragon.was_last_contact_traced() and dragon.did_last_contact_trace_hit(),
                "Melee Trace did not confirm DragonMaster's landing strike")
        unreal.log("AB_MELEE_TRACE_JUMP_PIE_OK airborne for the enemy turn, traced landing, 34 damage")
    panda_before = battle.get_member_health(PANDA)
    yield from guard(battle, 2, 1)
    yield from ready(battle, Phase.ENEMY_TURN, 2)
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 3, 0)
    panda_hit = (dragon.get_editor_property("enemy_power") + 6 - 8 - 4 - 3) // 2
    require(panda_before - battle.get_member_health(PANDA) == panda_hit, "Panda's armor and shield did not reduce the boss surge")
    wounded = battle.get_member_health(DRAGON)
    require(battle.get_member_max_health(DRAGON) - wounded >= 9, "The surge did not leave enough damage to verify Rally")
    yield from guard(battle, 3, 0, PANDA)
    recovering = battle.get_enemy_health()
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 3, GOD)
    require(recovering - battle.get_enemy_health() == 17, "Iron Briar's follow-up did not exploit the recovery round")
    battle.move_selection(-1)
    require(battle.get_selected_command() == Command.TECHNIQUE, "Could not select God Being's Rally")
    battle.confirm_selection()
    require(battle.get_member_health(DRAGON) - wounded == 9, "Rally did not receive the staff's healing bonus")
    unreal.log(f"AB_GEAR_ABILITIES_FROST_PIE_OK Jump=34 guarded_surge={panda_hit} recovery_strike=17 Rally=9")

    command(world, pc, f"open {PASS}")
    world, pc, _ = yield from wait_until(lambda: get_player("L_SnowlinePass"), 80, "Snowline Pass did not load")
    battle, giant = encounter(world, pc, "frostheim.snowline-pass.switchback.troll.roster.frostgiant")
    require(giant.get_editor_property("enemy_guard") is not None, "The frost giant has no guard action")
    yield from guard(battle, 1, 0)
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 2, 0)
    yield from guard(battle, 2, 0, GALAN)
    before = battle.get_enemy_health()
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 2, PANDA)
    require(before - battle.get_enemy_health() == 11, "Foundry hammer did not penetrate the frost giant's guard")
    unreal.log("AB_GEAR_ABILITIES_GUARD_PIE_OK foundry hammer chipped through two points of enemy guard")

    command(world, pc, f"open {SANCTUM}")
    world, pc, _ = yield from wait_until(lambda: get_player("L_LanternSanctum"), 80, "Lantern Sanctum did not load")
    battle, caster = encounter(world, pc, "nerathis.sanctum.pillar-walk.automaton.roster.glasssaint")
    require(caster.get_editor_property("enemy_cast") is not None, "The glass saint has no spell to test")
    yield from guard(battle, 1, 0)
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 2, 0)
    before = battle.get_member_health(GOD)
    yield from guard(battle, 2, 0)
    battle.confirm_selection()
    yield from ready(battle, Phase.PARTY_TURN, 3, 0)
    attack = caster.get_editor_property("enemy_power") - 3
    ward_hit = max(1, (attack - 2) // 2)
    require(before - battle.get_member_health(GOD) == ward_hit, "God Being's cloak did not reduce the glass saint's spell")
    require(ward_hit < max(1, attack // 2), "The spell test power cannot distinguish the ward")
    unreal.log(f"AB_GEAR_ABILITIES_SPELL_PIE_OK spell damage fell from {attack // 2} to {ward_hit}")
    if CHECK_MELEE_TRACE:
        command(world, pc, f"open {CRUCIBLE}")
        yield from verify_selected_foe()


def tick(_):
    if task.gi_running:
        return
    try:
        next(task)
        return
    except StopIteration:
        if not TARGET_ONLY:
            unreal.log("AB_GEAR_ABILITIES_PIE_OK")
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == "AetherboundGearAppearancePIE", "Use the dedicated gear automation slot")
unreal.SystemLibrary.execute_console_command(WORLDS.get_editor_world(), "Aetherbound.TestGearAppearanceFixture abilities")
require(LEVELS.load_level(CRUCIBLE if TARGET_ONLY else VAULT), "Could not open the combat test level")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
task = verify_selected_foe() if TARGET_ONLY else verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
