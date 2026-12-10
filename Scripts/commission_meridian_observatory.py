"""Build Ironreach’s cliff-top rail terminus and Meridian Observatory."""

from functools import cache
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start, travel_exit, validate_route,
    wait_for_navigation, world_for,
)


MERIDIAN = "/Game/Aetherbound/World/Ironreach/Meridian/L_MeridianObservatory"
STORMRAIL = "/Game/Aetherbound/World/Ironreach/Stormrail/L_StormrailStation"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
STATION = "/Game/Steampunk_Zepline_Station"
MESHES = STATION + "/Meshes"
MATERIALS = STATION + "/Materials/Materials_instances"
CAFE = "/Game/Steampunk_Cafe/Meshes"
ARRIVAL_TAG = "MeridianObservatory.FromStormrail"
RETURN_TAG = "StormrailStation.FromMeridian"
EXIT_ID = "meridian.to-stormrail"
DISCOVERY_ID = "ironreach.meridian.eclipse-chart"
GATE = (-1670, 0, 0)
ARRIVAL = (-1310, 0, 0)
CAR_VESTIBULE = (-2060, 0, -62)
STAIR_FOOT = (-623, 0, 0)
STAIR_MID = (-402, 0, 72)
STAIR_HEAD = (-160, 0, 126)
DOOR = (260, 0, 126)
CHAMBER = (733, -37, 126)
TELESCOPE = (1040, 197, 126)
CHART = (1250, -300, 126)


@cache
def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Meridian could not load {path}")
    return result


def material(name):
    return asset(f"{MATERIALS}/{name}")


def native(name):
    return unreal.load_class(None, f"/Script/Aetherbound.{name}")


def solid(name, finish, center, size, *, rotation=None, shape="Cube", collision=True, hidden=False):
    actor = place(unreal.StaticMeshActor, f"Meridian {name}", unreal.Vector(*center), rotation or unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(asset(f"/Engine/BasicShapes/{shape}"))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    actor.set_actor_hidden_in_game(hidden)
    component.set_material(0, finish)
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor


def fit(name, mesh, base, size, yaw=0):
    actor = place(unreal.StaticMeshActor, f"Meridian {name}", unreal.Vector(*base), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(mesh))
    component.set_collision_profile_name("NoCollision")
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    if yaw % 180 == 90:
        width, depth = size[1] / (2 * extent.y), size[0] / (2 * extent.x)
    else:
        width, depth = size[0] / (2 * extent.x), size[1] / (2 * extent.y)
    actor.set_actor_scale3d(unreal.Vector(width, depth, size[2] / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*base) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    unreal.WBLevelTools.set_component_navigation(component, False)
    return actor


def placard(name, text, center, width, lettering):
    x, y, z = center
    solid(f"{name} Backboard", material("MI_Metal_03"), center, (width, 13, lettering * 1.82), collision=False)
    actor = place(unreal.TextRenderActor, f"Meridian {name}", unreal.Vector(x, y - 15, z + lettering * .36),
                  unreal.Rotator(yaw=-90))
    label = actor.get_editor_property("text_render")
    label.set_text(unreal.Text(text))
    label.set_world_size(lettering)
    label.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    label.set_text_render_color(unreal.Color(r=242, g=228, b=192, a=255))


def glow(name, position, intensity, reach):
    actor = place(unreal.PointLight, f"Meridian {name}", unreal.Vector(*position), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", intensity)
    light.set_editor_property("attenuation_radius", reach)
    light.set_editor_property("light_color", unreal.Color(r=255, g=194, b=137, a=255))
    light.set_editor_property("cast_shadows", False)


def guard(name, center, size, yaw=0):
    x, y, z = center
    width, depth = size
    fit(name, f"{MESHES}/Modular/SM_Exterior_Fence_01_A", (x, y, z), (width, depth, 105), yaw)
    solid(name + " Collision", material("MI_Metal_03"), (x, y, z + 52), (width, depth, 103), hidden=True)


def link_ramp(name, bottom, top, width, rail_y):
    dx, dz = top[0] - bottom[0], top[2] - bottom[2]
    angle = math.atan2(dz, dx)
    pitch = unreal.Rotator(pitch=math.degrees(angle))
    run = math.hypot(dx, dz)
    cx, z = (top[0] + bottom[0]) / 2, (top[2] + bottom[2]) / 2
    solid(name, material("MI_Metal_03"),
          (cx + 12 * math.sin(angle), 0, z - 12 * math.cos(angle)), (run + 14, width, 24), rotation=pitch)
    for side in (-1, 1):
        solid(f"{name} Rail {side}", material("MI_Bronze_01"), (cx, side * rail_y, z + 96),
              (run + 9, 14, 15), rotation=pitch, collision=False)
        solid(f"{name} Guard {side}", material("MI_Metal_03"), (cx, side * (rail_y + 6), z + 50),
              (run + 9, 23, 103), rotation=pitch, hidden=True)
        for index, (x, _, floor) in enumerate((bottom, top), 1):
            solid(f"{name} Rail Post {side}/{index}", material("MI_Metal_03"),
                  (x, side * rail_y, floor + 47), (17, 17, 101), collision=False)


def railway_and_cliff():
    steel = material("MI_Metal_03")
    dark = material("MI_Black_01")
    brass = material("MI_Bronze_01")
    paving = material("MI_Concreate_Floor_02")
    rock = material("MI_Cliff_02_A")
    solid("Lower Rock Basin", rock, (-400, 850, -921), (17900, 14400, 160), collision=False)
    for i, (x, y, size) in enumerate(((-3750, -390, (1690, 1460, 671)), (-2140, 965, (1740, 1460, 819)),
                                      (-610, 870, (1430, 1250, 925)), (930, 1100, (1730, 1540, 964)),
                                      (2380, 600, (1660, 1420, 1020)), (-1270, -1070, (1560, 1190, 702)),
                                      (1160, -1290, (1670, 1450, 886))), 1):
        fit(f"Cliff Buttress {i}", f"{MESHES}/Nature/SM_Cliff_0{1 + i % 3}_A",
            (x, y, -930), size, 90 * (i % 4))
    solid("Platform Base", material("MI_Brick_02"), (-1213, 0, -432), (1280, 640, 840), collision=False)
    solid("Landing Platform", paving, (-1207, 0, -30), (1285, 720, 60))
    for side in (-1, 1):
        for i, x in enumerate((-1748, -1508, -1268, -1028, -788), 1):
            guard(f"Platform Rail {side}/{i}", (x, side * 343, 0), (244, 29))
        for i, (x, width) in enumerate(((-1765, 125), (-648, 159)), 1):
            guard(f"Platform Wing End {side}/{i}", (x, side * 255, 0), (width, 24))

    solid("Rail Bed", rock, (-3120, 0, -247), (2540, 488, 79), collision=False)
    for i in range(18):
        x = -4300 + 143 * i
        solid(f"Rail Sleeper {i + 1:02}", material("MI_Wooden_01"), (x, 0, -194), (59, 375, 22), collision=False)
    for side in (-1, 1):
        solid(f"Running Rail {side}", steel, (-3100, side * 104, -173), (2540, 25, 24), collision=False)

    solid("Stormrail Car Deck", steel, (-2676, 0, -81), (1472, 374, 38))
    solid("Car Chassis", dark, (-2676, 0, -113), (1472, 330, 32), collision=False)
    axle = unreal.MathLibrary.make_rot_from_z(unreal.Vector(0, 1, 0))
    for side in (-1, 1):
        for i, x in enumerate((-3168, -3018, -2404, -2251), 1):
            solid(f"Car Wheel {side}/{i}", dark, (x, side * 108, -137), (88, 88, 31), rotation=axle,
                  shape="Cylinder", collision=False)
            solid(f"Car Wheel Hub {side}/{i}", brass, (x, side * 125, -137), (29, 29, 12), rotation=axle,
                  shape="Cylinder", collision=False)
        solid(f"Car Panel {side}", dark, (-2691, side * 174, 5), (1381, 29, 135))
        for i, z in enumerate((-30, 45), 1):
            solid(f"Car Bronze Belt {side}/{i}", brass, (-2690, side * 191, z), (1377, 7, 7), collision=False)
        for i, x in enumerate((-3140, -2838, -2536), 1):
            fit(f"Car Window {side}/{i}", f"{MESHES}/Modular/SM_Window_Guard_01_A", (x, side * 176, 66),
                (214, 29, 137))
            solid(f"Car Window Mullion {side}/{i}", dark, (x + 111, side * 171, 144), (22, 34, 169), collision=False)
        fit(f"Car End Door {side}", f"{MESHES}/interior_Set/SM_Door_01_A", (-1985, side * 161, -62),
            (133, 25, 213))
        fit(f"Train Vestibule Lamp {side}", f"{MESHES}/interior_Set/SM_Wall_Light_01",
            (-1929, side * 141, 91), (41, 40, 65))
        glow(f"Train Vestibule Lamp Spill {side}", (-1902, side * 136, 123), 5, 248)
    roof = fit("Car Roof", f"{MESHES}/Modular/SM_Clock_Tower_Roof_01_A", (-2760, 0, 229), (1177, 428, 91))
    roof.static_mesh_component.set_editor_property("component_tags", ["AB.Occlusion.Roof"])
    unreal.WBLevelTools.set_camera_occlusion_trace(roof.static_mesh_component, True)
    solid("Car Far End", dark, (-3394, 0, 62), (29, 357, 247))
    link_ramp("Railcar Boarding Ramp", (-1940, 0, -62), (-1836, 0, 0), 334, 160)
    for side in (-1, 1):
        post = fit(f"Boarding Threshold Post {side}", f"{MESHES}/Modular/SM_Metal_Beam_01_A",
                   (GATE[0], side * 169, 0), (56, 54, 285))
        post.set_editor_property("tags", ["Meridian.Boarding.Post"])
        solid(f"Boarding Threshold Post Collision {side}", steel, (GATE[0], side * 169, 135), (51, 51, 270), hidden=True)
    beam = solid("Boarding Threshold Lintel", steel, (GATE[0], 0, 279), (55, 367, 31), collision=False)
    beam.set_editor_property("tags", ["Meridian.Boarding.Lintel"])
    placard("Stormrail Return Placard", "Stormrail return train", (-1550, -183, 170), 313, 25)
    fit("Platform Bench", f"{MESHES}/Props/SM_Station_Bench_02_A", (-960, 255, 0), (177, 72, 78))


def approach_and_chamber():
    stone = material("MI_Brick_02")
    pavers = material("MI_Concreate_Floor_01")
    brass = material("MI_Bronze_01")
    for i in range(7):
        x, top = -541.5 + 47 * i, 18 * (i + 1)
        solid(f"Observatory Stair Tread {i + 1}", pavers, (x, 0, top - 55), (47.6, 459, 110))
        solid(f"Observatory Stair Nosing {i + 1}", brass, (x - 20, 0, top + .7), (6, 423, 1.4), collision=False)
    slope = unreal.Rotator(pitch=math.degrees(math.atan2(126, 329)))
    for side in (-1, 1):
        y = side * 221
        solid(f"Stair Rail Handrail {side}", brass, (-400, y, 167), (358, 17, 17), rotation=slope, collision=False)
        solid(f"Stair Rail Collision {side}", pavers, (-400, y + side * 9, 115), (358, 22, 106), rotation=slope, hidden=True)
        for i, (x, floor) in enumerate(((-544, 18), (-402, 72), (-244, 126)), 1):
            solid(f"Stair Rail Post {side}/{i}", brass, (x, y, floor + 44), (16, 16, 101), collision=False)
    solid("Upper Terrace", pavers, (5.5, 0, 87), (493, 784, 78))
    solid("Observatory Foundations", stone, (995, 0, -413), (1495, 1205, 1021), collision=False)
    solid("Observatory Stone Floor", pavers, (995, 0, 93), (1495, 1205, 66))
    for side in (-1, 1):
        guard(f"Terrace Rail {side}", (20, side * 378, 126), (517, 24))
        solid(f"Main Door Wall Foot {side}", stone, (260, side * 396, 180), (62, 412, 108))
        fit(f"Main Door High Window {side}", f"{CAFE}/Modular/SM_Cafe_Window_Wall_01_A",
            (261, side * 395, 234), (64, 415, 203), 90)
        solid(f"Door Pier {side}", stone, (260, side * 178, 266), (57, 49, 282))
    frame = fit("Observatory Door Frame", f"{CAFE}/Modular/SM_Main_Door_Frame_01_A", DOOR, (75, 365, 301), 90)
    frame.set_editor_property("tags", ["Meridian.Observatory.Door"])
    placard("Observatory Sign", "Meridian Observatory", (397, -183, 419), 329, 28)
    solid("Rear Observing Wall", stone, (1722, 0, 285), (52, 1202, 318))
    solid("North Masonry Wall", stone, (997, 586, 284), (1450, 50, 316))
    solid("South Camera-Side Parapet", stone, (997, -585, 174), (1450, 50, 96))
    for i, x in enumerate((404, 786, 1169, 1547), 1):
        fit(f"Observatory North Pier {i}", f"{MESHES}/Modular/SM_Exterior_Wall_Column_01_A",
            (x, 573, 126), (93, 71, 337))
    for i, x in enumerate((545, 957, 1382), 1):
        fit(f"Meridian North Window {i}", f"{CAFE}/Modular/SM_Cafe_Window_Wall_01_A",
            (x, 545, 271), (289, 34, 152))
    partial_roof = fit("Observatory North Clerestory", f"{MESHES}/Modular/SM_Clock_Tower_Roof_01_A",
                       (1113, 520, 439), (1250, 250, 202))
    partial_roof.static_mesh_component.set_editor_property("component_tags", ["AB.Occlusion.Roof"])
    unreal.WBLevelTools.set_camera_occlusion_trace(partial_roof.static_mesh_component, True)
    glow("Entrance Amber Fill", (416, 0, 329), 7, 394)


def instrument_and_chart():
    brass = material("MI_Bronze_01")
    iron = material("MI_Metal_03")
    dark = material("MI_Black_01")
    oak = material("MI_Wooden_01")
    x, y, floor = 1085, 358, 126
    solid("Telescope Plinth", material("MI_Brick_02"), (x, y, floor + 30), (227, 219, 60), shape="Cylinder")
    solid("Telescope Swivel", iron, (x, y, floor + 106), (129, 119, 119), shape="Cylinder", collision=False)
    fit("Telescope Declination Gear", f"{MESHES}/Modular/SM_Large_Gear_01_A",
        (x - 81, y - 10, floor + 107), (139, 26, 141), 90)
    direction = unreal.Vector(-.30, .75, .588)
    orientation = direction / direction.length()
    angle = unreal.MathLibrary.make_rot_from_z(orientation)
    middle = unreal.Vector(x, y, floor + 245)

    def optical(name, finish, along, diameter, depth):
        center = middle + orientation * along
        actor = solid(name, finish, (center.x, center.y, center.z), (diameter, diameter, depth),
                      rotation=angle, shape="Cylinder", collision=False)
        actor.set_editor_property("tags", ["Meridian.Telescope"])

    optical("Telescope Copper Tube", brass, 0, 103, 370)
    optical("Telescope Front Collar", iron, 183, 133, 45)
    optical("Telescope Aperture Plate", dark, 208, 116, 12)
    optical("Telescope Objective Lens", material("MI_Glass_03"), 216, 92, 8)
    optical("Telescope Eyepiece", iron, -192, 74, 41)
    optical("Telescope Focus Ring", dark, -216, 43, 29)
    optical("Telescope Middle Brace", iron, -12, 113, 19)
    fit("Telescope Adjustment Handwheel", f"{MESHES}/interior_Set/SM_Gear_Machine_02",
        (1303, 393, 126), (138, 108, 166))

    fit("Eclipse Chart Desk", f"{CAFE}/Props/SM_Table_01_A", (1371, -304, 126), (144, 237, 86), 90)
    solid("Eclipse Chart Desk Collision", oak, (1371, -304, 169), (134, 226, 82), hidden=True)
    fit("Unfolded Eclipse Chart", f"{CAFE}/Props/SM_Book_Opened_01_A", (1358, -297, 211), (89, 97, 9), 90)
    solid("Chart Alignment Ink", dark, (1357, -312, 220.7), (70, 1.5, .5), collision=False)
    for i, (x, diameter) in enumerate(((1325, 5), (1338, 7), (1351, 6), (1364, 10), (1379, 8), (1390, 5)), 1):
        solid(f"Chart Planet Ink {i}", dark, (x, -312, 221), (diameter, diameter, .8), shape="Cylinder", collision=False)
    for i, x in enumerate((1338, 1358, 1378), 1):
        solid(f"Chart Eclipse Rim {i}", brass, (x, -281, 220.8), (12, 12, 1), shape="Cylinder", collision=False)
        solid(f"Chart Eclipse Ink {i}", dark, (x, -281, 221.4), (8.5, 8.5, .7), shape="Cylinder", collision=False)
    for i, (x, length) in enumerate(((1339, 5), (1349, 5), (1364, 17)), 1):
        solid(f"Chart Signal Stroke {i}", dark, (x, -265, 220.8), (length, 1.6, .6), collision=False)
    fit("Rolled Star Sheet", f"{MESHES}/interior_Set/SM_Papers_Folded_01", (1399, -366, 211), (45, 68, 24), 90)
    fit("Brass Chart Lamp", f"{CAFE}/Props/SM_Table_Lamp_01_A", (1387, -211, 212), (31, 33, 53))
    fit("Observatory Shelf", f"{CAFE}/Props/SM_Libray_Cupboard_02_A", (1615, -371, 126), (119, 307, 231), 90)
    placard("Chart Alcove Sign", "Eclipse chart", (1300, -434, 232), 213, 24)
    glow("Chart Amber Fill", (1249, -280, 301), 6, 358)
    glow("Telescope Brass Fill", (1060, 245, 364), 4.5, 340)

    marker = place(native("ABDiscoveryMarker"), "Meridian Eclipse Chart Discovery", unreal.Vector(*CHART) + CAPSULE_OFFSET,
                   unreal.Rotator())
    marker.set_editor_property("discovery_id", DISCOVERY_ID)
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("Meridian eclipse chart"))
    entry.set_editor_property("location", unreal.Text("Meridian Observatory"))
    entry.set_editor_property("details", unreal.Text(
        "The three dark suns on Crownfall’s tablet were three days of the same eclipse. The planets held one line "
        "for all three days. On the chart, that line crosses a sighting mark beyond Ironreach. The observer left "
        "the place unnamed and wrote only that the view must be confirmed from the far side."))
    marker.set_editor_property("entry", entry)


def daylight_and_cameras():
    sun = place(unreal.DirectionalLight, "Meridian Clear-Sky Sun", unreal.Vector(0, 0, 850), unreal.Rotator(pitch=-41, yaw=-39))
    directional = sun.get_editor_property("light_component")
    directional.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    directional.set_editor_property("intensity", 4.0)
    directional.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Meridian Sky Fill", unreal.Vector(0, 0, 850), unreal.Rotator())
    skylight = sky.get_editor_property("light_component")
    skylight.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    skylight.set_editor_property("real_time_capture", True)
    skylight.set_editor_property("intensity", 1.1)
    fog = place(unreal.ExponentialHeightFog, "Meridian Valley Haze", unreal.Vector(0, 0, -382), unreal.Rotator())
    fog.get_editor_property("component").set_editor_property("start_distance", 1210)
    fog.get_editor_property("component").set_editor_property("fog_max_opacity", .39)
    place(unreal.SkyAtmosphere, "Meridian Atmosphere", unreal.Vector(), unreal.Rotator())
    environment = place(native("ABEnvironmentController"), "Meridian Regional Weather", unreal.Vector(), unreal.Rotator())
    forecast = unreal.ABRegionalEnvironment()
    forecast.set_editor_property("seed", 663)
    forecast.set_editor_property("first_morning", unreal.ABWeather.CLEAR)
    forecast.set_editor_property("mist_chance", .23)
    forecast.set_editor_property("rain_chance", .18)
    forecast.set_editor_property("clear_fog", .008)
    forecast.set_editor_property("day_tint", unreal.LinearColor(1.0, .98, .94, 1.0))
    for name, value in (("profile", forecast), ("use_custom_profile", True), ("sun", sun), ("skylight", sky), ("fog", fog)):
        environment.set_editor_property(name, value)

    kind = native("ABCameraZone")
    for name, xyz, extents, pri, distance, pitch, yaw in (
        ("Rail Landing", (-1370, 0, 144), (960, 495, 560), 1, 1260, -39, 77),
        ("Upper Stairs", (-432, 0, 154), (367, 460, 410), 2, 1110, -37, 91),
        ("Observatory Door", (173, 0, 227), (368, 442, 407), 3, 1140, -41, 64),
        ("Great Chamber", (1000, 0, 253), (726, 609, 445), 4, 1220, -43, 90),
        ("Chart Alcove", (1317, -323, 230), (282, 226, 418), 5, 1030, -43, 97),
    ):
        zone = place(kind, f"Meridian {name} Camera", unreal.Vector(*xyz), unreal.Rotator())
        zone.set_editor_property("zone_id", "ironreach.meridian." + name.lower().replace(" ", "-"))
        zone.set_editor_property("priority", pri)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extents))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("focus_height", 45.0)
        settings.set_editor_property("fov", 52.0)
        zone.set_editor_property("local_settings", settings)


def verify_walk(world):
    nav = unreal.WBLevelTools
    sample = (CAR_VESTIBULE, GATE, ARRIVAL, STAIR_FOOT, STAIR_MID, STAIR_HEAD, DOOR, CHAMBER, TELESCOPE, CHART)
    names = ("train", "boarding_gate", "arrival", "stair_foot", "stair_middle", "stair_head", "door", "chamber", "telescope", "chart")
    points = []
    for name, point in zip(names, sample, strict=True):
        intended = unreal.Vector(*point)
        found = nav.project_navigation_point(world, intended + CAPSULE_OFFSET, NAV_EXTENT)
        if found is None or (found - intended).length2d() > 38 or abs(found.z - intended.z) > 41:
            raise RuntimeError(f"Meridian {name} is not on its expected Recast floor. Found {found}")
        points.append(found)
    report = {}
    for i, (a, b) in enumerate(zip(points, points[1:])):
        forward, back = nav.find_navigation_path(world, a, b), nav.find_navigation_path(world, b, a)
        if not all(path and path.is_valid() and not path.is_partial() for path in (forward, back)):
            raise RuntimeError(f"Meridian cannot walk both ways between {names[i]} and {names[i + 1]}")
        report[names[i + 1]] = [round(forward.get_path_length(), 1), round(back.get_path_length(), 1)]
    return report


def commission():
    if not ASSETS.does_asset_exist(MERIDIAN) and not LEVELS.new_level(MERIDIAN, False):
        raise RuntimeError("Could not create Meridian Observatory")
    world = world_for(MERIDIAN)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    railway_and_cliff()
    approach_and_chamber()
    instrument_and_chart()
    daylight_and_cameras()
    default = tagged_start("Meridian Default Arrival", "DefaultArrival", unreal.Vector(-1090, -54, 94), 0)
    arrival = tagged_start("Meridian Train Arrival", ARRIVAL_TAG, unreal.Vector(*ARRIVAL) + CAPSULE_OFFSET, 0)
    gate = travel_exit("Meridian Stormrail Boarding Threshold", EXIT_ID, "Stormrail Station", STORMRAIL, RETURN_TAG,
                       unreal.Vector(*GATE))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(74, 124, 120))
    volume = place(unreal.NavMeshBoundsVolume, "Meridian Route Navigation", unreal.Vector(-850, 0, 120), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(5820, 1650, 1120)):
        raise RuntimeError("Could not set up Meridian Recast bounds")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, arrival.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Recast did not cover Meridian's train arrival")
    yield
    report = {"route": validate_route(world, default, gate, arrival, save=False), "nav_tiles": tiles,
              "discovery_id": DISCOVERY_ID, "walk_cm_both_ways": verify_walk(world)}
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save Meridian Observatory")
    out = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport" / "MeridianObservatoryCommission.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_MERIDIAN_COMMISSION_OK {report}")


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
