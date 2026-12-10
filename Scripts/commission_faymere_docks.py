"""Commission Faymere's river market, two-pier walk and reciprocal trailheads."""

import json
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, ground, place, tagged_start,
    travel_exit, validate_route, wait_for_navigation, world_for,
)


FAYMERE = "/Game/Aetherbound/World/Eldervale/Faymere/L_Faymere"
DISTRICT = "/Game/Aetherbound/World/Eldervale/Faymere/Docks/L_FaymereDocks"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
DOCKS = "/Game/Hivemind/Medieval_Docks"
DOCK_MESH = f"{DOCKS}/Static_Meshes"
POWELL = "/Game/Docks/VOL2_Powell/Meshes"
INITIAL = (-1640, -210, 0)
ARRIVAL = (-2090, 125, 0)
RETURN = (-2460, 125, 0)
DECK_Z = -140
ROUTE = (
    ("Market", (-1000, -140, 0)),
    ("Lower quay", (405, 0, DECK_Z)),
    ("North pier", (985, 411, DECK_Z)),
    ("Ledger overlook", (1405, 390, DECK_Z)),
    ("Crosswalk", (1410, -25, DECK_Z)),
    ("South pier", (950, -400, DECK_Z)),
    ("Ferry landing", (275, -400, DECK_Z)),
)
LEDGER = "eldervale.faymere.high-water-ledger"
GATE_POST_OFFSET = 144
GATE_TAG = "Faymere.RiverGate."


def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Missing Faymere docks dependency {path}")
    return result


def mesh(label, path, xyz, rotation, collision):
    actor = place(unreal.StaticMeshActor, f"Faymere Docks {label}", unreal.Vector(*xyz), rotation)
    component = actor.static_mesh_component
    component.set_static_mesh(asset(path))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor, component


def block(label, material, xyz, size, *, collision=True, yaw=0):
    actor, component = mesh(label, "/Engine/BasicShapes/Cube", xyz, unreal.Rotator(yaw=yaw), collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100)
    component.set_material(0, material)
    return actor


def prop(label, path, base, size, yaw=0, *, shadow=True):
    position = unreal.Vector(*base)
    actor, component = mesh(label, path, base, unreal.Rotator(yaw=yaw), False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    local_width, local_depth = (extent.y, extent.x) if yaw % 180 == 90 else (extent.x, extent.y)
    width, depth = (size[1], size[0]) if yaw % 180 == 90 else size[:2]
    actor.set_actor_scale3d(unreal.Vector(width / (2 * local_width), depth / (2 * local_depth),
                                         size[2] / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + position - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    component.set_editor_property("cast_shadow", shadow)


def letter(label, value, xyz, yaw, size=25, pitch=28):
    actor = place(unreal.TextRenderActor, f"Faymere Docks {label}", unreal.Vector(*xyz),
                  unreal.Rotator(pitch=pitch, yaw=yaw))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(value))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(size)
    text.set_text_render_color(unreal.Color(252, 238, 197, 255))


def market_and_quays():
    stone = asset(f"{DOCKS}/Materials/instances/MI_StoneFence_01")
    dirt = asset(f"{DOCKS}/Materials/Masters/MI_Dirt_01")
    wood = asset(f"{DOCKS}/Materials/instances/MI_WoodPlanks")
    block("Market foundation", stone, (-1340, 0, -120), (2250, 1600, 240))
    block("Approach roadbed", stone, (-2705, 125, -74), (500, 490, 148))
    pavers = f"{DOCK_MESH}/Cobblestone_Road/SM_Cobbles_4M"
    for column in range(6):
        for row in range(4):
            prop(f"Market setts {column + 1}-{row + 1}", pavers,
                 (-2277.5 + column * 375, -600 + row * 400, -12), (374, 399, 14))
    for index in range(2):
        prop(f"Approach road setts {index + 1}", pavers,
             (-2828 + 250 * index, 125, -10), (249, 435, 12))

    for index in range(5):
        top = -28 * (index + 1)
        block(f"Ferry stairs tread {index + 1}", wood,
              (-183 + index * 64, -140, top - 55), (66, 458, 110))
    board = f"{DOCK_MESH}/Building_Kit/WoodenFloor/SM_WoodFloor_A_01"
    decks = (
        ("Lower quay", (347, 0), (598, 1290), 2, 4),
        ("North pier", (1030, 418), (770, 430), 3, 1),
        ("South pier", (1030, -403), (770, 430), 3, 1),
        ("Crosswalk", (1432, 5), (236, 1240), 1, 4),
    )
    for label, (x, y), (width, depth), columns, rows in decks:
        block(f"{label} support", wood, (x, y, DECK_Z - 34), (width, depth, 68))
        plank_width, plank_depth = width / columns, depth / rows
        for column in range(columns):
            for row in range(rows):
                prop(f"{label} boards {column + 1}-{row + 1}", board,
                     (x + (column + .5) * plank_width - width / 2,
                      y + (row + .5) * plank_depth - depth / 2, DECK_Z - 9),
                     (plank_width - 1, plank_depth - 1, 10))

    for label, (x, y), (width, depth) in (
        ("Landward south wing", (-2460, -423), (46, 758)),
        ("Landward north wing", (-2460, 547), (46, 505)),
        ("Approach road north wall", (-2700, 361), (510, 44)),
        ("Approach road south wall", (-2700, -111), (510, 44)),
        ("Approach bend wall", (-2952, 125), (44, 491)),
        ("Market south edge", (-1340, -797), (2250, 34)),
        ("Market north edge", (-1340, 797), (2250, 34)),
        ("North river wall", (-226, 446), (35, 708)),
        ("South river wall", (-226, -585), (35, 430)),
    ):
        block(label, stone, (x, y, 52), (width, depth, 112))

    for label, (x, y), (width, depth) in (
        ("Quay North rail", (347, 634), (598, 28)),
        ("Quay South rail", (347, -634), (598, 28)),
        ("Quay upper north rail", (60, 367), (28, 534)),
        ("Quay upper south rail", (60, -499), (28, 276)),
        ("Quay central rail", (635, 7), (28, 396)),
        ("North outer rail", (1085, 621), (896, 26)),
        ("North inner rail", (981, 211), (672, 26)),
        ("South outer rail", (1085, -607), (896, 26)),
        ("South inner rail", (981, -199), (672, 26)),
        ("Crosswalk west rail", (1325, 7), (25, 396)),
        ("Crosswalk east rail", (1540, 7), (27, 1240)),
        ("Ferry stairs south rail", (-57, -368), (330, 22)),
        ("Ferry stairs north rail", (-57, 89), (330, 22)),
    ):
        z = -52 if label.startswith("Ferry stairs") else DECK_Z + 55
        depth_z = 192 if label.startswith("Ferry stairs") else 116
        block(label, wood, (x, y, z), (width, depth, depth_z))

    post = f"{POWELL}/SM_Mooring_post_NN_01h"
    for x in (283, 623, 820, 1130, 1510):
        for y in (-592, 610):
            prop(f"River bollard {x}/{y}", post, (x, y, DECK_Z - 103), (52, 52, 232))

    river, river_mesh = mesh("River", "/Engine/BasicShapes/Plane", (4700, 0, -256), unreal.Rotator(), False)
    river.set_actor_scale3d(unreal.Vector(102, 250, 1))
    river_mesh.set_material(0, asset(f"{DOCKS}/Materials/instances/MI_Water"))
    river_mesh.set_editor_property("cast_shadow", False)
    block("Landward trees ground", dirt, (-4100, 0, -185), (3260, 8000, 350), collision=False)
    block("Far riverbank ground", dirt, (4910, 0, -158), (4900, 9500, 148), collision=False)
    for index, (xyz, size) in enumerate((
        ((-80, 1320, -290), (810, 1300, 430)), ((210, -1370, -297), (1070, 1350, 424)),
        ((2360, 540, -300), (970, 1650, 440)), ((2180, -1230, -297), (1090, 1420, 399)),
        ((2170, 2435, -307), (1030, 1760, 411)), ((2256, -2990, -308), (1020, 1680, 426)),
    ), 1):
        prop(f"Bank outcrop {index}", f"{DOCK_MESH}/Rock_Kit/SM_RockCliff_0{1 + (index - 1) % 4}", xyz, size)
    for side in (-1, 1):
        for index in range(5):
            tree = f"/Game/Village/Environment/Asset/Foliage/Mesh/SM_PineTree_Spring_0{1 + index % 3}a"
            prop(f"Bank pine {side}/{index + 1}", tree,
                 (2860 - 25 * (index % 2), side * (375 + index * 625), -84),
                 (310, 301, 520 + 68 * (index % 3)))


def furnishings():
    kit = f"{DOCK_MESH}/Building_Kit"
    props = f"{DOCK_MESH}/Props"
    wood = asset(f"{DOCKS}/Materials/instances/MI_WoodBeam")
    for label, x, y, width, height in (
        ("Net Loft", -1610, 690, 560, 312),
        ("Toll House", -849, 681, 605, 342),
        ("Repair Shed", -1010, -699, 452, 256),
    ):
        side = -1 if y < 0 else 1
        block(f"{label} shell", wood, (x, y, height / 2), (width, 280, height))
        for suffix, dx, panel in (("Window", -.25, "SM_Wall_Window_01"),
                                  ("Door", .25, "SM_Wall_Door_01")):
            prop(f"{label} {suffix}", f"{kit}/Walls/{panel}",
                 (x + width * dx, y - side * 150, 0), (width / 2, 38, height), 180 if side > 0 else 0)
        prop(f"{label} pitched roof", f"{kit}/Roofs/B/SM_Roof_B_01",
             (x, y, height - 20), (width + 68, 370, height * .47), 90)

    for index, (x, y) in enumerate(((-1860, -555), (-1455, -550), (-489, 487)), 1):
        prop(f"Fish stall {index}", f"{props}/Market/SM_Market_Stand_01",
             (x, y, 2), (252, 152, 196), 180 if y > 0 else 0)
        prop(f"Fish basket {index}", f"{props}/Crates/SM_Crate_A_01", (x - 45, y, 86), (62, 53, 31))
    for index, (x, y, z) in enumerate(((-1980, 460, 0), (-425, 486, 0), (580, -556, DECK_Z),
                                       (738, 570, DECK_Z), (1200, -541, DECK_Z)), 1):
        prop(f"Tar barrel {index}", f"{props}/SM_Barrel_01", (x, y, z), (52, 52, 65))
    for index, (x, y) in enumerate(((674, 553), (789, 545), (1084, -531), (1181, -516)), 1):
        prop(f"Marked cargo {index}", f"{props}/Crates/SM_Crate_A_01",
             (x, y, DECK_Z), (70, 66, 51 if index % 2 else 75))
    prop("Coiled ferry line", f"{props}/Ropes/SM_Rope_Bundle_01", (510, -484, DECK_Z), (65, 49, 26), 90)
    prop("Dockhand bench", f"{props}/Furniture/SM_Bench", (303, 541, DECK_Z), (155, 43, 90), 180)
    for index, (x, y, z) in enumerate(((-2056, 296, 0), (-360, -425, 0), (412, 572, DECK_Z),
                                       (1250, -550, DECK_Z)), 1):
        block(f"Lantern post {index}", wood, (x, y, z + 83), (22, 22, 166), collision=False)
        prop(f"Lantern {index}", f"{props}/Lanterns/SM_Lantern", (x, y, z + 165), (40, 41, 58))
    prop("Ferry punt", f"{POWELL}/SM_Boat_NN_14d", (995, -815, -271), (420, 155, 110))
    prop("Fishing skiff", f"{POWELL}/SM_Boat_NN_17a", (1030, 862, -268), (443, 177, 127), 180)
    prop("Boat lift", f"{POWELL}/SM_BoatLift_01a", (290, 812, -279), (313, 199, 315), 90)
    letter("Landing sign", "Ferry Landing", (-185, -294, 131), 154)
    letter("Market sign", "Faymere River Market", (-1435, 454, 205), 124, 27)


def remove_obsolete(*labels):
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() in labels and not ACTORS.destroy_actor(actor):
            raise RuntimeError(f"Could not remove old road prop {actor.get_actor_label()}")


def gate_basis(yaw):
    rotation = unreal.Rotator(yaw=yaw)
    return unreal.MathLibrary.get_forward_vector(rotation), unreal.MathLibrary.get_right_vector(rotation)


def gate_camera(label, center, yaw):
    inward, _ = gate_basis(yaw)
    zone = place(unreal.ABCameraZone, f"{label} Camera", center + inward * 80 + unreal.Vector(0, 0, 92),
                 unreal.Rotator(yaw=yaw))
    zone.set_editor_property("zone_id", f"{label.lower().replace(' ', '-')}-camera")
    zone.set_editor_property("priority", 7)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(560, 290, 410))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-42, yaw=yaw - 24))
    settings.set_editor_property("distance", 1100.0)
    settings.set_editor_property("focus_height", 42.0)
    settings.set_editor_property("fov", 51.0)
    settings.set_editor_property("check_collision", False)
    zone.set_editor_property("local_settings", settings)


def frame_gate(label, center, yaw, inward_name, outward_name):
    inward, side = gate_basis(yaw)
    timber = asset(f"{DOCKS}/Materials/instances/MI_WoodBeam")
    stone = asset(f"{DOCKS}/Materials/instances/MI_StoneFence_01")
    planks = asset(f"{DOCKS}/Materials/instances/MI_WoodPlanks")

    def point(forward, sideways, height):
        location = center + inward * forward + side * sideways + unreal.Vector(0, 0, height)
        return location.x, location.y, location.z

    for suffix, offset in (("Left", -GATE_POST_OFFSET), ("Right", GATE_POST_OFFSET)):
        abutment = block(f"{label} {suffix} plinth", stone, point(0, offset, 21), (91, 72, 60), yaw=yaw)
        abutment.set_editor_property("tags", [f"{GATE_TAG}{suffix}"])
        block(f"{label} {suffix} jamb", timber, point(0, offset, 150), (58, 55, 244), yaw=yaw)
        block(f"{label} {suffix} open leaf", planks, point(-86, offset, 100), (125, 20, 157), yaw=yaw)
        prop(f"{label} {suffix} lantern", f"{DOCK_MESH}/Props/Lanterns/SM_Lantern_Hanging",
             point(41, offset, 167), (40, 40, 66))
    lintel = block(f"{label} lintel", timber, point(0, 0, 274), (68, 366, 39), yaw=yaw)
    lintel.set_editor_property("tags", [f"{GATE_TAG}Lintel"])
    block(f"{label} sill", stone, point(0, 0, -9), (99, 226, 26), yaw=yaw)
    for heading, title in ((yaw, inward_name), (yaw + 180, outward_name)):
        facing = 1 if heading == yaw else -1
        letter(f"{label} {title} board", title, point(facing * 36, 0, 274), heading, 19, pitch=0)
    gate_camera(label, center, yaw)


def threshold_trigger(gate, yaw):
    gate.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(68, 100, 120))


def validate_threshold(world, arrival, gate):
    point = gate.get_actor_location()
    inward, side = gate_basis(gate.get_actor_rotation().yaw)
    span = arrival.get_actor_location() - point
    depth = span.x * inward.x + span.y * inward.y
    lateral = span.x * side.x + span.y * side.y
    distance = path_length(world, arrival.get_actor_location(), point)
    through = path_length(world, arrival.get_actor_location(), point - inward * 185)
    if not (300 <= depth <= 450 and abs(lateral) <= 12 and distance is not None and through is not None and
            distance <= 1.15 * depth and through <= 1.2 * (depth + 185)):
        raise RuntimeError(f"No direct approach through {gate.get_actor_label()}: {depth=}, {lateral=}, {distance=}, {through=}")
    return {"inside_cm": round(depth, 1), "return_walk_cm": round(distance, 1), "through_gate_cm": round(through, 1)}


def ledger_marker():
    x, y, z = ROUTE[3][1]
    marker = place(unreal.ABDiscoveryMarker, "Faymere Docks High-water Ledger",
                   unreal.Vector(x, y, z) + CAPSULE_OFFSET, unreal.Rotator())
    marker.set_editor_property("discovery_id", LEDGER)
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("High-water Ledger"))
    entry.set_editor_property("location", unreal.Text("Faymere River Docks"))
    entry.set_editor_property("details", unreal.Text(
        "During the three days of eclipse, the river rose twice before dawn. The ferrymen tied a second line "
        "to every boat and marked both crests in this ledger. A fresh mark reaches the same notch."))
    marker.set_editor_property("entry", entry)
    wood = asset(f"{DOCKS}/Materials/instances/MI_WoodBeam")
    block("Ledger lectern", wood, (1494, 466, z + 41), (49, 77, 82), collision=False)
    prop("Ledger book", "/Game/Hearthvale/Meshes/Details/SM_Book_e", (1494, 464, z + 82), (42, 46, 11), 90)
    letter("Ledger sign", "High-water Ledger", (1481, 462, z + 139), 153, 16)


def weather_and_camera():
    sun = place(unreal.DirectionalLight, "Faymere Docks Sun", unreal.Vector(0, 0, 850),
                unreal.Rotator(pitch=-44, yaw=31))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 4.5)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Faymere Docks Skylight", unreal.Vector(0, 0, 1000), unreal.Rotator())
    sky_light = sky.get_editor_property("light_component")
    sky_light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_light.set_editor_property("real_time_capture", True)
    place(unreal.SkyAtmosphere, "Faymere Docks Atmosphere", unreal.Vector(), unreal.Rotator())
    fog = place(unreal.ExponentialHeightFog, "Faymere Docks River Fog", unreal.Vector(), unreal.Rotator())
    environment = place(unreal.ABEnvironmentController, "Faymere Docks Weather", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 811)
    profile.set_editor_property("first_morning", unreal.ABWeather.RAIN)
    profile.set_editor_property("rain_chance", .44)
    profile.set_editor_property("mist_chance", .31)
    profile.set_editor_property("clear_fog", .017)
    profile.set_editor_property("day_tint", unreal.LinearColor(.93, .96, 1.0))
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("profile", profile)
    environment.set_editor_property("sun", sun)
    environment.set_editor_property("skylight", sky)
    environment.set_editor_property("fog", fog)

    for label, xyz, extents, priority, distance, pitch, yaw in (
        ("Market", (-1340, 0, 70), (1240, 850, 500), 1, 1180, -46, -15),
        ("Quay", (273, 0, -40), (416, 710, 450), 2, 1320, -43, -33),
        ("Piers", (1080, 0, -51), (485, 704, 440), 3, 1340, -41, -38),
    ):
        zone = place(unreal.ABCameraZone, f"Faymere Docks {label} Camera", unreal.Vector(*xyz), unreal.Rotator())
        zone.set_editor_property("zone_id", f"faymere-docks.{label.lower()}")
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extents))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("focus_height", 42.0)
        settings.set_editor_property("fov", 51.0)
        settings.set_editor_property("check_collision", False)
        zone.set_editor_property("local_settings", settings)


def path_length(world, origin, target):
    nav = unreal.WBLevelTools
    start = nav.project_navigation_point(world, origin, NAV_EXTENT)
    finish = nav.project_navigation_point(world, target, NAV_EXTENT)
    if start is None or finish is None or (finish - target).length2d() > 50:
        return None
    path = nav.find_navigation_path(world, start, finish)
    return path.get_path_length() if path and path.is_valid() and not path.is_partial() else None


def dock_map():
    if not ASSETS.does_asset_exist(DISTRICT) and not LEVELS.new_level(DISTRICT, False):
        raise RuntimeError(f"Could not create {DISTRICT}")
    world = world_for(DISTRICT)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    remove_obsolete("Faymere Docks Landward road end", "Faymere Docks Road sign")
    market_and_quays()
    furnishings()
    ledger_marker()
    weather_and_camera()
    start = tagged_start("Faymere Docks Arrival", "DefaultArrival", unreal.Vector(*INITIAL) + CAPSULE_OFFSET, 0)
    arrival = tagged_start("Faymere Docks Arrival from Faymere", "FaymereDocks.FromFaymere",
                           unreal.Vector(*ARRIVAL) + CAPSULE_OFFSET, 0)
    gate = travel_exit("Faymere Docks Road to Faymere", "faymere-docks.to-faymere", "Faymere", FAYMERE,
                       "Faymere.FromDocks", unreal.Vector(*RETURN))
    frame_gate("Docks Landward Gate", unreal.Vector(*RETURN), 0, "Faymere", "River Docks")
    threshold_trigger(gate, 0)
    volume = place(unreal.NavMeshBoundsVolume, "Faymere Docks Navigation", unreal.Vector(-700, 0, -48),
                   unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(4630, 1700, 840)):
        raise RuntimeError("Could not define the docks navigation bounds")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, start.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError(f"Recast did not cover the Faymere docks start ({tiles} tiles)")

    report = validate_route(world, start, gate, arrival, save=False)
    report.update(validate_threshold(world, arrival, gate))
    previous = unreal.Vector(*ARRIVAL)
    paths = {}
    for label, xyz in (*ROUTE, ("Road to Faymere", RETURN)):
        target = unreal.Vector(*xyz)
        length = path_length(world, previous, target)
        if length is None or length > 1.65 * (target - previous).length2d():
            raise RuntimeError(f"The waterfront path to {label} is disconnected or indirect ({length} cm)")
        paths[label] = round(length, 1)
        previous = target
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the tested Faymere river docks")
    report.update(nav_tiles=tiles, waterfront_segments_cm=paths)
    unreal.log(f"AB_FAYMERE_DOCKS_MAP_SAVED {report}")
    return report


def faymere_trail():
    world = world_for(FAYMERE)
    yield from wait_for_navigation(world)
    actors = ACTORS.get_all_level_actors()
    initial, = [actor for actor in actors if isinstance(actor, unreal.PlayerStart) and
                str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
    volume, = [actor for actor in actors if actor.get_actor_label() == "Faymere River Village Navigation"]
    label = "Faymere Road to River Docks"
    remove_obsolete(f"{label} Post", f"{label} Sign")

    def bank_floor(y):
        return ground(world, -810, y, terrain_labels=("landscape", "landscape2"), top=6200, bottom=-1000)

    center = bank_floor(3150)
    recovery = bank_floor(3520)
    frame_gate("Faymere River Gate", center, 90, "River Docks", "Faymere")
    pavers = f"{DOCK_MESH}/Cobblestone_Road/SM_Cobbles_4M"
    stone = asset(f"{DOCKS}/Materials/instances/MI_StoneFence_01")
    for index, y in enumerate((2915, 3105, 3295, 3485), 1):
        floor = bank_floor(y)
        prop(f"Village gate paving {index}", pavers, (floor.x, floor.y, floor.z - 10), (239, 191, 13))
    for label_side, x in (("east", center.x + 147), ("west", center.x - 147)):
        block(f"Village river gate {label_side} wing", stone,
              (x, center.y - 176, center.z + 33), (46, 237, 89))
    arrival = tagged_start("Faymere Arrival from River Docks", "Faymere.FromDocks", recovery + CAPSULE_OFFSET, 90)
    gate = travel_exit(label, "faymere.to-docks", "Faymere River Docks", DISTRICT,
                       "FaymereDocks.FromFaymere", center)
    threshold_trigger(gate, 90)
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, initial.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Recast could not cover the river village gate")
    report = validate_route(world, initial, gate, arrival, save=False)
    report.update(validate_threshold(world, arrival, gate), nav_tiles=tiles)
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the tested Faymere river gate")
    return report


def commission():
    unreal.log("AB_FAYMERE_DOCKS_BEGIN")
    district = yield from dock_map()
    faymere = yield from faymere_trail()
    report = {"docks": district, "faymere": faymere}
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "FaymereDocksCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_FAYMERE_DOCKS_COMMISSION_OK {faymere}")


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
