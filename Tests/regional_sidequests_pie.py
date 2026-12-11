"""Play one regional side-quest chain using field, dialogue, and battle inputs."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ironreach_chapter_pie import identified, press_exit, walk_to
from region_pie_helpers import LEVELS, OUTPUT, WORLDS, check_arrival, get_player, require, tap, wait, wait_until
import commission_ashara as ashara
import commission_boiler_stormrail as rail
import commission_faymere_docks as docks
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_regional_sidequests as quests
import commission_regional_sidequests_ext as more
import commission_tidebreak as coast
import commission_tidebreak_chapter as tide_story
from verdanth_layout import BASIN, MARKET, TEMPLE, WATCH


SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
MODE = os.environ.get("AB_REGIONAL_SIDEQUEST_MODE", "Underdeep")
PHASE = unreal.ABPartyBattlePhase
PAD = "Gamepad_FaceButton_Left"
NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(65, 65, 170)
WEAPON_WARRIORS = {"ironreach.foundry-hammer": (2, "GalanMonster"), "ironreach.conductor-staff": (4, "GodBeing")}


def short(package):
    return package.rsplit("/", 1)[-1]


def equipped(pc, gear):
    _, warrior = WEAPON_WARRIORS.get(gear, (0, "DragonMaster"))
    return str(pc.get_equipped_gear(warrior, gear in WEAPON_WARRIORS)) == gear


def equip_reward(player, gear):
    world, pc, _ = player
    index, _ = WEAPON_WARRIORS.get(gear, (0, "DragonMaster"))
    yield from tap(world, pc, "I")
    require(pc.is_equipment_open(), "Could not open the owned gear menu")
    for _ in range(index):
        yield from tap(world, pc, "Right")
    for _ in range(12):
        yield from tap(world, pc, "Enter")
        if equipped(pc, gear):
            break
        yield from tap(world, pc, "Down")
    require(equipped(pc, gear), f"The shared inventory did not contain the quest reward {gear}")
    yield from tap(world, pc, "Escape")
    require(not pc.is_equipment_open(), "Equipment verification left field controls blocked")


def approach(player, at, ready):
    world, pc, pawn = player
    movement = pawn.get_editor_property("character_movement")
    battle = pc.get_party_battle()
    goal = NAV.project_navigation_point(world, at, EXTENT)
    require(goal is not None, f"Missing Recast at {at}")
    for _ in range(12):
        if ready() and movement.is_moving_on_ground():
            pc.stop_movement()
            movement.stop_movement_immediately()
            return
        start = NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT)
        route = NAV.find_navigation_path(pawn, start, goal) if start is not None else None
        require(route and route.is_valid() and not route.is_partial(), f"Disconnected approach to {at}")
        unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
        yield from wait_until(lambda: battle.is_battle_open() or (ready() and movement.is_moving_on_ground()),
                              55, f"Could not walk to {at}")
        if battle.is_battle_open():
            yield from battle_victory(player, "Road encounter")
    raise AssertionError(f"Repeated random encounters prevented approach to {at}")


def read(player, identifier):
    world, pc, _ = player
    marker = identified(world, "ABDiscoveryMarker", "discovery_id", identifier)
    yield from approach(player, marker.get_actor_location(), lambda: pc.find_discovery() == marker)
    yield from tap(world, pc, "E")
    require(pc.has_discovered(identifier) and pc.is_journal_open(), f"{identifier} did not open in the journal")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), f"Reading {identifier} left field controls blocked")


def conversation(player, identifier, *, gold=0, gear=None):
    world, pc, pawn = player
    actor = identified(world, "ABOpeningGathering", "story_discovery", identifier)
    view = pc.get_view_target()
    bounds = actor.get_editor_property("interaction_bounds").get_world_location()
    yield from approach(player, bounds, lambda: pc.find_opening_gathering() == actor)
    before = pc.get_party_gold()
    yield from tap(world, pc, "E")
    require(actor.is_open_for(pc) and actor.get_visible_cast_count() == 5,
            f"{identifier} failed to stage the five warriors")
    pages = []
    while actor.is_open_for(pc):
        require(len(pages) < 10, f"{identifier} failed to finish after {pages}")
        pages.append(str(actor.get_line()))
        yield from tap(world, pc, PAD if len(pages) % 2 else "E")
        yield from wait(world, .08)
    require(pc.has_discovered(identifier) and actor.is_completed(), f"{identifier} finished without saving {pages}")
    require(actor.get_visible_cast_count() == 0 and pc.get_view_target() == view and not pawn.get_editor_property("hidden"),
            f"{identifier} failed to restore exploration")
    require(pc.get_party_gold() == before + gold, f"{identifier} recorded incorrect gold")
    yield from tap(world, pc, "E")
    require(pc.get_party_gold() == before + gold and not actor.is_open_for(pc), f"{identifier} paid twice")
    if pc.is_journal_open():
        yield from tap(world, pc, "J")
    if gear:
        yield from equip_reward(player, gear)


def stay_locked(player, route, required):
    world, pc, _ = player
    gate = identified(world, "ABTravelExit", "exit_id", route)
    require(str(gate.get_editor_property("required_discovery")) == required and not pc.has_discovered(required),
            f"{route} lost its quest condition")
    yield from approach(player, gate.get_actor_location(), lambda: pc.find_travel_exit() == gate)
    yield from press_exit(world, pc, route, "E")
    yield from wait(world, .6)
    require(WORLDS.get_game_world() == world, f"{route} opened before the quest was completed")


def move(player, route, package, arrival, key="E"):
    world, pc, _ = player
    gate = identified(world, "ABTravelExit", "exit_id", route)
    yield from approach(player, gate.get_actor_location(), lambda: pc.find_travel_exit() == gate)
    yield from press_exit(world, pc, route, key)
    player = yield from wait_until(lambda: get_player(short(package)), 145, f"{route} did not open {package}")
    yield from check_arrival(player[0], player[2], arrival)
    require(not player[1].find_travel_exit(), f"{arrival} overlaps a departure gate")
    return player


def retained(player, *entries, gear=None):
    pc = player[1]
    require(all(pc.has_discovered(entry) for entry in entries), f"Travel lost journal progress from {entries}")
    if gear:
        require(equipped(pc, gear), f"Travel lost the equipped quest reward {gear}")


def battle_victory(player, label, *, all_turns=False):
    world, pc, pawn = player
    battle = pc.get_party_battle()
    require(battle.is_battle_open() and battle.get_visible_party_count() == 5, f"{label} did not stage all five warriors")
    acted = set()
    for _ in range(48):
        phase = battle.get_phase()
        if phase == PHASE.RESULT:
            break
        if phase == PHASE.PARTY_TURN:
            member = battle.get_acting_member()
            acted.add(member)
            if all_turns and battle.get_round() == 2 and member == 4:
                if battle.get_selected_command() == unreal.ABPartyBattleCommand.STRIKE:
                    yield from tap(world, pc, "Down")
                require(battle.get_selected_command() == unreal.ABPartyBattleCommand.GUARD,
                        "God Being could not guard against the Gauge Keeper's surge")
        yield from tap(world, pc, "Enter")
        yield from wait_until(lambda: battle.get_phase() != PHASE.EXECUTING_ATTACK, 30, "The battle action did not finish")
        yield from wait(world, .08)
    health = [battle.get_member_health(i) for i in range(5)]
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY,
            f"{label}: {battle.get_last_outcome()}, {battle.get_phase()}, round {battle.get_round()}, "
            f"enemy HP {battle.get_enemy_health()}, party HP {health}")
    if all_turns:
        require(acted == set(range(5)), f"{label} skipped a warrior's turn")
    yield from tap(world, pc, "Enter")
    require(not battle.is_battle_open() and pc.get_view_target() == pawn, f"{label} did not restore field control")


def underdeep(player):
    yield from stay_locked(player, "lantern-camp.to-pressure-vault", quests.VAULT_REQUEST)
    yield from stay_locked(player, "lantern-camp.relief-to-deepway", quests.VAULT_DONE)
    yield from conversation(player, quests.VAULT_REQUEST)
    player = yield from move(player, "lantern-camp.to-pressure-vault", quests.VAULT, "PressureVault.FromLanternCamp")
    world, pc, _ = player
    keeper = identified(world, "ABPartyBattleEncounter", "encounter_id", quests.VAULT_BOSS)
    yield from approach(player, keeper.get_actor_location(), lambda: pc.find_party_encounter() == keeper)
    yield from tap(world, pc, "E")
    require(pc.get_view_target() == keeper, "The Gauge Keeper camera did not activate")
    yield from battle_victory(player, "Gauge Keeper", all_turns=True)
    require(keeper.is_cleared(), "The Gauge Keeper victory did not clear the encounter")
    yield from read(player, quests.VAULT_LOG)
    player = yield from move(player, "pressure-vault.to-lantern-camp", quests.CAMP.package, "LanternCamp.FromPressureVault", PAD)
    gear = "ironreach.inspector-vest"
    yield from conversation(player, quests.VAULT_DONE, gold=110, gear=gear)
    player = yield from move(player, "lantern-camp.relief-to-deepway", quests.DEEPWAY.package, "DeepwayGate.FromLanternRelief")
    player = yield from move(player, "deepway-gate.relief-to-lantern", quests.CAMP.package, "LanternCamp.FromDeepwayRelief", PAD)
    retained(player, quests.VAULT_REQUEST, quests.VAULT_LOG, quests.VAULT_DONE, gear=gear)
    require(player[1].has_cleared_party_encounter(quests.VAULT_BOSS), "Returning to camp lost the optional boss clear")
    return (quests.VAULT_REQUEST, quests.VAULT_LOG, quests.VAULT_DONE)


def ashara_water(player):
    _, bazaar, cistern, dunes, sunspire = ashara.REGIONS
    yield from stay_locked(player, "saffron-bazaar.relief-to-sunspire", quests.WATER_DONE)
    yield from conversation(player, quests.WATER_REQUEST)
    player = yield from move(player, f"{bazaar.key}.to-{cistern.key}", cistern.map, "SunkenCistern.FromSaffronBazaar")
    yield from read(player, "ashara.sunken-cistern.drawworks")
    yield from read(player, "ashara.sunken-cistern.flood-archive")
    itinerary = ((cistern, dunes), (dunes, sunspire))
    for source, target in itinerary:
        player = yield from move(player, f"{source.key}.to-{target.key}", target.map, f"{target.tag}.From{source.tag}")
    yield from conversation(player, quests.WATER_OUTLET)
    yield from stay_locked(player, "sunspire-crossing.relief-to-bazaar", quests.WATER_DONE)
    itinerary = ((sunspire, dunes), (dunes, cistern), (cistern, bazaar))
    for source, target in itinerary:
        player = yield from move(player, f"{source.key}.to-{target.key}", target.map, f"{target.tag}.From{source.tag}")
    gear = "ironreach.conductor-staff"
    yield from conversation(player, quests.WATER_DONE, gold=120, gear=gear)
    player = yield from move(player, "saffron-bazaar.relief-to-sunspire", sunspire.map, "SunspireCrossing.FromBazaarRelief", PAD)
    player = yield from move(player, "sunspire-crossing.relief-to-bazaar", bazaar.map, "SaffronBazaar.FromSunspireRelief")
    entries = (quests.WATER_REQUEST, quests.WATER_OUTLET, quests.WATER_DONE)
    retained(player, *entries, gear=gear)
    return entries


def verdanth_ferry(player):
    yield from stay_locked(player, "rainmarket.ferry-to-estuary", quests.FLOOD_DONE)
    yield from conversation(player, quests.FLOOD_REQUEST)
    itinerary = ((MARKET, BASIN, "verdanth.vinewater-basin.flood-gauge"),
                 (BASIN, TEMPLE, "verdanth.root-temple.root-archive"), (TEMPLE, WATCH, None))
    for source, target, clue in itinerary:
        player = yield from move(player, source.exit_to(target), target.path, target.from_place(source))
        if clue:
            yield from read(player, clue)
    yield from stay_locked(player, "estuary-watch.ferry-to-rainmarket", quests.FLOOD_DONE)
    yield from conversation(player, quests.FLOOD_SIGNAL)
    gear = "ironreach.rail-mail"
    yield from conversation(player, quests.FLOOD_DONE, gold=140, gear=gear)
    player = yield from move(player, "estuary-watch.ferry-to-rainmarket", MARKET.path, "Rainmarket.FromEstuaryFerry", PAD)
    player = yield from move(player, "rainmarket.ferry-to-estuary", WATCH.path, "EstuaryWatch.FromRainmarketFerry")
    entries = (quests.FLOOD_REQUEST, quests.FLOOD_SIGNAL, quests.FLOOD_DONE)
    retained(player, *entries, gear=gear)
    return entries


def eldervale_ferries(player):
    yield from conversation(player, more.DOCK_REQUEST)
    yield from read(player, docks.LEDGER)
    player = yield from move(player, "faymere-docks.to-faymere", docks.FAYMERE, "Faymere.FromDocks")
    yield from read(player, "eldervale.faymere.ferry")
    player = yield from move(player, "faymere.to-docks", docks.DISTRICT, "FaymereDocks.FromFaymere", PAD)
    yield from conversation(player, more.DOCK_DONE, gold=48)
    return (more.DOCK_REQUEST, more.DOCK_DONE)


def ironreach_wages(player):
    yield from conversation(player, more.RAIL_REQUEST)
    yield from conversation(player, story.BRIEFING)
    yield from read(player, industry.MARKET_ACCOUNT_ID)
    player = yield from move(player, "rivet-market.to-foundry", industry.FOUNDRY, "IronreachFoundry.FromRivetMarket")
    yield from read(player, industry.PRESSURE_REPORT_ID)
    yield from read(player, story.RETURN_LINE)
    player = yield from move(player, "ironreach-foundry.to-boiler-tunnels", industry.TUNNELS, "BoilerTunnels.FromFoundry")
    for point in (story.BRANCH_WEST, story.BRANCH_STAIR, story.BRANCH_LEDGER):
        yield from walk_to(player, point)
    yield from read(player, story.INSPECTION)
    for point in (story.BRANCH_RAMP, story.BRANCH_EAST):
        yield from walk_to(player, point)
    yield from read(player, rail.PRESSURE_ID)
    player = yield from move(player, "boiler-tunnels.to-foundry", industry.FOUNDRY, "IronreachFoundry.FromBoilerTunnels")
    player = yield from move(player, "ironreach-foundry.to-rivet-market", industry.MARKET, "RivetMarket.FromFoundry")
    yield from conversation(player, more.RAIL_DONE, gold=78, gear="ironreach.foundry-hammer")
    return (more.RAIL_REQUEST, more.RAIL_DONE)


def tidebreak_lifeboat(player):
    marsh = coast.COAST[2]
    yield from stay_locked(player, "driftmarket.lifeboat-to-wreckwater", more.COAST_DONE)
    yield from conversation(player, tide_story.BRIEFING)
    yield from conversation(player, more.COAST_REQUEST)
    yield from read(player, "tidebreak.driftmarket.wharf")
    player = yield from move(player, "driftmarket.to-tideglass-marsh", marsh.package, "TideglassMarsh.FromDriftmarket")
    yield from read(player, "tidebreak.tideglass-marsh.sluice")
    player = yield from move(player, "tideglass-marsh.to-wreckwater-cove", more.WRECKWATER.package,
                             "WreckwaterCove.FromTideglassMarsh")
    yield from read(player, "tidebreak.wreckwater-cove.winch")
    player = yield from move(player, "wreckwater-cove.to-tideglass-marsh", marsh.package, "TideglassMarsh.FromWreckwaterCove")
    player = yield from move(player, "tideglass-marsh.to-driftmarket", more.DRIFTMARKET.package, "Driftmarket.FromTideglassMarsh")
    gear = "ironreach.work-leather"
    yield from conversation(player, more.COAST_DONE, gold=114, gear=gear)
    player = yield from move(player, "driftmarket.lifeboat-to-wreckwater", more.WRECKWATER.package,
                             "WreckwaterCove.FromDriftmarketLifeboat", PAD)
    player = yield from move(player, "wreckwater-cove.lifeboat-to-driftmarket", more.DRIFTMARKET.package,
                             "Driftmarket.FromWreckwaterLifeboat")
    entries = (more.COAST_REQUEST, more.COAST_DONE)
    retained(player, *entries, gear=gear)
    return entries


MODES = {
    "Underdeep": (quests.CAMP.package, underdeep),
    "Ashara": (quests.BAZAAR, ashara_water),
    "Verdanth": (MARKET.path, verdanth_ferry),
    "Eldervale": (docks.DISTRICT, eldervale_ferries),
    "Ironreach": (industry.MARKET, ironreach_wages),
    "Tidebreak": (more.DRIFTMARKET.package, tidebreak_lifeboat),
}


def play(package, scenario):
    player = yield from wait_until(lambda: get_player(short(package)), 160, f"{package} did not start in PIE")
    require("UEDPIE_" in player[0].get_path_name(), "Expected a live PIE world")
    entries = yield from scenario(player)
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The quest chain did not create its save")
    report = {"region": MODE, "quest_entries": entries}
    (OUTPUT / f"RegionalSidequests{MODE}PIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_SIDEQUEST_PIE_OK {report}")


def main():
    require(SLOT.startswith("AetherboundRegionalSidequestPIE_"), "Use a new isolated AB_BUILDING_PIE_SAVE_SLOT")
    require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The side quest smoke needs a fresh save")
    require(MODE in MODES, f"Unknown AB_REGIONAL_SIDEQUEST_MODE {MODE!r}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    package, scenario = MODES[MODE]
    require(LEVELS.load_level(package), f"Could not load {package}")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play(package, scenario)

    def tick(_delta):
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
