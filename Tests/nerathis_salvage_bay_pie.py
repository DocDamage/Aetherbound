"""Walk into the Zombie Mutant ambush, then challenge and loot the Salvage Guardian."""

import math
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, capture, check_arrival, command, get_player, require, tap, wait, wait_until
from highcrest_castle_pie import walk
from commission_nerathis_salvage_bay import BOSS_ID, CHALLENGE, REWARD, ZOMBIE_ID
from commission_nerathis_ruins import VESTIBULE
from commission_regional_encounters import spacing


SLOT = "AetherboundNerathisSalvagePIE"
PHASE = unreal.ABPartyBattlePhase
GUARD = unreal.ABPartyBattleCommand.GUARD
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def find_encounter(world, key):
    return next(actor for actor in actors(world, "ABPartyBattleEncounter")
                if str(actor.get_editor_property("encounter_id")) == key)


def ranks(pc, encounter, pawn):
    battle = pc.get_party_battle()
    require(battle.get_visible_party_count() == 5 and battle.get_enemy_count() == 1,
            "The encounter did not deploy the complete party against one opponent")
    require(pc.get_view_target() == encounter and pawn.get_editor_property("hidden"), "The battle camera did not take over")
    result = spacing(encounter)
    require(result["edge_gap_cm"] >= 100, f"The encounter opens too close to the party: {result}")
    unreal.log(f"AB_SALVAGE_RANKS_OK {result}")


def verify_framing(world, encounter, bottom=-.94):
    camera = unreal.GameplayStatics.get_player_camera_manager(world, 0)
    rotation = camera.get_camera_rotation()
    forward = unreal.MathLibrary.get_forward_vector(rotation)
    right = unreal.MathLibrary.get_right_vector(rotation)
    up = unreal.MathLibrary.get_up_vector(rotation)
    half_fov = math.tan(math.radians(camera.get_fov_angle() * .5))
    mesh = encounter.get_editor_property("enemy_visual").get_component_by_class(unreal.SkeletalMeshComponent)

    def dot(a, b):
        return a.x * b.x + a.y * b.y + a.z * b.z

    for component in [*encounter.get_editor_property("party_meshes"), mesh]:
        origin, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        offset = origin - camera.get_camera_location()
        for point in (offset, offset + unreal.Vector(0, 0, extent.z), offset - unreal.Vector(0, 0, extent.z)):
            depth = dot(point, forward)
            require(depth > 0, f"{component.get_name()} is behind the battle camera")
            horizontal = dot(point, right) / (depth * half_fov)
            vertical = dot(point, up) * (16 / 9) / (depth * half_fov)
            require(abs(horizontal) < .87 and bottom < vertical < .94,
                    f"{component.get_name()} is clipped in the battle camera at ({horizontal:.2f}, {vertical:.2f})")


def guard_round(battle, number):
    for member in range(5):
        require(battle.get_phase() == PHASE.PARTY_TURN and battle.get_acting_member() == member
                and battle.get_round() == number, f"Could not guard with warrior {member} in round {number}")
        battle.move_selection(1)
        require(battle.get_selected_command() == GUARD, "Guard is missing from the command menu")
        battle.confirm_selection()
    require(battle.get_phase() == PHASE.ENEMY_TURN, "The enemy turn was skipped")
    battle.confirm_selection()


def next_round(battle, number):
    yield from wait_until(lambda: battle.get_phase() == PHASE.PARTY_TURN and battle.get_round() == number,
                          18, f"The battle did not reach round {number}")


def win(battle):
    def advance():
        phase = battle.get_phase()
        if phase == PHASE.RESULT:
            require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, "Party lost the battle")
            battle.confirm_selection()
        elif phase in (PHASE.PARTY_TURN, PHASE.CHOOSING_TARGET, PHASE.ENEMY_TURN):
            battle.confirm_selection()
        return not battle.is_battle_open()

    yield from wait_until(advance, 50, "The party did not win and return to exploration")


def saved_reward_count():
    save = Path(unreal.Paths.project_saved_dir()) / "SaveGames" / f"{SLOT}.sav"
    if not save.is_file():
        return 0
    payload = save.read_bytes().lower()
    return payload.count(REWARD.encode("utf-8")) + payload.count(REWARD.encode("utf-16-le"))


def play():
    log_path = Path(os.environ["AB_SALVAGE_PIE_LOG"])
    world, pc, pawn = yield from wait_until(lambda: get_player("L_DrownedVestibule"), 120, "Vestibule did not start")
    yield from check_arrival(world, pawn, "DefaultArrival")
    zombie = find_encounter(world, ZOMBIE_ID)
    guardian = find_encounter(world, BOSS_ID)
    battle = pc.get_party_battle()
    require(zombie.get_editor_property("random_encounter") and not guardian.get_editor_property("random_encounter"),
            "The zombie and guardian are assigned to the wrong kind of encounter")
    require(zombie.get_editor_property("enemy_run"), "Zombie Mutant is missing its native locomotion")
    require(guardian.get_editor_property("enemy_health") == 238 and str(guardian.get_editor_property("gear_reward")) == REWARD,
            "The guardian is missing its authored health or loot")

    # Keep the normal distance-triggered encounter path while making its candidate pool deterministic.
    for other in actors(world, "ABPartyBattleEncounter"):
        if other != zombie and other.get_editor_property("random_encounter"):
            other.set_editor_property("random_encounter", False)
    zombie.set_editor_property("enemy_health", 24)
    nav = unreal.WBLevelTools
    target = nav.project_navigation_point(world, unreal.Vector(510, 0, -125), unreal.Vector(55, 55, 125))
    require(target is not None, "Missing a walkable approach through the random encounter zone")
    unreal.AIHelperLibrary.simple_move_to_location(pc, target)
    yield from wait_until(lambda: battle.is_battle_open(), 25, "Walking never triggered Zombie Mutant")
    ranks(pc, zombie, pawn)
    if RENDERED:
        yield from capture(world, pc, "NerathisZombieMutant.png")
    for number, role in ((1, "guard"), (2, "attack")):
        guard_round(battle, number)
        clip = zombie.get_editor_property(f"enemy_{role}")
        require(clip is not None, f"Zombie Mutant has no {role} clip")
        yield from wait_until(lambda: zombie.get_enemy_animation(0) == clip, 4, f"Zombie Mutant did not play its {role} take")
        yield from next_round(battle, number + 1)
    yield from win(battle)
    require(not pc.has_cleared_party_encounter(ZOMBIE_ID), "The repeatable zombie became permanently cleared")
    zombie.set_actor_enable_collision(False)

    guardian.set_editor_property("enemy_health", 56)
    yield from walk(world, pc, pawn, CHALLENGE)
    require(pc.find_party_encounter() == guardian, "The salvage bay approach did not reach the challenge")
    require(saved_reward_count() == 0, "The trident was owned before the guardian fight")
    yield from tap(world, pc, "E")
    ranks(pc, guardian, pawn)
    yield from wait(world, .22)
    verify_framing(world, guardian)
    if RENDERED:
        yield from capture(world, pc, "NerathisSalvageGuardian.png")
    guard_round(battle, 1)
    yield from next_round(battle, 2)
    offset = log_path.stat().st_size
    guard_round(battle, 2)
    yield from wait_until(lambda: guardian.get_enemy_animation(0) == guardian.get_editor_property("enemy_cast"), 5,
                          "The guardian did not play the bilge discharge take")
    yield from next_round(battle, 3)
    with log_path.open("rb") as log:
        log.seek(offset)
        require(b"Spawn NS_Projectile_Lightning01 flight=1" in log.read(), "The bilge discharge did not launch lightning")
    yield from win(battle)
    require(guardian.is_cleared() and guardian.get_editor_property("completion_gate").get_editor_property("hidden"),
            "The defeated guardian left the reward on display")
    require(saved_reward_count() == 1, "The trident was not granted exactly once")

    command(world, pc, f"open {VESTIBULE}")
    new_world, new_pc, _ = yield from wait_until(
        lambda: get_player("L_DrownedVestibule") if WORLDS.get_game_world() != world else None,
        90, "Vestibule reload failed")
    require(new_pc.has_cleared_party_encounter(BOSS_ID) and find_encounter(new_world, BOSS_ID).is_cleared()
            and saved_reward_count() == 1, "The boss clear or trident did not survive reload")
    unreal.log("AB_NERATHIS_SALVAGE_PIE_OK walking zombie ambush, guard and attack takes, optional boss, lightning, rank-seven trident")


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
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


if __name__ == "__main__":
    require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SLOT, "Supply the dedicated Salvage Bay test save slot")
    if unreal.GameplayStatics.does_save_game_exist(SLOT, 0):
        require(unreal.GameplayStatics.delete_game_in_slot(SLOT, 0), "Could not reset the Salvage Bay test save")
    require(LEVELS.load_level(VESTIBULE), "Could not open Drowned Vestibule")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    operation = play()
    callback = unreal.register_slate_post_tick_callback(tick)
    LEVELS.editor_request_begin_play()
