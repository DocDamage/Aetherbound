"""Author furnished, streamable interiors using the owned Hearthvale kit."""

from pathlib import Path
import os
import sys
import traceback
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from elderboom_room_variants import VARIANTS


ROOT = "/Game/Aetherbound/World/Eldervale/Elderboom/Interiors"
MESHES = "/Game/Hearthvale/Meshes"
DECK = "/Game/Aetherbound/Local/HearthvaleLoft/SM_PlanksFloor_A"
ALCHEMY = "/Game/Alchemy_Hut/Meshes"
ROOMS = {
    "Residence": (
        ("Furniture/SM_Dresser_A", (120, 475, 0), 180),
        ("Furniture/SM_armchair_fireplace_A", (465, 405, 0), -90),
        ("Furniture/SM_Fireplace_A", (500, 548, 0), 180),
        ("Furniture/SM_Table_B_Hex", (175, 293, 0), 0),
        ("Furniture/SM_Chair_D", (113, 295, 0), -90),
        ("Details/SM_Basket_A", (500, 120, 0), 45),
        ("Details/SM_Bag_A", (95, 124, 0), -17),
        ("Furniture/SM_Log_Standing_A", (553, 511, 0), 90),
    ),
    "Tavern": (
        ("Furniture/SM_Table_A", (200, 390, 0), 90),
        ("Furniture/SM_Bench_A", (200, 515, 0), 90),
        ("Furniture/SM_Bench_A", (200, 268, 0), -90),
        ("Furniture/SM_Table_F", (720, 440, 0), 0),
        ("Furniture/SM_stool_A", (730, 294, 0), 0),
        ("Barrels/SM_Barrel_A", (805, 521, 0), 30),
        ("Kitchen/SM_Small_Stove_A", (692, 530, 0), 180),
        ("Details/SM_Pot_Ground_A", (814, 139, 0), 10),
        ("Details/SM_Bag_A", (820, 313, 0), 12),
        ("Boxes/SM_Box_Wooden_A", (846, 454, 0), 90),
    ),
    "Workshop": (
        ("Furniture/SM_Table_A", (150, 468, 0), 90),
        ("Furniture/SM_Rack_A", (540, 480, 0), 180),
        ("Kitchen/SM_Small_Stove_A", (500, 168, 0), 80),
        ("Furniture/SM_stool_A", (157, 325, 0), 0),
        ("Details/SM_Mortar", (142, 470, 83), 20),
        ("Details/SM_Pestle", (152, 465, 83), 72),
        ("Boxes/SM_Box_Wooden_A", (95, 132, 0), 10),
    ),
    "Alchemy": (
        (f"{ALCHEMY}/SM_Distillery_ChemistryRack_01", (134, 464, 0), 180),
        (f"{ALCHEMY}/SM_Distillery_Rack_01", (310, 510, 0), 180),
        (f"{ALCHEMY}/SM_Cauldron_Fancy_01", (512, 507, 0), 30),
        (f"{ALCHEMY}/SM_Dresser_Shelf_01", (90, 224, 0), 90),
        (f"{ALCHEMY}/SM_WoodenShelf_01", (521, 350, 130), -90),
        ("Furniture/SM_Table_A", (220, 295, 0), 90),
        (f"{ALCHEMY}/SM_Potion_02_Bottle_01", (208, 282, 84), 24),
        (f"{ALCHEMY}/SM_Potion_02_Bottle_04", (236, 291, 84), 85),
        (f"{ALCHEMY}/SM_CandleHolder_Table", (184, 319, 84), 0),
    ),
    "Smithy": (
        ("S_Blacksmith_Anvil_uckmegpfa_lod3", (155, 386, 0), 90),
        ("Furniture/SM_Fireplace_A", (447, 553, 0), 180),
        ("Furniture/SM_Table_A", (157, 520, 0), 90),
        ("Furniture/SM_Rack_A", (550, 428, 0), -90),
        ("Boxes/SM_Box_Wooden_A", (109, 219, 0), 10),
        ("Details/SM_bucket_A", (498, 355, 0), 20),
        ("Furniture/SM_Log_Standing_A", (535, 503, 0), 0),
    ),
    "Shop": (
        ("Furniture/SM_Dresser_A", (144, 531, 0), 180),
        ("Furniture/SM_Rack_A", (325, 525, 0), 180),
        ("Furniture/SM_Table_A", (283, 366, 0), 90),
        ("Details/SM_Basket_A", (263, 367, 84), 30),
        ("Details/SM_Coins_Stack_a", (328, 358, 84), 10),
        ("Barrels/SM_Barrel_A", (117, 188, 0), 0),
        ("Boxes/SM_Box_Wooden_A", (113, 306, 0), -10),
        ("Details/SM_Bag_A", (224, 540, 0), -8),
        ("Details/SM_Basket_B", (511, 528, 0), 25),
    ),
    "Storehouse": (
        ("Barrels/SM_Barrel_A", (131, 496, 0), 15),
        ("Barrels/SM_Barrel_A", (255, 500, 0), -10),
        ("Boxes/SM_Box_Wooden_A", (468, 502, 0), -13),
        ("Furniture/SM_Rack_A", (530, 318, 0), -90),
        ("Details/SM_Bag_A", (123, 264, 0), 12),
        ("Details/SM_Basket_Large_A", (480, 147, 0), 18),
    ),
    "Hall": (
        ("Furniture/SM_Table_F", (450, 432, 0), 90),
        ("Furniture/SM_Chair_D", (450, 523, 0), 180),
        ("Furniture/SM_Bench_A", (190, 399, 0), 0),
        ("Furniture/SM_Bench_A", (710, 399, 0), 180),
        ("Furniture/SM_Dresser_A", (145, 531, 0), 180),
        ("Details/SM_Boar_Bust", (756, 547, 145), 180),
        ("Details/SM_Lantern_b", (450, 420, 81), 20),
        ("Boxes/SM_Box_Wooden_A", (791, 510, 0), 12),
        ("Details/SM_Bag_A", (745, 516, 0), -16),
    ),
    "Chapel": (
        ("Furniture/SM_Table_E", (450, 498, 0), 90),
        ("Furniture/SM_Bench_A", (218, 282, 0), 90),
        ("Furniture/SM_Bench_A", (679, 282, 0), 90),
        ("Furniture/SM_Bench_A", (218, 386, 0), 90),
        ("Furniture/SM_Bench_A", (679, 386, 0), 90),
        ("Details/SM_Scroll_A", (450, 498, 84), 22),
        ("Details/SM_Lantern_b", (376, 505, 85), 0),
        ("Details/SM_Lantern_b", (525, 505, 85), 0),
    ),
}

# Furniture indices refer to the established room plan. Offsets are fractions
# of the surface half-width and depth, so the alternate furniture also fits.
TABLE_SETTINGS = {
    "Residence": ((4, "Household bowl", "Details/SM_DeepPlate_A", -.32, .29, 18),
                  (4, "Household cup", "Details/SM_cup_A", .35, -.26, -28)),
    "Tavern": ((1, "Shared plate", "Details/SM_Plate_A", .02, .16, -12),
               (1, "Bench-side cup", "Details/SM_cup_B", -.54, -.38, 22),
               (1, "Small meal bowl", "Details/SM_DeepPlate_B", .51, .44, 6),
               (4, "Kitchen mortar", "Details/SM_Mortar", -.36, .28, -21),
               (4, "Serving jug", "Details/SM_Vase_a", .42, -.37, 28)),
    "Shop": ((3, "Shop ledger", "Details/SM_Book_f", -.48, .49, -12),
             (3, "Stock bottle", "Details/SM_Botle_Full_b", .43, -.55, 24)),
    "Hall": ((1, "Hall register", "Details/SM_Book_b", -.43, .32, -10),
             (1, "Rolled hall charter", "Details/SM_Scroll_B", .46, .44, 11)),
}


def author_room(levels, actors, assets, kind, layout, furnishings):
    path = f"{ROOT}/L_Elderboom{layout}"
    if assets.does_asset_exist(path):
        if not levels.load_level(path):
            raise RuntimeError(f"Could not open {path}")
    elif not levels.new_level(path, False):
        raise RuntimeError(f"Could not create {path}")

    existing = {actor.get_actor_label(): actor for actor in actors.get_all_level_actors()}

    def place(actor_class, label, point, yaw=0):
        location = unreal.Vector(*point)
        rotation = unreal.Rotator(yaw=yaw)
        actor = existing.get(label)
        if actor:
            actor.set_actor_location(location, False, True)
            actor.set_actor_rotation(rotation, True)
        else:
            actor = actors.spawn_actor_from_class(actor_class, location, rotation)
            if not actor:
                raise RuntimeError(f"Could not place {label}")
            actor.set_actor_label(label)
        return actor

    def piece(label, asset, point, yaw=0, *, walkable=False, cutaway=None, collide=True):
        if "/" not in asset:
            matches = [path for path in assets.list_assets("/Game/ElderBoomHollowTown")
                       if str(path).rpartition(".")[2] == asset]
            if len(matches) != 1:
                raise RuntimeError(f"Expected one imported town mesh for {asset}")
            asset_path = matches[0]
        else:
            asset_path = asset if asset.startswith("/Game/") else f"{MESHES}/{asset}"
        mesh = unreal.load_asset(asset_path)
        if not mesh:
            raise RuntimeError(f"Missing interior mesh {asset}")
        actor = place(unreal.StaticMeshActor, label, point, yaw)
        component = actor.static_mesh_component
        component.set_static_mesh(mesh)
        component.set_collision_profile_name("BlockAll" if collide else "NoCollision")
        unreal.WBLevelTools.set_component_navigation(component, walkable)
        if cutaway:
            component.set_editor_property("component_tags", [f"AB.Occlusion.{cutaway}"])
            unreal.WBLevelTools.set_camera_occlusion_trace(component, True)
        return actor

    width = 900 if kind in {"Chapel", "Hall", "Tavern"} else 600
    ceiling = []
    for x in range(0, width, 300):
        for y in (300, 600):
            piece(f"Floor {x} {y}", DECK, (x, y, 0), walkable=True)
            panel = piece(f"Ceiling {x} {y}", DECK, (x, y, 300), collide=False)
            panel.static_mesh_component.set_editor_property("cast_hidden_shadow", True)
            panel.static_mesh_component.set_editor_property("cast_shadow_as_two_sided", True)
            ceiling.append(panel)

    floor_visibility = unreal.load_class(None, "/Script/Aetherbound.ABFloorVisibilityVolume")
    cover = place(floor_visibility, "Ceiling Cutaway", (width / 2, 300, 150))
    cover.get_editor_property("bounds").set_box_extent(unreal.Vector(width / 2 + 20, 320, 200))
    upper = unreal.ABFloorVisibilityLevel()
    upper.set_editor_property("surface_height", 150.0)
    upper.set_editor_property("geometry", ceiling)
    cover.set_editor_property("floors", [upper])

    wall = "Walls/SM_Wall_Tavern_A"
    south_door = width // 300 // 2 * 300
    for x in range(0, width, 300):
        south = "Walls/SM_Wall_Tavern_D_Entrance_300" if x == south_door else wall
        piece(f"South Wall {x}", south, (x, 0, 0), cutaway="Wall")
        piece(f"North Wall {x}", wall, (width - x, 600, 0), 180, cutaway="Wall")
    for y in (0, 300):
        piece(f"West Wall {y}", wall, (0, 600 - y, 0), -90, cutaway="Wall")
        piece(f"East Wall {y}", wall, (width, y, 0), 90, cutaway="Wall")

    panel = piece("Closed Exit Door", "Doors/SM_Door_B", (0, 0, 0))
    panel.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, leaf, _ = unreal.SystemLibrary.get_component_bounds(panel.static_mesh_component)
    panel.set_actor_scale3d(unreal.Vector(75 / leaf.x, 8 / leaf.y, 124 / leaf.z))
    pivot, _, _ = unreal.SystemLibrary.get_component_bounds(panel.static_mesh_component)
    panel.set_actor_location(unreal.Vector(south_door + 145, -6, 124) - pivot, False, True)

    placed = [piece(f"Furnishing {index}", asset, position, yaw, collide=position[2] == 0)
              for index, (asset, position, yaw) in enumerate(furnishings, 1)]
    for support, label, asset, offset_x, offset_y, yaw in TABLE_SETTINGS.get(kind, ()):
        table = placed[support - 1].static_mesh_component
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(table)
        at = center + unreal.Vector(extent.x * offset_x, extent.y * offset_y, extent.z)
        item = piece(label, asset, (at.x, at.y, at.z), yaw, collide=False)
        pivot, item_extent, _ = unreal.SystemLibrary.get_component_bounds(item.static_mesh_component)
        item.set_actor_location(item.get_actor_location() + at - pivot + unreal.Vector(0, 0, item_extent.z), False, True)
    piece("Entry Runner", "Carpet/SM_Carpet_A", (south_door + 145, 139, 1), 90, collide=False)
    piece("Entry Lantern", "Lamp/SM_Latern_D", (south_door + 226, 77, 210), 90, collide=False)

    for index, x in enumerate((width * 0.28, width * 0.73)):
        lamp = place(unreal.PointLight, f"Lantern Light {index + 1}", (x, 410, 224))
        light = lamp.get_editor_property("light_component")
        light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity", 85.0)
        light.set_editor_property("attenuation_radius", 490.0)
        light.set_editor_property("light_color", unreal.Color(255, 210, 161, 255))

    lamp_x = width * 0.6
    piece("Room Lamp Mesh", "Lamp/SM_Latern_C", (lamp_x, 430, 280), collide=False)
    lamp_class = unreal.load_class(None, "/Script/Aetherbound.ABRoomLamp")
    lamp = place(lamp_class, "Room Lamp", (lamp_x, 430, 220))
    light = lamp.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 530.0)
    light.set_editor_property("attenuation_radius", 560.0)
    light.set_editor_property("light_color", unreal.Color(255, 206, 146, 255))

    door_class = unreal.load_class(None, "/Script/Aetherbound.ABBuildingDoor")
    door = place(door_class, "Interior Exit", (south_door + 145, 86, 94), 90)
    door.set_editor_property("interior_exit", True)
    door.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(80, 80, 110))

    zone_class = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    zone = place(zone_class, "Interior Camera", (width / 2, 300, 145))
    zone.set_editor_property("zone_id", f"elderboom.interior.{kind.lower()}")
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(width / 2 + 40, 340, 240))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("distance", 820.0)
    settings.set_editor_property("fov", 43.0)
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-57, yaw=-45))
    zone.set_editor_property("local_settings", settings)

    if not levels.save_current_level():
        raise RuntimeError(f"Could not save {path}")
    unreal.log(f"AB_ELDERBOOM_ROOM_OK {layout}: {len(furnishings)} furnishings")


def run():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    selection = os.environ.get("AB_ELDERBOOM_INTERIOR_FAMILIES")
    kinds = selection.split(",") if selection else list(ROOMS)
    layouts = 0
    for kind in kinds:
        furnishings = ROOMS[kind]
        author_room(levels, actors, assets, kind, kind, furnishings)
        layouts += 1
        if kind in VARIANTS:
            decorations = [(VARIANTS[kind].get(mesh, mesh), point, yaw) for mesh, point, yaw in furnishings]
            author_room(levels, actors, assets, kind, f"{kind}Alternate", decorations)
            layouts += 1
    unreal.log(f"AB_ELDERBOOM_INTERIORS_OK {layouts} layouts")


try:
    run()
except Exception:
    unreal.log_error(traceback.format_exc())
finally:
    unreal.SystemLibrary.quit_editor()
