"""Play every imported encounter take and render the rigs in a transient PIE review scene."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, command, get_player, require, wait, wait_until


CHARACTERS = {
    "Cogpilgrim": ("Enemies", ("Idle", "Attack", "Hit", "Defeat", "Special"), 178),
    "RoadTroll": ("Enemies", ("Idle", "Attack", "Hit", "Defeat"), 232),
    "Pell": ("Townsfolk", (), 178),
    "Shopkeeper": ("Townsfolk", (), 166),
    "ForgeGuardian": ("Enemies", ("Idle", "Attack", "Hit", "Defeat"), 231),
}
PREFIX = "/Game/Aetherbound/Characters"
OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve()/"EnemyIntake"
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def spawn(kind, location, rotation=unreal.Rotator()):
    return ACTORS.spawn_actor_from_class(kind, location, rotation)


def asset(family, name, item):
    path = f"{PREFIX}/{family}/{name}/{item}.{item}"
    result = unreal.load_asset(path)
    require(result is not None, f"No imported asset at {path}")
    return result


def stage(characters):
    world = WORLDS.get_editor_world()
    settings = unreal.GameplayStatics.get_actor_of_class(world, unreal.WorldSettings)
    settings.set_editor_property("default_game_mode", unreal.GameModeBase.static_class())
    for pitch, yaw, power in ((-47, -106, 3.4), (-32, 22, 1.05)):
        light = spawn(unreal.DirectionalLight, unreal.Vector(0, 0, 560), unreal.Rotator(pitch=pitch, yaw=yaw))
        lamp = light.get_component_by_class(unreal.DirectionalLightComponent)
        lamp.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        lamp.set_editor_property("intensity", power)
    spawn(unreal.PlayerStart, unreal.Vector(0, -700, 300))
    review_camera = spawn(unreal.CameraActor, unreal.Vector(0, 0, 300))
    review_camera.tags = ["EncounterIntakeCamera"]
    for lane, name in enumerate(characters):
        family, _, height = CHARACTERS[name]
        mesh = asset(family, name, f"SK_{name}")
        bounds = mesh.get_imported_bounds()
        floor = bounds.origin.z-bounds.box_extent.z
        require(abs(bounds.box_extent.z*2-height) < 3 and abs(floor) < 3,
                f"{name} imported at the wrong scale or floor offset")
        stand = spawn(unreal.StaticMeshActor, unreal.Vector(lane*930, 0, 25.5))
        deck = stand.get_component_by_class(unreal.StaticMeshComponent)
        deck.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube.Cube"))
        stand.set_actor_scale3d(unreal.Vector(5.2, 5.2, .5))
        actor = spawn(unreal.SkeletalMeshActor, unreal.Vector(lane*930, 0, 50.5-floor))
        actor.tags = [name]
        skin = actor.get_component_by_class(unreal.SkeletalMeshComponent)
        skin.set_skeletal_mesh_asset(mesh)
        skin.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        skin.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        skin.set_editor_property("visibility_based_anim_tick_option",
                                 unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    return unreal.GameplayStatics.get_current_level_name(world)


def capture(world, controller, name):
    path = OUTPUT/f"{name}.png"
    command(world, controller, f'HighResShot 1280x720 filename="{path.as_posix()}"')
    yield from wait(world, .7)
    yield from wait_until(path.is_file, 10, f"No PIE frame was saved for {name}")


def check_take(world, skin, sequence):
    duration = sequence.get_play_length()
    skin.play_animation(sequence, False)
    skin.set_play_rate(1)
    skin.set_position(0, False)
    yield from wait(world, .12)
    live = skin.get_position()
    require(.045 < live < duration, f"{sequence.get_name()} did not play live in PIE")

    bones = [skin.get_bone_name(index) for index in range(skin.get_num_bones())]
    require(len(bones) >= 18, f"{sequence.get_name()} has too few evaluated bones")
    skin.set_play_rate(0)
    skin.set_position(0, False)
    yield from wait(world, .12)
    start = [skin.get_socket_location(name) for name in bones]
    most = 0
    for fraction in (.22, .4, .56, .72):
        skin.set_position(duration*fraction, False)
        yield from wait(world, .12)
        most = max(most, max((skin.get_socket_location(name)-base).length() for name, base in zip(bones, start)))
    require(most > 1.25, f"{sequence.get_name()} did not deform the rig")
    skin.set_position(duration*.48, False)
    yield from wait(world, .12)
    return {"seconds": round(duration, 3), "live_play_seconds": round(live, 3), "max_bone_travel_cm": round(most, 2)}


def run(level, characters):
    world, controller, pawn = yield from wait_until(lambda: get_player(level), 40, "PIE review world did not open")
    pawn.set_actor_hidden_in_game(True)
    camera, = unreal.GameplayStatics.get_all_actors_with_tag(world, "EncounterIntakeCamera")
    controller.set_view_target_with_blend(camera, 0)
    report = {}
    for name in characters:
        family, roles, height = CHARACTERS[name]
        actor, = unreal.GameplayStatics.get_all_actors_with_tag(world, name)
        skin = actor.get_component_by_class(unreal.SkeletalMeshComponent)
        point = actor.get_actor_location()
        at = point+unreal.Vector(0, 0, height*.52)
        position = at+unreal.Vector(height*1.22, height*2.55, height*.48)
        rotation = unreal.MathLibrary.find_look_at_rotation(position, at)
        camera.set_actor_location_and_rotation(position, rotation, False, False)
        yield from wait(world, .45)
        results = {}
        if not roles:
            yield from capture(world, controller, f"{name}_Rest")
        entry = {"height_cm": height, "clips": results}
        if name in ("Cogpilgrim", "RoadTroll"):
            forward = skin.get_socket_location("ball_l")-skin.get_socket_location("foot_l")
            require(forward.y > 9, f"{name} no longer faces +Y in its bind pose")
            entry["bind_toe_ahead_cm"] = round(forward.y, 2)
        for role in roles:
            sequence = asset(family, name, f"A_{name}_{role}")
            results[role] = yield from check_take(world, skin, sequence)
            if role in ("Idle", "Attack"):
                yield from capture(world, controller, f"{name}_{role}")
        report[name] = entry
    (OUTPUT/"PIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log(f"AB_ENCOUNTER_INTAKE_PIE_OK {len(characters)} rigs and {sum(len(c['clips']) for c in report.values())} live clips")


def main():
    characters = os.environ.get("AB_ENCOUNTER_QA_CHARACTERS", ",".join(CHARACTERS)).split(",")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    operation = run(stage(characters), characters)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()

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
