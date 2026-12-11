"""Build the loading shed, clerk's office and concealed records room.

After commissioning Brassport Landing, run with AB_FREIGHT_STAGE=shell, then
use the new freight map as the editor startup map for inner. Use Brassport
Landing as the startup map for outer.
"""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_bellkeepers_undercroft import discovery
from commission_brassport_landing import BRASSPORT, CAFE_MESH, GAME_MODE, STATION_MATERIAL, STATION_MESH, asset, lamp, prop, surface
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, WORLDS, place, tagged_start, travel_exit, wait_for_navigation, world_for


MAP = "/Game/Aetherbound/World/Ironreach/FreightOffice/L_BrassportFreightOffice"
TITLE = "Brassport Freight Office"
OFFICE = "BrassportFreightOffice.FromLanding"
LANDING = "Brassport.FromFreightOffice"
OUTER_EXIT = "brassport.to-freight-office"
INNER_EXIT = "freight-office.to-brassport"
MANIFEST = "ironreach.brassport.unmarked-consignment"
RECORDS = "ironreach.brassport.sealed-dispatches"
LOFT_NOTE = "ironreach.brassport.held-dispatches"
OUTER_ARRIVAL = (1940, 148, 0)
OUTER_DOOR = (1940, 426, 0)
INNER_ARRIVAL = (-580, -622, 0)
INNER_DOOR = (-580, -924, 0)
DESK = (-659, -265, 0)
ARCHIVE = (-821, 643, 0)
RAIL = (849, 417, -34)
LOFT_DOOR = (154, 1126, 0)
LOFT_NOTE_POINT = (367, 1744, 220)
LOFT_LADDER = (481, 1402, 0)
LOFT_LADDER_HALF_WIDTH = 40
LOFT_HANDRAIL_EXTENSION = 102
LOFT_LEDGE = (-142, 1450, 220)
NAV = unreal.WBLevelTools
HALL = "/Game/Hearthvale/Meshes"


def panel(name, material, at, dims, *, camera_wall=False, collision=True):
    actor = surface(f"Freight Office {name}", asset(f"{STATION_MATERIAL}/{material}"), at, dims,
                    collision=collision)
    if camera_wall:
        component = actor.static_mesh_component
        component.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
        NAV.set_camera_occlusion_trace(component, True)
    return actor


def slab(name, material, x0, x1, y0, y1, height):
    return panel(name, material, ((x0+x1)/2, (y0+y1)/2, height-41), (x1-x0, y1-y0, 82))


def furnishing(name, path, location, size, rotation=0, *, solid=False):
    actor = prop(f"Freight Office {name}", path, location, size, rotation)
    if solid:
        component = actor.static_mesh_component
        component.set_collision_profile_name("BlockAll")
        NAV.set_component_navigation(component, True)
    return actor


def camera(label, key, at, bounds, yaw, distance, priority):
    zone = place(unreal.ABCameraZone, f"Brassport Freight Office {label} Camera", unreal.Vector(*at), unreal.Rotator())
    zone.set_editor_property("zone_id", f"ironreach.freight-office.{key}")
    zone.set_editor_property("priority", priority)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*bounds))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-47, yaw=yaw))
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("fov", 48.0)
    settings.set_editor_property("focus_height", 43.0)
    settings.set_editor_property("check_collision", False)
    zone.set_editor_property("local_settings", settings)


def light(label, at, rgb, strength, radius, *, specular=1.0):
    lamp(f"Freight Office {label}", at, strength, radius)
    component = actor("Brassport Freight Office " + label).get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    component.set_editor_property("specular_scale", specular)


def actor(label):
    return next(item for item in ACTORS.get_all_level_actors() if item.get_actor_label() == label)


def loading_hall():
    brick, steel, timber = "MI_Brick_02", "MI_Metal_03", "MI_Wooden_Floor_01"
    slab("raised handling platform", timber, -1080, 535, -961, 930, 0)
    slab("officer's floor", "MI_Wooden_Floor_02", -1028, -357, -514, 209, 2)
    slab("rail bed", "MI_Concreate_Floor_02", 654, 1080, -946, 927, -34)
    for depth, x in enumerate((535, 594), 1):
        slab(f"loading tread {depth}", "MI_Stair_Concreate_01", x, x+60, -942, 929, -17*depth)
    for x in (747, 985):
        panel(f"rail {x}", steel, (x, -9, -30), (11, 1820, 11), collision=False)
    for y in range(-835, 840, 130):
        panel(f"rail sleeper {y}", timber, (866, y, -34), (365, 29, 10), collision=False)
    panel("weighbridge deck", steel, (861, -368, -34), (360, 275, 17), collision=False)

    panel("long brick wall -1070", brick, (-1070, 0, 221), (48, 1890, 442), camera_wall=True)
    panel("long brick wall 1067", brick, (1067, 0, 18), (48, 1890, 102))
    panel("track camera-side upper wall", brick, (1067, 0, 254), (48, 1890, 370), camera_wall=True)
    panel("far brick wall", brick, (-637, 927, 220), (886, 57, 446), camera_wall=True)
    panel("far brick east return", brick, (776, 927, 220), (608, 57, 446), camera_wall=True)
    panel("loft passage lintel", steel, (138, 927, 389), (670, 78, 107), camera_wall=True)
    for x, width in ((-912, 315), (348, 1444)):
        panel(f"entry wall {x}", brick, (x, -940, 217), (width, 64, 434), camera_wall=True)
    panel("entry header", steel, (-581, -940, 362), (350, 76, 155), camera_wall=True)
    for x in (-758, -401):
        furnishing(f"entry frame {x}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                   (x, -931, 0), (51, 69, 314))
    covers = []
    lamp_posts = (-710, -290, 155, 595)
    for previous, current in zip((-513, 81, 540), lamp_posts):
        for kind in ("lamp", "glow"):
            previous_label = f"Brassport Freight Office track inspection {kind} {previous}"
            existing = next((item for item in ACTORS.get_all_level_actors() if item.get_actor_label() == previous_label), None)
            if existing:
                existing.set_actor_label(f"Brassport Freight Office track inspection {kind} {current}")
    for y in lamp_posts:
        covers.append(panel(f"roof tie {y}", steel, (0, y, 393), (2180, 27, 46), collision=False))
        for x in (-1041, 1042):
            furnishing(f"wall pier {x} {y}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                       (x, y, 0 if x < 0 else -34), (42, 51, 400))
    for y in (-688, -165, 366):
        furnishing(f"cargo pendant {y}", f"{STATION_MESH}/interior_Set/SM_Hanging_Light_01",
                   (280, y, 310), (73, 73, 100))
        light(f"cargo pendant glow {y}", (280, y, 302), (239, 217, 181), 40, 680)
    for y in (-710, -290, 155, 595):
        furnishing(f"track inspection lamp {y}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01",
                   (1037, y, 151), (27, 48, 80), 90)
        light(f"track inspection glow {y}", (963, y, 208), (204, 218, 232), 34, 610)
    for name, x, y, shape in (("crating bench", 373, 762, (178, 91, 96)),
                              ("inspection cage", 334, 549, (160, 132, 147)),
                              ("incoming crates", 302, -390, (149, 101, 98))):
        mesh = "SM_Box_Wooden_Metal_Cage_A" if name == "inspection cage" else "SM_Box_Wooden_A"
        furnishing(name, f"{HALL}/Boxes/{mesh}", (x, y, 0), shape, solid=True)
    furnishing("empty freight trolley", f"{STATION_MESH}/interior_Set/SM_Cart_02",
               (855, 736, -34), (274, 212, 128), 90, solid=True)
    furnishing("weighbridge indicator", f"{STATION_MESH}/interior_Set/SM_Gear_Machine_02",
               (1021, -353, -34), (70, 126, 135))
    light("light spilling through entry", (-552, -754, 273), (183, 206, 240), 44, 550)
    return covers


def office_and_records(covers):
    brick, steel, bronze = "MI_Brick_02", "MI_Metal_03", "MI_Bronze_01"
    panel("office back partition", brick, (-709, 211, 145), (682, 31, 290), camera_wall=True)
    panel("office front partition", brick, (-709, -513, 145), (682, 31, 290), camera_wall=True)
    for y, width in ((-451, 124), (54, 327)):
        panel(f"office side partition {y}", brick, (-352, y, 145), (36, width, 290), camera_wall=True)
    panel("office doorway header", bronze, (-352, -246, 268), (42, 285, 42), camera_wall=True)
    desk = furnishing("manifest desk", f"{STATION_MESH}/interior_Set/SM_Table_01",
                      (-843, -258, 2), (185, 109, 98), 90, solid=True)
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(desk.static_mesh_component)
    height = center.z + extent.z
    furnishing("manifest book", f"{CAFE_MESH}/Props/SM_Book_Opened_01_A",
               (center.x+19, center.y-23, height), (50, 36, 7), 10)
    furnishing("manifest lamp", f"{CAFE_MESH}/Props/SM_Table_Lamp_01_A",
               (center.x-28, center.y+56, height), (38, 34, 67))
    furnishing("clerk chair", f"{CAFE_MESH}/Props/SM_Chair_01_A", (-984, -254, 2), (75, 77, 115), 90, solid=True)
    furnishing("dispatch cupboard", f"{STATION_MESH}/interior_Set/SM_Cupboard_01",
               (-920, 141, 2), (179, 83, 184), solid=True)
    furnishing("waiting bench", f"{STATION_MESH}/Props/SM_Station_Bench_02_A", (-389, -14, 2), (66, 155, 81), 90, solid=True)
    light("clerk light", (-795, -180, 242), (241, 213, 168), 28, 590)
    light("clerk reflected light", (-558, -429, 261), (205, 222, 239), 17, 540)

    discovery("Brassport unmarked manifest", MANIFEST, DESK, "The Unmarked Consignment", "Read the freight manifest",
              "The dispatch ledger skips directly from berth eight to ten. A note in the margin says to turn the "
              "freight key twice at the north wall. The iron shutter unlatches as you set the key down.", TITLE)
    panel("records south wall", brick, (-805, 414, 150), (505, 47, 300), camera_wall=True)
    for y, width in ((474, 91), (848, 153)):
        panel(f"records east wall {y}", brick, (-553, y, 146), (48, width, 292), camera_wall=True)
    panel("records doorway head", steel, (-553, 649, 282), (57, 265, 48), camera_wall=True)
    gate = panel("unmarked iron shutter", steel, (-553, 649, 135), (42, 259, 270))
    NAV.set_component_navigation(gate.static_mesh_component, False)
    latch = panel("records shutter latch", bronze, (-527, 612, 108), (15, 31, 15), collision=False)
    opened = panel("raised iron shutter", steel, (-552, 650, 324), (58, 260, 44), collision=False)
    opened.set_actor_hidden_in_game(True)
    state = place(unreal.ABDiscoveryPresentation, "Brassport Freight Office manifest shutter state",
                  unreal.Vector(-553, 649, 0), unreal.Rotator())
    state.set_editor_property("discovery_id", MANIFEST)
    state.set_editor_property("before_discovery", [gate, latch])
    state.set_editor_property("after_discovery", [opened])
    state.set_editor_property("collision_before_discovery", [gate])

    furnishing("sealed ledgers shelf", f"{STATION_MESH}/interior_Set/SM_Cupboard_02",
               (-947, 807, 0), (139, 93, 191), solid=True)
    furnishing("sealed crate", f"{HALL}/Boxes/SM_Box_Wooden_B", (-932, 539, 0), (100, 103, 90), solid=True)
    record = discovery("Brassport hidden dispatches", RECORDS, ARCHIVE, "The Ninth Berth Dispatches",
                       "Read the sealed dispatches", "Dispatches from the first night of the eclipse record all five "
                       "warehouses reporting the same empty shipment. Its next destination was entered as the Meridian "
                       "Observatory, with the receiving clerk's signature struck through.", TITLE)
    record.set_editor_property("required_discovery", MANIFEST)
    light("records lamp", (-896, 732, 243), (234, 199, 152), 25, 460)

    covers += [panel("office roof", steel, (-703, -151, 305), (735, 757, 42), collision=False),
               panel("records roof", steel, (-802, 669, 309), (555, 534, 44), collision=False),
               panel("shed roof", steel, (0, 0, 450), (2190, 1940, 49), collision=False)]
    for cover in covers:
        cover.static_mesh_component.set_cast_shadow(False)
    volume = place(unreal.ABFloorVisibilityVolume, "Brassport Freight Office roof cutaway",
                   unreal.Vector(0, 419, 110), unreal.Rotator())
    volume.get_editor_property("bounds").set_box_extent(unreal.Vector(1135, 1420, 575))
    floor = unreal.ABFloorVisibilityLevel()
    floor.set_editor_property("surface_height", 160.0)
    floor.set_editor_property("geometry", covers)
    volume.set_editor_property("floors", [floor])


def dispatch_loft():
    brick, steel, timber = "MI_Brick_02", "MI_Metal_03", "MI_Wooden_Floor_01"
    slab("loft receiving floor", "MI_Concreate_Floor_02", -542, 653, 924, 1908, 0)
    slab("loft sorting deck", timber, -540, 652, 1450, 1908, 220)
    panel("loft retaining face", brick, (56, 1548, 80), (1192, 196, 160))
    for x in (-527, 642):
        panel(f"loft side wall {x}", brick, (x, 1418, 243), (37, 975, 486), camera_wall=True)
    panel("loft back wall", brick, (55, 1874, 249), (1176, 54, 498), camera_wall=True)
    panel("loft loading edge", steel, (-142, 1457, 213), (548, 14, 14), collision=False)
    panel("loft ladder edge", steel, (481, 1457, 213), (135, 14, 14), collision=False)
    guard = panel("loft closed edge guard", steel, (209, 1468, 270), (133, 18, 100))
    guard.set_actor_hidden_in_game(True)
    for x in (149, 209, 269):
        panel(f"loft guard post {x}", steel, (x, 1468, 270), (10, 14, 100), collision=False)
    for height in (265, 315):
        panel(f"loft guard rail {height}", steel, (209, 1468, height), (130, 10, 8), collision=False)
    rail_height = 220 + LOFT_HANDRAIL_EXTENSION
    for x in (LOFT_LADDER[0] - LOFT_LADDER_HALF_WIDTH, LOFT_LADDER[0] + LOFT_LADDER_HALF_WIDTH):
        panel(f"loft ladder stile {x}", steel, (x, 1444, rail_height / 2), (12, 12, rail_height))
    for height in range(14, 220, 32):
        panel(f"loft ladder rung {height}", steel, (481, 1444, height), (80, 10, 8), collision=False)

    ladder = place(unreal.ABTraversalLadder, "Brassport Dispatch Loft Service Ladder",
                   unreal.Vector(*LOFT_LADDER), unreal.Rotator(yaw=90))
    ladder.set_editor_property("rise", 220.0)
    ladder.set_editor_property("upper_landing_distance", 132.0)
    ladder.set_editor_property("half_grip_width", float(LOFT_LADDER_HALF_WIDTH))
    ladder.set_editor_property("handrail_extension", float(LOFT_HANDRAIL_EXTENSION))
    ledge = place(unreal.ABClimbableLedge, "Brassport Dispatch Loft Loading Ledge",
                  unreal.Vector(*LOFT_LEDGE), unreal.Rotator(yaw=90))
    ledge.set_editor_property("half_width", 258.0)
    ledge.set_editor_property("landing_depth", 96.0)
    furnishing("loft dispatch table", f"{STATION_MESH}/interior_Set/SM_Table_01", (392, 1813, 220),
               (178, 77, 92), solid=True)
    furnishing("loft unclaimed crates", f"{HALL}/Boxes/SM_Box_Wooden_A", (-350, 1733, 220),
               (160, 110, 89), solid=True)
    furnishing("loft handcart", f"{STATION_MESH}/interior_Set/SM_Cart_01", (-381, 1188, 0),
               (164, 126, 112), solid=True)
    discovery("Brassport held dispatches", LOFT_NOTE, LOFT_NOTE_POINT, "Held Dispatches",
              "Check the held post", "Invoices still carry the names of porters who never returned after the eclipse. "
              "The last clerk left their wages in the pay office downstairs and waited through the final night.", TITLE)
    for x in (-323, 404):
        furnishing(f"loft wall light {x}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01",
                   (x, 1828, 328), (54, 48, 84))
        light(f"loft glow {x}", (x, 1695, 391), (238, 222, 192), 25, 685, specular=0.38)
    light("loft receiving light", (73, 1164, 334), (214, 221, 235), 28, 739, specular=0.45)
    camera("Dispatch Loft", "loft", (56, 1432, 185), (648, 500, 497), 69, 1150, 8)


def build_shell():
    if not ASSETS.does_asset_exist(MAP) and not LEVELS.new_level(MAP, False):
        raise RuntimeError("Could not create the freight office")
    world = world_for(MAP)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    office_and_records(loading_hall())
    dispatch_loft()
    weather = place(unreal.ABEnvironmentController, "Brassport Freight Office sheltered profile",
                    unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    weather.set_editor_property("use_custom_profile", True)
    weather.set_editor_property("profile", profile)
    camera("Loading Hall", "hall", (0, 0, 100), (1100, 968, 450), -91, 1370, 4)
    camera("Rail Lane", "rail", (842, 0, 77), (228, 930, 416), -18, 1190, 5)
    camera("Clerk", "clerk", (-763, -238, 100), (322, 316, 390), -129, 945, 6)
    camera("Records", "records", (-802, 674, 100), (270, 239, 390), -119, 885, 7)
    tagged_start("Brassport Freight Office arrival from landing", OFFICE, unreal.Vector(*INNER_ARRIVAL) + CAPSULE_OFFSET, 90)
    tagged_start("Brassport Freight Office default arrival", "DefaultArrival", unreal.Vector(*INNER_ARRIVAL) + CAPSULE_OFFSET, 90)
    exit_actor = travel_exit("Brassport Freight Office exit to landing", INNER_EXIT, "Brassport Landing",
                             BRASSPORT, LANDING, unreal.Vector(*INNER_DOOR))
    exit_actor.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(151, 71, 118))
    volume = place(unreal.NavMeshBoundsVolume, "Brassport Freight Office Recast", unreal.Vector(0, 447, 214), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(2420, 3100, 1000)) or not LEVELS.save_current_level():
        raise RuntimeError("Could not save the freight office shell")
    return {"map": MAP}


def outer_link():
    brick, steel = "MI_Brick_02", "MI_Metal_03"
    surface("Freight Apron Rail 6", asset(f"{STATION_MATERIAL}/{steel}"), (1675, 6, 44), (178, 39, 112))
    surface("Freight Apron Rail Office Return", asset(f"{STATION_MATERIAL}/{steel}"), (2204, 6, 44), (176, 39, 112))
    slab("approach gantry", "MI_Concreate_Floor_02", 1748, 2130, -14, 507, 0)
    for x in (1757, 2124):
        panel(f"gantry handrail {x}", steel, (x, 253, 52), (21, 484, 104))
        furnishing(f"landing lamp {x}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01",
                   (x+18 if x < 1940 else x-18, 455, 180), (48, 38, 77))
    for x in (1748, 2131):
        panel(f"outer stone pier {x}", brick, (x, 449, 145), (92, 108, 290))
    panel("outer header", steel, (1940, 449, 303), (456, 104, 58))
    panel("outer door stop", brick, (1940, 495, 151), (398, 29, 302))
    panel("loading shed north footing", brick, (1940, 665, -43), (520, 374, 108), collision=False)
    for x in (1700, 2180):
        panel(f"loading shed return {x}", brick, (x, 671, 164), (57, 408, 385))
    panel("loading shed rear wall", brick, (1940, 859, 163), (516, 58, 386))
    panel("loading shed exterior roof", steel, (1940, 656, 372), (565, 458, 42), collision=False)
    furnishing("closed exterior panel", f"{STATION_MESH}/interior_Set/SM_Main_Door_Gate_01",
               (1940, 468, 0), (288, 33, 263))
    sign = place(unreal.TextRenderActor, "Brassport Freight Office outer sign", unreal.Vector(1940, 389, 314),
                 unreal.Rotator(yaw=-90))
    characters = sign.get_editor_property("text_render")
    characters.set_text(unreal.Text("FREIGHT OFFICE"))
    characters.set_world_size(20)
    characters.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    camera("Apron approach", "approach", (1938, 219, 122), (224, 290, 390), 38, 1100, 5)
    outer = travel_exit("Brassport Freight Office entry from landing", OUTER_EXIT, TITLE, MAP, OFFICE,
                        unreal.Vector(*OUTER_DOOR))
    outer.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(144, 73, 118))
    tagged_start("Brassport arrival from freight office", LANDING, unreal.Vector(*OUTER_ARRIVAL) + CAPSULE_OFFSET, -90)


def build(stage):
    if stage == "shell":
        return build_shell()
    is_inner = stage == "inner"
    world = WORLDS.get_editor_world()
    expected = MAP if is_inner else BRASSPORT
    if world.get_path_name().split(".", 1)[0] != expected:
        raise RuntimeError(f"Start the editor on {expected} for {stage}")
    yield from wait_for_navigation(world)
    if is_inner:
        volume = actor("Brassport Freight Office Recast")
        arrival, destinations = INNER_ARRIVAL, (DESK, RAIL, ARCHIVE, LOFT_DOOR, INNER_DOOR)
    else:
        outer_link()
        volume = actor("Brassport Route Navigation")
        arrival, destinations = OUTER_ARRIVAL, (OUTER_DOOR, (1790, -270, 0), (1577, -272, 0))
        yield
    total, projected = NAV.build_navigation_for_start(volume, unreal.Vector(*arrival) + CAPSULE_OFFSET)
    if not total or not projected:
        raise RuntimeError(f"Recast missed {stage} arrival")
    points = [NAV.project_navigation_point(world, unreal.Vector(*at), unreal.Vector(55, 55, 70))
              for at in (arrival, *destinations)]
    if any(point is None for point in points):
        raise RuntimeError(f"Recast missed {stage} control points: {points}")
    lengths = []
    for point in points[1:]:
        route = NAV.find_navigation_path(world, points[0], point)
        if not route or not route.is_valid() or route.is_partial():
            raise RuntimeError(f"Freight office route failed at {point}")
        lengths.append(round(route.get_path_length()))
    if is_inner and NAV.project_navigation_point(world, unreal.Vector(*LOFT_NOTE_POINT), unreal.Vector(43, 43, 43)) is None:
        raise RuntimeError("Recast missed the loft walkway")
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {stage} map")
    return {"tiles": total, "routes_cm": lengths}


def main():
    stage = os.environ.get("AB_FREIGHT_STAGE", "shell")
    task = build(stage)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if task.gi_running:
            return
        try:
            next(task)
            return
        except StopIteration as done:
            unreal.log(f"AB_FREIGHT_OFFICE_OK {stage} {done.value}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
