"""Stage the original Fab guardian rigs and their missing battle moves for Unreal."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animate_rigged_rpg_bosses import make_action, points
from prepare_encounter_intake import normalize_centimeter_skin, read_glb, write_glb
from prepare_hollow_night_enemies import freeze_root_motion


SOURCES = {"AbyssalReaper": ("3bc87444", 2.85), "Ammit": ("6ba4e46b", 2.65)}
LATE_SOURCES = {
    "BloodfrostRevenant": ("b92dff36", 2.80),
    "Vaelith": ("f0c29993", 3.02),
    "InfernalDragonDemon": ("03ec6f2b", 3.45),
}
CHEST = "Bip001-Spine2"
HEAD = "Bip001-Head"
RIGHT = "Bip001-R-UpperArm"
LEFT = "Bip001-L-UpperArm"
RIGHT_ELBOW = "Bip001-R-Forearm"
LEFT_ELBOW = "Bip001-L-Forearm"


def late_motions(name):
    # The pose offsets use the model's world axes, then make_action converts each to its own joint axes.
    if name == "BloodfrostRevenant":
        joints = (CHEST, HEAD, RIGHT, LEFT, RIGHT_ELBOW, LEFT_ELBOW)
        props = { "Bone001-Sword": "Bip001-R-Hand", "Bone001-Shield": "Bip001-L-Hand",
                  "Bone001-R-Hand": "Bip001-R-Hand", "Bone001-L-Hand": "Bip001-L-Hand" }
        kind = "shield"
    elif name == "Vaelith":
        joints = ("Bip001 Spine1.16", "Bip001 Head.18", "Bip001 R UpperArm.30", "Bip001 L UpperArm.23",
                  "Bip001 R Forearm.31", "Bip001 L Forearm.24")
        props = {"Bip001 Prop1.36": "Bip001 R Hand.32", "Bip001 Prop2.37": "Bip001 L Hand.25"}
        kind = "twinned"
    else:
        joints = tuple(value.replace("Bip001", "Bip01") for value in (CHEST, HEAD, RIGHT, LEFT, RIGHT_ELBOW, LEFT_ELBOW))
        props = {"L_Sward_Dummy": "Bip01-L-Hand", "R_Sward_Dummy": "Bip01-R-Hand"}
        kind = "winged"
    chest, head, right, left, r_elbow, l_elbow = joints
    windup = {chest: (-7, 0, -19), right: (21, -9, -15), r_elbow: (-34, 1, -8), left: (-16, 4, 11)}
    strike = {chest: (10, 0, 26), right: (-65, 9, 15), r_elbow: (-13, -3, 6), left: (-25, -5, -8)}
    guard = {chest: (6, 0, -7), head: (6, 0, 3), left: (-27, 14, -14), l_elbow: (-47, 2, 10),
             right: (-20, -15, 9), r_elbow: (-29, -5, -8)}
    hit = {chest: (-14, 0, -8), head: (-10, 0, 9), right: (15, -8, 12), left: (15, 8, -12)}
    gather = {chest: (-5, 0, 5), head: (-9, 0, 0), left: (-28, -9, -13), l_elbow: (-34, 4, 3),
              right: (-30, 10, 14), r_elbow: (-33, 3, -4)}
    release = {**gather, chest: (11, 0, -7), left: (-51, -4, -22), right: (-56, 6, 22), head: (3, 0, 0)}
    if kind == "shield":
        guard.update({left: (-30, 18, 3), l_elbow: (-59, 8, 14)})
        release.update({left: (-49, -14, 12), l_elbow: (-18, 1, 5), right: (-23, 14, 26)})
    elif kind == "twinned":
        windup.update({left: (11, 12, 26), l_elbow: (-37, 0, 11)})
        strike.update({left: (-65, -7, -14), l_elbow: (-16, 4, -5), chest: (9, 0, 17)})
    else:
        windup.update({"L_Wing01": (3, -10, 8), "R_Wing01": (-3, 10, -8)})
        strike.update({left: (-48, -8, -12), "L_Wing01": (0, 13, -12), "R_Wing01": (0, -13, 12)})
        guard.update({"L_Wing01": (0, 7, -16), "R_Wing01": (0, -7, 16)})
        gather.update({"L_Wing01": (-6, -10, 10), "R_Wing01": (6, 10, -10)})
        release.update({"L_Wing01": (2, 19, -17), "R_Wing01": (-2, -19, 17)})
    return {
        "Attack": [(1, {}), (11, windup), (20, strike), (23, strike), (34, {})],
        "Hit": [(1, {}), (5, hit), (17, {})],
        "Guard": [(1, {}), (10, guard), (23, guard)],
        "Cast": [(1, {}), (17, gather), (31, release), (38, release), (51, {})],
    }, props


def motions(name):
    if name == "AbyssalReaper":
        windup = {CHEST: (-6, 0, -21), RIGHT: (26, -8, -21), RIGHT_ELBOW: (-38, -5, -6),
                  LEFT: (-28, 8, 10), "Bone_Wing_L_01": (0, -9, 8), "Bone_Wing_R_01": (0, 9, -8)}
        strike = {CHEST: (11, 0, 28), RIGHT: (-61, 10, 17), RIGHT_ELBOW: (-21, 8, 4),
                  LEFT: (-19, -8, -5), HEAD: (-4, 0, -9),
                  "Bone_Wing_L_01": (0, 9, -10), "Bone_Wing_R_01": (0, -9, 10)}
        flinch = {CHEST: (-13, 0, 12), HEAD: (-11, 0, -8), RIGHT: (8, -8, 11), LEFT: (10, 7, -10)}
        gather = {CHEST: (-7, 0, -6), LEFT: (-30, 6, -14), LEFT_ELBOW: (-48, 5, 10), RIGHT: (-19, -3, 12)}
        release = {**gather, CHEST: (10, 0, 11), LEFT: (-59, -5, -25), LEFT_ELBOW: (-13, 2, 6), HEAD: (5, 0, -7)}
    else:
        windup = {CHEST: (-10, 0, 13), LEFT: (-18, -13, -16), LEFT_ELBOW: (-49, 0, -4),
                  RIGHT: (-22, 14, 20), RIGHT_ELBOW: (-43, 0, 9), HEAD: (-8, 0, -7)}
        strike = {CHEST: (16, 0, -9), LEFT: (-56, 5, 10), LEFT_ELBOW: (-18, -12, 1),
                  RIGHT: (-64, -5, -13), RIGHT_ELBOW: (-23, 7, -8), HEAD: (3, 0, 7)}
        flinch = {CHEST: (-12, 0, -11), HEAD: (-13, 0, 4), LEFT: (14, -5, -15), RIGHT: (14, 4, 15)}
        gather = {CHEST: (-7, 0, 0), LEFT: (-33, -10, 5), LEFT_ELBOW: (-30, 0, 10),
                  RIGHT: (-29, 11, -8), RIGHT_ELBOW: (-36, 0, -10), HEAD: (-11, 0, 0)}
        release = {**gather, CHEST: (13, 0, 0), LEFT: (-53, -6, -22), RIGHT: (-52, 4, 23), HEAD: (6, 0, 0)}
    guard = {CHEST: (6, 0, -8), LEFT: (-31, 13, -14), LEFT_ELBOW: (-47, -5, 13),
             RIGHT: (-31, -14, 13), RIGHT_ELBOW: (-43, 6, -15), HEAD: (8, 0, 2)}
    return {
        "Attack": [(1, {}), (11, windup), (20, strike), (23, strike), (34, {})],
        "Hit": [(1, {}), (5, flinch), (17, {})],
        "Guard": [(1, {}), (10, guard), (23, guard)],
        "Cast": [(1, {}), (17, gather), (32, release), (38, release), (51, {})],
    }


def runtime_material(name, key, base_path, normal_path):
    material = bpy.data.materials.new(f"{name}_{key}")
    material.use_nodes = True
    tree = material.node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = .66
    for path, linear in ((base_path, False), (normal_path, True)):
        texture = bpy.data.images.load(str(path), check_existing=True)
        if linear:
            texture.colorspace_settings.name = "Non-Color"
        if max(texture.size) > 1024:
            scale = 1024 / max(texture.size)
            texture.scale(*(max(1, round(side * scale)) for side in texture.size))
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = texture
        if linear:
            tangent = tree.nodes.new("ShaderNodeNormalMap")
            tree.links.new(node.outputs["Color"], tangent.inputs["Color"])
            tree.links.new(tangent.outputs["Normal"], shader.inputs["Normal"])
        else:
            tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
            if name == "InfernalDragonDemon" and key == "Wing":
                tree.links.new(node.outputs["Alpha"], shader.inputs["Alpha"])
    return material


def textured_skin(meshes, folder, name):
    exporter_textures = {path.stem.casefold(): path for path in folder.rglob("*") if path.suffix.lower() in (".png", ".jpeg")}
    if "basecolor" in exporter_textures:
        material = runtime_material(name, "Skin", exporter_textures["basecolor"], exporter_textures["normal"])
        for mesh in meshes:
            mesh.data.materials.clear()
            mesh.data.materials.append(material)
        return

    materials = {}
    for mesh in meshes:
        for index, material in enumerate(mesh.data.materials):
            key = next((node.image.name.casefold().split("basecolor")[0] for node in material.node_tree.nodes
                        if node.type == "TEX_IMAGE" and node.image and "basecolor" in node.image.name.casefold()), None)
            if key is None:
                raise ValueError(f"No base color assignment on {name} material {material.name}")
            if key not in materials:
                materials[key] = runtime_material(name, key.title(), exporter_textures[f"{key}basecolor"],
                                                  exporter_textures[f"{key}normal"])
            mesh.data.materials[index] = materials[key]


def single_root(rig):
    roots = [bone.name for bone in rig.data.bones if not bone.parent]
    if len(roots) == 1:
        return roots[0]
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    root = bones.new("GuardianRoot")
    root.tail = (0, 1, 0)
    root.use_deform = False
    for name in roots:
        bones[name].parent = root
    bpy.ops.object.mode_set(mode="OBJECT")
    return "GuardianRoot"


def follow_held_props(scene, rig, action, frames, prop_offsets):
    # The original sword and shield tracks are rooted outside the hands.
    # Keep each stock grip offset through every authored frame.
    rig.animation_data.action = action
    bones = rig.pose.bones
    for frame in range(frames[0], frames[-1] + 1):
        scene.frame_set(frame)
        for prop, (hand, offset) in prop_offsets.items():
            bone = bones[prop]
            bone.matrix = bones[hand].matrix @ offset
            for channel in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=channel, frame=frame, group=bone.name)


def resize_glb(data, payload, factor):
    """Apply the same change of spatial units to the mesh, skeleton and animation keys."""
    positions = {primitive["attributes"]["POSITION"] for mesh in data["meshes"] for primitive in mesh["primitives"]}
    translations = {animation["samplers"][channel["sampler"]]["output"] for animation in data["animations"]
                    for channel in animation["channels"] if channel["target"]["path"] == "translation"}
    matrices = {skin["inverseBindMatrices"] for skin in data["skins"]}
    for index in sorted(positions | translations | matrices):
        accessor = data["accessors"][index]
        view = data["bufferViews"][accessor["bufferView"]]
        size = 64 if index in matrices else 12
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0) + (48 if index in matrices else 0)
        stride = view.get("byteStride", size)
        if accessor["componentType"] != 5126 or "sparse" in accessor:
            raise ValueError("Expected an uncompressed float stream from Blender")
        for point in range(accessor["count"]):
            at = start + stride * point
            values = struct.unpack_from("<3f", payload, at)
            struct.pack_into("<3f", payload, at, *(value * factor for value in values))
        for bound in ("min", "max"):
            if index not in matrices and bound in accessor:
                accessor[bound] = [value * factor for value in accessor[bound]]
    for node in data["nodes"]:
        if "translation" in node:
            node["translation"] = [value * factor for value in node["translation"]]
        if "matrix" in node:
            node["matrix"][12:15] = [value * factor for value in node["matrix"][12:15]]


def stage(vault, output, name):
    listing, height_m = (SOURCES | LATE_SOURCES)[name]
    source_folder, = vault.glob(f"*-{listing}")
    fbx, = source_folder.glob("fbx/**/*.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_image_search=False)
    scene = bpy.context.scene
    rig, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    meshes = [obj for obj in scene.objects if obj.type == "MESH" and obj.find_armature() == rig]
    if not meshes:
        raise ValueError(f"The {name} FBX did not contain a bound skin")
    textured_skin(meshes, fbx.parent, name)
    root = single_root(rig)
    stock = rig.animation_data.action
    stock.name = f"A_{name}_Idle"
    scene.frame_set(1)
    neutral = {bone.name: bone.matrix_basis.decompose() for bone in rig.pose.bones}
    motion, props = late_motions(name) if name in LATE_SOURCES else (motions(name), {})
    offsets = {prop: (hand, rig.pose.bones[hand].matrix.inverted() @ rig.pose.bones[prop].matrix)
               for prop, hand in props.items()}
    base = points(scene, rig, meshes, stock, 1)
    floor = min(vertex.z for vertex in base)
    height = max(vertex.z for vertex in base) - floor
    if height <= .05:
        raise ValueError(f"Invalid source bounds for {name}")
    authored = {role: make_action(rig, f"A_{name}_{role}", keys, neutral) for role, keys in motion.items()}
    if offsets:
        for role, action in authored.items():
            follow_held_props(scene, rig, action, [frame for frame, _ in motion[role]], offsets)
    checks = {}
    for role, action in authored.items():
        best = 0
        for frame, _ in motion[role]:
            posed = points(scene, rig, meshes, action, frame)
            best = max(best, max((a - b).length for a, b in zip(base, posed)))
            if min(vertex.z for vertex in posed) < floor - height * .065:
                raise RuntimeError(f"{name} {role} crosses its floor in frame {frame}")
        if not .035 * height < best < 1.2 * height:
            raise RuntimeError(f"{name} {role} has invalid motion bounds")
        checks[role] = round(best * height_m * 100 / height, 1)

    rig.animation_data.action = None
    for track in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(track)
    for action in (stock, *authored.values()):
        track = rig.animation_data.nla_tracks.new()
        track.name = action.name
        track.strips.new(action.name, 1, action)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for mesh in meshes:
        mesh.select_set(True)
    temporary = output / f"{name}.partial.glb"
    if bpy.ops.export_scene.gltf(filepath=str(temporary), export_format="GLB", use_selection=True,
                                export_animation_mode="NLA_TRACKS", export_frame_range=False,
                                export_anim_slide_to_zero=True) != {"FINISHED"}:
        raise RuntimeError(f"Could not export {name}")
    data, binary = read_glb(temporary.read_bytes())
    payload = bytearray(binary)
    resize_glb(data, payload, height_m / height)
    if name == "InfernalDragonDemon":
        normalize_centimeter_skin(data, payload, inverse_translation_in_centimeters=True)
        wing, = [material for material in data["materials"] if material["name"] == f"{name}_Wing"]
        wing.update(alphaMode="MASK", alphaCutoff=.45, doubleSided=True)
    freeze_root_motion(data, payload, root)
    clips = {animation["name"].removeprefix(f"A_{name}_"): {"source": "Aetherbound battle take", "seconds": max(
        data["accessors"][sampler["input"]]["max"][0] for sampler in animation["samplers"])} for animation in data["animations"]}
    if clips.keys() != {"Idle", *authored.keys()}:
        raise RuntimeError(f"Unexpected exported roles for {name}: {sorted(clips)}")
    clips["Idle"]["source"] = "Fab source idle"
    write_glb(output / f"{name}.glb", data, payload)
    temporary.unlink()
    return {"archive": source_folder.name, "member": fbx.relative_to(source_folder).as_posix(),
            "sha256": hashlib.sha256(fbx.read_bytes()).hexdigest(), "sample_rate": scene.render.fps, "regional": True,
            "clips": clips, "qa": {"height_cm": round(height_m * 100), "pose_excursion_cm": checks}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--characters", nargs="+", choices=tuple(SOURCES | LATE_SOURCES), default=tuple(SOURCES))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "IntakeSources.json"
    records = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    for name in args.characters:
        records[name] = stage(args.vault, args.output, name)
        manifest.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
        print(f"AB_FAB_GUARDIAN_STAGED {name} {records[name]['qa']}", flush=True)


if __name__ == "__main__":
    main()
