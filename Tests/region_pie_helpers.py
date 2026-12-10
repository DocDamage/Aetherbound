"""PIE player, arrival and trailhead helpers used by the regional tests."""

import math
from pathlib import Path
import sys
import time

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from eldervale_overworld_layout import BRIDGE_HALF_WIDTH, BRIDGE_X, BRIDGE_Y

OVERWORLD_LEVEL = "L_EldervaleOverworld"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"


def require(condition, description):
    if not condition:
        raise AssertionError(description)


def wait_until(condition, timeout, description):
    deadline = time.monotonic() + timeout
    while not (result := condition()):
        require(time.monotonic() < deadline, description)
        yield
    return result


def wait(world, seconds):
    end = unreal.GameplayStatics.get_time_seconds(world) + seconds
    yield from wait_until(lambda: unreal.GameplayStatics.get_time_seconds(world) >= end,
                          45, "The PIE world stopped ticking")


def command(world, pc, text):
    unreal.SystemLibrary.execute_console_command(world, text, pc)


def tap(world, pc, key):
    require(unreal.WBLevelTools.send_pie_key(pc, key, True), f"Could not press {key}")
    yield from wait(world, 0.15)
    require(unreal.WBLevelTools.send_pie_key(pc, key, False), f"Could not release {key}")


def get_player(level):
    world = WORLDS.get_game_world()
    if world and unreal.GameplayStatics.get_current_level_name(world) == level:
        pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
        pc = unreal.GameplayStatics.get_player_controller(world, 0)
        if pawn and pc:
            return world, pc, pawn
    return None


def actors(world, native_class):
    kind = unreal.load_class(None, f"/Script/Aetherbound.{native_class}")
    return unreal.GameplayStatics.get_all_actors_of_class(world, kind)


def check_arrival(world, pawn, tag):
    starts = [start for start in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
              if str(start.get_editor_property("player_start_tag")) == tag]
    require(len(starts) == 1, f"Expected one arrival marker for {tag}")
    yield from wait(world, 0.45)
    position = pawn.get_actor_location()
    error = (position - starts[0].get_actor_location()).length2d()
    require(error <= 45 and pawn.get_editor_property("character_movement").is_moving_on_ground(),
            f"{tag} did not land safely at its named entrance, offset {error:.1f} cm")
    require(unreal.WBLevelTools.project_navigation_point(world, position, unreal.Vector(65, 65, 175)),
            f"{tag} is outside navigation")
    return {"arrival_tag": tag, "offset_cm": error, "pawn_cm": [position.x, position.y, position.z]}


def camera_framing(world, pawn, landmark, height_range=(25, 69)):
    """Project the capsule endpoints using the actual camera after collision."""
    camera = unreal.GameplayStatics.get_player_camera_manager(world, 0)
    rotation = camera.get_camera_rotation()
    forward = unreal.MathLibrary.get_forward_vector(rotation)
    up = unreal.MathLibrary.get_up_vector(rotation)
    right = unreal.MathLibrary.get_right_vector(rotation)
    offset = pawn.get_actor_location() - camera.get_camera_location()
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    span = unreal.Vector(0, 0, half_height)
    fov = camera.get_fov_angle()
    tan_half_fov = math.tan(math.radians(fov) / 2)

    def dot(a, b):
        return a.x * b.x + a.y * b.y + a.z * b.z

    projected = []
    for point in (offset - span, offset + span):
        depth = dot(point, forward)
        require(depth > 0, f"Camera moved behind the subject at {landmark}")
        horizontal = dot(point, right) / (depth * tan_half_fov)
        vertical = dot(point, up) * (16 / 9) / (depth * tan_half_fov)
        projected.append((horizontal, vertical))

    percentage = 50 * abs(projected[1][1] - projected[0][1])
    summary = {"camera_distance_cm": round(offset.length(), 2), "camera_fov": round(fov, 2),
               "player_projected_pct_16x9": round(percentage, 2)}
    require(all(abs(coordinate) < .97 for point in projected for coordinate in point) and
            height_range[0] < percentage < height_range[1],
            f"Camera framing failed at {landmark}: {summary}, screen points {projected}")
    return summary


def depart(world, pc, pawn, exit_id, key):
    gate, = [gate for gate in actors(world, "ABTravelExit") if str(gate.get_editor_property("exit_id")) == exit_id]
    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 180)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    finish = nav.project_navigation_point(world, gate.get_actor_location(), extent)
    require(start is not None and finish is not None, f"{exit_id} has no navigable approach")
    path = nav.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"{exit_id} was disconnected")
    length = path.get_path_length()
    require(length >= 250, f"Expected a walk to {exit_id}, got {length:.1f} cm")
    unreal.log(f"Walking {length:.0f} cm to {exit_id}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    bridge_x = BRIDGE_X * 100
    expect_bridge = (unreal.GameplayStatics.get_current_level_name(world) == OVERWORLD_LEVEL and
                     (start.x > bridge_x) != (finish.x > bridge_x))
    bridge_crossing = None
    previous = pawn.get_actor_location()
    deadline = time.monotonic() + 60
    while pc.find_travel_exit() != gate:
        position = pawn.get_actor_location()
        if time.monotonic() >= deadline:
            raise AssertionError(f"The pawn could not walk to {exit_id}. Position {position}, goal {finish}, "
                                 f"overlapping exit {pawn.is_overlapping_actor(gate)}")
        if expect_bridge and (position.x > bridge_x) != (previous.x > bridge_x):
            fraction = (bridge_x - previous.x) / (position.x - previous.x)
            bridge_crossing = previous.y + (position.y - previous.y) * fraction
        previous = position
        yield
    approach = {"approach_cm": length}
    if expect_bridge:
        require(bridge_crossing is not None and abs(bridge_crossing - BRIDGE_Y * 100) <= BRIDGE_HALF_WIDTH * 100,
                f"The pawn did not cross the bridge on the way to {exit_id}")
        approach["bridge_crossing_y_cm"] = bridge_crossing
    pc.stop_movement()
    unreal.log(f"Using {key} at {exit_id}")
    release_at = unreal.GameplayStatics.get_time_seconds(world) + 0.15
    require(unreal.WBLevelTools.send_pie_key(pc, key, True), f"Could not press {key}")
    yield from wait_until(lambda: WORLDS.get_game_world() != world or
                          unreal.GameplayStatics.get_time_seconds(world) >= release_at,
                          45, "The exit interaction stopped ticking")
    if WORLDS.get_game_world() == world:
        require(unreal.WBLevelTools.send_pie_key(pc, key, False), f"Could not release {key}")
    return approach


def capture(world, pc, filename):
    command(world, pc, f'HighResShot 1280x720 filename="{(OUTPUT / filename).as_posix()}"')
    yield from wait(world, 0.8)
