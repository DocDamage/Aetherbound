"""Rig the owned Molten Forge Guardian mesh and author in-place battle takes.

Run in Blender 4.5 in background mode with the extracted source GLB and an
output directory after `--`. The original mesh and materials stay intact.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Vector


CHARACTER = "ForgeGuardian"
FPS = 30
DISPLAY_HEIGHT = 2.31
TORSO = {
    "Root": ((0, 0, 0), (0, 0, .38), None),
    "Pelvis": ((0, .12, 2.52), (0, .10, 2.87), "Root"),
    "Chest": ((0, .10, 2.87), (0, .09, 3.96), "Pelvis"),
    "Head": ((0, -.03, 3.97), (0, -.13, 4.64), "Chest"),
}
SIDE = {
    "Shoulder": ((.38, .08, 3.92), (.88, .10, 3.81), "Chest"),
    "UpperArm": ((.88, .10, 3.81), (1.28, .10, 3.02), "Shoulder"),
    "Forearm": ((1.28, .10, 3.02), (1.49, .01, 2.38), "UpperArm"),
    "Hand": ((1.49, .01, 2.38), (1.55, -.03, 1.95), "Forearm"),
    "Thigh": ((.34, .10, 2.47), (.57, -.12, 1.52), "Pelvis"),
    "Shin": ((.57, -.12, 1.52), (.91, .21, .32), "Thigh"),
    "Foot": ((.91, .21, .32), (.95, -.32, .08), "Shin"),
}

# Rotations are in degrees around the rig's rest-world axes. The root and legs
# remain planted, leaving the shoulders and elbows free to carry each gesture.
IDLE_A = {"Chest": (1.7, 0, 1.7), "Head": (-1, 0, -2), "UpperArm.L": (1, -2, -1), "UpperArm.R": (-1, 2, 1)}
IDLE_B = {"Chest": (-1.8, 0, -1.9), "Head": (2, 0, 2), "UpperArm.L": (-1, 2, 1), "UpperArm.R": (1, -2, -1)}
TAKES = {
    "Idle": [(1, {}), (16, IDLE_A), (36, IDLE_B), (59, {})],
    "Attack": [(1, {}),
               (12, {"Chest": (-8, -2, 11), "Head": (3, 0, -6), "Shoulder.L": (6, 0, 4),
                     "UpperArm.L": (21, 0, 10), "Forearm.L": (-42, 0, 9),
                     "UpperArm.R": (-9, 0, -4), "Forearm.R": (-9, 0, -5)}),
               (22, {"Chest": (12, 5, -12), "Head": (-6, 0, 6), "Shoulder.L": (-8, 0, -6),
                     "UpperArm.L": (-56, 0, -15), "Forearm.L": (-8, 0, -2), "Hand.L": (9, 0, 0),
                     "UpperArm.R": (17, 0, -5)}),
               (29, {"Chest": (9, 4, -7), "Head": (-3, 0, 5), "UpperArm.L": (-32, 0, -11),
                     "Forearm.L": (-15, 0, -4), "UpperArm.R": (9, 0, -4)}),
               (45, {})],
    "Hit": [(1, {}), (6, {"Chest": (-16, 4, -7), "Head": (-13, 3, -7), "UpperArm.L": (10, 0, 9),
                         "UpperArm.R": (9, 0, -9), "Forearm.L": (-11, 0, 7), "Forearm.R": (-10, 0, -7)}),
            (13, {"Chest": (6, -3, 4), "Head": (4, 0, 4)}), (29, {})],
    "Defeat": [(1, {}), (12, {"Chest": (-11, 0, 5), "Head": (-13, 0, -8)}),
               (35, {"Chest": (32, -4, 6), "Head": (16, 7, 5), "UpperArm.L": (-7, 9, -6),
                     "UpperArm.R": (-8, -8, 6), "Forearm.L": (6, 6, -5), "Forearm.R": (4, -7, 6)}),
               (48, {"Chest": (31, -4, 6), "Head": (15, 7, 5), "UpperArm.L": (-7, 9, -6),
                     "UpperArm.R": (-8, -8, 6), "Forearm.L": (6, 6, -5), "Forearm.R": (4, -7, 6)})],
}


def mirrored_bones():
    bones = dict(TORSO)
    for side, sign in (("L", 1), ("R", -1)):
        for name, (head, tail, parent) in SIDE.items():
            parent_name = f"{parent}.{side}" if parent in SIDE else parent
            bones[f"{name}.{side}"] = ((sign*head[0], head[1], head[2]), (sign*tail[0], tail[1], tail[2]), parent_name)
    return bones


BONES = mirrored_bones()
SEGMENTS = {name: (Vector(head), Vector(tail)) for name, (head, tail, _) in BONES.items()}


def smooth_range(value, start, end):
    fraction = max(0, min(1, (value-start)/(end-start)))
    return fraction*fraction*(3-2*fraction)


def proximity(point, segments):
    weighted = {}
    for name in segments:
        a, b = SEGMENTS[name]
        span = b-a
        t = max(0, min(1, (point-a).dot(span)/span.length_squared))
        distance = (point-a-span*t).length
        weighted[name] = 1/(distance+.11)**3.5
    total = sum(weighted.values())
    return {name: weight/total for name, weight in weighted.items()}


def vertex_weights(point):
    x, _, z = point
    side = "L" if x >= 0 else "R"
    lateral = abs(x)
    arm_edge = .96-.37*smooth_range(z, 2.26, 3.70)
    arm = (smooth_range(lateral, arm_edge-.06, arm_edge+.13)
           *smooth_range(z, 1.10, 1.40)*(1-smooth_range(z, 3.98, 4.25)))
    leg = (1-smooth_range(z, 2.27, 2.67))*(1-arm)
    torso = 1-arm-leg
    bodies = ((arm, [f"{name}.{side}" for name in ("Shoulder", "UpperArm", "Forearm", "Hand")]),
              (leg, [f"{name}.{side}" for name in ("Thigh", "Shin", "Foot")]),
              (torso, ("Pelvis", "Chest", "Head")))
    weights = {}
    for blend, labels in bodies:
        if blend > .001:
            for name, weight in proximity(point, labels).items():
                weights[name] = blend*weight
    strong = sorted(weights.items(), key=lambda entry: entry[1], reverse=True)[:4]
    total = sum(weight for _, weight in strong)
    return [(name, weight/total) for name, weight in strong]


def import_mesh(source):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one Forge Guardian mesh, found {[obj.name for obj in meshes]}")
    mesh, = meshes
    world_matrix = mesh.matrix_world.copy()
    mesh.parent = None
    mesh.matrix_world = Matrix.Identity(4)
    mesh.data.transform(world_matrix)
    active_vertices = {index for poly in mesh.data.polygons for index in poly.vertices}
    bottom = min(mesh.data.vertices[index].co.z for index in active_vertices)
    height = max(mesh.data.vertices[index].co.z for index in active_vertices)-bottom
    factor = DISPLAY_HEIGHT/height
    for vertex in mesh.data.vertices:
        vertex.co.z -= bottom
        vertex.co *= factor
    mesh.name = f"SK_{CHARACTER}"
    mesh.data.name = mesh.name
    return mesh, factor, active_vertices


def rig_mesh(mesh, scale):
    data = bpy.data.armatures.new(f"{CHARACTER} Skeleton")
    rig = bpy.data.objects.new(f"{CHARACTER}_Rig", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail, parent) in BONES.items():
        bone = data.edit_bones.new(name)
        bone.head = Vector(head)*scale
        bone.tail = Vector(tail)*scale
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {name: mesh.vertex_groups.new(name=name) for name in BONES if name != "Root"}
    for vertex in mesh.data.vertices:
        for name, weight in vertex_weights(vertex.co/scale):
            groups[name].add([vertex.index], weight, "REPLACE")
    modifier = mesh.modifiers.new("Skeletal deformation", "ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = True
    mesh.parent = rig
    return rig


def set_pose(rig, pose, frame):
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        basis = bone.bone.matrix_local.to_quaternion()
        world_turn = Euler(tuple(math.radians(angle) for angle in pose.get(bone.name, (0, 0, 0)))).to_quaternion()
        bone.rotation_quaternion = basis.inverted() @ world_turn @ basis
        bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=bone.name)


def action(scene, rig, role, keys):
    authored = bpy.data.actions.new(f"A_{CHARACTER}_{role}")
    authored.use_fake_user = True
    rig.animation_data.action = authored
    for frame, pose in keys:
        set_pose(rig, pose, frame)
    return authored


def evaluated_pose(scene, rig, mesh, take, frame, active_vertices):
    rig.animation_data.action = take
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    posed = mesh.evaluated_get(graph)
    return [posed.matrix_world @ posed.data.vertices[index].co for index in active_vertices]


def preview(output, scene, rig, mesh, takes, active):
    rest = evaluated_pose(scene, rig, mesh, takes["Idle"], 1, active)
    swing = evaluated_pose(scene, rig, mesh, takes["Attack"], 22, active)
    travel = max((a-b).length for a, b in zip(rest, swing))
    if not .24 <= travel <= 1.30 or min(point.z for point in swing) < -.025:
        raise RuntimeError(f"Attack deformation {travel:.3f} m or floor contact is invalid")
    bpy.ops.object.camera_add(location=(2.8, -5.2, 2.59))
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 3.65
    camera.rotation_euler = (Vector((0, -.02, 1.16))-camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.background_type = "WORLD"
    for frame, role in ((1, "Idle"), (12, "Attack"), (22, "Attack"), (6, "Hit"), (35, "Defeat")):
        evaluated_pose(scene, rig, mesh, takes[role], frame, active)
        scene.render.filepath = str(output/f"{CHARACTER}_{role}_{frame:02}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera, do_unlink=True)
    return {"attack_max_vertex_displacement_cm": round(100*travel, 2),
            "attack_floor_cm": round(100*min(point.z for point in swing), 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.output.mkdir(parents=True, exist_ok=True)
    mesh, scale, active = import_mesh(args.source)
    rig = rig_mesh(mesh, scale)
    scene = bpy.context.scene
    scene.render.fps = FPS
    rig.animation_data_create()
    takes = {role: action(scene, rig, role, keys) for role, keys in TAKES.items()}
    qa = preview(args.output, scene, rig, mesh, takes, active)
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    rig.animation_data.action = takes["Idle"]
    scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output/f"{CHARACTER}.blend"))
    rig.animation_data.action = None
    for take in takes.values():
        track = rig.animation_data.nla_tracks.new()
        track.name = take.name
        track.strips.new(take.name, 1, take)
    result = bpy.ops.export_scene.gltf(filepath=str(args.output/f"{CHARACTER}.glb"), export_format="GLB",
                                       use_selection=True, export_animation_mode="NLA_TRACKS",
                                       export_frame_range=False, export_anim_slide_to_zero=True,
                                       export_all_influences=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Could not export the rig: {result}")
    report = {"source": args.source.name, "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
              "authorship": "Original Aetherbound rig and keyframed actions",
              "joints": len(BONES), "height_cm": DISPLAY_HEIGHT*100, "qa": qa,
              "clips": {role: {"source": "Aetherbound authored", "seconds": (keys[-1][0]-1)/FPS}
                        for role, keys in TAKES.items()}}
    (args.output/f"{CHARACTER}Source.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(f"AB_FORGE_GUARDIAN_RIG_OK {report}")


if __name__ == "__main__":
    main()
