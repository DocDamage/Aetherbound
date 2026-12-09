"""Place the Hearthvale watch loft in the commissioned Elderboom arrival level."""
import json
from pathlib import Path
import time
import traceback
import unreal


MAP = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
MESHES = "/Game/Hearthvale/Meshes"
LOCAL = "/Game/Aetherbound/Local/HearthvaleLoft"
ORIGIN = unreal.Vector(2900, 2780, 110)
UPPER_HEIGHT = 300.0
VOLUME_HEIGHT = 180.0
LOFT_LABEL = "Elderboom Watch Loft"


def load_mesh(assets, relative, walkable=False):
    source = f"{MESHES}/{relative}"
    mesh = unreal.load_asset(source)
    if not mesh:
        raise RuntimeError(f"Missing Hearthvale mesh {source}")
    if not walkable:
        return mesh

    local = f"{LOCAL}/{mesh.get_name()}"
    mesh = unreal.load_asset(local) if assets.does_asset_exist(local) else assets.duplicate_asset(source, local)
    if not mesh:
        raise RuntimeError(f"Could not create the loft collision copy of {source}")
    setup = mesh.get_editor_property("body_setup")
    collision = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    if setup.get_editor_property("collision_trace_flag") != collision:
        setup.set_editor_property("collision_trace_flag", collision)
        if not assets.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Could not save collision for {local}")
    return mesh


def run():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    if not levels.load_level(MAP):
        raise RuntimeError(f"Could not open {MAP}")

    volumes = unreal.load_class(None, "/Script/Aetherbound.ABFloorVisibilityVolume")
    existing = {actor.get_actor_label(): actor for actor in actors.get_all_level_actors()
                if actor.get_actor_label().startswith(LOFT_LABEL)}

    def place(actor_class, name, offset, rotation=None):
        label = f"{LOFT_LABEL} {name}"
        location = ORIGIN + unreal.Vector(*offset)
        rotation = rotation or unreal.Rotator()
        actor = existing.get(label)
        if actor:
            actor.set_actor_location(location, False, True)
            actor.set_actor_rotation(rotation, True)
        else:
            actor = actors.spawn_actor_from_class(actor_class, location, rotation)
            if not actor:
                raise RuntimeError(f"Could not place {label}")
            actor.set_actor_label(label)
        return actor

    def mesh_piece(name, mesh, offset, rotation=None, navigate=False):
        actor = place(unreal.StaticMeshActor, name, offset, rotation)
        component = actor.static_mesh_component
        component.set_static_mesh(mesh)
        component.set_collision_profile_name("BlockAll")
        unreal.WBLevelTools.set_component_navigation(component, navigate)
        return actor

    deck = load_mesh(assets, "Floor/SM_PlanksFloor_A", True)
    stair = load_mesh(assets, "Stairs/SM_Stairs_Wooden_A_150_Wide", True)
    post = load_mesh(assets, "Planks/SM_Beam_A_300")
    rail = load_mesh(assets, "Handrails/SM_Wood_Handrails_300")
    barrel = load_mesh(assets, "Barrels/SM_Barrel_A")
    crate = load_mesh(assets, "Boxes/SM_Box_Wooden_A")

    for x in (0, 300, 600):
        for y in (300, 600):
            mesh_piece(f"Ground Deck {x}-{y}", deck, (x, y, 0), navigate=True)

    upper = [mesh_piece(f"Upper Deck {y}", deck, (0, y, UPPER_HEIGHT), navigate=True) for y in (300, 600)]
    mesh_piece("Lower Stair", stair, (700, 300, 0), navigate=True)
    mesh_piece("Upper Stair", stair, (500, 300, 150), navigate=True)

    for x in (10, 290):
        for y in (10, 590):
            mesh_piece(f"Support {x}-{y}", post, (x, y, 0), unreal.Rotator(pitch=90))
    for y in (10, 590):
        mesh_piece(f"Joist {y}", post, (0, y, 290))
    for name, (x, y), yaw in (
        ("West Rail South", (5, 0), 90), ("West Rail North", (5, 300), 90),
        ("South Rail", (0, 5), 0), ("North Rail", (0, 595), 0),
        ("Landing Rail", (295, 300), 90),
    ):
        upper.append(mesh_piece(name, rail, (x, y, UPPER_HEIGHT), unreal.Rotator(yaw=yaw)))
    upper.append(mesh_piece("Upper Barrels", barrel, (85, 535, UPPER_HEIGHT)))
    upper.append(mesh_piece("Upper Supply Crate", crate, (155, 515, UPPER_HEIGHT)))
    mesh_piece("Ground Barrels", barrel, (730, 485, 0))

    zone = place(volumes, "Visibility", (450, 300, VOLUME_HEIGHT))
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(450, 300, 245))
    level = unreal.ABFloorVisibilityLevel()
    level.set_editor_property("surface_height", UPPER_HEIGHT - VOLUME_HEIGHT)
    level.set_editor_property("geometry", upper)
    zone.set_editor_property("floors", [level])

    nav = place(unreal.NavMeshBoundsVolume, "Navigation", (420, 275, 230))
    if not unreal.WBLevelTools.configure_navigation_volume(nav, unreal.Vector(1260, 1200, 850)):
        raise RuntimeError("Could not configure loft navigation bounds")
    world = zone.get_world()
    deadline = time.monotonic() + 60
    yield
    while unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world):
        if time.monotonic() >= deadline:
            raise RuntimeError("Loft navigation did not finish")
        yield
    count, has_ground = unreal.WBLevelTools.build_navigation_for_start(nav, ORIGIN + unreal.Vector(140, 430, 94))
    if not has_ground or not count:
        raise RuntimeError("The ground deck did not join navigation")

    if not levels.save_current_level():
        raise RuntimeError("Could not save the Elderboom loft")
    report = {"loft_origin_cm": [ORIGIN.x, ORIGIN.y, ORIGIN.z], "upper_deck_height_cm": ORIGIN.z + UPPER_HEIGHT,
              "upper_floor_pieces": len(upper), "active_nav_tiles": count}
    path = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "ElderboomLoftCommission.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_ELDERBOOM_LOFT_OK {report}")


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
