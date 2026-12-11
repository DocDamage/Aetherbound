"""Walk to each gear guardian and verify its moves and reward in PIE."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, capture, check_arrival, command, get_player, require, tap, wait, wait_until
from highcrest_castle_pie import walk
from nerathis_salvage_bay_pie import find_encounter, guard_round, next_round, verify_framing, win
from commission_guardian_vaults import AMMIT, REAPER, SPIDER
from commission_late_guardian_vaults import BLOODFROST, INFERNAL, VAELITH
from commission_standalone_guardians import CLASTOMECHANUS, ELASMOTHERIUM
from commission_regional_encounters import spacing
from expedition_party_pie import check_party_inventory


LATE = os.environ.get("AB_LATE_GUARDIAN_PIE") == "1"
SLOT = "AetherboundLateGuardianVaultsPIE" if LATE else "AetherboundGuardianVaultsPIE"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
LOG = Path(os.environ["AB_GUARDIAN_PIE_LOG"]) if RENDERED else None
CASES = (((BLOODFROST, "NS_Projectile_Shard_V1"), (VAELITH, "NS_Projectile_Lightning01"),
          (INFERNAL, "NS_Projectile_Fireball01"), (ELASMOTHERIUM, "NS_Projectile_Rock_V2"),
          (CLASTOMECHANUS, "NS_Projectile_Lightning01")) if LATE else
         ((REAPER, "NS_Projectile_Ghostly01"), (AMMIT, "NS_Projectile_Rock_V2"), (SPIDER, "NS_Projectile_Ghostly01")))
REWARD_NAMES = {REAPER.key: "Ruin Psalm", AMMIT.key: "Eclipse Shield", SPIDER.key: "Crystalline Conduit Staff",
                BLOODFROST.key: "Frostbound Leg Armor", VAELITH.key: "Celestial Cleaver",
                INFERNAL.key: "Molten-face hammer", ELASMOTHERIUM.key: "Gilded filigree cuirass",
                CLASTOMECHANUS.key: "Mechanical Relic Blade"}
LATE_GEAR_NAMES = ("Iron Briar", "Oathguard coat", "Ancient battleaxe", "Glacier mail", "Sharkhook spear",
                   "Snowline cloak", "Iron forge hammer", "Rail mail", "Nature Channeling Staff",
                   "Enigmatic Hooded Cloak")


def saved_count(reward):
    save = Path(unreal.Paths.project_saved_dir()) / "SaveGames" / f"{SLOT}.sav"
    if not save.is_file():
        return 0
    payload = save.read_bytes().lower()
    return payload.count(reward.encode("utf-8")) + payload.count(reward.encode("utf-16-le"))


def load_map(world, pc, map_path):
    command(world, pc, f"open {map_path}")
    return (yield from wait_until(lambda: get_player(map_path.rsplit("/", 1)[-1])
                                 if WORLDS.get_game_world() != world else None,
                                 60, f"PIE could not load {map_path}"))


def spider_body_gap(encounter):
    skin = encounter.get_editor_property("enemy_visual").get_component_by_class(unreal.SkeletalMeshComponent)
    body = skin.get_socket_location("biped_com")
    heroes = [unreal.SystemLibrary.get_component_bounds(warrior)[0]
              for warrior in encounter.get_editor_property("party_meshes")]
    return min((body - hero).length2d() for hero in heroes)


def late_pose_spacing(guardian, encounter):
    skin = encounter.get_editor_property("enemy_visual").get_component_by_class(unreal.SkeletalMeshComponent)
    posed = unreal.WBLevelTools.measure_skeletal_pose(skin, None, 0)
    require(posed is not None, f"Could not inspect {guardian.name}'s posed skin in PIE")
    bottom, top = posed
    require(abs(bottom.z - guardian.stage[2]) <= 18 and
            guardian.height * .85 <= top.z - bottom.z <= guardian.height * 1.18,
            f"{guardian.name} animated away from the battle floor: {bottom} to {top}")
    warriors = encounter.get_editor_property("party_meshes")
    gap = min(bottom.x - (center.x + extent.x) for center, extent, _ in
              (unreal.SystemLibrary.get_component_bounds(warrior) for warrior in warriors))
    require(gap >= 125, f"{guardian.name} starts within {gap:.1f} cm of the party's skinned edge")
    return round(gap, 1)


def win_with_tactics(battle, guardian):
    phase = unreal.ABPartyBattlePhase
    commands = unreal.ABPartyBattleCommand
    last_round = 0
    shield_round = 0

    def turn():
        nonlocal last_round, shield_round
        current = battle.get_phase()
        health = [battle.get_member_health(index) for index in range(5)]
        if current == phase.RESULT:
            require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY,
                    f"The party lost to {guardian.name} with {battle.get_enemy_health()} HP left")
            battle.confirm_selection()
        elif current == phase.PARTY_TURN:
            member, round_number = battle.get_acting_member(), battle.get_round()
            if round_number != last_round:
                last_round = round_number
                unreal.log(f"AB_LATE_GUARDIAN_ROUND {guardian.key} round={round_number} "
                           f"enemy_hp={battle.get_enemy_health()} party_hp={health}")
                if round_number >= 8:
                    require(battle.get_enemy_health() < guardian.health,
                            f"No party attacks connected with {guardian.name}")
            wounded = [battle.get_member_max_health(index) - hp for index, hp in enumerate(health) if hp > 0]
            surge = round_number % 3 == 2
            ready = battle.has_technique_charge(member)
            choice = commands.STRIKE
            if member == 4 and ready and (min(health) == 0 or sum(wounded) >= 40):
                choice = commands.TECHNIQUE
            elif battle.get_salves() > 0 and min(hp for hp in health if hp > 0) <= 17:
                choice = commands.MEND
            elif surge and member == 0:
                choice = commands.JUMP
            elif surge and member == 1 and ready:
                choice = commands.TECHNIQUE
                shield_round = round_number
            elif surge and member == 2 and ready and shield_round != round_number:
                choice = commands.TECHNIQUE
                shield_round = round_number
            elif round_number % 3 == 0 and member in (0, 2, 3) and ready:
                choice = commands.TECHNIQUE
            elif surge and round_number != shield_round:
                choice = commands.GUARD
            for _ in range(5):
                if battle.get_selected_command() == choice:
                    break
                battle.move_selection(1)
            require(battle.get_selected_command() == choice, f"Could not choose {choice} for member {member}")
            battle.confirm_selection()
        elif current in (phase.CHOOSING_TARGET, phase.ENEMY_TURN):
            battle.confirm_selection()
        return not battle.is_battle_open()

    yield from wait_until(turn, 185, f"The party did not finish the full-strength fight with {guardian.name}")


def challenge(guardian, world, pc, pawn, projectile):
    require("UEDPIE_" in world.get_path_name(), "Expected a PIE world")
    yield from check_arrival(world, pawn, "DefaultArrival")
    encounter = find_encounter(world, guardian.key)
    battle = pc.get_party_battle()
    require(not encounter.get_editor_property("random_encounter") and not encounter.is_cleared(),
            f"{guardian.name} should be an optional challenge")
    require(str(encounter.get_editor_property("gear_reward")) == guardian.reward and
            encounter.get_editor_property("enemy_health") == guardian.health,
            f"Incorrect {guardian.name} reward or production health")
    for role in ("idle", "guard", "cast", "attack", "hit"):
        require(encounter.get_editor_property(f"enemy_{role}"), f"Missing {guardian.name} {role} animation")
    run_clip = encounter.get_editor_property("enemy_run") if guardian.has_run else None
    require(not guardian.has_run or run_clip, f"Missing {guardian.name}'s approach animation")
    for other in actors(world, "ABPartyBattleEncounter"):
        if other.get_editor_property("random_encounter"):
            other.set_editor_property("random_encounter", False)

    forward, _ = yield from walk(world, pc, pawn, guardian.challenge)
    require(pc.find_party_encounter() == encounter and saved_count(guardian.reward) == 0,
            f"The approach did not reach the unclaimed {guardian.name} challenge")
    if not LATE:
        encounter.set_editor_property("enemy_health", 68)
    else:
        require(pc.get_party_rank() >= 7, "The full-health guardian test did not load its late-game party")
    yield from tap(world, pc, "E")
    require(battle.get_visible_party_count() == 5 and battle.get_enemy_count() == 1 and pc.get_view_target() == encounter,
            f"{guardian.name} did not deploy the five-warrior battle presentation")
    yield from wait(world, .22)
    gap = spacing(encounter)
    if LATE:
        gap["posed_edge_gap_cm"] = late_pose_spacing(guardian, encounter)
        if guardian == INFERNAL:
            skin = encounter.get_editor_property("enemy_visual").get_component_by_class(unreal.SkeletalMeshComponent)
            wing, = [skin.get_material(index) for index in range(skin.get_num_materials())
                     if skin.get_material(index).get_name().endswith("_Wing")]
            require(wing.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_MASKED and
                    wing.get_editor_property("two_sided"), "The demon wing cutouts are missing in PIE")
    require(gap["edge_gap_cm"] >= 105, f"The party opened too close to {guardian.name}: {gap}")
    verify_framing(world, encounter, bottom=-.52)
    if RENDERED:
        yield from capture(world, pc, f"GuardianVault_{guardian.rig}.png")

    for number, role in ((1, "guard"), (2, "cast"), (3, None), (4, "guard"), (5, "attack")):
        health_before = sum(battle.get_member_health(i) for i in range(5))
        offset = LOG.stat().st_size if LOG else 0
        guard_round(battle, number)
        if role == "attack" and run_clip:
            yield from wait_until(lambda: encounter.get_enemy_animation(0) == run_clip, 5,
                                  f"{guardian.name} never used its approach animation")
        if role:
            clip = encounter.get_editor_property(f"enemy_{role}")
            yield from wait_until(lambda: encounter.get_enemy_animation(0) == clip, 6,
                                  f"{guardian.name} did not play its {role} take in round {number}")
            if LATE and role == "attack":
                yield from wait(world, .43)
                skin = encounter.get_editor_property("enemy_visual").get_component_by_class(unreal.SkeletalMeshComponent)
                bottom, _ = unreal.WBLevelTools.measure_skeletal_pose(skin, None, 0)
                require(bottom.z >= guardian.stage[2] - 25,
                        f"{guardian.name} strikes below its battle floor by {guardian.stage[2] - bottom.z:.1f} cm")
                unreal.log(f"AB_LATE_GUARDIAN_STRIKE {guardian.key} floor_delta_cm={bottom.z - guardian.stage[2]:.1f}")
            if guardian == SPIDER and role == "attack":
                yield from wait(world, .48)
                body_gap = spider_body_gap(encounter)
                require(body_gap >= 135, f"The spider's body entered the party formation at {body_gap:.1f} cm")
                unreal.log(f"AB_SPIDER_CONTACT_SPACING body_to_nearest_warrior_cm={body_gap:.1f}")
                if RENDERED:
                    yield from capture(world, pc, "GuardianVault_DemonicSpider_PincerAttack.png")
        yield from next_round(battle, number + 1)
        health_after = sum(battle.get_member_health(i) for i in range(5))
        if role in ("cast", "attack"):
            require(health_after < health_before, f"{guardian.name}'s {role} never dealt damage")
        else:
            require(health_after == health_before, f"{guardian.name} dealt damage during guard or recovery")
        if role == "cast" and LOG:
            with LOG.open("rb") as log:
                log.seek(offset)
                require(f"Spawn {projectile} flight=1".encode() in log.read(),
                        f"{guardian.name} did not launch {projectile}")

    if guardian == SPIDER:
        battle.confirm_selection()
        battle.confirm_selection()
        hit = encounter.get_editor_property("enemy_hit")
        yield from wait_until(lambda: encounter.get_enemy_animation(0) == hit, 8,
                              "The spider did not react to the party's strike")
    if LATE:
        yield from win_with_tactics(battle, guardian)
    else:
        yield from win(battle)
    require(encounter.is_cleared() and encounter.get_editor_property("completion_gate").get_editor_property("hidden") and
            saved_count(guardian.reward) == 1, f"{guardian.name}'s defeat did not grant exactly one reward")
    returning, _ = yield from walk(world, pc, pawn, guardian.return_point)
    world, pc, pawn = yield from load_map(world, pc, guardian.map)
    require(pc.has_cleared_party_encounter(guardian.key) and find_encounter(world, guardian.key).is_cleared() and
            saved_count(guardian.reward) == 1, f"{guardian.name}'s victory and reward did not persist on reload")
    unreal.log(f"AB_GUARDIAN_VAULT_PIE {guardian.key} forward={forward} return={returning} {gap} reward={guardian.reward}")
    return world, pc, pawn


def play(cases):
    level = cases[0][0].map.rsplit("/", 1)[-1]
    world, pc, pawn = yield from wait_until(lambda: get_player(level), 120, f"PIE could not start {level}")
    for index, (guardian, projectile) in enumerate(cases):
        if index:
            world, pc, pawn = yield from load_map(world, pc, guardian.map)
        world, pc, pawn = yield from challenge(guardian, world, pc, pawn, projectile)
    for guardian, _ in cases:
        require(pc.has_cleared_party_encounter(guardian.key) and saved_count(guardian.reward) == 1,
                f"The save lost {guardian.name}'s victory or reward")
    starting = LATE_GEAR_NAMES if LATE else ()
    check_party_inventory(pc, *starting, *(REWARD_NAMES[guardian.key] for guardian, _ in cases))
    unreal.log(f"AB_GUARDIAN_VAULTS_PIE_OK vaults={len(cases)} walkable routes, full party combat, guard/cast/attack, saved gear")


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


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SLOT, "Supply the dedicated Guardian Vaults PIE slot")
selection = os.environ.get("AB_GUARDIAN_SELECTION", "")
cases = [case for case in CASES if not selection or case[0].rig in selection.split(",")]
require(cases, f"Unknown guardian selection {selection}")
if unreal.GameplayStatics.does_save_game_exist(SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SLOT, 0), "Could not reset the dedicated Guardian Vaults PIE save")
require(LEVELS.load_level(cases[0][0].map), "Could not open the first guardian vault's map")
if LATE:
    unreal.SystemLibrary.execute_console_command(WORLDS.get_editor_world(), "Aetherbound.TestGearAppearanceFixture late-guardians")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "Could not seed the late-game party")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = play(cases)
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
