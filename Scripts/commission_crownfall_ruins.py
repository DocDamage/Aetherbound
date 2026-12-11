"""Build Crownfall's ruined cloister and its paired stone doorways in the editor.

Run with L_CrownfallRuins as the startup map, then L_Crownfall. Each run
builds the loaded map. Keeping the maps in separate editor startups lets
their level packages finish loading before Recast rebuilds.
"""

from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, WORLDS, place, tagged_start, travel_exit

CATHEDRAL = "/Game/Aetherbound/World/Eldervale/Crownfall/L_Crownfall"
RUINS = "/Game/Aetherbound/World/Eldervale/Crownfall/Ruins/L_CrownfallRuins"
CATHEDRAL_EXIT = "crownfall.to-ruins"
RUINS_EXIT = "crownfall-ruins.to-cathedral"
CATHEDRAL_TAG = "Crownfall.FromRuins"
RUINS_TAG = "CrownfallRuins.FromCathedral"
DISCOVERY_ID = "crownfall-ruins.first-eclipse-tablet"
TITLE = "Crownfall Ruins"
ANCIENT = "/Game/AncientRuins/Meshes"
TEMPLE = "/Game/Abandonned_Temple"
CROWN = "/Game/Crownfall/Assets/AltarAssets"
PREFIX = "Crownfall Ruins"
NAV = unreal.WBLevelTools
GROUND = 0
STEP_COUNT = 6
STEP_HEIGHT = 18
STEP_DEPTH = 48
LANDING_END = 158
STAIR_END = LANDING_END + STEP_COUNT * STEP_DEPTH
HEIGHT = STEP_COUNT * STEP_HEIGHT
DOOR_HEIGHT = 255
TRIGGER_HALF_DEPTH = 74

START = (-1090, 0, GROUND)
NORTH_BEND = (-960, 885, GROUND)
NORTH_ARCADE = (290, 932, GROUND)
NORTH_EXIT = (1250, 925, GROUND)
FORECOURT = (1300, 0, GROUND)
SOUTH_EXIT = (1220, -930, GROUND)
SOUTH_WALK = (310, -960, GROUND)
SOUTH_BEND = (-950, -895, GROUND)
TABLET = (1786, 0, 54)


@dataclass(frozen=True)
class Doorway:
    key: str
    threshold: tuple[int, int, int]
    direction: int

    def at(self, distance=0, lateral=0, height=0):
        x, y, z = self.threshold
        return x+distance*self.direction, y+lateral, z+height

    @property
    def yaw(self):
        return 0 if self.direction > 0 else 180

    @property
    def approach(self):
        return self.at(STAIR_END+118, height=-HEIGHT)

    @property
    def arrival(self):
        return self.at(126)

    def tread(self, index):
        height = -(index+1)*STEP_HEIGHT
        if self.direction < 0 and index == STEP_COUNT-1:
            # Keep the bottom cathedral tread above the original nave slab.
            height += 5
        return self.at(LANDING_END+(index+.5)*STEP_DEPTH, height=height)


EAST_DOOR = Doorway("East Aisle", (1500, 780, HEIGHT), -1)
RUIN_DOOR = Doorway("Ruined Gate", (-2060, 0, HEIGHT), 1)


def asset(path):
    loaded = ASSETS.load_asset(path)
    if not loaded:
        raise RuntimeError(f"Missing Crownfall ruins dependency {path}")
    return loaded


def mesh_actor(label, path, at, rotation, material=None, collision=False, navigation=None):
    actor = place(unreal.StaticMeshActor, f"{PREFIX} {label}", unreal.Vector(*at), rotation)
    component = actor.static_mesh_component
    component.set_static_mesh(asset(path))
    if material:
        component.set_material(0, material)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    NAV.set_component_navigation(component, collision if navigation is None else navigation)
    return actor


def block(label, at, dims, material, *, pitch=0, yaw=0, collision=True, navigation=None):
    actor = mesh_actor(label, "/Engine/BasicShapes/Cube", at, unreal.Rotator(pitch=pitch, yaw=yaw),
                       material, collision, navigation)
    actor.set_actor_scale3d(unreal.Vector(*dims)/100)
    return actor


def fit(label, path, at, dims, *, yaw=0, arch=False, uniform=False):
    actor = mesh_actor(label, path, at, unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    if arch and extent.x > extent.y:
        actor.set_actor_rotation(unreal.Rotator(yaw=90), True)
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    scale = [value / max(2*source, 1) for value, source in zip(dims, (extent.x, extent.y, extent.z))]
    if uniform:
        scale = [min(scale)] * 3
    elif arch and abs(actor.get_actor_rotation().yaw) > 45:
        scale[0], scale[1] = scale[1], scale[0]
    actor.set_actor_scale3d(unreal.Vector(*scale))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() - center + unreal.Vector(*at) + unreal.Vector(0, 0, extent.z),
                             False, True)
    return actor


def sign(label, title, at, yaw, *, size=25):
    actor = place(unreal.TextRenderActor, f"{PREFIX} {label}", unreal.Vector(*at), unreal.Rotator(yaw=yaw))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(title))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(size)
    text.set_text_render_color(unreal.Color(r=238, g=220, b=179, a=255))


def glow(label, at, rgb, intensity, radius):
    actor = place(unreal.PointLight, f"{PREFIX} {label}", unreal.Vector(*at), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    light.set_editor_property("intensity", float(intensity))
    light.set_editor_property("attenuation_radius", float(radius))
    light.set_editor_property("cast_shadows", False)
    return actor


def frame(label, center, extent, yaw, *, distance=1040, pitch=-45, priority=10):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    actor = place(kind, f"{PREFIX} {label} Camera", unreal.Vector(*center), unreal.Rotator())
    actor.set_editor_property("zone_id", f"crownfall.ruins.{label.lower().replace(' ', '-')}")
    actor.set_editor_property("priority", priority)
    actor.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    settings = actor.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("focus_height", 45.0)
    settings.set_editor_property("fov", 45.0)
    settings.set_editor_property("check_collision", False)
    actor.set_editor_property("local_settings", settings)


def portal_piece(door, label, depth, span, height, material, **options):
    center = door.at(sum(depth)/2, sum(span)/2, sum(height)/2)
    dims = (depth[1]-depth[0], span[1]-span[0], height[1]-height[0])
    return block(f"{door.key} {label}", center, dims, material, **options)


def portal(door, destination, floor, stone, rim):
    wall = (-98, 22)
    portal_piece(door, "Landing", (-107, LANDING_END), (-212, 212), (-185, 0), floor)
    for index in range(STEP_COUNT):
        start = LANDING_END+index*STEP_DEPTH
        height = door.tread(index)[2]-door.threshold[2]
        tread = portal_piece(door, f"Stone Tread {index+1}", (start, start+STEP_DEPTH),
                             (-212, 212), (-185, height), floor)
        tread.set_editor_property("tags", [f"CrownfallRuinsStep.{door.key}.{index+1}"])
        portal_piece(door, f"Tread Nosing {index+1}", (start+STEP_DEPTH-7, start+STEP_DEPTH-1),
                     (-210, 210), (height+.2, height+1.2), rim, collision=False)
    for side in (-1, 1):
        span = tuple(sorted((side*178, side*231)))
        portal_piece(door, f"Jamb {side:+}", wall, span, (-11, DOOR_HEIGHT), stone)
        rail_span = tuple(sorted((side*214, side*250)))
        portal_piece(door, f"Landing Wall {side:+}", (22, LANDING_END), rail_span, (-155, 106), stone)
        rail_mid = door.at((LANDING_END+STAIR_END)/2, side*232, -HEIGHT/2+34)
        rail_length = math.hypot(STAIR_END-LANDING_END, HEIGHT)
        rail_pitch = -math.degrees(math.atan2(HEIGHT, STAIR_END-LANDING_END))
        block(f"{door.key} Stair Rail {side:+}", rail_mid, (rail_length, 38, 144), stone,
              pitch=rail_pitch, yaw=door.yaw)
        block(f"{door.key} Rail Cap {side:+}", (rail_mid[0], rail_mid[1], rail_mid[2]+71),
              (rail_length, 44, 13), rim, pitch=rail_pitch, yaw=door.yaw, collision=False)
    portal_piece(door, "Door Recess Backing", (-138, -117), (-233, 233), (-45, 374), stone)
    crown = fit(f"{door.key} Weathered Voussoirs", f"{ANCIENT}/SM_Medium_Arch_01_A",
                door.at(-9, height=DOOR_HEIGHT), (115, 473, 131), arch=True)
    crown.set_editor_property("tags", [f"CrownfallRuinsCrown.{door.key}"])
    lintel = portal_piece(door, "Overhead Collision", (-100, 30), (-232, 232), (DOOR_HEIGHT, 367), stone,
                          navigation=False)
    lintel.set_actor_hidden_in_game(True)
    lintel.set_editor_property("tags", [f"CrownfallRuinsLintel.{door.key}"])

    wood = asset(f"{TEMPLE}/Materials/MI_wood_plank_02")
    for side in (-1, 1):
        span = tuple(sorted((side*3, side*145)))
        portal_piece(door, f"Timber Door Leaf {side:+}", (-113, -101), span, (4, 233), wood, collision=False)
        portal_piece(door, f"Door Strap {side:+}", (-103, -98), span, (139, 148), rim, collision=False)
        portal_piece(door, f"Door Pull {side:+}", (-101, -95), tuple(sorted((side*13, side*26))),
                     (94, 124), rim, collision=False)
    sign(f"{door.key} Entry Sign", destination, door.at(34, height=306), door.yaw, size=25)
    for side, colour in ((-1, (241, 170, 107)), (1, (172, 194, 219))):
        fit(f"{door.key} Lantern {side:+}", "/Game/Hearthvale/Meshes/Details/SM_Lantern_a",
            door.at(65, side*224, 148), (54, 56, 70), uniform=True)
        glow(f"{door.key} Lantern Light {side:+}", door.at(108, side*203, 197), colour, 72, 420)

    center = door.at(214, height=126)
    frame(f"{door.key} Doorway", center, (470, 315, 380), 11 if door == EAST_DOOR else 166,
          distance=770 if door == EAST_DOOR else 930, pitch=-43, priority=10)
    eye = unreal.Vector(*door.at(380, -44, 115))
    aim = unreal.Vector(*door.at(52, height=132))
    camera = place(unreal.CameraActor, f"{PREFIX} {door.key} Eye View", eye,
                   unreal.MathLibrary.find_look_at_rotation(eye, aim))
    camera.set_editor_property("tags", [f"CrownfallRuinsView.{door.key}"])


def slab(label, x1, x2, y1, y2, z, material, *, collision=True):
    return block(label, ((x1+x2)/2, (y1+y2)/2, z-45), (x2-x1, y2-y1, 90), material, collision=collision)


def courtyard():
    floor = asset(f"{CROWN}/MI_Stone2")
    masonry = asset(f"{CROWN}/MI_BrickStone")
    trim = asset(f"{CROWN}/MI_Stone3")
    grit = asset(f"{TEMPLE}/Materials/MI_ground_detail")
    portal(RUIN_DOOR, "Crownfall Cathedral", floor, masonry, trim)
    court_edge = RUIN_DOOR.at(STAIR_END)[0]
    slope_z = -85
    slab("Cloister Court", court_edge, 2270, -1390, 1390, GROUND, floor)
    slab("Weathered Uphill Slope", -5900, 5740, -5210, 5200, slope_z, grit, collision=False)

    # A broken cloister encloses the old garden and leaves a traversable lap on either side.
    slab("Collapsed Garden Bed", -520, 868, -602, 602, 35, grit)
    for x, label in ((-510, "West"), (855, "East")):
        block(f"Garden {label} Retaining Wall", (x, 0, 33), (53, 1226, 98), masonry)
    for y, label in ((-611, "South"), (611, "North")):
        block(f"Garden {label} Retaining Wall", (170, y, 36), (1395, 62, 105), masonry)
    for index, (x, y, yaw, height) in enumerate(((-179, 201, 8, 287), (430, -120, 71, 217),
                                                 (-331, -335, 43, 83), (601, 327, 57, 97)), 1):
        fit(f"Collapsed Stone {index}", f"{ANCIENT}/SM_Rock_0{1+index%3}", (x, y, 35),
            (540, 390, height), yaw=yaw, uniform=True)
    fit("Old Pine", f"{TEMPLE}/Meshes/Tree/SM_pine_tree", (290, 70, 35), (430, 410, 740), uniform=True)
    for index, (x, y) in enumerate(((-415, 394), (-128, -265), (481, 355), (659, -359), (-19, 493)), 1):
        fit(f"Cloister Fern {index}", f"{TEMPLE}/Meshes/Plants/SM_plant_01_Group", (x, y, 35),
            (184, 159, 92), yaw=index*39, uniform=True)

    for x, y, height, width, label in (
        (246, -1371, 253, 4000, "South"), (246, 1371, 90, 4000, "North"),
        (2250, 0, 171, 2780, "East"), (-1596, 920, 118, 930, "West North"),
        (-1596, -920, 178, 930, "West South"),
    ):
        wide = y in (-1371, 1371)
        dims = (width, 70, height) if wide else (66, width, height)
        block(f"Curtain Wall {label}", (x, y, height/2-12), dims, masonry)
    for index, x in enumerate((-955, -272, 433, 944, 1570), 1):
        y, height = (-1296, 362) if index % 2 else (-1280, 211)
        fit(f"Fragmented Colonnade {index}", f"{ANCIENT}/SM_Column_0{2+index%2}", (x, y, 0),
            (196, 206, height), yaw=index*14, uniform=True)
    for index, x in enumerate((-1230, -511, 260, 1150, 1775), 1):
        y = 1319 if index % 2 else -1200
        fit(f"Pillar Debris {index}", f"{TEMPLE}/Meshes/Pillar/SM_pillar_0{1+index}", (x, y, 0),
            (185, 173, 201), yaw=20*index, uniform=True)
        fit(f"Stone Rubble {index}", f"{ANCIENT}/SM_Stone_0{1+index}", (x+156, y-30, 0),
            (144, 128, 81), yaw=27*index, uniform=True)
    for index, (x, y, height, yaw) in enumerate(((-1910, -1580, 480, 122), (-1120, -1750, 533, 46),
                                                (250, -1790, 665, 83), (1360, -1850, 492, 21),
                                                (2520, -1160, 598, 166), (2440, 544, 474, 192),
                                                (2020, 1750, 390, 65), (-1660, 1780, 420, 205)), 1):
        fit(f"Outcrop {index}", f"{TEMPLE}/Meshes/Cliff/SM_rock_0{1+index%3}", (x, y, -88),
            (1180, 885, height), yaw=yaw, uniform=True)
    for index, (x, y, height) in enumerate(((-2690, -1640, 780), (-740, -2150, 940), (1090, -2240, 850),
                                             (2420, -1650, 740), (2860, 790, 710), (-2350, 1610, 680)), 1):
        fit(f"Ridgeline Pine {index}", f"{TEMPLE}/Meshes/Tree/SM_pine_tree", (x, y, -85),
            (640, 630, height), yaw=index*61, uniform=True)
    for index, (x, y) in enumerate(((-1790, 404), (-1603, -700), (-981, 1270), (-265, -1210),
                                       (768, -1275), (1084, 1211), (1940, 800), (2030, -602)), 1):
        ground_z = slope_z if x < court_edge else GROUND
        fit(f"Wall Edge Fern {index}", f"{TEMPLE}/Meshes/Plants/SM_plant_01_Group", (x, y, ground_z),
            (167, 118, 76), yaw=index*51, uniform=True)

    slab("Tablet Plinth Approach", 1620, 2160, -350, 350, 54, floor)
    for index in range(3):
        start = 1476+index*48
        slab(f"Tablet Tread {index+1}", start, start+48, -272, 272, 18*(index+1), floor)
    for side in (-1, 1):
        fit(f"Tablet Pilaster {side:+}", f"{ANCIENT}/SM_Column_01_A", (1990, side*254, 54),
            (142, 159, 336), uniform=True)
        glow(f"Tablet Light {side:+}", (1830, side*266, 171), (225, 181, 123), 32, 350)
    block("Tablet Pedestal", (1996, 0, 104), (194, 239, 100), masonry)
    tablet = fit("First Eclipse Tablet", f"{ANCIENT}/SM_Stone_07", (1985, 0, 154), (54, 189, 192), arch=True)
    tablet.set_editor_property("tags", ["CrownfallRuinsFirstEclipseTablet"])
    sign("Tablet Inscription", "First Eclipse Tablet", (1939, 0, 288), 180, size=22)

    kind = unreal.load_class(None, "/Script/Aetherbound.ABDiscoveryMarker")
    marker = place(kind, f"{PREFIX} First Eclipse Discovery", unreal.Vector(*TABLET)+CAPSULE_OFFSET, unreal.Rotator())
    marker.set_editor_property("discovery_id", DISCOVERY_ID)
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("First Eclipse Tablet"))
    entry.set_editor_property("location", unreal.Text(TITLE))
    entry.set_editor_property("details", unreal.Text(
        "The planets are carved in a single line above three dark suns. Below them are five hands. "
        "The watchers returned here every fifth generation to wait for the sky to darken again."))
    marker.set_editor_property("entry", entry)

    frame("Cloister", (284, 60, 140), (2020, 1450, 450), -120, distance=1220, pitch=-49, priority=2)
    frame("First Eclipse Tablet", (1740, 0, 144), (402, 540, 388), 1, distance=930, pitch=-39, priority=7)


def daylight(world):
    at = unreal.Vector(0, 0, 760)
    sun = place(unreal.DirectionalLight, f"{PREFIX} Sun", at, unreal.Rotator(pitch=-41, yaw=-53))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 3.9)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, f"{PREFIX} Skylight", at, unreal.Rotator())
    fill = sky.get_editor_property("light_component")
    fill.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fill.set_editor_property("real_time_capture", True)
    fill.set_editor_property("intensity", 1.0)
    place(unreal.SkyAtmosphere, f"{PREFIX} Atmosphere", unreal.Vector(), unreal.Rotator())
    fog = place(unreal.ExponentialHeightFog, f"{PREFIX} Haze", unreal.Vector(0, 0, -100), unreal.Rotator())
    layer = fog.get_editor_property("component")
    layer.set_editor_property("fog_density", .009)
    layer.set_editor_property("start_distance", 900.0)
    layer.set_editor_property("fog_max_opacity", .44)

    kind = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    weather = place(kind, f"{PREFIX} Regional Environment", at, unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 485)
    profile.set_editor_property("clear_fog", .009)
    profile.set_editor_property("rain_chance", .15)
    profile.set_editor_property("day_tint", unreal.LinearColor(1.0, .96, .87))
    weather.set_editor_property("profile", profile)
    weather.set_editor_property("use_custom_profile", True)
    weather.set_editor_property("sun", sun)
    weather.set_editor_property("skylight", sky)
    world.get_world_settings().set_editor_property("default_game_mode",
        asset("/Game/Aetherbound/Local/BP_ElderboomGameMode").generated_class())


def project(world, at):
    point = unreal.Vector(*at)
    support = unreal.SystemLibrary.line_trace_single(world, point+unreal.Vector(0, 0, 66),
        point-unreal.Vector(0, 0, 12), unreal.TraceTypeQuery.ECC_VISIBILITY, False, [], unreal.DrawDebugTrace.NONE, True)
    if not support or abs(support.to_tuple()[5].z-point.z) > 6:
        raise RuntimeError(f"No physical floor at Crownfall ruins waypoint {at}: {support}")
    nav = NAV.project_navigation_point(world, point, unreal.Vector(60, 60, 76))
    if nav is None or (nav-point).length2d() > 45:
        raise RuntimeError(f"No Recast floor at Crownfall ruins waypoint {at}")
    return nav


def path_length(world, start, goal):
    route = NAV.find_navigation_path(world, start, goal)
    if not route or not route.is_valid() or route.is_partial():
        raise RuntimeError(f"Disconnected Crownfall ruins waypoints {start} and {goal}")
    return round(route.get_path_length(), 1)


def connection(world, door, exit_id, title, destination, destination_tag, return_tag):
    gate = travel_exit(f"{PREFIX} {door.key} Travel", exit_id, title, destination, destination_tag,
                       unreal.Vector(*door.threshold))
    gate.set_actor_rotation(unreal.Rotator(yaw=door.yaw), True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(TRIGGER_HALF_DEPTH, 167, 118))
    tagged_start(f"{PREFIX} {door.key} Arrival", return_tag, unreal.Vector(*door.arrival)+CAPSULE_OFFSET, door.yaw)
    threshold = project(world, door.threshold)
    travel_length = path_length(world, project(world, door.approach), threshold)
    return_length = path_length(world, project(world, door.arrival), threshold)
    for index in range(STEP_COUNT):
        project(world, door.tread(index))
    return {"exit_id": exit_id, "return_tag": return_tag, "threshold": door.threshold,
            "arrival": door.arrival, "yaw": door.yaw, "approach_cm": travel_length, "return_cm": return_length}


def build(world):
    is_ruins = world.get_path_name().split(".", 1)[0] == RUINS
    if is_ruins:
        courtyard()
        daylight(world)
        default = tagged_start(f"{PREFIX} Default Arrival", "DefaultArrival", unreal.Vector(*START)+CAPSULE_OFFSET, 0)
        volume = place(unreal.NavMeshBoundsVolume, f"{PREFIX} Cloister Navigation", unreal.Vector(30, 0, 340), unreal.Rotator())
        if not NAV.configure_navigation_volume(volume, unreal.Vector(5160, 3230, 1250)):
            raise RuntimeError("Could not configure the ruin navigation volume")
    else:
        portal(EAST_DOOR, TITLE, asset(f"{CROWN}/MI_Stone2"), asset(f"{CROWN}/MI_BrickStone"),
               asset(f"{CROWN}/MI_Stone3"))
        level_actors = ACTORS.get_all_level_actors()
        default = next(actor for actor in level_actors if isinstance(actor, unreal.PlayerStart) and
                       str(actor.get_editor_property("player_start_tag")) == "DefaultArrival")
        volume = next(actor for actor in level_actors if actor.get_actor_label() == "Crownfall Nave and Gallery Navigation")
    yield
    tiles, projected = NAV.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Crownfall navigation could not rebuild")
    if is_ruins:
        link = connection(world, RUIN_DOOR, RUINS_EXIT, "Crownfall Cathedral", CATHEDRAL, CATHEDRAL_TAG, RUINS_TAG)
        cycle = [project(world, at) for at in (START, NORTH_BEND, NORTH_ARCADE, NORTH_EXIT, FORECOURT,
                                                TABLET, FORECOURT, SOUTH_EXIT, SOUTH_WALK, SOUTH_BEND, START)]
        route = [path_length(world, start, goal) for start, goal in zip(cycle, cycle[1:])]
    else:
        link = connection(world, EAST_DOOR, CATHEDRAL_EXIT, TITLE, RUINS, RUINS_TAG, CATHEDRAL_TAG)
        approach = project(world, EAST_DOOR.approach)
        route = [path_length(world, project(world, (20, 1140, 0)), approach)]
        exit_class = unreal.load_class(None, "/Script/Aetherbound.ABTravelExit")
        for gate in unreal.GameplayStatics.get_all_actors_of_class(world, exit_class):
            if str(gate.get_editor_property("exit_id")) == CATHEDRAL_EXIT:
                continue
            point = NAV.project_navigation_point(world, gate.get_actor_location(), unreal.Vector(60, 60, 165))
            if point is None:
                raise RuntimeError(f"Existing exit {gate.get_actor_label()} lost its Recast coverage")
            path_length(world, approach, point)
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {world.get_name()}")
    return {"nav_tiles": tiles, "connection": link, "walk_legs_cm": route}


def main():
    world = WORLDS.get_editor_world()
    if not world or world.get_path_name().split(".", 1)[0] not in (CATHEDRAL, RUINS):
        raise RuntimeError("Use L_CrownfallRuins or L_Crownfall as the Unreal Editor startup map")
    operation = build(world)

    def tick(_):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration as completed:
            output = Path(unreal.Paths.project_saved_dir()) / "FabImport"
            output.mkdir(parents=True, exist_ok=True)
            (output/"CrownfallRuinsCommission.json").write_text(json.dumps(completed.value, indent=2)+"\n",
                                                              encoding="utf-8")
            unreal.log(f"AB_CROWNFALL_RUINS_COMMISSION_OK {completed.value}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)


if __name__ == "__main__":
    main()
