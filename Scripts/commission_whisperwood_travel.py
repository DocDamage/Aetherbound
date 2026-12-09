"""Commission the owned Whisperwood map and its reciprocal Elderboom trailheads."""

import json
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, ground, place, tagged_start,
                                 travel_exit, validate_route, wait_for_navigation, world_for)

TOWN = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
FOREST = "/Game/Aetherbound/World/Eldervale/Whisperwood/L_Whisperwood"
FOREST_SOURCE = "/Game/StyleHex_Studio/Stylized_Anime_Series/FREE_Stylized_Birch_Forest/Levels/World_Demo"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
TOWN_ARRIVAL = "Elderboom.FromWhisperwood"
FOREST_ARRIVAL = "Whisperwood.FromElderboom"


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
                and str(actor.get_editor_property("player_start_tag")) in ("None", "DefaultArrival")]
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
