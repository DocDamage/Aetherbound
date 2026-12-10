"""Commission a walkable Zeppelin Station from the owned native showcase."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start,
                                 travel_exit, validate_route, wait_for_navigation, world_for)

SOURCE = "/Game/Steampunk_Zepline_Station/Levels/L_Showcase_Steampunk_zeppeline_exterior"
STATION = "/Game/Aetherbound/World/Eldervale/ZeppelinStation/L_ZeppelinStation"
HIGHCREST = "/Game/Aetherbound/World/Eldervale/Highcrest/L_Highcrest"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"

ARRIVAL = (-2900, 2210, 300)
DEFAULT = (-2950, 2350, 300)
RETURN = (-3400, 2210, 300)
LANDMARKS = {
    "ticket_hall": (-1850, 2400, 300),
    "stair_landing": (-3000, 3500, 1130),
    "observation": (-200, 3500, 1130),
}


def copy_showcase():
    if ASSETS.does_asset_exist(STATION):
        return
    if not ASSETS.does_asset_exist(SOURCE):
        raise RuntimeError("Restore the owned native Zeppelin Station showcase at its original package path")
    world = world_for(SOURCE)
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, STATION):
        raise RuntimeError("Could not make the project copy of the station")


def remove_showcase_views():
    kinds = (unreal.CineCameraActor, unreal.LevelSequenceActor)
    for actor in ACTORS.get_all_level_actors():
        if not actor.get_path_name().startswith(f"{STATION}."):
            continue
        # The distant demo flight pawn binds the showcase's own input axes.
        if isinstance(actor, kinds) or actor.get_class().get_name() == "BP_Zeppeline_C":
            if not ACTORS.destroy_actor(actor):
                raise RuntimeError(f"Could not remove showcase actor {actor.get_actor_label()}")


def set_environment():
    controller = place(unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController"),
                       "Zeppelin Station Environment", unreal.Vector(*ARRIVAL), unreal.Rotator())
    profile = controller.get_editor_property("profile")
    profile.set_editor_property("sheltered", True)
    controller.set_editor_property("profile", profile)
    controller.set_editor_property("use_custom_profile", True)


def camera(label, zone_id, position, extent, distance, pitch, yaw, fov, priority):
    zone = place(unreal.load_class(None, "/Script/Aetherbound.ABCameraZone"), label, unreal.Vector(*position),
                 unreal.Rotator())
    zone.set_editor_property("zone_id", zone_id)
    zone.set_editor_property("priority", priority)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
    settings.set_editor_property("distance", distance)
    settings.set_editor_property("focus_height", 55.0)
    settings.set_editor_property("fov", fov)
    zone.set_editor_property("local_settings", settings)


def sign(name, message, at, yaw, size=24):
    actor = place(unreal.TextRenderActor, f"Zeppelin Station {name}", unreal.Vector(*at),
                  unreal.Rotator(pitch=12, yaw=yaw))
    component = actor.get_editor_property("text_render")
    component.set_text(unreal.Text(message))
    component.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    component.set_text_render_color(unreal.Color(248, 225, 177, 255))
    component.set_world_size(size)


def floor_point(world, name, position):
    at = unreal.Vector(*position)
    nav = unreal.WBLevelTools.project_navigation_point(world, at, unreal.Vector(55, 55, 96))
    if nav is None or (nav - at).length2d() > 50 or abs(nav.z - at.z) > 70:
        raise RuntimeError(f"{name} has no walkable station floor near {position}")
    hit = unreal.SystemLibrary.line_trace_single(world, nav + unreal.Vector(0, 0, 75),
                                                 nav - unreal.Vector(0, 0, 90),
                                                 unreal.TraceTypeQuery.ECC_VISIBILITY, True, [],
                                                 unreal.DrawDebugTrace.NONE, True)
    if not hit or hit.to_tuple()[7].z < 0.82:
        raise RuntimeError(f"{name} has no stable collision below its navigation point")
    return hit.to_tuple()[5]


def station_route(world, points):
    lengths = {}
    projected = {name: unreal.WBLevelTools.project_navigation_point(
        world, point + CAPSULE_OFFSET, unreal.Vector(55, 55, 155)) for name, point in points.items()}
    for previous, next_name in zip(points, list(points)[1:]):
        start, goal = projected[previous], projected[next_name]
        if start is None or goal is None:
            raise RuntimeError(f"No station navigation at {previous} or {next_name}")
        path = unreal.WBLevelTools.find_navigation_path(world, start, goal)
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"Station walk from {previous} to {next_name} is disconnected")
        lengths[f"{previous}_to_{next_name}"] = round(path.get_path_length())
    return lengths


def commission():
    if not ASSETS.does_asset_exist(HIGHCREST):
        raise RuntimeError("Create Highcrest before commissioning the station's return gate")
    copy_showcase()
    world = world_for(STATION)
    yield
    yield
    mode = ASSETS.load_asset(GAME_MODE)
    if not mode:
        raise RuntimeError("Restore the local Eldervale exploration game mode")
    world.get_world_settings().set_editor_property("default_game_mode", mode.generated_class())
    remove_showcase_views()
    set_environment()

    volume = place(unreal.NavMeshBoundsVolume, "Zeppelin Station Navigation", unreal.Vector(1435, 3200, 600),
                   unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(10100, 6600, 1500)):
        raise RuntimeError("Could not configure station navigation bounds")
    yield from wait_for_navigation(world)
    tiles, found = unreal.WBLevelTools.build_navigation_for_start(volume, unreal.Vector(*ARRIVAL) + CAPSULE_OFFSET)
    if not tiles or not found:
        raise RuntimeError("Station navigation did not cover the arrival")

    points = {"arrival": floor_point(world, "arrival", ARRIVAL)}
    points.update({name: floor_point(world, name, at) for name, at in LANDMARKS.items()})
    points["return_gate"] = floor_point(world, "return gate", RETURN)
    walking_legs = station_route(world, points)
    arrival = tagged_start("Zeppelin Arrival from Highcrest", "ZeppelinStation.FromHighcrest",
                           points["arrival"] + CAPSULE_OFFSET, 0)
    default = tagged_start("Zeppelin Default Arrival", "DefaultArrival",
                           floor_point(world, "default arrival", DEFAULT) + CAPSULE_OFFSET, 0)
    departure = travel_exit("Zeppelin Road to Highcrest", "zeppelin.to-highcrest", "Highcrest Capital",
                            HIGHCREST, "Highcrest.FromZeppelin", points["return_gate"])

    # The ticket hall has a clear camera sightline down its length. Keep the
    # gallery camera inside the outer wall while looking inward at the ship.
    camera("Zeppelin Ticket Hall Camera", "zeppelin.ticket_hall", (-950, 2225, 675), (2600, 1760, 390),
           790.0, -30, -176, 55.0, 1)
    camera("Zeppelin Observation Camera", "zeppelin.observation", (-770, 3630, 1390), (2500, 350, 425),
           530.0, -27, -123, 61.0, 2)
    sign("Return Sign", "Highcrest Capital", (-3440, 2210, 520), 48, 25)
    sign("Ticket Hall Sign", "Zeppelin Station   /   Ticket hall", (-2350, 1630, 505), 90, 25)
    sign("Stair Sign", "Observation deck upstairs", (-2150, 2770, 525), 90, 20)
    sign("Observation Sign", "Observation deck   /   Boarding closed", (-630, 3440, 1360), 90, 22)
    link = validate_route(world, default, departure, arrival)

    report = {
        "map": STATION,
        "nav_tiles": tiles,
        "walking_legs_cm": walking_legs,
        "landmarks_cm": {name: [point.x, point.y, point.z] for name, point in points.items()},
        "return": link,
    }
    folder = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ZeppelinCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ZEPPELIN_COMMISSION_OK {report}")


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
