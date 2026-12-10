"""Commission each service stairwell map with the map preloaded in Unreal Editor.

Run the tunnel map with -HighcrestEntranceMap=tunnels, then the city with
-HighcrestEntranceMap=street. Opening each as the startup map lets the editor
finish streaming its packages before rebuilding Recast.
"""

from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, WORLDS, place, tagged_start,
    travel_exit, world_for,
)

HIGHCREST = "/Game/Aetherbound/World/Eldervale/Highcrest/L_Highcrest"
TUNNELS = "/Game/Aetherbound/World/Eldervale/Highcrest/ServiceTunnels/L_HighcrestServiceTunnels"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
SEWER = "/Game/Modular_Sewer_Kit"
TOWNSMITH = "/Game/Townsmith/Meshes/Props"
PREFIX = "Highcrest Service Tunnels"
NAV = unreal.WBLevelTools

LOWER_HALL = (2200, 0, -210)
WEST_LANDING = (2760, 0, -210)
BRIDGE = (3310, 0, -210)
CISTERN_LANE = (3320, 460, -210)
EAST_LANDING = (3770, 0, -210)
UPPER_LANDING = (4870, 0, 90)
CLEAR_HEIGHT = 255.0
RIBS = ((450, 0, 0), (1930, 0, -210), (2630, 0, -210), (3790, 0, -210), (4800, 0, 90))
FEEDER_CLEAR_Y = 620.0
ARRIVAL_DEPTH = 126
LANDING_END = 175
STEP_COUNT = 10
STEP_DEPTH = 44
STEP_HEIGHT = 18
STAIR_END = LANDING_END + STEP_COUNT * STEP_DEPTH
WELL_HALF_WIDTH = 290
THRESHOLD_DEPTH = 88


@dataclass(frozen=True)
class Entrance:
    key: str
    threshold: tuple[int, int, int]
    direction: tuple[int, int]
    rise: int

    @property
    def yaw(self):
        return math.degrees(math.atan2(self.direction[1], self.direction[0]))

    @property
    def axis(self):
        return "x" if self.direction[0] else "y"

    def at(self, onward=0, across=0, height=0):
        x, y, z = self.threshold
        dx, dy = self.direction
        return x + onward*dx - across*dy, y + onward*dy + across*dx, z + height

    def step(self, index):
        elevation = (index + 1) * self.rise * STEP_HEIGHT
        return self.at(LANDING_END + (index + .5)*STEP_DEPTH, height=elevation)

    @property
    def approach(self):
        return self.at(STAIR_END + 104, height=self.rise * STEP_COUNT * STEP_HEIGHT)

    @property
    def arrival(self):
        return self.at(ARRIVAL_DEPTH)


@dataclass(frozen=True)
class TunnelEnd:
    name: str
    street: Entrance
    tunnel: Entrance

    @property
    def street_exit(self):
        return f"highcrest.to-service-tunnels-{self.name.lower()}"

    @property
    def tunnel_exit(self):
        return f"highcrest-tunnels.to-{self.name.lower()}"

    @property
    def street_tag(self):
        return f"Highcrest.FromTunnels{self.name}"

    @property
    def tunnel_tag(self):
        return f"HighcrestTunnels.From{self.name}"

    @property
    def destination(self):
        return "Gate Market" if self.name == "Market" else "Upper Terrace"


MARKET = TunnelEnd("Market", Entrance("Market", (-14290, 12610, 6920), (0, 1), 1),
                   Entrance("MarketTunnel", (-520, 0, 180), (1, 0), -1))
TERRACE = TunnelEnd("Terrace", Entrance("Terrace", (-19665, 12905, 7520), (1, 0), 1),
                    Entrance("TerraceTunnel", (5550, 0, 270), (-1, 0), -1))
ENDS = (MARKET, TERRACE)


def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Service tunnel asset is missing: {path}")
    return result


def open_level(path):
    current = WORLDS.get_editor_world()
    if current and current.get_path_name().split(".", 1)[0] == path:
        return current
    return world_for(path)


def block(name, center, size, material, *, pitch=0, yaw=0, collision=True, hidden=False, navigation=None):
    actor = place(unreal.StaticMeshActor, f"{PREFIX} {name}", unreal.Vector(*center),
                  unreal.Rotator(pitch=pitch, yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset("/Engine/BasicShapes/Cube"))
    component.set_material(0, material)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    NAV.set_component_navigation(component, collision if navigation is None else navigation)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    actor.set_actor_hidden_in_game(hidden)
    return actor


def entrance_block(entrance, name, intervals, material, *, collision=True):
    """Place an axis-aligned solid in a stairwell's facing-relative coordinates."""
    center = entrance.at(*(sum(interval)/2 for interval in intervals))
    depth, width, height = (high - low for low, high in intervals)
    size = (depth, width, height) if entrance.axis == "x" else (width, depth, height)
    return block(f"{entrance.key} {name}", center, size, material, collision=collision)


def floor(name, x1, x2, y1, y2, z, material, *, collision=True):
    block(name, ((x1+x2)/2, (y1+y2)/2, z-37), (x2-x1, y2-y1, 74), material, collision=collision)


def cistern_water():
    folder = TUNNELS.rsplit("/", 1)[0]
    name = "M_HighcrestCisternWater"
    if ASSETS.does_asset_exist(f"{folder}/{name}"):
        return asset(f"{folder}/{name}")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    material = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not create Highcrest's cistern surface material")
    edit = unreal.MaterialEditingLibrary
    tint = edit.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -460, -90)
    tint.set_editor_property("constant", unreal.LinearColor(.026, .11, .105))
    sheen = edit.create_material_expression(material, unreal.MaterialExpressionConstant, -460, 60)
    sheen.set_editor_property("r", .24)
    waves = edit.create_material_expression(material, unreal.MaterialExpressionTextureSample, -460, 196)
    waves.set_editor_property("texture", asset(f"{SEWER}/Textures/T_water/T_wave_N"))
    waves.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    for expression, pin in ((tint, unreal.MaterialProperty.MP_BASE_COLOR),
                            (sheen, unreal.MaterialProperty.MP_ROUGHNESS),
                            (waves, unreal.MaterialProperty.MP_NORMAL)):
        if not edit.connect_material_property(expression, "", pin):
            raise RuntimeError(f"Could not connect {pin} on the cistern surface")
    edit.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, False):
        raise RuntimeError("Could not save the cistern surface")
    return material


def ramp(name, x1, x2, half_width, z1, z2, material):
    angle = math.atan2(z2-z1, x2-x1)
    thickness = 68.0
    length = math.hypot(x2-x1, z2-z1) + 12
    cx = (x1+x2)/2 + math.sin(angle)*thickness/2
    cz = (z1+z2)/2 - math.cos(angle)*thickness/2
    block(name, (cx, 0, cz), (length, 2*half_width, thickness), material, pitch=math.degrees(angle))
    for sign in (-1, 1):
        block(f"{name} Rail {sign:+}", ((x1+x2)/2 - math.sin(angle)*48, sign*(half_width-12), (z1+z2)/2+48),
              (length+6, 32, 98), material, pitch=math.degrees(angle))


def prop(name, path, at, height, *, yaw=0, material=None):
    actor = place(unreal.StaticMeshActor, f"{PREFIX} {name}", unreal.Vector(*at), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(path))
    component.set_collision_profile_name("NoCollision")
    NAV.set_component_navigation(component, False)
    if material:
        component.set_material(0, material)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1) * (height / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*at) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    return actor


def fitted_prop(name, path, at, size, wide_axis, *, uniform=False):
    actor = place(unreal.StaticMeshActor, f"{PREFIX} {name}", unreal.Vector(*at), unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(asset(path))
    component.set_collision_profile_name("NoCollision")
    NAV.set_component_navigation(component, False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    rotate = (extent.x >= extent.y) != (wide_axis == "x")
    if rotate:
        actor.set_actor_rotation(unreal.Rotator(yaw=90), True)
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    world_scale = [desired / (2 * actual) for desired, actual in zip(size, (extent.x, extent.y, extent.z))]
    if uniform:
        world_scale = [min(world_scale)] * 3
    if rotate:
        world_scale[0], world_scale[1] = world_scale[1], world_scale[0]
    actor.set_actor_scale3d(unreal.Vector(*world_scale))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*at) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    return actor


def clearance_arch(key, visual_name, at, direction, stone):
    """Put the native arch crown above the full standing character and carry it on solid jambs."""
    x, y, z = at
    cross_x = direction == "y"
    crown_size = (510, 80, 118) if cross_x else (80, 510, 118)
    crown = fitted_prop(visual_name, f"{SEWER}/Meshes/Modules/Arch/SM_arch_01", (x, y, z+CLEAR_HEIGHT),
                       crown_size, "x" if cross_x else "y")
    crown.set_editor_property("tags", [f"HighcrestTunnelCrown.{key}"])
    for side in (-1, 1):
        jamb = (x+225*side, y, z+CLEAR_HEIGHT/2) if cross_x else (x, y+225*side, z+CLEAR_HEIGHT/2)
        jamb_size = (60, 80, CLEAR_HEIGHT) if cross_x else (80, 60, CLEAR_HEIGHT)
        block(f"{key} Jamb {side:+}", jamb, jamb_size, stone)
    blocker = block(f"{key} Lintel Collision", (x, y, z+CLEAR_HEIGHT+59), crown_size, stone,
                    hidden=True, navigation=False)
    blocker.set_editor_property("tags", [f"HighcrestTunnelLintel.{key}"])


def clearance_camera(key, at, offset):
    eye = unreal.Vector(*at) + unreal.Vector(*offset)
    look = unreal.Vector(*at) + unreal.Vector(0, 0, 135)
    camera = place(unreal.CameraActor, f"{PREFIX} {key} Clearance Camera", eye,
                   unreal.MathLibrary.find_look_at_rotation(eye, look))
    camera.set_editor_property("tags", [f"HighcrestTunnelView.{key}"])


def mark(name, words, at, *, size=31, yaw=140, pitch=26):
    actor = place(unreal.TextRenderActor, f"{PREFIX} {name}", unreal.Vector(*at), unreal.Rotator(pitch=pitch, yaw=yaw))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(words))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(size)
    text.set_text_render_color(unreal.Color(255, 224, 161, 255))


def lamp(name, at, rgb, intensity, radius):
    actor = place(unreal.PointLight, f"{PREFIX} {name}", unreal.Vector(*at), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    light.set_editor_property("intensity", float(intensity))
    light.set_editor_property("attenuation_radius", float(radius))
    light.set_editor_property("cast_shadows", False)


def frame(name, center, extent, *, yaw, distance, pitch, priority):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    camera = place(kind, f"{PREFIX} {name} Camera", unreal.Vector(*center), unreal.Rotator())
    camera.set_editor_property("zone_id", f"highcrest.tunnels.{name.lower()}")
    camera.set_editor_property("priority", priority)
    camera.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    settings = camera.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(yaw=yaw, pitch=pitch))
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("focus_height", 39.0)
    settings.set_editor_property("fov", 45.0)
    settings.set_editor_property("check_collision", False)
    camera.set_editor_property("local_settings", settings)


def build_entrance(entrance, destination, paving, wall, trim):
    city = entrance.rise > 0
    key = entrance.key
    elevation = entrance.rise * STEP_COUNT * STEP_HEIGHT
    floor_width = (-244, 244)
    landing = (-162, LANDING_END + 1)
    base_z = -310 if city else -260
    entrance_block(entrance, "Landing", (landing, floor_width, (base_z, 0)), paving)
    for index in range(STEP_COUNT):
        near = LANDING_END + index * STEP_DEPTH
        step_height = (index + 1) * entrance.rise * STEP_HEIGHT
        tread = entrance_block(entrance, f"Stone Tread {index+1:02d}",
                               ((near, near+STEP_DEPTH+1), floor_width, (base_z, step_height)), paving)
        tread.set_editor_property("tags", [f"HighcrestTunnelStep.{key}.{index+1}"])
        edge = near if city else near+STEP_DEPTH-6
        entrance_block(entrance, f"Tread Edge {index+1:02d}",
                       ((edge, edge+6), (-228, 228), (step_height+.2, step_height+1.8)), trim,
                       collision=False)

    for side in (-1, 1):
        lateral = tuple(sorted((side*236, side*WELL_HALF_WIDTH)))
        entrance_block(entrance, f"Recess Side {side:+}", ((-162, 13), lateral, (base_z, 342)), wall)
        if city:
            length = (12, STAIR_END)
            entrance_block(entrance, f"Stairwell Wall {side:+}", (length, lateral, (base_z, 221)), wall)
            entrance_block(entrance, f"Stairwell Coping {side:+}", (length, lateral, (221, 235)), trim,
                           collision=False)
        else:
            entrance_block(entrance, f"Landing Rail {side:+}", ((12, LANDING_END), lateral, (-70, 90)), wall)
            length = STAIR_END - LANDING_END
            angle = math.degrees(math.atan2(elevation, length))
            rail_at = entrance.at((LANDING_END+STAIR_END)/2, sum(lateral)/2, elevation/2+28)
            block(f"{key} Sloping Stair Rail {side:+}", rail_at, (math.hypot(length, elevation)+18, 54, 126),
                  wall, pitch=angle, yaw=entrance.yaw)

    entrance_block(entrance, "Recess Back Wall", ((-171, -149), (-290, 290), (base_z, 365)), wall)
    entrance_block(entrance, "Vault", ((-152, -37), (-270, 270), (CLEAR_HEIGHT, 351)), wall)
    visual = f"{key} Street Stone Entrance" if city else f"{key} Stone Entrance"
    clearance_arch(key, visual, entrance.threshold, entrance.axis, wall)
    mark(f"{key} Entry Name", destination, entrance.at(43, height=315), size=26, yaw=entrance.yaw, pitch=0)
    dress_entrance(entrance)
    camera_extent = (690, 455, 420) if entrance.axis == "x" else (455, 690, 420)
    framing_yaw = entrance.yaw + (162 if entrance.direction[0] == 1 else 195)
    frame(f"{key} Stairwell", entrance.at(275, height=78), camera_extent, yaw=framing_yaw,
          distance=1070, pitch=-43, priority=15)


def dress_entrance(entrance):
    key = entrance.key
    city = entrance.rise > 0
    cross_axis = "y" if entrance.axis == "x" else "x"
    door_size = (20, 322, 241) if entrance.axis == "x" else (322, 20, 241)
    fitted_prop(f"{key} Recessed Service Door", "/Game/Townsmith/Meshes/Town_Kit/SM_Door-Single-C",
                entrance.at(-132), door_size, cross_axis)
    timber = asset("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_Old")
    iron = asset(f"{SEWER}/Materials/MI_rust_modules")
    leaf = entrance_block(entrance, "Door Leaf", ((-134, -119), (-147, 147), (6, 232)), timber, collision=False)
    leaf.set_editor_property("tags", [f"HighcrestTunnelDoorLeaf.{key}"])
    for index, height in enumerate((45, 178), 1):
        entrance_block(entrance, f"Iron Door Band {index}", ((-120, -113), (-142, 142), (height, height+12)),
                       iron, collision=False)
    entrance_block(entrance, "Door Latch", ((-113, -102), (69, 109), (105, 119)), iron, collision=False)
    for side in (-1, 1):
        prop(f"{key} Threshold Lantern {side:+}", f"{SEWER}/Meshes/Lamp/SM_lamp",
             entrance.at(45, side*249, 178), 62, yaw=entrance.yaw+90)
        lamp(f"{key} Threshold Light {side:+}", entrance.at(101, side*198, 230), (255, 184, 124),
             85 if city else 165, 430)

    eye = entrance.at(515, -96, 299 if city else 102)
    clearance_camera(key, entrance.threshold, tuple(current-base for current, base in zip(eye, entrance.threshold)))


def district_piece(label, x1, x2, y1, y2, z, height, material, collision=True):
    actor = place(unreal.StaticMeshActor, label, unreal.Vector((x1+x2)/2, (y1+y2)/2, z), unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(asset("/Engine/BasicShapes/Cube"))
    component.set_material(0, material)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    NAV.set_component_navigation(component, collision)
    actor.set_actor_scale3d(unreal.Vector(x2-x1, y2-y1, height) / 100.0)


def carve_street_entrance(entrance, paving, wall, trim):
    """Preserve the district's original slab and parapet bounds outside the open stairwell."""
    x, y, z = entrance.threshold
    level = z + STEP_COUNT*STEP_HEIGHT
    if entrance == MARKET.street:
        name, edge = "Gate Court", "Court South"
        low, high = x-WELL_HALF_WIDTH, x+WELL_HALF_WIDTH
        sections = ((-15120, low, 12580, 15850), (high, -10900, 12580, 15850),
                    (low, high, y+STAIR_END, 15850))
        rail = ((-15117.5, low, 12575, 12619), (high, -10902.5, 12575, 12619))
    else:
        name, edge = "Upper Promenade", "Promenade West"
        low, high = y-WELL_HALF_WIDTH, y+WELL_HALF_WIDTH
        sections = ((-19720, -16570, 4800, low), (-19720, -16570, high, 15520),
                    (x+STAIR_END, -16570, low, high))
        rail = ((-19721, -19673, 4800.5, low), (-19721, -19673, high, 15515.5))

    for index, bounds in enumerate(sections):
        label = f"Highcrest {name}" if index == 0 else f"{PREFIX} {name} Section {index}"
        district_piece(f"{label} Foundation", *bounds, level-670, 1200, wall)
        district_piece(f"{label} Paving", *bounds, level-35, 70, paving)
    for index, bounds in enumerate(rail):
        label = f"Highcrest {edge}" if index == 0 else f"{PREFIX} {edge} Section {index}"
        district_piece(f"{label} Parapet", *bounds, level+60, 120, wall)
        district_piece(f"{label} Cap", *bounds, level+117, 18, trim, collision=False)


def build_tunnels(world):
    paving = asset(f"{SEWER}/Materials/MI_concrete_02")
    masonry = asset(f"{SEWER}/Materials/MI_concrete_01")
    stone_trim = asset(f"{SEWER}/Materials/MI_concrete_03")
    for args in (
        ("Market Landing", -625, 770, -315, 315, 0),
        ("Lower Walk", 1653, 2668, -285, 285, -210),
        ("Cistern West Landing", 2658, 2958, -575, 575, -210),
        ("Cistern North Walk", 2948, 3610, 325, 575, -210),
        ("Cistern South Walk", 2948, 3610, -575, -325, -210),
        ("Cistern East Landing", 3600, 3931, -575, 575, -210),
        ("Terrace Landing", 4770, 5660, -300, 300, 90),
    ):
        floor(*args, paving)
    floor("Iron Footbridge", 2950, 3608, -120, 120, -210, paving)
    floor("Cistern Basin", 2950, 3610, -327, 327, -344, masonry, collision=False)
    ramp("Market Descent", 760, 1660, 285, 0, -210, paving)
    ramp("Terrace Ascent", 3920, 4780, 280, -210, 90, paving)

    for name, x1, x2, y, z, height in (
        ("Market Far Wall", -625, 770, 310, 0, 335),
        ("Market Near Wall", -625, 770, -310, 0, 109),
        ("Lower Far Wall", 1653, 2668, 282, -210, 345),
        ("Lower Near Wall", 1653, 2668, -282, -210, 109),
        ("Cistern Far Wall", 2658, 3931, 573, -210, 330),
        ("Cistern Near Wall", 2658, 3931, -573, -210, 110),
        ("North Basin Rim", 2958, 3600, 327, -210, 100),
        ("South Basin Rim", 2958, 3600, -327, -210, 100),
        ("Bridge North Rail", 2953, 3605, 111, -210, 100),
        ("Bridge South Rail", 2953, 3605, -111, -210, 100),
        ("Terrace Far Wall", 4770, 5660, 297, 90, 320),
        ("Terrace Near Wall", 4770, 5660, -297, 90, 109),
    ):
        block(name, ((x1+x2)/2, y, z+height/2), (x2-x1, 38, height),
              stone_trim if "Rail" in name or "Rim" in name else masonry)
    for end in ENDS:
        block(f"{end.name} End Wall", end.tunnel.at(-171, height=78), (32, 625, 576), masonry)
        build_entrance(end.tunnel, end.destination, paving, masonry, stone_trim)
    for x, direction in ((2680, -1), (3910, 1)):
        for y in (-430, 430):
            block(f"Cistern Shoulder {direction:+} {y:+}", (x, y, -150), (45, 300, 120), masonry)
    for x, sign in ((2958, -1), (3600, 1)):
        for y in (-222, 222):
            block(f"Cistern Rim {sign:+} {y:+}", (x, y, -162), (34, 210, 96), stone_trim)

    water = place(unreal.StaticMeshActor, f"{PREFIX} Cistern Water", unreal.Vector(3280, 0, -257), unreal.Rotator())
    component = water.static_mesh_component
    component.set_static_mesh(asset("/Engine/BasicShapes/Plane"))
    component.set_material(0, cistern_water())
    component.set_collision_profile_name("NoCollision")
    NAV.set_component_navigation(component, False)
    water.set_actor_scale3d(unreal.Vector(6.49, 6.5, 1))

    for index, position in enumerate(RIBS, 1):
        clearance_arch(f"Rib{index}", f"Stone Rib {index}", position, "x", masonry)
    clearance_camera("Rib3", RIBS[2], (-400, -100, 160))
    clearance_camera("Cistern", CISTERN_LANE, (-395, -60, 160))
    for index, x in enumerate((2880, 3230, 3530, 3770), 1):
        feeder = fitted_prop(f"Cistern Feeder {index}", f"{SEWER}/Meshes/Pipes/SM_pipe_03",
                             (x, 710, -27 + 109 * (index % 2)), (406, 144, 193), "x", uniform=True)
        feeder.set_editor_property("tags", ["HighcrestTunnelFeeder"])
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(feeder.static_mesh_component)
        if center.y-extent.y < FEEDER_CLEAR_Y:
            raise RuntimeError(f"The bounds of cistern feeder {index} enter the playable lane")
        if extent.x > 0 and extent.y > 0 and extent.z > 0:
            block(f"Cistern Feeder {index} Collision", (center.x, center.y, center.z),
                  (2*extent.x, 2*extent.y, 2*extent.z), masonry, hidden=True, navigation=False)
    for index, (x, y, z) in enumerate(((505, 230, 0), (1775, 240, -210), (2375, 215, -210),
                                      (2760, 500, -210), (3820, 490, -210), (5020, 225, 90)), 1):
        prop(f"Mounted Lantern {index}", f"{SEWER}/Meshes/Lamp/SM_lamp", (x, y, z+104), 61, yaw=90)
        lamp(f"Lantern Glow {index}", (x, y-40, z+214), (101, 174, 255), 1350, 940)
    for index, (x, y, z) in enumerate(((230, -198, 0), (2505, 194, -210), (3670, 488, -210), (5155, -201, 90)), 1):
        prop(f"Maintenance Crate {index}", f"{TOWNSMITH}/SM_Crate_A_01", (x, y, z), 79, yaw=index*19)
    lamp("Cistern Blue Reflection", (3290, 108, 198), (220, 192, 112), 1780, 1220)
    lamp("Market Descent Fill", (1150, 68, 207), (176, 205, 201), 1280, 1100)
    lamp("Terrace Ascent Fill", (4450, 56, 260), (233, 205, 184), 1350, 1300)
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() in (f"{PREFIX} Market Return Sign", f"{PREFIX} Terrace Return Sign"):
            ACTORS.destroy_actor(actor)
    mark("Cistern Sign", "Terrace Cistern", (3300, 551, 40), size=27, yaw=-90, pitch=0)
    frame("Walkway", (2400, 0, 0), (3500, 1150, 900), yaw=75, distance=992, pitch=-48, priority=3)
    frame("Cistern", (3290, 0, -147), (650, 680, 400), yaw=63, distance=1100, pitch=-51, priority=8)

    kind = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    climate = place(kind, f"{PREFIX} Ambient", unreal.Vector(120, 0, 0), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    climate.set_editor_property("profile", profile)
    climate.set_editor_property("use_custom_profile", True)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())


def floor_point(world, target):
    point = unreal.Vector(*target)
    hit = NAV.project_navigation_point(world, point + CAPSULE_OFFSET, NAV_EXTENT)
    if hit is None or (hit - point).length2d() > 42 or abs(hit.z-point.z) > 36:
        raise RuntimeError(f"Service tunnel navigation missed its authored floor at {target}: {hit}")
    return hit


def entrance_floor(world, target):
    point = unreal.Vector(*target)
    contact = unreal.SystemLibrary.line_trace_single(
        world, point+unreal.Vector(0, 0, 61), point-unreal.Vector(0, 0, 10),
        unreal.TraceTypeQuery.ECC_VISIBILITY, False, [], unreal.DrawDebugTrace.NONE, True)
    if not contact or abs(contact.to_tuple()[5].z-point.z) > 2:
        raise RuntimeError(f"No physical entrance floor at {target}: {contact}")
    # Recast's detail polygons slope between the authored stone treads; the start rests on collision.
    nav = NAV.project_navigation_point(world, point, unreal.Vector(50, 50, 80))
    if nav is None or (nav-point).length2d() > 42:
        raise RuntimeError(f"No Recast path on the entrance floor at {target}: {nav}")
    return nav


def distance(world, start, destination):
    route = NAV.find_navigation_path(world, start, destination)
    if not route or not route.is_valid() or route.is_partial():
        raise RuntimeError(f"Service route is disconnected from {start} to {destination}")
    return round(route.get_path_length(), 1)


def link_entrance(world, entrance, label, exit_id, destination, map_path, destination_tag, arrival_label, arrival_tag):
    for at in (entrance.threshold, entrance.arrival, entrance.approach):
        entrance_floor(world, at)
    gate = travel_exit(label, exit_id, destination, map_path, destination_tag, unreal.Vector(*entrance.threshold))
    gate.set_actor_rotation(unreal.Rotator(yaw=entrance.yaw), True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(THRESHOLD_DEPTH, 185, 118))
    arrival = tagged_start(arrival_label, arrival_tag, unreal.Vector(*entrance.arrival) + CAPSULE_OFFSET, entrance.yaw)
    return gate, arrival


def validate_entrance(world, entrance, gate, arrival, *district_starts):
    distance_to_door = (gate.get_actor_location()-arrival.get_actor_location()).length2d()
    if abs(distance_to_door-ARRIVAL_DEPTH) > 1:
        raise RuntimeError(f"{arrival.get_actor_label()} moved away from its entrance")
    threshold = entrance_floor(world, entrance.threshold)
    approach = entrance_floor(world, entrance.approach)
    walk = distance(world, approach, threshold)
    for start in (arrival, *district_starts):
        position = start.get_actor_location()-CAPSULE_OFFSET
        point = NAV.project_navigation_point(world, position + CAPSULE_OFFSET, NAV_EXTENT)
        if point is None or (point - position).length2d() > 45:
            raise RuntimeError(f"{start.get_actor_label()} is outside navigation")
        distance(world, point, threshold)
    return {"exit_id": str(gate.get_editor_property("exit_id")),
            "exit_cm": list(entrance.threshold), "arrival_tag": str(arrival.get_editor_property("player_start_tag")),
            "arrival_cm": list(entrance.arrival), "walk_cm": walk, "stair_rise_cm": entrance.rise*STEP_COUNT*STEP_HEIGHT}


def tunnel_links(world):
    default = tagged_start(f"{PREFIX} Default Arrival", "DefaultArrival", unreal.Vector(528, 0, 0) + CAPSULE_OFFSET, 0)
    volume = place(unreal.NavMeshBoundsVolume, f"{PREFIX} Navigation", unreal.Vector(2500, 0, 0), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(6470, 1500, 1500)):
        raise RuntimeError("Could not configure service tunnel navigation")
    yield
    tiles, is_projected = NAV.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not is_projected:
        raise RuntimeError("No generated Recast floor at the default service tunnel spawn")

    links = []
    for end in ENDS:
        links.append(link_entrance(world, end.tunnel, f"{PREFIX} To {end.destination}", end.tunnel_exit,
                                  end.destination, HIGHCREST, end.street_tag, f"{PREFIX} From {end.destination}",
                                  end.tunnel_tag))
    routes = [validate_entrance(world, end.tunnel, *links[index], default, links[1-index][1])
              for index, end in enumerate(ENDS)]
    points = [floor_point(world, at) for at in (MARKET.tunnel.arrival, LOWER_HALL, WEST_LANDING, BRIDGE,
                                                EAST_LANDING, CISTERN_LANE, WEST_LANDING, UPPER_LANDING,
                                                TERRACE.tunnel.arrival)]
    legs = [distance(world, left, right) for left, right in zip(points, points[1:])]
    if not LEVELS.save_current_level():
        raise RuntimeError("Failed to save the service tunnel level")
    return {"nav_tiles": tiles, "walking_legs_cm": legs, "tunnel_returns": routes}


def street_links(world):
    travel_kind = unreal.load_class(None, "/Script/Aetherbound.ABTravelExit")
    station_kind = unreal.load_class(None, "/Script/Aetherbound.ABWaystation")
    initial_actors = ACTORS.get_all_level_actors()
    named = [a for a in initial_actors if isinstance(a, unreal.PlayerStart) and
             not a.get_actor_label().startswith(PREFIX)]
    default = next(a for a in named if str(a.get_editor_property("player_start_tag")) == "DefaultArrival")
    old_interactions = [a for a in initial_actors if
                        a.get_class() in (travel_kind, station_kind) and
                        not a.get_actor_label().startswith(PREFIX)]
    street_stone = asset("/Game/Kingdom_Capital/Materials/MI_bricks")
    street_paving = asset("/Game/Aetherbound/World/Eldervale/Highcrest/MI_HighcrestPaving")
    street_trim = asset("/Game/Kingdom_Capital/Materials/MI_Trim")
    for end in ENDS:
        entrance = end.street
        carve_street_entrance(entrance, street_paving, street_stone, street_trim)
        build_entrance(entrance, "Service Tunnels", street_paving, street_stone, street_trim)
        prefix = f"{end.name} Street"
        spot = entrance.at(STAIR_END+35, 334, STEP_COUNT*STEP_HEIGHT)
        prop(f"{prefix} Tool Crate", f"{TOWNSMITH}/SM_Crate_A_01", spot, 75, yaw=25)
        prop(f"{prefix} Lantern", f"{TOWNSMITH}/SM_Lantern", (spot[0], spot[1], spot[2]+76), 57, yaw=62)
        for actor in ACTORS.get_all_level_actors():
            if actor.get_actor_label() == f"{PREFIX} {prefix} Sign":
                ACTORS.destroy_actor(actor)

    yield
    nav_volume = next(actor for actor in initial_actors if actor.get_actor_label() == "Highcrest District Navigation")
    tiles, projected = NAV.build_navigation_for_start(nav_volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("The Highcrest district navigation did not rebuild after cutting the stairwells")

    links = []
    for end in ENDS:
        gate_floor = entrance_floor(world, end.street.threshold)
        arrival_floor = entrance_floor(world, end.street.arrival)
        for point in (gate_floor, arrival_floor):
            nearby = [actor.get_actor_label() for actor in old_interactions if
                      (point - actor.get_actor_location()).length2d() < 400]
            if nearby:
                raise RuntimeError(f"{end.name} link overlaps an existing interaction: {nearby}")
        links.append(link_entrance(world, end.street, f"{PREFIX} {end.destination} Entrance", end.street_exit,
                                  "Service Tunnels", TUNNELS, end.tunnel_tag,
                                  f"{PREFIX} {end.destination} Return", end.street_tag))

    routes = [validate_entrance(world, end.street, *links[index], links[1-index][1], *named)
              for index, end in enumerate(ENDS)]
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the two Highcrest street connections")
    return routes


def commission(scope):
    if not ASSETS.does_asset_exist(HIGHCREST):
        raise RuntimeError("Commission Highcrest before its service tunnels")
    if not ASSETS.does_asset_exist(TUNNELS) and not LEVELS.new_level(TUNNELS, False):
        raise RuntimeError(f"Could not create {TUNNELS}")
    report = {}
    if scope in ("both", "tunnels"):
        world = open_level(TUNNELS)
        build_tunnels(world)
        report.update((yield from tunnel_links(world)))
    if scope in ("both", "street"):
        world = open_level(HIGHCREST)
        yield
        report["street_entrances"] = yield from street_links(world)
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    output.mkdir(parents=True, exist_ok=True)
    (output / "HighcrestTunnelsCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_HIGHCREST_TUNNELS_COMMISSION_OK {report}")


def main():
    selection = next((item.partition("=")[2] for item in unreal.SystemLibrary.get_command_line().split()
                      if item.casefold().startswith("-highcrestentrancemap=")), "both").casefold()
    if selection not in ("both", "tunnels", "street"):
        raise ValueError("-HighcrestEntranceMap must be tunnels or street")
    operation = commission(selection)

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
