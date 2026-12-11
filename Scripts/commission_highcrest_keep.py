"""Build the sheltered Highcrest Keep and connect it to the Castle rampart."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_highcrest_castle import CASTLE, GAME_MODE, KIT, RAMP_HEIGHT, block, load, prop, sign
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start, travel_exit,
    validate_route, wait_for_navigation, world_for,
)

KEEP = "/Game/Aetherbound/World/Eldervale/HighcrestCastle/Keep/L_HighcrestKeep"
CASTLE_RETURN = "highcrest-keep.to-castle"
KEEP_ENTRANCE = "highcrest-castle.to-keep"
CASTLE_ARRIVAL = "HighcrestCastle.FromKeep"
KEEP_ARRIVAL = "HighcrestKeep.FromCastle"
ARCHIVE = (1510, 835, 0)
DAIS_HEIGHT = 68
GALLERY = (635, -10, 0)
NORTH_DOOR = (862, 605, 0)
ARCHIVE_EXIT = (1880, 586, 0)
DAIS = (2455, 0, DAIS_HEIGHT)
COUNCIL_ROOM = (1700, -761, 0)
COUNCIL_EXIT = (1262, -608, 0)
LOOP = (GALLERY, NORTH_DOOR, ARCHIVE, ARCHIVE_EXIT, DAIS, COUNCIL_ROOM, COUNCIL_EXIT, GALLERY)


def wall(name, cube, stone, detail, x, y, width, depth, height):
    piece = block(f"Keep {name}", cube, stone, (x, y, height/2), (width, depth, height))
    mesh = piece.static_mesh_component
    mesh.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
    unreal.WBLevelTools.set_camera_occlusion_trace(mesh, True)
    # A separate floor-height molding remains in the view when the wall cuts away.
    block(f"Keep {name} Molding", cube, detail, (x, y, 10), (width+6, depth+6, 20), collision=False)


def build_shell(cube, floor, limestone, detail):
    for name, position, size in (
        ("Vestibule Floor", (-414, 0, -65), (850, 650, 130)),
        ("Gallery Floor", (1425, 0, -65), (2880, 1110, 130)),
        ("Archive Floor", (1368, 833, -65), (1580, 675, 130)),
        ("Council Floor", (1730, -824, -65), (1450, 668, 130)),
    ):
        block(f"Keep {name}", cube, floor, position, size)

    for name, x, y, width, depth, height in (
        ("Vestibule West", -821, 0, 56, 660, 420),
        ("Vestibule South", -421, -318, 806, 52, 148),
        ("Vestibule North", -421, 318, 806, 52, 410),
        ("Gallery Entry South", 0, -433, 72, 237, 534),
        ("Gallery Entry North", 0, 433, 72, 237, 534),
        ("Gallery North West", 333, 547, 680, 55, 500),
        ("Gallery North Stacks", 1375, 547, 610, 50, 425),
        ("Gallery North East", 2477, 547, 820, 55, 500),
        ("Gallery South West", 527, -543, 1058, 58, 170),
        ("Gallery South Council", 1710, -542, 635, 58, 154),
        ("Gallery South East", 2618, -543, 479, 59, 160),
        ("Gallery East", 2841, 0, 55, 1120, 543),
        ("Archive West", 582, 845, 55, 620, 436),
        ("Archive North", 1368, 1149, 1625, 54, 458),
        ("Archive East", 2150, 834, 54, 633, 418),
        ("Council West", 1008, -846, 53, 638, 378),
        ("Council South", 1730, -1140, 1450, 56, 156),
        ("Council East", 2447, -844, 54, 641, 386),
    ):
        wall(name, cube, limestone, detail, x, y, width, depth, height)

    # Four broad treads lead to the dais without requiring a jump or mantle.
    for index in range(4):
        top = 17 * (index+1)
        block(f"Keep Dais Step {index+1}", cube, detail, (2190+44*index, 0, top/2),
              (44, 484, top))
    block("Keep Dais", cube, detail, (2588, 0, DAIS_HEIGHT/2), (542, 684, DAIS_HEIGHT))
    block("Keep Throne Plinth", cube, detail, (2710, 0, DAIS_HEIGHT+31), (220, 235, 62))


def furnish(cube, wood, trim):
    stone_pier = load(f"{KIT}/Meshes/Pillar/SM_pillar_02")
    banner = load(f"{KIT}/Meshes/Flags/SM_flag_02")
    carpet = load("/Game/Hearthvale/Material/Instances/MI_Carpets_A")
    prop("Keep Court Arch", load("/Game/Crownfall/Assets/NaveAssets/SM_S_ArchDoorV1"),
         (-22, 0, 0), (96, 660, 470), 90)
    block("Keep Parade Runner", cube, carpet, (1125, 0, 1.1), (1940, 302, 2.0), collision=False)
    block("Keep Dais Runner", cube, carpet, (2487, 0, DAIS_HEIGHT+1.1), (275, 218, 2.0), collision=False)
    block("Keep Archive Rug", cube, carpet, (1460, 869, 1.1), (573, 339, 2.0), collision=False)
    block("Keep Council Rug", cube, carpet, (1730, -793, 1.1), (835, 442, 2.0), collision=False)
    for index, x in enumerate((342, 1170, 1665, 2305), 1):
        prop(f"Keep Long Gallery Pier {index}", stone_pier, (x, 510, 0), (106, 102, 415))
    for name, position in (
        ("Archive", (1363, 518, 119)),
        ("Dais North", (2799, 385, 168)),
        ("Dais South", (2799, -385, 168)),
    ):
        size = (172, 42, 280) if name == "Archive" else (42, 175, 338)
        prop(f"Keep {name} Banner", banner, position, size, 90 if name == "Archive" else 0)

    chair = load("/Game/Hearthvale/Meshes/Furniture/SM_armchair_fireplace_A")
    prop("Keep High Seat", chair, (2682, 0, DAIS_HEIGHT+62), (104, 125, 170), 180)
    lantern = load("/Game/Crownfall/Assets/ChandeliersSet/SM_S_ChandelierStanding")
    for side, y in (("North", 1), ("South", -1)):
        prop(f"Keep Dais {side} Candelabrum", lantern, (2535, y*296, DAIS_HEIGHT), (105, 108, 179))

    shelf = load("/Game/Hearthvale/Meshes/Furniture/SM_Wall_Shelf_A")
    book = load("/Game/Hearthvale/Meshes/Details/SM_Book_e")
    table = load("/Game/Hearthvale/Meshes/Furniture/SM_Table_A")
    paper = load("/Game/Hearthvale/Meshes/Details/SM_Paper_Pin_A")
    candle = load("/Game/Hearthvale/Meshes/Candle/SM_Candle_1")
    for index, x in enumerate((717, 962, 1207, 1817, 2061), 1):
        prop(f"Keep Archive Shelf {index}", shelf, (x, 1095, 0), (204, 91, 220))
        for item, (dx, z) in enumerate(((-47, 178), (20, 117), (64, 65)), 1):
            prop(f"Keep Archive Book {index} {item}", book, (x+dx, 1068, z), (42, 36, 13))
    prop("Keep Archivist Writing Desk", table, (1510, 1009, 0), (255, 123, 94))
    block("Keep Writing Desk Collision", cube, wood, (1510, 1009, 47), (231, 100, 94)).set_actor_hidden_in_game(True)
    prop("Keep Archive Manuscript", book, (1505, 987, 97), (65, 43, 12))
    prop("Keep Scribe's Note", paper, (1450, 1000, 97), (42, 38, 2))
    prop("Keep Desk Candle", candle, (1602, 1008, 94), (27, 27, 35))
    prop("Keep Council Table", table, (1855, -912, 0), (332, 150, 104))
    block("Keep Council Table Collision", cube, wood, (1855, -912, 52), (311, 132, 104)).set_actor_hidden_in_game(True)
    prop("Keep Council Map", paper, (1850, -901, 105), (137, 99, 4))
    prop("Keep Council Candle", candle, (1960, -933, 104), (30, 30, 34))
    prop("Keep Council Standing Candle", lantern, (2265, -1022, 0), (83, 86, 142))
    prop("Keep Council Bench", chair, (1285, -1019, 0), (92, 107, 118))
    block("Keep Archive Desk Plinth", cube, trim, (1510, 1010, 3), (291, 141, 6), collision=False)

    sign("Keep Arrival Inscription", "Highcrest Keep", (-74, 0, 361), 180, size=45)
    sign("Keep Castle Door", "Castle Rampart", (-792, 0, 214), 180, size=31)
    sign("Keep Archive Inscription", "Royal Archive", (1485, 1110, 269), 270, size=37)
    sign("Keep Council Inscription", "Council Chamber", (1864, -1085, 199), 90, size=35)


def lighting_and_views():
    for name, position, tint, strength, radius in (
        ("Entry Candlelight", (-445, -15, 269), (255, 179, 102), 430, 718),
        ("Gallery Fill West", (555, -369, 471), (255, 223, 186), 1250, 1150),
        ("Gallery Fill East", (1600, -220, 530), (255, 227, 184), 1460, 1200),
        ("Dais Candlelight", (2462, -118, 358), (255, 193, 114), 530, 720),
        ("Dais Rim", (2700, 390, 478), (187, 205, 250), 780, 970),
        ("Archive Warm Desk", (1490, 927, 322), (255, 186, 104), 520, 740),
        ("Archive Window Fill", (1110, 1014, 463), (161, 194, 230), 1100, 820),
        ("Council Fill", (1810, -903, 427), (241, 202, 151), 830, 920),
    ):
        actor = place(unreal.PointLight, f"Keep {name}", unreal.Vector(*position), unreal.Rotator())
        point = actor.get_component_by_class(unreal.PointLightComponent)
        point.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        point.set_editor_property("intensity", strength)
        point.set_editor_property("light_color", unreal.Color(*tint, 255))
        point.set_editor_property("attenuation_radius", radius)
        point.set_editor_property("cast_shadows", False)

    camera_type = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    for name, position, bounds, yaw, pitch, distance, fov, priority in (
        ("Gate", (-443, 0, 190), (475, 400, 620), 30, -40, 710, 45, 3),
        ("Gallery", (1320, 0, 250), (1520, 575, 700), 62, -46, 945, 51, 1),
        ("Archive", (1380, 839, 220), (808, 315, 625), 100, -53, 710, 45, 3),
        ("Dais", (2524, 0, 220), (420, 478, 625), 32, -41, 835, 47, 2),
        ("Council", (1710, -807, 220), (772, 321, 610), -72, -50, 690, 45, 3),
    ):
        camera = place(camera_type, f"Keep {name} Camera", unreal.Vector(*position), unreal.Rotator())
        camera.set_editor_property("zone_id", f"highcrest_keep.{name.lower()}")
        camera.set_editor_property("priority", priority)
        camera.get_editor_property("bounds").set_box_extent(unreal.Vector(*bounds))
        settings = camera.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("fov", float(fov))
        settings.set_editor_property("focus_height", 32.0)
        settings.set_editor_property("check_collision", False)
        camera.set_editor_property("local_settings", settings)

    environment_type = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    environment = place(environment_type, "Keep Regional Clock", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("profile", profile)


def validate_loop(world):
    nav = unreal.WBLevelTools
    projected = []
    for point in LOOP:
        sample = unreal.Vector(*point)
        result = nav.project_navigation_point(world, sample, NAV_EXTENT)
        if result is None or abs(result.z-sample.z) > 26 or (result-sample).length2d() > 45:
            raise RuntimeError(f"Keep navigation missed its intended floor at {point}")
        projected.append(result)

    lengths = []
    for start, goal in zip(projected, projected[1:]):
        path = nav.find_navigation_path(world, start, goal)
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"Keep route is disconnected from {start} to {goal}")
        lengths.append(round(path.get_path_length()))
    return lengths


def link_castle():
    world = world_for(CASTLE)
    yield from wait_for_navigation(world)
    starts = {str(actor.get_editor_property("player_start_tag")): actor
              for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)}
    arrival = tagged_start("Castle Arrival from Keep", CASTLE_ARRIVAL,
                           unreal.Vector(3245, 180, RAMP_HEIGHT) + CAPSULE_OFFSET, 180)
    door = travel_exit("Castle Gate to Highcrest Keep", KEEP_ENTRANCE, "Highcrest Keep", KEEP, KEEP_ARRIVAL,
                       unreal.Vector(3650, 0, RAMP_HEIGHT))
    return validate_route(world, starts["DefaultArrival"], door, arrival, starts["HighcrestCastle.FromHighcrest"])


def commission():
    if not ASSETS.does_asset_exist(CASTLE):
        raise RuntimeError("Commission Highcrest Castle before its keep")
    if not ASSETS.does_asset_exist(KEEP) and not LEVELS.new_level(KEEP, False):
        raise RuntimeError(f"Could not create {KEEP}")
    world = world_for(KEEP)
    world.get_world_settings().set_editor_property("default_game_mode", load(GAME_MODE).generated_class())
    cube = load("/Engine/BasicShapes/Cube")
    floor = load(f"{KIT}/Materials/MI_floor")
    limestone = load(f"{KIT}/Materials/MI_bricks")
    trim = load(f"{KIT}/Materials/MI_wall")
    wood = load("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_A_Dark")
    build_shell(cube, floor, limestone, trim)
    furnish(cube, wood, trim)
    lighting_and_views()
    from commission_highcrest_service_wing import MAP as SERVICE_WING, link_keep
    if ASSETS.does_asset_exist(SERVICE_WING):
        link_keep()
    default = tagged_start("Keep Default Arrival", "DefaultArrival", unreal.Vector(-212, -108, 0) + CAPSULE_OFFSET, 0)
    arrival = tagged_start("Keep Arrival from Castle", KEEP_ARRIVAL, unreal.Vector(-185, 105, 0) + CAPSULE_OFFSET, 0)
    door = travel_exit("Keep Gate to Castle Rampart", CASTLE_RETURN, "Castle Rampart", CASTLE, CASTLE_ARRIVAL,
                       unreal.Vector(-697, 0, 0))
    bounds = place(unreal.NavMeshBoundsVolume, "Keep Navigation", unreal.Vector(1025, 0, 158), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(bounds, unreal.Vector(3890, 2480, 1050)):
        raise RuntimeError("Could not set the Keep navigation bounds")
    yield from wait_for_navigation(world)
    tiles, on_nav = unreal.WBLevelTools.build_navigation_for_start(bounds, default.get_actor_location())
    if not tiles or not on_nav:
        raise RuntimeError("Highcrest Keep did not build Recast navigation")
    lengths = validate_loop(world)
    returned = validate_route(world, default, door, arrival)
    connected = yield from link_castle()
    folder = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    folder.mkdir(parents=True, exist_ok=True)
    report = {"map": KEEP, "nav_tiles": tiles, "loop_legs_cm": lengths, "archive_floor_cm": ARCHIVE,
              "dais_rise_cm": DAIS_HEIGHT, "return": returned, "castle": connected}
    (folder / "HighcrestKeepCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_KEEP_COMMISSION_OK {report}")


def main():
    operation = commission()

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

    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
