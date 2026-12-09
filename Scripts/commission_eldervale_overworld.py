"""Commission a miniature playable map and its six regional travel exits."""

import json
from math import hypot
import os
from pathlib import Path
import random
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from eldervale_overworld_layout import DEFAULT_START, LOCATIONS, distance_to_road, river_x, terrain_height
from regional_trailheads import (ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, ground, place,
                                 tagged_start, travel_exit, validate_route, wait_for_navigation, world_for)

OVERWORLD = "/Game/Aetherbound/World/Overworld/L_EldervaleOverworld"
SCENE_ASSETS = "/Game/Aetherbound/World/Overworld/Scene"
REGION = "/Game/Aetherbound/World/Eldervale"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
BIRCH_PACK = "/Game/StyleHex_Studio/Stylized_Anime_Series/FREE_Stylized_Birch_Forest/Meshes"
LOCAL_ENTRANCES = {
    "Elderboom": ((3050, 950), (3850, 1350), (3050, 1350), 30, {}),
    "Whisperwood": ((-20500, -1900), (-20900, -2300), (-20900, -1900), 225, {}),
    "Faymere": ((-1200, 2000), (-900, 2600), (-1500, 2000), 90,
               {"terrain_labels": ("landscape", "landscape2"), "top": 6300, "bottom": -1000}),
}
SOLIDS = {"OverworldTerrain", "OverworldBridge", "OverworldLandmarks", "OverworldBoundaries"}


def map_path(name):
    return f"{REGION}/{name}/L_{name}"


def import_scene():
    if ASSETS.does_asset_exist(OVERWORLD):
        return
    if not LEVELS.new_level(OVERWORLD, False):
        raise RuntimeError("Could not create the Eldervale overworld map")
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    source = unreal.InterchangeManager.create_source_data(os.environ["AB_ELDERVALE_OVERWORLD_GLB"])
    params = unreal.ImportAssetParameters()
    params.set_editor_property("is_automated", True)
    params.set_editor_property("import_level", unreal.EditorLevelUtils.get_levels(editor.get_editor_world())[0])
    if not unreal.InterchangeManager.get_interchange_manager_scripted().import_scene(SCENE_ASSETS, source, params):
        raise RuntimeError("Could not import the authored overworld scene")
    if not ASSETS.save_directory(SCENE_ASSETS, True, True) or not LEVELS.save_current_level():
        raise RuntimeError("Could not save the overworld import")


def configure_scene_meshes(build_navigation):
    found = set()
    mesh_tools = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for actor in ACTORS.get_all_level_actors():
        for component in actor.get_components_by_class(unreal.StaticMeshComponent):
            asset = component.get_editor_property("static_mesh")
            if not asset or not asset.get_path_name().startswith(SCENE_ASSETS):
                continue
            name = asset.get_name()
            solid = name in SOLIDS
            settings = mesh_tools.get_nanite_settings(asset)
            changed = settings.get_editor_property("enabled")
            if changed:
                # These small authored meshes use their imported surface materials directly.
                settings.set_editor_property("enabled", False)
                mesh_tools.set_nanite_settings(asset, settings, True)
            if solid:
                found.add(name)
            if solid and build_navigation:
                body = asset.get_editor_property("body_setup")
                if not body:
                    raise RuntimeError(f"{name} has no collision body")
                body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                asset.set_editor_property("has_navigation_data", True)
                changed = True
            if changed and not ASSETS.save_loaded_asset(asset, False):
                raise RuntimeError(f"Could not save {name}")
            if not build_navigation:
                continue
            component.set_collision_profile_name("BlockAll" if solid else "NoCollision")
            unreal.WBLevelTools.set_component_navigation(component, solid)
            if name == "OverworldBoundaries":
                actor.set_actor_hidden_in_game(True)
                component.set_editor_property("cast_shadow", False)
    if found != SOLIDS:
        raise RuntimeError(f"Missing overworld geometry {sorted(SOLIDS - found)}")


def at(x, y):
    return unreal.Vector(x * 100, y * 100, terrain_height(x, y) * 100)


def decor():
    randomizer = random.Random(47160)
    palette = {
        "Birch": [unreal.load_asset(f"{BIRCH_PACK}/Trees/SM_Fsbf_Tree_Birch_{number}") for number in range(1, 5)],
        "Stone": [unreal.load_asset(f"{BIRCH_PACK}/Stones/SM_Fsbf_Stone_{number}") for number in range(1, 4)],
        "Flowers": [unreal.load_asset(f"{BIRCH_PACK}/Foliage/SM_Fsbf_Fol_Flower_Clump_{number}") for number in range(1, 4)],
    }
    if not all(mesh for group in palette.values() for mesh in group):
        raise RuntimeError("Restore the owned Stylized Birch Forest pack before commissioning the overworld")
    plantings = [("Birch", -5, -15, 26, 13, 31), ("Birch", -5, 24, 24, 16, 26),
                 ("Birch", -72, -9, 14, 16, 12), ("Birch", 62, 4, 19, 21, 16),
                 ("Birch", -47, 48, 17, 11, 10), ("Stone", 4, 43, 28, 21, 28),
                 ("Stone", 57, -46, 17, 17, 15), ("Stone", -60, -37, 24, 19, 18),
                 ("Flowers", -42, 11, 22, 11, 28), ("Flowers", 49, -29, 18, 8, 20)]
    accepted = []
    for kind, cx, cy, radius_x, radius_y, count in plantings:
        for _ in range(count * 6):
            if count == 0:
                break
            x = cx + randomizer.uniform(-radius_x, radius_x)
            y = cy + randomizer.uniform(-radius_y, radius_y)
            if (distance_to_road(x, y) < 5.8 or abs(x - river_x(y)) < 8.5 or
                    any(hypot(x - px, y - py) < 2.7 for px, py in accepted)):
                continue
            if any(hypot(x - hub[0], y - hub[1]) < 11 for _, _, hub, _ in LOCATIONS):
                continue
            mesh = randomizer.choice(palette[kind])
            actor = place(unreal.StaticMeshActor, f"Overworld {kind} {len(accepted) + 1:03}",
                          at(x, y) - unreal.Vector(0, 0, 16), unreal.Rotator(yaw=randomizer.uniform(0, 360)))
            component = actor.static_mesh_component
            component.set_static_mesh(mesh)
            component.set_collision_profile_name("NoCollision")
            unreal.WBLevelTools.set_component_navigation(component, False)
            low, high = (0.27, 0.51) if kind == "Birch" else (0.45, 1.24)
            scale = randomizer.uniform(low, high)
            actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
            if kind == "Flowers":
                component.set_editor_property("cast_shadow", False)
            accepted.append((x, y))
            count -= 1


def framing_and_light():
    zone_type = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    zone = place(zone_type, "Eldervale Overworld Camera", unreal.Vector(0, 0, 1500), unreal.Rotator())
    zone.set_editor_property("zone_id", "eldervale.overworld")
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(10400, 7400, 2450))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-55, yaw=-45))
    settings.set_editor_property("distance", 4700.0)
    settings.set_editor_property("focus_height", 64.0)
    settings.set_editor_property("fov", 47.0)
    zone.set_editor_property("local_settings", settings)

    center = unreal.Vector(0, 0, 1800)
    sun = place(unreal.DirectionalLight, "Overworld Sun", center, unreal.Rotator(pitch=-46, yaw=-125))
    lamp = sun.get_editor_property("light_component")
    lamp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    lamp.set_editor_property("intensity", 4.6)
    lamp.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Overworld Skylight", center, unreal.Rotator())
    sky.get_editor_property("light_component").set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    place(unreal.SkyAtmosphere, "Overworld Atmosphere", unreal.Vector(), unreal.Rotator())


def location_label(name, display, stop):
    label = place(unreal.TextRenderActor, f"{name} Map Label", at(*stop) + unreal.Vector(90, -90, 430),
                  unreal.Rotator(pitch=45, yaw=135))
    text = label.get_editor_property("text_render")
    text.set_text(unreal.Text(display))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(105.0)
    text.set_text_render_color(unreal.Color(255, 246, 212, 255))


def commission_overworld():
    import_scene()
    world = world_for(OVERWORLD)
    nav_label = "Eldervale Overworld Navigation"
    needs_navigation = not any(actor.get_actor_label() == nav_label for actor in ACTORS.get_all_level_actors())
    configure_scene_meshes(needs_navigation)
    if needs_navigation:
        if not LEVELS.save_current_level():
            raise RuntimeError("Could not save overworld collision")
        world = world_for(OVERWORLD)
    yield

    mode = ASSETS.load_asset(GAME_MODE)
    world.get_world_settings().set_editor_property("default_game_mode", mode.generated_class())
    framing_and_light()
    decor()
    initial = tagged_start("Overworld Default Arrival", "DefaultArrival", at(*DEFAULT_START) + CAPSULE_OFFSET, 0)
    pairs = []
    for name, display, stop, spawn in LOCATIONS:
        gate = travel_exit(f"Overworld Entrance to {name}", f"overworld.to-{name.lower()}", display,
                           map_path(name), f"{name}.FromOverworld", at(*stop))
        arrival = tagged_start(f"Overworld Arrival from {name}", f"Overworld.From{name}", at(*spawn) + CAPSULE_OFFSET, 0)
        location_label(name, display, stop)
        pairs.append((gate, arrival))

    if needs_navigation:
        bounds = place(unreal.NavMeshBoundsVolume, nav_label, unreal.Vector(0, 0, 1200), unreal.Rotator())
        if not unreal.WBLevelTools.configure_navigation_volume(bounds, unreal.Vector(19900, 13950, 4400)):
            raise RuntimeError("Could not configure overworld navigation bounds")
        yield from wait_for_navigation(world)
        count, projected = unreal.WBLevelTools.build_navigation_for_start(bounds, initial.get_actor_location())
        if not count or not projected:
            raise RuntimeError(f"Recast did not cover the overworld ({count} tiles)")
        unreal.log(f"Eldervale overworld navigation has {count} active tiles")

    routes = []
    for gate, arrival in pairs:
        others = [start for _, start in pairs if start != arrival]
        routes.append(validate_route(world, initial, gate, arrival, *others, save=False))
    unreal.EditorLevelLibrary.set_level_viewport_camera_info(unreal.Vector(-8200, 5700, 4800),
                                                           unreal.Rotator(pitch=-55, yaw=-45))
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the commissioned Eldervale overworld")
    return routes


def commission_local(name):
    world = world_for(map_path(name))
    yield
    gate, arrival, sign, yaw, options = LOCAL_ENTRANCES[name]
    initial = next(actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)
                   and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival")
    start = tagged_start(f"{name} Arrival from Overworld", f"{name}.FromOverworld",
                         ground(world, *arrival, **options) + CAPSULE_OFFSET, yaw)
    exit_actor = travel_exit(f"{name} Trail to Eldervale Overworld", f"{name.lower()}.to-overworld", "Eldervale Overworld",
                             OVERWORLD, f"Overworld.From{name}", ground(world, *gate, **options),
                             ground(world, *sign, **options))
    yield
    return validate_route(world, initial, exit_actor, start)


def run():
    report = {"overworld": (yield from commission_overworld())}
    for name, _, _, _ in LOCATIONS:
        report[name] = yield from commission_local(name)
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "EldervaleOverworldCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_OVERWORLD_COMMISSION_OK {output}")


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
operation = run()
handle = unreal.register_slate_post_tick_callback(tick)
