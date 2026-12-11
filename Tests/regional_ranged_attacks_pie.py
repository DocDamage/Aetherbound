"""Play the ranged turns with five warriors and check the physical flight and damage."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, command, get_player, require, wait_until
from commission_regional_encounters import PROFILES, RANGED_ATTACKS, WORLD, profile_id
from commission_frostheim import PASS as SNOWLINE_MAP, SNOWLINE_ARENA, SNOWLINE_ARENA_APPROACH

PHASE = unreal.ABPartyBattlePhase
SAVE_SLOT = "AetherboundRegionalRangedPIE"
REPORT = Path(os.environ["AB_RANGED_PIE_REPORT"])
PREVIEWS = os.environ.get("AB_RANGED_PIE_PREVIEWS")
CASES = {"Assassin": (4, 0), "Crossbowman": (6, 2), "Huntress": (5, 2), "Ranger": (4, 0)}
RESULTS = []


def health(battle):
    return [battle.get_member_health(index) for index in range(5)]


def visible_prop(encounter, name):
    return next((item for item in encounter.get_components_by_class(unreal.StaticMeshComponent)
                 if item.get_name() == name and item.is_visible()), None)


def guard(battle):
    for member in range(5):
        require(battle.get_phase() == PHASE.PARTY_TURN and battle.get_acting_member() == member,
                f"Guard turn skipped warrior {member}")
        battle.move_selection(1)
        require(battle.get_selected_command() == unreal.ABPartyBattleCommand.GUARD, "Guard command is missing")
        battle.confirm_selection()
    require(battle.get_phase() == PHASE.ENEMY_TURN, "Enemy never received its turn")
    battle.confirm_selection()


def verify_shot(world, pc, pawn, encounter, model):
    style, weapon, launcher, gear, _ = RANGED_ATTACKS[model]
    shot = encounter.get_editor_property("enemy_ranged_attack")
    require(shot.get_editor_property("style") == getattr(unreal.ABEnemyRangedStyle, style), f"{model} has the wrong attack type")
    require(str(shot.get_editor_property("gear")) == f"gear.{gear.lower()}", f"{model} has the wrong weapon stats")
    visual = encounter.get_editor_property("enemy_visual")
    body = visual.get_component_by_class(unreal.SkeletalMeshComponent)
    origin = body.get_world_location()
    stage = encounter.get_editor_property("party_meshes")
    minimum_gap = min((mesh.get_world_location() - origin).length2d() for mesh in stage)
    require(minimum_gap >= 170, f"{model} has only {minimum_gap:.0f} cm between battle ranks")

    field_view = pc.get_view_target()
    battle = pc.get_party_battle()
    require(battle.start_encounter(encounter) and battle.get_visible_party_count() == 5, f"{model} could not face all five warriors")
    before = health(battle)
    require(before == [28, 34, 32, 26, 24], f"Unexpected ranks or armor in the test save: {before}")
    target = min(range(5), key=before.__getitem__)
    target_origin, half_size, _ = unreal.SystemLibrary.get_component_bounds(stage[target])
    gear_power, guard_penetration = CASES[model]
    power = encounter.get_editor_property("enemy_power") + gear_power
    expected_loss = min(before[target], max(1, min(power, power // 2 + guard_penetration)))
    guard(battle)

    projectile = yield from wait_until(lambda: visible_prop(encounter, "EnemyShotProjectile"),
                                       20, f"{model} did not ready a physical projectile")
    require(projectile.get_editor_property("static_mesh").get_name() == f"SM_{weapon}", f"{model} readied the wrong projectile")
    actual_launcher = visible_prop(encounter, "EnemyShotLauncher")
    require((launcher is None and actual_launcher is None) or
            (actual_launcher and actual_launcher.get_editor_property("static_mesh").get_name() == f"SM_{launcher}"),
            f"{model} did not pose with its launcher")
    clip = encounter.get_enemy_animation(0)
    require(clip and clip.get_name() == f"A_{model}_Ranged" and
            clip.get_editor_property("skeleton") == body.get_skeletal_mesh_asset().get_editor_property("skeleton"),
            f"{model} did not use its original ranged animation on its own rig")

    held_distance = (projectile.get_world_location() - target_origin).length2d()
    travelled = visible_frames = 0
    preview_distance = min(100, held_distance * .35)
    closest = held_distance
    captured = False
    while projectile.is_visible():
        require((body.get_world_location() - origin).length() <= 1, f"{model} moved off its battle mark")
        require(health(battle) == before, f"{model} dealt damage while the projectile was visible in flight")
        visible_frames += 1
        require(visible_frames <= 240, f"{model}'s projectile did not complete its flight")
        to_target = (projectile.get_world_location() - target_origin).length2d()
        closest = min(closest, to_target)
        travelled = max(travelled, held_distance - closest)
        if PREVIEWS and not captured and travelled > preview_distance:
            path = Path(PREVIEWS) / f"{model}-in-flight.png"
            command(world, pc, f'HighResShot 1280x720 filename="{path.as_posix()}"')
            captured = True
        yield
    require(travelled > 80 and closest <= max(half_size.x, half_size.y) + 55,
            f"{model} did not send its projectile across the stage: travelled={travelled:.1f}, closest={closest:.1f}")

    losses = [initial - current for initial, current in zip(before, health(battle))]
    require(losses[target] == expected_loss and sum(losses) == expected_loss,
            f"{model} attack should hit the guarded target for {expected_loss}, got {losses}")
    yield from wait_until(lambda: battle.get_phase() == PHASE.PARTY_TURN and battle.get_round() == 2,
                          25, f"{model} failed to hand control back to the party")
    require(not visible_prop(encounter, "EnemyShotLauncher") and not visible_prop(encounter, "EnemyShotProjectile"),
            f"{model} left a weapon visible after returning to idle")

    def win():
        if battle.get_phase() in (PHASE.PARTY_TURN, PHASE.CHOOSING_TARGET, PHASE.ENEMY_TURN, PHASE.RESULT):
            if battle.get_phase() == PHASE.RESULT:
                require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, f"{model} battle ended in defeat")
            battle.confirm_selection()
        return battle.get_phase() == PHASE.CLOSED

    unreal.GameplayStatics.set_global_time_dilation(world, 4.0)
    yield from wait_until(win, 70, f"Could not finish the {model} encounter")
    unreal.GameplayStatics.set_global_time_dilation(world, 1.0)
    require(pc.get_view_target() == field_view and not pawn.get_editor_property("hidden") and
            visual.get_editor_property("hidden") and not encounter.get_visible_party_count(),
            f"{model}'s encounter left the battle view or fighters visible")
    result = {"enemy": model, "style": style, "weapon": weapon, "guarded_damage": expected_loss,
              "guard_penetration": guard_penetration, "flight_cm": round(travelled, 1),
              "battle_gap_cm": round(minimum_gap, 1)}
    if PREVIEWS:
        require(captured and (Path(PREVIEWS) / f"{model}-in-flight.png").is_file(), f"{model}'s preview was not saved")
    unreal.log(f"AB_RANGED_ATTACK_PIE_OK {result}")
    return result


def check_snowline_approach(world):
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 175)
    trail, arena = (nav.project_navigation_point(world, unreal.Vector(x, y, z + 96), extent)
                    for x, y, z in (SNOWLINE_ARENA_APPROACH, SNOWLINE_ARENA))
    require(trail is not None and arena is not None, "Snowline battle approach did not project to Recast")
    for source, goal in ((trail, arena), (arena, trail)):
        path = nav.find_navigation_path(world, source, goal)
        require(path and path.is_valid() and not path.is_partial(), "Snowline battle approach has no return path")


def verify():
    locations = [(map_path, template, [row[0] for row in roster if row[0] in CASES])
                 for map_path, template, roster in PROFILES if any(row[0] in CASES for row in roster)]
    for index, (map_path, template, models) in enumerate(locations):
        previous = WORLDS.get_game_world() if index else None
        if previous:
            command(previous, unreal.GameplayStatics.get_player_controller(previous, 0), f"open {WORLD}{map_path}")
        world, pc, pawn = yield from wait_until(
            lambda: get_player(map_path.rsplit("/", 1)[-1]) if WORLDS.get_game_world() != previous else None,
            100, f"Could not reach {map_path}")
        require(not pc.is_field_selection_open(), "The battle fixture left the opening selection active")
        if WORLD + map_path == SNOWLINE_MAP:
            check_snowline_approach(world)
        encounters = {str(actor.get_editor_property("encounter_id")): actor for actor in actors(world, "ABPartyBattleEncounter")}
        for model in models:
            summary = yield from verify_shot(world, pc, pawn, encounters[profile_id(template, model)], model)
            RESULTS.append(summary)


def tick(_):
    if operation.gi_running:
        return
    try:
        next(operation)
        return
    except StopIteration:
        require(len(RESULTS) == len(CASES), "Ranged cases were skipped")
        unreal.log(f"AB_RANGED_ATTACKS_PIE_OK {len(RESULTS)} encounters")
    except Exception:
        unreal.log_error(traceback.format_exc())
    REPORT.write_text(json.dumps(RESULTS, indent=2) + "\n", encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Run with the {SAVE_SLOT} save slot")
unreal.SystemLibrary.execute_console_command(WORLDS.get_editor_world(), "Aetherbound.TestGearAppearanceFixture regional-ranged")
require(unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0), "Could not reset the isolated battle save")
first_map = next(map_path for map_path, _, roster in PROFILES if any(row[0] in CASES for row in roster))
require(LEVELS.load_level(WORLD + first_map), "Could not open the first ranged battle map")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
