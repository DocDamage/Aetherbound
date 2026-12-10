"""Walk and run every playable Furious Five member in PIE.

Input goes through the PIE player controller's input stack: W to walk, Shift held to run, and for the pad members
(Armed Turtle and Panda) a left-stick click to run until they stop. A light stick push is sent the way the stick
sends it, as scaled movement input. For each member the test checks that:

- walking and running settle at the speeds of the member's own cycles, and a light push walks slower;
- the member faces the way its cycles walk;
- while a ball of the foot is planted it stays put on the ground (no foot slide);
- no skinned point goes through the floor while starting, walking, speeding up to a run, running and stopping;
- the left-stick run lasts until the member stops, and the member then walks again;
- after stopping, the feet rest on the floor in the stance.

Measurements go to Saved/FuriousFive/Locomotion/PIE.json and preview frames to Saved/FuriousFive/Locomotion/Frames.
Set AB_FURIOUS_PREVIEWS=none to skip the frames.
"""

import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal

PROJECT = Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0, str(PROJECT / "Scripts"))
sys.path.insert(0, str(PROJECT / "Tests"))
from commission_furious_five_playground import CAPTURE_TAG, MAP, open_playground  # noqa: E402
from furious_five_playable_pie import (  # noqa: E402
    FLOOR_PENETRATION, FLOOR_Z, MEMBERS, NEXT_MEMBER, REVIEW, STANCE_FLOAT, WORLDS, configure_capture, key, require,
    sleeping, tap, until,
)

OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive" / "Locomotion"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
PREVIEWS = os.environ.get("AB_FURIOUS_PREVIEWS", "frames")
TRACE = os.environ.get("AB_FURIOUS_TRACE") == "1"
RUN_HOLD = "LeftShift"
RUN_TOGGLE = "Gamepad_LeftThumbstick"
BALLS = ("mixamorig_LeftToeBase", "mixamorig_RightToeBase")
LIGHT_PUSH = 0.45
LIGHT_SECONDS = 3.2
SIDESTEP = 600.0  # cm beside the arrival point, across the camera's forward

# Limits.
SPEED_ERROR = 0.03    # steady speed may differ from the cycle's by this fraction
FOOT_SLIDE = 3.0      # cm a planted ball of the foot may drift while it stays down
PLANTED_BAND = 0.75   # cm above its lowest point at which a ball still counts as planted
FACING = 0.998        # cosine between the actor's facing and the direction its cycles walk (3.6 degrees)


def side_view(shot, capture, pawn, height):
    """Keep the preview camera beside the member, looking across its path."""
    centre = pawn.get_actor_location()
    centre = unreal.Vector(centre.x, centre.y, FLOOR_Z + height * .5)
    right = pawn.get_actor_right_vector()
    position = centre + unreal.Vector(right.x * height * 3, right.y * height * 3, height * .45)
    shot.set_actor_location_and_rotation(position, unreal.MathLibrary.find_look_at_rotation(position, centre), False, True)
    capture.set_editor_property("ortho_width", height * 2.6)


def capture(world, preview, slug, name):
    folder = OUTPUT / "Frames" / slug
    folder.mkdir(parents=True, exist_ok=True)
    preview[1].capture_scene()
    yield
    unreal.RenderingLibrary.export_render_target(world, preview[2], str(folder), f"{name}.png")
    require((folder / f"{name}.png").exists(), f"PIE capture did not write {folder / name}.png")


def ground_speed(pawn):
    velocity = pawn.get_velocity()
    return math.hypot(velocity.x, velocity.y)


def gait(world, pawn, skin, seconds, label, push=None, preview=None, slug=None, height=0.0):
    """Sample a stretch of movement: speed, floor, planted balls and facing. push is per-frame movement input."""
    samples = []
    end = unreal.GameplayStatics.get_time_seconds(world) + seconds
    shots = 0
    while unreal.GameplayStatics.get_time_seconds(world) < end:
        if push:
            pawn.add_movement_input(pawn.get_actor_forward_vector(), push)
        heights = REVIEW.measure_pose(skin, FLOOR_Z)
        forward = pawn.get_actor_forward_vector()
        cycle = pawn.get_cycle_forward()
        location, velocity = pawn.get_actor_location(), pawn.get_velocity()
        samples.append({
            "gait": label, "time": unreal.GameplayStatics.get_time_seconds(world),
            "actor": [location.x, location.y, location.z, pawn.get_actor_rotation().yaw],
            "velocity": [velocity.x, velocity.y, velocity.z],
            "mode": str(pawn.get_movement_component().movement_mode), "phase": pawn.get_locomotion_phase(),
            "speed": ground_speed(pawn), "mesh_cm": heights.mesh_cm, "lowest_bone": str(heights.lowest_bone),
            "lowest_rest": [heights.lowest_rest.x, heights.lowest_rest.y, heights.lowest_rest.z],
            "facing": forward.x * cycle.x + forward.y * cycle.y,
            "weight": pawn.get_locomotion_weight(), "run_alpha": pawn.get_run_alpha(),
            "balls": [skin.get_socket_location(ball) for ball in BALLS],
        })
        if preview and shots < 4 and seconds - (end - unreal.GameplayStatics.get_time_seconds(world)) >= seconds * (.4 + .15 * shots):
            side_view(*preview[:2], pawn, height)
            yield from capture(world, preview, slug, f"{label}-{shots}")
            shots += 1
            continue
        yield
    return samples


def slides(samples, grounds):
    """Largest drift of each ball while it stays planted (within PLANTED_BAND of its ground height), over the samples
    given."""
    worst = []
    for index, low in enumerate(grounds):
        track = [s["balls"][index] for s in samples]
        run = []
        for point in track + [None]:
            if point is not None and point.z < low + PLANTED_BAND:
                run.append(point)
                continue
            if len(run) >= 3:
                worst.append(max(math.hypot(p.x - run[0].x, p.y - run[0].y) for p in run))
            run = []
    return worst


def summarise(samples, settle, grounds):
    steady = [s for s in samples if s["time"] >= samples[0]["time"] + settle] or samples
    return {
        "frames": len(samples),
        "steady_speed": sum(s["speed"] for s in steady) / len(steady),
        "mesh_minimum_cm": min(s["mesh_cm"] for s in samples),
        "facing_minimum": min(s["facing"] for s in steady),
        "weight_minimum": min(s["weight"] for s in steady),
        "run_alpha": [min(s["run_alpha"] for s in steady), max(s["run_alpha"] for s in steady)],
        "ball_slides_cm": slides(steady, grounds),
    }


def check_member(world, player, pawn, skin, slug, pad, preview):
    height = pawn.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height() * 2
    walk_speed, run_speed = pawn.get_cycle_speed(False), pawn.get_cycle_speed(True)
    require(pawn.has_locomotion_cycles(), f"{slug} has no walk and run cycles")
    entry = {"walk_cycle_speed": walk_speed, "run_cycle_speed": run_speed}
    failures = []

    # Walk, then hold Shift to run, then let go of everything and stop.
    REVIEW.press_key(player, key("W"), True)
    walk = yield from gait(world, pawn, skin, 2.0, "walk", preview=preview, slug=slug, height=height)
    if pad:
        yield from tap(player, RUN_TOGGLE)
    else:
        REVIEW.press_key(player, key(RUN_HOLD), True)
    yield from until(pawn.is_running, 2, f"{slug}: {'the left-stick click' if pad else 'Shift'} did not start a run")
    run = yield from gait(world, pawn, skin, 2.0, "run", preview=preview, slug=slug, height=height)
    REVIEW.press_key(player, key("W"), False)
    if not pad:
        REVIEW.press_key(player, key(RUN_HOLD), False)
    stop = yield from gait(world, pawn, skin, 1.0, "stop")
    stance = REVIEW.measure_pose(skin, FLOOR_Z)
    # Each ball's ground height is the lowest it reached over a whole walk or run cycle (a foot plants a little higher
    # running). The light push walks too slowly to fit a whole stride in its window, which could otherwise take the
    # bottom of a swing for a plant, so it is measured against the walk's.
    grounds = {name: [min(s["balls"][index].z for s in samples) for index in range(len(BALLS))]
               for name, samples in (("walk", walk), ("run", run))}
    entry["walk"] = summarise(walk, 0.6, grounds["walk"])
    entry["run"] = summarise(run, 0.8, grounds["run"])
    entry["stop"] = {"mesh_minimum_cm": min(s["mesh_cm"] for s in stop), "final_speed": stop[-1]["speed"],
                     "final_weight": stop[-1]["weight"], "stance_feet_cm": stance.mesh_cm}
    entry["run_after_stop"] = pawn.is_running()

    # A light stick push walks slower, still with the cycle.
    light = yield from gait(world, pawn, skin, LIGHT_SECONDS, "light", push=LIGHT_PUSH)
    entry["light"] = summarise(light, 0.6, grounds["walk"])
    yield from gait(world, pawn, skin, 0.8, "settle")

    for name, expected in (("walk", walk_speed), ("run", run_speed)):
        measured = entry[name]["steady_speed"]
        if abs(measured - expected) > expected * SPEED_ERROR:
            failures.append(f"{name} settled at {measured:.0f} cm/s, its cycle walks at {expected:.0f} cm/s")
        if entry[name]["facing_minimum"] < FACING:
            failures.append(f"the member faced away from its {name} cycle (cosine {entry[name]['facing_minimum']:.3f})")
        if entry[name]["weight_minimum"] < 0.99:
            failures.append(f"the {name} cycle never fully replaced the stance")
        if entry[name]["ball_slides_cm"] and max(entry[name]["ball_slides_cm"]) > FOOT_SLIDE:
            failures.append(f"a planted foot slid {max(entry[name]['ball_slides_cm']):.2f} cm while {name[:-1] if name == 'run' else name}ing")
        if not entry[name]["ball_slides_cm"]:
            failures.append(f"no planted foot was found while {name}ing")
    if entry["walk"]["run_alpha"][1] > 0.01 or entry["run"]["run_alpha"][0] < 0.99:
        failures.append(f"walk/run mix was {entry['walk']['run_alpha']} walking and {entry['run']['run_alpha']} running")
    light_speed = entry["light"]["steady_speed"]
    if not 0.2 * walk_speed < light_speed < 0.8 * walk_speed:
        failures.append(f"a light push walked at {light_speed:.0f} cm/s against a {walk_speed:.0f} cm/s walk")
    if entry["light"]["ball_slides_cm"] and max(entry["light"]["ball_slides_cm"]) > FOOT_SLIDE:
        failures.append(f"a planted foot slid {max(entry['light']['ball_slides_cm']):.2f} cm on a light push")
    floor = min(entry["walk"]["mesh_minimum_cm"], entry["run"]["mesh_minimum_cm"], entry["stop"]["mesh_minimum_cm"],
                entry["light"]["mesh_minimum_cm"])
    entry["mesh_minimum_cm"] = floor
    if floor < FLOOR_PENETRATION:
        failures.append(f"the mesh went {floor:.2f} cm through the floor")
    if entry["stop"]["final_speed"] > 1 or entry["stop"]["final_weight"] > 0.02:
        failures.append("the member did not come to rest in the stance")
    if not 0 <= stance.mesh_cm <= STANCE_FLOAT:
        failures.append(f"after stopping the feet sat {stance.mesh_cm:.2f} cm from the floor")
    if pad and entry["run_after_stop"]:
        failures.append("the left-stick run outlasted the stop")
    if TRACE:
        (OUTPUT / f"Trace-{slug}.json").write_text(json.dumps(
            [dict(s, balls=[[b.x, b.y, b.z] for b in s["balls"]]) for s in walk + run + stop + light]), encoding="utf-8")
    return entry, failures


def run():
    world = yield from until(WORLDS.get_game_world, 180, "PIE did not start")
    player = yield from until(lambda: unreal.GameplayStatics.get_player_controller(world, 0), 60,
                              "PIE did not create a player")
    pawn = yield from until(lambda: player.get_controlled_pawn() if isinstance(
        player.get_controlled_pawn(), unreal.ABFuriousFiveExplorer) else None, 60,
        "The PIE player is not the Furious Five party; check the level's GameMode Override")
    require(pawn.get_member_count() == len(MEMBERS), f"Expected {len(MEMBERS)} members, loaded {pawn.get_member_count()}")
    skin = pawn.get_component_by_class(unreal.SkeletalMeshComponent)
    skin.set_forced_lod(1)
    preview = None
    if PREVIEWS != "none":
        shot = next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.SceneCapture2D)
                    if a.actor_has_tag(CAPTURE_TAG))
        component = shot.get_component_by_class(unreal.SceneCaptureComponent2D)
        preview = (shot, component, configure_capture(world, component))
    yield from sleeping(world, .6)
    home = pawn.get_actor_location()
    report = {"world": world.get_path_name(), "map": MAP, "members": {}, "failures": []}

    for index, (slug, folder) in enumerate(MEMBERS):
        pad = index % 2
        if pawn.get_active_member() != index:
            yield from tap(player, NEXT_MEMBER[pad])
            yield from until(lambda: pawn.get_active_member() == index, 5, f"{NEXT_MEMBER[pad]} did not bring up {slug}")
        if preview:
            REVIEW.finish_compiling()
        # W moves along the camera's yaw. Start beside that line through the arrival point, so a long run doesn't
        # meet one of the playground's posts.
        yaw = math.radians(player.player_camera_manager.get_camera_rotation().yaw)
        here = pawn.get_actor_location()
        pawn.set_actor_location(unreal.Vector(home.x - math.sin(yaw) * SIDESTEP, home.y + math.cos(yaw) * SIDESTEP, here.z),
                                False, True)
        pawn.set_actor_rotation(unreal.Rotator(roll=0, pitch=0, yaw=math.degrees(yaw)), True)
        yield from sleeping(world, .5)
        entry, failures = yield from check_member(world, player, pawn, skin, slug, pad, preview)
        entry["input"] = "pad" if pad else "keyboard"
        report["members"][slug] = entry
        if failures:
            report["failures"].append([slug, failures])
        unreal.log(f"FURIOUS_LOCOMOTION_RESULT {slug} {json.dumps(entry)} {failures}")
        (OUTPUT / "PIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    require(not report["failures"], f"Furious Five locomotion checks failed: {report['failures']}")
    unreal.log(f"FURIOUS_LOCOMOTION_OK {len(report['members'])} members")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    open_playground()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = run()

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
