"""Create battle takes on an installed native Unreal skeleton."""

import traceback

import unreal


ZOMBIE_ROOT = "/Game/Zombie_Mutant"
ZOMBIE_FOLDER = "/Game/Aetherbound/Characters/Enemies/ZombieMutant"
SALVAGE_ROOT = "/Game/RSG_UnderWater_Pack/FPS"
SALVAGE_FOLDER = "/Game/Aetherbound/Characters/Enemies/SalvageMech"
ZOMBIE_MOTIONS = {
    "Attack": (36, (
        (0, {}),
        (10, {"spine_02": (-8, -14, 0), "upperarm_r": (32, 27, 8), "lowerarm_r": (33, 8, 0),
              "upperarm_l": (20, -12, -18), "head": (-8, 5, 0)}),
        (19, {"spine_02": (11, 19, 0), "upperarm_r": (64, -16, -18), "lowerarm_r": (8, -10, 0),
              "upperarm_l": (53, 8, 18), "lowerarm_l": (18, 4, 0), "head": (-5, -9, 0)}),
        (24, {"spine_02": (8, 15, 0), "upperarm_r": (38, -24, -21), "upperarm_l": (35, 9, 14)}),
        (36, {}),
    )),
    "Hit": (18, (
        (0, {}), (4, {"spine_02": (-12, -8, 0), "head": (-15, 12, 3), "upperarm_l": (-13, 4, -10),
                      "upperarm_r": (-9, -4, 10)}), (18, {}),
    )),
    "Guard": (23, (
        (0, {}), (9, {"spine_02": (8, 6, 0), "head": (5, -4, 0), "upperarm_l": (56, -15, 21),
                      "lowerarm_l": (30, -12, 13), "upperarm_r": (44, 9, -18), "lowerarm_r": (25, 9, -13)}),
        (23, {"spine_02": (7, 6, 0), "head": (6, -4, 0), "upperarm_l": (55, -15, 21),
              "lowerarm_l": (31, -12, 13), "upperarm_r": (45, 9, -18), "lowerarm_r": (25, 9, -13)}),
    )),
}
SALVAGE_MOTIONS = {
    "Attack": (34, (
        (0, {}), (10, {"Top_M": (0, -11, -10), "ShotgunTop_R": (0, 0, -7)}),
        (19, {"Top_M": (0, 11, 12), "ShotgunTop_R": (0, 6, 15), "ShotgunTop_L": (0, -7, 8)}),
        (34, {}),
    )),
    "Hit": (17, ((0, {}), (5, {"Top_M": (-7, 9, 12)}), (17, {}))),
    "Guard": (26, (
        (0, {}), (12, {"Top_M": (0, 0, -6), "ShotgunTop_R": (0, 23, -14), "ShotgunTop_L": (0, -23, -14)}),
        (26, {"Top_M": (0, 0, -6), "ShotgunTop_R": (0, 23, -14), "ShotgunTop_L": (0, -23, -14)}),
    )),
    "Cast": (53, (
        (0, {}), (19, {"Top_M": (0, 0, 14), "ShotgunTop_R": (0, 10, -15), "ShotgunTop_L": (0, -10, -15)}),
        (33, {"Top_M": (0, 0, -6), "ShotgunTop_R": (0, -9, 8), "ShotgunTop_L": (0, 9, 8)}),
        (40, {"Top_M": (0, 0, 9)}), (53, {}),
    )),
}


def duplicate(asset, package):
    existing = unreal.EditorAssetLibrary.load_asset(package) if unreal.EditorAssetLibrary.does_asset_exist(package) else None
    result = existing or unreal.EditorAssetLibrary.duplicate_asset(asset.get_path_name(), package)
    if not result:
        raise RuntimeError(f"Could not duplicate {asset.get_path_name()} to {package}")
    return result


def rotation_at(bone, frames, frame):
    for (begin, start), (end, finish) in zip(frames, frames[1:]):
        if frame <= end:
            t = (frame - begin) / (end - begin)
            weight = t * t * (3 - 2 * t)
            a = start.get(bone, (0, 0, 0))
            b = finish.get(bone, (0, 0, 0))
            return tuple(x + weight * (y - x) for x, y in zip(a, b))
    raise ValueError(f"Frame {frame} is outside the keyframes for {bone}")


def author_take(mesh, idle, path, frames, keys):
    take = duplicate(idle, path)
    take.set_preview_skeletal_mesh(mesh)
    reference = idle.get_anim_pose_at_frame(0, unreal.AnimPoseEvaluationOptions())
    bones = unreal.AnimPoseExtensions.get_bone_names(reference)
    changed = {bone for _, pose in keys for bone in pose}
    missing = changed.difference(map(str, bones))
    if missing:
        raise RuntimeError(f"Missing rig controls for {path}: {', '.join(sorted(missing))}")
    controller = take.controller
    controller.open_bracket(unreal.Text("Author battle motion"), False)
    try:
        controller.remove_all_bone_tracks(False)
        controller.set_frame_rate(unreal.FrameRate(30, 1), False)
        controller.set_number_of_frames(unreal.FrameNumber(frames), False)
        for bone in bones:
            pose = unreal.AnimPoseExtensions.get_bone_pose(reference, bone, unreal.AnimPoseSpaces.LOCAL)
            world = unreal.AnimPoseExtensions.get_bone_pose(reference, bone, unreal.AnimPoseSpaces.WORLD)
            original = pose.rotation
            axis = world.rotation
            rotations = [original] * (frames + 1)
            if str(bone) in changed:
                for frame in range(frames + 1):
                    pitch, yaw, roll = rotation_at(str(bone), keys, frame)
                    swing = unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll).quaternion()
                    rotations[frame] = (original * axis.inversed() * swing * axis).normalized()
            if not controller.add_bone_curve(bone, False) or not controller.set_bone_track_keys(
                    bone, [pose.translation] * (frames + 1), rotations, [pose.scale3d] * (frames + 1), False):
                raise RuntimeError(f"Could not write {bone} in {path}")
    finally:
        controller.close_bracket(False)
    if abs(take.get_play_length() - frames / 30.0) > 0.04:
        raise RuntimeError(f"Unexpected duration {take.get_play_length():.2f}s for {path}")
    for bone in changed:
        angles = [rotation_at(bone, keys, frame) for frame in range(frames + 1)]
        frame = max(range(frames + 1), key=lambda index: sum(angle * angle for angle in angles[index]))
        posed = take.get_anim_pose_at_frame(frame, unreal.AnimPoseEvaluationOptions())
        start = unreal.AnimPoseExtensions.get_bone_pose(reference, bone, unreal.AnimPoseSpaces.LOCAL).rotation
        end = unreal.AnimPoseExtensions.get_bone_pose(posed, bone, unreal.AnimPoseSpaces.LOCAL).rotation
        if abs(start.x * end.x + start.y * end.y + start.z * end.z + start.w * end.w) > .999999:
            raise RuntimeError(f"{bone} did not pose in {path}")
    if not unreal.EditorAssetLibrary.save_loaded_asset(take, False):
        raise RuntimeError(f"Could not save {path}")
    unreal.log(f"AB_NATIVE_ENEMY_TAKE_OK {take.get_path_name()} {take.get_play_length():.2f}s")


def zombie():
    source_mesh = unreal.load_asset(f"{ZOMBIE_ROOT}/mesh/SKM_Zombie_Mutant")
    idle = unreal.load_asset(f"{ZOMBIE_ROOT}/demo/animations/ThirdPersonIdle")
    run = unreal.load_asset(f"{ZOMBIE_ROOT}/demo/animations/ThirdPersonRun")
    if not all((source_mesh, idle, run)):
        raise RuntimeError("The Zombie Mutant mesh and movement assets are required")
    mesh = duplicate(source_mesh, f"{ZOMBIE_FOLDER}/SK_ZombieMutant")
    skeleton = source_mesh.get_editor_property("skeleton")
    for role, source in (("Idle", idle), ("Run", run)):
        if source.get_editor_property("skeleton") != skeleton:
            raise RuntimeError(f"Zombie {role} is incompatible with its native skeleton")
        take = duplicate(source, f"{ZOMBIE_FOLDER}/A_ZombieMutant_{role}")
        take.set_preview_skeletal_mesh(mesh)
    for role, (frames, keys) in ZOMBIE_MOTIONS.items():
        author_take(mesh, idle, f"{ZOMBIE_FOLDER}/A_ZombieMutant_{role}", frames, keys)
    if not unreal.EditorAssetLibrary.save_directory(ZOMBIE_FOLDER, False, False):
        raise RuntimeError("Could not save Zombie Mutant combat assets")


def salvage_mech():
    mesh = unreal.load_asset(f"{SALVAGE_ROOT}/Models/Mech/SK_FPS_Mech")
    idle = unreal.load_asset(f"{SALVAGE_ROOT}/Animations/Mech/A_FPS_Mech_Idle_01")
    if not mesh or not idle or mesh.get_editor_property("skeleton") != idle.get_editor_property("skeleton"):
        raise RuntimeError("The salvage mech needs its native skeletal mesh and idle")
    for role, (frames, keys) in SALVAGE_MOTIONS.items():
        author_take(mesh, idle, f"{SALVAGE_FOLDER}/A_SalvageMech_{role}", frames, keys)


if __name__ == "__main__":
    try:
        zombie()
        unreal.log("AB_NATIVE_ZOMBIE_MOTIONS_OK")
        salvage_mech()
        unreal.log("AB_NATIVE_SALVAGE_MECH_MOTIONS_OK")
    except Exception:
        unreal.log_error(traceback.format_exc())
    finally:
        unreal.SystemLibrary.quit_editor()
