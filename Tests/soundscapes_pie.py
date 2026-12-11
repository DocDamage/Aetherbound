"""Exercise regional music, streamed room transitions and chapter victory audio in PIE."""

import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, command, get_player, require, tap, wait, wait_until


ROOT = "/Game/Aetherbound/World/"
HOMETOWN = "Eldervale/CoastalHometown/L_CoastalHometown"
ELDERBOOM = "Eldervale/Elderboom/L_Elderboom"
CAMP = "Underdeep/LanternCamp/L_LanternCamp"
VAULT = "Underdeep/PressureVault/L_PressureVault"
SANCTUM = "Nerathis/LanternSanctum/L_LanternSanctum"
SAVE_SLOT = "AetherboundSoundscapesPIE"
LOG = Path(os.environ["AB_SOUNDSCAPE_PIE_LOG"])
AMBIENCE = (
    ("Eldervale/Crownfall/ForgottenCatacombs/L_ForgottenCatacombs", "dungeon_hollow_dark_pad_bell_grave", "The_Haunted_Manor"),
    ("Eldervale/Highcrest/ServiceTunnels/L_HighcrestServiceTunnels", "piano_creepy_dark_suspense_panning", "Crimson_Nocturne"),
    ("Eldervale/BellkeepersUndercroft/L_BellkeepersUndercroft", "calm_mystery_pad_quite_sweep_morph_dark", "Crimson_Nocturne"),
    ("Eldervale/ZeppelinStation/Cabin/L_ZeppelinCabin", "cabin_metal_hum_quite_huge_moving_machine", "Sky_Empire"),
    ("Ironreach/Foundry/L_IronreachFoundry", "lab_hum_white_noise_clean_huge_tech_quite", "Sky_Empire"),
    ("Ironreach/BoilerTunnels/L_BoilerTunnels", "huming_lab_huge_white_noise_windy_howling", "Sky_Empire"),
    ("Underdeep/CrystalAquifer/L_CrystalAquifer", "suspense_spooky_dark_tremolo_scared_pad_crystal_metallic", "The_Haunted_Manor"),
    ("Underdeep/PressureVault/L_PressureVault", "suspense_spooky_dark_tremolo_scared_pad_crystal_demonic", "The_Haunted_Manor"),
    ("Ashara/SunkenCistern/L_SunkenCistern", "spooky_morph_rise_build_dark_disturbing", "Draconic_Dominion"),
    ("Frostheim/SnowlinePass/L_SnowlinePass", "howling_ESM_MVG_cinematic_fx_wild_strong_howling_lonely_empty", "Aetheria"),
    ("Solkaris/ResonanceWorks/L_ResonanceWorks", "suspense_spooky_dark_tremolo_scared_pad_crystal_metallic_wav_po", "Aetheria"),
    ("Ashlands/EclipseCrucible/L_EclipseCrucible", "space_noise_space_huge_pad_rise_empty_quite", "Astral_Horizons"),
    (SANCTUM, "holy_holly_crystally_pad_bright_slow_01", "Tideborn"),
)


def find_cue(marker, after=0):
    with LOG.open("rb") as stream:
        stream.seek(after)
        text = stream.read().decode("utf-8", errors="replace")
    return next((line for line in text.splitlines() if marker in line), None)


def hear(marker, after=0):
    return (yield from wait_until(lambda: find_cue(marker, after), 12, f"Did not play {marker}"))


def start_time(line):
    match = re.search(r"start=([0-9]+[.][0-9]+)", line)
    require(match, f"Missing start position: {line}")
    return float(match[1])


def resumed(line):
    seconds = start_time(line)
    require(seconds >= 0.5, f"The score did not resume its previous position: {line}")
    return seconds


def travel_to(package):
    old = WORLDS.get_game_world()
    start = LOG.stat().st_size
    command(old, unreal.GameplayStatics.get_player_controller(old, 0), f"open {ROOT}{package}")
    player = yield from wait_until(
        lambda: get_player(package.rsplit("/", 1)[-1]) if WORLDS.get_game_world() != old else None,
        85, f"Could not open {package}")
    return player, start


def interact_at_door(world, pc, pawn, door):
    require(pawn.set_actor_location(door.get_actor_location(), False, True), "Could not reach the door threshold")
    yield from wait(world, 0.65)
    require(pc.find_building_door() == door, "The door could not be used")
    offset = LOG.stat().st_size
    yield from tap(world, pc, "E")
    return offset


def visit_chapel(player):
    world, pc, pawn = player
    yield from hear("Music Moonfall_Kingdom/M_03 scene=0")
    door, = [door for door in actors(world, "ABBuildingDoor")
             if str(door.get_editor_property("building_id")) == "elderboom.chapel"]
    chapel_music = "Music Moonfall_Kingdom/M_05 scene=11"
    street_music = "Music Moonfall_Kingdom/M_03 scene=0"
    offset = yield from interact_at_door(world, pc, pawn, door)
    require(start_time((yield from hear(chapel_music, offset))) == 0, "A new room borrowed another location's score")
    yield from hear("Ambience S_cinematic_fx_ambient_loops_shiny_holy_glory_light_bright_bell in L_ElderboomChapel", offset)
    require(pc.has_visited_building("elderboom.chapel"), "The chapel visit was not recorded")

    yield from wait(world, 0.75)
    offset = LOG.stat().st_size
    yield from tap(world, pc, "Tab")
    yield from wait_until(pc.is_field_selection_open, 8, "Could not open the field representative menu inside the chapel")
    yield from hear("Music Moonfall_Kingdom/M_02 scene=1", offset)
    offset = LOG.stat().st_size
    yield from tap(world, pc, "Escape")
    yield from wait_until(lambda: not pc.is_field_selection_open(), 8, "The field representative menu did not close")
    interior_time = resumed((yield from hear(chapel_music, offset)))

    exit_door, = [door for door in actors(world, "ABBuildingDoor") if door.get_editor_property("interior_exit")]
    offset = yield from interact_at_door(world, pc, pawn, exit_door)
    exterior_time = resumed((yield from hear(street_music, offset)))
    yield from wait_until(lambda: not any(door.get_editor_property("interior_exit")
                                          for door in actors(world, "ABBuildingDoor")),
                          15, "The chapel stayed loaded after leaving")
    offset = yield from interact_at_door(world, pc, pawn, door)
    revisit_time = resumed((yield from hear(chapel_music, offset)))
    require(revisit_time > interior_time, "Reopening the chapel lost its own bookmark")
    exit_door, = [door for door in actors(world, "ABBuildingDoor") if door.get_editor_property("interior_exit")]
    offset = yield from interact_at_door(world, pc, pawn, exit_door)
    require(resumed((yield from hear(street_music, offset))) > exterior_time,
            "Returning to the street lost its own bookmark")
    unreal.log(f"AB_INTERIOR_SCORE_PIE_OK chapel menu {interior_time:.2f}s, chapel revisit {revisit_time:.2f}s")


def check_story(player, story, music):
    world, pc, pawn = player
    scene, = [item for item in actors(world, "ABOpeningGathering")
              if str(item.get_editor_property("story_discovery")) == story]
    bounds = scene.get_editor_property("interaction_bounds")
    require(pawn.set_actor_location(bounds.get_world_location(), False, True), f"Could not reach {story}")
    yield from wait(world, 0.7)
    require(pc.find_opening_gathering() == scene, f"The conversation {story} was unavailable")
    offset = LOG.stat().st_size
    yield from tap(world, pc, "E")
    require(scene.is_open_for(pc), f"Could not start {story}")
    yield from hear(f"Music {music}", offset)
    for page in range(12):
        if not scene.is_open_for(pc):
            break
        yield from wait(world, 0.12)
        yield from tap(world, pc, "Gamepad_FaceButton_Left" if page % 2 == 0 else "E")
    require(not scene.is_open_for(pc), f"Could not finish {story}")


def verify_secret_boss(world, pc):
    boss, = [actor for actor in actors(world, "ABPartyBattleEncounter")
             if str(actor.get_editor_property("encounter_id")) == "underdeep.pressure-vault.gauge-keeper"]
    boss.set_editor_property("enemy_health", 1)
    battle = pc.get_party_battle()
    offset = LOG.stat().st_size
    require(battle.start_encounter(boss), "Could not challenge the Gauge Keeper")
    yield from hear("Music The_Haunted_Manor/M_20 scene=14", offset)
    battle.confirm_selection()
    yield from wait_until(lambda: battle.get_phase() == unreal.ABPartyBattlePhase.RESULT, 30,
                          "The Gauge Keeper battle did not reach its result")
    after_victory = LOG.stat().st_size
    battle.confirm_selection()
    require(not battle.is_battle_open() and boss.is_cleared(), "The Gauge Keeper victory did not restore exploration")
    resumed((yield from hear("Music The_Haunted_Manor/M_14 scene=0", after_victory)))
    unreal.log("AB_OPTIONAL_BOSS_SCORE_PIE_OK Gauge Keeper and Pressure Vault exploration")


def win_chapter_battle(world, pc):
    boss, = [actor for actor in actors(world, "ABPartyBattleEncounter")
             if str(actor.get_editor_property("encounter_id")) == "nerathis.sanctum.abyssal-custodian"]
    # Keep this soundscape test short while following normal attack, victory and return code.
    boss.set_editor_property("enemy_health", 1)
    battle = pc.get_party_battle()
    offset = LOG.stat().st_size
    require(battle.start_encounter(boss) and battle.get_visible_party_count() == 5,
            "The Abyssal Custodian battle could not open")
    yield from hear("Music Tideborn/M_16 scene=6", offset)
    battle.confirm_selection()
    yield from wait_until(lambda: battle.get_phase() == unreal.ABPartyBattlePhase.RESULT, 30,
                          "The battle did not reach its result")
    require(battle.get_last_outcome() == unreal.ABPartyBattleOutcome.VICTORY, "The party did not win")
    yield from hear("Music Tideborn/M_18 scene=12", offset)
    after_victory = LOG.stat().st_size
    battle.confirm_selection()
    require(not battle.is_battle_open() and boss.is_cleared(), "Victory did not restore exploration")
    resumed((yield from hear("Music Tideborn/M_05 scene=0", after_victory)))
    unreal.log("AB_CHAPTER_CLEAR_SCORE_PIE_OK Custodian battle, victory and field score")


def verify():
    hometown = yield from wait_until(lambda: get_player("L_CoastalHometown"), 120, "Hometown did not start")
    world, pc, _ = hometown
    yield from wait_until(pc.is_field_selection_open, 8, "The starting warrior selection did not open")
    yield from wait(world, 0.5)
    yield from tap(world, pc, "Gamepad_FaceButton_Bottom")
    yield from wait_until(lambda: not pc.is_field_selection_open() and str(pc.get_field_representative()) != "None",
                          12, "The starting warrior selection did not save")
    yield from check_story(hometown, "None", "Moonfall_Kingdom/M_01 scene=3")
    player, _ = yield from travel_to(ELDERBOOM)
    yield from visit_chapel(player)
    player, offset = yield from travel_to(CAMP)
    camp_music = "Music The_Haunted_Manor/M_03 scene=0"
    require(start_time((yield from hear(camp_music, offset))) == 0, "Lantern Camp inherited another region's time")
    yield from check_story(player, "underdeep.lantern-camp.pressure-vault-request", "The_Haunted_Manor/M_16 scene=13")
    player, offset = yield from travel_to(ELDERBOOM)
    street_time = resumed((yield from hear("Music Moonfall_Kingdom/M_03 scene=0", offset)))
    player, offset = yield from travel_to(CAMP)
    cave_time = resumed((yield from hear(camp_music, offset)))
    unreal.log(f"AB_REGION_SCORE_PIE_OK Elderboom {street_time:.2f}s and Lantern Camp {cave_time:.2f}s")
    for package, wave, album in AMBIENCE:
        player, offset = yield from travel_to(package)
        yield from hear(f"Music {album}/", offset)
        yield from hear(f"Ambience S_cinematic_fx_ambient_loops_{wave} in {package.rsplit('/', 1)[-1]}", offset)
        if package == VAULT:
            yield from wait(player[0], 0.75)
            yield from verify_secret_boss(*player[:2])
        unreal.log(f"AB_SOUNDSCAPE_BED_PIE_OK {package} {wave}")
    yield from wait(player[0], 0.65)
    yield from win_chapter_battle(*player[:2])


def tick(_):
    if operation.gi_running:
        return
    try:
        next(operation)
        return
    except StopIteration:
        unreal.log(f"AB_SOUNDSCAPES_PIE_OK {len(AMBIENCE) + 1} ambience tracks, room and victory transitions")
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT") == SAVE_SLOT, f"Run with test save slot {SAVE_SLOT}")
if unreal.GameplayStatics.does_save_game_exist(SAVE_SLOT, 0):
    require(unreal.GameplayStatics.delete_game_in_slot(SAVE_SLOT, 0), "Could not reset the test save")
require(LEVELS.load_level(ROOT + HOMETOWN), "Could not load Coastal Hometown")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
