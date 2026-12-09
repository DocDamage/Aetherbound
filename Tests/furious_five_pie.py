"""Run all three Furious Five animation takes on each imported rig in an Aetherbound PIE world."""

import json
import os
from pathlib import Path
import sys
import time
import traceback

import unreal

PROJECT = Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0, str(PROJECT / "Scripts"))
from import_furious_five import CLIPS, CONTENT, RIGS, describe, require

OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive"
SLUGS = os.environ.get("AB_FURIOUS_RIGS", ",".join(RIGS)).split(",")
SAMPLE_RATE = int(os.environ.get("AB_FURIOUS_SAMPLE_RATE", "1600"))
PREVIEWS = os.environ.get("AB_FURIOUS_PREVIEWS", "frames")
PROBE = len(SLUGS) != len(RIGS)
MAP = "/Game/Aetherbound/Local/L_FuriousFiveProbe" if PROBE else f"{CONTENT}/L_FuriousFiveReview"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
REVIEW = unreal.FuriousFiveReview
PHASES = {"Cartwheel": .439, "MacacoSide": .529, "AuToRole": .767}
FPS = 15


def marked_actor(kind, name, position, rotation=None):
    actor = ACTORS.spawn_actor_from_class(kind, position, rotation or unreal.Rotator())
    require(actor is not None, f"Could not spawn {name}")
    actor.set_actor_label(name)
    actor.set_editor_property("tags", [name])
    return actor


def floor_material():
    path = f"{CONTENT}/M_ReviewFloor"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    if PROBE:
        return None
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    material = tools.create_asset("M_ReviewFloor", CONTENT, unreal.Material, unreal.MaterialFactoryNew())
    editing = unreal.MaterialEditingLibrary
    colour = editing.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -240, 10)
    colour.set_editor_property("constant", unreal.LinearColor(.081, .115, .151, 1))
    editing.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    roughness = editing.create_material_expression(material, unreal.MaterialExpressionConstant, -240, 130)
    roughness.set_editor_property("r", .8)
    editing.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    editing.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material)
    return material


def build_or_open_map(catalog):
    if unreal.EditorAssetLibrary.does_asset_exist(MAP):
        require(LEVELS.load_level(MAP), f"Could not open {MAP}")
        return
    require(LEVELS.new_level(MAP, False), f"Could not create {MAP}")
    floor = marked_actor(unreal.StaticMeshActor, "FuriousFiveFloor", unreal.Vector(0, 4500, -10))
    component = floor.get_component_by_class(unreal.StaticMeshComponent)
    require(component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube.Cube")), "Could not set the floor mesh")
    floor.set_actor_scale3d(unreal.Vector(140, 170, .2))
    component.set_collision_profile_name("BlockAll")
    material = floor_material()
    if material:
        component.set_material(0, material)
    for pitch, yaw, intensity, shadows, name in (
        (-55, -34, 4.5, True, "Review key"),
        (-29, 178, 2.2, False, "Review fill"),
    ):
        light = marked_actor(unreal.DirectionalLight, name, unreal.Vector(0, 0, 500),
                             unreal.Rotator(pitch=pitch, yaw=yaw))
        lamp = light.get_component_by_class(unreal.DirectionalLightComponent)
        lamp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        lamp.set_editor_property("intensity", intensity)
        lamp.set_editor_property("cast_shadows", shadows)

    marked_actor(unreal.PlayerStart, "Furious Five player", unreal.Vector(-550, -460, 170),
                 unreal.Rotator(yaw=36))
    capture = marked_actor(unreal.SceneCapture2D, "FuriousFiveCapture", unreal.Vector(-500, -500, 190))
    camera = capture.get_component_by_class(unreal.SceneCaptureComponent2D)
    camera.set_editor_property("capture_every_frame", False)
    camera.set_editor_property("capture_on_movement", False)
    for lane, slug in enumerate(SLUGS):
        info = catalog[slug]
        actor = marked_actor(unreal.SkeletalMeshActor, RIGS[slug], unreal.Vector(0, lane * 2300, 0))
        skin = actor.get_component_by_class(unreal.SkeletalMeshComponent)
        skin.set_skeletal_mesh_asset(unreal.load_asset(info["mesh"]))
        skin.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        bottom = REVIEW.bind_bottom(skin)
        actor.set_actor_location(unreal.Vector(0, lane * 2300, -bottom), False, True)
        sequence = unreal.load_asset(info["clips"]["Cartwheel"]["path"])
        skin.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        skin.play_animation(sequence, True)
    world = WORLDS.get_editor_world()
    settings = unreal.GameplayStatics.get_actor_of_class(world, unreal.WorldSettings)
    if settings:
        settings.set_editor_property("default_game_mode", unreal.GameModeBase.static_class())
    require(LEVELS.save_current_level(), f"Could not save {MAP}")


def until(condition, seconds, message):
    limit = time.monotonic() + seconds
    while not (value := condition()):
        require(time.monotonic() < limit, message)
        yield
    return value


def sleeping(world, seconds):
    end = unreal.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: unreal.GameplayStatics.get_time_seconds(world) >= end, 50,
                     "The PIE world stopped ticking")


def actor_marked(world, kind, name):
    matches = [actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, kind)
               if actor.actor_has_tag(name)]
    require(len(matches) == 1, f"Expected one PIE actor tagged {name}, found {len(matches)}")
    return matches[0]


def check_floor(world, actor):
    p = actor.get_actor_location()
    start = unreal.Vector(p.x + 150, p.y + 170, p.z + 90)
    end = unreal.Vector(start.x, start.y, -50)
    hit = unreal.SystemLibrary.line_trace_single(
        world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False,
        [actor], unreal.DrawDebugTrace.NONE, True,
    )
    require(hit is not None and abs(hit.to_tuple()[5].z) < .01, f"The PIE stage does not have a floor at z=0 for {actor}")


def configure_capture(world, capture):
    capture.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    capture.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    target = unreal.RenderingLibrary.create_render_target2d(world, 360, 360, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    capture.set_editor_property("texture_target", target)
    post = capture.get_editor_property("post_process_settings")
    post.set_editor_property("override_auto_exposure_min_brightness", True)
    post.set_editor_property("override_auto_exposure_max_brightness", True)
    post.set_editor_property("auto_exposure_min_brightness", 1.0)
    post.set_editor_property("auto_exposure_max_brightness", 1.0)
    capture.set_editor_property("post_process_settings", post)
    return target


def actor_height(skin):
    _, extents, _ = unreal.SystemLibrary.get_component_bounds(skin)
    return extents.z * 2


def render(world, actor, skin, clip, duration, slug, height, shot, capture, target):
    folder = OUTPUT / "Frames" / slug
    folder.mkdir(parents=True, exist_ok=True)
    capture.set_editor_property("ortho_width", height * 1.43)
    steps = round(duration * FPS)
    sample_frames = range(steps + 1) if PREVIEWS == "frames" else [round(PHASES[clip] * steps)]
    hips = next((skin.get_bone_name(i) for i in range(skin.get_num_bones())
                 if str(skin.get_bone_name(i)).lower().endswith("hips")), skin.get_bone_name(0))
    for index in sample_frames:
        REVIEW.evaluate_pose(skin, duration * index / steps)
        moving = skin.get_socket_location(hips)
        centre = unreal.Vector(moving.x, moving.y, height * .52)
        y = -.88 if clip == "MacacoSide" else .88
        camera_position = centre + unreal.Vector(height * 2.2, height * y, height * .55)
        rotation = unreal.MathLibrary.find_look_at_rotation(camera_position, centre)
        shot.set_actor_location_and_rotation(camera_position, rotation, False, True)
        yield
        capture.capture_scene()
        yield
        filename = f"{clip}-{index:03}.png"
        unreal.RenderingLibrary.export_render_target(world, target, str(folder), filename)
        require((folder / filename).exists(), f"PIE capture did not write {folder / filename}")


def vec(pair):
    return [pair.x, pair.y]


def run(catalog):
    world = yield from until(WORLDS.get_game_world, 160, "PIE did not start")
    yield from until(lambda: unreal.GameplayStatics.get_player_controller(world, 0), 50,
                     "PIE did not create a player")
    require(world.get_path_name().find("UEDPIE_") >= 0, f"Expected a duplicated PIE world, found {world}")
    shot = actor_marked(world, unreal.SceneCapture2D, "FuriousFiveCapture")
    capture = shot.get_component_by_class(unreal.SceneCaptureComponent2D)
    target = configure_capture(world, capture) if PREVIEWS != "none" else None
    report = {"world": world.get_path_name(), "hand_and_garment_samples_per_second": SAMPLE_RATE,
              "whole_mesh_samples_per_second": min(200, SAMPLE_RATE), "clips": {}, "failures": []}
    for slug in SLUGS:
        actor = actor_marked(world, unreal.SkeletalMeshActor, RIGS[slug])
        skin = actor.get_component_by_class(unreal.SkeletalMeshComponent)
        height = actor_height(skin)
        require(130 < height < 450, f"{slug} imported at an unexpected height, {height} cm")
        check_floor(world, actor)
        stem = PROJECT / "Animation" / "FuriousFive" / "retargets" / f"{slug}-hand-plants.json"
        job = json.loads(stem.read_text(encoding="utf-8"))
        report["clips"][slug] = {}
        for clip in job["clips"]:
            name = clip["name"]
            sequence = unreal.load_asset(catalog[slug]["clips"][name]["path"])
            duration = sequence.get_play_length()
            skin.play_animation(sequence, False)
            skin.set_play_rate(1.0)
            skin.set_position(0.0, False)
            yield from sleeping(world, .16)
            played = skin.get_position()
            require(.04 < played < duration, f"{slug}/{name} did not advance live in PIE, time {played}")
            plants = clip["handPlants"]
            left = [unreal.Vector2D(*span) for span in plants["l"]]
            right = [unreal.Vector2D(*span) for span in plants["r"]]
            result = REVIEW.audit(skin, sequence, left, right, SAMPLE_RATE)
            entry = {
                "length_seconds": duration, "live_playback_seconds": played, "samples": result.samples,
                "hand_plants": result.hand_plant_count, "hand_minimum_cm": vec(result.hand_minimum_cm),
                "plant_maximum_cm": vec(result.plant_maximum_cm), "hand_minimum_seconds": vec(result.hand_minimum_time),
                "plant_maximum_seconds": vec(result.plant_maximum_time),
                "garment_minimum_cm": result.garment_minimum_cm, "garment_minimum_seconds": result.garment_minimum_time,
                "mesh_minimum_cm": result.mesh_minimum_cm, "mesh_minimum_seconds": result.mesh_minimum_time,
                "hips_travel_cm": result.root_travel_cm, "rig_height_cm": height,
            }
            bad = []
            if entry["samples"] != round(duration * SAMPLE_RATE) + 1 or entry["hand_plants"] != len(left) + len(right):
                bad.append("incomplete sampling")
            if entry["hips_travel_cm"] < 15:
                bad.append("skeletal motion missing")
            if min(entry["hand_minimum_cm"]) < -.012:
                bad.append("hand penetrates floor")
            if max(entry["plant_maximum_cm"]) > .72:
                bad.append("hand floats during plant")
            if entry["garment_minimum_cm"] < -.012 or entry["mesh_minimum_cm"] < -.012:
                bad.append("mesh penetrates floor")
            report["clips"][slug][name] = entry
            if bad:
                report["failures"].append([slug, name, bad])
            (OUTPUT / "PIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            unreal.log(f"FURIOUS_PIE_RESULT {slug}/{name} {entry} {bad}")
            if target and not bad:
                yield from render(world, actor, skin, name, duration, slug, height, shot, capture, target)
    require(not report["failures"], f"Furious Five PIE checks failed {report['failures']}")
    unreal.log(f"FURIOUS_PIE_OK {sum(map(len, report['clips'].values()))} takes")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    catalog = {slug: describe(slug, f"{CONTENT}/{RIGS[slug]}") for slug in SLUGS}
    build_or_open_map(catalog)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = run(catalog)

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
