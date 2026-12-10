"""Play Cartwheel, Macaco Side and Au To Role on every playable Furious Five member in PIE.

Every take starts the way a player starts it, with a key press sent through the PIE player controller's
input stack. DragonMaster, Galan Monster and God Being use the keyboard (1, 2, 3 and R). Armed Turtle and
Panda use the pad (B, Y, right trigger and right shoulder). For each take the test checks that:

- the key starts the right take, and a second take, a jump or a party change pressed mid-take is refused;
- the capsule follows the take's own travel on every frame and ends where the take ends;
- every planted hand reaches the floor in its plant window, and no skinned point goes through the floor,
  including while the take blends in over the stance and back out;
- the standing feet rest on the floor;
- the member keeps its facing, blends back to its stance and can walk again afterwards.

It also checks that a take can't start in the air and that every member's materials are flagged for skeletal
meshes (a packaged game draws unflagged ones with the default material). Measurements go to Saved/FuriousFive/Playable/PIE.json
and preview frames to Saved/FuriousFive/Playable/Frames. Set AB_FURIOUS_PREVIEWS=none to skip the frames.
"""

import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

import unreal

PROJECT = Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0, str(PROJECT / "Scripts"))
from commission_furious_five_playground import CAPTURE_TAG, MAP, open_playground  # noqa: E402

OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive" / "Playable"
JOBS = PROJECT / "Animation" / "FuriousFive" / "retargets"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
REVIEW = unreal.FuriousFiveReview
PREVIEWS = os.environ.get("AB_FURIOUS_PREVIEWS", "frames")
# A comma-separated list of member slugs to check (all of them when unset).
ONLY = set(filter(None, os.environ.get("AB_FURIOUS_ONLY", "").split(",")))
MEMBERS = [("dragon-master", "DragonMaster"), ("armed-turtle", "ArmedTurtle"), ("galan-monster", "GalanMonster"),
           ("panda", "Panda"), ("god-being", "GodBeing")]
TAKES = [("Cartwheel", unreal.ABAcrobatic.CARTWHEEL, "One", "Gamepad_FaceButton_Right"),
         ("MacacoSide", unreal.ABAcrobatic.MACACO_SIDE, "Two", "Gamepad_FaceButton_Top"),
         ("AuToRole", unreal.ABAcrobatic.AU_TO_ROLE, "Three", "Gamepad_RightTrigger")]
NEXT_MEMBER = ("R", "Gamepad_RightShoulder")
JUMP = ("SpaceBar", "Gamepad_FaceButton_Bottom")
PREVIEW_PHASES = (0.0, 0.2, 0.35, 0.5, 0.65, 0.8, 1.0)
FLOOR_Z = 0.0

# Limits in centimetres.
FLOOR_PENETRATION = -0.6  # no skinned point may go further below the floor than this
PLANT_REACH = 1.5         # each planted hand must come within this of the floor during its window
TRACK_ERROR = 4.0         # how far the capsule may stray from the take's own travel on any frame
STANCE_FLOAT = 1.0        # how far the standing feet may sit above the floor
BLEND_IN = 0.12           # seconds the take takes to blend in over the stance (AABFuriousFiveExplorer::BlendInSeconds)


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def key(name):
    value = unreal.Key()
    value.set_editor_property("key_name", name)
    return value


def until(condition, seconds, message):
    limit = time.monotonic() + seconds
    while not (value := condition()):
        require(time.monotonic() < limit, message)
        yield
    return value


def game_seconds(world):
    return unreal.GameplayStatics.get_time_seconds(world)


def sleeping(world, seconds):
    end = game_seconds(world) + seconds
    yield from until(lambda: game_seconds(world) >= end, 60, "The PIE world stopped ticking")


def tap(player, name):
    require(REVIEW.press_key(player, key(name), True), f"The PIE player did not take the {name} key")
    yield
    yield
    REVIEW.press_key(player, key(name), False)
    yield


def flat(vector):
    return (vector.x, vector.y)


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def configure_capture(world, capture):
    capture.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    capture.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    target = unreal.RenderingLibrary.create_render_target2d(world, 400, 300, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    capture.set_editor_property("texture_target", target)
    post = capture.get_editor_property("post_process_settings")
    post.set_editor_property("override_auto_exposure_min_brightness", True)
    post.set_editor_property("override_auto_exposure_max_brightness", True)
    post.set_editor_property("auto_exposure_min_brightness", 1.0)
    post.set_editor_property("auto_exposure_max_brightness", 1.0)
    capture.set_editor_property("post_process_settings", post)
    return target


def frame_take(shot, capture, pawn, move, length, height):
    """Point the preview camera across the take's whole path, from the side."""
    start = pawn.get_actor_location()
    path = [pawn.get_acrobatic_travel_at(move, length * step / 24) for step in range(25)]
    xs = [start.x + p.x for p in path]
    ys = [start.y + p.y for p in path]
    centre = unreal.Vector((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, FLOOR_Z + height * .5)
    end = path[-1]
    span = math.hypot(end.x, end.y)
    across = (-end.y / span, end.x / span) if span > 1 else (0.0, 1.0)
    reach = max(max(xs) - min(xs), max(ys) - min(ys))
    position = centre + unreal.Vector(across[0] * height * 3, across[1] * height * 3, height * .9)
    shot.set_actor_location_and_rotation(position, unreal.MathLibrary.find_look_at_rotation(position, centre), False, True)
    capture.set_editor_property("ortho_width", max(reach + height * 1.3, height * 1.9))


def capture_frame(world, capture, target, slug, clip, index):
    folder = OUTPUT / "Frames" / slug
    folder.mkdir(parents=True, exist_ok=True)
    capture.capture_scene()
    yield
    filename = f"{clip}-{index}.png"
    unreal.RenderingLibrary.export_render_target(world, target, str(folder), filename)
    require((folder / filename).exists(), f"PIE capture did not write {folder / filename}")


def check_air(world, player, pawn):
    """A take pressed in mid-jump must not start."""
    movement = pawn.get_movement_component()
    yield from tap(player, JUMP[0])
    yield from until(movement.is_falling, 3, "Space did not make the member jump")
    yield from tap(player, TAKES[0][2])
    require(not pawn.is_performing_acrobatic(), "A take started in mid-air")
    yield from until(lambda: movement.is_moving_on_ground(), 5, "The member did not land after the jump")
    yield from sleeping(world, .3)
    return {"take_refused_in_air": True}


def check_walk(world, player, pawn):
    start = flat(pawn.get_actor_location())
    REVIEW.press_key(player, key("W"), True)
    yield from sleeping(world, .5)
    REVIEW.press_key(player, key("W"), False)
    yield from sleeping(world, .4)
    walked = distance(start, flat(pawn.get_actor_location()))
    require(walked > 40, f"The member walked only {walked:.1f} cm after its takes")
    return walked


def run_take(world, player, pawn, skin, slug, clip, move, press, interruptions, windows, preview):
    length = pawn.get_acrobatic_length(move)
    height = pawn.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height() * 2
    start = pawn.get_actor_location()
    start_yaw = pawn.get_actor_rotation().yaw
    completed = pawn.get_completed_acrobatics()
    expected = pawn.get_acrobatic_travel(move)
    stance = REVIEW.measure_pose(skin, FLOOR_Z)
    require(stance.valid, f"{slug} could not be measured in PIE")
    if preview:
        frame_take(*preview[:2], pawn, move, length, height)

    yield from tap(player, press)
    yield from until(pawn.is_performing_acrobatic, 3, f"{slug}: {press} did not start {clip}")
    require(pawn.get_current_acrobatic() == move, f"{slug}: {press} started {pawn.get_current_acrobatic()} instead of {clip}")

    samples, frames, interrupted = [], 0, False
    began = time.monotonic()
    recovery_began = None
    while pawn.is_acrobatic_busy():
        performing = pawn.is_performing_acrobatic()
        if not performing and recovery_began is None:
            recovery_began = game_seconds(world)
        # The blend back to the stance is sampled too; its time runs on past the end of the take.
        seconds = pawn.get_acrobatic_time() if performing else length + game_seconds(world) - recovery_began
        location = pawn.get_actor_location()
        heights = REVIEW.measure_pose(skin, FLOOR_Z)
        planned = pawn.get_acrobatic_travel_at(move, min(seconds, length))
        samples.append({
            "seconds": seconds, "phase": seconds / length, "performing": performing,
            "left_cm": heights.hands_cm.x, "right_cm": heights.hands_cm.y,
            "garment_cm": heights.garment_cm, "mesh_cm": heights.mesh_cm, "lowest_bone": str(heights.lowest_bone),
            "lowest_rest": [heights.lowest_rest.x, heights.lowest_rest.y, heights.lowest_rest.z],
            "track_error_cm": distance((location.x - start.x, location.y - start.y), flat(planned)),
            "left_wrist": flat(skin.get_socket_location(LEFT_WRIST)), "right_wrist": flat(skin.get_socket_location(RIGHT_WRIST)),
        })
        if not performing:
            require(time.monotonic() - began < length * 6 + 20, f"{slug}: {clip} did not blend back to the stance")
            yield
            continue
        if not interrupted and seconds > .4 * length:
            interrupted = True
            for name in interruptions:
                yield from tap(player, name)
            velocity = pawn.get_velocity()
            require(pawn.is_performing_acrobatic() and pawn.get_current_acrobatic() == move,
                    f"{slug}: a mid-take press replaced {clip}")
            require(pawn.get_movement_component().is_moving_on_ground() and abs(velocity.z) < 1,
                    f"{slug}: the member left the ground during {clip}")
            require(str(pawn.get_active_member_name()) == MEMBER_NAMES[slug], f"{slug}: the party changed during {clip}")
            continue
        if preview and frames < len(PREVIEW_PHASES) - 1 and seconds / length >= PREVIEW_PHASES[frames]:
            yield from capture_frame(world, preview[1], preview[2], slug, clip, frames)
            frames += 1
            continue
        require(time.monotonic() - began < length * 6 + 20, f"{slug}: {clip} did not finish")
        yield

    require(recovery_began is not None, f"{slug}: {clip} skipped its blend back to the stance")
    if preview:
        yield from capture_frame(world, preview[1], preview[2], slug, clip, len(PREVIEW_PHASES) - 1)
    end = pawn.get_actor_location()
    travelled = (end.x - start.x, end.y - start.y)
    entry = {
        "key": press, "length_seconds": length, "frames": len(samples),
        "expected_travel_cm": [expected.x, expected.y], "travel_cm": list(travelled),
        "end_error_cm": distance(travelled, flat(expected)),
        "max_track_error_cm": max(s["track_error_cm"] for s in samples),
        "yaw_change_deg": abs((pawn.get_actor_rotation().yaw - start_yaw + 180) % 360 - 180),
        "stance_feet_cm": stance.mesh_cm,
        "hand_minimum_cm": [min(s["left_cm"] for s in samples), min(s["right_cm"] for s in samples)],
        "garment_minimum_cm": min(s["garment_cm"] for s in samples),
        "mesh_minimum_cm": min(s["mesh_cm"] for s in samples),
        "mesh_minimum_at_seconds": min(samples, key=lambda s: s["mesh_cm"])["seconds"],
        # The bone carrying the lowest skinned point then, and where that point sits in the reference pose.
        "mesh_minimum_bone": min(samples, key=lambda s: s["mesh_cm"])["lowest_bone"],
        "mesh_minimum_rest_cm": min(samples, key=lambda s: s["mesh_cm"])["lowest_rest"],
        "blend_in_mesh_minimum_cm": min(s["mesh_cm"] for s in samples if s["performing"] and s["seconds"] <= BLEND_IN),
        "blend_out_mesh_minimum_cm": min(s["mesh_cm"] for s in samples if not s["performing"]),
        "blend_out_frames": sum(not s["performing"] for s in samples),
        "completed": pawn.get_completed_acrobatics() - completed,
        "plants": [],
    }
    failures = []
    for side, field, wrist in (("l", "left_cm", "left_wrist"), ("r", "right_cm", "right_wrist")):
        for low, high in windows[side]:
            inside = [s for s in samples if low <= s["phase"] <= high]
            if not inside:
                failures.append(f"no frame fell in the {side} plant window {low}-{high}")
                continue
            core = [s for s in inside if low + (high - low) * .2 <= s["phase"] <= high - (high - low) * .2] or inside
            drift = max(distance(core[0][wrist], s[wrist]) for s in core)
            reach = min(s[field] for s in inside)
            entry["plants"].append({"hand": side, "window": [low, high], "frames": len(inside),
                                    "closest_cm": reach, "wrist_drift_cm": drift})
            if reach > PLANT_REACH:
                failures.append(f"the {side} hand stayed {reach:.2f} cm above the floor in its plant window {low}-{high}")
    if entry["completed"] != 1:
        failures.append(f"completed {entry['completed']} takes")
    if entry["max_track_error_cm"] > TRACK_ERROR:
        failures.append(f"the capsule strayed {entry['max_track_error_cm']:.2f} cm from the take's travel")
    if entry["end_error_cm"] > TRACK_ERROR:
        failures.append(f"the take ended {entry['end_error_cm']:.2f} cm from where it should")
    if entry["yaw_change_deg"] > 1:
        failures.append(f"the facing changed by {entry['yaw_change_deg']:.2f} degrees")
    if min(entry["hand_minimum_cm"]) < FLOOR_PENETRATION or entry["mesh_minimum_cm"] < FLOOR_PENETRATION \
            or entry["garment_minimum_cm"] < FLOOR_PENETRATION:
        failures.append("the mesh went through the floor")
    if not 0 <= stance.mesh_cm <= STANCE_FLOAT:
        failures.append(f"the standing feet sat {stance.mesh_cm:.2f} cm from the floor")
    return entry, failures


LEFT_WRIST = "mixamorig_LeftHand"
RIGHT_WRIST = "mixamorig_RightHand"
MEMBER_NAMES = {}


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
        capture = shot.get_component_by_class(unreal.SceneCaptureComponent2D)
        preview = (shot, capture, configure_capture(world, capture))
    yield from sleeping(world, .6)
    home = pawn.get_actor_location()
    report = {"world": world.get_path_name(), "map": MAP, "members": {}, "failures": []}
    report["air"] = yield from check_air(world, player, pawn)

    for index, (slug, folder) in enumerate(MEMBERS):
        pad = index % 2
        if pawn.get_active_member() != index:
            yield from tap(player, NEXT_MEMBER[pad])
            yield from until(lambda: pawn.get_active_member() == index, 5, f"{NEXT_MEMBER[pad]} did not bring up {slug}")
        mesh = skin.get_skeletal_mesh_asset().get_path_name()
        require(f"/FuriousFive/{folder}/" in mesh, f"Member {index} shows {mesh}, expected the {folder} rig")
        if ONLY and slug not in ONLY:
            yield from sleeping(world, .6)  # the party ignores a member switch while the last one settles
            continue
        for material in skin.get_materials():
            base = material.get_base_material()
            require(base.get_editor_property("used_with_skeletal_mesh"),
                    f"{base.get_path_name()} lacks the SkeletalMesh usage flag, so a packaged game would draw {slug} "
                    "with the default material")
        if preview:
            REVIEW.finish_compiling()
        MEMBER_NAMES[slug] = str(pawn.get_active_member_name())
        job = json.loads((JOBS / f"{slug}-hand-plants.json").read_text(encoding="utf-8"))
        windows = {clip["name"]: clip["handPlants"] for clip in job["clips"]}
        member = {"name": MEMBER_NAMES[slug], "mesh": mesh, "input": "pad" if pad else "keyboard", "takes": {}}
        report["members"][slug] = member
        for take, (clip, move, keyboard_key, pad_key) in enumerate(TAKES):
            # Start every take from the same spot and facing.
            here = pawn.get_actor_location()
            pawn.set_actor_location(unreal.Vector(home.x, home.y, here.z), False, True)
            pawn.set_actor_rotation(unreal.Rotator(roll=0, pitch=0, yaw=0), True)
            yield from sleeping(world, .35)
            other = TAKES[(take + 1) % len(TAKES)]
            interruptions = [other[3] if pad else other[2], JUMP[pad], NEXT_MEMBER[pad]]
            entry, failures = yield from run_take(world, player, pawn, skin, slug, clip, move,
                                                  pad_key if pad else keyboard_key, interruptions, windows[clip], preview)
            member["takes"][clip] = entry
            if failures:
                report["failures"].append([slug, clip, failures])
            unreal.log(f"FURIOUS_PLAYABLE_RESULT {slug}/{clip} {json.dumps(entry)} {failures}")
            (OUTPUT / "PIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        member["walked_cm_after_takes"] = yield from check_walk(world, player, pawn)
        (OUTPUT / "PIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    require(not report["failures"], f"Furious Five playable checks failed: {report['failures']}")
    unreal.log(f"FURIOUS_PLAYABLE_OK {sum(len(m['takes']) for m in report['members'].values())} takes")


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
