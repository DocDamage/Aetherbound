"""Exercise staged party and enemy contact with the equipped market fixture on Far-Side Ridge."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from expedition_party_pie import RIDGE_ZONE, SHOP_PROMPT, SHOP_SWORD, VEST, aim, walk_to
from region_pie_helpers import LEVELS, command, get_player, require, tap, wait, wait_until
from commission_expedition_party import FAR_ROUTE
from commission_ironreach_industry import MARKET


PHASE = unreal.ABPartyBattlePhase
STRIKE = unreal.ABPartyBattleCommand.STRIKE
ROSTER = ("DragonMaster", "ArmedTurtle", "GalanMonster", "Panda", "GodBeing")
FIRST_ROUND_POWER = (8, 6, 9, 11, 6)
WEAPONS = (
    "ironreach.rail-spear",
    "ironreach.riveter-axe",
    "ironreach.foundry-hammer",
    SHOP_SWORD,
    "ironreach.conductor-staff",
)
ARMED_POWER = (12, 10, 14, 11, 9)
ENEMY = -1
MAX_CONTACT_ERROR = 2
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
ALL_ARMED = os.environ.get("AB_PARTY_CONTACT_ALL_ARMED") == "1"
CHECK_MELEE_TRACE = os.environ.get("AB_PARTY_CONTACT_MELEE_TRACE") == "1"
RENDER = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve()/"PartyContact"
NAV = unreal.WBLevelTools


def party_health(battle):
    return [battle.get_member_health(i) for i in range(len(ROSTER))]


def preview(player, name):
    if RENDER:
        world, pc, _ = player
        path = OUTPUT/f"{name}.png"
        command(world, pc, f'HighResShot 1280x720 filename="{path.as_posix()}"')


def start_action(player, battle):
    _, pc, _ = player
    require(NAV.send_pie_key(pc, "E", True), "Could not confirm the attack input")
    try:
        yield from wait_until(lambda: battle.get_phase() == PHASE.EXECUTING_ATTACK, 6,
                              "The staged actor skipped the execution phase")
    finally:
        require(NAV.send_pie_key(pc, "E", False), "Could not release attack input")


def contact(player, battle, stage, attacker, defender, expected_loss, armed, picture=None):
    world, _, _ = player
    start_hp = party_health(battle)
    enemy_hp = battle.get_enemy_health()
    before = enemy_hp if defender == ENEMY else start_hp[defender]
    origin = stage.get_combatant_position(attacker)
    target = stage.get_combatant_position(defender)
    name = "Forge Guardian" if attacker == ENEMY else ROSTER[attacker]
    initial_range = (target-origin).length2d()
    require(initial_range > 120, f"{name} began within striking reach instead of occupying a mark")
    yield from start_action(player, battle)
    started = unreal.GameplayStatics.get_time_seconds(world)
    require(party_health(battle) == start_hp and battle.get_enemy_health() == enemy_hp,
            f"{name} changed HP when its action started")
    farthest_approach = 0
    pre_contact_frames = 0
    geometric_samples_before_damage = 0

    def health():
        return battle.get_enemy_health() if defender == ENEMY else battle.get_member_health(defender)

    while health() == before:
        moved = initial_range-(target-stage.get_combatant_position(attacker)).length2d()
        require(battle.get_phase() == PHASE.EXECUTING_ATTACK, f"{name} left the execution phase before damage")
        require(party_health(battle) == start_hp and battle.get_enemy_health() == enemy_hp,
                f"{name} changed another combatant's HP before contact")
        pre_contact_frames += int(moved > 15)
        geometric_samples_before_damage += int(stage.get_last_contact_error() >= 0)
        farthest_approach = max(farthest_approach, moved)
        require(unreal.GameplayStatics.get_time_seconds(world)-started < 8, f"{name} never dealt damage")
        yield

    current = health()
    miss = stage.get_last_contact_error()
    require(farthest_approach > 70 and pre_contact_frames >= 2,
            f"{name} dealt damage without a visible approach: {farthest_approach:.1f} cm")
    require(0 <= miss <= MAX_CONTACT_ERROR, f"{name} missed the contact target by {miss:.2f} cm")
    require(stage.was_last_contact_armed() == armed, f"{name} used the wrong weapon state")
    if CHECK_MELEE_TRACE:
        require(stage.was_last_contact_traced() and stage.did_last_contact_trace_hit(),
                f"Melee Trace did not confirm {name}'s contact with the selected target")
    require(before-current == expected_loss, f"Wrong contact damage for {name}: {before-current}, expected {expected_loss}")
    require(battle.get_phase() == PHASE.EXECUTING_ATTACK and (stage.get_combatant_position(attacker)-origin).length2d() > 60,
            f"{name} returned or advanced the turn before the damage frame")
    if picture:
        preview(player, picture)
    impact_time = unreal.GameplayStatics.get_time_seconds(world)-started

    yield from wait_until(lambda: battle.get_phase() != PHASE.EXECUTING_ATTACK, 9,
                          f"{name} did not finish its focused attack and retreat")
    home_error = (stage.get_combatant_position(attacker)-origin).length()
    require(home_error < 3 and health() == current, f"{name} did not return to its mark or applied damage twice")
    expected_party = start_hp.copy()
    if defender != ENEMY:
        expected_party[defender] = current
    require(party_health(battle) == expected_party and battle.get_enemy_health() == (current if defender == ENEMY else enemy_hp),
            f"{name} changed an unintended combatant's HP")
    report = {"attacker": name, "defender": "Forge Guardian" if defender == ENEMY else ROSTER[defender],
              "armed": armed, "approach_cm_before_hp_changed": round(farthest_approach, 2),
              "moving_frames_with_no_damage": pre_contact_frames, "seconds_to_damage": round(impact_time, 3),
              "geometric_samples_before_damage": geometric_samples_before_damage,
              "contact_error_cm": round(miss, 3), "hp_before": before, "hp_after": current,
              "return_error_cm": round(home_error, 3)}
    unreal.log(f"AB_PARTY_CONTACT_STRIKE_OK {report}")
    return report


def verify_trace_miss(player, battle, stage):
    world, _, _ = player
    receivers = unreal.GameplayStatics.get_all_actors_with_tag(world, "ABBattleMeleeReceiver")
    require(len(receivers) == 1, "Expected one strike receiver for the current encounter")
    receiver = receivers[0]
    enemy_before = battle.get_enemy_health()
    party_before = party_health(battle)
    actor = battle.get_acting_member()
    mark = stage.get_combatant_position(actor)
    receiver.set_actor_enable_collision(False)
    try:
        yield from start_action(player, battle)
        yield from wait_until(lambda: battle.get_phase() != PHASE.EXECUTING_ATTACK, 9,
                              "The blocked strike did not finish")
        require(stage.was_last_contact_traced() and not stage.did_last_contact_trace_hit(),
                "The trace reported a contact with its receiver disabled")
        require(battle.get_enemy_health() == enemy_before and party_health(battle) == party_before,
                "The strike still applied damage without contact")
        require((mark - stage.get_combatant_position(actor)).length() < 3 and battle.get_acting_member() != actor,
                "The miss failed to restore the attacker and advance the turn")
    finally:
        receiver.set_actor_enable_collision(True)
    unreal.log("AB_MELEE_TRACE_MISS_PIE_OK no damage, attacker returned, turn advanced")


def ridge_fight(player):
    world, pc, pawn = player
    candidates = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ABPartyBattleEncounter)
    encounters = [actor for actor in candidates if str(actor.get_editor_property("encounter_id")) == RIDGE_ZONE]
    require(len(encounters) == 1, "Could not identify the Far-Side Ridge encounter")
    stage = encounters[0]
    require("forge guardian" in str(stage.get_editor_property("enemy_name")).lower(), "Ridge does not use the Forge Guardian")
    if CHECK_MELEE_TRACE:
        for actor in candidates:
            if actor != stage and actor.get_editor_property("random_encounter"):
                actor.set_editor_property("random_encounter", False)
    battle = pc.get_party_battle()
    yield from walk_to(player, (-243, 0, 0))
    aim(player, (1154, 0, 0))
    yield from wait_until(battle.is_battle_open, 35, "Walking the ridge did not trigger its battle")
    require(pc.get_view_target() == stage and battle.get_visible_party_count() == 5,
            f"Expected the Forge Guardian's five-member stage. View={pc.get_view_target()}, party={battle.get_visible_party_count()}")
    return battle, stage


def finish_fight(world, pc, battle):
    for _ in range(25):
        if battle.get_phase() == PHASE.RESULT:
            break
        yield from tap(world, pc, "E")
        yield from wait_until(lambda: battle.get_phase() != PHASE.EXECUTING_ATTACK, 45,
                              "The remaining attacks did not finish")
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, "The contact fight did not reach victory")
    yield from tap(world, pc, "E")


def buy_test_weapons(player):
    world, pc, _ = player
    battle, stage = yield from ridge_fight(player)
    gold = pc.get_party_gold()
    # Fund the equipment fixture through a reward override on this PIE actor only.
    stage.set_editor_property("gold_reward", 136)
    yield from finish_fight(world, pc, battle)
    require(pc.get_party_gold() == gold+136, "The test battle did not fund the shop")
    unreal.GameplayStatics.open_level(world, MARKET)
    market = yield from wait_until(lambda: get_player("L_RivetMarket"), 120, "Rivet Market did not open")
    world, pc, _ = market
    yield from walk_to(market, SHOP_PROMPT)
    yield from tap(world, pc, "E")
    require(pc.is_equipment_open(), "The restored shop did not open")
    for i, (warrior, weapon) in enumerate(zip(ROSTER, WEAPONS, strict=True)):
        if i:
            yield from tap(world, pc, "Right")
            yield from tap(world, pc, "Down")
        if str(pc.get_equipped_gear(warrior, True)) != weapon:
            yield from tap(world, pc, "Enter")
            require(str(pc.get_equipped_gear(warrior, True)) == weapon, f"{warrior} did not equip {weapon}")
    require(pc.get_party_gold() == gold, "The four purchases did not deduct 136 gold")
    yield from tap(world, pc, "Escape")
    unreal.GameplayStatics.open_level(world, FAR_ROUTE)
    return (yield from wait_until(lambda: get_player("L_FarSideRoute"), 120, "Rivet Market did not return to the ridge"))


def run():
    player = yield from wait_until(lambda: get_player("L_FarSideRoute"), 120, "Far-Side Ridge did not open")
    if ALL_ARMED and tuple(str(player[1].get_equipped_gear(warrior, True)) for warrior in ROSTER) != WEAPONS:
        player = yield from buy_test_weapons(player)
        require(tuple(str(player[1].get_equipped_gear(warrior, True)) for warrior in ROSTER) == WEAPONS,
                "The five equipped weapons did not survive map travel")
    world, pc, pawn = player
    require(str(pc.get_equipped_gear("Panda", True)) == SHOP_SWORD and str(pc.get_equipped_gear("Panda", False)) == VEST,
            "The isolated market fixture did not bring Panda’s bought sword and Pell’s vest")
    field = str(pc.get_field_representative())
    gold = pc.get_party_gold()
    battle, stage = yield from ridge_fight(player)
    require(battle.get_member_max_health(3) == 33 and battle.get_member_health(3) == 33, "Pell’s vest did not apply 7 HP")
    report = {"encounter": RIDGE_ZONE, "field_representative": field, "gold_before": gold,
              "opening_party_hp": party_health(battle), "measured_attacks": []}

    def save():
        (OUTPUT/"PIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")

    for i, damage in enumerate(ARMED_POWER if ALL_ARMED else FIRST_ROUND_POWER):
        require(battle.get_phase() == PHASE.PARTY_TURN and battle.get_acting_member() == i and
                battle.get_selected_command() == STRIKE, f"Expected {ROSTER[i]} to be ready to Strike")
        # Warriors with no purchased weapon still carry their class's signature weapon.
        report["measured_attacks"].append((yield from contact(player, battle, stage, i, ENEMY, damage, True,
                                                            "PandaSwordContact" if i == 3 else None)))
        save()
    require(battle.get_phase() == PHASE.ENEMY_TURN, "The enemy did not wait for the full party")
    focus = min(range(len(ROSTER)), key=battle.get_member_health)
    require(focus == 4, "The first focused strike should target God Being, who starts with the lowest HP")
    power = stage.get_editor_property("enemy_power")
    report["measured_attacks"].append((yield from contact(player, battle, stage, ENEMY, focus, power, False,
                                                        "ForgeGuardianContact")))
    save()
    if CHECK_MELEE_TRACE:
        yield from verify_trace_miss(player, battle, stage)

    yield from finish_fight(world, pc, battle)
    require(not battle.is_battle_open() and not stage.is_cleared() and pc.get_view_target() == pawn and
            str(pc.get_field_representative()) == field and pc.get_party_gold() == gold+34,
            "Victory did not restore field control and add the ridge reward exactly once")
    if RENDER:
        for image in ("PandaSwordContact", "ForgeGuardianContact"):
            yield from wait_until((OUTPUT/f"{image}.png").is_file, 12, f"No contact frame saved for {image}")
    report.update(gold_after=pc.get_party_gold(), battle_result="Victory", field_restored=True)
    save()
    equipment = "all-five-weapons" if ALL_ARMED else "market-fixture"
    unreal.log(f"AB_PARTY_CONTACT_PIE_OK party=5 enemy=1 equipment={equipment} field=restored")


def main():
    require(re.fullmatch(r"AetherboundPartyContactPIE_[0-9a-f]{32}", SLOT), "Use a dedicated party contact PIE save slot")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "Copy the equipped market fixture into the isolated save slot")
    require(LEVELS.load_level(FAR_ROUTE), "Could not open Far-Side Ridge")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = run()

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
