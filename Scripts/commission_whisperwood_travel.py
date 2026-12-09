"""Commission the owned Whisperwood map and its reciprocal Elderboom trailheads."""

import json
from pathlib import Path
import time
import traceback

import unreal


TOWN = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
FOREST = "/Game/Aetherbound/World/Eldervale/Whisperwood/L_Whisperwood"
FOREST_SOURCE = "/Game/StyleHex_Studio/Stylized_Anime_Series/FREE_Stylized_Birch_Forest/Levels/World_Demo"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
TOWN_ARRIVAL = "Elderboom.FromWhisperwood"
FOREST_ARRIVAL = "Whisperwood.FromElderboom"
CAPSULE_OFFSET = unreal.Vector(0, 0, 94)
NAV_EXTENT = unreal.Vector(55, 55, 175)
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)


def world_for(path):
    if not LEVELS.load_level(path):
        raise RuntimeError(f"Could not open {path}")
    return WORLDS.get_editor_world()


def ground(world, x, y):
    ignored = []
    # The route uses terrain height even where foliage overhangs the trail.
    for _ in range(12):
        trace = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 2300),
            unreal.Vector(x, y, -700), unreal.TraceTypeQuery.ECC_VISIBILITY, True,
            ignored, unreal.DrawDebugTrace.NONE, True)
        if not trace:
            break
        data = trace.to_tuple()
        actor, position, normal = data[9], data[5], data[7]
        if (isinstance(actor, unreal.LandscapeProxy) or
                (actor and "landscapecomponent" in actor.get_actor_label().casefold())) and normal.z >= 0.82:
            return position
        if not actor:
            break
        ignored.append(actor)
    raise RuntimeError(f"No safe terrain at ({x}, {y})")


def place(actor_class, label, position, rotation):
    actor = next((item for item in ACTORS.get_all_level_actors() if item.get_actor_label() == label), None)
    if actor:
        actor.set_actor_location(position, False, True)
        actor.set_actor_rotation(rotation, True)
    else:
        actor = ACTORS.spawn_actor_from_class(actor_class, position, rotation)
        if not actor:
            raise RuntimeError(f"Could not place {label}")
        actor.set_actor_label(label)
    return actor


def tagged_start(label, tag, position, yaw):
    start = place(unreal.PlayerStart, label, position, unreal.Rotator(yaw=yaw))
    start.set_editor_property("player_start_tag", tag)
    return start


def waypost(label, text, at):
    wood = unreal.load_asset("/Game/Hearthvale/Meshes/Planks/SM_Beam_A_300")
    if not wood:
        raise RuntimeError("Could not load the Hearthvale trail marker beam")
    post = place(unreal.StaticMeshActor, f"{label} Post", at, unreal.Rotator(pitch=90))
    post.static_mesh_component.set_static_mesh(wood)
    post.static_mesh_component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(post.static_mesh_component, False)
    marker = place(unreal.TextRenderActor, f"{label} Sign", at + unreal.Vector(-15, 15, 267), unreal.Rotator(yaw=135))
    lettering = marker.get_editor_property("text_render")
    lettering.set_text(unreal.Text(text))
    lettering.set_world_size(34.0)
    lettering.set_text_render_color(unreal.Color(255, 236, 184, 255))


def travel_exit(label, exit_id, name, map_path, start_tag, position, sign_position):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABTravelExit")
    target = ASSETS.load_asset(map_path)
    if not target:
        raise RuntimeError(f"Missing reciprocal level {map_path}")
    gate = place(kind, label, position + CAPSULE_OFFSET, unreal.Rotator())
    gate.set_editor_property("exit_id", exit_id)
    gate.set_editor_property("destination_name", unreal.Text(name))
    gate.set_editor_property("destination", target)
    gate.set_editor_property("destination_start", start_tag)
    waypost(label, name, sign_position)
    return gate


def wait_for_navigation(world):
    limit = time.monotonic() + 90.0
    yield
    while unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world):
        if time.monotonic() > limit:
            raise RuntimeError("Navigation did not finish")
        yield


def validate_route(world, initial, gate, arrival):
    projected = []
    for actor in (initial, gate, arrival):
        sample = actor.get_actor_location()
        nav_point = unreal.WBLevelTools.project_navigation_point(world, sample, NAV_EXTENT)
        if nav_point is None or (nav_point - sample).length2d() > 55:
            raise RuntimeError(f"{actor.get_actor_label()} is outside its walkable trail")
        projected.append(nav_point)
    for point in (projected[0], projected[2]):
        path = unreal.WBLevelTools.find_navigation_path(world, point, projected[1])
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"A spawn cannot reach {gate.get_actor_label()}")
    if (gate.get_actor_location() - arrival.get_actor_location()).length2d() < 300:
        raise RuntimeError("The arrival is too close to the return exit")
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {world.get_name()}")
    return {"exit_id": str(gate.get_editor_property("exit_id")),
            "exit_cm": [gate.get_actor_location().x, gate.get_actor_location().y, gate.get_actor_location().z],
            "arrival_tag": str(arrival.get_editor_property("player_start_tag")),
            "arrival_cm": [arrival.get_actor_location().x, arrival.get_actor_location().y, arrival.get_actor_location().z]}


def copy_forest():
    if not ASSETS.does_asset_exist(FOREST):
        source = world_for(FOREST_SOURCE)
        if not unreal.EditorLoadingAndSavingUtils.save_map(source, FOREST):
            raise RuntimeError("Could not create a local copy of the owned forest level")


def commission_forest():
    world = world_for(FOREST)
    settings = world.get_world_settings()
    nav_class = unreal.load_class(None, "/Script/NavigationSystem.NavigationSystemModuleConfig")
    config = settings.get_editor_property("navigation_system_config")
    if not config or config.get_class() != nav_class:
        settings.set_editor_property("navigation_system_config",
                                     unreal.new_object(nav_class, outer=settings))
        if not LEVELS.save_current_level():
            raise RuntimeError("Could not enable navigation on Whisperwood")
        world = world_for(FOREST)
        yield

    mode = ASSETS.load_asset(GAME_MODE)
    world.get_world_settings().set_editor_property("default_game_mode", mode.generated_class())

    trail_start = ground(world, -22155, -4054)
    initial, = [actor for actor in ACTORS.get_all_level_actors()
                if isinstance(actor, unreal.PlayerStart)
                and str(actor.get_editor_property("player_start_tag")) != FOREST_ARRIVAL]
    initial = tagged_start(initial.get_actor_label(), "DefaultArrival", trail_start + CAPSULE_OFFSET, 25)
    landing = ground(world, -21600, -3600)
    arrival = tagged_start("Whisperwood Arrival from Elderboom", FOREST_ARRIVAL, landing + CAPSULE_OFFSET, 26)
    gate = travel_exit("Whisperwood Trail to Elderboom", "whisperwood.to-elderboom",
                       "Elderboom", TOWN, TOWN_ARRIVAL, ground(world, -22400, -4410),
                       ground(world, -22228, -4458))

    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor, unreal.StaticMeshActor):
            component = actor.static_mesh_component
            mesh = component.get_editor_property("static_mesh")
            if mesh and mesh.get_name().startswith("SM_Fsbf_Tree_Birch"):
                tags = list(component.component_tags)
                if "AB.Occlusion.KeepVisible" not in tags and "AB.Occlusion.Vegetation" not in tags:
                    component.set_editor_property("component_tags", [*tags, "AB.Occlusion.Vegetation"])
                    unreal.WBLevelTools.set_camera_occlusion_trace(component, True)

    volume = place(unreal.NavMeshBoundsVolume, "Whisperwood Trail Navigation",
                   unreal.Vector(-19200, -2000, 250), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(10800, 10200, 2500)):
        raise RuntimeError("Could not configure the forest navigation bounds")
    yield
    count, projected = unreal.WBLevelTools.build_navigation_for_start(volume, initial.get_actor_location())
    if not count or not projected:
        raise RuntimeError("Recast did not cover the forest trailhead")
    result = validate_route(world, initial, gate, arrival)
    result["nav_tiles"] = count
    return result


def commission_town():
    world = world_for(TOWN)
    initial = next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == "Elderboom Arrival")
    initial.set_editor_property("player_start_tag", "DefaultArrival")
    landing = ground(world, 4300, -1010)
    arrival = tagged_start("Elderboom Arrival from Whisperwood", TOWN_ARRIVAL, landing + CAPSULE_OFFSET, 90)
    gate = travel_exit("Elderboom South Road to Whisperwood", "elderboom.to-whisperwood",
                       "Whisperwood Forest", FOREST, FOREST_ARRIVAL, ground(world, 4300, -1400),
                       ground(world, 3900, -1400))
    yield from wait_for_navigation(world)
    return validate_route(world, initial, gate, arrival)


def run():
    copy_forest()
    yield
    forest = yield from commission_forest()
    town = yield from commission_town()
    report = {"elderboom": town, "whisperwood": forest}
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "WhisperwoodCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_WHISPERWOOD_COMMISSION_OK {report}")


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


unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = run()
handle = unreal.register_slate_post_tick_callback(tick)
