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
    control(world, pc, "Input.+key SpaceBar")
    yield from wait_for(world, 0.19)
    jump_cm = pawn.get_actor_location().z - start.z
    control(world, pc, "Input.-key SpaceBar")
    yield from wait_for(world, 0.9)
    require(jump_cm > 15.0 and move.is_moving_on_ground(), f"Jump rose {jump_cm} cm and did not finish grounded")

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
    navigation = None
    for _ in range(8):
        navigation = unreal.NavigationSystemV1.project_point_to_navigation(
            world, start, None, None, unreal.Vector(250, 250, 400))
        if navigation is not None:
            break
        yield from wait_for(world, 0.5)
    results = {"keyboard_motion_cm": keyboard_cm, "gamepad_motion_cm": gamepad_cm,
               "jump_height_at_sample_cm": jump_cm, "follow_fov": follow_fov,
               "blend_fov": blend_fov, "fixed_fov": fixed_fov, "returned_fov": returned_fov,
               "navigation_projection": str(navigation)}
    report = screenshot.with_name("ElderboomPIE.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    unreal.log(f"AB_ELDERBOOM_PIE_RESULTS {results}")
    require(navigation is not None, "Navigation could not project the arrival point")
    unreal.log("AB_ELDERBOOM_PIE_OK")


def tick(_delta):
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
