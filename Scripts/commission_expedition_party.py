"""Stage the first field fights and Rivet Market's reopened railway supply shop."""

from pathlib import Path
import os
import sys
import traceback
from zipfile import ZipFile

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_boiler_stormrail as rail
import commission_coastal_hometown as home
import commission_ironreach_industry as industry
import commission_ironreach_story as story
from regional_trailheads import ACTORS, ASSETS, LEVELS, WORLDS, place, wait_for_navigation, world_for

FAR_ROUTE = "/Game/Aetherbound/World/Ironreach/FarSideRoute/L_FarSideRoute"
CHARACTERS = "/Game/Aetherbound/Characters"
GEAR = "/Game/Aetherbound/World/Ironreach/ShopStock"
PELL_PROMPT = (373, -424, 0)
SHOP_PROMPT = (1040, -399, 0)
FOLLOW_UP = "ironreach.rivet-market.pell-follow-up"
VEST = "ironreach.inspector-vest"
TROLL_ZONE = "elders-road.troll-ambush"
RIDGE_ZONE = "ironreach.far-side-route.pilgrim-ambush"
STOCK = {
    "RailSpear": "Wreath_Of_Triumph_Spear",
    "RiveterAxe": "Clockwork_Battle_Axe",
    "FoundryHammer": "Clockwork_War_Hammer",
    "WayfarerSword": "Goldenleaf_Longsword",
    "ConductorStaff": "Crimson_Dragon_Scepter",
    "WorkLeather": "Black_Leather_Armor",
    "RailMail": "Chrome_Armor_Vest",
}


def vector(point):
    return unreal.Vector(*point)


def rig(label, folder, name, point, yaw, height, *, prop=False):
    mesh = ASSETS.load_asset(f"{CHARACTERS}/{folder}/{name}/SK_{name}")
    if not mesh:
        raise RuntimeError(f"Import {name} before staging {label}.")
    actor = place(unreal.SkeletalMeshActor, label, vector(point), unreal.Rotator(yaw=yaw))
    component = actor.get_component_by_class(unreal.SkeletalMeshComponent)
    component.set_skeletal_mesh_asset(mesh)
    component.set_collision_profile_name("NoCollision")
    imported = mesh.get_imported_bounds()
    factor = height / (2 * imported.box_extent.z)
    actor.set_actor_scale3d(unreal.Vector(factor, factor, factor))
    actor.set_actor_location(vector(point) - unreal.Vector(0, 0, factor * (imported.origin.z-imported.box_extent.z)),
                             False, True)
    if prop:
        actor.set_actor_enable_collision(False)
    return actor


def random_zone(label, identifier, center, bounds, stage, model, size, name, attacks,
                health, power, gold, min_travel, max_travel):
    origin = vector(center)
    encounter = place(story.native("ABPartyBattleEncounter"), label, origin, unreal.Rotator())
    encounter.set_editor_property("encounter_id", identifier)
    encounter.set_editor_property("enemy_name", unreal.Text(name))
    encounter.set_editor_property("focused_attack_name", unreal.Text(attacks[0]))
    encounter.set_editor_property("party_attack_name", unreal.Text(attacks[1]))
    encounter.set_editor_property("enemy_health", health)
    encounter.set_editor_property("enemy_power", power)
    encounter.set_editor_property("gold_reward", gold)
    encounter.set_editor_property("random_encounter", True)
    encounter.set_editor_property("use_battle_camera", True)
    encounter.set_editor_property("minimum_travel", float(min_travel))
    encounter.set_editor_property("maximum_travel", float(max_travel))
    encounter.get_editor_property("bounds").set_box_extent(vector(bounds))
    encounter_stage(encounter, label, stage, model, size)
    return encounter


def contact_foe(encounter, model, weapon=None):
    for property_name, suffix in (("enemy_idle", "Idle"), ("enemy_attack", "Attack"), ("enemy_hit", "Hit")):
        sequence = ASSETS.load_asset(f"{CHARACTERS}/Enemies/{model}/A_{model}_{suffix}")
        if not sequence:
            raise RuntimeError(f"Missing {model}'s {suffix.lower()} clip.")
        encounter.set_editor_property(property_name, sequence)
    run = f"{CHARACTERS}/Enemies/{model}/A_{model}_Run"
    if ASSETS.does_asset_exist(run):
        encounter.set_editor_property("enemy_run", ASSETS.load_asset(run))
    if weapon:
        item, reach = weapon
        mesh = ASSETS.load_asset(f"{GEAR}/{item}/SM_{item}")
        if not mesh:
            raise RuntimeError(f"Import {item} before staging the armed {model}.")
        encounter.set_editor_property("enemy_weapon", mesh)
        encounter.set_editor_property("enemy_weapon_reach", float(reach))


def encounter_stage(encounter, label, stage, model, size, weapon=None):
    origin = encounter.get_actor_location()
    x, y, z = stage
    enemy_at = vector((x+247, y+73, z))
    visual = rig(f"{label} Enemy", "Enemies", model, (enemy_at.x, enemy_at.y, enemy_at.z), 90, size)
    visual.set_actor_hidden_in_game(encounter.get_editor_property("random_encounter"))
    encounter.set_editor_property("enemy_visual", visual)
    contact_foe(encounter, model, weapon)
    marks = ((-361, -94), (-313, 158), (-124, 190), (-172, -143), (-27, 6))
    if not encounter.configure_party_stage([vector((x+dx, y+dy, z))-origin for dx, dy in marks], enemy_at-origin):
        raise RuntimeError(f"Could not stage the five warriors for {label}")
    camera = encounter.get_editor_property("battle_camera")
    camera_at = vector((x-38, y-890, z+550))
    look_at = vector((x+17, y+45, z+5))
    camera.set_relative_location_and_rotation(camera_at-origin,
        unreal.MathLibrary.find_look_at_rotation(camera_at, look_at), False, True)
    camera.set_field_of_view(54.0)
    return encounter


def hometown():
    dirt = home.asset(f"{home.DOCKS}/Materials/Masters/MI_Dirt_01")
    stone = home.asset(f"{home.TOWN}/Materials/Instances/MI_Trim-Stone1")
    stage = (1695, -1200, -3)
    home.block("Inland Road Fight Clearing", dirt, (1695, -1220, -36), (1040, 890, 66), collision=False)
    home.block("Inland Battle Woodland Backdrop", dirt, (3040, -300, -147), (1755, 2660, 143),
               collision=False)
    for index, (x, y) in enumerate(((2760, -415), (2930, -640), (2950, 230), (3190, -55), (3310, -362)), 1):
        home.prop(f"Inland Battle Backdrop Pine {index}", f"{home.VILLAGE}/Foliage/Mesh/SM_PineTree_Spring_0{1+index%3}a",
                  (x, y, -75), (312, 292, 690))
    for index, (x, y, width) in enumerate(((1245, -1550, 176), (1435, -1550, 217),
                                          (1650, -1550, 218), (1852, -1550, 199),
                                          (2090, -1550, 250)), 1):
        home.block(f"Inland Clearing Stone Rim {index}", stone, (x, y, 18), (width, 57, 44), collision=False)
    random_zone("Inland Road Ambush", TROLL_ZONE, (1804, 0, 90), (465, 289, 113), stage, "RoadTroll", 231,
                "Road troll", ("Stone-fist slam", "Ridge sweep"), 64, 10, 22, 430, 700)


def ridge():
    random_zone("Far-Side Ridge Ambush", RIDGE_ZONE, (480, 0, 91), (671, 235, 109),
                (670, 414, 0), "ForgeGuardian", 222, "Stray forge guardian",
                ("Forearm strike", "Furnace sweep"), 104, 13, 34, 520, 1000)


def import_stock():
    archive = Path(os.environ.get("AB_RAILWAY_GEAR_ARCHIVE",
        "F:/dev/A25DGAME/weapons and armor/Fantasy_Weapons_Armor_Vol2_91_GameReady_GLB_Light.zip"))
    scratch = Path(unreal.Paths.project_saved_dir()) / "RailwayShopSources"
    scratch.mkdir(parents=True, exist_ok=True)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    result = {}
    with ZipFile(archive) as bundle:
        for item, source in STOCK.items():
            folder = f"{GEAR}/{item}"
            path = f"{folder}/SM_{item}"
            mesh = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
            if mesh is None:
                local = scratch / f"{source}.glb"
                local.write_bytes(bundle.read(f"GameReady_GLB/{source}.glb"))
                params = unreal.ImportAssetParameters()
                params.set_editor_property("is_automated", True)
                data = unreal.InterchangeManager.create_source_data(str(local))
                if not manager.import_asset(folder, data, params):
                    raise RuntimeError(f"Could not import {local.name}")
                meshes = [ASSETS.load_asset(name) for name in ASSETS.list_assets(folder, True)
                          if isinstance(ASSETS.load_asset(name), unreal.StaticMesh)]
                if len(meshes) != 1:
                    raise RuntimeError(f"Expected one display mesh for {source}, found {meshes}")
                if not unreal.EditorAssetLibrary.rename_asset(meshes[0].get_path_name(), path):
                    raise RuntimeError(f"Could not name {path}")
                mesh = ASSETS.load_asset(path)
                unreal.EditorAssetLibrary.save_directory(folder, False, True)
            result[item] = mesh
    return result


def stock_display(label, mesh, location, size, yaw):
    actor = place(unreal.StaticMeshActor, label, vector(location), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_collision_profile_name("NoCollision")
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    scale = size / (2 * max(extent.x, extent.y, extent.z))
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + vector(location) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    return actor


def market():
    stock = import_stock()
    rig("Riveter Pell at Rivet Market", "Townsfolk", "Pell", (457, -699, 0), 90, 172, prop=True)
    rig("Railway Supply Shopkeeper", "Townsfolk", "Shopkeeper", (1003, -706, 0), 90, 166, prop=True)
    industry.prop("Railway Supply Counter", f"{industry.CAFE}/Props/SM_Table_01_A",
                  (1030, -589, 0), (265, 96, 90))
    industry.box("Railway Supply Counter Collision", (1030, -590, 33), (251, 78, 66),
                 industry.material("Metal_03"), visible=False)
    industry.box("Railway Supply Stock Rack", (1010, -761, 73), (322, 38, 146),
                 industry.material("Wooden_01"), collision=False)
    displays = []
    for index, item in enumerate(("RailSpear", "RiveterAxe", "FoundryHammer", "WayfarerSword", "ConductorStaff")):
        displays.append(stock_display(f"Railway stock {item}", stock[item], (890+index*60, -730, 39), 94, 30))
    for index, item in enumerate(("WorkLeather", "RailMail")):
        displays.append(stock_display(f"Railway stock {item}", stock[item], (980+index*82, -590, 89), 58, 180))
    industry.lettering("Supply Shop Closed", "Railway supplies closed", (1030, -546, 187), 90, 22)
    industry.lettering("Supply Shop Open", "Railway supplies open", (1030, -546, 187), 90, 22)
    lookup = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    state = place(story.native("ABDiscoveryPresentation"), "Railway Shop Stock State", vector(SHOP_PROMPT), unreal.Rotator())
    state.set_editor_property("discovery_id", rail.PRESSURE_ID)
    state.set_editor_property("before_discovery", [lookup["Supply Shop Closed"]])
    state.set_editor_property("after_discovery", [lookup["Supply Shop Open"], *displays])
    shop = place(story.native("ABPartyShop"), "Railway Supply Shop", vector(SHOP_PROMPT)+unreal.Vector(0, 0, 90),
                 unreal.Rotator())
    shop.get_editor_property("bounds").set_box_extent(unreal.Vector(113, 103, 110))
    shop.set_editor_property("required_discovery", rail.PRESSURE_ID)
    shop.set_editor_property("imported_min_rank", 2)
    shop.set_editor_property("imported_max_rank", 5)

    marks = ((-240, 33, 0), (-166, -118, 0), (146, -132, 0), (223, 50, 0), (48, 163, 0))
    scene = story.dialogue("Pell Inspects the Night Shift Log", (373, -437, 0), PELL_PROMPT, marks,
        (73, -122, 0), (520, 716, 570), (38, -64, 104), 50, FOLLOW_UP, "Show Pell the night-shift log",
        story.entry("Pell's night-shift ledger", "Rivet Market", "Pell confirmed that the clocks stopped in sequence "
                    "along the old railway. The far-side crew can identify which relief station kept a separate clock."),
        (("Riveter Pell", "That's my ledger. I wrote down the times because the foreman blamed my watch."),
         (2, "Every clock stopped one minute after the one before it. The fault was traveling along the line."),
         ("Riveter Pell", "The far-side crew kept a separate clock at their relay. Ask them which road reaches it. "
                          "Take my inspection vest and supply pay. You've earned them."),
         (0, "We'll compare their record with yours.")), story.INSPECTION)
    scene.set_editor_property("reward_gear", VEST)
    scene.set_editor_property("reward_gold", 68)


STAGES = {home.HOMETOWN: hometown, industry.MARKET: market, FAR_ROUTE: ridge}


def commission():
    world = WORLDS.get_editor_world()
    current = world.get_path_name().split(".", 1)[0] if world else ""
    requested = os.environ.get("AB_EXPEDITION_AUTHOR_MAPS")
    if requested:
        targets = requested.split(",")
    else:
        targets = (current,) if current in STAGES else STAGES
    for path in targets:
        world = world if path == current else world_for(path)
        yield from wait_for_navigation(world)
        STAGES[path]()
        yield
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {path}")
        unreal.log(f"AB_EXPEDITION_PARTY_SAVED {path}")
    unreal.log("AB_EXPEDITION_PARTY_COMMISSION_OK")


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
