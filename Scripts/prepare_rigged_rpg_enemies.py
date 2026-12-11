"""Add battle roles to the remaining pre-skinned RPG models in Blender.

Arguments after -- are the enemy-pack directory, an output directory, and optional character IDs.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

import bpy
from mathutils import Euler, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animate_rigged_rpg_bosses import make_action, moves, points
from prepare_encounter_intake import normalize_centimeter_skin, read_glb, write_glb
from prepare_hollow_night_enemies import freeze_root_motion

BOSSES = "RPG_Bosses_Vol2_29_GLB.zip"
MONSTERS = "RPG_Monsters_And_Characters_14_GLB.zip"
MODELS = {
    "OgreGiant": (BOSSES, "Ogre_Giant_Rigged", {}),
    "CryptArchivist": (MONSTERS, "Bibliotecário", {}),
    "DesertTitan": (MONSTERS, "Desert_Titan_All_Animations", {}),
    "WarbandOrco": (MONSTERS, "Orc_Orco_All_Animations", {}),
    "ScrapperWieh": (MONSTERS, "Orc_Wieh_All_Animations", {"Idle": "Idle", "Attack": "Lunge_Spin_Kick", "Defeat": "Dead"}),
    "OrcPathfinder": (MONSTERS, "Orc_jil_All_Animations", {}),
    "ObsidianFiend": (MONSTERS, "PBR_Interpret_the_All_Animations", {}),
    "OrcMarauder": (MONSTERS, "orc_All_Animations(1)", {}),
    "OrcBattleAxe": (MONSTERS, "orc_All_Animations", {"Idle": "Idle", "Attack": "Attack"}),
}


def neutral_pose(rig, scene, stock, character):
    if "Idle" in stock:
        rig.animation_data.action = stock["Idle"]
        scene.frame_set(int(stock["Idle"].frame_range[0]))
    else:
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        scene.frame_set(1)
    neutral = {bone.name: bone.matrix_basis.decompose() for bone in rig.pose.bones}
    if character in {"WarbandOrco", "OrcPathfinder"}:
        for side, direction in (("Left", 1), ("Right", -1)):
            name = f"mixamorig:{side}Arm"
            bone = rig.pose.bones[name]
            basis = (rig.matrix_world @ bone.bone.matrix_local).to_quaternion()
            position, rotation, scale = neutral[name]
            offset = Euler((0, math.radians(direction * 49), 0)).to_quaternion()
            neutral[name] = position, basis.inverted() @ offset @ basis @ rotation, scale
    return neutral


def role_tracks(rig, character):
    authored = moves("AxeGiant" if character == "WarbandOrco" else character)
    if "mixamorig:Spine2" in rig.pose.bones:
        authored = {role: [(frame, {"mixamorig:" + ("Spine2" if joint == "Spine01" else joint): turn
                                    for joint, turn in pose.items()}) for frame, pose in keys]
                    for role, keys in authored.items()}
    return authored


def frame_align(data, payload, sample_rate):
    """Retain all poses when a source take ends between Unreal import frames."""
    applied = {}
    for clip in data["animations"]:
        inputs = {sampler["input"] for sampler in clip["samplers"]}
        duration = max(data["accessors"][index]["max"][0] for index in inputs)
        scale = round(duration * sample_rate) / (duration * sample_rate)
        for index in inputs:
            previous = applied.get(index)
            if previous is not None:
                if not math.isclose(previous, scale, rel_tol=1e-5):
                    raise ValueError("A shared clock cannot be aligned at two different rates")
                continue
            applied[index] = scale
            timecode = data["accessors"][index]
            view = data["bufferViews"][timecode["bufferView"]]
            start = timecode.get("byteOffset", 0) + view.get("byteOffset", 0)
            stride = view.get("byteStride", 4)
            for sample in range(timecode["count"]):
                offset = start + sample * stride
                value, = struct.unpack_from("<f", payload, offset)
                struct.pack_into("<f", payload, offset, value * scale)
            timecode["max"][0] *= scale
            timecode["min"][0] *= scale


def stage(root, output, character):
    archive, model, slots = MODELS[character]
    member = f"models_glb/{model}.glb"
    with ZipFile(root / archive) as source:
        raw = source.read(member)
    scratch = output / "Sources"
    scratch.mkdir(exist_ok=True)
    original = scratch / f"{character}.glb"
    original.write_bytes(raw)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(original))
    scene = bpy.context.scene
    rig, = (obj for obj in scene.objects if obj.type == "ARMATURE")
    meshes = [obj for obj in scene.objects if obj.type == "MESH" and obj.find_armature() == rig]
    if not meshes:
        raise ValueError(f"{character} has no bound skin")
    if character == "CryptArchivist":
        material = bpy.data.materials.new("Archivist soot-dyed wool")
        surface = material.node_tree.nodes.get("Principled BSDF")
        surface.inputs["Base Color"].default_value = (.103, .122, .147, 1)
        surface.inputs["Roughness"].default_value = .86
        for mesh in meshes:
            mesh.data.materials.clear()
            mesh.data.materials.append(material)
    channels = rig.animation_data_create()
    for track in list(channels.nla_tracks):
        channels.nla_tracks.remove(track)
    vendor = {"Run": "Running", **slots}
    stock = {role: bpy.data.actions[name] for role, name in vendor.items()}
    neutral = neutral_pose(rig, scene, stock, character)
    authored = {role: make_action(rig, f"A_{character}_{role}", keys, neutral)
                for role, keys in role_tracks(rig, character).items() if role not in stock}
    for role, action in stock.items():
        action.name = f"A_{character}_{role}"
    tracks = {**stock, **authored}
    pose_checks = {}
    base_action = tracks["Idle"]
    base = points(scene, rig, meshes, base_action, int(base_action.frame_range[0]))
    floor = min(point.z for point in base)
    height = max(point.z for point in base) - floor
    for role in ("Attack", "Guard", "Cast", "Hit"):
        action = tracks[role]
        low, high = action.frame_range
        posed = points(scene, rig, meshes, action, round(low + (high - low) * .58))
        displacement = max((p - q).length for p, q in zip(posed, base))
        if not height * .025 < displacement < height * 2 or not .8 < height < 4.5:
            raise ValueError(f"{character} {role}: invalid movement {displacement:.3f}m on a {height:.3f}m body")
        pose_checks[role] = round(displacement * 100, 1)
    channels.action = None
    for action in tracks.values():
        layer = channels.nla_tracks.new()
        layer.name = action.name
        layer.strips.new(layer.name, 1, action)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for mesh in meshes:
        mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    temporary = scratch / f"{character}.partial.glb"
    result = bpy.ops.export_scene.gltf(filepath=str(temporary), export_format="GLB", use_selection=True,
                                       export_animation_mode="NLA_TRACKS", export_frame_range=False,
                                       export_anim_slide_to_zero=True, export_all_influences=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Could not export {character}: {result}")
    data, binary = read_glb(temporary.read_bytes())
    payload = bytearray(binary)
    if rig.scale.x < .02:
        normalize_centimeter_skin(data, payload, inverse_translation_in_centimeters=True)
    root_name, = (bone.name for bone in rig.pose.bones if bone.parent is None)
    freeze_root_motion(data, payload, root_name)
    frame_align(data, payload, 30)
    record = {}
    for animation in data["animations"]:
        role = animation["name"].removeprefix(f"A_{character}_")
        record[role] = {"source": vendor.get(role, "Aetherbound keyframes"), "seconds": max(
            data["accessors"][sampler["input"]]["max"][0] for sampler in animation["samplers"])}
    if record.keys() != tracks.keys():
        raise ValueError(f"Missing combat roles for {character}: {tracks.keys() - record.keys()}")
    write_glb(output / f"{character}.glb", data, payload)
    temporary.unlink()
    return {"archive": archive, "member": member, "sha256": hashlib.sha256(raw).hexdigest(), "regional": True,
            "clips": record, "qa": {"height_cm": round(height * 100, 1), "movement_cm": pose_checks}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("characters", nargs="*", choices=tuple(MODELS))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(exist_ok=True, parents=True)
    manifest = args.output / "IntakeSources.json"
    catalog = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    for character in args.characters or MODELS:
        catalog[character] = stage(args.source, args.output, character)
        manifest.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        print(f"AB_RPG_RIGGED_COMBAT_OK {character} {catalog[character]['qa']}", flush=True)


if __name__ == "__main__":
    main()
