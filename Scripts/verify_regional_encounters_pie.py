"""Exercise authored enemy roles, battle spacing and a walking ambush in PIE."""

import os
import time
import traceback

import unreal


ROOT = "/Game/Aetherbound/World/"
TESTS = {
    "orc": ("Eldervale/CoastalHometown/L_CoastalHometown", "elders-road.troll-ambush.roster.orc", "melee"),
    "brinewalker": ("Tidebreak/WreckwaterCove/L_WreckwaterCove", "tidebreak.cove.hulker.roster.brinewalker", "melee"),
    "paladin": ("Nerathis/LanternSanctum/L_LanternSanctum", "nerathis.sanctum.pillar-walk.automaton.roster.paladin", "guard"),
    "emberlich": ("Ashlands/EclipseCrucible/L_EclipseCrucible", "ashlands.grey-ford.cinder-sentinel.roster.emberlich", "cast"),
    "frost-giant": ("Frostheim/SnowlinePass/L_SnowlinePass", "frostheim.snowline-pass.switchback.troll.roster.frostgiant", "guard"),
    "bearded-giant": ("Frostheim/SnowlinePass/L_SnowlinePass", "frostheim.snowline-pass.switchback.troll.roster.beardedgiant", "melee"),
    "desert-devil": ("Ashlands/EclipseCrucible/L_EclipseCrucible", "ashlands.grey-ford.cinder-sentinel.roster.desertdevil", "cast"),
    "rail-guard": ("Ironreach/FarSideRoute/L_FarSideRoute", "ironreach.far-side-route.pilgrim-ambush.roster.hollowguard", "guard"),
    "risen-keeper": ("Nerathis/DrownedVestibule/L_DrownedVestibule", "nerathis.vestibule.portico.marauder.roster.hollowrisen", "melee"),
    "plague-doctor": ("Nerathis/DrownedVestibule/L_DrownedVestibule", "nerathis.vestibule.portico.marauder.roster.hollowplaguedoctor", "cast"),
    "gully-goblin": ("Eldervale/CoastalHometown/L_CoastalHometown", "elders-road.troll-ambush.roster.crouchinggoblin", "melee"),
    "road-scrapper": ("Eldervale/CoastalHometown/L_CoastalHometown", "elders-road.troll-ambush.roster.scrapperwieh", "melee"),
    "ironfang": ("Ironreach/FarSideRoute/L_FarSideRoute", "ironreach.far-side-route.pilgrim-ambush.roster.ironfangtiger", "melee"),
    "marsh-rider": ("Tidebreak/TideglassMarsh/L_TideglassMarsh", "tidebreak.marsh.lurker.roster.headlesshorseman", "melee"),
    "marsh-stalker": ("Tidebreak/TideglassMarsh/L_TideglassMarsh", "tidebreak.marsh.lurker.roster.mutatedstalker", "melee"),
    "wreck-hound": ("Tidebreak/WreckwaterCove/L_WreckwaterCove", "tidebreak.cove.hulker.roster.crimsonhellhound", "melee"),
    "iceblade": ("Frostheim/SnowlinePass/L_SnowlinePass", "frostheim.snowline-pass.switchback.troll.roster.icebladeguardian", "guard"),
    "shardbound": ("Nerathis/LanternSanctum/L_LanternSanctum", "nerathis.sanctum.pillar-walk.automaton.roster.shardboundwraith", "cast"),
    "grey-ford-warlord": ("Ashlands/EclipseCrucible/L_EclipseCrucible", "ashlands.grey-ford.cinder-sentinel.roster.fourarmedwarlord", "melee"),
    "firewing": ("Ashlands/EclipseCrucible/L_EclipseCrucible", "ashlands.grey-ford.cinder-sentinel.roster.firedemon", "cast"),
    "road": ("Ironreach/FarSideRoute/L_FarSideRoute", "ironreach.far-side-route.pilgrim-ambush", "walk"),
}
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
ENCOUNTER = unreal.load_class(None, "/Script/Aetherbound.ABPartyBattleEncounter")
BATTLE = unreal.load_class(None, "/Script/Aetherbound.ABPartyBattleComponent")
PHASE = unreal.ABPartyBattlePhase


def actors(world):
    return {str(actor.get_editor_property("encounter_id")): actor
            for actor in unreal.GameplayStatics.get_all_actors_of_class(world, ENCOUNTER)}


def animation(foe):
    sequence = foe.get_enemy_animation(0)
    return sequence.get_name() if sequence else ""


def health(battle):
    return [battle.get_member_health(index) for index in range(5)]


def check_formation(battle, foe):
    assert battle.get_visible_party_count() == 5
    enemy_mark = foe.get_combatant_position(-1)
    distance = min((enemy_mark - foe.get_combatant_position(index)).length2d() for index in range(5))
    assert distance >= 245, f"Closest opening marks only {distance:.1f} cm apart"
    assert animation(foe).endswith("_Idle"), animation(foe)
    return round(distance, 1)


def walking_battle(pawn, controller, battle, encounters, road, state):
    current = battle.get_phase()
    if current != PHASE.CLOSED and "fight" not in state:
        selected = controller.get_view_target()
        label = str(selected.get_editor_property("encounter_id"))
        assert selected in encounters.values() and (label == road or label.startswith(road + ".roster.")), label
        assert state["walk_distance"] > 300, state
        state.update(fight=label, opening=check_formation(battle, selected))
    if "fight" in state:
        if current == PHASE.CLOSED:
            assert controller.get_view_target() == state["field_camera"]
            assert encounters[state["fight"]].get_visible_party_count() == 0
            if state["fight"] != road:
                unreal.log(f"AB_REGIONAL_WALK_PIE_OK {state['fight']} walked_cm={state['walk_distance']:.1f} "
                           f"opening_cm={state['opening']} rounds={battle.get_round()}")
                return True
            for key in ("fight", "walk_start", "walk_last"):
                state.pop(key, None)
            return False
        if current == PHASE.RESULT:
            assert battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, state
        if current in (PHASE.PARTY_TURN, PHASE.CHOOSING_TARGET, PHASE.ENEMY_TURN, PHASE.RESULT):
            battle.confirm_selection()
        return False
    position = pawn.get_actor_location()
    if "walk_start" not in state:
        origin = encounters[road].get_actor_location()
        start = unreal.Vector(origin.x - 445, origin.y, origin.z + 86)
        assert pawn.set_actor_location(start, False, True) is not False
        state.update(walk_start=start, walk_distance=0.0, walk_direction=1.0,
                     field_camera=controller.get_view_target())
        return False
    last = state.get("walk_last", position)
    state.update(walk_distance=state["walk_distance"] + (position - last).length2d(), walk_last=position)
    center_x = encounters[road].get_actor_location().x
    if position.x > center_x + 455:
        state["walk_direction"] = -1.0
    elif position.x < center_x - 455:
        state["walk_direction"] = 1.0
    pawn.add_movement_input(unreal.Vector(state["walk_direction"], 0, 0))
    return False


def battle_test(battle, foe, mode, state):
    current = battle.get_phase()
    if "opening" not in state:
        assert battle.start_encounter(foe)
        state.update(opening=check_formation(battle, foe), party_hp=health(battle), foe_hp=battle.get_enemy_health(),
                     foe_mark=foe.get_combatant_position(-1), cast=False, attacked=False)
        return False
    visual = foe.get_editor_property("enemy_visual").get_component_by_class(unreal.SkeletalMeshComponent)
    quadruped = visual.get_bone_index("FrontPaw_L") >= 0
    if mode == "melee" and quadruped and current == PHASE.EXECUTING_ATTACK and animation(foe).endswith("_Idle"):
        pose = foe.get_component_by_class(unreal.PoseableMeshComponent)
        if pose and pose.is_visible() and pose.get_skinned_asset() == visual.get_skinned_asset():
            moved = max((pose.get_bone_location_by_name(paw, unreal.BoneSpaces.WORLD_SPACE) -
                         visual.get_socket_location(paw)).length() for paw in ("FrontPaw_L", "FrontPaw_R"))
            state["front_paw_motion_cm"] = max(moved, state.get("front_paw_motion_cm", 0.0))
    if mode == "melee" and current == PHASE.EXECUTING_ATTACK and animation(foe).endswith("_Attack"):
        state["attacked"] = True
        reach = foe.get_editor_property("enemy_authored_strike_reach")
        if reach > 0:
            mark = foe.get_combatant_position(-1)
            separation = min((mark - foe.get_combatant_position(index)).length2d() for index in range(5))
            assert separation >= reach * .62, f"Authored strike closed to {separation:.1f} cm with {reach:.1f} cm reach"
            state["strike_separation_cm"] = round(separation, 1)
    if mode == "melee" and battle.get_round() == 2:
        assert state["attacked"], state
        if quadruped:
            assert state.get("front_paw_motion_cm", 0.0) > 3, state
        assert battle.get_enemy_health() < state["foe_hp"], state
        assert sum(health(battle)) < sum(state["party_hp"]), state
        return True
    if mode == "guard" and battle.get_round() == 2:
        assert health(battle) == state["party_hp"], state
        if "blocked" not in state:
            assert animation(foe).endswith("_Guard"), animation(foe)
            state["blocked"] = battle.get_enemy_health()
            battle.confirm_selection()
            return False
        if current == PHASE.PARTY_TURN and battle.get_acting_member() == 1:
            guarded_hit = state["blocked"] - battle.get_enemy_health()
            assert 0 < guarded_hit < state["foe_hp"] - state["first_hit"], state
            unreal.log(f"AB_REGIONAL_GUARD_PIE_OK first_hit={state['foe_hp'] - state['first_hit']} blocked_hit={guarded_hit}")
            return True
        return False
    if mode == "cast" and battle.get_round() == 2 and current == PHASE.EXECUTING_ATTACK:
        if state.get("spell_hp") is not None and animation(foe).endswith("_Cast"):
            assert (foe.get_combatant_position(-1) - state["foe_mark"]).length2d() < 5
            state["cast"] = True
    if mode == "cast" and battle.get_round() == 3:
        assert state["cast"], state
        assert all(after < before for after, before in zip(health(battle), state["spell_hp"])), state
        assert animation(foe).endswith("_Idle"), animation(foe)
        unreal.log(f"AB_REGIONAL_CAST_PIE_OK before={state['spell_hp']} after={health(battle)}")
        return True
    if current == PHASE.PARTY_TURN:
        if battle.get_round() == 1 and battle.get_acting_member() == 1 and "first_hit" not in state:
            state["first_hit"] = battle.get_enemy_health()
        if battle.get_acting_member() != 0 or battle.get_round() > 1:
            battle.move_selection(1)
        battle.confirm_selection()
    elif current == PHASE.CHOOSING_TARGET:
        battle.confirm_selection()
    elif current == PHASE.ENEMY_TURN:
        if mode == "cast" and battle.get_round() == 2:
            state["spell_hp"] = health(battle)
        battle.confirm_selection()
    return False


def main():
    run = os.environ.get("AB_REGIONAL_PIE", "road")
    level, identifier, mode = TESTS[run]
    state = {"start": time.monotonic()}
    assert LEVELS.load_level(ROOT + level), level
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        try:
            assert time.monotonic() - state["start"] < 110, f"{run} PIE timed out {state}"
            world = WORLDS.get_game_world()
            if not world:
                return
            controller = unreal.GameplayStatics.get_player_controller(world, 0)
            pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
            if not controller or not pawn:
                return
            if "ready" not in state:
                state["ready"] = time.monotonic()
            if time.monotonic() - state["ready"] < 0.6:
                return
            battle = controller.get_component_by_class(BATTLE)
            if mode == "walk":
                done = walking_battle(pawn, controller, battle, actors(world), identifier, state)
            else:
                foe = actors(world)[identifier]
                done = battle_test(battle, foe, mode, state)
            if not done:
                return
            unreal.log(f"AB_REGIONAL_PIE_OK {run} {state}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(callback)
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    callback = unreal.register_slate_post_tick_callback(tick)
    LEVELS.editor_request_begin_play()


if __name__ == "__main__":
    main()
