"""Configure the local ElderBoom map for exploration and report asset checks."""
import json
import os
from pathlib import Path
import time
import traceback
import unreal


MAP = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
LOCAL = "/Game/Aetherbound/Local"
MANNEQUIN = "/Game/Characters/UE5_Mannequins/Meshes/SKM_Manny.SKM_Manny"


def create_blueprint(assets, name, parent):
    path = f"{LOCAL}/{name}"
    if assets.does_asset_exist(path):
        return unreal.load_asset(path)
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.load_class(None, parent))
    result = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, LOCAL, unreal.Blueprint, factory)
    if not result:
        raise RuntimeError(f"Could not create {path}")
    return result


def configure_game_mode(assets, world):
    pawn = create_blueprint(assets, "BP_ExplorationMannequin", "/Script/Aetherbound.ABExplorer")
    body = unreal.load_asset(MANNEQUIN)
    if not body:
        raise RuntimeError("The local Game Animation Sample mannequin is missing")
    pawn_cdo = unreal.get_default_object(pawn.generated_class())
    pawn_cdo.get_editor_property("mesh").set_skeletal_mesh_asset(body)
    unreal.BlueprintEditorLibrary.compile_blueprint(pawn)

    mode = create_blueprint(assets, "BP_ElderboomGameMode", "/Script/Aetherbound.ABExplorationMode")
    unreal.get_default_object(mode.generated_class()).set_editor_property("default_pawn_class", pawn.generated_class())
    unreal.BlueprintEditorLibrary.compile_blueprint(mode)
    world.get_world_settings().set_editor_property("default_game_mode", mode.generated_class())


def make_ground_material(assets):
    name = "M_ElderboomGravel"
    target = f"{LOCAL}/{name}"
    material = unreal.load_asset(target) if assets.does_asset_exist(target) else None
    if material and os.environ.get("AB_REBUILD_ELDERBOOM_GROUND") != "1":
        return material

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    texture_paths = json.loads(os.environ.get("AB_ELDERBOOM_GROUND_TEXTURES", "{}"))
    textures = {}
    for role in ("BaseColor", "Roughness"):
        texture_path = f"{LOCAL}/GravelRoad/T_Gravel_{role}"
        if assets.does_asset_exist(texture_path):
            textures[role] = unreal.load_asset(texture_path)
        elif role in texture_paths:
            task = unreal.AssetImportTask()
            task.filename = texture_paths[role]
            task.destination_path = f"{LOCAL}/GravelRoad"
            task.destination_name = f"T_Gravel_{role}"
            task.automated = True
            task.save = True
            tools.import_asset_tasks([task])
            if task.imported_object_paths:
                textures[role] = unreal.load_asset(task.imported_object_paths[0])

    if not textures.get("BaseColor"):
        raise RuntimeError("The owned Gravel Road color texture could not be imported")

    graph = unreal.MaterialEditingLibrary
    if material:
        graph.delete_all_material_expressions(material)
    else:
        material = tools.create_asset(name, LOCAL, unreal.Material, unreal.MaterialFactoryNew())

    position = graph.create_material_expression(material, unreal.MaterialExpressionWorldPosition, -740, 0)
    mask = graph.create_material_expression(material, unreal.MaterialExpressionComponentMask, -550, 0)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    if not graph.connect_material_expressions(position, "", mask, ""):
        raise RuntimeError("Could not connect world position to the terrain coordinate mask")
    tiles = graph.create_material_expression(material, unreal.MaterialExpressionDivide, -360, 0)
    tiles.set_editor_property("const_b", 280.0)
    if not graph.connect_material_expressions(mask, "", tiles, "A"):
        raise RuntimeError("Could not connect the terrain tile size")

    for row, (role, prop, output, sampler) in enumerate((
        ("BaseColor", unreal.MaterialProperty.MP_BASE_COLOR, "RGB", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("Roughness", unreal.MaterialProperty.MP_ROUGHNESS, "R", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
    )):
        texture = textures.get(role)
        if texture:
            if role == "Roughness" and texture.get_editor_property("srgb"):
                texture.set_editor_property("srgb", False)
                assets.save_loaded_asset(texture, False)
            sample = graph.create_material_expression(material, unreal.MaterialExpressionTextureSample, -110, row * 260)
            sample.set_editor_property("texture", texture)
            sample.set_editor_property("sampler_type", sampler)
            if not graph.connect_material_expressions(tiles, "", sample, "UVs"):
                raise RuntimeError(f"Could not connect the terrain UVs for {role}")
            if not graph.connect_material_property(sample, output, prop):
                raise RuntimeError(f"Could not connect the terrain material output for {role}")

    graph.recompile_material(material)
    if not assets.save_loaded_asset(material, False):
        raise RuntimeError("Could not save the terrain material")
    return material


def ground_trace(world, x, y, top, bottom):
    return unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, top), unreal.Vector(x, y, bottom),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)


def find_spawn(world, center):
    for dx, dy in ((0, 0), (220, 0), (0, 220), (-220, 0), (0, -220),
                   (440, 0), (0, 440), (-440, 0), (0, -440),
                   (660, 0), (0, 660), (-660, 0), (0, -660)):
        x, y = center.x + dx, center.y + dy
        hit = ground_trace(world, x, y, center.z + 2600, center.z - 2100)
        if not hit:
            continue
        _, _, _, _, _, position, _, normal, *_ = hit.to_tuple()
        if normal.z < 0.75:
            continue
        neighbors = [ground_trace(world, x + ox, y + oy, position.z + 120, position.z - 70)
                     for ox, oy in ((110, 0), (0, 110), (-110, 0), (0, -110))]
        if all(neighbors):
            return position + unreal.Vector(0, 0, 94)
    raise RuntimeError(f"No walkable patch found near {center}")


def configure_camera_occluder(component, mesh_name):
    wall_tag = "AB.Occlusion.Wall"
    roof_tag = "AB.Occlusion.Roof"
    tags = [str(tag) for tag in component.component_tags]
    original = [tag for tag in tags if tag in (wall_tag, roof_tag)]
    kind = None
    if "AB.Occlusion.KeepVisible" not in tags and any(
        part in mesh_name for part in ("wall", "roof", "gable")
    ):
        materials = [material.get_name().lower() for material in component.get_materials() if material]
        if not any("water" in material for material in materials):
            # The export names some roof panels Wall_400x200. Their tiles and slate identify them.
            is_roof = "roof" in mesh_name or (materials and all("roof" in material for material in materials))
            kind = roof_tag if is_roof else wall_tag
    if not kind and not original:
        return None

    desired = [kind] if kind else []
    if original != desired:
        component.set_editor_property("component_tags", [tag for tag in tags if tag not in original] + desired)
    unreal.WBLevelTools.set_camera_occlusion_trace(component, bool(kind))
    return kind


def configure_geometry(actors, assets, material):
    terrain = []
    architecture = []
    meshes = set()
    missing_slots = 0
    checked_nav_meshes = set()
    camera_occluders = {}
    for actor in actors.get_all_level_actors():
        for component in actor.get_components_by_class(unreal.StaticMeshComponent):
            mesh = component.get_editor_property("static_mesh")
            if not mesh:
                continue
            name = mesh.get_name().lower()
            meshes.add(mesh.get_path_name())
            missing_slots += sum(not component.get_material(slot) for slot in range(component.get_num_materials()))
            is_terrain = name.startswith("landscapecomponent")
            is_structure = any(token in name for token in ("wall", "door", "stairs", "step", "pavement", "floor", "gravestone"))
            affects_navigation = is_terrain or is_structure
            if affects_navigation:
                mesh_path = mesh.get_path_name()
                if mesh_path not in checked_nav_meshes:
                    checked_nav_meshes.add(mesh_path)
                    if not mesh.get_editor_property("has_navigation_data"):
                        mesh.set_editor_property("has_navigation_data", True)
                        assets.save_loaded_asset(mesh, False)
                setup = mesh.get_editor_property("body_setup")
                collision = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
                if setup and setup.get_editor_property("collision_trace_flag") != collision:
                    setup.set_editor_property("collision_trace_flag", collision)
                    assets.save_loaded_asset(mesh)
                component.set_collision_profile_name("BlockAll")
            unreal.WBLevelTools.set_component_navigation(component, affects_navigation)
            occluder = configure_camera_occluder(component, name)
            if occluder:
                camera_occluders[occluder] = camera_occluders.get(occluder, 0) + 1
            if is_terrain:
                component.set_material(0, material)
                terrain.append(component.get_world_location())
            if is_structure:
                architecture.append(component.get_world_location())
    if not terrain or not architecture:
        raise RuntimeError("Imported scene has no terrain or structural meshes")
    center = sum(architecture, unreal.Vector(0, 0, 0)) / len(architecture)
    return center, len(terrain), len(meshes), missing_slots, camera_occluders


def find_or_spawn(actors, kind, label, at, rotation=None):
    existing = next((actor for actor in actors.get_all_level_actors() if actor.get_actor_label() == label), None)
    if existing:
        return existing
    actor = actors.spawn_actor_from_class(kind, at, rotation or unreal.Rotator())
    if not actor:
        raise RuntimeError(f"Could not place {label}")
    actor.set_actor_label(label)
    return actor


def run():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    worlds = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not levels.load_level(MAP):
        raise RuntimeError(f"Could not open {MAP}")
    world = worlds.get_editor_world()
    configure_game_mode(assets, world)

    material = make_ground_material(assets)
    center, tiles, mesh_count, missing_slots, occluders = configure_geometry(actors, assets, material)
    spawn = find_spawn(world, center)
    player_start = find_or_spawn(actors, unreal.PlayerStart, "Elderboom Arrival", spawn)
    player_start.set_actor_location(spawn, False, True)

    sun = find_or_spawn(actors, unreal.DirectionalLight, "Elderboom Sun", spawn,
                        unreal.Rotator(pitch=-34.0, yaw=-40.0))
    sun_component = sun.get_editor_property("light_component")
    sun_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sun_component.set_editor_property("intensity", 5.2)
    sun_component.set_editor_property("atmosphere_sun_light", True)
    sky = find_or_spawn(actors, unreal.SkyLight, "Elderboom Skylight", spawn)
    sky.get_editor_property("light_component").set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    find_or_spawn(actors, unreal.SkyAtmosphere, "Elderboom Atmosphere", unreal.Vector(0, 0, 0))
    find_or_spawn(actors, unreal.ExponentialHeightFog, "Elderboom Fog", unreal.Vector(0, 0, 0))

    zone_class = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    zone_pos = spawn + unreal.Vector(0, -350, 0)
    zone = find_or_spawn(actors, zone_class, "Elderboom Crossing Camera", zone_pos)
    zone.set_editor_property("zone_id", "elderboom.crossing")
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(115, 115, 170))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("mode", unreal.ABCameraMode.FIXED)
    settings.set_editor_property("fov", 33.0)
    zone.set_editor_property("local_settings", settings)

    bounds = find_or_spawn(actors, unreal.NavMeshBoundsVolume, "Elderboom Arrival Navigation", spawn)
    if not unreal.WBLevelTools.configure_navigation_volume(bounds, unreal.Vector(2600, 2600, 900)):
        raise RuntimeError("Could not configure a navigation brush")
    # Async map loading locks navigation until the editor has ticked the new world.
    deadline = time.monotonic() + 60
    yield
    while unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world):
        if time.monotonic() >= deadline:
            raise RuntimeError("Navigation is still building or locked")
        yield
    active_nav_tiles, arrival_on_navmesh = unreal.WBLevelTools.build_navigation_for_start(bounds, spawn)
    unreal.log(f"Elderboom navigation: {active_nav_tiles} active tiles, start projection {arrival_on_navmesh}")
    if not active_nav_tiles or not arrival_on_navmesh:
        raise RuntimeError("Elderboom navigation does not cover the player start")
    unreal.EditorLevelLibrary.set_level_viewport_camera_info(
        spawn + unreal.Vector(-880, 880, 990), unreal.Rotator(pitch=-45, yaw=-45))
    assets.save_directory(LOCAL, True, True)
    if not levels.save_current_level():
        raise RuntimeError("Could not save the commissioned map")
    report = {"map": MAP, "terrain_tiles": tiles, "distinct_meshes_in_level": mesh_count,
              "unassigned_material_slots_before_terrain_override": missing_slots,
              "mesh_components": sum(len(actor.get_components_by_class(unreal.StaticMeshComponent))
                                     for actor in actors.get_all_level_actors()),
              "player_start_cm": [spawn.x, spawn.y, spawn.z],
              "active_nav_tiles": active_nav_tiles, "arrival_on_navmesh": arrival_on_navmesh,
              "camera_occluders": occluders}
    report_path = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "ElderboomCommission.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_ELDERBOOM_COMMISSION_OK {report}")


def tick(_delta):
    # Saving the level can pump Slate while this callback is already running.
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
