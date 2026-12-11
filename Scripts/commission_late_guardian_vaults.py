"""Build three optional guardian chambers along the late campaign route."""

from dataclasses import dataclass
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_campaign_finale as finale
import commission_frostheim as frost
import commission_ironreach_industry as industry
import commission_nerathis_ruins as ruins
import commission_tidebreak as coast
from commission_guardian_vaults import Guardian, lamp, relic, stage_guardian
from regional_trailheads import ACTORS, CAPSULE_OFFSET, LEVELS, wait_for_navigation, world_for


BLOODFROST = Guardian(
    frost.VAULT, "frostheim.glacier-vault.bloodfrost-revenant", "BloodfrostRevenant",
    "Bloodfrost Revenant", "Frostbound_Leg_Armor", frost.VAULT_HOLD_START,
    (-1360, -300, 0), (-1360, -1310, 0), (-1310, -1710, 0),
    280, 334, 17, 235, unreal.ABEnemySpell.FROST, "Rimebrand cut", "Bloodfrost chain", "Regroup in the lower gallery",
)
VAELITH = Guardian(
    finale.SKYREACH, "skyreach.cloudhaven.vaelith", "Vaelith", "Vaelith, Celestial Sentinel",
    "Celestial_Cleaver", (-3080, 0, 0), (-1110, 1750, 208), (-1110, 2650, 208), (-1350, 2980, 208),
    302, 362, 18, 246, unreal.ABEnemySpell.LIGHTNING, "Twin starlight blades", "Stormglass discharge",
    "Regroup on the Watch Balcony",
)
INFERNAL = Guardian(
    finale.ASHLANDS, "ashlands.eclipse-crucible.infernal-dragon-demon", "InfernalDragonDemon",
    "Infernal Dragon Demon", "MoltenFaceHammer", (-3580, 0, 0), (-3550, -355, 0), (-3550, -1350, 0),
    (-3490, -1800, 0), 345, 410, 20, 268, unreal.ABEnemySpell.FIRE, "Ashwing blades", "Crucible flame",
    "Regroup at the Ash Pass shelter",
)


@dataclass(frozen=True)
class Site:
    guardian: Guardian
    title: str
    bridge_end: tuple
    center: tuple
    size: tuple
    nav_center: tuple
    nav_size: tuple
    color: tuple
    eye_offset: tuple | None = None
    melee_target: str | None = None
    sign_yaw: float | None = None


SITES = (
    Site(BLOODFROST, "Rime Reliquary", (-1360, -1100, 0), (-1290, -1680, 0), (2520, 1330),
         (0, -480, 210), (7630, 4310, 1520), (148, 196, 255)),
    Site(VAELITH, "Starwatch Terrace", (-1110, 2450, 208), (-1270, 3000, 208), (2600, 1320),
         (-100, 1300, 145), (7970, 4910, 1400), (175, 197, 247)),
    Site(INFERNAL, "Cinder Foundry", (-3550, -1160, 0), (-3430, -1770, 0), (2780, 1360),
         (45, -565, 135), (10010, 4480, 1400), (255, 147, 80)),
)
RIME_CRYSTALS = ((-2300, -1250), (-1940, -1260), (-690, -1260), (-260, -1310))


def ensure_wing_mask():
    """Restore the Fab cutout on installs imported before the source mask was carried through."""
    path = "/Game/Aetherbound/Characters/Enemies/InfernalDragonDemon"
    library = unreal.EditorAssetLibrary
    editor = unreal.MaterialEditingLibrary
    material = library.load_asset(f"{path}/InfernalDragonDemon_Wing")
    texture = library.load_asset(f"{path}/WingBaseColor")
    if not material or not texture:
        raise RuntimeError("Infernal Dragon Demon requires its native wing material and RGBA texture")
    mask = unreal.MaterialProperty.MP_OPACITY_MASK
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("opacity_mask_clip_value", .45)
    material.set_editor_property("two_sided", True)
    if not editor.get_material_property_input_node(material, mask):
        sample = editor.create_material_expression(material, unreal.MaterialExpressionTextureSample, -400, 240)
        sample.set_editor_property("texture", texture)
        if not editor.connect_material_property(sample, "A", mask):
            raise RuntimeError("Could not connect the dragon wing's alpha cutout")
    if texture.get_editor_property("compression_no_alpha"):
        texture.set_editor_property("compression_no_alpha", False)
        if not library.save_loaded_asset(texture):
            raise RuntimeError("Could not save the dragon wing's alpha texture")
    editor.recompile_material(material)
    if not library.save_loaded_asset(material):
        raise RuntimeError("Could not save the dragon wing cutout")


def groundwork(site, floor, trim, pillar):
    title, guardian = site.title, site.guardian
    finale.bridge(f"{title} approach", guardian.junction, site.bridge_end, 508, floor, trim)
    finale.deck(title, site.center, site.size, floor)
    x, y, z = site.center
    width, depth = site.size
    east, west = x + width / 2 - 22, x - width / 2 + 22
    for location, edge in (("west", west), ("east", east)):
        industry.box(f"{title} {location} parapet", (edge, y, z + 53), (40, depth - 35, 106), trim)
    # The approach meets the front edge. Keep its central opening clear and preserve the camera sightline.
    approach_x, approach_y, _ = site.bridge_end
    near_y = y + (depth / 2 - 8) * (1 if approach_y > y else -1)
    far_y = 2 * y - near_y
    industry.box(f"{title} far parapet", (x, far_y, z + 51), (width - 44, 42, 102), trim)
    for label, left, right in (("west", west + 20, approach_x - 252), ("east", approach_x + 252, east - 20)):
        industry.box(f"{title} entrance {label} parapet", ((left + right) / 2, near_y, z + 46),
                     (right - left, 42, 92), trim)
    for side in (-1, 1):
        industry.prop(f"{title} door jamb {side}", pillar, (approach_x + side * 217, near_y, z),
                      (109, 108, 353))
    industry.box(f"{title} stone lintel", (approach_x, near_y, z + 357), (563, 102, 55), trim)
    yaw = -90 if near_y < y else 90
    industry.lettering(f"{title} sign", title, (approach_x, near_y - (60 if near_y < y else -60), z + 367), yaw, 22)
    lamp(f"{title} threshold lamp", (approach_x, near_y, z + 252), 24, 660, (239, 207, 164))
    lamp(f"{title} duel key", (x + 135, y - 380, z + 440), 84, 1550, (255, 226, 193))
    lamp(f"{title} regional fill", (x + 175, y + 390, z + 416), 90, 1500, site.color)
    industry.camera("Guardians", title, (x, y, z + 145), (width / 2 + 25, depth / 2 + 50, 580), 40, 89, -39, 1370)


def bloodfrost(site):
    trim = ruins.trim()
    groundwork(site, industry.asset(frost.FLOOR), trim, f"{frost.DRAGON_CAVE}/SM_StoneworksPillar02")
    for index, (x, y) in enumerate(RIME_CRYSTALS, 1):
        industry.prop(f"Rime Reliquary crystal lamination {index}", frost.CRYSTAL, (x, y, -31),
                      (113, 144, 208 + index * 29), index * 30)
    # A sealed equipment rack on the walking side leaves the return bridge unobstructed.
    industry.prop("Rime Reliquary old sarcophagus", f"{frost.DRAGON_CAVE}/SM_CoffinStone01",
                  (-2270, -1324, 0), (167, 94, 208), 90)
    industry.box("Rime Reliquary armor pedestal", (-488, -2005, 43), (170, 119, 86), trim)
    lamp("Rime Reliquary reflected armor lamp", (-465, -1979, 256), 29, 380, (158, 210, 255))
    return relic("Frostbound armor on the reliquary pedestal", BLOODFROST, (-488, -2005, 86), (88, 41, 101))


def vaelith(site):
    rail = ruins.trim()
    groundwork(site, ruins.stone(), rail, f"{finale.DRAGON}/SM_StoneworksPillar01")
    x, y, z = site.center
    industry.prop("Starwatch Terrace floating foundation", f"{finale.DRAGON}/SM_LargeRock02",
                  (x, y, z - 770), (2470, 1160, 740))
    for index, (x, y) in enumerate(((-2220, 3367), (-2220, 2790), (-410, 3420), (-310, 2830)), 1):
        industry.prop(f"Starwatch Terrace instrument pier {index}", f"{finale.SKY_CITY}/Modules/SM_module_{10 + index:02}",
                      (x, y, z), (158, 134, 390 + index * 15))
    industry.box("Starwatch Terrace observation bench", (-2240, 3090, z + 49), (157, 318, 98), rail)
    finale.discovery_pedestal("Starwatch sky marker", finale.CRYSTAL, (-2120, 3350, z), rail, 96)
    industry.box("Starwatch Terrace sword altar", (-500, 3197, z + 39), (212, 112, 78), rail)
    lamp("Starwatch altar lamp", (-500, 3197, z + 266), 36, 427, (202, 221, 255))
    return relic("Celestial Cleaver on the starwatch altar", VAELITH, (-500, 3197, z + 78), (189, 45, 31))


def infernal(site):
    basalt = industry.asset(f"{finale.DRAGON_MAT}/MI_InfernoRock01")
    bronze = industry.material("Bronze_01")
    groundwork(site, ruins.stone(), basalt, f"{finale.DRAGON}/SM_StoneworksPillar03")
    for index, (x, y) in enumerate(((-4690, -1820), (-4450, -2275), (-2680, -2325), (-2240, -1640)), 1):
        industry.prop(f"Cinder Foundry cooling basalt {index}", f"{finale.DRAGON}/SM_InfernoRock0{index}",
                      (x, y, -279), (415, 306, 506 + index * 58), 90 * index)
    for index, x in enumerate((-4480, -2590), 1):
        industry.prop(f"Cinder Foundry quench brazier {index}", f"{finale.DRAGON}/SM_StoneworksLantern01",
                      (x, -1450, 0), (92, 82, 173))
        lamp(f"Cinder Foundry ember spill {index}", (x, -1450, 225), 62, 620, (255, 144, 51))
    industry.box("Cinder Foundry hammer anvil base", (-2500, -2020, 49), (192, 126, 98), basalt)
    industry.box("Cinder Foundry hammer anvil face", (-2500, -2020, 103), (197, 134, 10), bronze)
    lamp("Cinder Foundry hammer reflection", (-2500, -2020, 278), 36, 420, (255, 176, 96))
    return relic("Molten-face hammer on the foundry anvil", INFERNAL, (-2500, -2020, 108), (144, 64, 43))


def fit_battle(site, encounter):
    guardian = site.guardian
    nav = unreal.WBLevelTools
    stage = coast.vec(guardian.stage)
    mark = stage + unreal.Vector(247, 73, 0)
    visual = encounter.get_editor_property("enemy_visual")
    visual.set_actor_scale3d(unreal.Vector(1, 1, 1))
    visual.set_actor_location(mark, False, True)
    skin = visual.get_component_by_class(unreal.SkeletalMeshComponent)
    idle = encounter.get_editor_property("enemy_idle")
    if site.melee_target:
        if skin.get_bone_index(site.melee_target) < 0:
            raise RuntimeError(f"Missing melee target {site.melee_target} on {guardian.name}")
        encounter.set_editor_property("enemy_melee_target", site.melee_target)
    elif guardian in (VAELITH, INFERNAL):
        # The wings and baked-in weapons skew mesh bounds away from the reachable body.
        target, = [skin.get_bone_name(index) for index in range(skin.get_num_bones())
                   if "pelvis" in str(skin.get_bone_name(index)).casefold()]
        encounter.set_editor_property("enemy_melee_target", target)
    measurements = nav.measure_skeletal_pose(skin, idle, 0.0)
    if measurements is None:
        raise RuntimeError(f"Could not measure {guardian.name}'s idle pose")
    bottom, top = measurements
    height = top.z - bottom.z
    if not guardian.height * .7 <= height <= guardian.height * 1.35:
        raise RuntimeError(f"{guardian.name}'s animated height is {height:.1f} cm at unit scale, expected {guardian.height}")
    scale = guardian.height / height
    position = mark + unreal.Vector(0, 0, (mark.z - bottom.z) * scale)
    visual.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    visual.set_actor_location(position, False, True)
    origin = encounter.get_actor_location()
    clearance = 240 if guardian == INFERNAL else 0
    party_offsets = [(dx - clearance, dy) for dx, dy in ((-728, -222), (-709, 222), (-543, 282), (-487, -214), (-455, 42))]
    if not encounter.configure_party_stage([stage + unreal.Vector(dx, dy, 0) - origin for dx, dy in party_offsets],
                                           mark - origin):
        raise RuntimeError(f"Could not place the five warriors for {guardian.name}")
    # Check the closest actual skinned edge as well as the actor's staging bounds.
    bottom, top = nav.measure_skeletal_pose(skin, idle, 0.0)
    gap = min(bottom.x - (stage.x + dx + 46) for dx, _ in party_offsets)
    if gap < 125:
        raise RuntimeError(f"{guardian.name} opens too close to the frontline, skinned edge gap {gap:.1f} cm")
    if abs(bottom.z - mark.z) > 3:
        raise RuntimeError(f"{guardian.name} did not settle onto the battle floor at {mark.z}")
    camera = encounter.get_editor_property("battle_camera")
    if site.eye_offset:
        eye = stage + coast.vec(site.eye_offset)
    elif guardian == INFERNAL:
        eye = stage + unreal.Vector(-190, -1950, 1210)
    elif guardian == VAELITH:
        # The terrace arch is on the camera side. Look across its west edge during the fight.
        eye = stage + unreal.Vector(-930, -1770, 1110)
    else:
        eye = stage + unreal.Vector(-320, -1720, 1000)
    aim = stage + unreal.Vector(-156, 65, 55)
    camera.set_world_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, aim), False, True)
    camera.set_field_of_view(55)
    actors = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    yaw = site.sign_yaw if site.sign_yaw is not None else (-90 if site.bridge_end[1] < site.center[1] else 90)
    actors[f"{site.title} sign"].set_actor_rotation(unreal.Rotator(yaw=yaw), True)
    if guardian == BLOODFROST:
        # Preserve existing placements across recommissions without putting crystals between the camera and party.
        for index, (x, y) in enumerate(RIME_CRYSTALS, 1):
            crystal = actors[f"Rime Reliquary crystal lamination {index}"]
            location = crystal.get_actor_location()
            if location.y < -1700:
                old_x, old_y = ((-2220, -2142), (-2060, -2020), (-1515, -2180), (-290, -2040))[index - 1]
                location.x += x - old_x
                location.y += y - old_y
                crystal.set_actor_location(location, False, True)
    elif guardian == VAELITH:
        # The cleaver's imported material is authored for the standard static mesh path.
        reward = encounter.get_editor_property("completion_gate")
        reward.get_component_by_class(unreal.StaticMeshComponent).set_editor_property("disallow_nanite", True)
    at = stage + unreal.Vector(-650 - clearance, -570, 420)
    lamp(f"{site.title} party fill", (at.x, at.y, at.z), 63, 1060, (228, 239, 255))
    encounter.set_editor_property("enemy_voice", unreal.ABEnemyVoice.DRACONIC if guardian == INFERNAL
                                  else unreal.ABEnemyVoice.RESTLESS)
    unreal.log(f"AB_LATE_GUARDIAN_STAGE {guardian.key} pose_cm={top-bottom} gap_cm={gap:.1f} reward={guardian.reward}")


def commission_sites(entries, *, refresh=False):
    nav = unreal.WBLevelTools
    selected = os.environ.get("AB_LATE_GUARDIAN_SELECTION")
    for site, build in entries:
        guardian = site.guardian
        if selected and selected != guardian.rig:
            continue
        if guardian == INFERNAL:
            ensure_wing_mask()
        world = world_for(guardian.map)
        yield
        encounter = next((a for a in ACTORS.get_all_level_actors() if isinstance(a, unreal.ABPartyBattleEncounter)
                          and str(a.get_editor_property("encounter_id")) == guardian.key), None)
        if refresh or not encounter:
            encounter = stage_guardian(guardian, build(site))
        fit_battle(site, encounter)
        volume, = [a for a in ACTORS.get_all_level_actors() if isinstance(a, unreal.NavMeshBoundsVolume)]
        volume.set_actor_location(coast.vec(site.nav_center), False, True)
        if not nav.configure_navigation_volume(volume, coast.vec(site.nav_size)):
            raise RuntimeError(f"Could not extend Recast to {site.title}")
        yield from wait_for_navigation(world)
        tiles, projected = nav.build_navigation_for_start(volume, coast.vec(guardian.return_point) + CAPSULE_OFFSET)
        if not tiles or not projected:
            raise RuntimeError(f"Could not rebuild {guardian.map} near its Player Start")
        yield from wait_for_navigation(world)
        for first, second in ((guardian.return_point, guardian.challenge), (guardian.challenge, guardian.junction)):
            lengths = coast.route_length(world, first, second), coast.route_length(world, second, first)
            unreal.log(f"AB_LATE_GUARDIAN_PATH {guardian.key} {first} -> {second} roundtrip_m={lengths}")
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {site.title}")


def commission():
    yield from commission_sites(zip(SITES, (bloodfrost, vaelith, infernal), strict=True))
    unreal.log("AB_LATE_GUARDIAN_VAULTS_AUTHORED")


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
