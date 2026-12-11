"""Build optional gear vaults in Crownfall, Ashara, and Verdanth."""

from dataclasses import dataclass
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_ashara as ashara
import commission_bellkeepers_undercroft as undercroft
import commission_crownfall_ruins as crownfall
import commission_ironreach_industry as industry
import commission_nerathis_ruins as ruins
import commission_tidebreak as coast
import commission_verdanth as verdanth
from commission_regional_encounters import spacing
from regional_trailheads import ACTORS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for
from verdanth_layout import TEMPLE


CISTERN = next(region for region in ashara.REGIONS if region.key == "sunken-cistern")
GEAR = "/Game/Aetherbound/Marketplace/Equipment"
FOES = "/Game/Aetherbound/Characters/Enemies"


@dataclass(frozen=True)
class Guardian:
    map: str
    key: str
    rig: str
    name: str
    reward_mesh: str
    return_point: tuple
    junction: tuple
    challenge: tuple
    stage: tuple
    height: int
    health: int
    power: int
    reach: float
    spell: unreal.ABEnemySpell
    strike: str
    cast: str
    defeat: str
    has_run: bool = False
    idle_floor: float | None = None

    @property
    def reward(self):
        return f"gear.{self.reward_mesh.lower()}"


REAPER = Guardian(
    undercroft.MAP, "undercroft.abyssal-reaper", "AbyssalReaper", "Abyssal Reaper", "ruin_psalm",
    undercroft.INNER_ARRIVAL, (590, 0, -108), (1330, 0, -108), (1940, 0, -108),
    295, 286, 15, 166, unreal.ABEnemySpell.SPECTRAL, "Reaping sweep", "Last toll", "Regroup at the bellkeeper's stairs",
)
AMMIT = Guardian(
    CISTERN.map, "ashara.sunken-cistern.ammit", "Ammit", "Ammit of the Bloodline", "EclipseShield",
    (-2330, 83, 0), (-1610, -76, 0), (-1900, -855, 0), (-1600, -1160, 0),
    268, 320, 16, 137, unreal.ABEnemySpell.STONE, "Judgment claw", "Weight of the scales", "Regroup on the sluice walk",
)
SPIDER = Guardian(
    TEMPLE.path, "verdanth.root-temple.demonic-spider", "DemonicSpider", "Demonic Spider", "Staff_Crystalline_Conduit_Staff",
    (-3871, 548, 45), (-120, 1550, 195), (952, 1540, 195), (1685, 1660, 195),
    235, 308, 17, 310, unreal.ABEnemySpell.SPECTRAL, "Pincer crosscut", "Brood hex", "Regroup at the Sunken Choir",
    has_run=True, idle_floor=-14.9,
)


def relic(label, guardian, at, size, yaw=0):
    stem = guardian.reward_mesh
    return industry.prop(label, f"{GEAR}/{stem}/SM_{stem}", at, size, yaw)


def lamp(label, at, intensity, radius, color):
    light = industry.light(label, at, intensity, radius)
    light.get_component_by_class(unreal.PointLightComponent).set_editor_property(
        "light_color", unreal.Color(r=color[0], g=color[1], b=color[2], a=255))


def bell_vault():
    floor = undercroft.paved_material("Slabs", 280)
    stone = undercroft.asset(f"{undercroft.CROWN}/MI_BrickStone")
    trim = undercroft.asset(f"{undercroft.CROWN}/MI_Stone3")
    z = undercroft.LOWER
    wall_label = f"{crownfall.PREFIX} Undercroft service passage end"
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() == wall_label:
            ACTORS.destroy_actor(actor)
    crownfall.slab("Bell Vault processional passage", 727, 1242, -224, 224, z, floor)
    crownfall.slab("Bell Vault chamber paving", 1208, 2810, -570, 570, z, floor)
    undercroft.arch("Bell Vault threshold", 780, 0, z, stone)
    for side in (-1, 1):
        industry.box(f"Bell Vault passage return {side}", (982, side * 220, z + 81), (438, 38, 162), stone)
        industry.box(f"Bell Vault chamber threshold support {side}", (1232, side * 379, z + 62), (50, 329, 124), trim)
        undercroft.arch(f"Bell Vault wall niche {side}", 1930 + side * 367, 539, z, stone, yaw=90)
    industry.box("Bell Vault rear wall", (2008, 559, z + 168), (1604, 52, 336), stone)
    industry.box("Bell Vault east wall", (2789, 0, z + 168), (50, 1117, 336), stone)
    industry.box("Bell Vault camera-side curb", (2008, -550, z + 37), (1604, 38, 74), trim)
    industry.box("Bell Vault sword bier", (2470, 436, z + 42), (205, 95, 84), trim)
    reward = relic("Ruin Psalm on the bellkeeper's bier", REAPER, (2470, 436, z + 85), (171, 35, 24))
    lamp("Bell Vault aisle lamps", (1163, 24, z + 223), 33, 675, (241, 181, 112))
    lamp("Bell Vault cold fill", (2090, 210, z + 348), 68, 1020, (152, 176, 234))
    lamp("Bell Vault front light", (2000, -395, z + 356), 52, 1060, (243, 193, 144))
    lamp("Bell Vault sword lamp", (2534, 398, z + 246), 22, 373, (243, 195, 134))
    crownfall.frame("Bell Vault", (1800, 0, 120), (1020, 575, 420), 90, distance=1190, pitch=-46, priority=18)
    return reward


def scale_vault():
    area = ashara.Area(CISTERN)
    area.floor("Judgment Weir branch bridge", (-1610, -510, 0), (348, 438), ashara.PAVING, 102)
    area.floor("Judgment Weir vault promenade", (-1610, -1156, 0), (1880, 921), ashara.STONE, 360)
    area.parapet("Judgment Weir distal rail", (-1610, -1600, 0), (1870, 34), high=80)
    for side in (-1, 1):
        area.parapet(f"Judgment Weir bridge rail {side}", (-1610 + side * 162, -510, 0), (28, 443), high=97)
        area.parapet(f"Judgment Weir outer curb {side}", (-1610 + side * 908, -1154, 0), (36, 895), high=83)
        area.parapet(f"Judgment Weir rear barrier {side}", (-1610 + side * 552, -709, 0), (738, 40), high=144)
        area.prop(f"Judgment Weir scale pillar {side}", f"{ashara.TEMPLE}/Pillar/SM_pillar_03",
                  (-1610 + side * 237, -730, 0), (97, 98, 352))
    area.prop("Judgment Weir bronze balancing wheel", f"{ashara.STATION_MESH}/Modular/SM_Large_Gear_01_A",
              (-1118, -761, 0), (201, 92, 249))
    area.block("Judgment Weir shield plinth", (-909, -844, 58), (143, 92, 116), ashara.BRASS)
    reward = relic("Eclipse Shield on the Judgment Weir plinth", AMMIT, (-909, -843, 116), (101, 33, 94))
    lamp("Judgment Weir entry light", (-1610, -632, 209), 24, 600, (236, 192, 130))
    lamp("Judgment Weir blue spill", (-1340, -1045, 371), 65, 1010, (152, 188, 224))
    lamp("Judgment Weir forward fill", (-1910, -1480, 338), 58, 880, (242, 191, 120))
    lamp("Judgment Weir shield lamp", (-973, -831, 265), 25, 391, (246, 206, 151))
    area.frame("Judgment Weir", (-1610, -1080, 120), (945, 620, 460), 18, 1180, 88, -48)
    return reward


def brood_vault():
    stone = undercroft.paved_material("Slabs", 280)
    rock = verdanth.asset(verdanth.ROCK)
    trim = verdanth.asset(verdanth.TRIM)
    roots = verdanth.JUNGLE
    z = SPIDER.stage[2]
    coast.deck("Brood Vault Choir branch", (530, 1540, z), (660, 358), stone, guard=False)
    coast.deck("Brood Vault foundation", (1720, 1650, z), (2000, 1078), stone, guard=False)
    for side in (-1, 1):
        industry.box(f"Brood Vault branch parapet {side}", (500, 1540 + side * 167, z + 49), (420, 35, 98), trim)
        industry.prop(f"Brood Vault threshold column {side}", verdanth.PILLAR, (760, 1540 + side * 218, z), (113, 107, 310))
    industry.box("Brood Vault threshold lintel", (760, 1540, z + 314), (130, 532, 67), trim)
    industry.lettering("Brood Vault broken lintel inscription", "Brood vault", (691, 1540, z + 312), 180, 21)
    industry.box("Brood Vault outer retaining wall", (1720, 2166, z + 163), (2000, 43, 326), rock)
    industry.box("Brood Vault far return wall", (2687, 1648, z + 115), (42, 1026, 230), rock)
    industry.box("Brood Vault camera-side parapet", (1720, 1125, z + 49), (2000, 43, 98), trim)
    for side_y, width, y in (("north", 400, 1960), ("south", 225, 1230)):
        industry.box(f"Brood Vault entrance wing {side_y}", (740, y, z + 65), (42, width, 130), trim)
    for index, x in enumerate((885, 1240, 1680, 2115, 2505), 1):
        industry.prop(f"Brood Vault foundation remnants {index}", f"{roots}/Meshes/Rocks/SM_rock_{index % 3 + 1:02}",
                      (x, 2260, z - 55), (482, 360, 464 + 35 * (index % 2)), yaw=90 * (index % 2))
        industry.prop(f"Brood Vault hanging growth {index}", f"{roots}/Meshes/Plants/SM_plant_{index + 9:02}",
                      (x + 34, 2115, z + 208), (179, 134, 131), yaw=90)
    for index, x in enumerate((1060, 2295), 1):
        industry.prop(f"Brood Vault cracked pilaster {index}", verdanth.PILLAR, (x, 2057, z), (150, 138, 315))
    industry.box("Brood Vault conduit altar footing", (2464, 1995, z + 40), (170, 189, 80), rock)
    industry.box("Brood Vault conduit altar cap", (2464, 1995, z + 88), (183, 201, 16), trim)
    reward = relic("Crystalline Conduit Staff on the Brood Vault altar", SPIDER, (2464, 1995, z + 96), (40, 36, 177))
    lamp("Brood Vault threshold lantern", (844, 1515, z + 240), 27, 540, (238, 187, 126))
    lamp("Brood Vault shade fill", (1790, 1880, z + 357), 53, 1018, (174, 213, 176))
    lamp("Brood Vault side lantern", (1590, 1225, z + 368), 51, 1060, (241, 202, 149))
    lamp("Brood Vault conduit reflections", (2465, 1946, z + 261), 29, 474, (153, 204, 242))
    industry.camera("Root Temple", "Brood Vault", (1630, 1655, z + 125), (920, 542, 455), 18, 90, -47, 1190)
    return reward


def stage_guardian(guardian, reward):
    encounter = place(unreal.ABPartyBattleEncounter, f"{guardian.name} Challenge",
                      coast.vec(guardian.challenge) + CAPSULE_OFFSET, unreal.Rotator())
    encounter.get_editor_property("bounds").set_box_extent(unreal.Vector(128, 112, 112))
    for key, value in {
        "encounter_id": guardian.key, "enemy_name": unreal.Text(guardian.name),
        "enemy_health": guardian.health, "enemy_power": guardian.power, "gold_reward": 162,
        "experience_reward": 440, "gear_reward": guardian.reward, "completion_gate": reward,
        "use_battle_camera": True, "enable_techniques": True, "use_surge_cycle": True,
        "enemy_spell": guardian.spell, "enemy_authored_strike_reach": float(guardian.reach),
        "focused_attack_name": unreal.Text(guardian.strike), "party_attack_name": unreal.Text(guardian.cast),
        "defeat_exit_text": unreal.Text(guardian.defeat),
    }.items():
        encounter.set_editor_property(key, value)
    root = f"{FOES}/{guardian.rig}"
    roles = ["Idle", "Attack", "Guard", "Hit", "Cast"]
    if guardian.has_run:
        roles.append("Run")
    clips = {f"enemy_{role.lower()}": f"{root}/A_{guardian.rig}_{role}" for role in roles}
    ruins.native_foe(encounter, guardian.name, guardian.stage, f"{root}/SK_{guardian.rig}", guardian.height, 90, clips)
    facing = coast.vec(guardian.stage) + unreal.Vector(247, 73, 0) - encounter.get_actor_location()
    if guardian.idle_floor is not None:
        # The imported rig's reference stance differs from the floor in its animated stance.
        visual = encounter.get_editor_property("enemy_visual")
        visual.set_actor_scale3d(unreal.Vector(1, 1, 1))
        visual.set_actor_location(encounter.get_actor_location() + facing - unreal.Vector(0, 0, guardian.idle_floor), False, True)
    if guardian != SPIDER:
        marks = encounter.get_editor_property("party_marks")
        if not encounter.configure_party_stage([mark - unreal.Vector(171, 0, 0) for mark in marks], facing):
            raise RuntimeError(f"Could not stage five warriors for {guardian.name}")
    return encounter


def stage_spider_party(encounter):
    """Keep the broad spider outside a shallow, horizontally staggered party line."""
    stage = coast.vec(SPIDER.stage) - encounter.get_actor_location()
    marks = [stage + unreal.Vector(x, y, 0) for x, y in
             ((-427, -208), (-403, 200), (-279, 140), (-338, -127), (-251, 2))]
    if not encounter.configure_party_stage(marks, stage + unreal.Vector(247, 73, 0)):
        raise RuntimeError("Could not stage five warriors for the Demonic Spider")


def frame_battle(guardian, encounter):
    eye = coast.vec(guardian.stage) + unreal.Vector(-340 if guardian == SPIDER else -126, -1205, 775)
    look = coast.vec(guardian.stage) + unreal.Vector(-98, 53, -20 if guardian == SPIDER else 22)
    camera = encounter.get_editor_property("battle_camera")
    camera.set_world_location_and_rotation(eye, unreal.MathLibrary.find_look_at_rotation(eye, look), False, True)
    camera.set_field_of_view(54)


def commission():
    nav = unreal.WBLevelTools
    selected = os.environ.get("AB_GUARDIAN_SELECTION", "")
    for guardian, build in ((REAPER, bell_vault), (AMMIT, scale_vault), (SPIDER, brood_vault)):
        if selected and guardian.rig != selected:
            continue
        world = world_for(guardian.map)
        yield
        encounter = next((actor for actor in ACTORS.get_all_level_actors()
                          if isinstance(actor, unreal.ABPartyBattleEncounter) and
                          str(actor.get_editor_property("encounter_id")) == guardian.key), None)
        reward = build() if not encounter or guardian == SPIDER else encounter.get_editor_property("completion_gate")
        if not encounter:
            encounter = stage_guardian(guardian, reward)
        if guardian == SPIDER:
            encounter.set_editor_property("completion_gate", reward)
            encounter.set_editor_property("enemy_authored_strike_reach", float(guardian.reach))
            stage_spider_party(encounter)
        frame_battle(guardian, encounter)
        gap = spacing(encounter)
        if gap["edge_gap_cm"] < 105:
            raise RuntimeError(f"{guardian.name} opens too close to the party: {gap}")
        unreal.log(f"AB_GUARDIAN_STAGE {guardian.key} {gap} reward={guardian.reward}")
        volume = next(actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.NavMeshBoundsVolume))
        if guardian == REAPER:
            volume.set_actor_location(unreal.Vector(365, 0, 140), False, True)
            if not nav.configure_navigation_volume(volume, unreal.Vector(5200, 1940, 920)):
                raise RuntimeError("Could not extend Undercroft navigation into the Bell Vault")
        yield from wait_for_navigation(world)
        tiles, projected = nav.build_navigation_for_start(volume, coast.vec(guardian.return_point) + CAPSULE_OFFSET)
        if not tiles or not projected:
            raise RuntimeError(f"{guardian.name} map arrival is outside Recast")
        yield from wait_for_navigation(world)
        for start, target in ((guardian.return_point, guardian.challenge), (guardian.challenge, guardian.junction)):
            lengths = coast.route_length(world, start, target), coast.route_length(world, target, start)
            unreal.log(f"AB_GUARDIAN_PATH {guardian.key} {start} -> {target} roundtrip_m={lengths}")
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {guardian.name}'s vault")
    unreal.log("AB_GUARDIAN_VAULTS_AUTHORED")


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
