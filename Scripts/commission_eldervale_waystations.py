"""Commission Recast-checked waystations and the two coach departures."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_eldervale_discoveries import LANDMARKS, at_start, native_actors
from regional_trailheads import CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit, world_for


@dataclass(frozen=True)
class Station:
    id: str
    name: str
    level: str
    anchor: str
    yaw: float

    @property
    def arrival(self):
        return f"Waystation.{self.id}"


STATIONS = (
    Station("elderboom", "Elderboom Waystation", LANDMARKS[0].level, "DefaultArrival", 135),
    Station("whisperwood", "Birchwood Waystation", LANDMARKS[1].level, "Whisperwood.FromElderboom", 125),
    Station("faymere", "Faymere Waystation", LANDMARKS[2].level, "Faymere.FromWhisperwood", 120),
    Station("highcrest", "Terrace Waystation", LANDMARKS[3].level, LANDMARKS[3].id, 42),
)

DIRECTIONS = (
    (1.0, 0.0), (0.7, -0.7), (0.0, -1.0), (-0.7, -0.7),
    (-1.0, 0.0), (-0.7, 0.7), (0.0, 1.0), (0.7, 0.7),
)


def route(world, origin, goal):
    path = unreal.WBLevelTools.find_navigation_path(world, origin, goal)
    return path if path and path.is_valid() and not path.is_partial() else None


def nearby(world, origin, start, distances, exclusions, height_limit):
    for distance in distances:
        for x, y in DIRECTIONS:
            sample = origin + unreal.Vector(x * distance, y * distance, 0)
            point = unreal.WBLevelTools.project_navigation_point(world, sample, unreal.Vector(60, 60, 150))
            if point is None or (point - sample).length2d() > 40 or abs(point.z - origin.z) > height_limit:
                continue
            if any((point - blocked).length2d() < clearance for blocked, clearance in exclusions):
                continue
            if route(world, start, point):
                return point
    raise RuntimeError(f"No clear, reachable site near {origin}")


def sign(label, caption, point, yaw):
    block = unreal.load_asset("/Engine/BasicShapes/Cube")
    stone = unreal.load_asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone")
    gold = unreal.load_asset("/Game/Crownfall/Assets/AltarAssets/MI_Gold")
    # Keep the sign to the side of the interaction and return spawn.
    base = point + unreal.Vector(-24, 90, 0)
    for suffix, material, height, scale in (
        ("Base", stone, 9, (.63, .44, .18)),
        ("Post", stone, 59, (.17, .17, 1.18)),
        ("Cap", gold, 121, (.46, .37, .10)),
    ):
        prop = place(unreal.StaticMeshActor, f"{label} {suffix}", base + unreal.Vector(0, 0, height), unreal.Rotator())
        mesh = prop.static_mesh_component
        mesh.set_static_mesh(block)
        mesh.set_material(0, material)
        mesh.set_collision_profile_name("NoCollision")
        unreal.WBLevelTools.set_component_navigation(mesh, False)
        prop.set_actor_scale3d(unreal.Vector(*scale))
    text = place(unreal.TextRenderActor, f"{label} Sign", base + unreal.Vector(0, 0, 167),
                 unreal.Rotator(pitch=36, yaw=yaw))
    lettering = text.get_editor_property("text_render")
    lettering.set_text(unreal.Text(caption))
    lettering.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    lettering.set_world_size(22)
    lettering.set_text_render_color(unreal.Color(255, 234, 174, 255))


def commission_station(world, station):
    nav = unreal.WBLevelTools
    start = nav.project_navigation_point(world, at_start("DefaultArrival"), unreal.Vector(75, 75, 175))
    if start is None:
        raise RuntimeError(f"No walkable default arrival in {station.name}")
    if station.anchor.endswith(".terrace"):
        anchor, = [actor.get_actor_location() for actor in native_actors("ABDiscoveryMarker")
                   if str(actor.get_editor_property("discovery_id")) == station.anchor]
    else:
        anchor = at_start(station.anchor)
    anchor.z -= CAPSULE_OFFSET.z
    blockers = [
        (actor.get_actor_location(), 365)
        for kind in ("ABTravelExit", "ABBuildingDoor", "ABDiscoveryMarker")
        for actor in native_actors(kind)
        if not str(actor.get_actor_label()).startswith("Coach to ")
    ]
    point = nearby(world, anchor, start, (420, 540, 680, 820, 1000), blockers + [(anchor, 300)], 105)
    spawn = nearby(world, point, start, (220, 270, 325), blockers, 55)
    if not route(world, spawn, point):
        raise RuntimeError(f"The checkpoint cannot reach its station in {station.name}")

    station_type = unreal.load_class(None, "/Script/Aetherbound.ABWaystation")
    actor = place(station_type, station.name, point + CAPSULE_OFFSET, unreal.Rotator())
    actor.set_editor_property("station_id", station.id)
    actor.set_editor_property("station_name", unreal.Text(station.name))
    actor.set_editor_property("arrival_tag", station.arrival)
    tagged_start(f"{station.name} Checkpoint", station.arrival, spawn + CAPSULE_OFFSET, station.yaw)
    sign(station.name, station.name, point, station.yaw)

    details = {
        "checkpoint": station.arrival,
        "station_floor_cm": [point.x, point.y, point.z],
        "checkpoint_floor_cm": [spawn.x, spawn.y, spawn.z],
        "default_to_station_cm": route(world, start, point).get_path_length(),
        "checkpoint_to_station_cm": route(world, spawn, point).get_path_length(),
    }
    coaches = {"elderboom": STATIONS[-1], "highcrest": STATIONS[0]}
    if destination := coaches.get(station.id):
        coach = nearby(world, point, spawn, (540, 660, 780, 920, 1080),
                       blockers + [(point, 415), (spawn, 400)], 100)
        label = f"Coach to {destination.id.title()}"
        gate = travel_exit(label, f"{station.id}.coach-to-{destination.id}", label,
                           destination.level, destination.arrival, coach)
        gate.set_editor_property("requires_courier_delivery", True)
        sign(label, label, coach, station.yaw)
        details["coach_floor_cm"] = [coach.x, coach.y, coach.z]
        details["checkpoint_to_coach_cm"] = route(world, spawn, coach).get_path_length()
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {station.name}")
    return details


def main():
    def commission():
        report = {}
        for station in STATIONS:
            world = world_for(station.level)
            yield
            report[station.id] = commission_station(world, station)
            unreal.log(f"AB_WAYSTATION_SITE {station.id} {report[station.id]}")
        output = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
        output.mkdir(parents=True, exist_ok=True)
        (output / "EldervaleWaystationCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        unreal.log("AB_ELDERVALE_WAYSTATION_COMMISSION_OK")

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
