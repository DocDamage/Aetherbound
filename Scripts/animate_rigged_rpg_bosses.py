"""Author in-place combat moves for the RPG bosses supplied with a pose-only rig.

Run with Blender 5.3 in background mode. Arguments after -- are the owned
RPG_Bosses_Vol2_29_GLB.zip, an output directory, and optional character IDs.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

import bpy
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_encounter_intake import normalize_centimeter_skin, read_glb, write_glb


MODELS = {
    "AxeGiant": "Axe_Giant", "BeardedGiant": "Bearded_Giant", "CyclopsGiant": "Cyclops_Giant",
    "DesertDevil": "Desert_Devil", "DesertGhoul": "Desert_Ghoul", "FrostGiant": "Frost_Giant",
    "LeatherGiant": "Leather_Giant", "HornedGiant": "Minotaur", "TrollGiant": "Troll_Giant",
    "TwoHeadedGiant": "Two_Headed_Giant",
}
FPS = 30


def moves(character):
    if character == "AxeGiant":
        windup = {"Spine01": (-4, -4, -14), "RightArm": (-109, 8, -18), "RightForeArm": (12, 4, 0),
                  "LeftForeArm": (-23, 8, 0), "Head": (3, 0, 13)}
        strike = {"Spine01": (12, 4, 23), "RightArm": (-51, -10, 20), "RightForeArm": (22, 0, 8),
                  "LeftArm": (8, -6, -14), "Head": (-5, 0, -15)}
    elif character in ("DesertDevil", "DesertGhoul"):
        windup = {"Spine01": (-3, -3, -15), "RightArm": (15, -10, -6), "RightForeArm": (-32, 0, -7),
                  "LeftArm": (-9, 3, 6), "Head": (-4, 0, 11)}
        strike = {"Spine01": (7, 2, 15), "RightArm": (-47, -6, 5), "RightForeArm": (-14, 0, 6),
                  "LeftArm": (9, -6, -6), "Head": (-3, 0, -9)}
    else:
        windup = {"Spine01": (-5, -4, -23), "RightArm": (24, -14, -9), "RightForeArm": (-49, 0, -8),
                  "LeftArm": (-12, 4, 8), "Head": (-5, 0, 18)}
        strike = {"Spine01": (10, 3, 21), "RightArm": (-72, -9, 7), "RightForeArm": (-21, 0, 8),
                  "LeftArm": (13, -8, -9), "Head": (-4, 0, -13)}
    brace = {"Spine01": (5, 0, 0), "Head": (9, 0, 0), "LeftArm": (-18, 5, -14),
             "LeftForeArm": (-26, 4, -8), "RightArm": (-16, -5, 14), "RightForeArm": (-22, -4, 8)}
    channel = {"Spine01": (-6, 0, 0), "Head": (-7, 0, 0), "LeftArm": (-30, -8, -9),
               "LeftForeArm": (-22, 0, -8), "RightArm": (-28, 8, 9), "RightForeArm": (-21, 0, 8)}
    return {
        "Idle": [(1, {}), (22, {"Spine01": (-2, 0, 1), "Head": (1, 0, -2)}),
                 (43, {"Spine01": (1, 0, -1), "Head": (-1, 0, 2)}), (64, {})],
        "Attack": [(1, {}), (15, windup), (25, strike), (30, strike), (44, {})],
        "Hit": [(1, {}), (7, {"Spine01": (-17, 0, -7), "Head": (-8, 0, -8),
                              "LeftArm": (12, 7, -8), "RightArm": (7, -5, 9)}), (27, {})],
        "Guard": [(1, {}), (12, brace), (37, brace)],
        "Cast": [(1, {}), (16, channel), (34, {**channel, "LeftArm": (-46, -12, -13),
                                                 "RightArm": (-44, 12, 13)}), (52, {})],
    }


def import_actor(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    scene = bpy.context.scene
    armatures = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    if len(armatures) != 1:
        raise ValueError(f"Expected one armature in {path.name}")
    rig, = armatures
    meshes = [obj for obj in scene.objects if obj.type == "MESH" and obj.find_armature() == rig]
    if not meshes:
        raise ValueError(f"No skinned meshes in {path.name}")
    scene.render.fps = FPS
    scene.frame_set(1)
    neutral = {bone.name: bone.matrix_basis.decompose() for bone in rig.pose.bones}
    rig.animation_data_clear()
    rig.animation_data_create()
    return scene, rig, meshes, neutral


def make_action(rig, name, keys, neutral):
    bases = {bone.name: (rig.matrix_world @ bone.bone.matrix_local).to_quaternion() for bone in rig.pose.bones}
    take = bpy.data.actions.new(name)
    take.use_fake_user = True
    rig.animation_data.action = take
    for frame, poses in keys:
        if not set(poses) <= neutral.keys():
            raise ValueError(f"Missing source joints for {name}: {set(poses) - neutral.keys()}")
        for bone in rig.pose.bones:
            base = bases[bone.name]
            bone.rotation_mode = "QUATERNION"
            offset = Euler(tuple(map(math.radians, poses.get(bone.name, (0.0, 0.0, 0.0))))).to_quaternion()
            bone.location, rotation, bone.scale = neutral[bone.name]
            bone.rotation_quaternion = base.inverted() @ offset @ base @ rotation
            for path in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=path, frame=frame, group=bone.name)
    return take


def points(scene, rig, meshes, action, frame):
    rig.animation_data.action = action
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = [mesh.evaluated_get(graph) for mesh in meshes]
    return [mesh.matrix_world @ vertex.co for mesh in evaluated for vertex in mesh.data.vertices]


def verify(scene, rig, meshes, actions):
    rest = points(scene, rig, meshes, actions["Idle"], 1)
    floor = min(point.z for point in rest)
    height = max(point.z for point in rest) - floor
    if not math.isfinite(height) or height <= 0:
        raise ValueError("The source rig has invalid dimensions")
    result = {"height_cm": round(height * 100, 1), "floor_cm": round(floor * 100, 1), "deformation_cm": {}}
    for role, frame in (("Attack", 25), ("Hit", 7), ("Guard", 20), ("Cast", 34)):
        pose = points(scene, rig, meshes, actions[role], frame)
        moved = max((posed - original).length for original, posed in zip(rest, pose))
        if not height * .045 < moved < height * 1.2 or min(point.z for point in pose) < floor - height * .03:
            raise ValueError(f"{role} moved {moved:.3f}m on a {height:.3f}m rig or pierced the floor")
        result["deformation_cm"][role] = round(moved * 100, 1)
    return result


def author(source, output, character, member):
    raw = source.read(member)
    intake = output / "Sources"
    intake.mkdir(exist_ok=True)
    source_path = intake / f"{character}.glb"
    source_path.write_bytes(raw)
    scene, rig, meshes, neutral = import_actor(source_path)
    tracks = moves(character)
    actions = {role: make_action(rig, f"A_{character}_{role}", keys, neutral) for role, keys in tracks.items()}
    measurements = verify(scene, rig, meshes, actions)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for mesh in meshes:
        mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    rig.animation_data.action = None
    for item in actions.values():
        layer = rig.animation_data.nla_tracks.new()
        layer.name = item.name
        layer.strips.new(item.name, 1, item)
    exported = intake / f"{character}.partial.glb"
    result = bpy.ops.export_scene.gltf(filepath=str(exported), export_format="GLB",
                                       use_selection=True, export_animation_mode="NLA_TRACKS",
                                       export_frame_range=False, export_anim_slide_to_zero=True,
                                       export_all_influences=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Could not export {character}: {result}")
    data, binary = read_glb(exported.read_bytes())
    portable = bytearray(binary)
    normalize_centimeter_skin(data, portable, inverse_translation_in_centimeters=True)
    write_glb(output / f"{character}.glb", data, portable)
    exported.unlink()
    clips = {role: {"source": "Aetherbound keyframes", "seconds": (keys[-1][0] - 1) / FPS}
             for role, keys in tracks.items()}
    return {"member": member, "sha256": hashlib.sha256(raw).hexdigest(), "clips": clips,
            "joints": len(neutral), "regional": True, "qa": measurements}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("characters", nargs="*", choices=tuple(MODELS))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "IntakeSources.json"
    catalog = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    with ZipFile(args.archive) as source:
        for character in args.characters or MODELS:
            record = author(source, args.output, character, f"models_glb/{MODELS[character]}_Rigged.glb")
            catalog[character] = {"archive": args.archive.name, **record}
            manifest.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
            print(f"AB_RPG_BOSS_ANIMATIONS_OK {character} {record['qa']}", flush=True)


if __name__ == "__main__":
    main()
