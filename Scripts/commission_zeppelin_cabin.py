"""Build the moored zeppelin's passenger cabin and link it to the station gallery."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_zeppelin_station import GAME_MODE, LANDMARKS, STATION, camera, floor_point, sign
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit,
    validate_route, wait_for_navigation, world_for,
)

CABIN = f"{STATION.rsplit('/', 1)[0]}/Cabin/L_ZeppelinCabin"
ASSET_ROOT = "/Game/Steampunk_Zepline_Station"
MATERIAL_ROOT = f"{ASSET_ROOT}/Materials/Materials_instances"
MESH_ROOT = f"{ASSET_ROOT}/Meshes/interior_Set"

STATION_BOARD = (-1040, 3500, 1130)
STATION_RETURN = (-1600, 3500, 1130)
CABIN_ARRIVAL = (-415, 0, 0)
CABIN_DEFAULT = (-385, 100, 0)
CABIN_EXIT = (-780, 0, 0)
CHART_APPROACH = (555, -35, 0)
CHART_TABLETOP = (555, -190, 82)
OBSERVATION = (695, 125, 0)


def asset(path):
    loaded = ASSETS.load_asset(path)
    if not loaded:
        raise RuntimeError(f"Could not load cabin asset {path}")
    return loaded


def block(name, material, center, size, *, collision=True, visible=True):
    actor = place(unreal.StaticMeshActor, f"Zeppelin Cabin {name}", unreal.Vector(*center), unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(asset("/Engine/BasicShapes/Cube"))
    component.set_material(0, material)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    actor.set_actor_hidden_in_game(not visible)
    if not visible:
        component.set_editor_property("cast_shadow", False)
    return actor


def prop(name, mesh, at, height, yaw=0, *, width=None):
    actor = place(unreal.StaticMeshActor, f"Zeppelin Cabin {name}", unreal.Vector(*at), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(f"{MESH_ROOT}/{mesh}"))
    component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    scale = height / (extent.z * 2.0)
    if width is None:
        actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    else:
        # Native station windows face X. When facing Y, their width follows world X.
        actor.set_actor_scale3d(unreal.Vector(scale, width / (extent.x * 2.0), scale))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*at) - center
                             + unreal.Vector(0, 0, extent.z), False, True)
    return actor


def cabin_sign(name, text, at, yaw, size=17):
    actor = place(unreal.TextRenderActor, f"Zeppelin Cabin {name}", unreal.Vector(*at),
                  unreal.Rotator(pitch=8, yaw=yaw))
    component = actor.get_editor_property("text_render")
    component.set_text(unreal.Text(text))
    component.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    component.set_text_render_color(unreal.Color(246, 224, 183, 255))
    component.set_world_size(size)


def point_light(name, at, colour, intensity, radius):
    actor = place(unreal.PointLight, f"Zeppelin Cabin {name}", unreal.Vector(*at), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("light_color", unreal.Color(*colour, 255))
    light.set_editor_property("intensity", intensity)
    light.set_editor_property("attenuation_radius", radius)
    light.set_editor_property("cast_shadows", False)


def furnish():
    floor = asset(f"{MATERIAL_ROOT}/MI_Wooden_Floor_02")
    wood = asset(f"{MATERIAL_ROOT}/MI_Wooden_01")
    bronze = asset(f"{MATERIAL_ROOT}/MI_Bronze_01")
    metal = asset(f"{MATERIAL_ROOT}/MI_Metal_03")
    for index, x in enumerate((-615, -205, 205, 615), start=1):
        block(f"Deck planks {index}", floor, (x, 0, -24), (410, 700, 48))

    block("Aft bulkhead", wood, (-840, 0, 218), (40, 700, 436))
    block("Forward bulkhead", wood, (840, 0, 218), (40, 700, 436))
    block("Ceiling", metal, (0, 0, 432), (1720, 722, 36))
    for index, x in enumerate((-620, -205, 205, 620), start=1):
        block(f"Ceiling rib {index}", bronze, (x, 0, 409), (26, 715, 28), collision=False)
    for side in (-1, 1):
        y = side * 345
        block(f"Hull below windows {side}", wood, (0, y, 62), (1680, 30, 124))
        block(f"Hull above windows {side}", wood, (0, y, 357), (1680, 30, 158))
        for index, (left, right) in enumerate(((-840, -548), (-300, -124), (124, 300), (548, 840)), start=1):
            block(f"Window pier {side} {index}", wood, ((left + right) / 2, y, 201),
                  (right - left, 30, 154))
        for index, x in enumerate((-424, 0, 424), start=1):
            prop(f"Passenger window {side} {index}", "SM_Window_01", (x, side * 337, 124), 154,
                 yaw=90 if side < 0 else -90, width=248)
            block(f"Window collision {side} {index}", wood, (x, y, 201), (248, 18, 154),
                  visible=False)
        for z in (105, 292):
            block(f"Hull trim {side} {z}", bronze, (0, side * 326, z), (1650, 16, 16), collision=False)

    for index, (x, y) in enumerate(((-190, 262), (220, 262), (-230, -260)), start=1):
        prop(f"Passenger bench {index}", "SM_Station_Bench_01", (x, y, 0), 89,
             yaw=0 if y < 0 else 180)
        block(f"Bench collision {index}", wood, (x, y, 29), (164, 88, 58), visible=False)
    prop("Aft luggage", "SM_Luggage_01", (-600, 249, 0), 51, yaw=100)
    prop("Stacked luggage", "SM_Luggage_02", (-655, 260, 0), 58, yaw=70)

    prop("Navigator table", "SM_Table_01", (CHART_TABLETOP[0], CHART_TABLETOP[1], 0), 82)
    block("Table collision", wood, (CHART_TABLETOP[0], CHART_TABLETOP[1], 41), (126, 176, 82),
          visible=False)
    prop("Folded navigation chart", "SM_Papers_Folded_01", (580, -181, CHART_TABLETOP[2]), 4, yaw=21)
    cabin_sign("Chart table plate", "Navigator's chart table", (556, -316, 159), 90)
    cabin_sign("Passenger hatch plate", "Passenger hatch / Zeppelin Station", (-819, 0, 254), 0)
    cabin_sign("Forward plaque", "Forward observation", (818, 30, 247), 180)
    block("Passenger hatch frame", bronze, (-818, 0, 137), (17, 202, 274), collision=False)
    block("Passenger hatch face", metal, (-805, 0, 126), (18, 174, 251), collision=False)

    for index, x in enumerate((-550, 0, 560), start=1):
        point_light(f"Passenger lamp {index}", (x, 20, 351), (255, 224, 181), 1750, 630)
    point_light("Window bounce", (325, 270, 249), (166, 202, 243), 970, 650)

    place(unreal.SkyAtmosphere, "Zeppelin Cabin sky", unreal.Vector(0, 0, 0), unreal.Rotator())
    sun = place(unreal.DirectionalLight, "Zeppelin Cabin daylight", unreal.Vector(0, 0, 0),
                unreal.Rotator(pitch=-37, yaw=144))
    sun.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", 3.2)
    world_clock = place(unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController"),
                        "Zeppelin Cabin Environment", unreal.Vector(0, 0, 0), unreal.Rotator())
    profile = world_clock.get_editor_property("profile")
    profile.set_editor_property("sheltered", True)
    world_clock.set_editor_property("profile", profile)
    world_clock.set_editor_property("use_custom_profile", True)

    camera("Zeppelin Cabin Salon Camera", "zeppelin.cabin.salon", (30, 0, 185), (880, 355, 260),
           530.0, -26, -26, 58.0, 1)
    camera("Zeppelin Cabin Hatch Camera", "zeppelin.cabin.hatch", (-610, 0, 185), (246, 354, 260),
           515.0, -25, -154, 58.0, 2)


def nav_path(world, source, target):
    extent = unreal.Vector(55, 55, 160)
    first = unreal.WBLevelTools.project_navigation_point(world, source + CAPSULE_OFFSET, extent)
    last = unreal.WBLevelTools.project_navigation_point(world, target + CAPSULE_OFFSET, extent)
    path = unreal.WBLevelTools.find_navigation_path(world, first, last) if first and last else None
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"Missing walkable cabin path from {source} to {target}")
    return round(path.get_path_length(), 1)


def commission():
    if not ASSETS.does_asset_exist(STATION):
        raise RuntimeError("Commission Zeppelin Station before its cabin branch")
    if not ASSETS.does_asset_exist(CABIN) and not LEVELS.new_level(CABIN, False):
        raise RuntimeError("Could not create the passenger cabin map")
    world = world_for(CABIN)
    mode = asset(GAME_MODE).generated_class()
    world.get_world_settings().set_editor_property("default_game_mode", mode)
    furnish()

    volume = place(unreal.NavMeshBoundsVolume, "Zeppelin Cabin Navigation", unreal.Vector(0, 0, 150),
                   unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(1700, 680, 550)):
        raise RuntimeError("Could not place cabin Recast bounds")
    yield from wait_for_navigation(world)
    tiles, covered = unreal.WBLevelTools.build_navigation_for_start(volume, unreal.Vector(*CABIN_ARRIVAL)
                                                                    + CAPSULE_OFFSET)
    if not tiles or not covered:
        raise RuntimeError("Recast did not build a walkable cabin arrival")
    arrival_floor = floor_point(world, "cabin arrival", CABIN_ARRIVAL)
    chart_floor = floor_point(world, "chart table approach", CHART_APPROACH)
    observation_floor = floor_point(world, "forward observation", OBSERVATION)
    exit_floor = floor_point(world, "cabin return hatch", CABIN_EXIT)
    legs = {
        "chart_cm": nav_path(world, arrival_floor, chart_floor),
        "observation_cm": nav_path(world, chart_floor, observation_floor),
        "return_cm": nav_path(world, observation_floor, exit_floor),
    }
    default = tagged_start("Zeppelin Cabin Default Arrival", "DefaultArrival",
                           floor_point(world, "cabin default", CABIN_DEFAULT) + CAPSULE_OFFSET, 0)
    arrival = tagged_start("Zeppelin Cabin Arrival from Station", "ZeppelinCabin.FromStation",
                           arrival_floor + CAPSULE_OFFSET, 0)
    gate = travel_exit("Zeppelin Cabin Passenger Hatch", "zeppelin-cabin.to-station", "Zeppelin Station",
                       STATION, "ZeppelinStation.FromCabin", exit_floor)
    cabin_return = validate_route(world, default, gate, arrival)

    station = world_for(STATION)
    yield
    station_gate_floor = floor_point(station, "station boarding gate", STATION_BOARD)
    station_return_floor = floor_point(station, "arrival from the cabin", STATION_RETURN)
    default = next(actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)
                   and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival")
    station_arrival = tagged_start("Zeppelin Station Arrival from Cabin", "ZeppelinStation.FromCabin",
                                  station_return_floor + CAPSULE_OFFSET, 180)
    station_gate = travel_exit("Zeppelin Station Cabin Boarding", "zeppelin.to-cabin", "Passenger Cabin",
                               CABIN, "ZeppelinCabin.FromStation", station_gate_floor)
    gallery = floor_point(station, "station observation gallery", LANDMARKS["observation"])
    gallery_to_gate = nav_path(station, gallery, station_gate_floor)
    sign("Observation Sign", "Observation deck / Passenger cabin", (-630, 3440, 1360), 90, 22)
    sign("Cabin Boarding Sign", "Board passenger cabin", (-1050, 3450, 1360), 90, 21)
    station_link = validate_route(station, default, station_gate, station_arrival)

    report = {
        "cabin": CABIN,
        "nav_tiles": tiles,
        "cabin_walks": legs,
        "gallery_to_gate_cm": gallery_to_gate,
        "chart_approach_cm": [chart_floor.x, chart_floor.y, chart_floor.z],
        "chart_tabletop_cm": list(CHART_TABLETOP),
        "boarding": station_link,
        "return": cabin_return,
    }
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    output.mkdir(parents=True, exist_ok=True)
    (output / "ZeppelinCabinCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ZEPPELIN_CABIN_COMMISSION_OK {report}")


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
