"""Rig the two owned standalone Fab sculptures for the Unreal encounter intake."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animate_rigged_rpg_bosses import make_action
from prepare_encounter_intake import read_glb
from rig_static_rpg_enemies import skin


SOURCES = {
    "ElasmotheriumSaxosum": ("df023163", "elasmotherium_saxosum", 29, 2.65),
    "ClastomechanusAngelus": ("65845651", "clastomechanus_angelus", 8, 3.32),
}


def chain(layout, parent, names, points):
    for name, start, end in zip(names, points, points[1:]):
        layout[name] = (start, end, parent)
        parent = name


def limb(layout, parent, names, side, points):
    suffix, sign = side
    chain(layout, parent, [f"{name}.{suffix}" for name in names], [(x * sign, y, z) for x, y, z in points])


def elasmotherium(layout):
    chain(layout, "Root", ("Pelvis", "Chest", "Neck", "Head"),
          ((0, .49, .50), (0, -.06, .55), (0, -.32, .48), (0, -.49, .35), (0, -.68, .29)))
    chain(layout, "Head", ("Horn",), ((0, -.64, .33), (0, -.90, .89)))
    chain(layout, "Pelvis", ("Tail", "TailTip"), ((0, .65, .63), (0, .81, .59), (0, .89, .33)))
    for side in (("L", 1), ("R", -1)):
        limb(layout, "Root", ("FrontThigh", "FrontShin", "FrontPaw"), side,
             ((.21, -.10, .46), (.24, -.145, .25), (.265, -.14, .07), (.27, -.22, .02)))
        hind = .62 if side[0] == "L" else .40
        limb(layout, "Root", ("Thigh", "Shin", "Foot"), side,
             ((.19, .48, .47), (.21, hind - .10, .22), (.24, hind + .03, .13), (.24, hind, .025)))


def clastomechanus(layout):
    chain(layout, "Root", ("Pelvis", "Chest", "Head"),
          ((0, -.04, .40), (0, -.067, .57), (0, -.084, .665), (0, -.078, .755)))
    chain(layout, "Head", ("Halo",), ((0, -.035, .70), (0, -.036, .81)))
    for side in (("L", 1), ("R", -1)):
        limb(layout, "Chest", ("UpperArm", "Forearm", "Hand"), side,
             ((.092, -.062, .594), (.117, -.096, .466), (.134, -.132, .368), (.148, -.15, .342)))
        limb(layout, "Root", ("Thigh", "Shin", "Foot"), side,
             ((.059, -.019, .405), (.087, -.039, .222), (.096, -.056, .053), (.119, -.145, .018)))
        limb(layout, "Chest", ("Wing", "WingTip"), side,
             ((.127, .034, .642), (.140, .043, .813), (.293, .035, .996)))
        limb(layout, "Pelvis", ("Hem",), side, ((.086, .051, .409), (.151, .123, .132)))
    chain(layout, "Hand.R", ("Ring",), ((-.147, -.139, .35), (-.210, -.156, .212)))
    chain(layout, "Chest", ("BackRod",), ((.017, .065, .398), (.08, .198, .608)))


def elasmotherium_bias(bone, x, y, z):
    if bone in {"Horn", "Head"}:
        return np.clip((-.32 - y) / .20, .03, 1) * 2
    if bone.startswith(("Front", "Thigh", "Shin", "Foot")):
        return np.clip((.55 - z) / .22, .003, 1) * np.clip((np.abs(x) - .075) / .115, .03, 1)
    if bone.startswith("Tail"):
        return np.clip((y - .57) / .13, .005, 1)
    if bone in {"Pelvis", "Chest", "Neck"}:
        return np.maximum(np.clip((z - .19) / .12, .008, 1), np.clip((.19 - np.abs(x)) / .11, .01, 1))
    return 1


def clastomechanus_bias(bone, x, y, z):
    if bone.startswith("Wing"):
        outer = np.clip((np.abs(x) - .10) / .055, .003, 1)
        return outer * np.clip((y + .075) / .078, .006, 1) * np.clip((z - .39) / .18, .006, 1) * 4
    if bone.startswith(("UpperArm", "Forearm", "Hand")):
        return np.clip((.052 - y) / .074, .002, 1) * np.clip((.698 - z) / .08, .002, 1)
    if bone == "Ring":
        return np.clip((-.129 - x) / .065, .002, 1) * np.clip((.38 - z) / .05, .002, 1) * 6
    if bone == "BackRod":
        return np.clip((y - .076) / .08, .005, 1) * np.clip((.145 - np.abs(x)) / .08, .005, 1)
    if bone == "Halo":
        return np.clip((z - .665) / .06, .005, 1) * np.clip((.095 - np.abs(x)) / .04, .005, 1)
    return 1


def elasmotherium_motion():
    idle = {"Chest": (1.2, 0, 0), "Head": (-3, 0, 1), "Tail": (0, 2, 7)}
    brace = {"Chest": (-4, 0, 0), "Neck": (12, 0, 0), "Head": (-10, 0, 0)}
    windup = {"Chest": (-3, 0, 0), "Neck": (12, 0, -3), "Head": (9, 0, -6), "Tail": (1, 0, 10)}
    gore = {"Chest": (5, 0, 1), "Neck": (-13, 0, 3), "Head": (-15, 0, 6), "Tail": (-2, 0, -13)}
    flinch = {"Chest": (-5, 2, 2), "Head": (12, 0, -12), "Tail": (2, 8, 9)}
    gather = {"Chest": (-4, 0, 0), "Neck": (7, 0, 0), "Head": (13, 0, 4), "Tail": (0, 0, 12)}
    slam = {"Chest": (5, 0, 0), "Neck": (-11, 0, 0), "Head": (-14, 0, -2), "Tail": (0, 0, -15)}
    return {
        "Idle": [(1, {}), (27, idle), (53, {})],
        "Attack": [(1, {}), (12, windup), (22, gore), (25, gore), (39, {})],
        "Hit": [(1, {}), (6, flinch), (18, {})],
        "Guard": [(1, {}), (10, brace), (23, brace)],
        "Cast": [(1, {}), (18, gather), (29, slam), (34, slam), (49, {})],
    }


def clastomechanus_motion():
    idle = {"Chest": (1, 0, 0), "Head": (-3, 1, 0), "Wing.L": (1, 2, -2), "Wing.R": (1, -2, 2)}
    brace = {"Chest": (3, 0, -5), "UpperArm.R": (-34, -6, 20), "Forearm.R": (-16, 0, 16),
             "Wing.R": (-5, 7, 13), "Wing.L": (-5, -7, -13)}
    windup = {"Chest": (-6, 0, -16), "UpperArm.R": (18, -14, -17), "Forearm.R": (-22, -9, 0),
              "Wing.L": (-7, 7, -9), "Wing.R": (4, -8, 9)}
    sweep = {"Chest": (7, 0, 16), "UpperArm.R": (-55, 9, 24), "Forearm.R": (-19, 6, 7),
             "Wing.L": (3, 12, -12), "Wing.R": (-4, -12, 12), "Hem.L": (5, 6, 4)}
    flinch = {"Chest": (-11, 3, -8), "Head": (-6, 0, -4), "Wing.R": (6, -13, 6), "Wing.L": (-2, 8, -9)}
    gather = {"Chest": (-5, 0, -1), "Head": (-5, 0, 0), "UpperArm.R": (-31, -3, 12), "Forearm.R": (-27, -3, 7),
              "Wing.R": (-9, -6, 8), "Wing.L": (-9, 6, -8)}
    discharge = {"Chest": (8, 0, 3), "UpperArm.R": (-49, -3, 6), "Forearm.R": (-9, 0, 1),
                 "UpperArm.L": (-23, 0, -15), "Wing.R": (6, -16, 17), "Wing.L": (6, 16, -17)}
    return {
        "Idle": [(1, {}), (30, idle), (59, {})],
        "Attack": [(1, {}), (12, windup), (23, sweep), (26, sweep), (41, {})],
        "Hit": [(1, {}), (6, flinch), (19, {})],
        "Guard": [(1, {}), (11, brace), (24, brace)],
        "Cast": [(1, {}), (18, gather), (31, discharge), (38, discharge), (52, {})],
    }


def geometry(mesh, name, facing, height):
    basis = Matrix.Rotation(math.radians(facing), 4, "Z") @ mesh.matrix_world
    mesh.parent = None
    mesh.matrix_world = Matrix.Identity(4)
    mesh.data.transform(basis)
    points = np.empty(len(mesh.data.vertices) * 3, dtype=np.float32)
    mesh.data.vertices.foreach_get("co", points)
    fitted = points.reshape((-1, 3))
    low, high = fitted.min(axis=0), fitted.max(axis=0)
    fitted -= ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2])
    fitted *= height / (high[2] - low[2])
    mesh.data.vertices.foreach_set("co", points)
    mesh.data.update()
    mesh.name = f"SK_{name}"
    mesh.data.calc_loop_triangles()
    if len(mesh.data.loop_triangles) > 105_000:
        modifier = mesh.modifiers.new("Battle mesh reduction", "DECIMATE")
        modifier.ratio = 105_000 / len(mesh.data.loop_triangles)
        modifier.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    material, = mesh.data.materials
    material.name = f"{name}_Skin"
    for node in material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image:
            size = 2048 if node.image.name == "Image_0" else 1024
            node.image.scale(size, size)


def inspect_takes(scene, mesh, rig, takes, tracks, height):
    def pose(take, frame):
        rig.animation_data.action = take
        scene.frame_set(frame)
        evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        raw = np.empty(len(evaluated.data.vertices) * 3, dtype=np.float32)
        evaluated.data.vertices.foreach_get("co", raw)
        return raw.reshape((-1, 3))

    reference = pose(takes["Idle"], 1)
    result = {}
    for role, take in takes.items():
        poses = [pose(take, frame) for frame in sorted({*range(1, tracks[role][-1][0], 4), *(key for key, _ in tracks[role])})]
        excursion = max(np.linalg.norm(sample - reference, axis=1).max() for sample in poses)
        floor = min(sample[:, 2].min() for sample in poses)
        high_floor = max(sample[:, 2].min() for sample in poses)
        if not (height * .012 < excursion < height * .65 and floor >= -.055 and high_floor <= .05):
            raise RuntimeError(f"{take.name}: surface moved {excursion:.3f} m, floor range [{floor:.3f}, {high_floor:.3f}] m")
        result[role] = {"motion_cm": round(float(excursion) * 100, 1),
                        "floor_range_cm": [round(float(z) * 100, 2) for z in (floor, high_floor)]}
    return result


def stage(vault, output, name):
    listing, stem, facing, height = SOURCES[name]
    folder, = vault.glob(f"*-{listing}")
    source = folder / "blender" / f"{stem}.blend"
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    mesh, = [obj for obj in scene.objects if obj.type == "MESH"]
    geometry(mesh, name, facing, height)
    layout = {"Root": ((0, 0, 0), (0, 0, .09), None)}
    if name == "ElasmotheriumSaxosum":
        elasmotherium(layout)
        tracks = elasmotherium_motion()
        bias = elasmotherium_bias
    else:
        clastomechanus(layout)
        tracks = clastomechanus_motion()
        bias = clastomechanus_bias
    rig = skin(mesh, layout, height, name, bias)
    rig.animation_data_create()
    scene.render.fps = 30
    scene.render.fps_base = 1.0
    neutral = {bone.name: Matrix.Identity(4).decompose() for bone in rig.pose.bones}
    takes = {role: make_action(rig, f"A_{name}_{role}", keys, neutral) for role, keys in tracks.items()}
    measurements = inspect_takes(scene, mesh, rig, takes, tracks, height)
    rig.animation_data.action = None
    for take in takes.values():
        layer = rig.animation_data.nla_tracks.new()
        layer.name = take.name
        layer.strips.new(take.name, 1, take)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    path = output / f"{name}.glb"
    if bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                                export_animation_mode="NLA_TRACKS", export_frame_range=False,
                                export_anim_slide_to_zero=True) != {"FINISHED"}:
        raise RuntimeError(f"Could not export {name}")
    gltf, _ = read_glb(path.read_bytes())
    if len(gltf.get("skins", [])) != 1 or len(gltf.get("animations", [])) != len(tracks) or len(gltf.get("images", [])) != 3:
        raise RuntimeError(f"Incomplete animated model or materials in {path}")
    clips = {role: {"source": "Aetherbound rig and keyframes", "seconds": (keys[-1][0] - 1) / 30}
             for role, keys in tracks.items()}
    with source.open("rb") as original:
        digest = hashlib.file_digest(original, "sha256").hexdigest()
    return {"archive": folder.name, "member": source.relative_to(folder).as_posix(),
            "sha256": digest, "regional": True,
            "clips": clips, "qa": {"height_cm": height * 100, "poses": measurements}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--characters", nargs="+", choices=tuple(SOURCES), default=tuple(SOURCES))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(exist_ok=True, parents=True)
    manifest = args.output / "IntakeSources.json"
    records = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    for name in args.characters:
        records[name] = stage(args.vault, args.output, name)
        manifest.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
        print(f"AB_STANDALONE_GUARDIAN_STAGED {name} {records[name]['qa']}", flush=True)


if __name__ == "__main__":
    main()
