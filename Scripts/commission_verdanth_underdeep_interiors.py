"""Commission the Rainmarket Dyehouse and the concealed Lantern Camp Dry Room.

The dyehouse follows the work sequence described by the Pushkin Museum: a cold
vat, rinsing baskets and hanging racks. The Dry Room borrows the separate
changing and drying compartments of Wheal Friendship Mine in Dartmoor.
"""

from functools import cache
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_bellkeepers_undercroft import discovery
from commission_ironreach_industry import GAME_MODE, asset, box, camera, lettering, prop
from commission_nerathis_ruins import rebuild
from commission_underdeep import CAMP, glow
from regional_trailheads import ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit, wait_for_navigation, world_for


WORLD = "/Game/Aetherbound/World"
MARKET = f"{WORLD}/Verdanth/Rainmarket/L_Rainmarket"
DYEHOUSE = f"{WORLD}/Verdanth/RainmarketDyehouse/L_RainmarketDyehouse"
CAMP_MAP = f"{WORLD}/Underdeep/LanternCamp/L_LanternCamp"
DRY_ROOM = f"{WORLD}/Underdeep/LanternDryRoom/L_LanternDryRoom"
TOWN = "/Game/Townsmith/Meshes/Props"
FOREST = "/Game/Forest_village"
ROCK = f"{CAMP}/Materials/MI_rock_02"
STONE = "/Game/Jungle_Ruins_Kit/Materials/MI_floor"
WOOD = f"{FOREST}/Materials/MI_wood_modules"
IN_DOOR, IN_START = (110, -325, 0), (110, -207, 0)
DYE_DOOR, DYE_RETURN = (-2100, -1990, 40), (-2100, -1770, 40)
DRY_DOOR, DRY_RETURN = (-1950, 1495, 0), (-1950, 1286, 0)
DYE_NOTE, DYE_SECRET = (-222, -157, 0), (223, 235, 0)
DRY_SECRET = (220, 245, 0)
CAMP_CLUE = "underdeep.lantern-camp.bunk-roll"
DYEBOARD = "rainmarket.dyehouse.batch-board"
DYE_RECORD = "rainmarket.dyehouse.flood-marks"
DRY_RECORD = "underdeep.lantern-dry-room.watch-token"
NAV = unreal.WBLevelTools
FINISHES = "/Game/Aetherbound/Art/WorkshopSurfaces"
RELIEF = "/Game/PlumblineRelief/Textures"


@cache
def surface(name, texture_path, normal_path, tile_size, value):
    path = f"{FINISHES}/{name}"
    graph = unreal.MaterialEditingLibrary
    normal_slot = unreal.MaterialProperty.MP_NORMAL
    normal = None
    if ASSETS.does_asset_exist(path):
        result = asset(path)
        normal = graph.get_material_property_input_node(result, normal_slot)
        if isinstance(normal, unreal.MaterialExpressionLinearInterpolate):
            return result
    else:
        ASSETS.make_directory(FINISHES)
        tools = unreal.AssetToolsHelpers.get_asset_tools()
        result = tools.create_asset(name, FINISHES, unreal.Material, unreal.MaterialFactoryNew())
        color = projected_texture(result, texture_path, tile_size, "WorldAlignedTexture", -160)
        shade = graph.create_material_expression(result, unreal.MaterialExpressionMultiply, -135, -160)
        shade.set_editor_property("const_b", value)
        rough = graph.create_material_expression(result, unreal.MaterialExpressionConstant, -135, 76)
        rough.set_editor_property("r", .86)
        if not all((graph.connect_material_expressions(color, "XYZ Texture", shade, "A"),
                    graph.connect_material_property(shade, "", unreal.MaterialProperty.MP_BASE_COLOR),
                    graph.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS))):
            raise RuntimeError(f"Could not connect {name} surface")
    if normal is None:
        normal = projected_texture(result, normal_path, tile_size, "WorldAlignedNormal", 440, normal=True)
    flat = graph.create_material_expression(result, unreal.MaterialExpressionConstant3Vector, -382, 717)
    flat.set_editor_property("constant", unreal.LinearColor(0, 0, 1, 1))
    relief = graph.create_material_expression(result, unreal.MaterialExpressionLinearInterpolate, -138, 436)
    relief.set_editor_property("const_alpha", .45)
    if not all((graph.connect_material_expressions(flat, "", relief, "A"),
                graph.connect_material_expressions(normal, "XYZ Texture", relief, "B"),
                graph.connect_material_property(relief, "", normal_slot))):
        raise RuntimeError(f"Could not connect {name} normal map")
    graph.recompile_material(result)
    if not ASSETS.save_loaded_asset(result, False):
        raise RuntimeError(f"Could not save {name} surface")
    return result


def projected_texture(material, path, scale, function, y, *, normal=False):
    graph = unreal.MaterialEditingLibrary
    texture = graph.create_material_expression(material, unreal.MaterialExpressionTextureObject, -620, y - 35)
    texture.set_editor_property("texture", asset(path))
    if normal:
        texture.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    size = graph.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -620, y + 200)
    size.set_editor_property("constant", unreal.LinearColor(scale, scale, scale, 1))
    tile = graph.create_material_expression(material, unreal.MaterialExpressionMaterialFunctionCall, -415, y)
    tile.set_material_function(asset(f"/Engine/Functions/Engine_MaterialFunctions01/Texturing/{function}"))
    if not (graph.connect_material_expressions(texture, "", tile, "TextureObject") and
            graph.connect_material_expressions(size, "", tile, "TextureSize")):
        raise RuntimeError(f"Could not project {path}")
    return tile


def timber():
    wood = "/Game/Hearthvale/Textures/Trim/T_Wood_Planks_Old"
    return surface("M_WorkshopWeatheredOak", f"{wood}_BaseColor", f"{wood}_Normal", 172, .73)


def wall(label, surface, center, size):
    component = box(label, center, size, surface).static_mesh_component
    component.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
    NAV.set_camera_occlusion_trace(component, True)


def fixture(label, mesh, at, size, *, yaw=0, solid=False):
    item = prop(label, mesh, at, size, yaw)
    if solid:
        # Insets keep the collision simple on props with open rims and legs.
        x, y, z = at
        w, d, h = size
        box(f"{label} collision", (x, y, z + h / 2), (w - 8, d - 8, h), timber(), visible=False)
    return item


def threshold(label, key, destination_name, destination, arrival, at):
    gate = travel_exit(label, key, destination_name, destination, arrival, unreal.Vector(*at))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(75, 70, 110))
    return gate


def inside(package, title, parent, parent_title, tag, material):
    if not ASSETS.does_asset_exist(package) and not LEVELS.new_level(package, False):
        raise RuntimeError(f"Could not create {title}")
    world = world_for(package)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    stone, wood = material, timber()
    box(f"{title} floor", (0, 0, -30), (1100, 750, 60), stone)
    for side in (-1, 1):
        wall(f"{title} side wall {side}", stone, (side * 533, 0, 145), (28, 710, 290))
    wall(f"{title} back wall", stone, (0, 348, 145), (1080, 30, 290))
    wall(f"{title} front west", wood, (-263, -348, 145), (560, 28, 290))
    wall(f"{title} front east", wood, (370, -348, 145), (350, 28, 290))
    wall(f"{title} door head", wood, (106, -348, 274), (208, 38, 41))
    for y in (-303, 26, 320):
        wall(f"{title} roof tie {y}", wood, (0, y, 306), (1085, 32, 30))
    camera(title, "reading floor", (0, 0, 100), (610, 440, 385), 8, 49, -60, 935)
    environment = place(unreal.ABEnvironmentController, f"{title} shelter", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("profile", profile)
    tagged_start(f"{title} entry", f"{tag}.From{parent_title.replace(' ', '')}", unreal.Vector(*IN_START) + CAPSULE_OFFSET, 90)
    tagged_start(f"{title} default", "DefaultArrival", unreal.Vector(*IN_START) + CAPSULE_OFFSET, 90)
    prefix = "dyehouse" if package == DYEHOUSE else "lantern-dry-room"
    threshold(f"{title} return door", f"{prefix}.to-{parent_title.replace(' ', '-').lower()}", parent_title, parent,
              f"{parent_title.replace(' ', '')}.From{tag}", IN_DOOR)
    return world


def dyehouse():
    title = "Rainmarket Dyehouse"
    stone = surface("M_RainmarketCutStone", f"{RELIEF}/T_Relief_Slabs_BC", f"{RELIEF}/T_Relief_Slabs_N", 248, .82)
    world = inside(DYEHOUSE, title, MARKET, "Rainmarket", "Dyehouse", stone)
    wood = timber()
    box("Dyehouse dry boards", (259, 145, -8), (509, 384, 18), wood)
    wall("Dyehouse splash partition", wood, (-30, 207, 75), (23, 261, 150))
    fixture("Dyehouse batch table", f"{TOWN}/SM_Table_Rectangle", (-228, -254, 0), (207, 59, 91), solid=True)
    fixture("Dyehouse batch board", f"{TOWN}/SM_Prop_Book_G", (-234, -248, 91), (48, 35, 6))
    for index, y in enumerate((93, 237), 1):
        fixture(f"Dyehouse cold vat {index}", f"{TOWN}/SM_Cauldron", (-354, y, 0), (117, 108, 91), solid=True)
    fixture("Dyehouse rinsing basket", f"{TOWN}/SM_basketA_a1", (-410, -59, 0), (82, 66, 53), solid=True)
    fixture("Dyehouse clean water jar", f"{TOWN}/SM_Jar_01", (-456, 221, 0), (54, 49, 75))
    for x in (336, 467):
        wall(f"Dyehouse drying frame post {x}", wood, (x, 110, 96), (18, 24, 192))
    box("Dyehouse hanging pole", (402, 110, 187), (154, 18, 15), wood, collision=False)
    for x, hanging in ((371, "carpet_wall"), (430, "carpet_02")):
        fixture(f"Dyehouse drying textile {x}", f"{FOREST}/Meshes/Carpet/SM_{hanging}", (x, 111, 81), (52, 18, 108))
    fixture("Dyehouse finished stock bench", f"{TOWN}/SM_Bench", (412, 235, 0), (166, 60, 54), solid=True)
    fixture("Dyehouse loose chest lid", f"{TOWN}/SM_Prop_Book_G", (254, 286, 20), (46, 39, 7))
    box("Dyehouse flood sample chest", (252, 284, 10), (66, 54, 20), wood, collision=False)
    glow("Dyehouse skylight spill", (-152, 2, 280), (225, 230, 220), 26, 735)
    glow("Dyehouse rack lantern", (300, 234, 249), (255, 202, 150), 20, 430)
    discovery("Read the dyehouse batch board", DYEBOARD, DYE_NOTE, "The last indigo batch", "Read the batch board",
              "While the indigo dries, leave the flood samples in the low chest beside the hanging rack. Use the oldest blue as a reference.", title)
    record = discovery("Open the dyehouse sample chest", DYE_RECORD, DYE_SECRET, "Cloth from the high-water line",
                       "Open the sample chest", "Five strips of indigo carry marks from different flood years. The last mark is sewn in silver. "
                       "On that night, people took the hanging walk into the canopy when the low road went under.", title)
    record.set_editor_property("required_discovery", DYEBOARD)
    record.set_editor_property("single_use", True)
    return world


def dry_room():
    title = "Lantern Camp Dry Room"
    stone = surface("M_LanternCampRubble", f"{RELIEF}/T_Relief_Cobble_BC", f"{RELIEF}/T_Relief_Cobble_N", 196, .63)
    world = inside(DRY_ROOM, title, CAMP_MAP, "Lantern Camp", "DryRoom", stone)
    beam = timber()
    wall("Dry Room change bay division", stone, (-241, 33, 131), (545, 24, 263))
    wall("Dry Room rack bay division", stone, (379, 33, 131), (300, 24, 263))
    for x in (-357, 399):
        fixture(f"Dry Room change bench {x}", f"{TOWN}/SM_Bench", (x, -196, 0), (204, 66, 51), solid=True)
    fixture("Dry Room clean packs", f"{CAMP}/Meshes/Props_02/SM_crate_group_01", (-406, -286, 0), (178, 62, 73), solid=True)
    fixture("Dry Room wash pail", f"{TOWN}/SM_Prop-Bucket-B", (-126, -45, 0), (49, 45, 48))
    for x in (-434, -263):
        wall(f"Dry Room hearth pier {x}", stone, (x, 286, 57), (39, 77, 114))
    box("Dry Room hearth ledge", (-350, 286, 116), (213, 88, 19), stone)
    fixture("Dry Room banked logs", f"{CAMP}/Meshes/Props_02/SM_small_wood", (-348, 262, 0), (108, 55, 36))
    for x in (271, 443):
        wall(f"Dry Room drying post {x}", beam, (x, 147, 116), (19, 22, 232))
    box("Dry Room hoist beam", (357, 147, 221), (196, 23, 29), beam, collision=False)
    for x in (321, 395):
        fixture(f"Dry Room hanging rope {x}", f"{TOWN}/Pulley/SM_Rope-Pulley-Straight", (x, 147, 122), (20, 19, 89))
    fixture("Dry Room key return bench", f"{TOWN}/SM_Table_Rectangle", (259, 309, 0), (178, 64, 84), solid=True)
    fixture("Dry Room night watch slip", f"{TOWN}/SM_Prop_Book_G", (221, 306, 84), (34, 30, 7))
    glow("Dry Room change lamps", (99, -146, 251), (225, 222, 206), 19, 620)
    glow("Dry Room hearth glow", (-348, 214, 105), (255, 135, 67), 20, 510)
    glow("Dry Room watch lamp", (223, 263, 235), (255, 197, 131), 20, 448)
    discovery("Read the old watch slip", DRY_RECORD, DRY_SECRET, "The unclaimed lantern", "Read the watch slip",
              "The keeper saved the dry coat on hook six for the late surveyor. The coat was never claimed. At the next watch, "
              "the lantern was carried down to the lower sounding deck so the surveyor would have a light to walk toward.", title)
    return world


def exterior(package, title, at, arrival, finish, *, concealed=False):
    world = world_for(package)
    x, y, z = at
    face = y + (69 if concealed else -72)
    stone = asset(finish)
    back = -1 if concealed else 1
    plank = asset(WOOD)
    for side in (-1, 1):
        box(f"{title} exterior wall {side}", (x + side * 174, face, z + 136), (166, 42, 272), stone, collision=False)
        box(f"{title} entrance post {side}", (x + side * 95, face - back * 13, z + 132), (26, 48, 264), plank, collision=False)
    box(f"{title} exterior transom", (x, face, z + 259), (210, 46, 31), plank, collision=False)
    fixture(f"{title} exterior eave", f"{FOREST}/Meshes/Kit/SM_small_roof_01", (x, face + back * 21, z + 269), (547, 258, 115))
    if concealed:
        gate = threshold("Resting Bay concealed door", "lantern-camp.to-dry-room", title, DRY_ROOM, "DryRoom.FromLanternCamp", at)
        gate.set_editor_property("required_discovery", CAMP_CLUE)
        gate.set_editor_property("locked_message", unreal.Text("The spare lantern's hook may be marked on the bunk roll."))
        cover = box("Dry Room unmarked boards", (x, face - 13, z + 115), (164, 16, 230), plank, collision=False)
        state = place(unreal.ABDiscoveryPresentation, "Dry Room hook reveals the entrance", unreal.Vector(*at), unreal.Rotator())
        state.set_editor_property("discovery_id", CAMP_CLUE)
        state.set_editor_property("before_discovery", [cover])
        tagged_start("Resting Bay return from the Dry Room", "LanternCamp.FromDryRoom", unreal.Vector(*arrival) + CAPSULE_OFFSET, -90)
    else:
        threshold("Dyers' Court workshop door", "rainmarket.to-dyehouse", title, DYEHOUSE, "Dyehouse.FromRainmarket", at)
        lettering("Dyehouse painted sign", "DYEHOUSE", (x, face + 24, z + 263), 90, 20)
        tagged_start("Dyers' Court return from the dyehouse", "Rainmarket.FromDyehouse", unreal.Vector(*arrival) + CAPSULE_OFFSET, 90)
    return world


def validate_parent(world, anchor, arrival, door):
    yield from wait_for_navigation(world)
    points = [NAV.project_navigation_point(world, unreal.Vector(*point), unreal.Vector(56, 56, 120))
              for point in (anchor, arrival, door)]
    if any(point is None for point in points):
        raise RuntimeError(f"Recast missed a {world.get_name()} doorway: {points}")
    paths = [NAV.find_navigation_path(world, points[0], point) for point in points[1:]]
    if any(not path or not path.is_valid() or path.is_partial() for path in paths) or not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save accessible doors in {world.get_name()}")
    return [round(path.get_path_length()) for path in paths]


def commission():
    for build, checkpoints in ((dyehouse, (DYE_NOTE, (-196, 162, 0), DYE_SECRET)),
                               (dry_room, ((105, 92, 0), DRY_SECRET))):
        world = build()
        routes = [(IN_START, point) for point in (*checkpoints, IN_DOOR)]
        yield from rebuild(world, f"{world.get_name()} Navigation", (0, 0, 120), (1240, 880, 438), routes)
        unreal.log(f"AB_NEW_INTERIOR_SAVED {world.get_name()}")

    rain = exterior(MARKET, "Rainmarket Dyehouse", DYE_DOOR, DYE_RETURN, STONE)
    distance = yield from validate_parent(rain, (-2100, -1470, 40), DYE_RETURN, DYE_DOOR)
    unreal.log(f"AB_NEW_INTERIOR_LINK Rainmarket {distance}")
    camp = exterior(CAMP_MAP, "Lantern Camp Dry Room", DRY_DOOR, DRY_RETURN, ROCK, concealed=True)
    distance = yield from validate_parent(camp, (-1540, 1179, 0), DRY_RETURN, DRY_DOOR)
    unreal.log(f"AB_NEW_INTERIOR_LINK LanternCamp {distance}")


if __name__ == "__main__":
    task = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if task.gi_running:
            return
        try:
            next(task)
            return
        except StopIteration:
            unreal.log("AB_VERDANTH_UNDERDEEP_INTERIORS_OK")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
