"""Build the Frostheim ascent, Ridgehold, and the Glacier Vault."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_expedition_party as expedition
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_nerathis_ruins as ruins
import commission_tidebreak as coast
import commission_tidebreak_chapter as checkpoints
from regional_trailheads import ASSETS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for


ROOT = "/Game/Aetherbound/World/Frostheim"
PASS = f"{ROOT}/SnowlinePass/L_SnowlinePass"
HOLD = f"{ROOT}/Ridgehold/L_Ridgehold"
VAULT = f"{ROOT}/GlacierVault/L_GlacierVault"
SKYREACH = "/Game/Aetherbound/World/Skyreach/Cloudhaven/L_Cloudhaven"
PACKAGES = (PASS, HOLD, VAULT)

BRIEFING = "frostheim.ridgehold.keeper"
CACHE_QUEST = "frostheim.ridgehold.missing-winter-stores"
CACHE = "frostheim.snowline-pass.winter-stores"
CACHE_REWARD = "frostheim.ridgehold.winter-stores-returned"
WARDEN = "frostheim.glacier-vault.frostbound-dragon"
OATH = "frostheim.glacier-vault.first-oath"

DRAGON_CAVE = "/Game/DragonCave/Meshes"
VILLAGE = "/Game/Village/Environment/Asset"
PINE = f"{VILLAGE}/Foliage/Mesh/SM_PineTree_Spring_01a"
SNOW_SURFACE = "/Game/Village/Master_Material/MasterShader_Meshingun/Material/Temp_Material/MI_Pavement_01a_Snow"
FLOOR = "/Game/DragonCave/Materials/MI_StoneFloor02"
CRYSTAL = "/Game/Fantasy_Crystal_Cave/Meshes/Crystals/SM_crystal_01"

SOUTH_DOOR, SOUTH_START = (-3410, 0, 0), (-3070, 0, 0)
PASS_HOLD, PASS_HOLD_START = (3250, -455, 295), (2900, -455, 295)
HOLD_PASS, HOLD_PASS_START = (-2800, 0, 0), (-2460, 0, 0)
HOLD_VAULT, HOLD_VAULT_START = (2700, 110, 0), (2370, 110, 0)
VAULT_HOLD, VAULT_HOLD_START = (-2890, 0, 0), (-2510, 0, 0)
VAULT_SKY, VAULT_SKY_START = (3280, 80, 145), (2940, 80, 145)
FROSTHEIM_THRESHOLD, SANCTUM_ARRIVAL = (4070, -440, 0), (3700, -440, 0)
KEEPER_AT, QUARTERMASTER_AT, STORE_AT = (-585, 360, 0), (685, -360, 0), (900, 292, 0)
RIDGEHOLD_STOCK = [
    "ironreach.work-leather", "ironreach.rail-mail", "frostheim.glacier-mail",
    "ironreach.wayfarer-sword", "eldervale.crimson-sword", "frostheim.frozen-dragonblade",
    "ironreach.riveter-axe", "eldervale.stone-war-axe", "frostheim.ancient-battleaxe",
    "eldervale.watch-shield", "frostheim.oath-shield",
]
CACHE_AT = (-1200, 1570, 105)
SNOWLINE_ARENA = (485, -1420, 180)
SNOWLINE_ARENA_APPROACH = (465, 70, 180)
SNOWLINE_ROUTES = ((SOUTH_START, SOUTH_DOOR), (SOUTH_START, PASS_HOLD), (PASS_HOLD_START, CACHE_AT),
                   (SNOWLINE_ARENA_APPROACH, SNOWLINE_ARENA))
WARDEN_AT, OATH_AT = (420, 0, 35), (2310, 80, 145)


def deck(name, center, size, finish):
    coast.deck(name, center, size, finish, guard=False)


def light_cold(label, at, intensity, radius):
    actor = industry.light(label, at, intensity, radius)
    actor.get_component_by_class(unreal.PointLightComponent).set_editor_property("light_color", unreal.Color(151, 192, 255))


def cliff(label, at, size, number, yaw=0):
    industry.prop(label, f"{DRAGON_CAVE}/SM_LargeRock0{number}", at, size, yaw)


def arch(label, at, destination, *, reverse=False):
    x, y, z = at
    for side in (-1, 1):
        industry.prop(f"{label} Masonry {side}", f"{DRAGON_CAVE}/SM_CaveRock0{1 if side < 0 else 2}",
                      (x, y + side * 275, z - 60), (140, 145, 342))
        industry.prop(f"{label} Jamb {side}", f"{DRAGON_CAVE}/SM_StoneworksPillar02",
                      (x, y + side * 242, z), (112, 100, 305))
        industry.box(f"{label} Jamb Foot {side}", (x, y + side * 242, z + 19),
                     (109, 96, 38), ruins.trim(), visible=False)
    industry.prop(f"{label} Lintel", f"{DRAGON_CAVE}/SM_StoneworksFloor01",
                  (x, y, z + 305), (117, 565, 49), 90)
    industry.lettering(f"{label} Sign", destination, (x + (67 if reverse else -67), y, z + 336),
                       0 if reverse else 180, 26)


def exit_gate(label, identifier, name, package, tag, at, *, reverse=False, after=None, locked=None):
    arch(label, at, name, reverse=reverse)
    ruins.route_exit(label, identifier, name, package, tag, at, after=after, locked=locked)


def arrivals(name, point, tag, return_point, return_tag):
    ruins.arrival(f"{name} Default", "DefaultArrival", point)
    ruins.arrival(f"{name} Arrival from West", tag, point)
    ruins.arrival(f"{name} Arrival from East", return_tag, return_point, 180)


def dialogue(label, at, identifier, action, location, details, lines, *, required="None"):
    x, y, z = at
    marks = tuple((x + dx, y + dy, z) for dx, dy in ((-272, -90), (-205, 54), (-103, 15), (68, -95), (126, 14)))
    return story.dialogue(label, at, at, marks, (x + 150, y + 122, z), (x - 25, y - 674, z + 365),
                          (x - 30, y + 30, z + 105), 51, identifier, action,
                          story.entry(label, location, details), lines, required=required)


def sanctum_thawshaft():
    floor = ruins.stone()
    coast.link("Thawshaft Side Causeway", (3160, -180, 0), (3700, -440, 0), 390, floor)
    deck("Thawshaft Lower Landing", (3870, -440, 0), (900, 604), floor)
    ruins.columns("Lamp Recess", 3790, -440, 0)
    exit_gate("Thawshaft Vent", "sanctum.to-frostheim", "Snowline Pass", PASS, "Frostheim.FromNerathis",
              FROSTHEIM_THRESHOLD, after=ruins.LENS,
              locked="Examine the signal lens to find the release for the thawshaft vent.")
    ruins.arrival("Thawshaft Arrival from Frostheim", "LanternSanctum.FromFrostheim", SANCTUM_ARRIVAL, 180)
    industry.light("Thawshaft Cold Draft", (3976, -435, 270), 40, 570)
    return ((ruins.LENS_AT, FROSTHEIM_THRESHOLD), (SANCTUM_ARRIVAL, ruins.SANCTUM_RETURN))


def snowline_switchback_ramp(snow):
    # Join the west edge of the high shelf across its walkable width. A diagonal ramp
    # reached the centre of the shelf but left a step along the lower approach.
    return coast.ramp_with_landings("Carved Ascent 2", (-1500, 145, 18), (-1235, 145, 105), 600, snow)


def vault_oath_ramp(floor):
    return coast.ramp_with_landings("Oath Chamber Ramp", (1190, 80, 35), (1520, 80, 145), 680, floor)


def snowline_battle_arena(snow):
    checkpoints.arena("Snowline Switchback Fight", SNOWLINE_ARENA, SNOWLINE_ARENA_APPROACH, snow)
    cliff("Snowline Battle Ledge", (485, -1320, -570), (1390, 1250, 640), 4)


def snowline_pass():
    name = "Snowline Pass"
    snow = industry.asset(SNOW_SURFACE)
    industry.daylight(name)
    industry.camera("Frostheim", name, (0, 450, 160), (3900, 2180, 620), 30, 89, -34, 1080)
    trail = ((-3070, 0, 0), (-1910, 0, 18), (-780, 325, 105), (465, 420, 180),
             (1720, -270, 230), (2900, -455, 295))
    for i, point in enumerate(trail):
        deck(f"Snowline Shelf {i + 1}", point, (930, 945), snow)
        if i == 2:
            snowline_switchback_ramp(snow)
        elif i:
            coast.link(f"Carved Ascent {i}", trail[i - 1], point, 695, snow)
        x, y, z = point
        cliff(f"Snowline Mountain Shoulder {i}", (x + 240, y + 1090, z - 400),
              (1490, 1170, 720 + (i % 3) * 238), 1 + i % 7, 90 * (i % 4))
        cliff(f"Snowline Falloff {i}", (x - 90, y - 505, z - 702), (1470, 1150, 598), 1 + (i + 3) % 7)
        industry.prop(f"Snowline Pine {i}", PINE, (x - 150, y + 400, z - 16),
                      (300, 281, 493 + i * 37), 90 * (i % 4))
        industry.prop(f"Snowline Drift {i}", f"{VILLAGE}/Mesh/Prop_V01/SM_Snow_Pile_0{1 + i % 4}a",
                      (x + 207, y + 310, z - 11), (302, 223, 64), 90 * (i % 4))
    deck("Thawshaft Mouth Landing", (-3332, 0, 0), (560, 780), snow)
    deck("Ridgehold Outer Gate Landing", (3220, -455, 295), (620, 786), snow)
    stage = SNOWLINE_ARENA
    snowline_battle_arena(snow)
    group = "frostheim.snowline-pass.switchback"
    center, bounds = (-1600, 75, 105), (815, 405, 160)
    for suffix, model, height, display, attacks, health, power, gold in (
        ("troll", "RoadTroll", 240, "Rime troll", ("Icebound club", "Avalanche"), 114, 14, 55),
        ("construct", "ForgeGuardian", 224, "Frozen sentry", ("Frost hammer", "Shatter wave"), 108, 15, 57),
    ):
        encounter = expedition.random_zone(f"Snowline {display}", f"{group}.{suffix}", center, bounds, stage,
                                            model, height, display, attacks, health, power, gold, 570, 890)
        for key, value in (("random_group", group), ("enable_techniques", True), ("experience_reward", 56)):
            encounter.set_editor_property(key, value)
    deck("Winter Stores Overlook", CACHE_AT, (1020, 880), snow)
    coast.link("Stores Cairn Ascent", (-1030, 400, 90), CACHE_AT, 548, snow)
    for i, offset in enumerate((-212, -86, 122)):
        industry.prop(f"Winter Stores Cache {i}", f"{DRAGON_CAVE}/SM_CoffinStone01",
                      (CACHE_AT[0] + offset, CACHE_AT[1] + 187, CACHE_AT[2]), (105, 76, 61))
    ruins.discovery("Ridgehold Winter Stores", CACHE, CACHE_AT, "Recover the winter stores", "Ridgehold winter stores",
                    name, "The medicine and lamp oil are intact. Return them to the quartermaster in Ridgehold.",
                    after=CACHE_QUEST, single_use=True)
    exit_gate("Lower Thawshaft Entrance", "frostheim.to-nerathis", "Lantern Sanctum", ruins.SANCTUM,
              "LanternSanctum.FromFrostheim", SOUTH_DOOR, reverse=True)
    exit_gate("Ridgehold South Approach", "snowline.to-ridgehold", "Ridgehold", HOLD,
              "Ridgehold.FromSnowline", PASS_HOLD)
    arrivals(name, SOUTH_START, "Frostheim.FromNerathis", PASS_HOLD_START, "Snowline.FromRidgehold")


def ridgehold():
    name = "Ridgehold"
    snow, stone, timber = industry.asset(SNOW_SURFACE), industry.asset(FLOOR), coast.timber()
    industry.daylight(name)
    industry.camera("Frostheim", name, (0, 60, 110), (3400, 1110, 650), 30, 89, -36, 1000)
    for i, point in enumerate(((-2140, 0, 0), (-800, 0, 0), (690, 0, 0), (2120, 110, 0))):
        x, y, z = point
        deck(f"Ridgehold Paved Court {i}", point, (1510, 1110), snow if i in (0, 3) else stone)
        cliff(f"Ridgehold North Wall Rock {i}", (x, y + 1280, -366), (1780, 1250, 885 + i * 103), i + 1, 90)
        cliff(f"Ridgehold South Foundation {i}", (x, y - 735, -700), (1510, 800, 690), i + 2)
    coast.link("Ridgehold Outer Stair Walk", (-2720, 0, 0), (-2300, 0, 0), 650, stone)
    coast.link("Ridgehold Vault Road", (2110, 110, 0), (2740, 110, 0), 650, stone)
    for i, x in enumerate((-1530, -1040, -25, 955, 1420)):
        industry.box(f"Ridgehold Cottage Foundation {i}", (x, 648, 7), (425, 330, 114), ruins.trim())
        industry.box(f"Ridgehold Cottage Rear {i}", (x, 755, 171), (411, 124, 252), timber)
        for side in (-1, 1):
            industry.box(f"Ridgehold Cottage Post {i}/{side}", (x + side * 190, 550, 166), (44, 42, 329), timber)
            industry.box(f"Ridgehold Cottage Gable {i}/{side}", (x, 644 + side * 115, 329 - 9 * side),
                         (492, 248, 44), snow, roll=side * 22, collision=False)
        industry.prop(f"Ridgehold Warm Lantern {i}", f"{DRAGON_CAVE}/SM_StoneworksLantern01",
                      (x - 164, 529, 4), (47, 43, 129))
        industry.light(f"Ridgehold Cottage Light {i}", (x - 162, 535, 141), 26, 450)
    expedition.rig("Keeper Astrid", "Townsfolk", "Pell", (-437, 482, 0), 180, 170, prop=True)
    dialogue("The first oath", KEEPER_AT, BRIEFING, "Show Keeper Astrid the lens record", name,
             "Astrid opened the Vault road. Challenge its guardian and read what the first five swore.",
             (("Keeper Astrid", "You found the mirror under the sea. Its twin is sealed in the Glacier Vault."),
              (4, "It marks all five of our houses. What did they seal in there?"),
              ("Keeper Astrid", "What they promised us, and what the oath cost them. Ask the vault guardian to let you pass."),
              (1, "We were raised to carry this together. I want to know how that promise began.")), required=ruins.LENS)
    expedition.rig("Ridgehold Quartermaster", "Townsfolk", "Shopkeeper", (793, -474, 0), 270, 165, prop=True)
    dialogue("The missing stores", QUARTERMASTER_AT, CACHE_QUEST, "Ask about the empty medicine chests", name,
             "Search the covered overlook above the first Snowline switchback for the stranded medicine and lamp oil.",
             (("Quartermaster Ilse", "The convoy abandoned two chests at the cairn above the lower switchback."),
              (2, "We crossed that ridge. What did they leave behind?"),
              ("Quartermaster Ilse", "Medicine and oil. Both are worth more to us than the silver in my lockbox.")))
    reward = dialogue("Winter stores returned", (1067, -364, 0), CACHE_REWARD, "Return the winter stores", name,
                      "The medicine and lamp oil are safe. Ilse gave the party snowline provisions and 75 gold.",
                      (("Quartermaster Ilse", "You brought enough for the whole watch. The people following you will have a light on the pass."),
                       (3, "Keep a lamp for us too. We still have to get back down this mountain.")), required=CACHE)
    reward.set_editor_property("reward_gold", 75)
    reward.set_editor_property("reward_gear", "frostheim.snowline-cloak")
    checkpoints.station("Ridgehold Hearth", "ridgehold", (-1470, 304, 0), (-1415, 82, 0))
    industry.lettering("Ridgehold Hearth Sign", "Hearth and rest", (-1460, 505, 199), 270, 24)
    shop = place(story.native("ABPartyShop"), "Ridgehold Outfitter", coast.vec(STORE_AT) + CAPSULE_OFFSET, unreal.Rotator())
    shop.get_editor_property("bounds").set_box_extent(unreal.Vector(82, 80, 105))
    shop.set_editor_property("shop_name", unreal.Text("Ridgehold outfitter"))
    shop.set_editor_property("stock_ids", RIDGEHOLD_STOCK)
    shop.set_editor_property("imported_min_rank", 4)
    shop.set_editor_property("imported_max_rank", 8)
    industry.lettering("Ridgehold Outfitter Sign", "Outfitter", (900, 521, 221), 270, 25)
    exit_gate("Ridgehold Road to Snowline", "ridgehold.to-snowline", "Snowline Pass", PASS,
              "Snowline.FromRidgehold", HOLD_PASS, reverse=True)
    exit_gate("Ridgehold Vault Gate", "ridgehold.to-vault", "Glacier Vault", VAULT,
              "GlacierVault.FromRidgehold", HOLD_VAULT, after=BRIEFING,
              locked="Show Keeper Astrid the signal lens record before entering the glacier.")
    arrivals(name, HOLD_PASS_START, "Ridgehold.FromSnowline", HOLD_VAULT_START, "Ridgehold.FromVault")


def glacier_vault():
    name, floor = "Glacier Vault", industry.asset(FLOOR)
    ruins.ruin_lights(name, (4290, 2320, 1050))
    industry.camera("Frostheim", name, (0, 75, 160), (3770, 1570, 650), 30, 89, -35, 1050)
    for i, (label, point, size) in enumerate((
        ("Vault Portal Landing", (-2520, 0, 0), (1110, 800)),
        ("Glacier Lower Gallery", (-1320, 0, 0), (1510, 925)),
        ("Frostbound Court", (490, 0, 35), (1950, 1510)),
        ("Fivefold Oath Chamber", (2320, 80, 145), (1510, 1230)),
        ("Windshaft Platform", (3140, 80, 145), (770, 710)),
    )):
        deck(label, point, size, floor)
        x, y, z = point
        cliff(f"{label} Glacier Wall", (x, y + 1020, z - 620), (1640, 950, 1430 + i * 82), i + 1, 90 * (i % 2))
        cliff(f"{label} Frozen Scree", (x - 170, y - 685, z - 880), (1565, 980, 831), i + 2)
        for j in range(2):
            industry.prop(f"{label} Crystal {j + 1}", CRYSTAL, (x - 245 + 504 * j, y + 405 + 132 * j, z - 50),
                          (128 + i * 18, 105, 200 + 27 * i), 90 * j)
        light_cold(f"{label} Reflected Light", (x, y + 245, z + 353), 47, 975)
    coast.link("Lower Gallery Ramp", (-810, 0, 0), (-375, 0, 35), 668, floor)
    vault_oath_ramp(floor)
    grille = industry.box("Fivefold Grille", (1470, 77, 185), (70, 690, 178), ruins.trim())
    coast.NAV.set_component_navigation(grille.static_mesh_component, False)
    boss = place(story.native("ABPartyBattleEncounter"), "Frostbound Dragon Challenge",
                 coast.vec(WARDEN_AT) + CAPSULE_OFFSET, unreal.Rotator())
    boss.get_editor_property("bounds").set_box_extent(unreal.Vector(124, 196, 105))
    for key, value in {
        "encounter_id": WARDEN, "enemy_name": unreal.Text("Frostbound Dragon"), "required_discovery": BRIEFING,
        "enemy_health": 239, "enemy_power": 17, "gold_reward": 155, "experience_reward": 205,
        "gear_reward": "frostheim.oathguard", "enable_techniques": True, "use_battle_camera": True,
        "use_surge_cycle": True, "completion_gate": grille, "enemy_voice": unreal.ABEnemyVoice.DRACONIC,
        "focused_attack_name": unreal.Text("Rime tail"),
        "party_attack_name": unreal.Text("Whiteout"), "defeat_exit_text": unreal.Text("Regroup at the vault steps"),
    }.items():
        boss.set_editor_property(key, value)
    stage = (655, 10, 35)
    ruins.native_foe(boss, "Frostbound Dragon", stage, "/Game/Dragon/Meshes/SK_Dragon", 272, 90,
                     {f"enemy_{key}": f"/Game/Dragon/Animations/AS_Dragon_{take}" for key, take in
                      (("idle", "Idle_Breathe"), ("run", "Walk"), ("attack", "Tail_Whip"), ("hit", "Stagger"))})
    camera = boss.get_editor_property("battle_camera")
    at, target = coast.vec((720, -1240, 760)), coast.vec((700, 81, 158))
    camera.set_relative_location_and_rotation(at - boss.get_actor_location(),
                                               unreal.MathLibrary.find_look_at_rotation(at, target), False, True)
    camera.set_field_of_view(53)
    for i in range(5):
        industry.prop(f"Oath Stone {i + 1}", f"{DRAGON_CAVE}/SM_CoffinStone01", (1920 + i * 190, 493, 145),
                      (96, 105, 236), 90)
    ruins.discovery("The First Five's Vow", OATH, OATH_AT, "Read the first oath", "The first oath", name,
                    "Every fifth generation one warrior took the full force of the eclipse. The first five left a second "
                    "design for sharing the burden. Follow the windshaft to Cloudhaven to find the keeper of the design.",
                    cleared=WARDEN, single_use=True)
    exit_gate("Glacier Vault Outer Gate", "vault.to-ridgehold", "Ridgehold", HOLD,
              "Ridgehold.FromVault", VAULT_HOLD, reverse=True)
    exit_gate("Glacier Vault Windshaft", "frostheim.to-skyreach", "Cloudhaven", SKYREACH,
              "Skyreach.FromFrostheim", VAULT_SKY, after=OATH, locked="The windshaft opens when the first oath is recorded.")
    arrivals(name, VAULT_HOLD_START, "GlacierVault.FromRidgehold", VAULT_SKY_START, "Frostheim.FromSkyreach")


def commission():
    for package in (*PACKAGES, SKYREACH):
        if not ASSETS.does_asset_exist(package) and (not LEVELS.new_level(package, False) or not LEVELS.save_current_level()):
            raise RuntimeError(f"Could not create {package}")
    world = world_for(ruins.SANCTUM)
    yield from wait_for_navigation(world)
    routes = sanctum_thawshaft()
    yield from ruins.rebuild(world, "L_LanternSanctum Navigation", (300, 165, 110), (9000, 4230, 1450), routes)
    for package, build, center, bounds, routes in (
        (PASS, snowline_pass, (0, 450, 165), (7800, 5360, 1720),
         SNOWLINE_ROUTES),
        (HOLD, ridgehold, (0, 65, 113), (6340, 2860, 1290),
         ((HOLD_PASS_START, HOLD_PASS), (HOLD_PASS_START, KEEPER_AT), (KEEPER_AT, HOLD_VAULT),
          (HOLD_VAULT_START, STORE_AT), (STORE_AT, QUARTERMASTER_AT))),
        (VAULT, glacier_vault, (0, 65, 210), (7630, 3340, 1520),
         ((VAULT_HOLD_START, VAULT_HOLD), (VAULT_HOLD_START, WARDEN_AT),
          (WARDEN_AT, OATH_AT), (OATH_AT, VAULT_SKY), (VAULT_SKY_START, VAULT_HOLD))),
    ):
        world = world_for(package)
        yield from wait_for_navigation(world)
        world.get_world_settings().set_editor_property("default_game_mode", industry.asset(industry.GAME_MODE).generated_class())
        build()
        yield from ruins.rebuild(world, f"{world.get_name()} Navigation", center, bounds, routes)
    unreal.log("AB_FROSTHEIM_COMMISSION_OK")


if __name__ == "__main__":
    operation = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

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

    handle = unreal.register_slate_post_tick_callback(tick)
