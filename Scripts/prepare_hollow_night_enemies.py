"""Prepare Hollow Night miniatures and combat takes from their Blender library.

Run in Blender 5.3 with --factory-startup --disable-autoexec. Arguments after --
are hollow-night-blender.zip, the staging directory, and optional model names.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animate_rigged_rpg_bosses import make_action, points
from prepare_encounter_intake import read_glb, write_glb


MODELS = ("Masked", "Pumpkin", "PlagueDoctor", "BeakDoctor", "Nun", "Abbess", "Widow", "Clown", "Jumpsuit",
          "Fisherman", "Risen", "Hazmat", "Marty", "Diana", "Guard", "Casual")
CASTERS = {"PlagueDoctor", "BeakDoctor", "Nun", "Abbess", "Widow"}
GUARDS = {"Jumpsuit", "Fisherman", "Hazmat", "Guard"}
VENDOR_CLIPS = {"Idle": "Idle", "Run": "Jog", "Hit": "ShotFront", "Defeat": "ShotCollapse"}


def moves(model):
    lead = {"Chest": (-4, 0, -16), "UpperArm.R": (20, -4, -9), "LowerArm.R": (-50, 0, 5),
            "UpperArm.L": (-20, 3, 2)}
    strike = {"Chest": (8, 0, 18), "UpperArm.R": (-63, 1, 5), "LowerArm.R": (-14, 0, 9),
              "UpperArm.L": (9, 1, -13), "Head": (-3, 0, -8)}
    if model == "Risen":
        lead = {"Chest": (-10, 0, 5), "UpperArm.R": (-29, -13, 9), "UpperArm.L": (-21, 10, -5),
                "LowerArm.R": (-40, 0, 2), "LowerArm.L": (-25, 0, -2)}
        strike = {"Chest": (14, 0, 1), "UpperArm.R": (-62, -9, -4), "UpperArm.L": (-66, 9, 4),
                  "LowerArm.R": (-18, 0, 3), "LowerArm.L": (-21, 0, -3)}
    clips = {"Attack": [(1, {}), (13, lead), (22, strike), (26, strike), (39, {})]}
    if model in GUARDS:
        block = {"Chest": (6, 0, -11), "Head": (8, 0, 6), "UpperArm.L": (-35, 3, -18),
                 "LowerArm.L": (-48, 0, 12), "UpperArm.R": (-18, -4, 14), "LowerArm.R": (-40, 0, -9)}
        clips["Guard"] = [(1, {}), (11, block), (34, block)]
    if model in CASTERS:
        gather = {"Chest": (-3, 0, 0), "UpperArm.L": (-25, 5, -7), "LowerArm.L": (-25, 0, 4),
                  "UpperArm.R": (-30, -5, 7), "LowerArm.R": (-22, 0, -4), "Head": (8, 0, 0)}
        release = {**gather, "UpperArm.L": (-54, -7, -25), "UpperArm.R": (-51, 8, 25), "Head": (-9, 0, 0)}
        clips["Cast"] = [(1, {}), (16, gather), (35, release), (56, {})]
    return clips


def freeze_root_motion(data, payload, root_name="Root"):
    root, = (index for index, node in enumerate(data["nodes"]) if node.get("name") == root_name)
    outputs = {anim["samplers"][channel["sampler"]]["output"] for anim in data["animations"]
               for channel in anim["channels"] if channel["target"] == {"node": root, "path": "translation"}}
    for output in outputs:
        accessor = data["accessors"][output]
        if accessor["type"] != "VEC3" or accessor["componentType"] != 5126 or "sparse" in accessor:
            raise ValueError("Expected uncompressed root translations")
        view = data["bufferViews"][accessor["bufferView"]]
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        stride = view.get("byteStride", 12)
        first_x, _, first_z = struct.unpack_from("<3f", payload, start)
        for index in range(accessor["count"]):
            offset = start + index * stride
            struct.pack_into("<f", payload, offset, first_x)
            struct.pack_into("<f", payload, offset + 8, first_z)
        for bound in ("min", "max"):
            if bound in accessor:
                accessor[bound][0] = first_x
                accessor[bound][2] = first_z


def stage(archive, output, model):
    character = f"Hollow{model}"
    member = f"HollowNight/{model}/{model}.blend"
    raw = archive.read(member)
    scratch = output / "Sources"
    scratch.mkdir(exist_ok=True)
    original = scratch / f"{model}.blend"
    original.write_bytes(raw)
    bpy.ops.wm.open_mainfile(filepath=str(original), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    rig, = (obj for obj in scene.objects if obj.type == "ARMATURE")
    meshes = [obj for obj in scene.objects if obj.type == "MESH" and obj.find_armature() == rig]
    if not meshes or not all(image.packed_file for mesh in meshes for material in mesh.data.materials
                             if material and material.node_tree for node in material.node_tree.nodes
                             if node.type == "TEX_IMAGE" and (image := node.image)):
        raise ValueError(f"Missing embedded material textures for {model}")
    anim = rig.animation_data_create()
    for track in list(anim.nla_tracks):
        anim.nla_tracks.remove(track)
    stock = {role: bpy.data.actions[name] for role, name in VENDOR_CLIPS.items()}
    neutral_sample = stock["Idle"].frame_range[0]
    anim.action = stock["Idle"]
    scene.frame_set(int(neutral_sample))
    neutral = {bone.name: bone.matrix_basis.decompose() for bone in rig.pose.bones}
    authored = moves(model)
    clips = {role: make_action(rig, f"A_{character}_{role}", keys, neutral) for role, keys in authored.items()}
    base = points(scene, rig, meshes, stock["Idle"], int(neutral_sample))
    floor = min(position.z for position in base)
    height = max(position.z for position in base) - floor
    displacement = {}
    for role, action in clips.items():
        pose = points(scene, rig, meshes, action, authored[role][-2][0])
        change = max((point - start).length for point, start in zip(pose, base))
        if min(point.z for point in pose) < floor - .045 or not height * .07 <= change <= height * 1.15:
            raise ValueError(f"Invalid {model} {role} deformation of {change:.3f} m")
        displacement[role] = round(change * 100, 1)
    for role, action in stock.items():
        action.name = f"A_{character}_{role}"
    actions = {**stock, **clips}
    anim.action = None
    for window in actions.values():
        layer = anim.nla_tracks.new()
        layer.name = window.name
        layer.strips.new(window.name, 1, window)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for mesh in meshes:
        mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    exported = scratch / f"{character}.partial.glb"
    result = bpy.ops.export_scene.gltf(filepath=str(exported), export_format="GLB", use_selection=True,
                                       export_animation_mode="NLA_TRACKS", export_frame_range=False,
                                       export_anim_slide_to_zero=True, export_all_influences=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Could not export {model}: {result}")
    data, original_payload = read_glb(exported.read_bytes())
    payload = bytearray(original_payload)
    freeze_root_motion(data, payload)
    write_glb(output / f"{character}.glb", data, payload)
    exported.unlink()
    reports = {}
    for clip in data["animations"]:
        role = clip["name"].removeprefix(f"A_{character}_")
        if role not in actions:
            raise ValueError(f"Unexpected animation {clip['name']} for {model}")
        seconds = max(data["accessors"][sampler["input"]]["max"][0] for sampler in clip["samplers"])
        reports[role] = {"source": VENDOR_CLIPS.get(role, "Aetherbound keyframes"), "seconds": seconds}
    if reports.keys() != actions.keys():
        raise ValueError(f"Missing animations for {model}: {actions.keys() - reports.keys()}")
    return character, {"member": member, "sha256": hashlib.sha256(raw).hexdigest(), "clips": reports,
                       "sample_rate": round(scene.render.fps / scene.render.fps_base),
                       "regional": True, "qa": {"height_cm": round(height * 100, 1), "deformation_cm": displacement}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("models", nargs="*", choices=MODELS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "IntakeSources.json"
    catalog = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    with ZipFile(args.archive) as archive:
        for model in args.models or MODELS:
            character, record = stage(archive, args.output, model)
            catalog[character] = {"archive": args.archive.name, **record}
            manifest.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
            print(f"AB_HOLLOW_COMBAT_OK {character} {record['qa']}", flush=True)


if __name__ == "__main__":
    main()
