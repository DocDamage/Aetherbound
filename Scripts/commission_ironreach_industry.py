"""Build Rivet Market's workers' street and the Ironreach Foundry route."""

from dataclasses import dataclass
from functools import cache
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start, travel_exit,
    validate_route, wait_for_navigation, world_for,
)


IRONREACH = "/Game/Aetherbound/World/Ironreach"
BRASSPORT = f"{IRONREACH}/Brassport/L_BrassportLanding"
MARKET = f"{IRONREACH}/RivetMarket/L_RivetMarket"
FOUNDRY = f"{IRONREACH}/Foundry/L_IronreachFoundry"
TUNNELS = f"{IRONREACH}/BoilerTunnels/L_BoilerTunnels"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
STATION = "/Game/Steampunk_Zepline_Station"
STATION_MESH = f"{STATION}/Meshes"
STATION_MAT = f"{STATION}/Materials/Materials_instances"
CAFE = "/Game/Steampunk_Cafe/Meshes"
TOWN = "/Game/Townsmith"
MARKET_ACCOUNT = (95, 435, 0)
MARKET_ACCOUNT_ID = "ironreach.rivet-market.worker-account"
LOADING_DOOR = (-925, 0, 0)
SHOP_FLOOR = (25, -180, 0)
RAMP_FOOT = (-392, 650, 0)
CATWALK = (860, 650, 285)
PRESSURE_REPORT = (1370, 650, 285)
PRESSURE_REPORT_ID = "ironreach.foundry.pressure-hold"


@dataclass(frozen=True)
class Gate:
    label: str
    at: tuple
    arrival: tuple
    heading: int
    exit_id: str
    destination_name: str
    destination: str
    destination_start: str
    local_start: str


MARKET_GATES = (
    Gate("Market Brassport Gate", (-1950, 0, 0), (-1580, 0, 0), 1, "rivet-market.to-brassport",
         "Brassport Landing", BRASSPORT, "Brassport.FromRivetMarket", "RivetMarket.FromBrassport"),
    Gate("Market Foundry Gate", (1950, 0, 0), (1580, 0, 0), -1, "rivet-market.to-foundry",
         "Ironreach Foundry", FOUNDRY, "IronreachFoundry.FromRivetMarket", "RivetMarket.FromFoundry"),
)
FOUNDRY_GATES = (
    Gate("Foundry Loading Gate", (-1950, 0, 0), (-1580, 0, 0), 1, "ironreach-foundry.to-rivet-market",
         "Rivet Market", MARKET, "RivetMarket.FromFoundry", "IronreachFoundry.FromRivetMarket"),
    Gate("Foundry Boiler Gate", (1660, -445, 0), (1290, -445, 0), -1, "ironreach-foundry.to-boiler-tunnels",
         "Boiler Tunnels", TUNNELS, "BoilerTunnels.FromFoundry", "IronreachFoundry.FromBoilerTunnels"),
)


@cache
def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Missing Ironreach asset {path}")
    return result


def material(name):
    return asset(f"{STATION_MAT}/MI_{name}")


def mesh(label, path, position, rotation, collision):
    actor = place(unreal.StaticMeshActor, label, unreal.Vector(*position), rotation)
    component = actor.static_mesh_component
    component.set_static_mesh(asset(path))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor, component


def box(label, position, size, surface, *, pitch=0, roll=0, collision=True, visible=True):
    actor, component = mesh(label, "/Engine/BasicShapes/Cube", position,
                            unreal.Rotator(pitch=pitch, roll=roll), collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100)
    actor.set_actor_hidden_in_game(not visible)
    component.set_material(0, surface)
    component.set_editor_property("cast_shadow", visible)
    return actor


def prop(label, path, origin, size, yaw=0):
    position = unreal.Vector(*origin)
    actor, component = mesh(label, path, origin, unreal.Rotator(yaw=yaw), False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    if yaw % 180 == 90:
        actor.set_actor_scale3d(unreal.Vector(size[1] / (2 * extent.y), size[0] / (2 * extent.x),
                                             size[2] / (2 * extent.z)))
    else:
        actor.set_actor_scale3d(unreal.Vector(size[0] / (2 * extent.x), size[1] / (2 * extent.y),
                                             size[2] / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + position - center + unreal.Vector(0, 0, extent.z), False, True)
    return actor


def lettering(label, value, position, yaw, size):
    actor = place(unreal.TextRenderActor, label, unreal.Vector(*position), unreal.Rotator(yaw=yaw, pitch=10))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(value))
    text.set_world_size(float(size))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_text_render_color(unreal.Color(r=242, g=220, b=176, a=255))


def light(label, xyz, intensity, radius):
    actor = place(unreal.PointLight, label, unreal.Vector(*xyz), unreal.Rotator())
    component = actor.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity", float(intensity))
    component.set_editor_property("attenuation_radius", float(radius))
    component.set_editor_property("light_color", unreal.Color(r=255, g=188, b=113, a=255))
    component.set_editor_property("specular_scale", .18)
    component.set_editor_property("volumetric_scattering_intensity", .15)
    component.set_editor_property("cast_shadows", False)
    return actor


def gate_frame(label, center, heading, sign_in, sign_out, *, half_width=146):
    x, y, z = center
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    for side in (-1, 1):
        edge = y + side * half_width
        box(f"{label} Pier {side}", (x, edge, z + 22), (76, 61, 51), steel)
        box(f"{label} Jamb {side}", (x, edge, z + 155), (57, 46, 273), bronze)
        prop(f"{label} Open Leaf {side}", f"{STATION_MESH}/interior_Set/SM_Main_Door_Gate_01",
             (x - heading * 85, edge, z + 29), (145, 25, 197), 90)
        prop(f"{label} Sconce {side}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01",
             (x + heading * 28, edge, z + 145), (37, 45, 66))
    lintel = box(f"{label} Lintel", (x, y, z + 290), (64, 2 * half_width + 88, 43), steel)
    lintel.set_editor_property("tags", [f"IronreachGate.{label.replace(' ', '')}"])
    box(f"{label} Sill", (x, y, z - 1), (93, 2 * half_width - 65, 9), bronze)
    yaw = 0 if heading > 0 else 180
    lettering(f"{label} Inward Sign", sign_in, (x + heading * 33, y, z + 288), yaw, 19)
    lettering(f"{label} Outward Sign", sign_out, (x - heading * 33, y, z + 288), yaw + 180, 19)


def corners(prefix, walls):
    brick = material("Brick_01")
    for label, (x, y), (width, depth), height in walls:
        box(f"{prefix} {label}", (x, y, height / 2 - 5), (width, depth, height + 10), brick)
        box(f"{prefix} {label} Cap", (x, y, height + 3), (width + 12, depth + 12, 12),
            material("Metal_03"), collision=False)


def city_backdrop(name, *, factory=False):
    concrete = material("Concreate_Floor_01")
    brick = material("Brick_02")
    steel = material("Metal_03")
    box(f"{name} Basin Stone", (50, 0, -195), (8700, 7300, 230), concrete, collision=False)
    for index, x in enumerate((-3020, -1760, -490, 1010, 2480, 3500), 1):
        prop(f"{name} Limestone Shelf {index}", f"{STATION_MESH}/Nature/SM_Cliff_0{1 + index % 3}_A",
             (x, 2250 + (index % 2) * 230, -548), (1380, 1140, 780 + index * 19), 90 * (index % 4))
        height = 420 + (index * 119) % 370
        y = 1650 + 89 * (index % 3)
        box(f"{name} Back Lane Warehouse {index}", (x - 120, y, height / 2 - 80), (720, 623, height),
            brick, collision=False)
        prop(f"{name} Warehouse Roof {index}", f"{STATION_MESH}/Modular/SM_Clock_Tower_Roof_01_A",
             (x - 120, y, height - 90), (762, 680, 182))
        if factory or index % 2:
            box(f"{name} Skyline Stack {index}", (x + 91, y + 160, height + 235), (130, 130, 665),
                brick, collision=False)
            box(f"{name} Skyline Stack Cap {index}", (x + 91, y + 160, height + 561), (163, 163, 31),
                steel, collision=False)


def market():
    brick = material("Brick_01")
    stone = material("Concreate_Floor_02")
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    wood = material("Wooden_01")
    road = material("Concreate_Floor_02")
    for index, x in enumerate(range(-2100, 2200, 420), 1):
        box(f"Market Road Setts {index}", (x, 0, -34), (420, 720, 68), road)
        for side in (-1, 1):
            box(f"Market Pavilion Paving {side}/{index}", (x, side * 617, -41), (420, 516, 82), stone)
    box("Market East Road Apron", (2310, 0, -47), (300, 720, 94), road)
    for side in (-1, 1):
        for index, x in enumerate((-1330, 0, 1330), 1):
            box(f"Market Iron Road Edge {side}/{index}", (x, side * 360, 1), (1330, 13, 4), steel, collision=False)
        for index, x in enumerate((-1740, -1060, -380, 380, 1060, 1740), 1):
            box(f"Market Road Edge Stone {side}/{index}", (x, side * 373, 0), (676, 21, 4), brick, collision=False)
    corners("Market", (
        ("North wall", (0, 866), (4580, 40), 114), ("South wall", (0, -866), (4580, 40), 114),
        ("West north wing", (-1950, 507), (54, 676), 130), ("West south wing", (-1950, -507), (54, 676), 130),
        ("East north wing", (1950, 507), (54, 676), 130), ("East south wing", (1950, -507), (54, 676), 130),
        ("West road bend rail", (-2290, 0), (43, 728), 105), ("East road bend rail", (2400, 0), (43, 728), 105),
    ))
    for index, (x, width, height) in enumerate(((-1330, 495, 338), (-738, 566, 386), (572, 592, 396),
                                                (1220, 530, 350)), 1):
        box(f"Market Worker Row {index}", (x, 820, height / 2), (width, 300, height), brick)
        prop(f"Market Worker Window {index}", f"{CAFE}/Modular/SM_Cafe_Window_Wall_01_A",
             (x, 658, 100), (width - 36, 47, height - 108))
        prop(f"Market Worker Roof {index}", f"{TOWN}/Meshes/Town_Kit/SM_Roof-Main-5m-A1",
             (x, 811, height - 12), (width + 53, 386, 141), 90)
    for index, (x, y, color) in enumerate(((-985, -567, "Red"), (-475, -555, "Green"),
                                          (690, -555, "Red"), (1235, -567, "Blue"), (-525, 470, "Blue")), 1):
        prop(f"Market Stall {index}", f"{TOWN}/Meshes/Props/SM_Market_Stand_01", (x, y, 0), (258, 154, 207))
        fabric = asset(f"{TOWN}/Materials/Instances/MI_Cloth_Market_{color}")
        box(f"Market Stall Awning {index}", (x, y, 206), (274, 169, 7), fabric, roll=12, collision=False)
        box(f"Market Stall Counter Collision {index}", (x, y, 43), (230, 132, 86), brick, visible=False)
        box(f"Market Stall Counter {index}", (x, y, 75), (220, 124, 9), wood, collision=False)
        for dx, dy in ((-91, -46), (-91, 46), (91, -46), (91, 46)):
            box(f"Market Stall Counter Leg {index}/{dx}/{dy}", (x + dx, y + dy, 35), (13, 13, 72), wood,
                collision=False)
        prop(f"Market Stall Crate {index}", f"{TOWN}/Meshes/Props/SM_Crate_A_01", (x - 54, y, 80), (53, 47, 37))
        prop(f"Market Stall Bolt Roll {index}", f"{STATION_MESH}/interior_Set/SM_Luggage_01",
             (x + 54, y, 80), (54, 37, 42))
    prop("Market Freight Cart", f"{STATION_MESH}/interior_Set/SM_Cart_01", (1410, 438, 0), (167, 141, 117))
    prop("Market Worker Table", f"{CAFE}/Props/SM_Table_01_A", (95, 567, 0), (151, 113, 84))
    box("Market Worker Table Collision", (95, 572, 34), (140, 99, 68), steel, visible=False)
    prop("Market Worker Account Paper", f"{STATION_MESH}/interior_Set/SM_Papers_Folded_01",
         (95, 536, 84), (59, 46, 5))
    prop("Market Worker Bench", f"{STATION_MESH}/Props/SM_Station_Bench_02_A", (257, 599, 0), (165, 55, 85))
    box("Market Account Plate", (93, 574, 130), (150, 13, 35), bronze, collision=False)
    lettering("Market Account Sign", "Riveters' notes", (93, 565, 134), -90, 16)
    lettering("Rivet Market Name", "Rivet Market", (-472, 619, 358), -90, 29)
    discovery("Rivet Market Worker Account", MARKET_ACCOUNT_ID, MARKET_ACCOUNT, "The riveter's account", "Rivet Market",
              "The broken tablet showed two short strokes, then a circle. The pressure needle followed the same pattern "
              "just before the whistles stopped. I left a copy with the foundry shift clerk. Signed, riveter Pell.")
    city_backdrop("Market")


def cargo_ramp():
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    start, end, rise, y = -365, 505, 285, 650
    angle = math.atan2(rise, end - start)
    pitch = math.degrees(angle)
    length = math.hypot(end - start, rise) + 9
    height = 36
    cx = (start + end) / 2
    box("Foundry Catwalk Ramp", (cx + height * math.sin(angle) / 2, y, (rise - height * math.cos(angle)) / 2),
        (length, 330, height), material("Stair_Concreate_01"), pitch=pitch)
    for ix in range(1, 13):
        x = start + (end - start) * ix / 13
        z = (x - start) * rise / (end - start)
        box(f"Foundry Ramp Grip {ix}", (x, y, z + 2), (9, 298, 5), bronze, pitch=pitch, collision=False)
    for side in (-1, 1):
        edge = y + side * 155
        box(f"Foundry Ramp Guard {side}", (cx, edge, rise / 2 + 51), (length, 16, 101), steel,
            pitch=pitch, visible=False)
        box(f"Foundry Ramp Handrail {side}", (cx, edge, rise / 2 + 97), (length, 18, 18), bronze,
            pitch=pitch, collision=False)
        for index, x in enumerate(range(-330, 506, 168), 1):
            z = (x - start) * rise / (end - start)
            box(f"Foundry Ramp Rail Post {side}/{index}", (x, edge, z + 45), (21, 20, 98), steel, collision=False)
    box("Foundry Catwalk Deck", (1120, y, 259), (1260, 335, 52), steel)
    for side in (-1, 1):
        edge = y + side * 159
        box(f"Foundry Catwalk Guard {side}", (1120, edge, 335), (1260, 16, 100), steel, visible=False)
        for index, x in enumerate(range(598, 1730, 208), 1):
            prop(f"Foundry Catwalk Railing {side}/{index}", f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A",
                 (x, edge, 285), (208, 30, 101))
        for index, x in enumerate((594, 1144, 1650), 1):
            prop(f"Foundry Catwalk Girder {side}/{index}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                 (x, edge, 0), (55, 55, 275))
    box("Foundry Catwalk End Guard", (1748, y, 330), (20, 326, 102), steel, visible=False)
    prop("Foundry Catwalk End Railing", f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A",
         (1748, y, 285), (31, 326, 102), 90)


def foundry():
    brick = material("Brick_01")
    floor = material("Concreate_Floor_02")
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    box("Foundry Loading Yard", (-1615, 0, -41), (1430, 1450, 82), floor)
    for side in (-1, 1):
        box(f"Foundry Loading Apron Steel Edge {side}", (-1600, side * 274, 1), (1280, 17, 4), steel,
            collision=False)
        box(f"Foundry Loading Apron Masonry Inset {side}", (-1600, side * 296, 0), (1280, 25, 4), brick,
            collision=False)
    for index, x in enumerate((-690, -205, 280, 765, 1250, 1735), 1):
        box(f"Foundry Workshop Slab {index}", (x, 50, -42), (486, 1810, 84), floor)
    box("Foundry Boiler Outer Apron", (1930, -445, -39), (510, 520, 78), floor)
    corners("Foundry", (
        ("Yard north wall", (-1625, 713), (1350, 44), 113), ("Yard south wall", (-1625, -713), (1350, 44), 113),
        ("Loading north wing", (-1950, 449), (50, 538), 125), ("Loading south wing", (-1950, -449), (50, 538), 125),
        ("Street bend rail", (-2291, 0), (39, 1410), 112), ("Workshop south wall", (520, -843), (2910, 41), 115),
        ("Boiler passage south cheek", (1812, -597), (386, 45), 126),
        ("Boiler passage north cheek", (1812, -293), (386, 45), 126),
        ("Boiler service barrier", (2130, -445), (40, 495), 103),
    ))
    for side, y in (("North", 507), ("South", -507)):
        box(f"Foundry Loading Hall {side} Facade", (LOADING_DOOR[0], y, 184), (64, 684, 368), brick)
        prop(f"Foundry Loading Hall {side} frame", f"{STATION_MESH}/Modular/SM_Exterior_Wall_Column_01_A",
             (LOADING_DOOR[0] - 37, y - (294 if y > 0 else -294), 0), (52, 55, 375))
    gate_frame("Foundry Hall Door", LOADING_DOOR, 1, "Loading Yard", "Shop Floor")
    box("Foundry Workshop Back Wall", (526, 952, 245), (2910, 52, 490), brick)
    box("Foundry Workshop End Wall North", (1985, 346, 240), (48, 1260, 480), brick)
    prop("Foundry Boiler End Hatch", f"{STATION_MESH}/interior_Set/SM_Door_01_A",
         (2098, -445, 0), (26, 276, 263), 180)
    for index, x in enumerate((-618, 86, 787, 1504), 1):
        prop(f"Foundry Girder Column {index}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
             (x, 915, 0), (55, 66, 692))
        prop(f"Foundry High Window {index}", f"{CAFE}/Modular/SM_Cafe_Window_Wall_01_A",
             (x + 173, 918, 338), (294, 38, 148))
        box(f"Foundry Ceiling Truss {index}", (x, 543, 586), (38, 797, 35), bronze, collision=False)
    for index, (x, y, number) in enumerate(((26, 195, 1), (685, 215, 2), (1148, 163, 1)), 1):
        box(f"Foundry Drive Base {index}", (x, y, 42), (244, 167, 84), steel)
        prop(f"Foundry Drive Machine {index}", f"{STATION_MESH}/interior_Set/SM_Gear_Machine_0{number}",
             (x, y, 77), (254, 172, 206), 90)
        prop(f"Foundry Pipe Feed {index}", f"{STATION_MESH}/interior_Set/SM_Pipe_05_A",
             (x, y + 117, 30), (69, 69, 290))
        light(f"Foundry Glowing Gauge {index}", (x, y - 101, 142), 4.5, 161)
        vent = place(unreal.NiagaraActor, f"Foundry Pipe Exhaust {index}", unreal.Vector(x, y + 117, 320),
                     unreal.Rotator(pitch=78))
        vent.set_actor_scale3d(unreal.Vector(.42, .42, .42))
        vent.get_component_by_class(unreal.NiagaraComponent).set_asset(asset(f"{STATION}/Particles/NS_Smoke_02"))
    for index, x in enumerate((-565, 45, 655, 1265), 1):
        box(f"Foundry Trolley Rail West {index}", (x, -75, 2), (610, 9, 4), steel, collision=False)
        box(f"Foundry Trolley Rail East {index}", (x, -173, 2), (610, 9, 4), steel, collision=False)
    for index, x in enumerate(range(-795, 1516, 190), 1):
        box(f"Foundry Trolley Tie {index}", (x, -124, 1), (19, 132, 3), material("Wooden_01"), collision=False)
    prop("Foundry Yard Freight", f"{STATION_MESH}/interior_Set/SM_Cart_02", (-1540, 398, 0), (176, 127, 102))
    for index, (x, y) in enumerate(((-1330, 522), (-1330, 415), (-1363, -480), (-1121, -534)), 1):
        prop(f"Foundry Crate {index}", f"{TOWN}/Meshes/Props/SM_Crate_A_02", (x, y, 0), (94, 87, 84))
    lettering("Foundry Concourse Front Sign", "Ironreach Foundry", (-974, 350, 304), 180, 26)
    lettering("Foundry Catwalk Sign", "Pressure gallery", (-240, 828, 194), -90, 19)
    lettering("Foundry Track Sign", "Rail dispatch", (980, -800, 185), 90, 20)
    cargo_ramp()
    prop("Foundry Pressure Ledger Table", f"{CAFE}/Props/SM_Table_01_A", (1384, 766, 285), (136, 88, 81))
    prop("Foundry Open Pressure Ledger", f"{CAFE}/Props/SM_Book_Opened_01_A", (1383, 739, 366), (54, 45, 7))
    lettering("Foundry Pressure Report Sign", "Dispatch hold", (1384, 784, 412), -90, 17)
    discovery("Foundry Pressure Hold", PRESSURE_REPORT_ID, PRESSURE_REPORT, "Pressure hold", "Ironreach Foundry",
              "The safety governor read two pulses and one sustained rise. Rail dispatch has held every train until "
              "the pressure can be traced to the lower boiler tunnels. The same marks are scratched on the tablet copy.")
    city_backdrop("Foundry", factory=True)


def discovery(label, discovery_id, xyz, title, location, details):
    marker = place(unreal.ABDiscoveryMarker, label, unreal.Vector(*xyz) + CAPSULE_OFFSET, unreal.Rotator())
    marker.set_editor_property("discovery_id", discovery_id)
    entry = unreal.ABDiscoveryEntry()
    for key, value in (("title", title), ("location", location), ("details", details)):
        entry.set_editor_property(key, unreal.Text(value))
    marker.set_editor_property("entry", entry)


def camera(name, label, at, bounds, priority, angle, pitch, distance):
    zone = place(unreal.ABCameraZone, f"{name} {label} Camera", unreal.Vector(*at), unreal.Rotator())
    zone_name = f"{name}.{label}".lower().replace(" ", "-")
    zone.set_editor_property("zone_id", f"ironreach.{zone_name}")
    zone.set_editor_property("priority", priority)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*bounds))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=angle))
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("focus_height", 42.0)
    settings.set_editor_property("fov", 52.0)
    settings.set_editor_property("check_collision", False)
    zone.set_editor_property("local_settings", settings)


def daylight(name):
    sun = place(unreal.DirectionalLight, f"{name} Morning Sun", unreal.Vector(0, 0, 730),
                unreal.Rotator(pitch=-44, yaw=-36))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 4.2)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, f"{name} Sky Fill", unreal.Vector(0, 0, 820), unreal.Rotator())
    ambient = sky.get_editor_property("light_component")
    ambient.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    ambient.set_editor_property("real_time_capture", True)
    ambient.set_editor_property("intensity", 1.1)
    fog = place(unreal.ExponentialHeightFog, f"{name} Distant Haze", unreal.Vector(0, 0, -172), unreal.Rotator())
    fog_component = fog.get_editor_property("component")
    fog_component.set_editor_property("start_distance", 1180.0)
    fog_component.set_editor_property("fog_max_opacity", .26)
    place(unreal.SkyAtmosphere, f"{name} Atmosphere", unreal.Vector(), unreal.Rotator())
    actor = place(unreal.ABEnvironmentController, f"{name} Regional Weather", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    for field, value in (("seed", 701), ("first_morning", unreal.ABWeather.CLEAR), ("mist_chance", .27),
                         ("rain_chance", .18), ("clear_fog", .008), ("day_tint", unreal.LinearColor(1, .966, .91, 1))):
        profile.set_editor_property(field, value)
    actor.set_editor_property("profile", profile)
    actor.set_editor_property("use_custom_profile", True)
    for field, value in (("sun", sun), ("skylight", sky), ("fog", fog)):
        actor.set_editor_property(field, value)


def path_length(world, origin, target):
    nav = unreal.WBLevelTools
    start = nav.project_navigation_point(world, origin, NAV_EXTENT)
    end = nav.project_navigation_point(world, target, NAV_EXTENT)
    path = nav.find_navigation_path(world, start, end) if start is not None and end is not None else None
    if end is None or (end - target).length2d() > 46 or not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"No full Ironreach path from {origin} to {target}. Projected {end}")
    return path.get_path_length()


def commission_level(map_path, name, furnish, gates, cameras, landmarks):
    world = world_for(map_path)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    furnish()
    daylight(name)
    for settings in cameras:
        camera(name, *settings)
    default = tagged_start(f"{name} Default Arrival", "DefaultArrival", unreal.Vector(-1450, -185, 94), 0)
    entries = []
    for site in gates:
        yaw = 0 if site.heading > 0 else 180
        gate_frame(site.label, site.at, site.heading, site.destination_name, name)
        landing = tagged_start(f"{site.label} Inside Arrival", site.local_start,
                               unreal.Vector(*site.arrival) + CAPSULE_OFFSET, yaw)
        gate = travel_exit(site.label, site.exit_id, site.destination_name, site.destination, site.destination_start,
                           unreal.Vector(*site.at))
        gate.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
        gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(72, 113, 124))
        entries.append((site, landing, gate))
    volume = place(unreal.NavMeshBoundsVolume, f"{name} Recast Bounds", unreal.Vector(20, 0, 84), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(4910, 2080, 1010)):
        raise RuntimeError(f"Could not set navigation bounds for {name}")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError(f"Recast missed the initial arrival at {name}")
    report = {"tiles": tiles, "entrances": {}, "walking_legs_cm": {}}
    for site, landing, gate in entries:
        data = validate_route(world, default, gate, landing, save=False)
        origin = landing.get_actor_location()
        finish = gate.get_actor_location()
        outside = finish - unreal.Vector(site.heading * 183, 0, 0)
        distance = path_length(world, origin, finish)
        through = path_length(world, origin, outside)
        if not 335 <= distance <= 425 or not 495 <= through <= 625:
            raise RuntimeError(f"The {site.label} doorway is indirect, with {distance:.1f}/{through:.1f} cm legs")
        data.update(reverse_cm=round(distance, 1), through_door_cm=round(through, 1))
        report["entrances"][site.exit_id] = data
    previous = entries[0][1].get_actor_location()
    for label, xyz in landmarks:
        end = unreal.Vector(*xyz)
        length = path_length(world, previous, end)
        report["walking_legs_cm"][label] = round(length, 1)
        previous = end
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save the validated {name} map")
    unreal.log(f"AB_IRONREACH_INDUSTRY_SAVED {name} {report}")
    return report


def commission():
    for path in (MARKET, FOUNDRY, TUNNELS, BRASSPORT):
        if not ASSETS.does_asset_exist(path):
            raise RuntimeError(f"Bootstrap the canonical regional map before wiring links: {path}")
    market_cameras = (
        ("Street", (0, 0, 100), (1980, 920, 420), 1, 83, -43, 1210),
        ("Brassport Gate", (-1780, 0, 108), (643, 438, 470), 3, 78, -42, 1160),
        ("Foundry Gate", (1780, 0, 108), (650, 444, 470), 3, 103, -42, 1160),
    )
    foundry_cameras = (
        ("Yard", (-1400, 0, 85), (950, 792, 435), 2, 72, -41, 1200),
        ("Shop", (550, 0, 112), (1550, 910, 468), 1, 83, -43, 1250),
        ("Catwalk", (811, 650, 337), (1010, 235, 155), 4, 74, -39, 1120),
        ("Boiler Door", (1500, -445, 95), (662, 278, 399), 4, 105, -42, 1080),
    )
    market_report = yield from commission_level(MARKET, "Rivet Market", market, MARKET_GATES, market_cameras,
                                                 (("Market lane", (-470, 0, 0)), ("Worker account", MARKET_ACCOUNT),
                                                  ("Foundry apron", MARKET_GATES[1].arrival)))
    foundry_report = yield from commission_level(FOUNDRY, "Ironreach Foundry", foundry, FOUNDRY_GATES, foundry_cameras,
                                                  (("Loading hall", LOADING_DOOR), ("Shop floor", SHOP_FLOOR),
                                                   ("Ramp foot", RAMP_FOOT), ("Catwalk", CATWALK),
                                                   ("Pressure report", PRESSURE_REPORT), ("Boiler apron", FOUNDRY_GATES[1].arrival)))
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "IronreachIndustryCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {"rivet_market": market_report, "foundry": foundry_report}
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_IRONREACH_INDUSTRY_COMMISSION_OK")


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
