"""Build the Highcrest kitchen, buttery and locked account cellar.

The service passage, paired workrooms and lower stores take their arrangement
from the functional adjacencies in English Heritage's Warkworth Castle plan.
https://www.english-heritage.org.uk/siteassets/home/visit/places-to-visit/warkworth-castle/history/warkworth-castle-and-hermitage-phased-plan.pdf

Run shell to build the interior. Run inner and outer with the service wing
and Highcrest Keep loaded at editor startup respectively to rebuild Recast.
"""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_bellkeepers_undercroft import discovery, paved_material
from commission_crownfall_ruins import CROWN, fit, path_length, project
from commission_highcrest_castle import GAME_MODE, KIT, load, sign
from commission_highcrest_keep import KEEP
from commission_verdanth_underdeep_interiors import surface
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, WORLDS, place, tagged_start, travel_exit, wait_for_navigation, world_for


MAP = "/Game/Aetherbound/World/Eldervale/HighcrestCastle/ServiceWing/L_HighcrestServiceWing"
TITLE = "Highcrest Service Wing"
KEEP_GALLERY = "highcrest-keep.to-service-wing"
KEEP_COUNCIL = "highcrest-keep.to-service-stair"
WING_GALLERY = "highcrest-service-wing.to-gallery"
WING_COUNCIL = "highcrest-service-wing.to-council"
GALLERY_TAG = "HighcrestKeep.FromServiceWing"
COUNCIL_TAG = "HighcrestKeep.FromServiceStair"
WEST_TAG = "HighcrestServiceWing.FromGallery"
EAST_TAG = "HighcrestServiceWing.FromCouncil"
WEST = (-1135, 0, 0)
EAST = (2300, 0, 0)
WEST_START = (-784, 0, 0)
EAST_START = (1955, 0, 0)
GALLERY_DOOR = (705, -641, 0)
COUNCIL_DOOR = (912, -855, 0)
GALLERY_RETURN = (705, -268, 0)
COUNCIL_RETURN = (1285, -855, 0)
PREPARATION = (-510, 518, 0)
BUTTERY = (168, 474, 0)
LOWER = -96
ACCOUNT_DESK = (1330, 196, LOWER)
DOCKET = "highcrest-service-wing.stewards-docket"
ACCOUNT = "highcrest-service-wing.eclipse-ration-book"
NAV = unreal.WBLevelTools
HEARTHVALE = "/Game/Hearthvale/Meshes"


def block(label, material, at, size, *, collision=True, navigation=None, cutaway=False):
    actor = place(unreal.StaticMeshActor, label, unreal.Vector(*at), unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(load("/Engine/BasicShapes/Cube"))
    component.set_material(0, material)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    NAV.set_component_navigation(component, collision if navigation is None else navigation)
    if cutaway:
        component.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
        NAV.set_camera_occlusion_trace(component, True)
    return actor


def slab(label, material, x1, x2, y1, y2, height):
    return block(f"Service Wing {label}", material, ((x1+x2)/2, (y1+y2)/2, height-78),
                 (x2-x1, y2-y1, 156))


def wall(label, material, at, size):
    return block(f"Service Wing {label}", material, at, size, cutaway=True)


def prop(label, mesh, at, dimensions, *, yaw=0, solid=False):
    path = mesh if mesh.startswith("/Game/") else f"{HEARTHVALE}/{mesh}"
    actor = fit(f"Highcrest Service Wing {label}", path, at, dimensions, yaw=yaw, uniform=True)
    component = actor.static_mesh_component
    component.set_collision_profile_name("BlockAll" if solid else "NoCollision")
    NAV.set_component_navigation(component, solid)
    return actor


def top_of(actor):
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(actor.static_mesh_component)
    return center.z + extent.z


def lit(label, at, color, intensity, radius):
    actor = place(unreal.PointLight, f"Service Wing {label}", unreal.Vector(*at), unreal.Rotator())
    component = actor.get_editor_property("light_component")
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    red, green, blue = color
    component.set_editor_property("light_color", unreal.Color(r=red, g=green, b=blue, a=255))
    component.set_editor_property("cast_shadows", False)
    component.set_editor_property("intensity", float(intensity))
    component.set_editor_property("attenuation_radius", float(radius))
    return actor


def doorway(label, x, y, z, stone, trim, *, east_west=False, clear=244):
    """Make jambs and a lintel while keeping the playable opening clear."""
    for side in (-1, 1):
        offset = side * (clear/2+19)
        center = (x, y+offset, z+113) if east_west else (x+offset, y, z+113)
        size = (62, 38, 226) if east_west else (38, 62, 226)
        wall(f"{label} jamb {side}", trim, center, size)
    size = (72, clear+76, 71) if east_west else (clear+76, 72, 71)
    return wall(f"{label} lintel", stone, (x, y, z+261.5), size)


def shell_geometry(stone, trim, smooth, cobble):
    slab("passage flags", smooth, -1240, 540, -205, 205, 0)
    slab("kitchen cobbles", cobble, -850, -140, 205, 770, 0)
    slab("buttery flags", smooth, -140, 540, 205, 770, 0)
    for index in range(6):
        start = 540+index*63
        slab(f"cellar descent {index+1}", trim, start, start+63, -151, 151, -16*(index+1))
        start = 1640+index*52
        slab(f"council ascent {index+1}", trim, start, start+52, -151, 151, LOWER+16*(index+1))
    slab("cellar cobbles", cobble, 918, 1640, -337, 337, LOWER)
    slab("council landing", smooth, 1952, 2405, -205, 205, 0)

    cutaway_walls = []
    for label, at, size in (
        ("gallery door backing", (-1230, 0, 150), (45, 423, 300)),
        ("passage south", (-348, -211, 151), (1795, 48, 302)),
        ("passage west return", (-1046, 211, 151), (388, 47, 302)),
        ("kitchen west", (-851, 489, 158), (46, 560, 316)),
        ("kitchen and buttery rear", (-155, 764, 158), (1414, 49, 316)),
        ("kitchen and buttery dividing wall", (-141, 483, 158), (46, 568, 316)),
        ("buttery east", (541, 482, 158), (46, 564, 316)),
        ("kitchen passage left", (-746, 209, 151), (209, 44, 302)),
        ("between service openings", (-171, 209, 151), (427, 44, 302)),
        ("buttery passage right", (421, 209, 151), (238, 44, 302)),
        ("cellar north", (1280, 333, LOWER+151), (738, 48, 302)),
        ("cellar south", (1280, -333, LOWER+151), (738, 48, 302)),
        ("council door backing", (2397, 0, 150), (49, 437, 300)),
    ):
        if label in ("passage south", "kitchen passage left", "between service openings",
                     "buttery passage right", "cellar south"):
            x, y, z = at
            w, depth, height = size
            base = z - height/2
            wall(f"{label} plinth", stone, (x, y, base+26), (w, depth, 52))
            cutaway_walls.append(wall(label, stone, (x, y, z+26), (w, depth, height-52)))
        else:
            wall(label, stone, at, size)
    for side in (-1, 1):
        wall(f"cellar stair wall {side}", stone, (727, side*174, 100), (384, 47, 393))
        wall(f"cellar stair return {side}", stone, (924, side*244, LOWER+154), (48, 185, 308))
        wall(f"council stair return {side}", stone, (1637, side*244, LOWER+154), (48, 185, 308))
        wall(f"council stair wall {side}", stone, (1795, side*175, 105), (312, 47, 402))
        wall(f"council landing wall {side}", stone, (2170, side*211, 158), (459, 49, 316))

    doorway("gallery threshold", -1190, 0, 0, stone, trim, east_west=True)
    cutaway_walls.extend((
        doorway("kitchen opening", -514, 211, 0, stone, trim),
        doorway("buttery opening", 170, 211, 0, stone, trim),
    ))
    doorway("cellar panel", 536, 0, 0, stone, trim, east_west=True, clear=248)
    doorway("council threshold", 2358, 0, 0, stone, trim, east_west=True)
    # These pieces are visual overheads. The cutaway keeps the room usable from above.
    roofs = [
        block(f"Service Wing {label} roof", stone, at, size, collision=False)
        for label, at, size in (
            ("passage", (-348, 0, 323), (1794, 443, 41)),
            ("workrooms", (-156, 492, 335), (1420, 600, 45)),
            ("vault", (1280, 0, LOWER+323), (754, 714, 50)),
            ("stair west", (727, 0, 312), (404, 411, 43)),
            ("stair east", (1798, 0, 312), (340, 414, 43)),
            ("landing", (2180, 0, 324), (470, 442, 42)),
        )
    ]
    cutaway = place(unreal.ABFloorVisibilityVolume, "Service Wing overhead cutaway",
                    unreal.Vector(572, 185, 120), unreal.Rotator())
    cutaway.get_editor_property("bounds").set_box_extent(unreal.Vector(1880, 600, 480))
    floor = unreal.ABFloorVisibilityLevel()
    floor.set_editor_property("surface_height", 191.0)
    floor.set_editor_property("geometry", roofs + cutaway_walls)
    cutaway.set_editor_property("floors", [floor])


def furnish():
    ledger_mesh = "/Game/Crownfall/Assets/SmallAssets/SM_S_BookOfEddrick"
    prop("kitchen hearth", "Furniture/SM_Fireplace_A", (-689, 681, 0), (220, 137, 260), yaw=180, solid=True)
    prop("hearth kettle", "Kitchen/SM_Pot_Large_A", (-748, 587, 0), (66, 55, 56))
    prop("small cooking stove", "Kitchen/SM_Small_Stove_A", (-225, 671, 0), (96, 100, 112), solid=True)
    preparation = prop("preparation table", "Furniture/SM_Table_A", (-460, 640, 0), (228, 120, 99), yaw=90, solid=True)
    prep_height = top_of(preparation)
    for label, mesh, at, dims in (
        ("prep bowl", "Details/SM_DeepPlate_A", (-514, 649, prep_height), (48, 40, 13)),
        ("prep ladle", "Kitchen/SM_Ladle_A", (-471, 662, prep_height), (45, 24, 13)),
        ("steward's docket", ledger_mesh, (-414, 628, prep_height), (47, 43, 13)),
        ("peel basket", "Details/SM_Basket_A", (-194, 400, 0), (76, 64, 51)),
        ("kitchen wash pail", "Details/SM_Pot_Ground_A", (-805, 377, 0), (72, 65, 68)),
    ):
        prop(label, mesh, at, dims)
    prop("buttery cask rack", "Barrels/SM_Barrel_Rack", (365, 697, 0), (235, 130, 77), yaw=90, solid=True)
    prop("tapped small cask", "Barrels/SM_Barrel_A", (333, 601, 0), (132, 99, 115), solid=True)
    prop("buttery reserve cask", "Barrels/SM_Barrel_B", (459, 605, 0), (131, 101, 133), solid=True)
    prop("pantry dry rack", "Furniture/SM_Rack_A", (-60, 686, 0), (133, 105, 215), solid=True)
    bread = prop("bread sorting table", "Furniture/SM_Table_A", (140, 679, 0), (179, 101, 92), yaw=90, solid=True)
    prop("buttery linen basket", "Details/SM_Basket_Large_A", (113, 677, top_of(bread)), (65, 56, 40))
    prop("bread sorting plate", "Details/SM_Plate_A", (174, 660, top_of(bread)), (46, 37, 7))
    prop("stored grain sack", "Details/SM_Bag_A", (460, 493, 0), (86, 67, 78), yaw=83, solid=True)
    prop("serving bench", "Furniture/SM_Bench_A", (366, 320, 0), (148, 56, 62), yaw=90, solid=True)
    account = prop("cellar weight table", "Furniture/SM_Table_A", (1325, 254, LOWER), (221, 112, 93),
                   yaw=90, solid=True)
    prop("account book", ledger_mesh, (1318, 232, top_of(account)), (67, 49, 16), yaw=-10)
    prop("account lantern", "Details/SM_Lantern_b", (1394, 268, top_of(account)), (35, 39, 56))
    prop("account stool", "Furniture/SM_Chair_D", (1470, 274, LOWER), (68, 72, 105), yaw=180)
    prop("reserved fermenting cask", "Barrels/SM_Barrel_B", (1521, -245, LOWER), (120, 112, 134), solid=True)
    for index, (x, y) in enumerate(((1008, 263), (1118, 268), (1235, -258)), 1):
        prop(f"sealed provisions {index}", "Boxes/SM_Box_Wooden_A", (x, y, LOWER),
             (90, 75, 79), yaw=(-12 if index == 2 else 8), solid=True)

    for label, at, lampspot in (
        ("entry", (-1120, 174, 162), (-1105, 116, 206)),
        ("service opening", (-100, 175, 157), (-114, 113, 211)),
        ("buttery", (263, 717, 177), (253, 645, 228)),
        ("council stair", (2020, 173, 155), (2033, 119, 204)),
    ):
        prop(f"{label} sconce", "Candle/SM_Wallcandlestick_A", at, (52, 53, 65))
        lit(f"{label} candle", lampspot, (255, 206, 153), 82, 505)
    lit("kitchen hearth glow", (-689, 568, 105), (255, 153, 82), 74, 473)
    lit("kitchen preparation light", (-437, 430, 284), (246, 226, 197), 107, 620)
    lit("buttery overcast window", (100, 505, 290), (209, 220, 233), 82, 600)
    lit("passage lamp fill", (-475, -135, 259), (238, 223, 198), 91, 620)
    lit("cellar account table", (1330, 190, LOWER+235), (249, 221, 185), 86, 563)
    lit("cellar stair bounce", (948, 25, 118), (202, 212, 222), 79, 470)
    fire = place(unreal.NiagaraActor, "Service Wing hearth fire", unreal.Vector(-689, 653, 14), unreal.Rotator())
    fire.get_component_by_class(unreal.NiagaraComponent).set_asset(load("/Game/Crownfall/VFX/Systems/NS_Fire_System"))
    fire.set_actor_scale3d(unreal.Vector(0.20, 0.20, 0.20))


def camera_zone(label, at, extent, priority, *, pitch, distance):
    zone = place(unreal.ABCameraZone, f"Service Wing {label} camera", unreal.Vector(*at), unreal.Rotator())
    zone.set_editor_property("zone_id", f"highcrest-service-wing.{label}")
    zone.set_editor_property("priority", priority)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(yaw=73, pitch=pitch))
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("fov", 47.0)
    settings.set_editor_property("focus_height", 41.0)
    settings.set_editor_property("check_collision", False)
    zone.set_editor_property("local_settings", settings)


def panel(label, material, at, size, key):
    cover = block(f"{label} oak panel", material, at, size, navigation=False)
    state = place(unreal.ABDiscoveryPresentation, f"{label} reveal", unreal.Vector(*at), unreal.Rotator())
    state.set_editor_property("discovery_id", key)
    state.set_editor_property("before_discovery", [cover])
    state.set_editor_property("collision_before_discovery", [cover])
    return state


def threshold(label, identifier, title, map_path, tag, at, *, y_axis=False, required=None):
    gate = travel_exit(label, identifier, title, map_path, tag, unreal.Vector(*at))
    gate.get_editor_property("interaction_bounds").set_box_extent(
        unreal.Vector(133, 79, 119) if y_axis else unreal.Vector(78, 132, 119))
    if required:
        gate.set_editor_property("required_discovery", required)
        gate.set_editor_property("locked_message", unreal.Text("The stair latch is held by the keeper's account weight."))
    return gate


def shell():
    if not ASSETS.does_asset_exist(MAP) and not LEVELS.new_level(MAP, False):
        raise RuntimeError(f"Could not create {MAP}")
    world = world_for(MAP)
    world.get_world_settings().set_editor_property("default_game_mode", load(GAME_MODE).generated_class())
    stone_texture = "/Game/Hearthvale/Textures/Tiles/T_StoneWallBrick_Clean"
    stone = surface("M_HighcrestServiceStone", stone_texture+"_basecolor", stone_texture+"_normal", 276, .68)
    trim = load(f"{CROWN}/MI_Stone2")
    wood = load("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_A_Dark")
    repair_surfaces = os.environ.get("AB_REPAIR_SERVICE_SURFACES") == "1"
    shell_geometry(stone, trim, paved_material("Slabs", 280, repair=repair_surfaces),
                   paved_material("Cobble", 135, repair=repair_surfaces))
    furnish()
    camera_zone("passage", (-337, 5, 142), (954, 245, 450), 2, pitch=-49, distance=760)
    camera_zone("workrooms", (-151, 489, 147), (748, 298, 450), 6, pitch=-54, distance=758)
    camera_zone("cellar", (1350, 0, 110), (1052, 383, 450), 4, pitch=-54, distance=818)
    environment = place(unreal.ABEnvironmentController, "Service Wing sheltered clock", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("profile", profile)
    grade = place(unreal.PostProcessVolume, "Service Wing indoor exposure", unreal.Vector(), unreal.Rotator())
    grade.set_editor_property("unbound", True)
    settings = grade.get_editor_property("settings")
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", -1.15)
    grade.set_editor_property("settings", settings)

    panel("Service Wing hidden provisions stair", wood, (568, 0, 112), (18, 280, 224), DOCKET)
    panel("Service Wing council stair", wood, (2347, 0, 112), (18, 251, 224), ACCOUNT)
    discovery("Service Wing steward's docket", DOCKET, PREPARATION, "The steward's docket", "Read the steward's docket",
              "Carry the cooks' tally to the buttery. The narrow oak panel at the end of the passage hides steps "
              "down to the reserve stores. Pull the panel by the two iron studs.", TITLE)
    book = discovery("Service Wing ration book", ACCOUNT, ACCOUNT_DESK, "The eclipse ration book", "Open the ration book",
                     "For three dawns the kitchens worked by candlelight. The last page reserves bread and lantern oil "
                     "for the five warriors. The account weight beside the book releases the council stair.", TITLE)
    book.set_editor_property("required_discovery", DOCKET)
    tagged_start("Service Wing gallery arrival", WEST_TAG, unreal.Vector(*WEST_START)+CAPSULE_OFFSET, 0)
    tagged_start("Service Wing default arrival", "DefaultArrival", unreal.Vector(*WEST_START)+CAPSULE_OFFSET, 0)
    tagged_start("Service Wing council arrival", EAST_TAG, unreal.Vector(*EAST_START)+CAPSULE_OFFSET, 180)
    threshold("Service Wing door to the gallery", WING_GALLERY, "Keep Gallery", KEEP, GALLERY_TAG, WEST)
    threshold("Service Wing stair to the council", WING_COUNCIL, "Council Chamber", KEEP, COUNCIL_TAG, EAST, required=ACCOUNT)
    volume = place(unreal.NavMeshBoundsVolume, "Service Wing Recast", unreal.Vector(578, 174, 120), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(4030, 1510, 800)) or not LEVELS.save_current_level():
        raise RuntimeError("Could not save the Highcrest Service Wing shell")


def link_keep():
    """Reuse the Keep walls' existing actors and insert two framed doors."""
    stone = load(f"{KIT}/Materials/MI_bricks")
    trim = load(f"{KIT}/Materials/MI_wall")
    floor = load(f"{KIT}/Materials/MI_floor")
    wood = load("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_A_Dark")
    for label, at, size in (
        ("Keep Gallery South West", (287, -543, 85), (578, 58, 170)),
        ("Keep Gallery South Corridor Return", (949, -543, 85), (214, 58, 170)),
        ("Keep Council West", (1008, -1079, 189), (53, 172, 378)),
        ("Keep Council West North Return", (1008, -627, 189), (53, 212, 378)),
    ):
        block(f"Castle {label}", stone, at, size, cutaway=True)
        block(f"Castle {label} Molding", trim, (at[0], at[1], 10), (size[0]+6, size[1]+6, 20), collision=False)
    slab("gallery threshold extension", floor, 554, 857, -779, -543, 0)
    slab("council threshold extension", floor, 782, 1012, -1020, -699, 0)
    for x in (554, 857):
        wall(f"gallery vestibule return {x}", stone, (x, -661, 132), (44, 239, 264))
    for y in (-1020, -699):
        wall(f"council vestibule return {y}", stone, (892, y, 132), (235, 43, 264))
    wall("gallery vestibule backing", stone, (705, -770, 132), (340, 46, 264))
    wall("council vestibule backing", stone, (790, -855, 132), (47, 337, 264))
    doorway("gallery service arch", 705, -550, 0, stone, trim, clear=224)
    doorway("council service arch", 1008, -855, 0, stone, trim, east_west=True, clear=224)
    panel("Keep council shortcut", wood, (978, -855, 112), (18, 250, 224), ACCOUNT)
    sign("Kitchen service sign", "Kitchen and buttery", (705, -530, 280), 90, 28)
    lit("gallery threshold lamp", (706, -610, 201), (248, 214, 171), 90, 455)
    threshold("Keep gallery entrance to service wing", KEEP_GALLERY, TITLE, MAP, WEST_TAG, GALLERY_DOOR, y_axis=True)
    threshold("Keep council entrance to service stair", KEEP_COUNCIL, "Service Stair", MAP, EAST_TAG,
              COUNCIL_DOOR, required=ACCOUNT)
    tagged_start("Keep gallery return from service wing", GALLERY_TAG, unreal.Vector(*GALLERY_RETURN)+CAPSULE_OFFSET, 90)
    tagged_start("Keep council return from service stair", COUNCIL_TAG, unreal.Vector(*COUNCIL_RETURN)+CAPSULE_OFFSET, 0)


def commission(stage):
    if stage == "shell":
        shell()
        return
    world = WORLDS.get_editor_world()
    expected = MAP if stage == "inner" else KEEP
    if stage not in ("inner", "outer") or world.get_path_name().split(".", 1)[0] != expected:
        raise RuntimeError(f"Expected {expected} open for service wing stage {stage}")
    if stage == "inner":
        volume_name, start = "Service Wing Recast", WEST_START
        points = (WEST, PREPARATION, BUTTERY, ACCOUNT_DESK, EAST_START, EAST)
    else:
        link_keep()
        volume_name, start = "Keep Navigation", GALLERY_RETURN
        points = (GALLERY_DOOR, COUNCIL_RETURN, COUNCIL_DOOR)
    yield from wait_for_navigation(world)
    volume = next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == volume_name)
    tiles, projected = NAV.build_navigation_for_start(volume, unreal.Vector(*start)+CAPSULE_OFFSET)
    if not tiles or not projected:
        raise RuntimeError(f"No usable Recast mesh after building {expected}")
    yield from wait_for_navigation(world)
    origin = project(world, start)
    routes = [path_length(world, origin, project(world, destination)) for destination in points]
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save navigation for {expected}")
    unreal.log(f"AB_HIGHCREST_SERVICE_WING_RECAST {stage} tiles={tiles} routes_cm={routes}")


if __name__ == "__main__":
    stage = os.environ["AB_HIGHCREST_SERVICE_STAGE"]
    task = commission(stage)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if task.gi_running:
            return
        try:
            next(task)
            return
        except StopIteration:
            unreal.log(f"AB_HIGHCREST_SERVICE_WING_AUTHORED {stage}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(callback)
        unreal.SystemLibrary.quit_editor()

    callback = unreal.register_slate_post_tick_callback(tick)
