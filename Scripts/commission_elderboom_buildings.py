"""Pair Elderboom's authored building roster with furnished interiors and validated approaches."""

import json
from pathlib import Path
import sys
import time
import traceback
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from elderboom_room_variants import room_layout


MAP = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
ROOMS = "/Game/Aetherbound/World/Eldervale/Elderboom/Interiors"

# Source roof labels identify footprints across the arrival and exterior sublevel.
# Fronts favor the shared streets and courtyards. The audit checks every selected approach.
BUILDINGS = (
    ("village-hall", "Elderboom Hall", "Hall", (200, 201), "north"),
    ("herbalist", "The Herbalist's House", "Alchemy", (202, 203), "east"),
    ("cooper", "Cooper's Workshop", "Workshop", (204, 205), "east"),
    ("chapel", "The Hollow Chapel", "Chapel", (206, 207), "east"),
    ("watch-house", "Crossing Watch House", "Hall", (209, 210), "east"),
    ("crossing-store", "Crossing Storehouse", "Storehouse", (211, 212), "east"),
    ("gate-house", "South Gate House", "Workshop", (213, 214), "east"),
    ("rowan-cottage", "Rowan Cottage", "Residence", (215, 216), "north"),
    ("brewhouse", "West Brewhouse", "Tavern", (217, 218), "east"),
    ("west-orchard", "West Orchard Barn", "Storehouse", (219, 220), "south"),
    ("miller", "Miller's Workshop", "Workshop", (221, 222), "north"),
    ("west-lodge", "West Lodge", "Hall", (223, 224), "east"),
    ("east-orchard", "East Orchard Barn", "Storehouse", (225, 226), "south"),
    ("alder-cottage", "Alder Cottage", "Residence", (229, 230), "north"),
    ("ash-cottage", "Ash Cottage", "Residence", (231, 232), "north"),
    ("birch-cottage", "Birch Cottage", "Residence", (233, 234), "north"),
    ("inn", "The Elder Bough Inn", "Tavern", (235, 236), "south"),
    ("smithy", "East Yard Smithy", "Smithy", (237, 238), "south"),
    ("east-store", "East Gate Storehouse", "Storehouse", (239, 240), "north"),
    ("market-shop", "Market Provisioner", "Shop", (241, 242), "west"),
)

SIDES = {"east": (1, 0), "west": (-1, 0), "north": (0, 1), "south": (0, -1)}
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def roof_bounds(mesh_actors, panels):
    corners = []
    for number in panels:
        label = f"Wall_400x{number}"
        actor = mesh_actors.get(label)
        if actor is None:
            raise RuntimeError(f"Source roof panel is missing: {label}")
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(actor.static_mesh_component)
        corners.extend((center - extent, center + extent))
    low = unreal.Vector(min(p.x for p in corners), min(p.y for p in corners), min(p.z for p in corners))
    high = unreal.Vector(max(p.x for p in corners), max(p.y for p in corners), max(p.z for p in corners))
    return (low + high) / 2, (high - low) / 2


def find_approach(world, start, center, extent, front):
    nav = unreal.WBLevelTools
    for side in (front, *(side for side in SIDES if side != front)):
        dx, dy = SIDES[side]
        outward = unreal.Vector(dx, dy, 0)
        tangent = unreal.Vector(-dy, dx, 0)
        edge = extent.x if dx else extent.y
        frontage = extent.y if dx else extent.x
        for fraction in (0.0, -0.36, 0.36, -0.72, 0.72):
            for setback in (110.0, 165.0):
                sample = center + outward * (edge + setback) + tangent * (frontage * fraction)
                sample.z = center.z - extent.z - 150.0
                approach = nav.project_navigation_point(world, sample, unreal.Vector(60, 60, 450))
                if approach is None or (approach - sample).length2d() > 60.0:
                    continue
                return_sample = approach + outward * 148.0
                arrival = nav.project_navigation_point(world, return_sample, unreal.Vector(47, 47, 100))
                if arrival is None or (arrival - return_sample).length2d() > 47.0:
                    continue
                path = nav.find_navigation_path(world, start, approach)
                if path and path.is_valid() and not path.is_partial():
                    return approach, arrival, outward, path.get_path_length()
    return None


def run():
    if not LEVELS.load_level(MAP):
        raise RuntimeError(f"Could not open {MAP}")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    deadline = time.monotonic() + 90
    yield
    while unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world):
        if time.monotonic() > deadline:
            raise RuntimeError("Town navigation did not become ready")
        yield

    by_label = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    player_start = by_label["Elderboom Arrival"].get_actor_location()
    start = unreal.WBLevelTools.project_navigation_point(world, player_start, unreal.Vector(65, 65, 160))
    if start is None:
        raise RuntimeError("Player Start has no navigation")
    door_class = unreal.load_class(None, "/Script/Aetherbound.ABBuildingDoor")
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    report = []
    for stable_id, name, room, panels, front in BUILDINGS:
        layout = room_layout(room, stable_id)
        interior_path = f"{ROOMS}/L_Elderboom{layout}"
        interior = assets.load_asset(interior_path)
        if not interior:
            raise RuntimeError(f"Missing furnished interior {interior_path}")
        center, extent = roof_bounds(by_label, panels)
        entry = find_approach(world, start, center, extent, front)
        if entry is None:
            report.append({"id": stable_id, "name": name, "source_roof_panels": panels, "status": "unreachable"})
            continue
        position, arrival, outward, length = entry
        position += unreal.Vector(0, 0, 94)
        arrival += unreal.Vector(0, 0, 94)
        rotation = unreal.MathLibrary.make_rot_from_x(outward)
        key = f"Elderboom Door - {name}"
        door = by_label.get(key)
        if door:
            door.set_actor_location(position, False, True)
            door.set_actor_rotation(rotation, True)
        else:
            door = ACTORS.spawn_actor_from_class(door_class, position, rotation)
            if not door:
                raise RuntimeError(f"Could not place {name}")
            door.set_actor_label(key)
        door.set_editor_property("building_id", f"elderboom.{stable_id}")
        door.set_editor_property("building_name", unreal.Text(name))
        door.set_editor_property("interior_level", interior)
        door.get_editor_property("arrival_point").set_world_location(arrival, False, True)
        report.append({"id": stable_id, "name": name, "source_roof_panels": panels,
                       "status": "authored", "room": room, "layout": layout, "route_cm": length,
                       "entrance_cm": [position.x, position.y, position.z]})

    path = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "ElderboomBuildingManifest.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if any(entry["status"] != "authored" for entry in report):
        raise RuntimeError(f"Some buildings have no complete approach. Inspect {path}.")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the authored entrances")
    unreal.log(f"AB_ELDERBOOM_BUILDINGS_OK {len(report)} authored entrances")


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
