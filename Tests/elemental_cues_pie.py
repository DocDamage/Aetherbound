"""Check each spell's real flight, impact and single mixed impact sound in PIE."""

import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, command, get_player, require, wait, wait_until


WORLD = "/Game/Aetherbound/World/"
SANCTUM = "Nerathis/LanternSanctum/L_LanternSanctum"
SANCTUM_ROSTER = "nerathis.sanctum.pillar-walk.automaton.roster."
CASES = (
    ("spectral", "Nerathis/DrownedVestibule/L_DrownedVestibule", "nerathis.vestibule.portico.marauder.roster.wailinghorror",
     "NS_Projectile_Ghostly01", "NS_Hit_Ghostly01", ("_energy_morph_sweep_", "_teleport_", "_explode_")),
    ("fire", SANCTUM, SANCTUM_ROSTER + "candlewight", "NS_Projectile_Fireball01", "NS_Hit_Fireball01",
     ("_sparkling_", "_fire_ball_", "_short_steam_")),
    ("stone", SANCTUM, SANCTUM_ROSTER + "cryptarchivist", "NS_Projectile_Rock_V2", "NS_Hit_Rock_V2",
     ("_moveable_stone_pile_", "_heavy_swing_", "_tile_")),
    ("frost", "Frostheim/SnowlinePass/L_SnowlinePass", "frostheim.snowline-pass.switchback.troll.roster.azuredeathlord",
     "NS_Projectile_Shard_V1", "NS_Hit_Shard_V1", ("_crack_", "_quick_dash_", "_cube_")),
    ("glass", SANCTUM, SANCTUM_ROSTER + "glasssaint", "NS_Projectile_Shard_V2", "NS_Hit_Shard_V2",
     ("_energy_rise_", "_sharp_spike_", "_break_")),
    ("lightning", SANCTUM, SANCTUM_ROSTER + "mothoracle", "NS_Projectile_Lightning01", "NS_Hit_Lightning01",
     ("_energy_rise_", "_shock_", "_thunder_short_")),
)
PHASE = unreal.ABPartyBattlePhase
ACTION = unreal.ABPartyBattleCommand
LOG = Path(os.environ["AB_CUE_PIE_LOG"])
PREVIEWS = os.environ.get("AB_CUE_PREVIEWS")


def take_guard_round(battle, number):
    for member in range(5):
        require(battle.get_phase() == PHASE.PARTY_TURN and battle.get_round() == number
                and battle.get_acting_member() == member, f"Could not guard with warrior {member} in round {number}")
        battle.move_selection(1)
        require(battle.get_selected_command() == ACTION.GUARD, "The Guard command was missing")
        battle.confirm_selection()
    require(battle.get_phase() == PHASE.ENEMY_TURN, "The enemy did not get its turn")


def active_projectile(name):
    for part in unreal.ObjectIterator(unreal.NiagaraComponent):
        if unreal.SystemLibrary.is_valid(part) and part.is_active() and "UEDPIE_" in part.get_path_name():
            system = part.get_asset()
            if system and system.get_name() == name:
                return part
    return None


def sounds_from(offset):
    with LOG.open("rb") as data:
        data.seek(offset)
        return data.read().decode("utf-8", errors="replace")


def play_spell(world, pc, entry, school, projectile, impact, cues):
    foe, = [actor for actor in actors(world, "ABPartyBattleEncounter")
            if str(actor.get_editor_property("encounter_id")) == entry]
    require(foe.get_editor_property("enemy_spell") == getattr(unreal.ABEnemySpell, school.upper()),
            f"{entry} is not authored as a {school} encounter")
    battle = pc.get_party_battle()
    require(battle.start_encounter(foe) and battle.get_visible_party_count() == 5, f"Could not start {entry} with five warriors")
    if PREVIEWS and school in ("glass", "lightning"):
        path = Path(PREVIEWS) / f"{school}-opening.png"
        command(world, pc, f'HighResShot 1280x720 filename="{path.as_posix()}"')
        yield from wait_until(path.is_file, 15, f"Could not write {path.name}")
    take_guard_round(battle, 1)
    offset = LOG.stat().st_size
    battle.confirm_selection()
    yield from wait_until(lambda: battle.get_phase() == PHASE.PARTY_TURN and battle.get_round() == 2,
                          75, f"{entry} did not reach round two")
    if school == "spectral":
        require("Effect Creature/" in sounds_from(offset) and "_scream_and_attack_" in sounds_from(offset),
                "The wailing horror did not voice its melee attack")
    take_guard_round(battle, 2)
    offset = LOG.stat().st_size
    battle.confirm_selection()
    flight = yield from wait_until(lambda: active_projectile(projectile), 45, f"Did not see {school} in flight")
    origin = flight.get_world_location()
    yield from wait_until(lambda: unreal.SystemLibrary.is_valid(flight) and (flight.get_world_location() - origin).length() > 120,
                          6, f"{school} projectile did not fly toward its target")
    if PREVIEWS and school in ("glass", "lightning"):
        yield from wait_until(lambda: active_projectile(impact), 8, f"Could not see {school} impact for capture")
        path = Path(PREVIEWS) / f"{school}-impact.png"
        command(world, pc, f'HighResShot 1280x720 filename="{path.as_posix()}"')
        yield from wait_until(path.is_file, 15, f"Could not write {path.name}")
    yield from wait_until(lambda: battle.get_phase() == PHASE.PARTY_TURN and battle.get_round() == 3,
                          45, f"{entry} did not finish its cast")
    yield from wait(world, .16)
    report = sounds_from(offset)
    require(f"Spawn {projectile} flight=1" in report and report.count(f"Spawn {impact} flight=0") == 5,
            f"{school} did not produce one projectile and five visual impacts")
    for cue in cues:
        matches = re.findall(rf"Effect [^\n]*{re.escape(cue)}[^\n]*", report)
        require(len(matches) == 1, f"Expected one {school} sound for {cue}, found {len(matches)}")
    require(not active_projectile(projectile), f"The {school} projectile remained after impact")
    unreal.log(f"AB_ELEMENTAL_CUE_PIE_OK {school} one flight, five impacts, three sound cues")


def verify(cases):
    for index, (school, location, entry, projectile, impact, sounds) in enumerate(cases):
        previous = WORLDS.get_game_world() if index else None
        if index:
            command(previous, unreal.GameplayStatics.get_player_controller(previous, 0), f"open {WORLD}{location}")
        world, pc, _ = yield from wait_until(
            lambda: get_player(location.rsplit("/", 1)[-1]) if WORLDS.get_game_world() != previous else None,
            100, f"The {school} encounter's level did not load")
        yield from play_spell(world, pc, entry, school, projectile, impact, sounds)


def tick(_):
    if task.gi_running:
        return
    try:
        next(task)
        return
    except StopIteration:
        unreal.log(f"AB_ELEMENTAL_CUES_PIE_OK {len(cases)} schools")
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


cases = CASES
require(LEVELS.load_level(WORLD + cases[0][1]), "Could not open the elemental cue test map")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
task = verify(cases)
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
