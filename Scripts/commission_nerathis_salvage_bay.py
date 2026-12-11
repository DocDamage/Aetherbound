"""Stage a drowned random foe and the salvage guardian off the counterweight gallery."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_ironreach_industry as industry
import commission_nerathis_ruins as ruins
import commission_regional_encounters as roster
import commission_tidebreak as coast
from author_native_enemy_takes import SALVAGE_FOLDER, SALVAGE_ROOT
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for


ZOMBIE_ID = "nerathis.vestibule.portico.marauder.roster.zombiemutant"
BOSS_ID = "nerathis.vestibule.salvage-guardian"
REWARD = "gear.trident_of_power"
JUNCTION = (1760, 112, -125)
ENTRY = (1760, -659, -125)
CHALLENGE = (1750, -906, -125)
STAGE = (1775, -1360, -125)


def salvage_stage():
    floor = ruins.stone()
    trim = ruins.trim()
    coast.link("Salvage Bay maintenance span", JUNCTION, ENTRY, 352, floor)
    coast.deck("Salvage Bay inspection landing", (1760, -824, -125), (975, 440), floor, guard=False)
    coast.deck("Salvage Bay work dock", (1775, -1382, -125), (1530, 795), floor, guard=False)
    industry.lettering("Salvage Bay directional brassplate", "Salvage bay", (1725, -33, 43), -90, 19)
    industry.box("Salvage Bay aft bulwark", (1775, -1771, -48), (1530, 37, 151), trim)
    for side in (-1, 1):
        x = 1775 + side * 743
        industry.box(f"Salvage Bay side curb {side}", (x, -1370, -83), (31, 790, 84), trim)
        industry.prop(f"Salvage Bay reinforced post {side}", f"{ruins.ATLANTIS}/SM_Column_01",
                      (x + side * 18, -934, -122), (104, 117, 320))
        industry.prop(f"Salvage Bay outer coral {side}", f"{ruins.WRECK}/Corals/SM_coral_0{2 if side < 0 else 5}",
                      (x + side * 125, -1469, -203), (233, 184, 177), yaw=90)
    industry.box("Salvage crate plinth", (2208, -1705, -84), (160, 89, 80), trim)
    industry.prop("Salvage crate", f"{coast.DOCKS}/Static_Meshes/Props/Crates/SM_Crate_B_01",
                  (2208, -1705, -44), (98, 76, 76))
    trident = "/Game/Aetherbound/Marketplace/Equipment/Trident_Of_Power/SM_Trident_Of_Power"
    industry.prop("Salvaged Trident of Power", trident, (2165, -1699, 32), (174, 38, 31))
    industry.light("Salvage Bay cache lamp", (2166, -1673, 256), 20, 365)
    key = industry.light("Salvage Bay refracted water", (1785, -1180, 238), 33, 720)
    component = key.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("light_color", unreal.Color(r=131, g=204, b=230, a=255))
    caustics = ASSETS.load_asset(f"{SALVAGE_ROOT}/VFX/Caustic/MI_Causitc_LF")
    if not caustics:
        raise RuntimeError("Missing the RSG underwater caustic material")
    component.set_editor_property("light_function_material", caustics)
    component.set_editor_property("light_function_scale", unreal.Vector(2.0, 2.0, 1.0))
    industry.light("Salvage Bay player fill", (1480, -1400, 283), 28, 716)
    industry.camera("Drowned Vestibule", "Salvage Bay", (1760, -1140, 97), (818, 730, 470),
                    9, 71, -44, 1080)


def guardian():
    encounter = place(unreal.ABPartyBattleEncounter, "Salvage Guardian Challenge", coast.vec(CHALLENGE) + CAPSULE_OFFSET,
                      unreal.Rotator())
    encounter.get_editor_property("bounds").set_box_extent(unreal.Vector(123, 103, 109))
    for key, value in {
        "encounter_id": BOSS_ID, "enemy_name": unreal.Text("Salvage Guardian"),
        "enemy_health": 238, "enemy_power": 14, "gold_reward": 126, "experience_reward": 365,
        "gear_reward": REWARD, "use_battle_camera": True, "enable_techniques": True, "use_surge_cycle": True,
        "enemy_authored_strike_reach": 116.0, "enemy_spell": unreal.ABEnemySpell.LIGHTNING,
        "focused_attack_name": unreal.Text("Armored ram"), "party_attack_name": unreal.Text("Bilge discharge"),
        "defeat_exit_text": unreal.Text("Regroup at the counterweights"),
    }.items():
        encounter.set_editor_property(key, value)
    authored = {f"enemy_{role.lower()}": f"{SALVAGE_FOLDER}/A_SalvageMech_{role}"
                for role in ("Attack", "Hit", "Guard", "Cast")}
    clips = {"enemy_idle": f"{SALVAGE_ROOT}/Animations/Mech/A_FPS_Mech_Idle_01",
             "enemy_run": f"{SALVAGE_ROOT}/Animations/Mech/A_FPS_Mech_WalkForward_01", **authored}
    ruins.native_foe(encounter, "Salvage Guardian", STAGE, f"{SALVAGE_ROOT}/Models/Mech/SK_FPS_Mech", 275, 90, clips)
    marks = encounter.get_editor_property("party_marks")
    visual = encounter.get_editor_property("enemy_visual")
    facing = visual.get_actor_location() - encounter.get_actor_location()
    facing.z = STAGE[2] - encounter.get_actor_location().z
    if not encounter.configure_party_stage([mark - unreal.Vector(142, 0, 0) for mark in marks], facing):
        raise RuntimeError("Could not give the salvage guardian and party separate battle ranks")
    spacing = roster.spacing(encounter)
    if spacing["edge_gap_cm"] < 100:
        raise RuntimeError(f"Insufficient separation for the salvage guard: {spacing}")
    treasure = next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == "Salvaged Trident of Power")
    encounter.set_editor_property("completion_gate", treasure)
    ruins.discovery("Inspect the emptied salvage cradle", "nerathis.salvage-bay.recovered-trident", (2210, -1587, -125),
                    "Read the recovery tag",
                    "The recovered trident", "Nerathis Salvage Bay",
                    "The keeper marked the old trident as safe to recover once the guardian fell silent.",
                    cleared=BOSS_ID, single_use=True)
    unreal.log(f"AB_SALVAGE_BOSS_SPACING {spacing} reward={REWARD}")
    return encounter


def frame_guardian(encounter):
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() == "Salvage Bay stamped hoist label":
            ACTORS.destroy_actor(actor)
    eye = coast.vec(STAGE) + unreal.Vector(-85, -1160, 710)
    focus = coast.vec(STAGE) + unreal.Vector(-126, 60, 100)
    component = encounter.get_editor_property("battle_camera")
    component.set_world_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, focus), False, True)
    component.set_field_of_view(56.0)


def commission():
    os.environ["AB_REGIONAL_ENCOUNTERS_ONLY"] = "ZombieMutant"
    yield from roster.commission()
    world = world_for(ruins.VESTIBULE)
    boss = next((actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.ABPartyBattleEncounter)
                 and str(actor.get_editor_property("encounter_id")) == BOSS_ID), None)
    if not boss:
        salvage_stage()
        boss = guardian()
    frame_guardian(boss)
    nav = unreal.WBLevelTools
    volume = next(actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.NavMeshBoundsVolume))
    yield from wait_for_navigation(world)
    tiles, projected = nav.build_navigation_for_start(volume, coast.vec(ruins.VESTIBULE_START) + CAPSULE_OFFSET)
    if not tiles or not projected:
        raise RuntimeError("Recast did not cover the Vestibule arrival")
    yield from wait_for_navigation(world)
    for start, target in ((ruins.VESTIBULE_START, CHALLENGE), (CHALLENGE, JUNCTION), (JUNCTION, ruins.SANCTUM_GATE)):
        outward = coast.route_length(world, start, target)
        returning = coast.route_length(world, target, start)
        unreal.log(f"AB_SALVAGE_BAY_NAV {start} to {target}: {outward:.2f}/{returning:.2f} m")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the Vestibule and salvage bay")
    unreal.log("AB_SALVAGE_BAY_AUTHOR_OK Zombie Mutant and Salvage Guardian")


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
    unreal.SystemLibrary.quit_editor()


if __name__ == "__main__":
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    operation = commission()
    handle = unreal.register_slate_post_tick_callback(tick)
