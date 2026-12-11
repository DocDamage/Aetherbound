"""Play the winter stores quest and verify the Ridgehold outfitters' rank gate."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, actors, get_player, require, tap, wait_until
import regional_sidequests_pie as qa
import commission_frostheim as frost

SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
TARGET = "frostheim.glacier-mail"


def purchase(player, rank, expected_cost):
    world, pc, pawn = player
    shop, = actors(world, "ABPartyShop")
    yield from qa.approach(player, shop.get_actor_location(), lambda: shop in pawn.get_overlapping_actors())
    yield from tap(world, pc, "E")
    require(pc.is_equipment_open(), "Shop menu did not open")
    require(pc.get_party_rank() == rank, "Party rank disagrees with expected progression")
    before = pc.get_party_gold()
    for key in ("Down", "Down", "Enter"):
        yield from tap(world, pc, key)
    require(pc.get_party_gold() == before - expected_cost, "Purchase charged the wrong amount")
    equipped = str(pc.get_equipped_gear("DragonMaster", False))
    require((equipped == TARGET) == bool(expected_cost), "Equipment state disagrees with purchase result")
    yield from tap(world, pc, "Escape")


def play():
    player = yield from wait_until(lambda: get_player("L_Ridgehold"), 130, "Ridgehold PIE did not load")
    yield from purchase(player, 1, 0)
    yield from qa.conversation(player, frost.CACHE_QUEST)
    player = yield from qa.move(player, "ridgehold.to-snowline", frost.PASS, "Snowline.FromRidgehold")
    yield from qa.read(player, frost.CACHE)
    world, pc, pawn = player
    for i in range(6):
        if pc.get_party_rank() >= 2:
            break
        x, y, z = (-2240, 5, 110) if i % 2 == 0 else (-963, 272, 167)
        yield from qa.approach(player, unreal.Vector(x, y, z), lambda: abs(pawn.get_actor_location().x - x) < 74)
    rank = pc.get_party_rank()
    require(pc.get_party_experience() >= 160 and rank >= 2,
            "Snowline ambushes did not advance the party to rank 2")
    player = yield from qa.move(player, "snowline.to-ridgehold", frost.HOLD, "Ridgehold.FromSnowline")
    yield from qa.conversation(player, frost.CACHE_REWARD, gold=75)
    world, pc, _ = player
    yield from tap(world, pc, "I")
    yield from tap(world, pc, "Enter")
    require(str(pc.get_equipped_gear("DragonMaster", False)) == "frostheim.snowline-cloak",
            "The Winter Stores reward is missing from shared equipment")
    yield from tap(world, pc, "Escape")
    rank = pc.get_party_rank()
    yield from purchase(player, rank, 85)
    player = yield from qa.move(player, "ridgehold.to-snowline", frost.PASS, "Snowline.FromRidgehold")
    pc = player[1]
    require(pc.get_party_rank() >= rank and str(pc.get_equipped_gear("DragonMaster", False)) == TARGET and
            pc.has_discovered(frost.CACHE_REWARD), "Travel lost rank, armor or Winter Stores progress")
    unreal.log(f"AB_FROSTHEIM_PROGRESSION_PIE_OK rank={pc.get_party_rank()} XP={pc.get_party_experience()}")


require(SLOT.startswith("AetherboundCampaignProgression_"), "Set an isolated progression save slot")
require(not unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The progression check needs a fresh save")
require(LEVELS.load_level(frost.HOLD), f"Could not load {frost.HOLD}")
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
