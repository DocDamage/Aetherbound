"""Check the live stage of every authored random encounter in the regional roster maps."""

import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, command, get_player, require, wait_until
from commission_regional_encounters import PROFILES, WORLD, profile_id


PHASE = unreal.ABPartyBattlePhase
REPORT = Path(os.environ["AB_LINEUP_REPORT"])
PREVIEWS = os.environ.get("AB_LINEUP_PREVIEWS")
SAVE_SLOT = "AetherboundRegionalLineupPIE"
REGION = os.environ.get("AB_LINEUP_REGION")
LOCATIONS = tuple(row for row in PROFILES if not REGION or row[0].split("/", 1)[0] == REGION)
VERIFIED = []


def encounter_id(encounter):
    return str(encounter.get_editor_property("encounter_id"))


def opponent_actors(encounter):
    yield encounter.get_editor_property("enemy_visual")
    for profile in encounter.get_editor_property("additional_enemies"):
        yield profile.get_editor_property("visual")


def check_opponent_clips(encounter, slot, mesh):
    profile = encounter if slot == 0 else encounter.get_editor_property("additional_enemies")[slot - 1]
    prefix = "enemy_" if slot == 0 else ""
    skeleton = mesh.get_editor_property("skeleton")
    for role in ("idle", "attack", "run", "hit", "guard", "cast"):
        clip = profile.get_editor_property(prefix + role)
        if clip is None and role not in ("idle", "attack"):
            continue
        require(clip and clip.get_editor_property("skeleton") == skeleton,
                f"{encounter_id(encounter)} has no compatible {role} clip for {mesh.get_name()}")


def opening_separation(encounter, opponent):
    foe, foe_extent = opponent.get_actor_bounds(False)
    center_gap = edge_gap = math.inf
    for warrior in encounter.get_editor_property("party_meshes"):
        hero, hero_extent, _ = unreal.SystemLibrary.get_component_bounds(warrior)
        dx, dy = abs(hero.x - foe.x), abs(hero.y - foe.y)
        center_gap = min(center_gap, math.hypot(dx, dy))
        edge_gap = min(edge_gap, math.hypot(max(0, dx - hero_extent.x - foe_extent.x),
                                           max(0, dy - hero_extent.y - foe_extent.y)))
    return round(center_gap, 1), round(edge_gap, 1)


def verify_opening(world, pc, pawn, encounter, all_opponents, expected_model):
    identifier = encounter_id(encounter)
    lineup = list(opponent_actors(encounter))
    require(all(lineup) and len(set(lineup)) == len(lineup), f"{identifier} has a missing/shared enemy actor")
    require(all(enemy.get_editor_property("hidden") for enemy in lineup), f"{identifier} was visible on the field")
    battle = pc.get_party_battle()
    require(battle.start_encounter(encounter) and battle.get_visible_party_count() == 5,
            f"{identifier} could not open with all five warriors")
    require(pc.get_view_target() == encounter and pawn.get_editor_property("hidden"),
            f"{identifier} did not switch to the battle camera and hide the field pawn")
    meshes = []
    gaps = []
    for slot, enemy in enumerate(lineup):
        component = enemy.get_component_by_class(unreal.SkeletalMeshComponent)
        mesh = component and component.get_skeletal_mesh_asset()
        require(mesh and component.is_visible() and not enemy.get_editor_property("hidden"),
                f"{identifier} has no visible mesh for enemy {slot + 1}")
        if slot == 0 and expected_model:
            require(mesh.get_name() == f"SK_{expected_model}", f"{identifier} uses {mesh.get_name()}")
        check_opponent_clips(encounter, slot, mesh)
        pose = encounter.get_enemy_animation(slot)
        require(pose and pose.get_editor_property("skeleton") == mesh.get_editor_property("skeleton"),
                f"{identifier} has no compatible stance for {mesh.get_name()}")
        gap = opening_separation(encounter, enemy)
        require(gap[1] >= 100, f"{identifier} leaves only {gap[1]} cm between {mesh.get_name()} and a warrior")
        gaps.append(gap)
        meshes.append(mesh.get_path_name())
    for other in all_opponents.difference(lineup):
        require(other.get_editor_property("hidden"), f"{identifier} revealed another random encounter's enemy")
    if PREVIEWS and expected_model in ("Glasssaint", "Mothoracle"):
        path = Path(PREVIEWS) / f"{expected_model}.png"
        command(world, pc, f'HighResShot 1280x720 filename="{path.as_posix()}"')
        yield from wait_until(path.is_file, 20, f"Could not capture {expected_model}")
    return {"encounter": identifier, "opponents": meshes, "opening_gaps_cm": gaps}


def win_fast(battle, identifier):
    # Each test enemy starts with one HP. Use normal strikes, targeting and result
    # confirmation to check that the stage clears without waiting through full fights.
    def apply_command():
        phase = battle.get_phase()
        if phase in (PHASE.PARTY_TURN, PHASE.CHOOSING_TARGET, PHASE.ENEMY_TURN, PHASE.RESULT):
            if phase == PHASE.RESULT:
                require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, f"{identifier} did not end in victory")
            battle.confirm_selection()
        return battle.get_phase() == PHASE.CLOSED

    yield from wait_until(apply_command, 20, f"{identifier} did not return to the field")


def verify():
    for index, (location, template_id, roster) in enumerate(LOCATIONS):
        previous = WORLDS.get_game_world() if index else None
        if index:
            command(previous, unreal.GameplayStatics.get_player_controller(previous, 0), f"open {WORLD}{location}")
        world, pc, pawn = yield from wait_until(
            lambda: get_player(location.rsplit("/", 1)[-1]) if WORLDS.get_game_world() != previous else None,
            75, f"Could not reach {location} in PIE")
        unreal.GameplayStatics.set_global_time_dilation(world, 4.0)
        encounters = {
            encounter_id(actor): actor for actor in actors(world, "ABPartyBattleEncounter")
            if actor.get_editor_property("random_encounter")
        }
        expected = {profile_id(template_id, row[0]): row[0] for row in roster}
        require({template_id, *expected} <= encounters.keys(), f"{location} is missing authored roster entries")
        all_opponents = {enemy for encounter in encounters.values() for enemy in opponent_actors(encounter) if enemy}
        for identifier, encounter in sorted(encounters.items()):
            encounter.set_editor_property("enemy_health", 1)
            if additional := encounter.get_editor_property("additional_enemies"):
                for profile in additional:
                    profile.set_editor_property("health", 1)
                encounter.set_editor_property("additional_enemies", additional)
            field_view = pc.get_view_target()
            record = yield from verify_opening(world, pc, pawn, encounter, all_opponents, expected.get(identifier))
            yield from win_fast(pc.get_party_battle(), identifier)
            require(pc.get_view_target() == field_view and not pawn.get_editor_property("hidden") and
                    not encounter.get_visible_party_count() and
                    all(enemy.get_editor_property("hidden") for enemy in opponent_actors(encounter)),
                    f"{identifier} left a visible fighter behind or did not restore the field camera")
            VERIFIED.append({"map": location, **record})
            unreal.log(f"AB_REGIONAL_LINEUP_PIE_OK {record}")


def tick(_):
    if operation.gi_running:
        return
    try:
        next(operation)
        return
    except StopIteration:
        unreal.log(f"AB_REGIONAL_LINEUPS_PIE_OK {len(VERIFIED)} encounters")
    except Exception:
        unreal.log_error(traceback.format_exc())
    REPORT.write_text(json.dumps(VERIFIED, indent=2) + "\n", encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Run the test with the {SAVE_SLOT} save slot")
require(LOCATIONS and LEVELS.load_level(WORLD + LOCATIONS[0][0]), "Could not open the first regional roster map")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
