"""Commission Highcrest's western terraces with the owned Kingdom Capital kit."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, ground, map_label, place,
    tagged_start, travel_exit, validate_route, wait_for_navigation, world_for,
)
from highcrest_district import KIT, build_highcrest_district, load

WORLD = "/Game/Aetherbound/World"
REGION = f"{WORLD}/Eldervale"
OVERWORLD = f"{WORLD}/Overworld/L_EldervaleOverworld"
HIGHCREST = f"{REGION}/Highcrest/L_Highcrest"
FAYMERE = f"{REGION}/Faymere/L_Faymere"
CROWNFALL = f"{REGION}/Crownfall/L_Crownfall"
CASTLE = f"{REGION}/HighcrestCastle/L_HighcrestCastle"
ZEPPELIN = f"{REGION}/ZeppelinStation/L_ZeppelinStation"
NAV_LABEL = "Highcrest District Navigation"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
LOWER_GATE = (-13410, 14460, 7210)
STAIR_FOOT = (-14720, 14100, 7204)
UPPER_LANDING = (-17150, 14083, 7794)
PLAZA = (-17900, 11100, 7794)
TERRACE = (-17660, 7470, 7794)


@dataclass(frozen=True)
class Route:
    level: str
    label: str
    exit_id: str
    destination_start: str
    local_return: str
    gate: tuple[int, int, int]
    arrival: tuple[int, int, int]
    yaw: float


ROUTES = (
    Route(OVERWORLD, "Eldervale Overworld", "overworld", "Overworld.FromHighcrest", "Highcrest.FromOverworld",
          (-11680, 14160, 7150), (-12850, 14180, 7195), 180),
    Route(FAYMERE, "Faymere River Village", "faymere", "Faymere.FromHighcrest", "Highcrest.FromFaymere",
          (-14400, 15310, 7204), (-13800, 14800, 7204), 175),
    Route(CROWNFALL, "Crownfall Cathedral", "crownfall", "Crownfall.FromHighcrest", "Highcrest.FromCrownfall",
          (-18100, 5650, 7794), (-17620, 6570, 7794), 83),
    Route(CASTLE, "Highcrest Castle", "castle", "HighcrestCastle.FromHighcrest", "Highcrest.FromCastle",
          (-17750, 9430, 7794), (-17740, 10060, 7794), 90),
    Route(ZEPPELIN, "Zeppelin Station", "zeppelin", "ZeppelinStation.FromHighcrest", "Highcrest.FromZeppelin",
          (-15260, 10720, 7794), (-16000, 10600, 7794), 180),
)


def nav_point(world, at, purpose, extent=NAV_EXTENT):
    point = unreal.Vector(*at)
    projected = unreal.WBLevelTools.project_navigation_point(world, point, extent)
    if projected is None or (projected - point).length2d() > extent.x:
        raise RuntimeError(f"{purpose} missed the navigation mesh at {point}")
    return projected


def walk_distance(world, start, finish):
    path = unreal.WBLevelTools.find_navigation_path(world, start, finish)
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"No complete path from {start} to {finish}")
    return round(path.get_path_length(), 1)


def open_district():
    if not ASSETS.does_asset_exist(HIGHCREST) and not LEVELS.new_level(HIGHCREST, False):
        raise RuntimeError("Could not create the Highcrest district")
    world = world_for(HIGHCREST)
    settings = world.get_world_settings()
    settings.set_editor_property("default_game_mode", ASSETS.load_asset(GAME_MODE).generated_class())
    build_highcrest_district()
    return world


def camera_zone(label, at, extent, pitch, yaw, distance, priority):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    actor = place(kind, label, unreal.Vector(*at), unreal.Rotator())
    actor.set_editor_property("zone_id", label.lower().replace(" ", "."))
    actor.set_editor_property("priority", priority)
    actor.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    values = actor.get_editor_property("local_settings")
    values.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
    values.set_editor_property("distance", distance)
    values.set_editor_property("focus_height", 47.0)
    values.set_editor_property("fov", 45.0)
    actor.set_editor_property("local_settings", values)


def highcrest_framing():
    camera_zone("Highcrest Terraces Camera", (-15700, 10500, 7600), (5200, 6300, 2080),
                -36, -133, 1280.0, 1)
    camera_zone("Highcrest Stair Camera", (-15760, 14140, 7500), (1350, 950, 850),
                -37, -133, 1360.0, 5)
    camera_zone("Highcrest Plaza Camera", (-17700, 10450, 7800), (1650, 1850, 700),
                -34, -126, 1430.0, 4)
    kind = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    environment = place(kind, "Highcrest Day and Weather", unreal.Vector(*LOWER_GATE), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 323)
    profile.set_editor_property("clear_fog", .008)
    profile.set_editor_property("rain_chance", .16)
    profile.set_editor_property("mist_chance", .11)
    profile.set_editor_property("day_tint", unreal.LinearColor(1.0, .97, .92, 1.0))
    environment.set_editor_property("profile", profile)
    environment.set_editor_property("use_custom_profile", True)
    at = unreal.Vector(-16000, 11000, 10000)
    sun = place(unreal.DirectionalLight, "Highcrest Sun", at, unreal.Rotator(pitch=-42, yaw=-143))
    lamp = sun.get_editor_property("light_component")
    lamp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lamp.set_editor_property("intensity", 4.5)
    lamp.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Highcrest Sky", at, unreal.Rotator())
    sky.get_editor_property("light_component").set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    place(unreal.SkyAtmosphere, "Highcrest Atmosphere", at, unreal.Rotator())
    environment.set_editor_property("sun", sun)
    environment.set_editor_property("skylight", sky)


def lettering(label, display, position, size=38, yaw=42):
    sign = place(unreal.TextRenderActor, label, position, unreal.Rotator(pitch=38, yaw=yaw))
    text = sign.get_editor_property("text_render")
    text.set_text(unreal.Text(display))
    text.set_world_size(size)
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_text_render_color(unreal.Color(255, 236, 190, 255))


def marker(label, display, at, *, yaw=42):
    mesh = ASSETS.load_asset("/Game/Hearthvale/Meshes/Planks/SM_Beam_A_300")
    if not mesh:
        raise RuntimeError("The Hearthvale waypost beam is missing")
    post = place(unreal.StaticMeshActor, f"{label} Post", at, unreal.Rotator(pitch=90, yaw=yaw))
    component = post.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, False)
    lettering(f"{label} Sign", display, at + unreal.Vector(0, 0, 275), yaw=yaw)


def main_district(routes):
    world = open_district()
    highcrest_framing()
    bounds = place(unreal.NavMeshBoundsVolume, NAV_LABEL, unreal.Vector(-15600, 10400, 7800), unreal.Rotator())
    nav = unreal.WBLevelTools
    if not nav.configure_navigation_volume(bounds, unreal.Vector(9300, 12200, 2500)):
        raise RuntimeError("Highcrest's district navigation bounds were not created")
    yield from wait_for_navigation(world)
    tiles, start_on_nav = nav.build_navigation_for_start(bounds, unreal.Vector(*LOWER_GATE))
    if not tiles or not start_on_nav:
        raise RuntimeError(f"Recast missed the city gate after building {tiles} tiles")
    anchors = [
        nav_point(world, location, name) for name, location in
        (("City Gate", LOWER_GATE), ("Marble stair foot", STAIR_FOOT), ("Upper landing", UPPER_LANDING),
         ("Terrace Plaza", PLAZA), ("Crownfall Terrace", TERRACE))
    ]
    if anchors[2].z - anchors[1].z < 460:
        raise RuntimeError("The district must connect distinct stair elevations")
    legs = [walk_distance(world, a, b) for a, b in zip(anchors, anchors[1:])]
    initial = tagged_start("Highcrest City Gate Arrival", "DefaultArrival", anchors[0] + CAPSULE_OFFSET, 180)
    lettering("Highcrest District Name", "Highcrest Capital", anchors[0] + unreal.Vector(130, -280, 310), 64)
    marker("Highcrest Marble Stair", "Terrace Plaza", anchors[1] + unreal.Vector(0, 260, 0))
    marker("Highcrest Crownfall Terrace", "Crownfall Terrace", anchors[-1] + unreal.Vector(-370, 100, 0))

    ends = {}
    for route in routes:
        gate_position = nav_point(world, route.gate, route.label)
        arrival_position = nav_point(world, route.arrival, route.local_return)
        gate = travel_exit(f"Highcrest Trail to {route.label}", f"highcrest.to-{route.exit_id}", route.label,
                           route.level, route.destination_start, gate_position)
        arrival = tagged_start(f"Highcrest Arrival from {route.label}", route.local_return,
                               arrival_position + CAPSULE_OFFSET, route.yaw)
        marker(f"Highcrest Way to {route.label}", route.label, gate_position + unreal.Vector(0, 230, 0))
        ends[route.exit_id] = (gate, arrival)
    for gate, arrival in ends.values():
        validate_route(world, initial, gate, arrival, *(other for _, other in ends.values() if other != arrival),
                       save=False)
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the commissioned Highcrest district")
    return {"nav_tiles": tiles, "walking_legs_cm": legs, "terrace_rise_cm": round(anchors[2].z - anchors[1].z, 1)}


def linked_map(level, location, gate_at, return_at, exit_id, return_tag, *, title="Highcrest Capital"):
    world = world_for(level)
    yield
    gate_position = nav_point(world, gate_at, f"{location} road to Highcrest")
    return_position = nav_point(world, return_at, f"{location} arrival from Highcrest")
    gate = travel_exit(f"{location} Entrance to Highcrest", f"{exit_id}.to-highcrest", title,
                       HIGHCREST, f"Highcrest.From{location}", gate_position)
    arrival = tagged_start(f"{location} Arrival from Highcrest", return_tag,
                           return_position + CAPSULE_OFFSET, -110)
    if level == OVERWORLD:
        map_label("Highcrest Capital Overworld Label", title, gate_position)
        for index, (x, y, scale) in enumerate(((9200, -1450, .19), (9240, -2070, .16), (8970, -1745, .23)), 1):
            terrain = ground(world, x, y, terrain_labels=("overworldterrain",), top=4500, bottom=-1000)
            landmark = place(unreal.StaticMeshActor, f"Highcrest Overworld Dome {index}", terrain, unreal.Rotator())
            component = landmark.static_mesh_component
            component.set_static_mesh(load(f"{KIT}/Meshes/Buildings/SM_circular_module_02"))
            component.set_collision_profile_name("NoCollision")
            unreal.WBLevelTools.set_component_navigation(component, False)
            landmark.set_actor_scale3d(unreal.Vector(scale, scale, scale))
            center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
            landmark.set_actor_location(terrain + terrain - center + unreal.Vector(0, 0, extent.z), False, True)
    else:
        marker(f"{location} Highcrest Road", title, gate_position + unreal.Vector(0, -170, 0), yaw=90)
    default = next(a for a in ACTORS.get_all_level_actors() if isinstance(a, unreal.PlayerStart) and
                   str(a.get_editor_property("player_start_tag")) == "DefaultArrival")
    return validate_route(world, default, gate, arrival)


def overworld_link():
    world = world_for(OVERWORLD)
    options = {"terrain_labels": ("overworldterrain",), "top": 4500, "bottom": -1000}
    gate = ground(world, 8660, -1750, **options)
    arrival = ground(world, 8030, -1950, **options)
    return (yield from linked_map(OVERWORLD, "Overworld", (gate.x, gate.y, gate.z + 94),
                                 (arrival.x, arrival.y, arrival.z + 94), "overworld", "Overworld.FromHighcrest"))


def faymere_link():
    world = world_for(FAYMERE)
    options = {"terrain_labels": ("landscape", "landscape2"), "top": 6300, "bottom": -1000}
    gate = ground(world, -1810, 2820, **options)
    arrival = ground(world, -1310, 2860, **options)
    return (yield from linked_map(FAYMERE, "Faymere", (gate.x, gate.y, gate.z + 94),
                                 (arrival.x, arrival.y, arrival.z + 94), "faymere", "Faymere.FromHighcrest"))


def commission():
    # First build the core routes. Re-run once the optional castle and station levels are commissioned.
    routes = [route for route in ROUTES if ASSETS.does_asset_exist(route.level)]
    if any(route not in routes for route in ROUTES[:3]):
        raise RuntimeError("Commission the Eldervale overworld, Faymere and Crownfall before Highcrest")
    report = {"district": (yield from main_district(routes))}
    report["overworld"] = yield from overworld_link()
    report["faymere"] = yield from faymere_link()
    report["crownfall"] = yield from linked_map(CROWNFALL, "Crownfall", (1040, -635, 94), (1260, -240, 94),
                                                "crownfall", "Crownfall.FromHighcrest")
    report["destinations"] = [route.label for route in routes]
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport"
    output.mkdir(parents=True, exist_ok=True)
    (output / "HighcrestCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_HIGHCREST_COMMISSION_OK {report}")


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
