"""Exercise Highcrest's street links, walkways, and standing character clearance."""

import json
import math
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, WORLDS, actors, camera_framing, capture, check_arrival, get_player
from region_pie_helpers import require, wait, wait_until
from commission_highcrest_tunnels import (
    ARRIVAL_DEPTH, BRIDGE, CISTERN_LANE, CLEAR_HEIGHT, EAST_LANDING, FEEDER_CLEAR_Y, HIGHCREST, LOWER_HALL,
    MARKET, RIBS, STEP_COUNT, STEP_DEPTH, STEP_HEIGHT, TERRACE, THRESHOLD_DEPTH, UPPER_LANDING, WEST_LANDING,
)

RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(70, 70, 175)
VISIBILITY = unreal.TraceTypeQuery.ECC_VISIBILITY
NO_DEBUG = unreal.DrawDebugTrace.NONE


def tagged(world, kind, tag):
    return [actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, kind) if actor.actor_has_tag(tag)]


def standing_dimensions(pawn):
    capsule = pawn.get_editor_property("capsule_component")
    half = capsule.get_scaled_capsule_half_height()
    mesh = pawn.get_editor_property("mesh")
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(mesh)
    mesh_top = center.z + extent.z - (pawn.get_actor_location().z-half)
    return half, capsule.get_scaled_capsule_radius(), max(2*half, mesh_top)


def head_trace(world, pawn, origin, head_height, upper_bound):
    return unreal.SystemLibrary.line_trace_single(
        world, origin + unreal.Vector(0, 0, head_height), origin + unreal.Vector(0, 0, upper_bound),
        VISIBILITY, False, [pawn], NO_DEBUG, True)


class WalkClearance:
    def __init__(self):
        self.samples = 0
        self.max_standing_height = 0
        self.last = None
        self.passed_treads = set()

    def sample(self, world, pawn, at):
        if self.last is not None and (at - self.last).length2d() < 38:
            return
        self.last = at
        half, radius, height = standing_dimensions(pawn)
        self.max_standing_height = max(self.max_standing_height, height)
        feet = at - unreal.Vector(0, 0, half)
        inset = radius * .60
        for x, y in ((0, 0), (-inset, 0), (inset, 0), (0, -inset), (0, inset)):
            hit = head_trace(world, pawn, feet + unreal.Vector(x, y, 0), 2*half-26, height+35)
            require(not hit, f"Blocking geometry entered the standing headroom at {feet}: {hit}")
        tread = unreal.SystemLibrary.line_trace_single(
            world, feet+unreal.Vector(0, 0, STEP_HEIGHT+8), feet-unreal.Vector(0, 0, STEP_HEIGHT+8),
            VISIBILITY, False, [pawn], NO_DEBUG, True)
        if tread and (support := tread.to_tuple()[9]):
            self.passed_treads.update(str(tag) for tag in support.get_editor_property("tags")
                                      if str(tag).startswith("HighcrestTunnelStep."))
        self.samples += 1


def arch_clearance(player, key, position, along_x):
    world, _, pawn = player
    crown, = tagged(world, unreal.StaticMeshActor, f"HighcrestTunnelCrown.{key}")
    bounds, extent, _ = unreal.SystemLibrary.get_component_bounds(crown.static_mesh_component)
    minimum_visible_height = bounds.z - extent.z - position[2]
    require(minimum_visible_height >= CLEAR_HEIGHT - 1,
            f"{key} decorative mesh drops to {minimum_visible_height:.1f} cm")
    center = unreal.Vector(*position)
    half, radius, standing_height = standing_dimensions(pawn)
    step = unreal.Vector(100, 0, 0) if along_x else unreal.Vector(0, 100, 0)
    sweep_center = center + unreal.Vector(0, 0, half+8)
    sweep = unreal.SystemLibrary.capsule_trace_single(
        world, sweep_center-step, sweep_center+step, radius, half, VISIBILITY, False, [pawn], NO_DEBUG, True)
    require(not sweep, f"The actual player capsule cannot fit through {key}: {sweep}")
    hit = head_trace(world, pawn, center, standing_height + 10, CLEAR_HEIGHT + 45)
    require(hit, f"{key} has no blocking lintel")
    hit_data = hit.to_tuple()
    blocking_height = hit_data[5].z - center.z
    require(hit_data[9].actor_has_tag(f"HighcrestTunnelLintel.{key}") and abs(blocking_height - CLEAR_HEIGHT) <= 1,
            f"{key} overhead collision should begin at {CLEAR_HEIGHT} cm, got {hit_data}")
    return {"visual_clearance_cm": round(minimum_visible_height, 1),
            "blocking_clearance_cm": round(blocking_height, 1),
            "standing_height_cm": round(standing_height, 1),
            "clearance_above_character_cm": round(min(minimum_visible_height, blocking_height)-standing_height, 1)}


def feeder_clearance(world):
    feeders = tagged(world, unreal.StaticMeshActor, "HighcrestTunnelFeeder")
    require(len(feeders) == 4, f"Expected four cistern feeders, got {len(feeders)}")
    for feeder in feeders:
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(feeder.static_mesh_component)
        require(center.y - extent.y >= FEEDER_CLEAR_Y, f"{feeder.get_actor_label()} overlaps the traversal lane")
    return len(feeders)


def inspect_entrance(player, entrance, exit_id):
    world, _, pawn = player
    gate, = [actor for actor in actors(world, "ABTravelExit")
             if str(actor.get_editor_property("exit_id")) == exit_id]
    floor = unreal.Vector(*entrance.threshold)
    require((gate.get_actor_location()-floor).length2d() < 1,
            f"{entrance.key} gate is not aligned with the physical threshold")
    bounds = gate.get_editor_property("interaction_bounds").get_scaled_box_extent()
    require(bounds.x == THRESHOLD_DEPTH, f"{entrance.key} trigger extends away from the doorway")
    leaf, = tagged(world, unreal.StaticMeshActor, f"HighcrestTunnelDoorLeaf.{entrance.key}")
    require(str(leaf.static_mesh_component.get_collision_profile_name()) == "NoCollision",
            f"The decorative {entrance.key} door leaf blocks the approach")
    clearance = arch_clearance(player, entrance.key, entrance.threshold, entrance.axis == "x")
    for index in range(STEP_COUNT):
        point = unreal.Vector(*entrance.step(index))
        hit = unreal.SystemLibrary.line_trace_single(
            world, point+unreal.Vector(0, 0, 123), point-unreal.Vector(0, 0, 75),
            VISIBILITY, False, [pawn], NO_DEBUG, True)
        tag = f"HighcrestTunnelStep.{entrance.key}.{index+1}"
        require(hit and hit.to_tuple()[9].actor_has_tag(tag) and abs(hit.to_tuple()[5].z-point.z) <= 1,
                f"{entrance.key} has no blocking tread {index+1} at {point}: {hit}")
        nav = NAV.project_navigation_point(world, point, unreal.Vector(STEP_DEPTH/2, 45, 80))
        require(nav is not None and (nav-point).length2d() <= STEP_DEPTH/2,
                f"Recast missed {entrance.key} tread {index+1}: {nav}")
    return {**clearance, "blocking_treads": STEP_COUNT, "stair_height_cm": STEP_COUNT*STEP_HEIGHT}


def path(world, pawn, target, *, projection_height=36):
    start = NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT)
    goal = NAV.project_navigation_point(world, unreal.Vector(*target), EXTENT)
    require(start is not None and goal is not None and abs(goal.z-target[2]) <= projection_height,
            f"No floor navigation to {target}")
    route = NAV.find_navigation_path(pawn, start, goal)
    require(route and route.is_valid() and not route.is_partial(), f"Invalid path to {target}")
    return goal, route.get_path_length()


def walk_grounded(player, target, clearance=None):
    world, pc, pawn = player
    goal, length = path(world, pawn, target, projection_height=80 if clearance else 36)
    movement = pawn.get_editor_property("character_movement")
    capsule_z = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    started = time.monotonic()
    ground_frames = airborne_frames = 0
    while True:
        at = pawn.get_actor_location()
        require(time.monotonic() - started < 40, f"Could not reach {goal} from {at}")
        require(at.z >= min(target[2], -210) - 40, f"Player fell through the tunnel floor at {at}")
        if movement.is_moving_on_ground():
            ground_frames += 1
            if clearance:
                clearance.sample(world, pawn, at)
            if (at - goal).length2d() <= 65 and abs(at.z - capsule_z - target[2]) <= 39:
                break
        else:
            airborne_frames += 1
        yield
    pc.stop_movement()
    movement.stop_movement_immediately()
    grounded_fraction = ground_frames / (ground_frames + airborne_frames)
    require(grounded_fraction >= .95, f"The tunnel walk to {target} left the ground: {grounded_fraction:.2%}")
    return {"path_cm": round(length, 1), "floor_height_cm": round(at.z-capsule_z, 1),
            "grounded_pct": round(100*grounded_fraction, 1)}


def take(player, entrance, exit_id, destination, doorway, arrival_tag, key, clearance):
    world, pc, pawn = player
    approach = yield from walk_grounded(player, entrance.threshold, clearance)
    gate = pc.find_travel_exit()
    require(gate and str(gate.get_editor_property("exit_id")) == exit_id,
            f"The player reached {entrance.key} without reaching the matching doorway trigger")
    require(unreal.WBLevelTools.send_pie_key(pc, key, True), f"Could not press {key} at {entrance.key}")
    release_at = unreal.GameplayStatics.get_time_seconds(world) + .15
    yield from wait_until(lambda: WORLDS.get_game_world() != world or
                          unreal.GameplayStatics.get_time_seconds(world) >= release_at,
                          45, "The doorway interaction stopped ticking")
    if WORLDS.get_game_world() == world:
        require(unreal.WBLevelTools.send_pie_key(pc, key, False), f"Could not release {key} at {entrance.key}")

    arrived = yield from wait_until(lambda: get_player(destination), 150, f"No world after traversing {exit_id}")
    result = yield from check_arrival(arrived[0], arrived[2], arrival_tag)
    position = arrived[2].get_actor_location()
    yaw = arrived[2].get_actor_rotation().yaw
    require(result["offset_cm"] < 1.0 and (position-unreal.Vector(*doorway.arrival)).length2d() < 1.0,
            f"Arrival {arrival_tag} was away from its matching doorway")
    require(abs(math.remainder(yaw-doorway.yaw, 360)) < 3 and arrived[1].find_travel_exit() is None,
            f"Arrival {arrival_tag} did not face onward clear of the doorway trigger")
    half, _, _ = standing_dimensions(arrived[2])
    require(abs(position.z-half-doorway.threshold[2]) < 5, f"Arrival {arrival_tag} was above its landing")
    return arrived, {"exit_id": exit_id, "doorway_distance_cm": ARRIVAL_DEPTH, "facing_yaw": yaw,
                     "approach": approach, **result}


def image(player, name):
    if RENDERED:
        yield from wait(player[0], .75)
        yield from capture(*player[:2], name + ".png")
        require((OUTPUT / f"{name}.png").exists(), f"No screenshot of {name}")


def eye_height_image(player, key, name):
    if not RENDERED:
        return
    camera, = tagged(player[0], unreal.CameraActor, f"HighcrestTunnelView.{key}")
    player[1].set_view_target_with_blend(camera, 0.0)
    try:
        yield from image(player, name)
    finally:
        player[1].set_view_target_with_blend(player[2], 0.0)


def play():
    player = yield from wait_until(lambda: get_player("L_Highcrest"), 150, "Highcrest did not start")
    require("UEDPIE_" in player[0].get_path_name(), "The service tunnel test requires PIE")
    yield from check_arrival(player[0], player[2], "DefaultArrival")
    clock = actors(player[0], "ABEnvironmentController")[0].get_world_clock()
    transitions = []
    paths = {}
    street_walks = WalkClearance()
    tunnel_walks = WalkClearance()
    street = "L_Highcrest"
    tunnel = "L_HighcrestServiceTunnels"
    arches = {end.name: inspect_entrance(player, end.street, end.street_exit) for end in (MARKET, TERRACE)}
    paths["market_approach"] = yield from walk_grounded(player, MARKET.street.approach)
    paths["market_mid_stair"] = yield from walk_grounded(player, MARKET.street.step(5), street_walks)
    yield from image(player, "HighcrestMarketStreetStairs")
    paths["market_street_descent"] = yield from walk_grounded(player, MARKET.street.arrival, street_walks)
    yield from eye_height_image(player, MARKET.street.key, "HighcrestMarketStreetDoorway")

    player, result = yield from take(player, MARKET.street, MARKET.street_exit, tunnel, MARKET.tunnel,
                                     MARKET.tunnel_tag, "E", street_walks)
    transitions.append(result)
    environment, = actors(player[0], "ABEnvironmentController")
    require(environment.get_world_clock() == clock and environment.get_rain_amount() == 0,
            "The sheltered tunnels did not keep Highcrest's world clock")
    for end in (MARKET, TERRACE):
        arches[end.tunnel.key] = inspect_entrance(player, end.tunnel, end.tunnel_exit)
    for index, position in enumerate(RIBS, 1):
        key = f"Rib{index}"
        arches[key] = arch_clearance(player, key, position, True)
    feeder_count = feeder_clearance(player[0])

    yield from eye_height_image(player, MARKET.tunnel.key, "HighcrestMarketTunnelDoorway")
    player, result = yield from take(player, MARKET.tunnel, MARKET.tunnel_exit, street, MARKET.street,
                                     MARKET.street_tag, "Gamepad_FaceButton_Left", tunnel_walks)
    transitions.append(result)
    paths["market_street_ascent"] = yield from walk_grounded(player, MARKET.street.approach, street_walks)
    player, result = yield from take(player, MARKET.street, MARKET.street_exit, tunnel, MARKET.tunnel,
                                     MARKET.tunnel_tag, "E", street_walks)
    transitions.append(result)
    paths["market_tunnel_descent"] = yield from walk_grounded(player, MARKET.tunnel.approach, tunnel_walks)
    yield from image(player, "HighcrestMarketTunnelStairs")

    for label, target in (("lower_hall", LOWER_HALL), ("center_arch", RIBS[2]), ("west_landing", WEST_LANDING),
                          ("bridge", BRIDGE), ("east_landing", EAST_LANDING), ("terrace_landing", UPPER_LANDING),
                          ("terrace_tunnel_approach", TERRACE.tunnel.approach)):
        paths[label] = yield from walk_grounded(player, target, tunnel_walks)
        if label == "center_arch":
            yield from eye_height_image(player, "Rib3", "HighcrestTunnelRibClearance")
        if label == "bridge":
            camera = camera_framing(player[0], player[2], "Terrace Cistern bridge", (18, 45))
            yield from image(player, "HighcrestTunnelsCistern")
    require(abs(paths["lower_hall"]["floor_height_cm"] + 210) <= 8 and
            abs(paths["terrace_landing"]["floor_height_cm"] - 90) <= 8,
            "The tunnel run did not descend to the cistern and climb to the terrace")
    yield from image(player, "HighcrestTerraceTunnelStairs")
    paths["terrace_tunnel_ascent"] = yield from walk_grounded(player, TERRACE.tunnel.arrival, tunnel_walks)
    yield from eye_height_image(player, TERRACE.tunnel.key, "HighcrestTerraceTunnelDoorway")

    player, result = yield from take(player, TERRACE.tunnel, TERRACE.tunnel_exit, street, TERRACE.street,
                                     TERRACE.street_tag, "Gamepad_FaceButton_Left", tunnel_walks)
    transitions.append(result)
    yield from eye_height_image(player, TERRACE.street.key, "HighcrestTerraceStreetDoorway")
    player, result = yield from take(player, TERRACE.street, TERRACE.street_exit, tunnel, TERRACE.tunnel,
                                     TERRACE.tunnel_tag, "E", street_walks)
    transitions.append(result)
    player, result = yield from take(player, TERRACE.tunnel, TERRACE.tunnel_exit, street, TERRACE.street,
                                     TERRACE.street_tag, "Gamepad_FaceButton_Left", tunnel_walks)
    transitions.append(result)
    paths["terrace_street_ascent"] = yield from walk_grounded(player, TERRACE.street.approach, street_walks)
    arrivals = {str(a.get_editor_property("player_start_tag")) for a in
                unreal.GameplayStatics.get_all_actors_of_class(player[0], unreal.PlayerStart)}
    require({"Waystation.highcrest", "Highcrest.FromCastle", "Highcrest.FromZeppelin"} <= arrivals,
            f"The tunnel route removed a Highcrest arrival: {arrivals}")
    public_exits = {"highcrest.to-overworld", "highcrest.to-faymere", "highcrest.to-crownfall", "highcrest.to-castle",
                    "highcrest.to-zeppelin", "highcrest.coach-to-elderboom"}
    surviving = set()
    for gate in actors(player[0], "ABTravelExit"):
        identifier = str(gate.get_editor_property("exit_id"))
        if identifier in public_exits:
            position = gate.get_actor_location()
            require(path(player[0], player[2], (position.x, position.y, position.z-94))[1] > 0,
                    f"No path from the service return to {identifier}")
            surviving.add(identifier)
    require(surviving == public_exits, f"A Highcrest public exit is missing: {public_exits-surviving}")

    paths["terrace_mid_stair"] = yield from walk_grounded(player, TERRACE.street.step(5), street_walks)
    yield from image(player, "HighcrestTerraceStreetStairs")
    paths["terrace_street_descent"] = yield from walk_grounded(player, TERRACE.street.arrival, street_walks)
    player, result = yield from take(player, TERRACE.street, TERRACE.street_exit, tunnel, TERRACE.tunnel,
                                     TERRACE.tunnel_tag, "E", street_walks)
    transitions.append(result)
    paths["terrace_tunnel_descent"] = yield from walk_grounded(player, TERRACE.tunnel.approach, tunnel_walks)
    for label, target in (("cistern_east_lane", (3790, 460, -210)), ("cistern_north_lane", CISTERN_LANE),
                          ("cistern_west_lane", (2770, 460, -210)), ("lower_hall_return", LOWER_HALL),
                          ("market_landing_return", MARKET.tunnel.approach), ("market_tunnel_ascent", MARKET.tunnel.arrival)):
        paths[label] = yield from walk_grounded(player, target, tunnel_walks)
        if label == "cistern_north_lane":
            yield from eye_height_image(player, "Cistern", "HighcrestCisternLaneClearance")
    player, result = yield from take(player, MARKET.tunnel, MARKET.tunnel_exit, street, MARKET.street,
                                     MARKET.street_tag, "Gamepad_FaceButton_Left", tunnel_walks)
    transitions.append(result)
    require(actors(player[0], "ABEnvironmentController")[0].get_world_clock() == clock,
            "Returning to the lower market replaced the world clock")

    require(street_walks.samples >= 10 and tunnel_walks.samples >= 120, "Too few grounded headroom samples")
    floor_samples = street_walks.passed_treads | tunnel_walks.passed_treads
    used_treads = {end.key: len([name for name in floor_samples if name.startswith(f"HighcrestTunnelStep.{end.key}.")])
                   for end in (MARKET.street, MARKET.tunnel, TERRACE.street, TERRACE.tunnel)}
    require(min(used_treads.values()) >= 7, f"The player did not walk the full staircase at each entrance: {used_treads}")
    report = {"rendered": RENDERED, "travel": transitions, "paths": paths, "framing": camera,
              "clearance": {"arches": arches, "treads_walked": used_treads, "feeders_behind_wall": feeder_count,
                            "standing_height_cm": round(max(street_walks.max_standing_height,
                                                            tunnel_walks.max_standing_height), 1),
                            "street_walk_samples": street_walks.samples, "tunnel_walk_samples": tunnel_walks.samples},
              "preserved_highcrest_exits": sorted(surviving)}
    (OUTPUT / "HighcrestTunnelsPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_HIGHCREST_TUNNELS_PIE_OK {report}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(HIGHCREST), "Highcrest could not be opened")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play()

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
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
