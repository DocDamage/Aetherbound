"""Commission the owned cathedral, its spiral route and the Eldervale approach."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, ground, map_label, place,
                                 tagged_start, travel_exit, validate_route, wait_for_navigation, world_for)

SOURCE = "/Game/Crownfall/Maps/L_Crownfall"
CATHEDRAL = "/Game/Aetherbound/World/Eldervale/Crownfall/L_Crownfall"
OVERWORLD = "/Game/Aetherbound/World/Overworld/L_EldervaleOverworld"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
NAV_LABEL = "Crownfall Nave and Gallery Navigation"
GROUND_FLOOR = 0
UPPER_FLOOR = 1100
EAST_FOOT = unreal.Vector(1200, 1910, GROUND_FLOOR) + CAPSULE_OFFSET
EAST_GALLERY = unreal.Vector(1130, 1440, UPPER_FLOOR) + CAPSULE_OFFSET


def copy_cathedral():
    if not ASSETS.does_asset_exist(CATHEDRAL):
        source = world_for(SOURCE)
        if not unreal.EditorLoadingAndSavingUtils.save_map(source, CATHEDRAL):
            raise RuntimeError("Could not save a project copy of the owned cathedral")


def camera_zone(label, center, extent, distance, pitch, fov, priority):
    zone_type = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    zone = place(zone_type, label, center, unreal.Rotator())
    zone.set_editor_property("zone_id", label.lower().replace(" ", "."))
    zone.set_editor_property("priority", priority)
    zone.get_editor_property("bounds").set_box_extent(extent)
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=-90))
    settings.set_editor_property("distance", distance)
    settings.set_editor_property("focus_height", 42.0)
    settings.set_editor_property("fov", fov)
    zone.set_editor_property("local_settings", settings)


def frame_cathedral():
    camera_zone("Crownfall Nave Camera", unreal.Vector(20, 350, 970), unreal.Vector(1930, 2370, 1250),
                1100.0, -35, 41.0, 0)
    zone_type = unreal.load_class(None, "/Script/Aetherbound.ABFloorVisibilityVolume")
    geometry = ACTORS.get_all_level_actors()
    for name, x, side in (("East", 1200, 1), ("West", -1200, -1)):
        camera_zone(f"Crownfall {name} Stair Camera", unreal.Vector(x, 2440, 635),
                    unreal.Vector(410, 480, 800), 350.0, -28, 52.0, 10)
        origin = unreal.Vector(x, 380, 690)
        volume = place(zone_type, f"Crownfall {name} Gallery Visibility", origin, unreal.Rotator())
        volume.get_editor_property("bounds").set_box_extent(unreal.Vector(415, 1620, 690))
        upper = []
        for actor in geometry:
            if not isinstance(actor, unreal.StaticMeshActor):
                continue
            component = actor.static_mesh_component
            asset = component.get_editor_property("static_mesh")
            if not asset or not asset.get_name().startswith(("SM_S_SecondFloor", "SM_S_HandrailV1")):
                continue
            center, _, _ = unreal.SystemLibrary.get_component_bounds(component)
            if side * center.x > 0 and -1250 <= center.y <= 2010 and 1020 <= center.z <= 1290:
                upper.append(actor)
        if not upper:
            raise RuntimeError(f"The {name.lower()} gallery geometry is missing")
        floor = unreal.ABFloorVisibilityLevel()
        floor.set_editor_property("surface_height", UPPER_FLOOR - origin.z)
        floor.set_editor_property("geometry", upper)
        volume.set_editor_property("floors", [floor])

    for actor in geometry:
        if not isinstance(actor, unreal.StaticMeshActor) or not actor.get_actor_label().startswith("S_Staircase"):
            continue
        component = actor.static_mesh_component
        asset = component.get_editor_property("static_mesh")
        if not asset:
            continue
        name = asset.get_name()
        if name in ("SM_S_StaircaseWalls", "SM_S_StaircaseWalls_Pillars", "SM_S_StaircaseInnerWalls",
                    "SM_S_StaircaseWallPillars", "SM_S_StaircaseCeilingSupport", "SM_S_StaircaseDome"):
            tags = list(component.component_tags)
            if "AB.Occlusion.KeepVisible" not in tags:
                if "AB.Occlusion.Wall" not in tags:
                    component.set_editor_property("component_tags", [*tags, "AB.Occlusion.Wall"])
                unreal.WBLevelTools.set_camera_occlusion_trace(component, True)


def add_vertical_routes():
    cube = ASSETS.load_asset("/Engine/BasicShapes/Cube")
    wood = ASSETS.load_asset("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_Old")
    stone = ASSETS.load_asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone")
    ladder_mesh = ASSETS.load_asset("/Game/Hearthvale/Meshes/Furniture/SM_Ladder_A")
    if not all((cube, wood, stone, ladder_mesh)):
        raise RuntimeError("Crownfall traversal meshes and materials must be installed")

    def block(name, position, size, material=wood, *, navigation=True):
        actor = place(unreal.StaticMeshActor, f"Crownfall {name}", unreal.Vector(*position), unreal.Rotator())
        mesh = actor.static_mesh_component
        mesh.set_static_mesh(cube)
        mesh.set_material(0, material)
        mesh.set_collision_profile_name("BlockAll")
        actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
        unreal.WBLevelTools.set_component_navigation(mesh, navigation)
        return actor

    # A timber maintenance landing covers the native stone trim on the gallery edge.
    # The original map remains available with its continuous handrail.
    native_rail = next(actor for actor in ACTORS.get_all_level_actors()
                       if actor.get_actor_label() == "S_HandrailV6")
    native_rail.set_actor_hidden_in_game(True)
    native_rail.set_actor_enable_collision(False)
    native_rail.set_is_temporarily_hidden_in_editor(True)
    unreal.WBLevelTools.set_component_navigation(native_rail.static_mesh_component, False)
    decking = [
        block("Service Landing", (748, 1635, 1106), (282, 390, 28)),
        block("Ladder Landing", (581, 1510, 1106), (58, 140, 28)),
        block("South Landing Rail", (695, 1448, 1175), (312, 16, 110)),
        block("North Landing Rail", (720, 1824, 1175), (256, 16, 110)),
        block("Landing Rail Between Routes", (598, 1609, 1175), (16, 64, 110)),
        block("Gallery Rail Extension", (833, 1883, 1155), (22, 118, 110)),
    ]

    ladder_type = unreal.load_class(None, "/Script/Aetherbound.ABTraversalLadder")
    ladder = place(ladder_type, "Crownfall Maintenance Ladder", unreal.Vector(506, 1510, 0), unreal.Rotator())
    ladder.set_editor_property("rise", 1120.0)
    ladder.set_editor_property("upper_landing_distance", 152.0)

    for index in range(5):
        actor = place(unreal.StaticMeshActor, f"Crownfall Ladder Section {index + 1}", unreal.Vector(),
                      unreal.Rotator())
        mesh = actor.static_mesh_component
        mesh.set_static_mesh(ladder_mesh)
        mesh.set_collision_profile_name("NoCollision")
        unreal.WBLevelTools.set_component_navigation(mesh, False)
        actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(mesh)
        if extent.x > extent.y:
            actor.set_actor_rotation(unreal.Rotator(yaw=90), True)
            _, extent, _ = unreal.SystemLibrary.get_component_bounds(mesh)
        actor.set_actor_scale3d(unreal.Vector(19 / max(extent.x, 1), 43 / max(extent.y, 1),
                                             112 / max(extent.z, 1)))
        center, _, _ = unreal.SystemLibrary.get_component_bounds(mesh)
        actor.set_actor_location(unreal.Vector(554, 1510, 112 + 224 * index) - center, False, True)

    lift_type = unreal.load_class(None, "/Script/Aetherbound.ABTraversalLift")
    lift = place(lift_type, "Crownfall Gallery Lift", unreal.Vector(507, 1720, 0), unreal.Rotator())
    lift.set_editor_property("rise", 1104.0)
    lift.set_editor_property("lower_call", unreal.Vector(-205, 0, 0))
    lift.set_editor_property("upper_call", unreal.Vector(212, 0, 1120))
    for name, position, scale in (("platform", (0, 0, 4), (1.98, 1.72, .24)),
                                  ("upper_gate", (110, 0, 1177), (.18, 1.80, 1.14))):
        mesh = lift.get_editor_property(name)
        mesh.set_static_mesh(cube)
        mesh.set_material(0, wood)
        mesh.set_relative_location(unreal.Vector(*position), False, True)
        mesh.set_relative_scale3d(unreal.Vector(*scale))

    # Keep the platform path clear between the posts and leave the west face open at the nave.
    for y, side in ((1626, "South"), (1814, "North")):
        for x, depth in ((411, "Outer"), (599, "Inner")):
            block(f"Lift {side} {depth} Guide", (x, y, 592), (16, 14, 1184), navigation=False)
        block(f"Lift {side} Guard", (505, y, 570), (170, 10, 1060), navigation=False)
    block("Lift Header", (506, 1720, 1390), (232, 214, 25), navigation=False)
    block("Nave Call Post", (302, 1660, 48), (16, 15, 96), navigation=False)
    block("Gallery Call Post", (715, 1804, 1168), (16, 15, 96), navigation=False)

    block("Nave Maintenance Ledge", (274, 1460, 60), (118, 132, 120), stone)
    block("Ledge Return Step", (351, 1460, 30), (36, 132, 60), stone)

    for name, message, position in (
        ("Ladder", "Gallery ladder", (525, 1470, 153)),
        ("Nave Call", "Gallery lift", (299, 1660, 114)),
        ("Gallery Call", "Nave lift", (701, 1804, 1233)),
        ("Ledge", "Jump to mantle", (211, 1460, 142)),
    ):
        marker = place(unreal.TextRenderActor, f"Crownfall {name} Sign", unreal.Vector(*position), unreal.Rotator(yaw=180))
        letters = marker.get_editor_property("text_render")
        letters.set_text(unreal.Text(message))
        letters.set_world_size(19)
        letters.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
        letters.set_text_render_color(unreal.Color(255, 236, 184, 255))

    origin = unreal.Vector(712, 1635, 690)
    kind = unreal.load_class(None, "/Script/Aetherbound.ABFloorVisibilityVolume")
    visibility = place(kind, "Crownfall Service Landing Visibility", origin, unreal.Rotator())
    visibility.get_editor_property("bounds").set_box_extent(unreal.Vector(335, 260, 690))
    floor = unreal.ABFloorVisibilityLevel()
    floor.set_editor_property("surface_height", 1120 - origin.z)
    floor.set_editor_property("geometry", decking)
    visibility.set_editor_property("floors", [floor])


def verify_stairs(world):
    nav = unreal.WBLevelTools
    lower = nav.project_navigation_point(world, EAST_FOOT, NAV_EXTENT)
    upper = nav.project_navigation_point(world, EAST_GALLERY, NAV_EXTENT)
    if lower is None or upper is None or upper.z - lower.z < 1000:
        raise RuntimeError("Recast does not cover both Crownfall floors")
    lengths = []
    for start, finish in ((lower, upper), (upper, lower)):
        path = nav.find_navigation_path(world, start, finish)
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError("Crownfall's east stair route is disconnected")
        stair_points = [p for p in path.path_points if lower.z + 125 < p.z < upper.z - 125]
        if not stair_points or not all(point.x > 800 and point.y > 2040 for point in stair_points):
            raise RuntimeError("The navigation route skips the east spiral stair")
        lengths.append(path.get_path_length())
    return {"floor_rise_cm": upper.z - lower.z, "up_path_cm": lengths[0], "down_path_cm": lengths[1]}


def commission_cathedral():
    copy_cathedral()
    yield
    world = world_for(CATHEDRAL)
    settings = world.get_world_settings()
    config_class = unreal.load_class(None, "/Script/NavigationSystem.NavigationSystemModuleConfig")
    current = settings.get_editor_property("navigation_system_config")
    if not current or current.get_class() != config_class:
        settings.set_editor_property("navigation_system_config", unreal.new_object(config_class, outer=settings))
        if not LEVELS.save_current_level():
            raise RuntimeError("Could not enable Crownfall navigation")
        world = world_for(CATHEDRAL)
        settings = world.get_world_settings()
    yield
    settings.set_editor_property("default_game_mode", ASSETS.load_asset(GAME_MODE).generated_class())
    frame_cathedral()
    add_vertical_routes()
    yield from wait_for_navigation(world)
    initial = tagged_start("PlayerStart", "DefaultArrival", unreal.Vector(20, 1140, 94), -90)
    arrival = tagged_start("Crownfall Arrival from Overworld", "Crownfall.FromOverworld", unreal.Vector(20, 1470, 94), -90)
    exit_actor = travel_exit("Crownfall Return to Eldervale", "crownfall.to-overworld", "Eldervale Overworld", OVERWORLD,
                             "Overworld.FromCrownfall", unreal.Vector(20, 2140, GROUND_FLOOR),
                             unreal.Vector(-230, 2140, GROUND_FLOOR))

    has_navigation = any(actor.get_actor_label() == NAV_LABEL for actor in ACTORS.get_all_level_actors())
    if not has_navigation:
        nav = place(unreal.NavMeshBoundsVolume, NAV_LABEL, unreal.Vector(20, 400, 730), unreal.Rotator())
        if not unreal.WBLevelTools.configure_navigation_volume(nav, unreal.Vector(4050, 5380, 2100)):
            raise RuntimeError("Could not configure the Crownfall navigation bounds")
        yield from wait_for_navigation(world)
        tiles, projected = unreal.WBLevelTools.build_navigation_for_start(nav, initial.get_actor_location())
        if not tiles or not projected:
            raise RuntimeError("Crownfall's nave is missing its Recast mesh")
        unreal.log(f"Crownfall navigation has {tiles} active tiles")

    stairs = verify_stairs(world)
    connection = validate_route(world, initial, exit_actor, arrival)
    return {**connection, **stairs}


def overworld_ground(world, xy):
    return ground(world, *xy, terrain_labels=("overworldterrain",), top=4500, bottom=-1000)


def miniature(world, label, relative, xy, scale):
    asset = ASSETS.load_asset(f"/Game/Crownfall/Assets/{relative}")
    if not asset:
        raise RuntimeError(f"Could not load the Crownfall landmark mesh {relative}")
    base = overworld_ground(world, xy)
    actor = place(unreal.StaticMeshActor, label, base, unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(asset)
    component.set_collision_profile_name("NoCollision")
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    unreal.WBLevelTools.set_component_navigation(component, False)
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    origin = center - unreal.Vector(0, 0, extent.z)
    actor.set_actor_location(actor.get_actor_location() + base - origin, False, True)


def commission_overworld():
    world = world_for(OVERWORLD)
    yield
    stops = {str(actor.get_editor_property("player_start_tag")): actor
             for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)}
    gate_position = overworld_ground(world, (8250, -3330))
    arrival = tagged_start("Overworld Arrival from Crownfall", "Overworld.FromCrownfall",
                           overworld_ground(world, (7560, -3090)) + CAPSULE_OFFSET, 160)
    exit_actor = travel_exit("Overworld Entrance to Crownfall", "overworld.to-crownfall", "Crownfall Cathedral",
                             CATHEDRAL, "Crownfall.FromOverworld", gate_position)
    map_label("Crownfall Map Label", "Crownfall Cathedral", gate_position)
    for index, xy in enumerate(((8570, -3150), (8940, -3530)), start=1):
        miniature(world, f"Crownfall Overworld Spire {index}", "EntranceAssets/SM_S_EntranceSpire", xy, 0.31)
    miniature(world, "Crownfall Overworld Portal", "NaveAssets/SM_S_ArchDoorV1", (8740, -3340), 0.68)
    yield
    return validate_route(world, stops["DefaultArrival"], exit_actor, arrival, stops["Overworld.FromFaymere"])


def run():
    cathedral = yield from commission_cathedral()
    report = {"cathedral": cathedral}
    if os.environ.get("AB_CROWNFALL_CATHEDRAL_ONLY") != "1":
        report["overworld"] = yield from commission_overworld()
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "CrownfallCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_CROWNFALL_COMMISSION_OK {report}")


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
