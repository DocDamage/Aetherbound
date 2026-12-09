"""Verify the local Elderboom arrival in a real PIE world."""
import json
from pathlib import Path
import time
import traceback
import unreal


MAP = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


def require(condition, description):
    if not condition:
        raise AssertionError(description)


def control(world, pc, command):
    unreal.SystemLibrary.execute_console_command(world, command, pc)


def wait_for(world, seconds):
    deadline = unreal.GameplayStatics.get_time_seconds(world) + seconds
    timeout = time.monotonic() + 60.0
    while unreal.GameplayStatics.get_time_seconds(world) < deadline:
        require(time.monotonic() < timeout, "The PIE world stopped ticking")
        yield


def verify_occlusion(world, pc, pawn, camera, move, start, output_dir):
    meshes = {}
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor):
        components = actor.get_components_by_class(unreal.StaticMeshComponent)
        if len(components) == 1:
            component = components[0]
            for kind in ("Wall", "Roof"):
                if component.component_has_tag(f"AB.Occlusion.{kind}"):
                    meshes.setdefault(kind, []).append(component)

    pawn_mesh = pawn.get_editor_property("mesh")
    cases = (
        ("Roof", unreal.Vector(3842, 1242, 381), unreal.Vector(4100, 1110, 170)),
        ("Wall", unreal.Vector(5603, 2887, 200), unreal.Vector(5680, 2710, 170)),
    )
    verified = {}
    require(pawn.set_actor_location(start, False, True), "Could not return to the occlusion baseline")
    yield from wait_for(world, 1.2)
    for kind, landmark, point in cases:
        candidates = meshes.get(kind, [])
        require(candidates, f"No {kind.lower()} meshes are configured for occlusion")
        component = min(candidates, key=lambda candidate:
                        (unreal.SystemLibrary.get_component_bounds(candidate)[0] - landmark).length())
        bounds_center, _, _ = unreal.SystemLibrary.get_component_bounds(component)
        require((bounds_center - landmark).length() < 30, f"Could not identify the {kind.lower()} test mesh")
        require(not pc.is_component_hidden_from_camera(component), f"{kind} unexpectedly hidden at the arrival")
        initial_collision = component.get_collision_enabled()
        initially_hidden = component.get_editor_property("hidden_in_game")

        surface = unreal.WBLevelTools.project_navigation_point(world, point, unreal.Vector(70, 70, 180))
        require(surface is not None, f"The {kind.lower()} test point is off the navmesh")
        require(pawn.set_actor_location(surface + unreal.Vector(0, 0, 95), False, True),
                f"Could not enter the {kind.lower()} test position")
        yield from wait_for(world, 1.2)
        require(move.is_moving_on_ground(), f"The pawn is not grounded near the {kind.lower()}")
        require(pc.is_component_hidden_from_camera(component), f"The foreground {kind.lower()} stayed visible")
        require(not pc.is_component_hidden_from_camera(pawn_mesh), "The camera hid the player mesh")

        view = camera.get_camera_location()
        pawn_position = pawn.get_actor_location()
        hidden_actors = {occluder.get_owner() for group in meshes.values() for occluder in group
                         if pc.is_component_hidden_from_camera(occluder)}
        for height in (28, 68):
            hit = unreal.SystemLibrary.line_trace_single(
                world, view, pawn_position + unreal.Vector(0, 0, height),
                unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [pawn, *hidden_actors],
                unreal.DrawDebugTrace.NONE, True)
            if hit:
                blocker = hit.to_tuple()[9]
                raise AssertionError(f"{kind} cutaway is blocked at height {height} by {blocker.get_name() if blocker else hit}")

        screenshot = output_dir / f"Elderboom{kind}Cutaway.png"
        control(world, pc, f'HighResShot 1280x720 filename="{screenshot.as_posix()}"')
        yield from wait_for(world, 1.0)
        require(pawn.set_actor_location(start, False, True), "Could not return to the arrival")
        yield from wait_for(world, 1.2)
        require(not pc.is_component_hidden_from_camera(component), f"{kind} did not restore at the arrival")
        require(component.get_collision_enabled() == initial_collision
                and component.get_editor_property("hidden_in_game") == initially_hidden,
                f"{kind} collision or world visibility changed")
        verified[kind.lower()] = {"mesh": component.get_editor_property("static_mesh").get_name(),
                                  "head_and_torso_clear": True, "restored": True,
                                  "unchanged_collision": True, "screenshot": screenshot.name}
    return verified


def walk_to(pawn, x, y):
    deadline = time.monotonic() + 12
    goal = unreal.Vector(x, y, 0)
    while time.monotonic() < deadline:
        location = pawn.get_actor_location()
        delta = goal - unreal.Vector(location.x, location.y, 0)
        distance = delta.length()
        if distance <= 18:
            return
        pawn.add_movement_input(delta / distance, 1.0, False)
        yield
    raise AssertionError(f"The loft route stalled walking to ({x}, {y}) from {pawn.get_actor_location()}")


def verify_floor_visibility(world, pc, pawn, camera, move, output_dir):
    zone_type = unreal.load_class(None, "/Script/Aetherbound.ABFloorVisibilityVolume")
    zones = unreal.GameplayStatics.get_all_actors_of_class(world, zone_type)
    require(len(zones) == 1, f"Expected one authored loft volume, found {len(zones)}")
    floors = zones[0].get_editor_property("floors")
    upper_actors = list(floors[0].get_editor_property("geometry"))
    upper_components = [actor.static_mesh_component for actor in upper_actors]
    decks = [actor for actor in upper_actors if "Upper Deck" in actor.get_actor_label()]
    require(len(decks) == 2, "Expected two walkable upper deck tiles")
    initial_collision = [component.get_collision_enabled() for component in upper_components]
    initial_hidden = [component.get_editor_property("hidden_in_game") for component in upper_components]

    require(pawn.set_actor_location(unreal.Vector(3840, 3190, 221), False, True),
            "Could not reach the loft approach")
    yield from wait_for(world, 1.0)
    require(not any(pc.is_component_hidden_from_camera(piece) for piece in upper_components),
            "Upper geometry was hidden outside the loft")

    yield from walk_to(pawn, 3100, 3190)
    yield from wait_for(world, 1.2)
    lower_z = pawn.get_actor_location().z
    require(move.is_moving_on_ground() and 185 < lower_z < 220, f"Invalid ground deck height: {lower_z:.1f} cm")
    require(all(pc.is_component_hidden_from_camera(piece) for piece in upper_components),
            "Upper geometry remained visible from the ground deck")
    require(not pc.is_component_hidden_from_camera(pawn.get_editor_property("mesh")), "The player mesh is hidden")

    view = camera.get_camera_location()
    occluding_deck = False
    non_deck_pieces = [actor for actor in upper_actors if actor not in decks]
    for height in (28, 68):
        point = pawn.get_actor_location() + unreal.Vector(0, 0, height)
        hit = unreal.SystemLibrary.line_trace_single(world, view, point, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                    True, [pawn, *non_deck_pieces], unreal.DrawDebugTrace.NONE, True)
        occluding_deck |= bool(hit and hit.to_tuple()[9] in decks)
        hit = unreal.SystemLibrary.line_trace_single(world, view, point, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                    True, [pawn, *upper_actors], unreal.DrawDebugTrace.NONE, True)
        if hit:
            obstruction = hit.to_tuple()[9].get_actor_label()
            raise AssertionError(f"{obstruction} still obstructed the lower floor view at body height {height}")
    require(occluding_deck, "The upper deck did not cross the head or torso sightline")
    lower_shot = output_dir / "ElderboomLoftLower.png"
    control(world, pc, f'HighResShot 1280x720 filename="{lower_shot.as_posix()}"')
    yield from wait_for(world, 1.0)

    yield from walk_to(pawn, 3660, 3190)
    yield from walk_to(pawn, 3660, 3025)
    yield from walk_to(pawn, 3040, 3025)
    yield from wait_for(world, 1.2)
    upper_z = pawn.get_actor_location().z
    require(move.is_moving_on_ground() and 475 < upper_z < 520, f"The stairs did not reach the upper deck: {upper_z:.1f} cm")
    require(not any(pc.is_component_hidden_from_camera(piece) for piece in upper_components),
            "The upper floor did not restore after climbing the stairs")
    upper_shot = output_dir / "ElderboomLoftUpper.png"
    control(world, pc, f'HighResShot 1280x720 filename="{upper_shot.as_posix()}"')
    yield from wait_for(world, 1.0)

    yield from walk_to(pawn, 3660, 3025)
    yield from wait_for(world, 0.5)
    require(abs(pawn.get_actor_location().z - lower_z) < 20, "The stairs did not return to the ground deck")
    require(all(pc.is_component_hidden_from_camera(piece) for piece in upper_components),
            "The upper floor did not hide again after descending the stairs")

    yield from walk_to(pawn, 3850, 3025)
    yield from wait_for(world, 1.0)
    require(not any(pc.is_component_hidden_from_camera(piece) for piece in upper_components),
            "The upper floor did not restore after leaving the loft")
    require([component.get_collision_enabled() for component in upper_components] == initial_collision
            and [component.get_editor_property("hidden_in_game") for component in upper_components] == initial_hidden,
            "The floor visibility pass changed collision or shared hidden state")

    return {"upper_floor_pieces": len(upper_components), "floor_rise_cm": upper_z - lower_z,
            "clear_head_and_torso_below": True, "restored_on_upper_floor": True,
            "hidden_again_after_descending": True, "restored_after_leaving": True,
            "unchanged_collision": True, "captures": [lower_shot.name, upper_shot.name]}


def play():
    deadline = time.monotonic() + 100.0
    world = None
    while time.monotonic() < deadline:
        world = WORLDS.get_game_world()
        if world and unreal.GameplayStatics.get_player_pawn(world, 0):
            break
        yield
    require(world is not None, "PIE world did not start")
    pc = unreal.GameplayStatics.get_player_controller(world, 0)
    pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
    require(pawn and pawn.get_class().get_name() == "BP_ExplorationMannequin_C", "Unexpected default pawn")
    camera = pc.get_editor_property("player_camera_manager")
    move = pawn.get_editor_property("character_movement")
    yield from wait_for(world, 1.0)

    start = pawn.get_actor_location()
    require(move.is_moving_on_ground(), f"Pawn was not grounded at {start}")
    follow_fov = camera.get_fov_angle()
    require(abs(follow_fov - 30.0) < 0.2, f"Follow camera FOV was {follow_fov}")

    control(world, pc, "Input.+key W")
    yield from wait_for(world, 0.6)
    control(world, pc, "Input.-key W")
    yield from wait_for(world, 0.25)
    keyboard_cm = (pawn.get_actor_location() - start).length()
    require(keyboard_cm > 15.0, f"Keyboard input moved only {keyboard_cm} cm")

    require(pawn.set_actor_location(start, False, True), "Could not reset pawn at the arrival")
    yield from wait_for(world, 0.25)
    control(world, pc, "Input.+key Gamepad_Left2D X=0.8 Y=0.5")
    yield from wait_for(world, 0.6)
    control(world, pc, "Input.-key Gamepad_Left2D")
    yield from wait_for(world, 0.25)
    gamepad_cm = (pawn.get_actor_location() - start).length()
    require(gamepad_cm > 15.0, f"Gamepad axis moved only {gamepad_cm} cm")

    require(pawn.set_actor_location(start, False, True), "Could not reset pawn for the jump")
    yield from wait_for(world, 0.25)
    require(move.is_moving_on_ground(), "The jump started from an ungrounded pawn")
    jump_start = pawn.get_actor_location().z
    previous_dilation = unreal.GameplayStatics.get_global_time_dilation(world)
    jump_cm = 0.0
    was_airborne = False
    deadline = time.monotonic() + 50.0
    # Keep the jump observable when the expanded level stalls a rendered PIE frame.
    unreal.GameplayStatics.set_global_time_dilation(world, 0.25)
    try:
        control(world, pc, "Input.+key SpaceBar")
        while time.monotonic() < deadline:
            jump_cm = max(jump_cm, pawn.get_actor_location().z - jump_start)
            was_airborne |= move.is_falling()
            if was_airborne and move.is_moving_on_ground():
                break
            yield
    finally:
        control(world, pc, "Input.-key SpaceBar")
        unreal.GameplayStatics.set_global_time_dilation(world, previous_dilation)
    require(was_airborne and jump_cm > 15.0 and move.is_moving_on_ground(),
            f"Jump rose {jump_cm:.1f} cm and finished in {move.get_editor_property('movement_mode')}")

    zone_class = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    zones = unreal.GameplayStatics.get_all_actors_of_class(world, zone_class)
    require(len(zones) == 1, f"Expected a crossing camera, found {len(zones)}")
    require(pawn.set_actor_location(zones[0].get_actor_location(), False, True), "Could not enter the camera zone")
    yield from wait_for(world, 0.15)
    blend_fov = camera.get_fov_angle()
    yield from wait_for(world, 0.9)
    fixed_fov = camera.get_fov_angle()
    require(30.1 < blend_fov < 32.9 and abs(fixed_fov - 33.0) < 0.15,
            f"Unexpected fixed-camera blend: {blend_fov}, {fixed_fov}")
    require(pawn.set_actor_location(start, False, True), "Could not exit the camera zone")
    yield from wait_for(world, 1.0)
    returned_fov = camera.get_fov_angle()
    require(abs(returned_fov - 30.0) < 0.15, f"Camera did not return to following: {returned_fov}")

    screenshot = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport" / "Elderboom.png"
    control(world, pc, f'HighResShot 1280x720 filename="{screenshot.as_posix()}"')
    yield from wait_for(world, 2.0)
    starts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
    defaults = [start for start in starts if str(start.get_editor_property("player_start_tag")) == "DefaultArrival"]
    require(len(defaults) == 1 or len(starts) == 1, "Could not identify one default Player Start")
    arrival = (defaults or starts)[0].get_actor_location()
    extent = unreal.Vector(60, 60, 160)
    # Use the editor wrapper to avoid Python invoking a World-owned nav class on its default object.
    nav = unreal.WBLevelTools
    projected_arrival = None
    for _ in range(8):
        projected_arrival = nav.project_navigation_point(world, arrival, extent)
        if projected_arrival is not None:
            break
        yield from wait_for(world, 0.5)
    require(projected_arrival is not None, "Recast could not project the Player Start")
    require((projected_arrival - arrival).length2d() <= 32.0, "The Player Start projects outside the pawn radius")

    crossing = zones[0].get_actor_location()
    goal = nav.project_navigation_point(world, crossing, extent)
    require(goal is not None, "Recast could not project the crossing camera location")
    require((goal - projected_arrival).length2d() >= 250.0, "The crossing is too close to the Player Start")

    path = nav.find_navigation_path(pawn, projected_arrival, goal)
    require(path and path.is_valid() and not path.is_partial(), "Recast did not return a complete route to the crossing")
    points = path.get_editor_property("path_points")
    require(len(points) >= 2 and (points[-1] - goal).length() <= 15.0, "The path does not reach the crossing")
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
    for _ in range(20):
        if (pawn.get_actor_location() - goal).length2d() <= 50.0:
            break
        yield from wait_for(world, 0.25)
    goal_error = (pawn.get_actor_location() - goal).length2d()
    require(goal_error <= 50.0 and move.is_moving_on_ground(),
            f"The pawn did not walk the route to the crossing. Distance remaining: {goal_error:.1f} cm")
    pc.stop_movement()
    occlusion = yield from verify_occlusion(world, pc, pawn, camera, move, start, screenshot.parent)
    floor_visibility = yield from verify_floor_visibility(world, pc, pawn, camera, move, screenshot.parent)

    results = {"keyboard_motion_cm": keyboard_cm, "gamepad_motion_cm": gamepad_cm,
               "jump_height_at_sample_cm": jump_cm, "follow_fov": follow_fov,
               "blend_fov": blend_fov, "fixed_fov": fixed_fov, "returned_fov": returned_fov,
               "player_start_cm": [arrival.x, arrival.y, arrival.z],
               "navigation_projection_cm": [projected_arrival.x, projected_arrival.y, projected_arrival.z],
               "navigation_goal_cm": [goal.x, goal.y, goal.z],
               "navigation_path_points": len(points), "navigation_path_length_cm": path.get_path_length(),
               "navigation_walk_remaining_cm": goal_error, "camera_occlusion": occlusion,
               "floor_visibility": floor_visibility}
    report = screenshot.with_name("ElderboomPIE.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    unreal.log(f"AB_ELDERBOOM_PIE_RESULTS {results}")
    unreal.log("AB_ELDERBOOM_PIE_OK")


def tick(_delta):
    if sequence.gi_running:
        return
    try:
        next(sequence)
        return
    except StopIteration:
        pass
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(handle)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


if not LEVELS.load_level(MAP):
    raise RuntimeError(f"Could not open {MAP}")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
sequence = play()
handle = unreal.register_slate_post_tick_callback(tick)
