"""Build the Highcrest Castle gate court, its rampart loop and the capital return."""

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

CASTLE = "/Game/Aetherbound/World/Eldervale/HighcrestCastle/L_HighcrestCastle"
CAPITAL = "/Game/Aetherbound/World/Eldervale/Highcrest/L_Highcrest"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
KIT = "/Game/Kingdom_Capital"
RAMP_HEIGHT = 330
RAMP_START = 1625
RAMP_END = 2725
RAMP_SIDE = 645
RAMP_WIDTH = 475
COURT = (860, 0, 0)
NORTH_FOOT = (1320, RAMP_SIDE, 0)
NORTH_CREST = (2920, RAMP_SIDE, RAMP_HEIGHT)
LOOKOUT = (3420, 0, RAMP_HEIGHT)
SOUTH_CREST = (2920, -RAMP_SIDE, RAMP_HEIGHT)
SOUTH_FOOT = (1320, -RAMP_SIDE, 0)
LOOP = (COURT, NORTH_FOOT, NORTH_CREST, LOOKOUT, SOUTH_CREST, SOUTH_FOOT, COURT)


def load(path):
    asset = ASSETS.load_asset(path)
    if not asset:
        raise RuntimeError(f"Missing Highcrest Castle asset {path}")
    return asset


def block(name, cube, material, center, size, *, pitch=0, collision=True):
    actor = place(unreal.StaticMeshActor, f"Castle {name}", unreal.Vector(*center), unreal.Rotator(pitch=pitch))
    component = actor.static_mesh_component
    component.set_static_mesh(cube)
    component.set_material(0, material)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor


def prop(name, mesh, base, bounds, yaw=0):
    position = unreal.Vector(*base)
    actor = place(unreal.StaticMeshActor, f"Castle {name}", position, unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    # Place against the actual bounds because kit pieces have different pivot heights.
    x, y = (extent.y, extent.x) if yaw % 180 == 90 else (extent.x, extent.y)
    width, depth = (bounds[1], bounds[0]) if yaw % 180 == 90 else (bounds[0], bounds[1])
    actor.set_actor_scale3d(unreal.Vector(width / (2 * x), depth / (2 * y), bounds[2] / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + position - center + unreal.Vector(0, 0, extent.z),
                             False, True)


def sign(name, message, at, yaw, size=36):
    actor = place(unreal.TextRenderActor, f"Castle {name}", unreal.Vector(*at), unreal.Rotator(yaw=yaw))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(message))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_text_render_color(unreal.Color(246, 225, 167, 255))
    text.set_world_size(size)


def build_walkways(cube, paving, stone, trim):
    for name, x1, x2, width, z in (
        ("Gate Approach", -1300, -390, 690, 0),
        ("Royal Court", -445, 1640, 2120, 0),
        ("Rampart Promenade", 2710, 3910, 2220, RAMP_HEIGHT),
    ):
        block(name, cube, paving, ((x1+x2)/2, 0, z-110), (x2-x1, width, 220))

    for name, x, y, top, sx, sy, h in (
        ("Approach End", -1290, 0, 0, 55, 700, 210),
        ("West Span North", -870, 350, 0, 835, 54, 170),
        ("West Span South", -870, -350, 0, 835, 54, 170),
        ("Court West North", -430, 705, 0, 56, 700, 175),
        ("Court West South", -430, -705, 0, 56, 700, 175),
        ("Court North", 595, 1050, 0, 2090, 56, 170),
        ("Court South", 595, -1050, 0, 2090, 56, 170),
        ("Court East Center", 1630, 0, 0, 60, 814, 195),
        ("Court East North", 1630, 978, 0, 60, 200, 182),
        ("Court East South", 1630, -978, 0, 60, 200, 182),
        ("Promenade North", 3300, 1100, RAMP_HEIGHT, 1220, 56, 164),
        ("Promenade South", 3300, -1100, RAMP_HEIGHT, 1220, 56, 164),
        ("Promenade East", 3890, 0, RAMP_HEIGHT, 65, 2210, 190),
        ("Promenade West Center", 2720, 0, RAMP_HEIGHT, 55, 810, 180),
        ("Promenade West North", 2720, 992, RAMP_HEIGHT, 60, 230, 180),
        ("Promenade West South", 2720, -992, RAMP_HEIGHT, 60, 230, 180),
    ):
        block(name, cube, stone, (x, y, top+h/2), (sx, sy, h))
        block(f"{name} Coping", cube, trim, (x, y, top+h+1), (sx+9, sy+9, 15), collision=False)

    run = RAMP_END - RAMP_START
    angle = math.atan2(RAMP_HEIGHT, run)
    midpoint = (RAMP_START + RAMP_END) / 2
    slope = math.hypot(run, RAMP_HEIGHT)
    pitch = math.degrees(angle)
    for direction, y in (("North", RAMP_SIDE), ("South", -RAMP_SIDE)):
        block(f"{direction} Ramp", cube, paving,
              (midpoint + math.sin(angle)*55, y, RAMP_HEIGHT/2 - math.cos(angle)*55),
              (slope+28, RAMP_WIDTH, 110), pitch=pitch)
        for side, edge in (("Inner", y - RAMP_WIDTH/2), ("Outer", y + RAMP_WIDTH/2)):
            block(f"{direction} Ramp {side} Rail", cube, stone,
                  (midpoint - math.sin(angle)*76, edge, RAMP_HEIGHT/2 + math.cos(angle)*76),
                  (slope+34, 55, 152), pitch=pitch)
        for index in range(1, 10):
            x = RAMP_START + run * index/10
            z = RAMP_HEIGHT * index/10
            block(f"{direction} Ramp Inlay {index}", cube, trim, (x, y, z+1.5), (9, 410, 3),
                  pitch=pitch, collision=False)


def dress_court(cube, stone, trim):
    tower = load(f"{KIT}/Meshes/Buildings/SM_circular_module_04")
    pillar = load(f"{KIT}/Meshes/Pillar/SM_pillar_02")
    pot = load(f"{KIT}/Meshes/Flower_pot/SM_flower_pot")
    cypress = load(f"{KIT}/Meshes/Cypress/SM_cypress_01")
    banner = load(f"{KIT}/Meshes/Flags/SM_flag_02")
    bench = load("/Game/Hearthvale/Meshes/Furniture/SM_Bench_A")
    lantern = load("/Game/Hearthvale/Meshes/Details/SM_Lantern_a")

    for side, y in (("North", 1), ("South", -1)):
        prop(f"{side} Gate Turret", tower, (-385, y*780, -110), (550, 570, 1050), 90)
        prop(f"{side} Keep Turret", tower, (3980, y*700, 75), (790, 800, 1460), 90)
        prop(f"{side} Gate Column", pillar, (-390, y*332, 0), (106, 112, 575), 90)
        prop(f"{side} Keep Column", pillar, (3801, y*325, RAMP_HEIGHT), (107, 107, 570), 90)
        prop(f"{side} Gate Flag", banner, (-490, y*470, 265), (38, 185, 307), 90)
        prop(f"{side} Keep Flag", banner, (3725, y*470, 600), (40, 225, 355), 90)
        prop(f"{side} Rampart Bench", bench, (3470, y*915, RAMP_HEIGHT), (78, 218, 108), 90)
        for index, x in enumerate((75, 570, 1065), 1):
            prop(f"{side} Court Planter {index}", pot, (x, y*900, 0), (157, 140, 104))
            prop(f"{side} Court Cypress {index}", cypress, (x, y*900, 80), (150, 135, 430))
        for name, x, ypos, z in (
            ("Gate", -755, 283, 0),
            ("Court", 1430, 960, 0),
            ("Rampart", 3510, 990, RAMP_HEIGHT),
        ):
            block(f"{side} {name} Lamp Plinth", cube, stone, (x, y*ypos, z+53), (57, 56, 106),
                  collision=False)
            prop(f"{side} {name} Lamp", lantern, (x, y*ypos, z+106), (42, 43, 72))

    block("Gate Lintel", cube, trim, (-392, 0, 555), (127, 820, 78), collision=False)
    block("Keep Facade", cube, stone, (3930, 0, 736), (125, 1360, 830), collision=False)
    block("Keep Facade Crown", cube, trim, (3875, 0, 1150), (188, 1415, 71), collision=False)
    block("Keep Lintel", cube, trim, (3782, 0, 880), (72, 660, 80), collision=False)
    block("Court Inlay", cube, trim, (625, 0, 1), (1450, 248, 2), collision=False)

    gate = load("/Game/Crownfall/Assets/AltarAssets/SM_S_AltarDoors")
    prop("Keep Doors", gate, (3805, 0, RAMP_HEIGHT+8), (95, 528, 502), 90)
    statue = load("/Game/Crownfall/Assets/KnightSet/SM_S_KnightStatueV2")
    for direction, y in (("North", 1), ("South", -1)):
        block(f"{direction} Sentinel Base", cube, stone, (3735, y*575, RAMP_HEIGHT+35), (132, 132, 70),
              collision=False)
        prop(f"{direction} Sentinel", statue, (3735, y*575, RAMP_HEIGHT+70), (140, 144, 198), 90)

    sign("Arrival Pennant", "Highcrest Castle", (-456, 0, 490), 180, size=52)
    sign("Return Marker", "Highcrest Capital", (-1200, 0, 246), 0)
    sign("Keep Marker", "The Crown Rampart", (3740, 0, 932), 180, size=54)


def frame_castle():
    camera_type = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    for name, center, extent, distance, pitch, yaw, priority in (
        ("Approach", (160, 0, 260), (1470, 1190, 850), 1070, -32, 18, 1),
        ("Court", (1230, 0, 250), (1050, 1400, 850), 1250, -47, 32, 2),
        ("Promenade", (3310, 0, 470), (680, 1360, 820), 1260, -39, 18, 3),
    ):
        zone = place(camera_type, f"Castle {name} Camera", unreal.Vector(*center), unreal.Rotator())
        zone.set_editor_property("zone_id", f"highcrest_castle.{name.lower()}")
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("focus_height", 36.0)
        settings.set_editor_property("fov", 52.0)
        zone.set_editor_property("local_settings", settings)

    sun = place(unreal.DirectionalLight, "Castle Sun", unreal.Vector(1200, -650, 1400),
                unreal.Rotator(pitch=-42, yaw=-30))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 5.2)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Castle Sky Fill", unreal.Vector(1000, 0, 730), unreal.Rotator())
    component = sky.get_editor_property("light_component")
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("real_time_capture", True)
    component.set_editor_property("intensity", 0.8)
    place(unreal.SkyAtmosphere, "Castle Sky Atmosphere", unreal.Vector(), unreal.Rotator())
    environment_type = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    environment = place(environment_type, "Castle Regional Weather", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 427)
    profile.set_editor_property("rain_chance", 0.19)
    profile.set_editor_property("mist_chance", 0.22)
    profile.set_editor_property("clear_fog", 0.008)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("profile", profile)
    environment.set_editor_property("sun", sun)
    environment.set_editor_property("skylight", sky)


def check_loop(world):
    nav = unreal.WBLevelTools
    projected = []
    for point in LOOP:
        sample = unreal.Vector(*point)
        result = nav.project_navigation_point(world, sample, NAV_EXTENT)
        if result is None or abs(result.z - sample.z) > 35:
            raise RuntimeError(f"Rampart navigation missed its intended floor at {point}")
        projected.append(result)

    lengths = []
    for start, goal in zip(projected, projected[1:]):
        path = nav.find_navigation_path(world, start, goal)
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"Highcrest Castle loop is disconnected from {start} to {goal}")
        lengths.append(round(path.get_path_length()))
    if any(length > 2370 for length in lengths):
        raise RuntimeError(f"The circuit detours around an authored leg: {lengths}")
    return lengths


def commission():
    if not ASSETS.does_asset_exist(CAPITAL):
        raise RuntimeError("Commission Highcrest before its castle")
    if not ASSETS.does_asset_exist(CASTLE) and not LEVELS.new_level(CASTLE, False):
        raise RuntimeError(f"Could not create {CASTLE}")
    world = world_for(CASTLE)
    world.get_world_settings().set_editor_property("default_game_mode", load(GAME_MODE).generated_class())
    cube = load("/Engine/BasicShapes/Cube")
    paving = load(f"{KIT}/Materials/MI_floor")
    stone = load(f"{KIT}/Materials/MI_wall")
    trim = load(f"{KIT}/Materials/MI_bricks")
    build_walkways(cube, paving, stone, trim)
    dress_court(cube, stone, trim)
    frame_castle()

    default = tagged_start("Castle Default Start", "DefaultArrival", unreal.Vector(-610, -100, 0) + CAPSULE_OFFSET, 0)
    arrival = tagged_start("Castle Arrival from Highcrest", "HighcrestCastle.FromHighcrest",
                           unreal.Vector(-600, 110, 0) + CAPSULE_OFFSET, 0)
    gate = travel_exit("Castle Return to Highcrest", "highcrest-castle.to-highcrest", "Highcrest Capital",
                       CAPITAL, "Highcrest.FromCastle", unreal.Vector(-1115, 0, 0))
    volume = place(unreal.NavMeshBoundsVolume, "Castle Walkway Navigation", unreal.Vector(1310, 0, 250),
                   unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(5420, 2410, 1320)):
        raise RuntimeError("Could not set the Castle navigation bounds")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Highcrest Castle did not build Recast navigation")

    lengths = check_loop(world)
    returned = validate_route(world, default, gate, arrival)
    folder = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    folder.mkdir(parents=True, exist_ok=True)
    report = {"map": CASTLE, "nav_tiles": tiles, "rise_cm": RAMP_HEIGHT, "loop_legs_cm": lengths, "return": returned}
    (folder / "HighcrestCastleCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_CASTLE_COMMISSION_OK {report}")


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
