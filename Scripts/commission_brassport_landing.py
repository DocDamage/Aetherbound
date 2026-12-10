"""Commission Brassport's airship berth, workers' concourse and café in Ironreach."""

from functools import cache
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start,
    travel_exit, validate_route, wait_for_navigation, world_for,
)


BRASSPORT = "/Game/Aetherbound/World/Ironreach/Brassport/L_BrassportLanding"
STATION = "/Game/Aetherbound/World/Eldervale/ZeppelinStation/L_ZeppelinStation"
MARKET = "/Game/Aetherbound/World/Ironreach/RivetMarket/L_RivetMarket"
BOILER_TUNNELS = "/Game/Aetherbound/World/Ironreach/BoilerTunnels/L_BoilerTunnels"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
ZEPPELIN = "/Game/Steampunk_Zepline_Station"
STATION_MESH = f"{ZEPPELIN}/Meshes"
STATION_MATERIAL = f"{ZEPPELIN}/Materials/Materials_instances"
CAFE = "/Game/Steampunk_Cafe"
CAFE_MESH = f"{CAFE}/Meshes"
BOARDING_GATE = (-1680, 0, 432)
ARRIVAL = (-1330, 0, 432)
GANGWAY = ((-668, 0, 400), (-373, 0, 224), (30, 0, 0))
CAFE_DOOR = (925, 516, 0)
LEDGER = (1085, 865, 0)
DISCOVERY_ID = "ironreach.brassport.boiler-log"
EXIT_ID = "brassport.to-zeppelin-station"
RETURN_TAG = "ZeppelinStation.FromIronreach"
ARRIVAL_TAG = "Brassport.FromEldervale"
FREIGHT_THRESHOLD = (2160, -270, 0)
FREIGHT_ARRIVAL = (1790, -270, 0)
SERVICE_THRESHOLD = (687, -1290, -108)
SERVICE_ARRIVAL = (687, -945, -108)
PRESSURE_DISCOVERY = "ironreach.boiler-tunnels.pressure-restored"


@cache
def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Brassport could not load {path}")
    return result


def native(name):
    result = unreal.load_class(None, f"/Script/Aetherbound.{name}")
    if not result:
        raise RuntimeError(f"Brassport could not find {name}")
    return result


def surface(name, material, center, size, *, pitch=0, yaw=0, collision=True, hidden=False):
    actor = place(unreal.StaticMeshActor, f"Brassport {name}", unreal.Vector(*center),
                  unreal.Rotator(pitch=pitch, yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset("/Engine/BasicShapes/Cube"))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    actor.set_actor_scale3d(unreal.Vector(*size) / 100)
    actor.set_actor_hidden_in_game(hidden)
    component.set_material(0, material)
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor


def prop(name, mesh, origin, size, yaw=0):
    actor = place(unreal.StaticMeshActor, f"Brassport {name}", unreal.Vector(*origin), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(mesh))
    component.set_collision_profile_name("NoCollision")
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    swaps = yaw % 180 == 90
    x_extent, y_extent = (extent.y, extent.x) if swaps else (extent.x, extent.y)
    width, depth = (size[1], size[0]) if swaps else size[:2]
    actor.set_actor_scale3d(unreal.Vector(width / (2 * x_extent), depth / (2 * y_extent), size[2] / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*origin) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    unreal.WBLevelTools.set_component_navigation(component, False)
    return actor


def text(name, title, position, size):
    actor = place(unreal.TextRenderActor, f"Brassport {name}", unreal.Vector(*position), unreal.Rotator(yaw=-90))
    lettering = actor.get_editor_property("text_render")
    lettering.set_text(unreal.Text(title))
    lettering.set_world_size(size)
    lettering.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    lettering.set_text_render_color(unreal.Color(r=240, g=225, b=191, a=255))


def sign(name, title, x, y, z, width, size):
    surface(f"{name} Backing", asset(f"{STATION_MATERIAL}/MI_Metal_03"), (x, y, z),
            (width, 12, size * 1.85), collision=False)
    text(name, title, (x, y - 10, z + size * .52), size)


def lamp(name, position, intensity, radius):
    actor = place(unreal.PointLight, f"Brassport {name}", unreal.Vector(*position), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", intensity)
    light.set_editor_property("attenuation_radius", radius)
    light.set_editor_property("light_color", unreal.Color(r=255, g=187, b=119, a=255))
    light.set_editor_property("cast_shadows", False)


def gantry_and_concourse(chapter_links):
    structure = asset(f"{STATION_MATERIAL}/MI_Metal_03")
    concrete = asset(f"{STATION_MATERIAL}/MI_Concreate_Floor_02")
    tread = asset(f"{STATION_MATERIAL}/MI_Stair_Concreate_01")
    bronze = asset(f"{STATION_MATERIAL}/MI_Bronze_01")
    masonry = asset(f"{STATION_MATERIAL}/MI_Brick_01")
    prop("Docked Airship", f"{STATION_MESH}/interior_Set/SM_Airship_01", (-2065, 865, 350), (1740, 850, 550))
    surface("Gantry Floor", concrete, (-1295, 0, 403), (1150, 468, 58))
    surface("Gantry Steel Fascia", structure, (-1295, 0, 379), (1153, 474, 33), collision=False)
    surface("Concourse Flagstones", concrete, (823, -60, -37), (1650, 1120, 74))
    surface("Concourse Foundation", masonry, (812, -60, -133), (1655, 1120, 165), collision=False)
    for side in (-1, 1):
        y = side * 224
        surface(f"Gantry Guard {side}", structure, (-1295, y, 491), (1150, 18, 118), hidden=True)
        for i, x in enumerate((-1760, -1540, -1320, -1100, -880), 1):
            prop(f"Gantry Railing {side}/{i}", f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A",
                 (x, y, 432), (221, 32, 106))
        for i, x in enumerate((-1760, -1280, -820), 1):
            prop(f"Steel Derrick Leg {side}/{i}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                 (x, y, -895), (91, 93, 1302))
        for i, x in enumerate((-608, -454, -300, -146), 1):
            z = 432 - (x + 720) * .6
            surface(f"Stair Rail Upright {side}/{i}", bronze, (x, side * 207, z + 45),
                    (18, 19, 98), collision=False)
        slope = -math.degrees(math.atan2(432, 720))
        surface(f"Stair Rail Top {side}", bronze, (-360, side * 207, 317), (840, 16, 16),
                pitch=slope, collision=False)
        surface(f"Stair Rail Guard {side}", structure, (-360, side * 219, 271), (840, 18, 112),
                pitch=slope, hidden=True)
    surface("Gantry End Safety Rail Collision", structure, (-1859, 0, 485), (20, 461, 106), hidden=True)
    prop("Gantry End Safety Rail", f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A",
         (-1859, 0, 432), (27, 453, 111), 90)
    angle = math.atan2(432, 720)
    pitch = -math.degrees(angle)
    thickness = 34
    surface("Gantry Cargo Ramp", tread, (-360 - thickness * math.sin(angle) / 2, 0,
                                        216 - thickness * math.cos(angle) / 2), (853, 438, thickness), pitch=pitch)
    for i in range(12):
        x = -684 + 59 * i
        top = 432 - (x + 720) * .6
        surface(f"Gantry Ramp Grip {i + 1:02}", bronze, (x, 0, top + 1), (7, 402, 2),
                pitch=pitch, collision=False)
    surface("Gantry Ramp Central Stringer", structure, (-349, 0, 159), (859, 256, 62), pitch=pitch, collision=False)

    for side in (-1, 1):
        y = side * 166
        upright = prop(f"Boarding Gate Post {side}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                       (BOARDING_GATE[0], y, 432), (69, 62, 318))
        upright.set_editor_property("tags", ["Brassport.BoardingGate.Post"])
        surface(f"Boarding Gate Post Collision {side}", structure, (BOARDING_GATE[0], y, 582), (60, 57, 300), hidden=True)
        prop(f"Boarding Lamp {side}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01",
             (BOARDING_GATE[0] + 27, y - 14, 567), (47, 39, 78))
        lamp(f"Boarding Lamp Spill {side}", (BOARDING_GATE[0] + 42, y, 616), 6, 260)
    lintel = surface("Boarding Gate Lintel", structure, (BOARDING_GATE[0], 0, 737), (64, 395, 53), collision=False)
    lintel.set_editor_property("tags", ["Brassport.BoardingGate.Lintel"])
    prop("Airship Berth Brace", f"{STATION_MESH}/Modular/SM_Large_Metal_Bridge_End_01_A",
         (-1820, 350, 367), (158, 293, 72), 90)
    sign("Boarding Placard", "Eldervale berths", -1505, -204, 582, 259, 25)

    for i, x in enumerate((143, 412, 687, 950, 1220, 1490), 1):
        if chapter_links and i == 3:
            rail = next((actor for actor in ACTORS.get_all_level_actors()
                         if actor.get_actor_label() == "Brassport Concourse South Guard 3"), None)
            if rail:
                ACTORS.destroy_actor(rail)
            continue
        prop(f"Concourse South Guard {i}", f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A",
             (x, -605, 0), (267, 28, 106))
    south_rail = ((276, -605, 53), (528, 21, 106)) if chapter_links else ((832, -605, 53), (1640, 21, 106))
    surface("Concourse South Guard Collision", structure, *south_rail, hidden=True)
    east_rail = (1640, 206, 30, 584, 90) if chapter_links else (1640, -60, 30, 1114, 90)
    for i, (x, y, width, depth, yaw) in enumerate((east_rail, (236, 479, 447, 29, 0)), 1):
        prop(f"Concourse Rim {i}", f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A", (x, y, 0),
             (width, depth, 107), yaw)
        surface(f"Concourse Rim Collision {i}", structure, (x, y, 51), (width, depth, 106), hidden=True)
    for i, (x, y) in enumerate(((326, 345), (582, 345), (1235, -399), (1470, -395)), 1):
        prop(f"Shift Bench {i}", f"{STATION_MESH}/Props/SM_Station_Bench_02_A", (x, y, 0), (175, 63, 91))
    prop("Freight Cart", f"{STATION_MESH}/interior_Set/SM_Cart_01", (181, -405, 0), (171, 128, 124))
    prop("Pressure Regulator", f"{STATION_MESH}/interior_Set/SM_Gear_Machine_01", (123, 369, 0), (160, 111, 230))
    prop("Timetable", f"{STATION_MESH}/Props/SM_Small_Ticket_Tower_01_A", (1378, -196, 0), (132, 135, 242))
    sign("Concourse Placard", "Brassport Landing", 552, 445, 203, 322, 29)


def chapter_entrance(label, message, threshold, order, materials):
    stone, steel, bronze = materials
    x, y, z = threshold
    east = order == "east"
    for side in (-1, 1):
        jamb = (x, y + side * 150, z + 134) if east else (x + side * 150, y, z + 134)
        surface(f"{label} Stone Post {side}", stone, jamb, (78, 47, 268) if east else (47, 78, 268))
        metal = (x - 47, y + side * 149, z + 131) if east else (x + side * 149, y + 47, z + 131)
        surface(f"{label} Bronze Trim {side}", bronze, metal, (22, 29, 256) if east else (29, 22, 256),
                collision=False)
        light = (x - 83, y + side * 171, z + 205) if east else (x + side * 171, y + 83, z + 205)
        lamp(f"{label} Lamp {side}", light, 7, 340)
    surface(f"{label} Steel Lintel", steel, (x, y, z + 277), (91, 349, 47) if east else (349, 91, 47))
    panel = (x + 90, y, z + 132) if east else (x, y - 90, z + 132)
    surface(f"{label} Recessed Door Stop", steel, panel, (29, 349, 264) if east else (349, 29, 264))
    front = (x + 70, y, z) if east else (x, y - 70, z)
    prop(f"{label} Fitted Door", f"{STATION_MESH}/interior_Set/SM_Main_Door_Gate_01", front,
         (31, 252, 251) if east else (252, 31, 251), 90 if east else 0)
    plaque = (x - 52, y, z + 271) if east else (x, y + 52, z + 271)
    surface(f"{label} Plaque", bronze, plaque, (13, 271, 40) if east else (271, 13, 40), collision=False)
    inscription = (x - 60, y, z + 280) if east else (x, y + 60, z + 280)
    actor = place(unreal.TextRenderActor, f"Brassport {label} Sign", unreal.Vector(*inscription),
                  unreal.Rotator(yaw=180 if east else 90))
    lettering = actor.get_editor_property("text_render")
    lettering.set_text(unreal.Text(message))
    lettering.set_world_size(18)
    lettering.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    lettering.set_text_render_color(unreal.Color(r=247, g=230, b=196, a=255))


def chapter_connections():
    stone = asset(f"{STATION_MATERIAL}/MI_Brick_01")
    steel = asset(f"{STATION_MATERIAL}/MI_Metal_03")
    bronze = asset(f"{STATION_MATERIAL}/MI_Bronze_01")
    paving = asset(f"{STATION_MATERIAL}/MI_Concreate_Floor_02")
    tread = asset(f"{STATION_MATERIAL}/MI_Stair_Concreate_01")
    surface("Freight Apron", paving, (1935, -270, -43), (755, 570, 86))
    for edge in (-545, 6):
        surface(f"Freight Apron Rail {edge}", steel, (1939, edge, 44), (706, 39, 112))
    surface("South Freight Yard Boundary", stone, (1642, -573, 52), (46, 78, 108))
    surface("Freight Support Wall", stone, (1950, -534, -127), (720, 104, 168), collision=False)
    chapter_entrance("Freight Gate", "RIVET MARKET", FREIGHT_THRESHOLD, "east", (stone, steel, bronze))

    surface("Maintenance Remaining Concourse Guard", steel, (1238, -605, 53), (826, 21, 106), hidden=True)
    surface("Maintenance Stair Approach", paving, (687, -629, -35), (283, 52, 70))
    for i in range(6):
        top = -18 * (i + 1)
        y = -651 - 44 * (i + .5)
        surface(f"Maintenance Stair Tread {i + 1}", tread, (687, y, (top - 145) / 2),
                (282, 45, top + 145))
    surface("Maintenance Lower Landing", paving, (687, -1151, -149), (322, 478, 82))
    for side in (-1, 1):
        surface(f"Maintenance Lower Rail {side}", stone, (687 + side * 165, -1144, -62),
                (34, 456, 101))
        surface(f"Maintenance Stair Sidewall {side}", stone, (687 + side * 151, -785, 2),
                (32, 274, 253))
    chapter_entrance("Maintenance Door", "BOILER TUNNELS", SERVICE_THRESHOLD, "south", (stone, steel, bronze))

    added = []
    for label, exit_id, destination, path, target_tag, start_tag, threshold, inward, yaw in (
        ("Freight Gate", "brassport.to-rivet-market", "Rivet Market", MARKET, "RivetMarket.FromBrassport",
         "Brassport.FromRivetMarket", FREIGHT_THRESHOLD, FREIGHT_ARRIVAL, 180),
        ("Maintenance Door", "brassport.to-boiler-tunnels", "Boiler Tunnels", BOILER_TUNNELS,
         "BoilerTunnels.FromBrassport", "Brassport.FromBoilerTunnels", SERVICE_THRESHOLD, SERVICE_ARRIVAL, 90),
    ):
        gate = travel_exit(f"Brassport {label} Travel", exit_id, destination, path, target_tag, unreal.Vector(*threshold))
        gate.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
        gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(85, 132, 115))
        arrival = tagged_start(f"Brassport {label} Return", start_tag, unreal.Vector(*inward) + CAPSULE_OFFSET, yaw)
        if exit_id == "brassport.to-boiler-tunnels":
            gate.set_editor_property("required_discovery", PRESSURE_DISCOVERY)
            gate.set_editor_property("locked_message", unreal.Text("Restore boiler pressure to open the maintenance shortcut."))
        added.append((gate, arrival))
    return added


def cafe_and_skyline():
    brick = asset(f"{CAFE}/Materials/MI_Brick_01")
    wood = asset(f"{CAFE}/Materials/MI_Wooden_Floor_01_A")
    steel = asset(f"{STATION_MATERIAL}/MI_Metal_03")
    x, y, _ = CAFE_DOOR
    surface("Café Floor", wood, (980, 895, -23), (1060, 809, 46))
    surface("Café Rear Wall", brick, (980, 1293, 165), (1060, 40, 330))
    for i, edge in enumerate((451, 1510), 1):
        surface(f"Café Sidewall {i}", brick, (edge, 902, 154), (41, 787, 308))
    for i, (cx, width) in enumerate(((606, 307), (1304, 414)), 1):
        surface(f"Café Front Window Base {i}", brick, (cx, y, 52), (width, 52, 104))
        prop(f"Café Front Window {i}", f"{CAFE_MESH}/Modular/SM_Cafe_Window_Wall_01_A",
             (cx, y, 99), (width, 48, 229))
    frame = prop("Open Café Doorframe", f"{CAFE_MESH}/Modular/SM_Main_Door_Frame_01_A",
                 (x, y, 0), (345, 64, 283))
    frame.set_editor_property("tags", ["Brassport.Cafe.Doorway"])
    for side in (-1, 1):
        surface(f"Café Doorpost Collision {side}", steel, (x + side * 157, y, 128),
                (34, 65, 255), hidden=True)
    roof = prop("Café Rear Clerestory", f"{CAFE_MESH}/Modular/SM_Cafe_Roof_01_A",
                (980, 1183, 314), (1125, 305, 119))
    roof.static_mesh_component.set_editor_property("component_tags", ["AB.Occlusion.Roof"])
    unreal.WBLevelTools.set_camera_occlusion_trace(roof.static_mesh_component, True)
    sign("Café Hanging Sign", "Boiler Room Café", x, y - 49, 317, 346, 31)
    prop("Café Counter", f"{CAFE_MESH}/Modular/SM_Cafe_Bar_Table_02_A", (1030, 1112, 0), (701, 115, 113))
    surface("Counter Collision", wood, (1027, 1112, 47), (681, 94, 95), hidden=True)
    for i, (name, mesh, cx, cy, size) in enumerate((
        ("Espresso Machine", "SM_Espresso_Machine_01_A", 845, 1108, (142, 84, 77)),
        ("Pressure Boiler", "SM_Espresso_Boiler_01_A", 1034, 1102, (95, 74, 112)),
        ("Register", "SM_Cash_Register_01_A", 1204, 1107, (70, 63, 50)),
        ("Coffee Cups", "SM_Cup_With_Coffee_01_A", 1321, 1111, (32, 29, 25)),
    ), 1):
        prop(f"{name} {i}", f"{CAFE_MESH}/Props/{mesh}", (cx, cy, 113), size)
    for i, (cx, cy) in enumerate(((606, 768), (1355, 776)), 1):
        prop(f"Café Service Table {i}", f"{CAFE_MESH}/Props/SM_Table_01_A", (cx, cy, 0), (126, 107, 79))
        surface(f"Café Table Collision {i}", wood, (cx, cy, 36), (104, 91, 71), hidden=True)
        prop(f"Café Service Chair {i}", f"{CAFE_MESH}/Props/SM_Chair_01_A", (cx, cy + 106, 0), (61, 67, 96), 0)
    prop("Café Rear Clock", f"{CAFE_MESH}/Props/SM_Large_Clock_01_A", (946, 1260, 182), (196, 25, 190))
    prop("Café Ledger Desk", f"{CAFE_MESH}/Props/SM_Table_01_A", (1089, 976, 0), (139, 91, 77))
    prop("Open Boiler Log", f"{CAFE_MESH}/Props/SM_Book_Opened_01_A", (1091, 965, 77), (51, 44, 9))
    surface("Ledger Desk Collision", wood, (1090, 975, 37), (133, 80, 74), hidden=True)
    lamp("Café Front Warm Fill", (925, 741, 276), 9, 472)
    lamp("Café Counter Warm Fill", (1130, 1082, 270), 7, 474)

    ground = asset(f"{STATION_MATERIAL}/MI_Cliff_02_A")
    surface("Lower Industrial Basin", ground, (0, 750, -973), (15600, 11800, 162), collision=False)
    for i, (cx, cy, size) in enumerate(((-2320, -1070, (1780, 1400, 522)), (-1030, -1470, (1630, 1350, 435)),
                                        (450, -1510, (1700, 1470, 495)), (2070, -1000, (1380, 1390, 597)),
                                        (-2960, 1240, (1400, 1830, 949)), (3190, 1140, (1610, 1630, 864))), 1):
        prop(f"Basin Rock Shelf {i}", f"{STATION_MESH}/Nature/SM_Cliff_0{1 + i % 3}_A",
             (cx, cy, -980), size, 90 * (i % 4))
    for side in (-1, 1):
        for i, cx in enumerate((270, 1020, 1530), 1):
            cy = -60 + side * 465
            surface(f"Concourse Foundation Pillar {side}/{i}", brick, (cx, cy, -469), (133, 131, 872), collision=False)
    for i, (cx, cy, width, height) in enumerate(((-1300, 1360, 1230, 842), (-165, 1360, 1290, 900),
                                                (1120, 1450, 1330, 927), (2170, 1210, 1470, 872)), 1):
        prop(f"Cinderside Bluff {i}", f"{STATION_MESH}/Nature/SM_Cliff_0{1 + i % 3}_A",
             (cx, cy, -1104), (width, 920, height), 90 * (i % 4))
    for i, xpos in enumerate((-252, 249, 705, 1239, 1780), 1):
        height = 417 + i * 103 % 430
        roof_z = -522 + height
        surface(f"Skyline Storehouse {i}", brick, (xpos, 2350, (roof_z - 905) / 2), (494, 428, roof_z + 905),
                collision=False)
        prop(f"Skyline Storehouse Roof {i}", f"{STATION_MESH}/Modular/SM_Clock_Tower_Roof_01_A",
             (xpos, 2350, roof_z - 9), (525, 461, 243))
        surface(f"Skyline Chimney {i}", steel, (xpos + 148, 2354, roof_z + 176), (79, 85, 292), collision=False)

    marker = place(native("ABDiscoveryMarker"), "Brassport Boiler Log", unreal.Vector(*LEDGER) + CAPSULE_OFFSET,
                   unreal.Rotator())
    marker.set_editor_property("discovery_id", DISCOVERY_ID)
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("Boiler log"))
    entry.set_editor_property("location", unreal.Text("Brassport Landing"))
    entry.set_editor_property("details", unreal.Text("The dockhands mark a safe landing with two short whistles. "
                                                     "On the night the sun went dark, every ship heard the signal "
                                                     "before anyone had reached the gantry."))
    marker.set_editor_property("entry", entry)


def lighting_and_camera(chapter_links):
    sun = place(unreal.DirectionalLight, "Brassport Daylight", unreal.Vector(0, 0, 700),
                unreal.Rotator(pitch=-45, yaw=-36))
    sun_component = sun.get_editor_property("light_component")
    sun_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sun_component.set_editor_property("intensity", 4.3)
    sun_component.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Brassport Sky Fill", unreal.Vector(0, 0, 700), unreal.Rotator())
    sky_component = sky.get_editor_property("light_component")
    sky_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_component.set_editor_property("real_time_capture", True)
    sky_component.set_editor_property("intensity", 1.13)
    fog = place(unreal.ExponentialHeightFog, "Brassport Distance Haze", unreal.Vector(0, 0, -165), unreal.Rotator())
    fog.get_editor_property("component").set_editor_property("start_distance", 1080)
    fog.get_editor_property("component").set_editor_property("fog_max_opacity", .30)
    place(unreal.SkyAtmosphere, "Brassport Atmosphere", unreal.Vector(), unreal.Rotator())
    environment = place(native("ABEnvironmentController"), "Brassport Regional Weather", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 701)
    profile.set_editor_property("first_morning", unreal.ABWeather.CLEAR)
    profile.set_editor_property("mist_chance", .27)
    profile.set_editor_property("rain_chance", .18)
    profile.set_editor_property("clear_fog", .008)
    profile.set_editor_property("day_tint", unreal.LinearColor(1.0, .966, .91, 1.0))
    environment.set_editor_property("profile", profile)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("sun", sun)
    environment.set_editor_property("skylight", sky)
    environment.set_editor_property("fog", fog)
    zone_type = native("ABCameraZone")
    zones = (
        ("Berths", (-1250, 0, 489), (660, 488, 450), 2, 69, -35, 1260),
        ("Stair", (-360, 0, 220), (435, 435, 530), 3, 94, -39, 1160),
        ("Concourse", (810, -70, 115), (850, 560, 360), 1, 84, -42, 1240),
        ("Café", (982, 898, 118), (567, 366, 410), 4, 93, -39, 990),
    )
    if chapter_links:
        zones += (
            ("Freight", (1890, -270, 127), (477, 352, 430), 3, 12, -43, 1040),
            ("Maintenance", (687, -975, 40), (235, 408, 395), 3, -76, -44, 975),
        )
    for label, xyz, extent, priority, azimuth, pitch, distance in zones:
        zone = place(zone_type, f"Brassport {label} Camera", unreal.Vector(*xyz), unreal.Rotator())
        zone.set_editor_property("zone_id", "ironreach.brassport." + label.lower().replace("é", "e"))
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=azimuth))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("focus_height", 41.0)
        settings.set_editor_property("fov", 52.0)
        zone.set_editor_property("local_settings", settings)


def report_walk(world, start):
    nav = unreal.WBLevelTools
    last = nav.project_navigation_point(world, start.get_actor_location(), NAV_EXTENT)
    walk = {}
    if last is None:
        raise RuntimeError("Brassport arrival missed Recast")
    for name, point in zip(("ramp_head", "ramp_midpoint", "ramp_foot", "concourse", "cafe_door", "boiler_log"),
                           (*GANGWAY, (680, 8, 0), CAFE_DOOR, LEDGER), strict=True):
        marker = unreal.Vector(*point)
        target = nav.project_navigation_point(world, marker + CAPSULE_OFFSET, NAV_EXTENT)
        route = nav.find_navigation_path(world, last, target) if target is not None else None
        distance = route.get_path_length() if route else None
        if (target is None or abs(target.z - marker.z) > 45 or (target - marker).length2d() > 48 or not route
                or not route.is_valid() or route.is_partial() or distance > 1.32 * (target - last).length()):
            raise RuntimeError(f"No direct Brassport approach to {name} from {last}. "
                               f"Projected {target}, path {distance}, partial {route.is_partial() if route else None}")
        walk[name] = {"path_cm": round(distance, 2), "floor_cm": [target.x, target.y, target.z]}
        last = target
    return walk


def commission():
    if not ASSETS.does_asset_exist(BRASSPORT) and not LEVELS.new_level(BRASSPORT, False):
        raise RuntimeError("Could not create Brassport Landing")
    world = world_for(BRASSPORT)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    chapter_links = ASSETS.does_asset_exist(MARKET) and ASSETS.does_asset_exist(BOILER_TUNNELS)
    gantry_and_concourse(chapter_links)
    cafe_and_skyline()
    lighting_and_camera(chapter_links)
    added = chapter_connections() if chapter_links else []
    initial = tagged_start("Brassport Default Arrival", "DefaultArrival", unreal.Vector(-1131, 86, 432) + CAPSULE_OFFSET, 0)
    start = tagged_start("Brassport Arrival from Eldervale", ARRIVAL_TAG, unreal.Vector(*ARRIVAL) + CAPSULE_OFFSET, 0)
    gate = travel_exit("Brassport Eldervale Boarding Gate", EXIT_ID, "Eldervale Zeppelin Station",
                       STATION, RETURN_TAG, unreal.Vector(*BOARDING_GATE))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(76, 133, 121))
    nav_center = unreal.Vector(0, 75 if chapter_links else 260, 180)
    nav_size = unreal.Vector(5500, 3400, 1230) if chapter_links else unreal.Vector(4860, 2630, 1230)
    volume = place(unreal.NavMeshBoundsVolume, "Brassport Route Navigation", nav_center, unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, nav_size):
        raise RuntimeError("Could not configure the Brassport Recast volume")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, start.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Recast did not cover Brassport's airship arrival")
    yield
    report = {"route": validate_route(world, initial, gate, start, save=False), "nav_tiles": tiles,
              "discovery_id": DISCOVERY_ID, "walk": report_walk(world, start),
              "chapter_links": [validate_route(world, initial, entry, arrival, start, save=False)
                                for entry, arrival in added]}
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save Brassport Landing")
    out = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport" / "BrassportLandingCommission.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_BRASSPORT_COMMISSION_OK {report}")


def main():
    operation = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_delta):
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


if __name__ == "__main__":
    main()
