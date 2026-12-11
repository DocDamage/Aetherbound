"""Verify the hometown ambush, Pell's follow-up, and the revived shop."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opening_gathering_pie as opening
from ironreach_chapter_pie import identified, scene, shot, walk_to
from region_pie_helpers import LEVELS, OUTPUT, get_player, require, tap, wait, wait_until
from commission_expedition_party import FOLLOW_UP, RIDGE_ZONE, SHOP_PROMPT, TROLL_ZONE, VEST

NAV = unreal.WBLevelTools
WEST = "Gamepad_FaceButton_Left"
RESULT = unreal.ABPartyBattlePhase.RESULT
ENEMY_TURN = unreal.ABPartyBattlePhase.ENEMY_TURN
EXECUTING = unreal.ABPartyBattlePhase.EXECUTING_ATTACK
MODE = os.environ.get("AB_EXPEDITION_TEST_MODE", "Road")
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
SHOP_SWORD = "ironreach.wayfarer-sword"
PANDA = "Panda"
CHECK_INVENTORY = os.environ.get("AB_CHECK_ADVANCED_INVENTORY") == "1"


def check_party_inventory(pc, *names):
    if not CHECK_INVENTORY:
        return
    backend_class = unreal.load_class(None, "/Script/AdvancedInventorySystem.InventoryComponent")
    require(backend_class, "Advanced Inventory is not loaded")
    components = pc.get_components_by_class(backend_class)
    require(len(components) == 1, "The shared party should have one Advanced Inventory component")
    received = sorted((str(item.get_item_data().get_editor_property("item_name")), item.get_count())
                      for item in components[0].get_all_items())
    require(received == sorted((name, 1) for name in names), f"Advanced Inventory contents differ: {received}")


def settle_attack(battle):
    yield from wait_until(lambda: battle.get_phase() != EXECUTING, 45, "The contact attack did not finish")


def aim(player, point):
    world, pc, pawn = player
    target = NAV.project_navigation_point(world, unreal.Vector(*point), unreal.Vector(65, 65, 165))
    start = NAV.project_navigation_point(world, pawn.get_actor_location(), unreal.Vector(65, 65, 165))
    require(target is not None and start is not None, f"Missing Recast near {point}")
    route = NAV.find_navigation_path(pawn, start, target)
    require(route and route.is_valid() and not route.is_partial(), f"Unwalkable route to {point}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, target)


def road():
    yield from opening.run()
    player = yield from wait_until(lambda: get_player(opening.SHORT_MAP), 80, "No hometown player")
    world, pc, pawn = player
    battle = pc.get_party_battle()
    zone = identified(world, "ABPartyBattleEncounter", "encounter_id", TROLL_ZONE)
    require(not battle.is_battle_open() and not zone.is_cleared() and pc.get_party_gold() == 0,
            "The first fight did not start from a safe field state")
    yield from walk_to(player, (1240, 0, 0))
    yield from wait(world, .8)
    require(not battle.is_battle_open(), "A fight triggered inside the village or while standing")
    aim(player, (2266, 0, 0))
    yield from wait_until(battle.is_battle_open, 35, "Walking the inland road did not start an encounter")
    require(battle.get_visible_party_count() == 5 and pc.get_view_target() == zone,
            "The field battle did not stage all five warriors")
    require(str(pc.get_field_representative()) == PANDA, "Battle changed the selected field warrior")
    yield from shot(player, "HometownRoadTrollBattle")
    acts = []
    for index in range(5):
        require(battle.get_acting_member() == index, f"Warrior index {index} missed a turn")
        acts.append(index)
        yield from tap(world, pc, "E")
        yield from settle_attack(battle)
    require(battle.get_phase() == ENEMY_TURN, "The troll attacked before all five warriors chose")
    yield from tap(world, pc, WEST)
    yield from shot(player, "HometownRoadTrollAttack")
    yield from settle_attack(battle)
    for _ in range(15):
        if battle.get_phase() == RESULT:
            break
        yield from tap(world, pc, "E")
        yield from settle_attack(battle)
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, "The five did not win")
    yield from tap(world, pc, WEST)
    require(not battle.is_battle_open() and zone.get_visible_party_count() == 0 and pc.get_view_target() == pawn,
            "Exploration camera or field control did not return")
    require(not zone.is_cleared() and pc.get_party_gold() == 22, "Repeatable reward was not recorded exactly once")
    yield from wait(world, 1.2)
    require(not battle.is_battle_open(), "The field battle retriggered while standing")
    aim(player, (2266, 0, 0))
    yield from wait_until(lambda: battle.is_battle_open() or pawn.get_actor_location().x > 2202,
                          25, "The player could not continue down the road")
    if not battle.is_battle_open():
        aim(player, (1350, 0, 0))
        yield from wait_until(battle.is_battle_open, 25, "The zone did not offer a second fight")
    require(pc.get_party_gold() == 22, "A second battle paid before victory")
    return {"warrior_turns": acts, "gold": pc.get_party_gold(), "field": str(pc.get_field_representative()),
            "repeatable": True}


def ridge():
    player = yield from wait_until(lambda: get_player("L_FarSideRoute"), 110, "The ridge did not start")
    world, pc, pawn = player
    zone = identified(world, "ABPartyBattleEncounter", "encounter_id", RIDGE_ZONE)
    battle = pc.get_party_battle()
    yield from walk_to(player, (-243, 0, 0))
    aim(player, (1154, 0, 0))
    yield from wait_until(battle.is_battle_open, 30, "The exposed ridge did not start a field encounter")
    require(battle.get_visible_party_count() == 5 and pc.get_view_target() == zone, "Ridge fight lost its party stage")
    yield from shot(player, "FarSideRidgeBattle")
    attacks = 0
    for _ in range(27):
        if battle.get_phase() == RESULT:
            break
        if battle.get_phase() == ENEMY_TURN:
            attacks += 1
            yield from tap(world, pc, WEST)
            if attacks == 1:
                yield from shot(player, "FarSideRidgeEnemyAttack")
        else:
            yield from tap(world, pc, "E")
        yield from settle_attack(battle)
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, "Ridge fight did not finish with victory")
    yield from tap(world, pc, WEST)
    require(not zone.is_cleared() and pc.get_party_gold() == 34 and pc.get_view_target() == pawn,
            "Ridge fight did not restore the field and add its repeatable reward")
    return {"enemy_attacks": attacks, "gold": pc.get_party_gold(),
            "enemy": str(zone.get_editor_property("enemy_name"))}


def market():
    player = yield from wait_until(lambda: get_player("L_RivetMarket"), 110, "Rivet Market did not start")
    world, pc, pawn = player
    shops = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ABPartyShop)
    require(len(shops) == 1, "Expected one market shop")
    field = str(pc.get_field_representative())
    if MODE == "MarketLocked":
        yield from walk_to(player, SHOP_PROMPT)
        yield from tap(world, pc, WEST)
        require(not pc.is_equipment_open(), "The shop opened before boiler pressure returned")
        yield from shot(player, "RailwayShopClosed")
        return {"shop_closed": True}

    if MODE == "MarketReload":
        require(pc.has_discovered(FOLLOW_UP), "Reload lost Pell's follow-up")
        require(str(pc.get_equipped_gear(PANDA, True)) == SHOP_SWORD and str(pc.get_equipped_gear(PANDA, False)) == VEST,
                "The weapon and armor did not survive the restart")
        require(pc.get_party_gold() == 36, "Restart changed the wallet")
        check_party_inventory(pc, "Inspector's vest", "Wayfarer's sword")
        battle = pc.get_party_battle()
        require(battle.start_battle() and battle.get_member_max_health(3) == 33,
                "Pell's armor did not add 7 HP to Panda")
        for _ in range(3):
            battle.confirm_selection()
        before = battle.get_enemy_health()
        battle.confirm_selection()
        require(before-battle.get_enemy_health() == 11, "Panda's sword did not add 4 attack")
        return {"gold": pc.get_party_gold(), "sword": SHOP_SWORD, "armor": VEST, "panda_attack": 11, "panda_hp": 33}

    initial = pc.get_party_gold()
    require(initial == 0 and not pc.has_discovered(FOLLOW_UP), "Use the pre-expedition Ironreach save")
    check_party_inventory(pc)
    report = yield from scene(player, FOLLOW_UP, {"Riveter Pell", "Galan Monster", "DragonMaster"},
                              "PellNightShiftFollowUp")
    require(pc.get_party_gold() == 68, "Pell did not reward exactly 68 gold")
    check_party_inventory(pc, "Inspector's vest")
    yield from walk_to(player, SHOP_PROMPT)
    yield from tap(world, pc, "E")
    require(pc.is_equipment_open(), "The restored shop did not open")
    for _ in range(2):
        yield from tap(world, pc, "Left")
        yield from wait(world, .08)
    yield from tap(world, pc, "Enter")
    require(pc.get_party_gold() == 68 and str(pc.get_equipped_gear(PANDA, True)) == "None",
            "Panda was allowed to purchase a spear")
    check_party_inventory(pc, "Inspector's vest")
    for _ in range(3):
        yield from tap(world, pc, "Down")
        yield from wait(world, .08)
    yield from tap(world, pc, "Enter")
    require(str(pc.get_equipped_gear(PANDA, True)) == SHOP_SWORD and pc.get_party_gold() == 36,
            "The shop did not equip Panda's sword for 32 gold")
    check_party_inventory(pc, "Inspector's vest", "Wayfarer's sword")
    yield from shot(player, "RailwayEquipmentShop")
    yield from tap(world, pc, "Escape")
    yield from tap(world, pc, "I")
    require(pc.is_equipment_open(), "The field equipment menu did not open")
    for _ in range(2):
        yield from tap(world, pc, "Left")
        yield from wait(world, .08)
    yield from tap(world, pc, "Down")
    yield from wait(world, .08)
    yield from tap(world, pc, "Enter")
    require(str(pc.get_equipped_gear(PANDA, False)) == VEST and str(pc.get_field_representative()) == field,
            "Equipping Pell's vest changed the field warrior or failed to equip")
    if CHECK_INVENTORY:
        yield from tap(world, pc, "Up")
        yield from tap(world, pc, "Enter")
        require(str(pc.get_equipped_gear(PANDA, True)) == "None", "The party could not return the sword to inventory")
        check_party_inventory(pc, "Inspector's vest", "Wayfarer's sword")
        yield from tap(world, pc, "Enter")
        require(str(pc.get_equipped_gear(PANDA, True)) == SHOP_SWORD and pc.get_party_gold() == 36,
                "Re-equipping the owned sword changed its purchase price or lost the loadout")
        check_party_inventory(pc, "Inspector's vest", "Wayfarer's sword")
    yield from shot(player, "PartyEquipmentLoadout")
    yield from tap(world, pc, "Escape")
    require(not pc.is_equipment_open() and pc.get_view_target() == pawn, "Closing equipment did not restore exploration")
    report.update(gold=pc.get_party_gold(), sword=SHOP_SWORD, armor=VEST, unchanged_field=field)
    return report


def play():
    test = {"Road": road, "Ridge": ridge}.get(MODE, market)
    report = yield from test()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / f"Expedition{MODE}PIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log(f"AB_EXPEDITION_{MODE.upper()}_PIE_OK")


def main():
    require(SLOT.startswith("AetherboundExpeditionPIE_"), "Set a dedicated Expedition test save slot.")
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
