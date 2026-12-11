"""Preserve the Fab Demonic Spider rig and idle and author its combat takes."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animate_rigged_rpg_bosses import points
from prepare_encounter_intake import read_glb, write_glb
from prepare_fab_guardian_foes import resize_glb


NAME = "DemonicSpider"
HEIGHT_METRES = 2.35
ARM = "arm_{}_biped{}"
LEG = "leg_{}_{}_biped1"


def connect_texture(material, shader, path, normal=False):
    texture = bpy.data.images.load(str(path), check_existing=True)
    if normal:
        texture.colorspace_settings.name = "Non-Color"
    size = tuple(min(1024, 2 ** round(math.log2(side))) for side in texture.size)
    if tuple(texture.size) != size:
        texture.scale(*size)
    tree = material.node_tree
    image = tree.nodes.new("ShaderNodeTexImage")
    image.image = texture
    if normal:
        tangent = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(image.outputs["Color"], tangent.inputs["Color"])
        tree.links.new(tangent.outputs["Normal"], shader.inputs["Normal"])
    else:
        tree.links.new(image.outputs["Color"], shader.inputs["Base Color"])


def restore_skin(mesh, source):
    mesh.data.materials.clear()
    for region, color_extension, roughness in (("Body", "jpeg", .69), ("Hand", "png", .51)):
        material = bpy.data.materials.new(f"{NAME}_{region}")
        material.use_nodes = True
        shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        shader.inputs["Roughness"].default_value = roughness
        connect_texture(material, shader, source / f"{region}BaseColor.{color_extension}")
        connect_texture(material, shader, source / f"{region}Normal.png", normal=True)
        mesh.data.materials.append(material)


def pincers(lift, spread, elbow, mandible):
    offsets = {}
    for side, sign in (("L", 1), ("R", -1)):
        offsets[ARM.format(side, 1)] = (-lift, 0, sign * spread)
        offsets[ARM.format(side, 2)] = (elbow, sign * elbow * .25, 0)
        offsets[f"Big_{side}_mouth"] = (0, 0, sign * mandible)
    return offsets


def run_pose(frame):
    offsets = {}
    for side, sign in (("L", 1), ("R", -1)):
        for leg_index, leg in enumerate(("front", "center", "back")):
            phase = ((frame - 1) / 24 + .5 * ((leg_index + (side == "R")) % 2)) % 1.0
            if phase < .5:
                step = phase * 2
                swing = math.sin(step * math.pi)
                sweep = 1 - 2 * step
            else:
                swing = 0
                sweep = (phase - .75) * 4
            offsets[LEG.format(side, leg)] = (0, -sign * swing * 9, sign * sweep * 10)
        offsets[ARM.format(side, 1)] = (-4 + 3 * math.sin((frame - 1) * math.tau / 24), 0, sign * -4)
    return offsets


def moves():
    return {
        "Attack": [(1, {}), (12, pincers(25, 18, -15, 22)), (21, pincers(5, -24, -6, -18)),
                   (24, pincers(4, -25, -5, -20)), (36, {})],
        "Guard": [(1, {}), (12, pincers(13, -16, -35, -2)), (28, pincers(13, -16, -35, -2))],
        "Hit": [(1, {}), (5, {**pincers(12, 11, 6, 8), "spine_biped1": (13, 5, -10)}), (17, {})],
        "Cast": [(1, {}), (17, {**pincers(28, -9, -17, 30), "spine_biped1": (-9, 0, 0)}),
                 (33, {**pincers(11, 17, 4, 26), "spine_biped1": (11, 0, 0)}), (49, {})],
        "Run": [(frame, run_pose(frame)) for frame in range(1, 26)],
    }


def bake(rig, role, poses, neutral, orientations):
    action = bpy.data.actions.new(f"A_{NAME}_{role}")
    action.use_fake_user = True
    rig.animation_data.action = action
    for frame, offsets in poses:
        for bone in rig.pose.bones:
            bone.rotation_mode = "QUATERNION"
            orientation = orientations[bone.name]
            delta = Euler(tuple(map(math.radians, offsets.get(bone.name, (0, 0, 0))))).to_quaternion()
            bone.location, local, bone.scale = neutral[bone.name]
            bone.rotation_quaternion = local @ orientation.inverted() @ delta @ orientation
            for path in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=path, frame=frame, group=bone.name)
    return action


def stage(vault, output):
    listing, = vault.glob("*-6cd4cfee")
    fbx, = listing.glob("fbx/**/*.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_image_search=False)
    scene = bpy.context.scene
    rig, = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    mesh, = [obj for obj in scene.objects if obj.type == "MESH" and obj.find_armature() == rig]
    face_slots = [face.material_index for face in mesh.data.polygons]
    restore_skin(mesh, fbx.parent / "Idle Texture")
    for face, slot in zip(mesh.data.polygons, face_slots, strict=True):
        face.material_index = slot
    stock = rig.animation_data.action
    stock.name = f"A_{NAME}_Idle"
    base = points(scene, rig, [mesh], stock, 1)
    floor = min(vertex.z for vertex in base)
    height = max(vertex.z for vertex in base) - floor
    factor = HEIGHT_METRES / height
    neutral = {bone.name: bone.matrix_basis.decompose() for bone in rig.pose.bones}
    orientations = {bone.name: (rig.matrix_world @ bone.matrix).to_quaternion() for bone in rig.pose.bones}
    poses = moves()
    authored = {role: bake(rig, role, keys, neutral, orientations) for role, keys in poses.items()}
    qa = {}
    for role, take in authored.items():
        maximum = 0
        clearance = math.inf
        low_frame = 0
        for frame in range(poses[role][0][0], poses[role][-1][0] + 1):
            vertices = points(scene, rig, [mesh], take, frame)
            maximum = max(maximum, max((a - b).length for a, b in zip(vertices, base)))
            posed_clearance = min(vertex.z for vertex in vertices) - floor
            if posed_clearance < clearance:
                clearance, low_frame = posed_clearance, frame
        if not .035 * height < maximum < 1.25 * height or clearance * factor < -.075:
            raise ValueError(f"{role} had excursion {maximum * factor:.3f} m and clearance {clearance * factor:.3f} m at {low_frame}")
        qa[role] = {"excursion_cm": round(maximum * factor * 100, 1),
                    "min_floor_cm": round(clearance * factor * 100, 1)}

    rig.animation_data.action = None
    for track in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(track)
    for action in (stock, *authored.values()):
        track = rig.animation_data.nla_tracks.new()
        track.name = action.name
        track.strips.new(action.name, 1, action)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    mesh.select_set(True)
    temporary = output / f"{NAME}.partial.glb"
    if bpy.ops.export_scene.gltf(filepath=str(temporary), export_format="GLB", use_selection=True,
                                export_animation_mode="NLA_TRACKS", export_frame_range=False,
                                export_anim_slide_to_zero=True) != {"FINISHED"}:
        raise RuntimeError("Demonic Spider export failed")
    data, binary = read_glb(temporary.read_bytes())
    payload = bytearray(binary)
    resize_glb(data, payload, factor)
    clips = {}
    for animation in data["animations"]:
        role = animation["name"].removeprefix(f"A_{NAME}_")
        length = max(data["accessors"][sampler["input"]]["max"][0] for sampler in animation["samplers"])
        clips[role] = {"source": "Fab source idle" if role == "Idle" else "Aetherbound battle take", "seconds": length}
    if set(clips) != {"Idle", *authored} or len(data.get("materials", [])) != 2:
        raise RuntimeError("The staged spider is missing takes or original material regions")
    write_glb(output / f"{NAME}.glb", data, payload)
    temporary.unlink()
    return {"archive": listing.name, "member": fbx.relative_to(listing).as_posix(),
            "sha256": hashlib.sha256(fbx.read_bytes()).hexdigest(), "sample_rate": scene.render.fps,
            "regional": True, "clips": clips, "qa": qa,
            "material_textures": {f"{NAME}_{region}": {"base_color": f"{region}BaseColor", "normal": f"{region}Normal"}
                                  for region in ("Body", "Hand")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "IntakeSources.json"
    records = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    records[NAME] = stage(args.vault, args.output)
    manifest.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    print(f"AB_DEMONIC_SPIDER_STAGED {records[NAME]['qa']}", flush=True)


if __name__ == "__main__":
    main()
