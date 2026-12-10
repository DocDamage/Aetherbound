"""Walk the Far-Side dungeon and beat the guardian using normal PIE input."""

import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brassport_landing_pie import follow
from coastal_party_pie import approach
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, tap, wait, wait_until,
)
from commission_far_side_observatory import (
    ARENA_DOOR, ARRIVAL_TAG, COURT, DISCOVERY_ID, ENCOUNTER_ID, EXIT_ID, OBSERVATORY, OUTER_DOOR, OUTPOST_GATE,
    RELAY_CHART, RELAY_DOOR, RETURN_TAG,
)


SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RELOAD = os.environ.get("AB_FAR_SIDE_OBSERVATORY_RELOAD") == "1"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
WEST, SOUTH = "Gamepad_FaceButton_Left", "Gamepad_FaceButton_Bottom"


def named(world, type_name, property_name, value):
    matches = [candidate for candidate in actors(world, type_name) if str(candidate.get_editor_property(property_name)) == value]
    require(len(matches) == 1, f"Expected one {value} in Far-Side Observatory")
    return matches[0]


def verify_portal(world):
    gate = named(world, "ABTravelExit", "exit_id", EXIT_ID)
    require(str(gate.get_editor_property("destination_start")) == RETURN_TAG, "Observatory exit points at the wrong Outpost arrival")
    posts = unreal.GameplayStatics.get_all_actors_of_class_with_tag(world, unreal.StaticMeshActor,
                                                                   "FarSideObservatory.OutpostPortal.Post")
    require(len(posts) == 2, "The Outpost approach has no matching physical arch")
    positions = [unreal.SystemLibrary.get_component_bounds(post.static_mesh_component)[0] for post in posts]
    center = (positions[0] + positions[1]) / 2
    require((center - gate.get_actor_location()).length2d() < 6.0, "The return interaction is outside its arch")
    starts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
    arrival, = [candidate for candidate in starts if str(candidate.get_editor_property("player_start_tag")) == ARRIVAL_TAG]
    delta = arrival.get_actor_location() - gate.get_actor_location()
    require(abs(delta.x - 370.0) < 1.0 and abs(delta.y) < 1 and abs(arrival.get_actor_rotation().yaw) < 1.0,
            "The Outpost arrival does not face inland in its measured landing zone")
    return gate


def relay_is_blocked(world, pawn, grille):
    x, y, _ = RELAY_DOOR
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x - 125, y, 100), unreal.Vector(x + 125, y, 100),
        unreal.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], unreal.DrawDebugTrace.NONE, True)
    return bool(hit and hit.to_tuple()[9] == grille)


def battle_signature(battle):
    return (battle.get_phase(), battle.get_round(), battle.get_acting_member(), battle.get_enemy_health(),
            tuple(battle.get_member_health(i) for i in range(5)))


def fight(world, pc, pawn, encounter):
    length = yield from approach(world, pc, pawn, encounter.get_actor_location(), lambda: pc.find_party_encounter() == encounter)
    yield from tap(world, pc, WEST)
    battle = pc.get_party_battle()
    require(battle.is_battle_open() and pc.get_view_target() == encounter and battle.get_acting_member() == 0,
            "Facing Cogpilgrim did not open the prepared battle scene")
    require(battle.get_visible_party_count() == 5 and encounter.get_visible_party_count() == 5,
            "The battle did not stage all five warrior models")
    model = encounter.get_editor_property("enemy_visual")
    require(isinstance(model, unreal.SkeletalMeshActor) and model.get_editor_property("skeletal_mesh_component").get_skeletal_mesh_asset(),
            "The guardian is not using the imported animated skeletal mesh")
    health = [battle.get_member_health(i) for i in range(5)]
    require(all(hp > 0 for hp in health), "The encounter did not start with five able warriors")
    if RENDERED:
        yield from capture(world, pc, "FarSideGuardianBattle.png")
    actions, enemy_turns, acted = 0, 0, set()
    armed_contact = None
    while battle.get_phase() != unreal.ABPartyBattlePhase.RESULT:
        require(actions < 41, "Cogpilgrim did not reach a battle outcome")
        previous = battle_signature(battle)
        phase, _, member, _, _ = previous
        enemy_home = encounter.get_combatant_position(-1)
        if phase == unreal.ABPartyBattlePhase.PARTY_TURN:
            acted.add(member)
        yield from tap(world, pc, SOUTH if actions % 2 else "Enter")
        if phase == unreal.ABPartyBattlePhase.ENEMY_TURN:
            enemy_turns += 1
            if enemy_turns == 1:
                approach_cm = 0.0
                deadline = time.monotonic() + 15.0
                while battle_signature(battle)[4] == previous[4]:
                    require(time.monotonic() < deadline, "The armed guardian never applied damage")
                    require(battle.get_phase() == unreal.ABPartyBattlePhase.EXECUTING_ATTACK,
                            "The armed guardian did not approach before damage")
                    approach_cm = max(approach_cm, (encounter.get_combatant_position(-1) - enemy_home).length2d())
                    yield
                error = encounter.get_last_contact_error()
                require(approach_cm > 70 and encounter.was_last_contact_armed() and 0 <= error <= 2,
                        f"Guardian missed armed contact: approach {approach_cm:.2f} cm, error {error:.2f} cm")
                armed_contact = {"approach_cm_before_damage": round(approach_cm, 2), "error_cm": round(error, 3)}
                if RENDERED:
                    yield from capture(world, pc, "FarSideGuardianAttack.png")
        yield from wait_until(lambda: battle_signature(battle) != previous and
                              battle.get_phase() != unreal.ABPartyBattlePhase.EXECUTING_ATTACK, 45,
                              "A confirmed battle action did not finish its contact and return")
        actions += 1
    require(acted == set(range(5)) and enemy_turns >= 2, "The battle did not exercise all five warriors and the guardian's turns")
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, "Expected the prepared party to beat Cogpilgrim")
    yield from tap(world, pc, "Enter")
    require(not battle.is_battle_open() and encounter.is_cleared() and pc.get_view_target() == pawn and
            pc.has_cleared_party_encounter(ENCOUNTER_ID), "Victory did not save and restore the field view")
    require(encounter.get_visible_party_count() == 0, "Battle-only warrior models persisted into exploration")
    return {"approach_cm": length, "starting_hp": health, "actions": actions, "enemy_turns": enemy_turns,
            "armed_contact": armed_contact}


def play():
    short_map = "L_FarSideObservatory"
    world, pc, pawn = yield from wait_until(lambda: get_player(short_map), 180, "Far-Side Observatory did not start")
    if not RELOAD:
        original_world = world
        unreal.GameplayStatics.open_level(world, OBSERVATORY, True, f"Arrival={ARRIVAL_TAG}")

        def named_arrival():
            player = get_player(short_map)
            return player if player and player[0] != original_world else None

        world, pc, pawn = yield from wait_until(named_arrival, 140, "Far-Side Observatory did not use its named Outpost arrival")
    require("UEDPIE_" in world.get_path_name(), "Expected a real Far-Side Observatory PIE world")
    arrival = yield from check_arrival(world, pawn, "DefaultArrival" if RELOAD else ARRIVAL_TAG)
    gate = verify_portal(world)
    encounter = named(world, "ABPartyBattleEncounter", "encounter_id", ENCOUNTER_ID)
    marker = named(world, "ABDiscoveryMarker", "discovery_id", DISCOVERY_ID)
    grille = encounter.get_editor_property("completion_gate")
    require(grille and str(marker.get_editor_property("required_clear")) == ENCOUNTER_ID,
            "The physical gate and clue do not use the same encounter save")
    if RELOAD:
        require(encounter.is_cleared() and pc.has_cleared_party_encounter(ENCOUNTER_ID) and
                not grille.get_actor_enable_collision() and not relay_is_blocked(world, pawn, grille) and
                pc.has_discovered(DISCOVERY_ID) and pc.get_party_gold() == 180,
                "The defeated guardian, open grille, chart or reward did not restore on reload")
        unreal.log("AB_FAR_SIDE_OBSERVATORY_RELOAD_OK")
        return

    require(not encounter.is_cleared() and not pc.has_discovered(DISCOVERY_ID) and pc.get_party_gold() == 0,
            "The fresh dungeon test started after victory")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(arrival["offset_cm"] < 1 and abs(pawn.get_actor_rotation().yaw) < 1, "The player did not inherit the Outpost arrival")
    yield from wait(world, .6)
    arrival["camera"] = camera_framing(world, pawn, "Outpost arrival landing", (15, 50))
    report = {"arrival": arrival}
    if RENDERED:
        yield from capture(world, pc, "FarSideObservatoryApproach.png")
    yield from follow(world, pc, pawn, "return boarding arch", OUTPOST_GATE)
    require(pc.find_travel_exit() == gate, "The physical Outpost arch did not expose the return prompt")
    yield from follow(world, pc, pawn, "ruined courtyard", COURT)
    yield from follow(world, pc, pawn, "collapsed outer door", OUTER_DOOR)
    yield from follow(world, pc, pawn, "guardian hall arch", ARENA_DOOR)
    yield from follow(world, pc, pawn, "closed relay approach", (1448, 0, 0))
    require(grille.get_actor_enable_collision() and relay_is_blocked(world, pawn, grille) and
            not pc.find_discovery() and not pc.has_discovered(DISCOVERY_ID), "The relay was usable before the guardian battle")
    report["guardian_battle"] = yield from fight(world, pc, pawn, encounter)
    require(not grille.get_actor_enable_collision() and not relay_is_blocked(world, pawn, grille),
            "The saved guardian victory did not open the relay threshold")
    require(pc.get_party_gold() == 180, "The genuine guardian battle did not award exactly 180 gold")
    report["relay_door"] = yield from follow(world, pc, pawn, "opened relay vault door", RELAY_DOOR)
    report["relay_chart"] = yield from follow(world, pc, pawn, "relay chart", RELAY_CHART, "FarSideRelayChart.png")
    require(pc.find_discovery() == marker, "The relay marker did not activate after winning and entering its vault")
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and pc.has_discovered(DISCOVERY_ID), "The unlocked clue did not enter the journal")
    if RENDERED:
        yield from capture(world, pc, "FarSideRelayJournal.png")
    yield from wait(world, .1)
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "Leaving the relay journal did not restore movement")
    report["underdeep_departure"] = yield from depart(world, pc, pawn, "far-side-observatory.to-relay-descent", "E")
    underdeep = yield from wait_until(lambda: get_player("L_RelayDescent"), 120, "The chart did not unlock Underdeep")
    report["underdeep_arrival"] = yield from check_arrival(underdeep[0], underdeep[2], "RelayDescent.FromFarSideObservatory")
    report["observatory_return"] = yield from depart(*underdeep, "relay-descent.to-far-side-observatory", WEST)
    world, pc, pawn = yield from wait_until(lambda: get_player(short_map), 120, "Underdeep's stair did not return")
    report["observatory_return"].update((yield from check_arrival(world, pawn, "FarSideObservatory.FromRelayDescent")))
    gate = verify_portal(world)
    yield from follow(world, pc, pawn, "return through the guardian hall", ARENA_DOOR)
    yield from follow(world, pc, pawn, "return to Outpost exit", OUTPOST_GATE)
    require(pc.find_travel_exit() == gate and not pc.find_party_encounter() and pc.has_discovered(DISCOVERY_ID),
            "The cleared dungeon did not remain traversable back to its paired exit")
    report["gold"] = 180
    report["relay_cleared"] = True
    (OUTPUT / "FarSideObservatoryPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_FAR_SIDE_OBSERVATORY_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundFarSideObservatoryPIE_[0-9a-f]{32}", SLOT), "Supply an isolated Far-Side Observatory slot")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0) == RELOAD, "The dungeon slot state did not match its run mode")
    require(LEVELS.load_level(OBSERVATORY), "Could not load the starting map for the dungeon test")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play()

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
    try:
        main()
    except Exception:
        unreal.log_error(traceback.format_exc())
        unreal.SystemLibrary.quit_editor()
