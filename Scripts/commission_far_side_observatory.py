"""Author the abandoned Far-Side Observatory, its guardian and sealed relay."""

from functools import cache
import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start, travel_exit,
    validate_route, wait_for_navigation, world_for,
)


OBSERVATORY = "/Game/Aetherbound/World/Ironreach/FarSideObservatory/L_FarSideObservatory"
OUTPOST = "/Game/Aetherbound/World/Ironreach/FarSideOutpost/L_FarSideOutpost"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
PREFIX = "Far-Side"
ANCIENT = "/Game/AncientRuins/Meshes"
RUIN_STONE = "/Game/AncientRuins/Materials/Simple_Materials/MI_Stone_Broken"
STATION = "/Game/Steampunk_Zepline_Station"
FIT = STATION + "/Meshes"
FINISH = STATION + "/Materials/Materials_instances"
DISCOVERY_ID = "ironreach.far-side-observatory.relay-chart"
ENCOUNTER_ID = "ironreach.far-side-observatory.guardian"
EXIT_ID = "far-side-observatory.to-outpost"
ARRIVAL_TAG = "FarSideObservatory.FromOutpost"
RETURN_TAG = "FarSideOutpost.FromObservatory"
OUTPOST_GATE = (-1680, 0, 0)
ARRIVAL = (-1310, 0, 0)
COURT = (-870, 0, 0)
OUTER_DOOR = (-180, 0, 0)
ARENA_DOOR = (335, 0, 0)
BATTLE_TRIGGER = (815, -10, 94)
BOSS_FOOT = (1040, 273, 0)
BOSS_YAW = 180
BATTLE_MARKS = ((600, -250, 0), (815, -342, 0), (1040, -380, 0), (1265, -342, 0), (1480, -250, 0))
RELAY_DOOR = (1610, 0, 0)
RELAY_CHART = (2153, 0, 0)
BOSS_CAMERA = (1040, -1190, 704)
BOSS_FOCUS = (1040, -92, -10)

# The import script owns these packages and their texture dependencies.
COGPILGRIM = "/Game/Aetherbound/Characters/Enemies/Cogpilgrim"
COGPILGRIM_MESH = COGPILGRIM + "/SK_Cogpilgrim"
COGPILGRIM_IDLE = COGPILGRIM + "/A_Cogpilgrim_Idle"
COGPILGRIM_ATTACK = COGPILGRIM + "/A_Cogpilgrim_Attack"


@cache
def asset(path):
    resolved = ASSETS.load_asset(path)
    if resolved is None:
        raise RuntimeError(f"Missing Far-Side Observatory asset {path}")
    return resolved


def finish(name):
    return asset(f"{FINISH}/{name}")


def native(name):
    return unreal.load_class(None, f"/Script/Aetherbound.{name}")


def solid(label, material, center, size, *, shape="Cube", yaw=0, pitch=0, collision=True, navigation=None, hidden=False):
    actor = place(unreal.StaticMeshActor, f"{PREFIX} {label}", unreal.Vector(*center), unreal.Rotator(yaw=yaw, pitch=pitch))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(f"/Engine/BasicShapes/{shape}"))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    component.set_material(0, material)
    unreal.WBLevelTools.set_component_navigation(component, collision if navigation is None else navigation)
    actor.set_actor_hidden_in_game(hidden)
    return actor


def fit(label, mesh, base, size, yaw=0, *, arch=False):
    actor = place(unreal.StaticMeshActor, f"{PREFIX} {label}", unreal.Vector(*base), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(mesh))
    component.set_collision_profile_name("NoCollision")
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    if arch and yaw == 0 and extent.x > extent.y:
        yaw = 90
        actor.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    scales = [value / max(1, 2 * source) for value, source in zip(size, (extent.x, extent.y, extent.z), strict=True)]
    if yaw % 180 == 90:
        scales[0], scales[1] = scales[1], scales[0]
    actor.set_actor_scale3d(unreal.Vector(*scales))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*base) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    unreal.WBLevelTools.set_component_navigation(component, False)
    return actor


def placard(label, caption, center, width, letters=25):
    x, y, z = center
    solid(label + " Backing", finish("MI_Metal_03"), center, (width, 14, 1.8 * letters), collision=False)
    actor = place(unreal.TextRenderActor, f"{PREFIX} {label}", unreal.Vector(x, y - 15, z + letters * .36),
                  unreal.Rotator(yaw=-90))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(caption))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(letters)
    text.set_text_render_color(unreal.Color(r=239, g=226, b=193, a=255))


def lamp(label, location, power=7, radius=326, *, warm=True):
    actor = place(unreal.PointLight, f"{PREFIX} {label}", unreal.Vector(*location), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", float(power))
    light.set_editor_property("attenuation_radius", float(radius))
    light.set_editor_property("light_color", unreal.Color(r=255, g=181, b=111, a=255) if warm
                              else unreal.Color(r=179, g=208, b=236, a=255))
    light.set_editor_property("cast_shadows", False)


def slab(label, base, size, material, thickness=58):
    x, y, z = base
    return solid(label, material, (x, y, z - thickness / 2), (*size, thickness))


def arch(label, x, span, height, side_depth, wall_width, stone):
    for side in (-1, 1):
        post = fit(f"{label} Jamb {side}", f"{ANCIENT}/SM_Column_01_A", (x, side * (span / 2 + 33), 0),
                   (side_depth + 15, 65, height))
        post.set_editor_property("tags", [f"FarSideObservatory.{label.replace(' ', '')}.Post"])
        solid(f"{label} Jamb Collision {side}", stone, (x, side * (span / 2 + 28), height / 2),
              (side_depth, 58, height), hidden=True)
        if wall_width:
            y = side * (span / 2 + 55 + wall_width / 2)
            solid(f"{label} Wing Wall {side}", stone, (x, y, height * .45), (58, wall_width, height * .90))
    fit(f"{label} Stone Arch", f"{ANCIENT}/SM_Medium_Arch_01_A", (x, 0, 0), (side_depth + 7, span + 136, height + 57),
        arch=True)


def exterior():
    stone = asset(RUIN_STONE)
    metal, brass = finish("MI_Metal_03"), finish("MI_Bronze_01")
    floor = finish("MI_Concreate_Floor_02")
    ground = finish("MI_Cliff_02_A")
    solid("Weathered Canyon Floor", ground, (250, 425, -1090), (15200, 11900, 174), collision=False)
    for i, (x, y, width, depth, height) in enumerate(((-2090, -887, 1465, 1420, 867), (-1620, 755, 1690, 1400, 1010),
                                                     (-320, 845, 1640, 1330, 896), (920, 1050, 1760, 1200, 1060),
                                                     (2090, 1180, 1680, 1400, 1140), (2660, -689, 1680, 1370, 1005),
                                                     (1050, -954, 1625, 1450, 862), (-470, -980, 1510, 1360, 823)), 1):
        fit(f"Basalt Shelf {i}", f"{FIT}/Nature/SM_Cliff_0{1 + i % 3}_A", (x, y, -1020),
            (width, depth, height), 90 * (i % 4))
    slab("Outpost Apron", (-1410, 0, 0), (940, 659), floor)
    slab("Weathered Courtyard", (-719, 0, 0), (459, 1041), stone, 94)
    slab("Collapsed Entry Gallery", (-71, 0, 0), (848, 731), floor, 89)
    solid("Outpost Apron Foundation", stone, (-1409, 0, -560), (925, 591, 988), collision=False)
    solid("Courtyard Foundation", stone, (-715, 0, -480), (458, 1030, 850), collision=False)
    arch("Outpost Portal", OUTPOST_GATE[0], 230, 275, 79, 150, stone)
    for side in (-1, 1):
        y = side * 149
        solid(f"Outpost Bronze Jamb {side}", brass, (OUTPOST_GATE[0] - 44, y, 130), (16, 33, 262), collision=False)
        fit(f"Outpost Sconce {side}", f"{FIT}/interior_Set/SM_Wall_Light_01", (OUTPOST_GATE[0] + 25, y, 158),
            (36, 33, 56))
        lamp(f"Outpost Amber Spill {side}", (OUTPOST_GATE[0] + 44, y, 188), 6, 250)
        solid(f"Outpost Steel Open Leaf {side}", metal, (-1741, y + side * 12, 128), (109, 18, 251), collision=False)
        for i, x in enumerate((-1782, -1533, -1294, -1056), 1):
            fit(f"Apron Guard {side}/{i}", f"{FIT}/Modular/SM_Exterior_Fence_01_A", (x, side * 315, 0), (248, 28, 105))
        solid(f"Apron Guard Collision {side}", stone, (-1410, side * 316, 50), (931, 30, 105), hidden=True)
        solid(f"Gallery Outer Parapet {side}", stone, (-95, side * 345, 54), (820, 47, 109))
    solid("Outboard Rock Safety", stone, (-1864, 0, 50), (34, 631, 107))
    solid("Outpost Steel Lintel", metal, (OUTPOST_GATE[0] - 39, 0, 284), (21, 366, 39), collision=False)
    placard("Outpost Return Sign", "Far-Side Outpost", (-1514, -179, 176), 232, 25)
    arch("Outer Gallery", OUTER_DOOR[0], 300, 291, 87, 94, stone)
    placard("Guardian Hall Sign", "Observatory ruins", (-44, -216, 228), 257, 25)
    for i, (x, y, width, height) in enumerate(((-905, -366, 147, 93), (-771, 340, 183, 111),
                                                (-636, -392, 167, 101), (-427, 255, 141, 95),
                                                (72, 269, 162, 89), (188, -244, 129, 69)), 1):
        fit(f"Fallen Gallery Stone {i}", f"{ANCIENT}/SM_Stone_0{1 + i % 7}",
            (x, y, -6), (width, width * .82, height), 90 * (i % 4))
    fit("Collapsed Sightline Pillar", f"{ANCIENT}/SM_Column_03", (-410, 350, 0), (229, 92, 106), 90)


def guardian_hall():
    stone = asset(RUIN_STONE)
    pale = finish("MI_Concreate_Floor_01")
    brass, dark = finish("MI_Bronze_01"), finish("MI_Black_01")
    slab("Guardian Hall Floor", (1003, 0, 0), (1320, 1341), pale, 102)
    solid("Guardian Hall Foundation", stone, (998, 0, -497), (1298, 1317, 860), collision=False)
    arch("Guardian Hall", ARENA_DOOR[0], 329, 308, 76, 294, stone)
    solid("South Cutaway Balustrade", stone, (984, -644, 57), (1281, 48, 114))
    solid("North Broken Walls", stone, (1003, 641, 150), (1267, 71, 301))
    for i, x in enumerate((510, 814, 1113, 1436), 1):
        height = (388, 456, 448, 349)[i - 1]
        fit(f"Rotunda Northern Pier {i}", f"{ANCIENT}/SM_Column_02", (x, 614, 0), (111, 96, height))
    for i, (x, width, height) in enumerate(((655, 265, 211), (966, 318, 271), (1268, 248, 218)), 1):
        fit(f"Broken Rotunda Rib {i}", f"{ANCIENT}/SM_Small_Arch_01", (x, 614, 259), (width, 117, height), 90)
    for i, (x, y, w) in enumerate(((481, 494, 139), (1453, 472, 172), (1281, 487, 96), (436, -502, 133),
                                     (1494, 604, 129), (522, 562, 171)), 1):
        fit(f"Rotunda Fallen Masonry {i}", f"{ANCIENT}/SM_Stone_0{1 + i % 7}", (x, y, -5), (w, w * .86, w * .5))
    solid("Observation Dial Outer Rim", dark, (1040, -32, .24), (930, 930, .48), shape="Cylinder", collision=False)
    solid("Observation Dial Brass Rim", brass, (1040, -32, .52), (915, 915, .52), shape="Cylinder", collision=False)
    solid("Observation Dial Center", pale, (1040, -32, .84), (881, 881, .6), shape="Cylinder", collision=False)
    solid("Observation Dial Sightline", dark, (1040, -43, 1.27), (748, 6, .39), collision=False)
    for i, x in enumerate((755, 874, 1038, 1197, 1325), 1):
        solid(f"Observation Dial Notch {i}", dark, (x, -43, 1.28), (22, 22, .5), shape="Cylinder", collision=False)
    for side in (-1, 1):
        fit(f"Guardian Wall Sconce {side}", f"{FIT}/interior_Set/SM_Wall_Light_01", (1063 + side * 317, 603, 218),
            (49, 50, 82))
        lamp(f"Guardian Brass Fill {side}", (1063 + side * 321, 539, 267), 8, 415)
    lamp("Guardian Cool Window Fill", (1055, 391, 455), 8, 566, warm=False)


def relay_room():
    stone, floor = asset(RUIN_STONE), finish("MI_Concreate_Floor_01")
    brass, metal, dark = finish("MI_Bronze_01"), finish("MI_Metal_03"), finish("MI_Black_01")
    slab("Relay Chamber Flagstone", (2049, 0, 0), (787, 828), floor, 94)
    solid("Relay Deck Foundation", stone, (2049, 0, -499), (781, 813, 900), collision=False)
    arch("Relay Vault", RELAY_DOOR[0], 280, 281, 68, 494, stone)
    gate = solid("Relay Grille", metal, (RELAY_DOOR[0], 0, 132), (29, 280, 265), navigation=False)
    gate.set_editor_property("tags", ["FarSideObservatory.RelayGate"])
    placard("Relay Vault Sign", "Signal relay vault", (1734, -250, 224), 237, 25)
    for side in (-1, 1):
        solid(f"Relay Wall {side}", stone, (2042, side * 391, 61 if side < 0 else 155),
              (801, 49, 122 if side < 0 else 311))
        fit(f"Relay Pipe {side}", f"{FIT}/interior_Set/SM_Pipe_02_A", (2270, side * 314, 15), (197, 57, 183), 90)
        lamp(f"Relay Sconce Spill {side}", (2154, side * 312, 248), 7.2, 394)
    solid("Relay Back Wall", stone, (2421, 0, 158), (54, 805, 316))
    fit("Relay Brass Receiver", f"{FIT}/interior_Set/SM_Gear_Machine_02", (2333, 164, 0), (156, 171, 193))
    fit("Relay Ecliptic Ring", f"{FIT}/Modular/SM_Large_Gear_01_A", (2347, 147, 150), (63, 188, 168), 90)
    solid("Relay Lower Rail", brass, (2223, 275, 37), (263, 21, 78), collision=False)
    solid("Relay Chart Plinth", stone, (2260, -5, 40), (119, 248, 80))
    solid("Relay Chart Plate", brass, (2255, -5, 87), (117, 226, 13), pitch=-5, collision=False)
    solid("Relay Chart Sightline", dark, (2245, -6, 94), (6, 161, 3.4), collision=False)
    for i, (y, d) in enumerate(((-81, 14), (-48, 18), (-11, 25), (32, 19), (70, 13)), 1):
        solid(f"Relay Chart Planet {i}", dark, (2247, y, 96), (d, d, 3.5), shape="Cylinder", collision=False)
    placard("Relay Chart Caption", "Far-side relay chart", (2228, -109, 140), 261, 26)
    marker = place(native("ABDiscoveryMarker"), "Far-Side Relay Chart", unreal.Vector(*RELAY_CHART) + CAPSULE_OFFSET,
                   unreal.Rotator())
    marker.set_editor_property("discovery_id", DISCOVERY_ID)
    marker.set_editor_property("interaction_label", unreal.Text("Inspect far-side relay chart"))
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("The Last Return Signal"))
    entry.set_editor_property("location", unreal.Text("Far-Side Observatory"))
    entry.set_editor_property("details", unreal.Text(
        "The relay log confirms three days of alignment and a watch every fifth generation. Its last keeper "
        "marked two short pulses and a sustained reply on the same bearing. The reply came from an unmarked "
        "station farther inland, before the planets had moved."))
    marker.set_editor_property("entry", entry)
    return gate, marker


def camera_zone(name, center, extent, priority, distance, yaw, pitch):
    zone = place(native("ABCameraZone"), f"{PREFIX} {name} Camera", unreal.Vector(*center), unreal.Rotator())
    zone.set_editor_property("zone_id", f"ironreach.far-side-observatory.{name.lower().replace(' ', '-')}")
    zone.set_editor_property("priority", priority)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("fov", 52.0)
    settings.set_editor_property("focus_height", 43.0)
    settings.set_editor_property("follow_rotation", unreal.Rotator(yaw=yaw, pitch=pitch))
    zone.set_editor_property("local_settings", settings)


def lighting_and_cameras():
    sun = place(unreal.DirectionalLight, "Far-Side Angled Sun", unreal.Vector(0, 0, 830), unreal.Rotator(pitch=-39, yaw=-105))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 3.35)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Far-Side Cliff Sky Fill", unreal.Vector(0, 0, 820), unreal.Rotator())
    sky_component = sky.get_editor_property("light_component")
    sky_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_component.set_editor_property("real_time_capture", True)
    sky_component.set_editor_property("intensity", 1.04)
    fog = place(unreal.ExponentialHeightFog, "Far-Side Basin Haze", unreal.Vector(0, 0, -255), unreal.Rotator())
    fog.get_editor_property("component").set_editor_property("start_distance", 1200)
    fog.get_editor_property("component").set_editor_property("fog_max_opacity", .43)
    place(unreal.SkyAtmosphere, "Far-Side Atmosphere", unreal.Vector(), unreal.Rotator())
    environment = place(native("ABEnvironmentController"), "Far-Side Observatory Weather", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 889)
    profile.set_editor_property("first_morning", unreal.ABWeather.CLEAR)
    profile.set_editor_property("rain_chance", .18)
    profile.set_editor_property("mist_chance", .30)
    profile.set_editor_property("clear_fog", .011)
    profile.set_editor_property("day_tint", unreal.LinearColor(.91, .97, 1.0, 1.0))
    for name, value in (("profile", profile), ("use_custom_profile", True), ("sun", sun), ("skylight", sky), ("fog", fog)):
        environment.set_editor_property(name, value)
    for area in (
        ("Outpost Threshold", (-1422, 0, 130), (534, 540, 418), 2, 1200, 77, -39),
        ("Collapsed Gallery", (-395, 0, 130), (611, 507, 405), 3, 1150, 82, -43),
        ("Guardian Hall", (935, 0, 130), (661, 660, 421), 4, 1250, 90, -43),
        ("Relay Vault", (2078, 12, 130), (475, 510, 415), 5, 1070, 96, -42),
    ):
        camera_zone(*area)


def enemy_visual():
    model = place(unreal.SkeletalMeshActor, "Far-Side Cogpilgrim", unreal.Vector(*BOSS_FOOT), unreal.Rotator(yaw=BOSS_YAW))
    skel = model.get_editor_property("skeletal_mesh_component")
    skel.set_skeletal_mesh_asset(asset(COGPILGRIM_MESH))
    skel.set_collision_profile_name("NoCollision")
    model.set_actor_enable_collision(False)
    model.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(skel)
    if extent.z <= 3:
        raise RuntimeError("Cogpilgrim imported without usable skinned bounds")
    scale = 242.0 / (2 * extent.z)
    model.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    pivot, extent, _ = unreal.SystemLibrary.get_component_bounds(skel)
    model.set_actor_location(model.get_actor_location() + unreal.Vector(*BOSS_FOOT) - pivot + unreal.Vector(0, 0, extent.z),
                             False, True)
    model.set_actor_hidden_in_game(False)
    return model


def setup_battle_camera(actor):
    camera = actor.get_editor_property("battle_camera")
    origin = actor.get_actor_location()
    camera_set, focus = unreal.Vector(*BOSS_CAMERA) - origin, unreal.Vector(*BOSS_FOCUS) - origin
    camera.set_relative_location(camera_set, False, True)
    camera.set_relative_rotation(unreal.MathLibrary.find_look_at_rotation(camera_set, focus), False, True)
    camera.set_field_of_view(56.0)
    return origin


def encounter(relay_gate, marker):
    actor = place(native("ABPartyBattleEncounter"), "Far-Side Observatory Guardian", unreal.Vector(*BATTLE_TRIGGER),
                  unreal.Rotator())
    actor.set_editor_property("encounter_id", ENCOUNTER_ID)
    actor.set_editor_property("enemy_name", unreal.Text("Cogpilgrim, Last Watcher"))
    actor.set_editor_property("focused_attack_name", unreal.Text("Pendulum Strike"))
    actor.set_editor_property("party_attack_name", unreal.Text("Relay Pulse"))
    actor.set_editor_property("defeat_exit_text", unreal.Text("Return to the observatory floor"))
    actor.set_editor_property("enemy_health", 153)
    actor.set_editor_property("enemy_power", 13)
    actor.set_editor_property("use_battle_camera", True)
    actor.set_editor_property("enemy_visual", enemy_visual())
    actor.get_editor_property("bounds").set_box_extent(unreal.Vector(154, 164, 111))
    origin = setup_battle_camera(actor)
    if hasattr(actor, "configure_party_stage"):
        if not actor.configure_party_stage([unreal.Vector(*mark) - origin for mark in BATTLE_MARKS], unreal.Vector(*BOSS_FOOT) - origin):
            raise RuntimeError("Could not bind all five warriors to Far-Side battle marks")
        actor.set_editor_property("enemy_idle", asset(COGPILGRIM_IDLE))
        actor.set_editor_property("enemy_attack", asset(COGPILGRIM_ATTACK))
        actor.set_editor_property("gold_reward", 180)
        actor.set_editor_property("completion_gate", relay_gate)
        marker.set_editor_property("required_clear", ENCOUNTER_ID)
    else:
        unreal.log_warning("The physical relay gate still needs the compiled Far-Side encounter binding")
    return actor


def validate_walk(world, start, gate, arrival):
    nav = unreal.WBLevelTools
    points = (OUTPOST_GATE, ARRIVAL, COURT, OUTER_DOOR, ARENA_DOOR, BATTLE_TRIGGER[:2] + (0,), BOSS_FOOT,
              *BATTLE_MARKS, RELAY_DOOR, RELAY_CHART)
    projected = []
    for point in points:
        intended = unreal.Vector(*point)
        floor = nav.project_navigation_point(world, intended + CAPSULE_OFFSET, NAV_EXTENT)
        if floor is None or (floor - intended).length2d() > 40.0 or abs(floor.z - intended.z) > 32.0:
            raise RuntimeError(f"Far-Side path missed an authored floor point {point}: {floor}")
        projected.append(floor)
    for a, b in zip(projected, projected[1:]):
        for start_nav, finish_nav in ((a, b), (b, a)):
            path = nav.find_navigation_path(world, start_nav, finish_nav)
            if not path or not path.is_valid() or path.is_partial():
                raise RuntimeError(f"Far-Side approach is disconnected between {a} and {b}")
    return validate_route(world, start, gate, arrival, save=False)


def commission():
    if not ASSETS.does_asset_exist(OBSERVATORY) and not LEVELS.new_level(OBSERVATORY, False):
        raise RuntimeError("Could not create Far-Side Observatory")
    world = world_for(OBSERVATORY)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    exterior()
    guardian_hall()
    relay_gate, marker = relay_room()
    lighting_and_cameras()
    default = tagged_start("Far-Side Default Arrival", "DefaultArrival", unreal.Vector(-1170, 63, 94), 0)
    arrival = tagged_start("Far-Side Arrival from Outpost", ARRIVAL_TAG, unreal.Vector(*ARRIVAL) + CAPSULE_OFFSET, 0)
    gate = travel_exit("Far-Side Trail to Outpost", EXIT_ID, "Far-Side Outpost", OUTPOST, RETURN_TAG, unreal.Vector(*OUTPOST_GATE))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(75, 113, 124))
    volume = place(unreal.NavMeshBoundsVolume, "Far-Side Route Navigation", unreal.Vector(252, 0, 135), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(4620, 1620, 1150)):
        raise RuntimeError("Could not configure Far-Side Observatory navigation")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, arrival.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Recast did not cover the Observatory arrival")
    yield
    report = {"route": validate_walk(world, default, gate, arrival), "nav_tiles": tiles, "discovery_id": DISCOVERY_ID,
              "chart_cm": RELAY_CHART, "guardian_cm": BOSS_FOOT, "battle_marks": BATTLE_MARKS}
    geometry_only = os.environ.get("AB_FAR_SIDE_GEOMETRY_ONLY") == "1"
    if not geometry_only:
        actor = encounter(relay_gate, marker)
        if not hasattr(actor, "configure_party_stage"):
            raise RuntimeError("Build the Far-Side encounter runtime before final commissioning")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the Far-Side Observatory")
    report["battle_bound"] = not geometry_only
    out = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport" / "FarSideObservatoryCommission.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_FAR_SIDE_OBSERVATORY_COMMISSION_OK {report}")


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
