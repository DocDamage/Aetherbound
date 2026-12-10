"""Check that the Furious Five's hands stay out of their bodies in every take and cycle.

Each clip is sampled on its member's skeleton. Every skinned hand vertex is measured against the member's body
shells (ABFuriousBodyData) before and after FABFuriousHandClearance, the pass the party animation runs on its final
pose. A hand within ten centimetres of the floor is planted, and the pass leaves it where the clip put it, so the
limit is on the hands clear of the floor; planted hands are reported apart. It also checks that the pass moves a hand
smoothly: between two samples the hand may travel only so much further with the pass than the clip moves it. Writes
Saved/FuriousFive/Hands.json.

With AB_FURIOUS_PREVIEWS=1 (run the editor with -Render), it also captures the stance and each clip's deepest
moment from both front corners, without and with the pass, to Saved/FuriousFive/Hands/<slug>/.
"""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

PROJECT = Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0, str(PROJECT / "Scripts"))
from import_furious_five import CLIPS, CONTENT, RIGS, require
from import_furious_five_cycles import CYCLES

OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive"
SLUGS = os.environ.get("AB_FURIOUS_RIGS", ",".join(RIGS)).split(",")
SAMPLE_RATE = int(os.environ.get("AB_FURIOUS_SAMPLE_RATE", "120"))
# How far a hand clear of the floor may still be inside the body after the pass, in centimetres.
LIMIT = float(os.environ.get("AB_FURIOUS_HAND_LIMIT", "1.0"))
# How much further, in centimetres, the pass may move a hand between two samples than the clip does. Hands meeting
# the chest in the Macaco takes come to about 5.5 at 120 samples a second.
POP_LIMIT = float(os.environ.get("AB_FURIOUS_POP_LIMIT", "6.0"))
PREVIEWS = os.environ.get("AB_FURIOUS_PREVIEWS", "0") == "1"
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


def clips_of(slug):
    folder = f"{CONTENT}/{RIGS[slug]}"
    clips = {name: f"{folder}/{slug}-hand-plants{name}" for name in CLIPS}
    clips.update({name: f"{folder}/{slug}-locomotion{name}" for name in CYCLES})
    return unreal.load_asset(f"{folder}/{slug}-hand-plants"), clips


def audit():
    report = {}
    failures = []
    for slug in SLUGS:
        mesh, clips = clips_of(slug)
        require(isinstance(mesh, unreal.SkeletalMesh), f"{slug}: no mesh in {CONTENT}/{RIGS[slug]}")
        report[slug] = {}
        for name, path in clips.items():
            result = unreal.ABFuriousBodyData.audit(mesh, unreal.load_asset(path), SAMPLE_RATE)
            require(result.samples > 0, f"{slug} {name}: no body data on the skeleton; run Scripts/build_furious_five_bodies.py")
            entry = report[slug][name] = {
                "samples": result.samples,
                "deepestBeforeCm": round(result.deepest_before_cm, 2),
                "deepestBeforeTime": round(result.deepest_before_time, 3),
                "deepestBeforeBone": str(result.deepest_before_bone),
                "clippingBefore": result.clipping_before,
                "deepestAfterCm": round(result.deepest_after_cm, 2),
                "deepestAfterTime": round(result.deepest_after_time, 3),
                "deepestAfterBone": str(result.deepest_after_bone),
                "clippingAfter": result.clipping_after,
                "deepestPlantedCm": round(result.deepest_planted_cm, 2),
                "plantedClipping": result.planted_clipping,
                "largestMoveCm": round(result.largest_move_cm, 2),
                "largestPopCm": round(result.largest_pop_cm, 2),
                "largestPopTime": round(result.largest_pop_time, 3),
                "passMicroseconds": round(result.pass_microseconds, 1),
            }
            unreal.log(f"FURIOUS_HANDS {slug} {name} {entry}")
            if result.deepest_after_cm > LIMIT:
                failures.append(f"{slug} {name}: a hand is {result.deepest_after_cm:.2f} cm inside the body at "
                                f"{result.deepest_after_time:.3f} s")
            if result.largest_pop_cm > POP_LIMIT:
                failures.append(f"{slug} {name}: the pass pops a hand {result.largest_pop_cm:.2f} cm at "
                                f"{result.largest_pop_time:.3f} s")
    (OUTPUT / "Hands.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report, failures


def spawn(kind, position, rotation=None):
    actor = ACTORS.spawn_actor_from_class(kind, position, rotation or unreal.Rotator())
    require(actor is not None, f"Could not spawn {kind}")
    return actor


def previews(report):
    world = WORLDS.get_editor_world()
    for pitch, yaw, intensity in ((-50, -34, 4.5), (-25, 178, 2.0)):
        light = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(pitch=pitch, yaw=yaw))
        lamp = light.get_component_by_class(unreal.DirectionalLightComponent)
        lamp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        lamp.set_editor_property("intensity", intensity)
    spawn(unreal.SkyLight, unreal.Vector(0, 0, 300)).get_component_by_class(unreal.SkyLightComponent) \
        .set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    shot = spawn(unreal.SceneCapture2D, unreal.Vector(0, 0, 0))
    capture = shot.get_component_by_class(unreal.SceneCaptureComponent2D)
    capture.set_editor_property("capture_every_frame", False)
    capture.set_editor_property("capture_on_movement", False)
    capture.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    capture.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    target = unreal.RenderingLibrary.create_render_target2d(world, 420, 420, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    capture.set_editor_property("texture_target", target)
    post = capture.get_editor_property("post_process_settings")
    post.set_editor_property("override_auto_exposure_min_brightness", True)
    post.set_editor_property("override_auto_exposure_max_brightness", True)
    post.set_editor_property("auto_exposure_min_brightness", 1.0)
    post.set_editor_property("auto_exposure_max_brightness", 1.0)
    capture.set_editor_property("post_process_settings", post)

    for slug in SLUGS:
        mesh, clips = clips_of(slug)
        folder = OUTPUT / "Hands" / slug
        folder.mkdir(parents=True, exist_ok=True)
        actor = spawn(unreal.Actor, unreal.Vector(0, 0, 0))
        require(unreal.ABFuriousBodyData.show_pose(actor, mesh, unreal.load_asset(clips["Walk"]), 0.0, False),
                f"{slug}: could not pose the mesh")
        _, rest = actor.get_actor_bounds(False)
        height = rest.z * 2
        skin = actor.get_component_by_class(unreal.PoseableMeshComponent)
        # Let the mesh's textures stream in before the first capture.
        shot.set_actor_location_and_rotation(unreal.Vector(0, height * 3, height * .5),
                                             unreal.Rotator(yaw=-90), False, True)
        for _ in range(60):
            capture.capture_scene()
            yield
        bones = [str(skin.get_bone_name(i)) for i in range(skin.get_num_bones())]
        hips, left, right = (next(b for b in bones if b.endswith(s)) for s in ("_Hips", "_LeftHand", "_RightHand"))
        moments = [("Stance", clips["Cartwheel"], 0.0)]
        moments += [(name, path, report[slug][name]["deepestBeforeTime"]) for name, path in clips.items()]
        for name, path, seconds in moments:
            animation = unreal.load_asset(path)
            for cleared in (False, True):
                require(unreal.ABFuriousBodyData.show_pose(actor, mesh, animation, seconds, cleared),
                        f"{slug}: could not pose {name}")
                yield
                # Frame the hands and hips, where the clipping is.
                points = [skin.get_socket_location(bone) for bone in (hips, left, right)]
                origin = unreal.Vector(sum(p.x for p in points) / 3, sum(p.y for p in points) / 3, sum(p.z for p in points) / 3)
                capture.set_editor_property("ortho_width", height * .8)
                for side, x in (("left", 1), ("right", -1)):
                    camera = origin + unreal.Vector(height * 1.6 * x, height * 2.4, height * .35)
                    shot.set_actor_location_and_rotation(
                        camera, unreal.MathLibrary.find_look_at_rotation(camera, origin), False, True)
                    yield
                    capture.capture_scene()
                    yield
                    filename = f"{name}-{side}-{'after' if cleared else 'before'}.png"
                    unreal.RenderingLibrary.export_render_target(world, target, str(folder), filename)
                    require((folder / filename).exists(), f"The capture did not write {folder / filename}")
        ACTORS.destroy_actor(actor)
        unreal.log(f"FURIOUS_HANDS_PREVIEWS {slug} {folder}")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report, failures = audit()
    if not PREVIEWS:
        require(not failures, "; ".join(failures))
        unreal.log("FURIOUS_HANDS_OK")
        return

    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    operation = previews(report)

    def tick(_):
        try:
            next(operation)
            return
        except StopIteration:
            if failures:
                unreal.log_error("; ".join(failures))
            else:
                unreal.log("FURIOUS_HANDS_OK")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    quit_now = True
    try:
        main()
        quit_now = not PREVIEWS
    finally:
        if quit_now and os.environ.get("AB_FURIOUS_QUIT", "1") == "1":
            unreal.SystemLibrary.quit_editor()
