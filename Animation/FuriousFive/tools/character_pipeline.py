"""Run inside Blender. See CHARACTER_PIPELINE.md for the two workflows."""

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import bpy
from mathutils import Matrix, Quaternion, Vector


def load_objects(path, *, opening=False):
    if not path.is_file():
        raise ValueError(f"File not found: {path}")
    extension = path.suffix.lower()
    if opening:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if extension == ".blend":
            bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
            return list(bpy.context.scene.objects)
    previous = set(bpy.data.objects)
    if extension == ".blend":
        # A source rig saved with its take, such as a RealMotion Pro clip (see realmotion_load.py). The take plays at
        # the frame rate of the file it was saved in.
        with bpy.data.libraries.load(str(path), link=False) as (source, loaded):
            loaded.objects = list(source.objects)
            loaded.scenes = list(source.scenes[:1])
        if loaded.scenes:
            scene = bpy.context.scene
            scene.render.fps, scene.render.fps_base = loaded.scenes[0].render.fps, loaded.scenes[0].render.fps_base
            bpy.data.scenes.remove(loaded.scenes[0])
        for obj in loaded.objects:
            if obj:
                bpy.context.scene.collection.objects.link(obj)
    elif extension == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path), use_image_search=False, ignore_leaf_bones=False)
    elif extension in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif extension == ".obj" and opening:
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported input {path.name}. Export Unreal Animation Sequences to FBX first.")
    return sorted(set(bpy.data.objects) - previous, key=lambda obj: obj.name)


def pick_rig(objects, name=None, *, required=True):
    rigs = [obj for obj in objects if obj.type == "ARMATURE"]
    if name:
        rigs = [obj for obj in rigs if obj.name == name]
    if len(rigs) == 1:
        return rigs[0]
    if not rigs and not (required or name):
        return None
    names = ", ".join(obj.name for obj in objects if obj.type == "ARMATURE") or "none"
    raise ValueError(f"Choose one armature. Found: {names}.")


def character_meshes(objects, names):
    meshes = [obj for obj in objects if obj.type == "MESH" and (obj.name in names if names else not obj.hide_render)]
    if not meshes or set(names) - {obj.name for obj in meshes}:
        raise ValueError("Choose the character meshes by exact object name with --mesh.")
    return meshes


def select_objects(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def require_finished(result, path):
    if "FINISHED" not in result or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"Blender could not export {path.name}.")


def fresh_outputs(*paths):
    for path in paths:
        if path.exists():
            raise ValueError(f"Output already exists: {path}. Choose another output name or folder.")
        path.parent.mkdir(parents=True, exist_ok=True)


def stage_texture_files(meshes, staging):
    materials = {slot.material for obj in meshes for slot in obj.material_slots if slot.material}
    images = {node.image for mat in materials if mat.node_tree for node in mat.node_tree.nodes
              if node.type == "TEX_IMAGE" and node.image}
    for index, image in enumerate(sorted(images, key=lambda item: item.name), start=1):
        if image.source not in {"FILE", "GENERATED"}:
            raise ValueError(f"Bake {image.name} to a single image before making the Mixamo archive.")
        original = Path(bpy.path.abspath(image.filepath, library=image.library))
        packed = image.packed_file
        suffix = original.suffix.lower()
        if packed:
            data = bytes(packed.data)
            suffix = ".jpg" if data.startswith(b"\xff\xd8") else ".png" if data.startswith(b"\x89PNG") else ""
        elif original.is_file() and suffix in {".jpg", ".jpeg", ".png"}:
            data = original.read_bytes()
        else:
            data = None
        if data and suffix:
            image_path = staging / f"texture-{index:02d}{suffix}"
            image_path.write_bytes(data)
        else:
            image_path = staging / f"texture-{index:02d}.png"
            image.file_format = "PNG"
            image.save(filepath=str(image_path), save_copy=True)
        image.filepath = str(image_path)


ATLAS_SIZE = 4096
ATLAS_MATERIAL = "mixamo_atlas"


def srgb_from_linear(value):
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def base_colour_source(material):
    """The image, or else the flat linear colour, that feeds a material's base colour."""
    if material and material.node_tree:
        for node in material.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                socket = node.inputs["Base Color"]
                link = socket.links[0] if socket.links else None
                if link and link.from_node.type == "TEX_IMAGE" and link.from_node.image:
                    return link.from_node.image
                if not link:
                    return tuple(socket.default_value)
        images = {node.image for node in material.node_tree.nodes if node.type == "TEX_IMAGE" and node.image}
        if len(images) == 1:
            return images.pop()
    return tuple(material.diffuse_color) if material else (0.8, 0.8, 0.8, 1.0)


def combine_materials(meshes, staging):
    """Mixamo shows one texture per character and leaves a multi-material upload white. Pack every material's base
    colour into a cell of one atlas image, move each face's UVs into its material's cell, and give every face one
    material that uses the atlas."""
    import numpy

    materials = []
    for obj in meshes:
        for material in [slot.material for slot in obj.material_slots] or [None]:
            if material not in materials:
                materials.append(material)
    if len(materials) < 2:
        return
    columns = math.ceil(math.sqrt(len(materials)))
    cell = ATLAS_SIZE // columns
    margin = max(2, cell // 128)  # edge pixels repeat into the margin so filtering does not bleed between cells
    inner = cell - 2 * margin
    size = cell * columns
    canvas = numpy.ones((size, size, 4), numpy.float32)
    textured = []
    for index, material in enumerate(materials):
        source = base_colour_source(material)
        textured.append(isinstance(source, bpy.types.Image))
        if textured[-1]:
            copy = source.copy()
            copy.scale(inner, inner)
            block = numpy.empty(inner * inner * 4, numpy.float32)
            copy.pixels.foreach_get(block)
            bpy.data.images.remove(copy)
            block = block.reshape(inner, inner, 4)
            if source.is_float:
                block[..., :3] = numpy.where(block[..., :3] <= 0.0031308, block[..., :3] * 12.92,
                                             1.055 * numpy.power(numpy.clip(block[..., :3], 0, None), 1 / 2.4) - 0.055)
        else:
            block = numpy.empty((inner, inner, 4), numpy.float32)
            block[...] = [*(srgb_from_linear(channel) for channel in source[:3]), 1.0]
        block[..., 3] = 1.0
        row, column = divmod(index, columns)
        canvas[row * cell:(row + 1) * cell, column * cell:(column + 1) * cell] = numpy.pad(
            numpy.clip(block, 0, 1), ((margin, margin), (margin, margin), (0, 0)), mode="edge")
    atlas = bpy.data.images.new("Mixamo atlas", size, size)
    atlas.pixels.foreach_set(canvas.ravel())
    atlas_path = staging / "atlas-source.jpg"
    atlas.file_format = "JPEG"
    atlas.save(filepath=str(atlas_path), quality=92)
    bpy.data.images.remove(atlas)
    atlas = bpy.data.images.load(str(atlas_path))
    combined = bpy.data.materials.new(ATLAS_MATERIAL)
    combined.use_nodes = True
    texture = combined.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = atlas
    combined.node_tree.links.new(texture.outputs["Color"], combined.node_tree.nodes["Principled BSDF"].inputs["Base Color"])

    for obj in meshes:
        mesh = obj.data
        layer = next((uv for uv in mesh.uv_layers if uv.active_render), None) or mesh.uv_layers.active or mesh.uv_layers.new()
        mesh.uv_layers.active = layer
        layer.active_render = True
        slots = [materials.index(slot.material) for slot in obj.material_slots] or [materials.index(None)]
        uvs = layer.data
        for polygon in mesh.polygons:
            index = slots[min(polygon.material_index, len(slots) - 1)]
            row, column = divmod(index, columns)
            loops = list(polygon.loop_indices)
            if textured[index]:
                points = [uvs[loop].uv.copy() for loop in loops]
                # A face in a neighbouring UV tile (such as an Unreal UDIM) samples the same wrapped image.
                shift = Vector((math.floor(sum(p.x for p in points) / len(points)),
                                math.floor(sum(p.y for p in points) / len(points))))
                points = [p - shift for p in points]
                if any(not (-0.002 <= value <= 1.002) for p in points for value in p):
                    raise ValueError(f"{obj.name}: {materials[index].name} repeats its texture across a face. "
                                     "Bake it to a single 0-1 image before making the Mixamo archive.")
            else:
                points = [Vector((0.5, 0.5))] * len(loops)
            for loop, point in zip(loops, points):
                uvs[loop].uv = ((column * cell + margin + min(max(point.x, 0.0), 1.0) * inner) / size,
                                (row * cell + margin + min(max(point.y, 0.0), 1.0) * inner) / size)
        mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
        mesh.materials.clear()
        mesh.materials.append(combined)
    print(f"Packed {len(materials)} materials into one {size}px Mixamo texture atlas.")


def plain_mtl(path):
    """Write the single material as a plain diffuse-textured one, the form Mixamo's viewer displays."""
    lines = path.read_text(encoding="utf-8").splitlines()
    names = [line.split(None, 1)[1] for line in lines if line.startswith("newmtl ")]
    textures = [line.split()[-1] for line in lines if line.startswith("map_Kd ")]
    if len(names) == 1 and len(textures) == 1:
        path.write_text(f"newmtl {names[0]}\nKa 0.2 0.2 0.2\nKd 1 1 1\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {textures[0]}\n",
                        encoding="utf-8")


def weld_obj_positions(path):
    """Mixamo derives skin weights from surface connectivity, so touching faces must share vertices or they tear apart
    when the rig moves. Imported glTF meshes keep a separate vertex for every UV and normal split. OBJ stores UVs and
    normals per corner, so sharing coincident positions changes nothing else about the surface."""
    lines = path.read_text(encoding="utf-8").splitlines()
    unique, remap, kept = {}, [], []
    for line in lines:
        if line.startswith("v "):
            key = tuple(float(value) for value in line.split()[1:4])
            if key not in unique:
                unique[key] = len(unique) + 1
                kept.append(line)
            remap.append(unique[key])

    def shared(token):
        parts = token.split("/")
        index = int(parts[0])
        parts[0] = str(remap[index - 1 if index > 0 else len(remap) + index])
        return "/".join(parts)

    output = []
    for line in lines:
        if line.startswith("v "):
            output.extend(kept)
            kept = []
        elif line.startswith(("f ", "l ")):
            kind, *tokens = line.split()
            output.append(" ".join([kind, *map(shared, tokens)]))
        else:
            output.append(line)
    path.write_text("\n".join(output) + "\n", encoding="utf-8")
    return len(remap), len(unique)


def make_mixamo_package(args):
    objects = load_objects(args.character, opening=True)
    meshes = character_meshes(objects, args.mesh)
    rig = pick_rig(objects, args.rig, required=args.rigged_fbx)
    archive = args.out.with_suffix(".zip")
    fbx = args.out.with_suffix(".fbx")
    fresh_outputs(archive, *([fbx] if args.rigged_fbx else []))
    if args.pose_frame is not None:
        bpy.context.scene.frame_set(args.pose_frame)
    elif rig:
        rig.data.pose_position = "REST"
    bpy.context.view_layer.update()

    with TemporaryDirectory(prefix="furnace-mixamo-") as folder:
        staging = Path(folder)
        if args.rigged_fbx:
            select_objects([rig, *meshes])
            rig_export = staging / fbx.name
            require_finished(bpy.ops.export_scene.fbx(
                filepath=str(rig_export), use_selection=True, object_types={"ARMATURE", "MESH"},
                bake_anim=False, add_leaf_bones=False, path_mode="COPY", embed_textures=True,
            ), rig_export)

        depsgraph = bpy.context.evaluated_depsgraph_get()
        standins = []
        heading = Matrix.Rotation(math.radians(args.yaw), 4, "Z")
        for obj in meshes:
            evaluated = obj.evaluated_get(depsgraph)
            geometry = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
            geometry.transform(heading @ evaluated.matrix_world)
            standin = bpy.data.objects.new(obj.name + " upload", geometry)
            bpy.context.collection.objects.link(standin)
            standins.append(standin)
        points = [vertex.co for obj in standins for vertex in obj.data.vertices]
        if not points:
            raise ValueError("The character has no vertices to export.")
        low = [min(point[axis] for point in points) for axis in range(3)]
        high = [max(point[axis] for point in points) for axis in range(3)]
        height = high[2] - low[2]
        if height < 0.01:
            raise ValueError("The character needs to stand upright along Blender's Z axis.")
        center = Vector(((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]))
        transform = Matrix.Scale(args.height / height, 4) @ Matrix.Translation(-center)
        for obj in standins:
            obj.data.transform(transform)
        combine_materials(standins, staging)
        stage_texture_files(standins, staging)
        select_objects(standins)
        mesh_path = staging / "character.obj"
        require_finished(bpy.ops.wm.obj_export(
            filepath=str(mesh_path), export_selected_objects=True, forward_axis="NEGATIVE_Z", up_axis="Y",
            path_mode="STRIP", export_materials=True, export_pbr_extensions=False,
        ), mesh_path)
        exported, welded = weld_obj_positions(mesh_path)
        print(f"Shared coincident vertices for Mixamo: {exported} ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¾ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ {welded}")
        mtl = mesh_path.with_suffix(".mtl")
        # OBJ only needs the images its MTL references. Keep every path relative to the ZIP root.
        entries = [mesh_path]
        if mtl.is_file():
            plain_mtl(mtl)
            entries.append(mtl)
            for line in mtl.read_text(encoding="utf-8").splitlines():
                if line.startswith(("map_", "bump ", "norm ", "disp ", "decal ", "refl ")):
                    texture = staging / line.split()[-1]
                    if texture.parent != staging or not texture.is_file():
                        raise ValueError(f"The OBJ material references a missing texture: {texture.name}")
                    if texture not in entries:
                        entries.append(texture)
        staged_zip = staging / archive.name
        with ZipFile(staged_zip, "w", compression=ZIP_DEFLATED) as bundle:
            for entry in entries:
                bundle.write(entry, entry.name)
        shutil.copyfile(staged_zip, archive)
        if args.rigged_fbx:
            shutil.copyfile(rig_export, fbx)
    print(f"Mixamo auto-rig archive: {archive}")
    if args.rigged_fbx:
        print(f"Rigged FBX for direct upload: {fbx}")


ALIASES = {
    "hips": ("hips", "pelvis", "hip"), "spine": ("spine", "spine01"),
    "chest": ("chest", "spine2", "spine03", "spine02", "spine1"),
    "neck": ("neck", "neck01"), "head": ("head",),
}
for side, long in (("l", "left"), ("r", "right")):
    for role, basics in {
        "clavicle": ("clavicle", "shoulder"), "upper_arm": ("upperarm", "arm"),
        "forearm": ("forearm", "lowerarm"), "hand": ("hand", "wrist"),
        "thigh": ("thigh", "upleg", "upperleg"), "shin": ("shin", "calf", "leg", "lowerleg"),
        "foot": ("foot", "ankle"), "toe": ("toe", "toebase", "ball"),
    }.items():
        ALIASES[f"{role}.{side}"] = tuple(alias for name in basics for alias in (name + side, long + name))

REQUIRED = {"hips", "head"} | {f"{part}.{side}" for side in "lr" for part in (
    "upper_arm", "forearm", "hand", "thigh", "shin", "foot",
)}
AIM = {f"{parent}.{side}": f"{child}.{side}" for side in "lr" for parent, child in (
    ("upper_arm", "forearm"), ("forearm", "hand"), ("thigh", "shin"), ("shin", "foot"),
)}


def bone_map(rig, explicit):
    def normal(name):
        key = re.sub(r"[^a-z0-9]", "", name.rsplit(":", 1)[-1].lower())
        return re.sub(r"^(?:mixamorig\d*|ccbase)", "", key)

    by_name = {normal(bone.name): bone for bone in rig.data.bones}
    bones = {}
    for role, aliases in ALIASES.items():
        match = next((by_name[name] for name in aliases if name in by_name), None)
        if match:
            bones[role] = match
    for role, name in explicit.items():
        if role not in ALIASES or name not in rig.data.bones:
            raise ValueError(f"{rig.name}: unknown mapping {role} ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Â ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¾ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ {name}.")
        bones[role] = rig.data.bones[name]
    missing = REQUIRED.difference(bones)
    if missing:
        raise ValueError(f"{rig.name} is missing {', '.join(sorted(missing))}. Supply a bone-name map.")
    if len(set(bones.values())) != len(bones):
        raise ValueError(f"{rig.name} assigns a bone to multiple roles.")
    return bones


def body_basis(rig, bones):
    up = Vector((0, 0, 1))
    shoulders = bones["upper_arm.l"].head_local - bones["upper_arm.r"].head_local
    side = rig.matrix_world.to_3x3() @ shoulders
    side.z = 0
    if side.length < 0.001:
        raise ValueError(f"{rig.name} needs an upright neutral rest pose.")
    side.normalize()
    return Matrix((side, up.cross(side), up)).transposed().to_quaternion()


def assign_action(rig, action):
    animation = rig.animation_data_create()
    animation.action = action
    if action and not animation.action_slot:
        if len(action.slots) != 1:
            raise ValueError(f"The take {action.name} needs one armature action slot.")
        animation.action_slot = action.slots[0]
    return animation


def choose_take(rig, imported, take):
    animation = rig.animation_data
    choices = set()
    if animation:
        if animation.action:
            choices.add(animation.action)
        choices.update(strip.action for track in animation.nla_tracks for strip in track.strips if strip.action)
    if not choices:
        choices.update(imported)
    if take:
        choices = {action for action in choices if action.name == take or re.sub(r"\.\d{3}$", "", action.name) == take}
    if len(choices) != 1:
        names = ", ".join(sorted(action.name for action in choices)) or "none"
        raise ValueError(f"Choose a single animation take with 'take'. Available matches: {names}.")
    return choices.pop()


def set_scene_frame(scene, frame):
    base = math.floor(frame)
    scene.frame_set(base, subframe=frame - base)


def bake_clip(target, target_bones, source, source_bones, take, name, fps, root_motion, oversample=1, in_place=False,
              hips_scale="torso", foot_ik=False, ankle_lifts=None, path_driven=False):
    scene = bpy.context.scene
    source_animation = assign_action(source, take)
    source_animation.use_nla = False
    start, end = take.frame_range
    if end <= start:
        raise ValueError(f"{take.name} has no animated frame range.")
    source_fps = scene.render.fps / scene.render.fps_base
    steps = max(1, round((end - start) / source_fps * fps / oversample)) * oversample

    set_scene_frame(scene, start)
    source_world = source.matrix_world.copy()
    target_world = target.matrix_world.copy()
    world_offset = body_basis(target, target_bones) @ body_basis(source, source_bones).inverted()
    axes = target_world.to_quaternion().inverted() @ world_offset @ source_world.to_quaternion()
    source_height = (source_world.to_3x3() @ (source_bones["head"].head_local - source_bones["hips"].head_local)).length
    target_height = (target_world.to_3x3() @ (target_bones["head"].head_local - target_bones["hips"].head_local)).length
    if min(source_height, target_height) < 0.001:
        raise ValueError("The pelvis and head must be separated in the rest pose.")
    translation_scale = target_height / source_height
    if hips_scale == "legs":
        # Locomotion scales the hips by leg length, so the hips rise and fall by what the planted foot allows.
        def leg(rig, bones):
            world = rig.matrix_world.to_3x3()
            return sum((world @ (bones["hips"].head_local - bones[f"foot.{side}"].head_local)).z for side in "lr") / 2

        source_leg, target_leg = leg(source, source_bones), leg(target, target_bones)
        if min(source_leg, target_leg) < 0.001:
            raise ValueError("The feet must hang below the pelvis in the rest pose.")
        translation_scale = target_leg / source_leg
    elif hips_scale != "torso":
        raise ValueError(f"{name}: hipsScale is torso or legs.")
    source_pelvis = source.pose.bones[source_bones["hips"].name]
    set_scene_frame(scene, end)
    pelvis_end = source.matrix_world @ source_pelvis.head
    set_scene_frame(scene, start)
    pelvis_start = source_world @ source_pelvis.head
    pelvis_rest = source_world @ source_bones["hips"].head_local
    # A looping locomotion take keeps its sway and bob but not its straight-line travel, so it plays in place and its
    # last frame meets its first. The game moves the character instead.
    path_travel = world_offset @ (pelvis_end - pelvis_start)
    travel = path_travel.copy()
    travel.z = 0
    if in_place and travel.length > 1e-6:
        # The shoulders set the body's heading, but a cycle must travel straight along the mesh's own forward axis
        # (-Y, the way the game faces it), or its planted feet creep sideways under a member walking straight ahead.
        forward = Vector((0, -1, 0))
        turn = Quaternion((0, 0, 1), math.atan2(travel.cross(forward).z, travel.dot(forward)))
        world_offset = turn @ world_offset
        axes = target_world.to_quaternion().inverted() @ world_offset @ source_world.to_quaternion()
        travel = turn @ travel

    # Feet are placed from where the source's own keys put them. Between keys each joint is interpolated on its own,
    # which swings a planted foot a few centimetres back and forth; a curve through the keyed foot positions does not.
    keys = range(math.ceil(start - 1e-6), math.floor(end + 1e-6) + 1)
    loop = pelvis_end - pelvis_start
    loop.z = 0
    foot_tracks = {}
    if foot_ik or in_place:
        for role in (f"{part}.{side}" for part in ("foot", "toe") for side in "lr"):
            if role in source_bones:
                pose_bone = source.pose.bones[source_bones[role].name]
                positions = {}
                for frame in keys:
                    scene.frame_set(frame)
                    positions[frame] = (source.matrix_world @ pose_bone.head).copy()
                foot_tracks[pose_bone.name] = positions
        set_scene_frame(scene, start)

    def source_point(pose_bone, time):
        """World position of a source foot bone at a sub-frame time, on a Catmull-Rom curve through its keyed positions.
        A looping take continues across its seam, shifted by a loop's travel."""
        positions = foot_tracks.get(pose_bone.name)
        if positions is None or len(keys) < 2:
            return source.matrix_world @ pose_bone.head
        first, last = keys[0], keys[-1]

        def at(frame):
            if frame < first:
                return at(frame + last - first) - loop if in_place else positions[first]
            if frame > last:
                return at(frame - last + first) + loop if in_place else positions[last]
            return positions[frame]

        base = min(max(math.floor(time), first), last - 1)
        u = time - base
        p0, p1, p2, p3 = (at(base + offset) for offset in (-1, 0, 1, 2))
        return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)

    shared = target_bones.keys() & source_bones.keys()
    corrections = {}
    for role, child in AIM.items():
        if role in shared and child in shared:
            source_axis = source_bones[child].head_local - source_bones[role].head_local
            target_axis = target_bones[child].head_local - target_bones[role].head_local
            if min(source_axis.length, target_axis.length) > 0.0001:
                corrections[role] = target_axis.rotation_difference(axes @ source_axis)
    for side in "lr":
        if f"forearm.{side}" in corrections:
            corrections[f"hand.{side}"] = corrections[f"forearm.{side}"]
    roles = {target_bones[role].name: role for role in shared}
    default_rotation = Quaternion()
    baked = bpy.data.actions.new(name)
    baked.use_fake_user = True
    baked.slots.new("OBJECT", target.name)
    target_animation = assign_action(target, baked)
    target_animation.use_nla = False
    order = sorted(target.pose.bones, key=lambda pose: len(pose.parent_recursive))
    for pose in order:
        pose.matrix_basis = Matrix.Identity(4)
    previous = {}
    inverse_axes = axes.inverted()
    to_target_units = target_world.to_3x3().inverted()

    foot_parts = [part for part in ("toe", "foot") if all(f"{part}.{side}" in source_bones for side in "lr")]
    foot_heights = []
    legs, ik_shortfall = {}, 0.0
    if foot_ik:
        # Each ankle keeps the source ankle's offset from the pelvis, measured from the rest pose and scaled like the hips.
        # Two-bone IK in the plane of the retargeted knee then places the thigh and shin, so differently proportioned
        # legs still plant and clear the floor where the source's do. Feet and toes keep their retargeted rotations.
        for side in "lr":
            thigh, shin, foot = (target_bones[f"{part}.{side}"] for part in ("thigh", "shin", "foot"))
            if thigh.parent != target_bones["hips"] or shin.parent != thigh or foot.parent != shin:
                raise ValueError(f"{target.name}: plantFeet needs hips > thigh > shin > foot chains.")
            legs[thigh.name] = {
                "side": side, "shin": shin.name,
                "upper": thigh.matrix_local.to_3x3().inverted() @ (shin.head_local - thigh.head_local),
                "lower": shin.matrix_local.to_3x3().inverted() @ (foot.head_local - shin.head_local),
                "rest": foot.head_local - target_bones["hips"].head_local,
                "source_rest": source_world @ source_bones[f"foot.{side}"].head_local - pelvis_rest,
                "source_foot": source.pose.bones[source_bones[f"foot.{side}"].name],
            }
            if f"toe.{side}" in target_bones and f"toe.{side}" in source_bones:
                # While the source's ball of the foot is down, the foot pivots on it: place the ankle so the rig's own
                # ball follows the source's, or a larger foot slides as the heel rises.
                toe = target_bones[f"toe.{side}"]
                source_toe = source.pose.bones[source_bones[f"toe.{side}"].name]
                balls = []
                for sample in range(steps + 1):
                    balls.append(source_point(source_toe, start + (end - start) * sample / steps))
                lows = [ball.z for ball in balls]
                band = BALL_BAND * (pelvis_rest - source_world @ source_bones[f"foot.{side}"].head_local).z
                # Where the source's ball of the foot stands still on the ground, including while it rises as the foot
                # rolls onto its toes. A looping take's plants are repeated one loop back, across the seam.
                step_seconds = (end - start) / source_fps / steps
                still = BALL_STILL * (pelvis_end - pelvis_start).xy.length / (step_seconds * steps)
                plants = []
                for sample, ball in enumerate(balls):
                    before, after = balls[max(0, sample - 1)], balls[min(steps, sample + 1)]
                    speed = (after - before).xy.length / (step_seconds * (min(steps, sample + 1) - max(0, sample - 1)))
                    if speed <= still and ball.z < min(lows) + BALL_ROLL * band:
                        plants.append((sample, ball.xy))
                if in_place:
                    plants += [(sample - steps, ball - (pelvis_end - pelvis_start).xy) for sample, ball in plants]
                # The foot leaves its ball once the source's ball has risen, but not before it has moved off the spot it
                # stood on: a larger foot rolling onto its toes would otherwise slide forward along the floor. It lets go
                # over BALL_RELEASE seconds, as a foot larger or smaller than the source's swings its ankle well away
                # from where the source's ankle would put it.
                raised = []
                for sample, ball in enumerate(balls):
                    lift = min(1.0, max(0.0, (ball.z - min(lows)) / band))
                    stood = [spot for planted, spot in plants if planted <= sample]
                    if stood:
                        lift = min(lift, min((ball.xy - spot).length for spot in stood) / band)
                    raised.append(lift)
                release, cycle, rate = raised[:], steps if in_place else steps + 1, step_seconds / BALL_RELEASE
                for sample in [*range(cycle)] * (2 if in_place else 1):
                    if sample or in_place:
                        release[sample] = min(raised[sample], release[sample - 1 if sample else cycle - 1] + rate)
                if in_place:
                    release[steps] = release[0]
                legs[thigh.name].update({
                    "foot": foot, "ball_local": foot.matrix_local.to_3x3().inverted() @ (toe.head_local - foot.head_local),
                    "ball_rest": toe.head_local - target_bones["hips"].head_local, "source_ball": source_toe,
                    "source_ball_rest": source_world @ source_bones[f"toe.{side}"].head_local - pelvis_rest,
                    "release": release,
                })
        set_scene_frame(scene, start)
    for step in range(steps + 1):
        time = start + (end - start) * step / steps
        set_scene_frame(scene, time)
        if in_place:
            foot_heights.append({side: [source_point(source.pose.bones[source_bones[f"{part}.{side}"].name], time).z
                                        for part in foot_parts] for side in "lr"})
        source_actor_turn = source_world.to_quaternion().inverted() @ source.matrix_world.to_quaternion()
        world_hip = world_offset @ (source.matrix_world @ source_pelvis.head - pelvis_start)
        if path_driven:
            # The capsule follows the authored ladder or ledge while the take preserves its weight shifts.
            world_hip -= path_travel * (step / steps)
        else:
            if not root_motion:
                world_hip.x = world_hip.y = 0
            elif in_place:
                world_hip -= travel * (step / steps)
            world_hip.z += (world_offset @ (pelvis_start - pelvis_rest)).z
        hip = to_target_units @ world_hip * translation_scale
        frame = step + 1
        parent_poses, solved = {}, {}

        def retargeted(bone):
            role = roles[bone.name]
            source_bone = source_bones[role]
            source_pose = source.pose.bones[source_bone.name]
            delta = source_actor_turn @ source_pose.matrix.to_quaternion() @ source_bone.matrix_local.to_quaternion().inverted()
            return axes @ delta @ inverse_axes @ corrections.get(role, default_rotation) @ bone.matrix_local.to_quaternion()

        for pose in order:
            bone = pose.bone
            parent = {"parent_matrix": parent_poses[bone.parent.name], "parent_matrix_local": bone.parent.matrix_local} if bone.parent else {}
            rest = bone.convert_local_to_pose(Matrix.Identity(4), bone.matrix_local, **parent)
            role = roles.get(pose.name)
            if not role:
                parent_poses[pose.name] = rest
                continue
            rotation = solved.pop(pose.name, None) or retargeted(bone)
            leg = legs.get(pose.name)
            if leg:
                shin = target.data.bones[leg["shin"]]
                shin_rotation = retargeted(shin)
                hip_joint = rest.translation
                knee = hip_joint + rotation @ leg["upper"]
                world_pelvis = source.matrix_world @ source_pelvis.head
                offset = (source_point(leg["source_foot"], time) - world_pelvis) - leg["source_rest"]
                ankle = parent_poses[target_bones["hips"].name].translation + leg["rest"] \
                    + to_target_units @ (world_offset @ offset) * translation_scale
                if "ball_local" in leg:
                    source_ball = source_point(leg["source_ball"], time)
                    ball = parent_poses[target_bones["hips"].name].translation + leg["ball_rest"] \
                        + to_target_units @ (world_offset @ (source_ball - world_pelvis - leg["source_ball_rest"])) * translation_scale
                    pivot = ball - retargeted(leg["foot"]) @ leg["ball_local"]
                    raised = leg["release"][step]
                    ankle = pivot.lerp(ankle, raised * raised * (3 - 2 * raised))
                if ankle_lifts:
                    ankle += to_target_units @ Vector((0, 0, ankle_lifts[step][leg["side"]]))
                upper, lower = leg["upper"].length, leg["lower"].length
                reach = ankle - hip_joint
                distance = min(max(reach.length, abs(upper - lower) + 1e-5), (upper + lower) * 0.9999)
                ik_shortfall = max(ik_shortfall, reach.length - distance)
                along = reach.normalized()
                bend = knee - hip_joint
                bend -= along * bend.dot(along)
                if bend.length < 1e-6:
                    bend = rotation @ Vector((0, 0, 1))
                    bend -= along * bend.dot(along)
                bend.normalize()
                cosine = (upper * upper + distance * distance - lower * lower) / (2 * upper * distance)
                new_knee = hip_joint + (along * cosine + bend * math.sqrt(max(0.0, 1 - cosine * cosine))) * upper
                rotation = (knee - hip_joint).rotation_difference(new_knee - hip_joint) @ rotation
                shin_direction = shin_rotation @ leg["lower"]
                solved[shin.name] = shin_direction.rotation_difference(hip_joint + along * distance - new_knee) @ shin_rotation
            desired = rotation.to_matrix().to_4x4()
            desired.translation = rest.translation + hip if role == "hips" else rest.translation
            parent_poses[pose.name] = desired
            local = bone.convert_local_to_pose(desired, bone.matrix_local, invert=True, **parent)
            pose.rotation_mode = "QUATERNION"
            quaternion = local.to_quaternion()
            if pose.name in previous:
                quaternion.make_compatible(previous[pose.name])
            previous[pose.name] = quaternion.copy()
            pose.rotation_quaternion = quaternion
            pose.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=pose.name)
            if role == "hips":
                pose.location = local.translation
                pose.keyframe_insert(data_path="location", frame=frame, group=pose.name)
    for layer in baked.layers:
        for strip in layer.strips:
            bag = strip.channelbag(target_animation.action_slot)
            if bag:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"
    info = {"name": name, "frames": steps + 1, "seconds": steps / fps, "mappedBones": len(roles)}
    if root_motion:
        info["travelMetres"] = travel.length * translation_scale
    if path_driven:
        info["sourceTravelMetres"] = [round(float(value * translation_scale), 4) for value in path_travel]
    if legs:
        info["footIkShortfallCm"] = round(ik_shortfall * 100, 2)
        info["travelDirection"] = travel.normalized() if travel.length > 1e-6 else None
    if in_place:
        # A source foot is planted while its ankle or ball is within 2% of the leg of its lowest height in the take.
        reach = 0.02 * sum((source_world @ source_bones["hips"].head_local - source_world @ source_bones[f"foot.{side}"].head_local).z
                           for side in "lr") / 2
        lowest = {side: [min(sample[side][i] for sample in foot_heights) for i in range(len(foot_parts))] for side in "lr"}
        info["footContacts"] = [[side for side in "lr" if any(height < low + reach for height, low in zip(sample[side], lowest[side]))]
                                for sample in foot_heights]
    return baked, info


FOOT_CLEARANCE = 0.003
BALL_BAND = 0.03  # of the leg: how far the source's ball of the foot rises before the ankle stops pivoting on it
BALL_STILL = 0.1  # of the take's travel speed: a source ball moving slower than this is standing on the ground
BALL_ROLL = 3     # bands: how high a standing source ball may rise as the foot rolls onto its toes
BALL_RELEASE = 0.2  # seconds a foot takes to stop pivoting on its ball once the source's ball has left the ground


class Soles:
    """The lowest skinned point of each leg: vertices whose strongest weight is a left or right leg, foot or toe bone
    (or a floor helper of one). Thick shins can reach lower than the sole when the foot tilts."""
    SIDES = {"l": "left", "r": "right"}

    def __init__(self, target, meshes):
        self.target, self.feet = target, []
        for mesh in meshes:
            groups = {group.index: group.name.lower() for group in mesh.vertex_groups}
            picks = {side: [] for side in self.SIDES}
            for vertex in mesh.data.vertices:
                if vertex.groups:
                    name = groups[max(vertex.groups, key=lambda item: item.weight).group]
                    for side, long in self.SIDES.items():
                        if long in name and ("foot" in name or "toe" in name or "leg" in name):
                            picks[side].append(vertex.index)
            self.feet.append((mesh, picks))
        if not all(any(picks[side] for _, picks in self.feet) for side in self.SIDES):
            raise ValueError("plantFeet needs mesh vertices weighted to the left and right legs.")
        self.target.data.pose_position = "REST"
        bpy.context.scene.frame_set(1)
        self.floor = min(self.now().values()) + FOOT_CLEARANCE
        self.target.data.pose_position = "POSE"

    def now(self):
        depsgraph = bpy.context.evaluated_depsgraph_get()
        low = {side: math.inf for side in self.SIDES}
        for mesh, picks in self.feet:
            evaluated = mesh.evaluated_get(depsgraph)
            data = evaluated.to_mesh()
            world = evaluated.matrix_world
            for side, indices in picks.items():
                if indices:
                    low[side] = min(low[side], min((world @ data.vertices[i].co).z for i in indices))
            evaluated.to_mesh_clear()
        return low

    def take(self, frames, bones=None):
        lows, ankles = [], []
        for frame in range(1, frames + 1):
            bpy.context.scene.frame_set(frame)
            lows.append(self.now())
            if bones:
                ankles.append({side: self.target.matrix_world @ self.target.pose.bones[bones[f"foot.{side}"].name].head
                               for side in self.SIDES})
        return (lows, ankles) if bones else lows


SWING_CLEARANCE = 0.025  # of the hips' rest height, at mid-swing
LOCOMOTION_RATE = 100  # keys a second for plantFeet cycles


def ankle_lifts(soles, frames, target_bones, forward):
    """How far to raise each ankle so no sole goes below the floor and a swinging foot clears it, by up to
    SWING_CLEARANCE of the hips' height in mid-swing. A rig whose feet are larger than the source's otherwise digs its
    toes in as the foot rolls off the floor and drags them through the swing."""
    lows, ankles = soles.take(frames, target_bones)
    cycle = frames - 1  # The last frame repeats the first.
    hips = soles.target.matrix_world @ target_bones["hips"].head_local
    clearance = SWING_CLEARANCE * (hips.z - soles.floor)
    lifts = [{side: max(0.0, soles.floor - low[side]) for side in soles.SIDES} for low in lows]
    for side in soles.SIDES:
        # In an in-place take a swinging foot moves forward; a planted one moves back.
        swinging = [(ankles[(i + 1) % cycle][side] - ankles[i - 1][side]).dot(forward) > 0 for i in range(cycle)]
        if all(swinging) or not any(swinging):
            continue
        begin = next(i for i in range(cycle) if swinging[i] and not swinging[i - 1])
        index = begin
        while True:
            run = []
            while swinging[index % cycle]:
                run.append(index % cycle)
                index += 1
            for order, frame in enumerate(run):
                wanted = soles.floor + clearance * math.sin(math.pi * (order + 0.5) / len(run))
                lifts[frame][side] = max(lifts[frame][side], wanted - lows[frame][side])
            while not swinging[index % cycle]:
                index += 1
            if index % cycle == begin:
                break
    lifts[cycle] = lifts[0] = {side: max(lifts[0][side], lifts[cycle][side]) for side in soles.SIDES}
    return lifts


def plant_feet(target, soles, target_bones, contacts):
    """Raise or lower the hips of an in-place locomotion take so each planted sole rests FOOT_CLEARANCE above the floor.
    Between plants (a run's flight) the correction is interpolated around the loop, and no sole is left below the floor."""
    sides, floor = soles.SIDES, soles.floor
    lows = soles.take(len(contacts))
    count = len(lows)
    shifts = [floor - min(low[side] for side in planted) if planted else None for low, planted in zip(lows, contacts)]
    known = [index for index in range(count - 1) if shifts[index] is not None]
    if not known:
        raise ValueError("plantFeet found no planted foot in the source take.")
    cycle = count - 1  # The last frame repeats the first.
    for index in range(cycle):
        if shifts[index] is None:
            before = max((k for k in known if k < index), default=known[-1] - cycle)
            after = min((k for k in known if k > index), default=known[0] + cycle)
            blend = (index - before) / (after - before)
            shifts[index] = shifts[before % cycle] * (1 - blend) + shifts[after % cycle] * blend
    shifts[cycle] = shifts[0]
    shifts = [max(shift, floor - min(low.values())) for shift, low in zip(shifts, lows)]
    shifts[cycle] = max(shifts[0], shifts[cycle])
    shifts[0] = shifts[cycle]

    shift_hips(target, target_bones, shifts)
    return {"floorShiftCm": [round(min(shifts) * 100, 2), round(max(shifts) * 100, 2)],
            "plantedFrames": {side: sum(side in planted for planted in contacts) for side in sides}}


def shift_hips(target, target_bones, shifts):
    """Move the hips keys of the target's current action up by shifts[frame - 1] metres in world space."""
    hips = target.pose.bones[target_bones["hips"].name]
    to_local = hips.bone.matrix_local.to_3x3().inverted() @ target.matrix_world.to_3x3().inverted()
    animation = target.animation_data
    bag = next(strip.channelbag(animation.action_slot) for layer in animation.action.layers for strip in layer.strips)
    path = f'pose.bones["{hips.name}"].location'
    for frame, shift in enumerate(shifts, 1):
        delta = to_local @ Vector((0, 0, shift))
        for axis in range(3):
            curve = bag.fcurves.find(path, index=axis)
            point = next(point for point in curve.keyframe_points if abs(point.co.x - frame) < 1e-3)
            point.co.y += delta[axis]
            point.handle_left.y += delta[axis]
            point.handle_right.y += delta[axis]
    for axis in range(3):
        bag.fcurves.find(path, index=axis).update()


def lift_body_clear(target, target_bones, meshes, floor, frames):
    """Raise the hips on any frame where some other part of the body (a hem, a tail, low-slung skin) dips below the
    floor during a locomotion take, easing the lift in over the neighbouring frames."""
    scene = bpy.context.scene
    deficits = []
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        low = math.inf
        for mesh in meshes:
            evaluated = mesh.evaluated_get(depsgraph)
            data = evaluated.to_mesh()
            low = min(low, min((evaluated.matrix_world @ vertex.co).z for vertex in data.vertices))
            evaluated.to_mesh_clear()
        deficits.append(max(0.0, floor - low))
    cycle = frames - 1
    shifts = [max(deficits[i], 0.5 * deficits[(i - 1) % cycle], 0.5 * deficits[(i + 1) % cycle]) for i in range(cycle)]
    shifts.append(shifts[0])
    if max(shifts) > 0:
        shift_hips(target, target_bones, shifts)
    return round(max(shifts) * 100, 2)


HANG_COLLIDERS = (
    ("hips", "neck", ("hips", "spine", "chest")),
    *((f"thigh.{side}", f"shin.{side}", (f"thigh.{side}",)) for side in "lr"),
    *((f"shin.{side}", f"foot.{side}", (f"shin.{side}",)) for side in "lr"),
)
HANG_STIFFNESS, HANG_DAMPING, HANG_SUBSTEPS, HANG_MAX_SWING = 0.012, 0.1, 4, math.radians(120)


def closest_on_segment(point, start, end):
    span = end - start
    if span.length_squared < 1e-12:
        return start.copy()
    return start + span * max(0.0, min(1.0, (point - start).dot(span) / span.length_squared))


def prepare_hanging(target, target_bones, meshes, chains):
    """Describe bone chains (a cape, braid or skirt) that hang under gravity instead of staying locked to their parent,
    and the torso and leg capsules they stay outside. A capsule is never closer to the chain than it is at rest."""
    if not chains:
        return None
    mapped = {bone.name for bone in target_bones.values()}
    to_rig = target.matrix_world.inverted()
    up = (to_rig.to_3x3() @ Vector((0, 0, 1))).normalized()
    dominant = []
    for mesh in meshes:
        groups = {group.index: group.name for group in mesh.vertex_groups}
        to_local = to_rig @ mesh.matrix_world
        dominant.extend((to_local @ vertex.co, groups[max(vertex.groups, key=lambda item: item.weight).group])
                        for vertex in mesh.data.vertices if vertex.groups)
    colliders, torso = [], False
    for start_role, end_role, roles in HANG_COLLIDERS:
        end_role = end_role if end_role in target_bones else "head"
        if start_role not in target_bones or end_role not in target_bones:
            continue
        start, end = target_bones[start_role].head_local, target_bones[end_role].head_local
        names = {target_bones[role].name for role in roles if role in target_bones}
        distances = sorted((point - closest_on_segment(point, start, end)).length for point, name in dominant if name in names)
        if distances:
            torso = torso or start_role == "hips"
            colliders.append((target_bones[start_role].name, target_bones[end_role].name, distances[len(distances) // 2], start, end))
    setups = []
    for entry in chains:
        # A chain is a list of bone names, or {"bones": [...], "hang": 0-1, "swing": degrees, "floor": true} to tune it.
        options = entry if isinstance(entry, dict) else {"bones": entry}
        names = options.get("bones") or []
        hang, swing = options.get("hang"), options.get("swing", math.degrees(HANG_MAX_SWING))
        if hang is not None and not 0 <= hang <= 1 or not 0 < swing <= 180:
            raise ValueError(f"hangingChains: {names} needs a hang from 0 to 1 and a swing from 1 to 180 degrees.")
        if not names or any(name not in target.data.bones for name in names):
            raise ValueError(f"hangingChains: {names} names a bone the character does not have.")
        bones = [target.data.bones[name] for name in names]
        if not bones[0].parent or any(bone.name in mapped for bone in bones) or any(
                bone.parent != previous for previous, bone in zip(bones, bones[1:])):
            raise ValueError(f"hangingChains: {names} must be a parent-to-child chain of bones that body motion does not drive.")
        rest = [bone.head_local.copy() for bone in bones] + [bones[-1].tail_local.copy()]
        # A body part is no thicker than the chain's closest rest distance to it, and each probe may come no closer
        # to it than at rest, so the standing pose is never pushed.
        reach = [min(radius, min((point - closest_on_segment(point, start, end)).length for point in rest[1:]) - 0.01)
                 for _, _, radius, start, end in colliders]
        segments = []
        for index, (start, end) in enumerate(zip(rest, rest[1:])):
            probes = (0.5, 1.0)
            limits = []
            for fraction in probes:
                point = start + (end - start) * fraction
                row = []
                for (_, _, _, collider_start, collider_end), thickness in zip(colliders, reach):
                    limit = min(thickness, (point - closest_on_segment(point, collider_start, collider_end)).length - 0.01)
                    row.append(limit if limit > 0.005 else None)
                limits.append(row)
            segments.append({
                "length": (end - start).length, "hang": (end - start).normalized(), "probes": probes, "limits": limits,
                # The upper part lies against the body; the lower part hangs more freely. A chain's "hang" sets how
                # far every bone turns from following its parent toward hanging as at rest.
                "weight": hang if hang is not None else 0.5 + 0.35 * index / max(1, len(bones) - 1),
            })
        # A leg never takes in more of the chain's root than it does at rest (see collide in hang_chains). The torso
        # carries the root with it; its hips-to-neck line nears the root when the back arches, but the back does not.
        anchor = [(thickness, math.inf if index == 0 and torso else
                   max(0.0, thickness - ((rest[0] - closest_on_segment(rest[0], start, end)).length - 0.01)))
                  for index, ((_, _, _, start, end), thickness) in enumerate(zip(colliders, reach))]
        setups.append({"bones": bones, "segments": segments, "anchor": anchor, "swing": math.radians(swing),
                       "floor": bool(options.get("floor")),
                       "skin_floor": bool(options.get("skinFloor")),
                       "offsets": [bone.parent.matrix_local.inverted() @ bone.matrix_local for bone in bones]})
    side = target_bones["thigh.l"].head_local - target_bones["thigh.r"].head_local
    # The character stands on the floor at rest, so nothing on it is lower than its lowest point then.
    floor = min(point.dot(up) for point, _ in dominant)
    return {"chains": setups, "colliders": [(start, end) for start, end, *_ in colliders], "up": up, "floor": floor,
            "side": side - up * side.dot(up), "thighs": (target_bones["thigh.l"].name, target_bones["thigh.r"].name)}


def hang_chains(target, hanging, frames, fps, oversample=1):
    """Key the hanging chains for the take on the target: they lag, swing and settle toward the way they hang when
    the character stands upright and are kept off the torso and legs. Looping takes are simulated twice so they join."""
    scene, poses, up = bpy.context.scene, target.pose.bones, hanging["up"]
    samples, turn = [], Quaternion()
    damping = (1 - HANG_DAMPING) ** (1 / oversample)
    stiffness = HANG_STIFFNESS / oversample ** 2
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
        side = poses[hanging["thighs"][0]].head - poses[hanging["thighs"][1]].head
        side -= up * side.dot(up)
        if side.length > 1e-4:
            turn = hanging["side"].rotation_difference(side)
        samples.append({
            "turn": turn.copy(),
            "capsules": [(poses[a].head.copy(), poses[b].head.copy()) for a, b in hanging["colliders"]],
            "parents": [poses[chain["bones"][0].parent.name].matrix.copy() for chain in hanging["chains"]],
        })
    first, final = samples[0], samples[-1]
    looping = all((a - b).length < 0.02 for a, b in zip(
        [point for capsule in first["capsules"] for point in capsule] + [m.translation for m in first["parents"]],
        [point for capsule in final["capsules"] for point in capsule] + [m.translation for m in final["parents"]],
    )) and all(a.to_quaternion().rotation_difference(b.to_quaternion()).angle < math.radians(5)
               for a, b in zip(first["parents"], final["parents"])) \
        and first["turn"].rotation_difference(final["turn"]).angle < math.radians(5)
    sequence = list(range(frames)) * 2 if looping else [0] * round(1.5 * fps) + list(range(frames))

    for index, chain in enumerate(hanging["chains"]):
        offsets, segments, bones = chain["offsets"], chain["segments"], chain["bones"]
        lengths = [segment["length"] for segment in segments]

        def rigid(parent):
            matrices, matrix = [], parent
            for offset in offsets:
                matrix = matrix @ offset
                matrices.append(matrix)
            return [matrix.translation.copy() for matrix in matrices] + [matrices[-1] @ Vector((0, bones[-1].length, 0))]

        rigid_points = [rigid(sample["parents"][index]) for sample in samples]
        goals = []
        for sample, points in zip(samples, rigid_points):
            goal = [points[0]]
            for segment, start, end in zip(segments, points, points[1:]):
                direction = (end - start).normalized()
                bend = Quaternion().slerp(direction.rotation_difference(sample["turn"] @ segment["hang"]), segment["weight"])
                goal.append(goal[-1] + (bend @ direction) * segment["length"])
            goals.append(goal)

        def collide(joint, rigid_now, capsules):
            segment, base, anchor = segments[joint - 1], current[joint - 1], current[0]
            # A leg never takes in more of the chain's root than it does at rest: a knee raised under the front of a
            # skirt lifts the cloth onto the thigh instead of swallowing the waist and flipping the cloth over.
            thickness = [min(full, (anchor - closest_on_segment(anchor, start, end)).length - 0.01 + overlap)
                         for (start, end), (full, overlap) in zip(capsules, chain["anchor"])]
            for fraction, limits in zip(segment["probes"], segment["limits"]):
                for (start, end), radius, thick in zip(capsules, limits, thickness):
                    if radius is None or thick <= 0.005:
                        continue
                    radius = min(radius, thick)
                    axis = (current[joint] - base).normalized()
                    point = base + (current[joint] - base) * fraction
                    closest = closest_on_segment(point, start, end)
                    offset = point - closest
                    if offset.length >= radius:
                        continue
                    away = offset if offset.length > 1e-6 else rigid_now[joint] - closest
                    push = closest + away.normalized() * radius - point
                    move = (push - axis * push.dot(axis)) / fraction
                    # Slide along the body instead of bouncing off it: the push carries the point without speeding it
                    # up, and the point stops moving into the body. Cloth that kept pressing into a leg stored that
                    # speed and whipped away when the leg left.
                    current[joint] += move
                    previous_positions[joint] += move
                    normal = move.normalized()
                    inward = (current[joint] - previous_positions[joint]).dot(normal)
                    if inward < 0:
                        previous_positions[joint] += normal * inward

        def floor(joint):
            # A robe panel that reaches the ground slides out along it in a crouch instead of sinking.
            below = current[joint].dot(up) - hanging["floor"]
            if chain["floor"] and below < 0:
                current[joint] -= up * below
                previous_positions[joint] -= up * below

        current = [point.copy() for point in goals[sequence[0]]]
        previous_positions = [point.copy() for point in current]
        previous_goal, previous_rigid, solved = goals[sequence[0]], rigid_points[sequence[0]], {}
        for step in sequence:
            goal, rigid_key, capsules = goals[step], rigid_points[step], samples[step]["capsules"]
            for substep in range(1, HANG_SUBSTEPS + 1):
                blend = [a.lerp(b, substep / HANG_SUBSTEPS) for a, b in zip(previous_goal, goal)]
                # The swing limit turns with the body through the substeps. Had it jumped a whole key at the first
                # substep, it would throw the chain at several times the body's speed.
                rigid_now = [a.lerp(b, substep / HANG_SUBSTEPS) for a, b in zip(previous_rigid, rigid_key)]
                current[0] = blend[0].copy()
                previous_positions[0] = blend[0].copy()
                for joint in range(1, len(current)):
                    velocity = (current[joint] - previous_positions[joint]) * damping
                    previous_positions[joint] = current[joint].copy()
                    current[joint] = current[joint] + velocity + (blend[joint] - current[joint]) * stiffness
                for _ in range(3):
                    for joint in range(1, len(current)):
                        reference = rigid_now[joint] - rigid_now[joint - 1]
                        direction = current[joint] - current[joint - 1]
                        if direction.length < 1e-6:
                            direction = reference.copy()
                        swing = direction.angle(reference, 0)
                        clamped = swing > chain["swing"]
                        if clamped:
                            direction = reference.normalized().slerp(direction.normalized(), chain["swing"] / swing)
                        placed = current[joint - 1] + direction.normalized() * lengths[joint - 1]
                        if clamped and (placed - current[joint]).length_squared > 1e-12:
                            # The limit stops the swing instead of bouncing the chain back off it.
                            normal = (placed - current[joint]).normalized()
                            outward = -(current[joint] - previous_positions[joint]).dot(normal)
                            if outward > 0:
                                previous_positions[joint] -= normal * outward
                        current[joint] = placed
                        collide(joint, rigid_now, capsules)
                        floor(joint)
                # A collision pushes a point sideways, which stretches its segment a little. End each substep with the
                # chain at its full length.
                for joint in range(1, len(current)):
                    current[joint] = current[joint - 1] + (current[joint] - current[joint - 1]).normalized() * lengths[joint - 1]
                    floor(joint)
            previous_goal, previous_rigid = goal, rigid_key
            solved[step] = [point.copy() for point in current]

        last = {}
        for step in range(frames):
            matrix_parent = samples[step]["parents"][index]
            for joint, bone in enumerate(bones):
                rigid_matrix = matrix_parent @ offsets[joint]
                head = rigid_matrix.translation.copy()
                ahead = (rigid_matrix @ offsets[joint + 1]).translation if joint + 1 < len(bones) else rigid_matrix @ Vector((0, bone.length, 0))
                aim = (ahead - head).rotation_difference(solved[step][joint + 1] - head)
                posed = (aim.to_matrix() @ rigid_matrix.to_3x3()).to_4x4()
                posed.translation = head
                quaternion = (rigid_matrix.inverted() @ posed).to_quaternion()
                if bone.name in last:
                    quaternion.make_compatible(last[bone.name])
                last[bone.name] = quaternion.copy()
                pose = poses[bone.name]
                pose.rotation_mode = "QUATERNION"
                pose.rotation_quaternion = quaternion
                pose.location = (0, 0, 0)
                pose.keyframe_insert(data_path="rotation_quaternion", frame=step + 1, group=bone.name)
                pose.keyframe_insert(data_path="location", frame=step + 1, group=bone.name)
                matrix_parent = posed
    action = target.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(target.animation_data.action_slot)
            if bag:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"
    return looping



def prepare_cloth_floor(target, meshes, hanging):
    """Collect hem weights for jobs that request a skinned-mesh floor correction."""
    if not hanging:
        return None
    chains = [c["bones"] for c in hanging["chains"] if c["skin_floor"]]
    if not chains:
        return None
    import numpy as np

    for chain in chains:
        if len(chain) < 2 or any(bone.use_connect for bone in chain[1:]):
            raise ValueError("Skin floor correction needs independently translatable lower cloth bones.")
    to_rig, up = target.matrix_world.inverted(), hanging["up"]
    panels = []
    levels = [[i / (len(chain) - 1) for i in range(len(chain))] for chain in chains]
    for mesh in meshes:
        names = {group.name: group.index for group in mesh.vertex_groups}
        cloth_groups = {names[b.name]: (i, level) for i, (chain, profile) in enumerate(zip(chains, levels))
                        for b, level in zip(chain, profile) if b.name in names}
        if not cloth_groups:
            continue
        deformers = [m for m in mesh.modifiers if m.type == "ARMATURE" and m.object == target]
        if len(deformers) != 1 or deformers[0].use_deform_preserve_volume or not deformers[0].use_vertex_groups:
            raise ValueError("Skin floor correction needs one linear, vertex-weighted armature modifier.")
        vertices, influences = [], []
        for vertex in mesh.data.vertices:
            own = [(*cloth_groups[g.group], g.weight) for g in vertex.groups if g.group in cloth_groups]
            if sum(weight for _, _, weight in own) < 0.30:
                continue
            response = [0.0] * len(chains)
            for index, level, weight in own:
                response[index] += level * weight
            if any(response):
                vertices.append(vertex.index)
                influences.append(response)
        if vertices:
            transform = to_rig @ mesh.matrix_world
            panels.append((mesh, np.asarray(vertices), np.asarray(influences),
                           np.asarray(transform.to_3x3().transposed() @ up), transform.translation.dot(up)))
    if not panels:
        raise ValueError("Skin floor correction found no weighted cloth below the chain roots.")
    return chains, levels, panels, up, hanging["floor"]


def bake_cloth_floor(target, cloth, frames, *, max_lift_m=None):
    """Lift the lower bones only where the evaluated skinned hem crosses the floor."""
    import numpy as np

    chains, levels, panels, up, floor = cloth
    scene = bpy.context.scene
    response = np.concatenate([panel[2] for panel in panels])
    lifts = np.zeros((frames, len(chains)))
    peak_depth, residual_depth = 0.0, 0.0
    max_lift = (max_lift_m / (target.matrix_world.to_3x3() @ up).length
                if max_lift_m is not None else math.inf)
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        heights = []
        for mesh, ids, _, axis, offset in panels:
            current = mesh.evaluated_get(depsgraph).data.vertices
            if len(current) != len(mesh.data.vertices):
                raise ValueError("Skin floor correction requires unchanged mesh topology.")
            coordinates = np.empty(len(current) * 3, dtype=np.float32)
            current.foreach_get("co", coordinates)
            heights.append(coordinates.reshape(-1, 3)[ids] @ axis + offset)
        needed = floor + .008 - np.concatenate(heights)
        peak_depth = max(peak_depth, float(needed.max()) - .008)
        positive = needed > 0.0001
        impact, shortage = response[positive], needed[positive]
        update = lifts[frame - 1]
        # Moving a lower joint adds linearly to the world-space height of its weighted skin.
        # Satisfy the deepest remaining point and spread its lift over the influencing panels.
        for _ in range(96):
            if not len(shortage):
                break
            remaining = shortage - impact @ update
            point = int(remaining.argmax())
            if remaining[point] <= .0001:
                break
            row = impact[point] * (update < max_lift)
            response_strength = np.dot(row, row)
            if not response_strength:
                break
            update[:] = np.minimum(max_lift, update + row * remaining[point] / response_strength)
        if len(shortage):
            remaining_depth = float((shortage - impact @ update).max())
            if max_lift_m is None and remaining_depth > .0002:
                raise ValueError(f"Could not clear the hem at frame {frame}.")
            residual_depth = max(residual_depth, remaining_depth - .008)
    # Ease into and out of contact across neighbouring frames without dropping a required lift.
    eased = lifts.copy()
    eased[1:] = np.maximum(eased[1:], 0.5 * lifts[:-1])
    eased[:-1] = np.maximum(eased[:-1], 0.5 * lifts[1:])
    for frame, amounts in enumerate(eased, 1):
        scene.frame_set(frame)
        for chain, levels_for_chain, amount in zip(chains, levels, amounts):
            for prior, bone, level in zip(levels_for_chain, chain[1:], levels_for_chain[1:]):
                pose = target.pose.bones[bone.name]
                basis = pose.parent.matrix @ bone.parent.matrix_local.inverted() @ bone.matrix_local
                pose.location = basis.to_3x3().inverted() @ (up * (amount * (level - prior)))
                pose.keyframe_insert(data_path="location", frame=frame, group=bone.name)

    action = target.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(target.animation_data.action_slot)
            if bag:
                paths = {target.pose.bones[b.name].path_from_id("location") for chain in chains for b in chain[1:]}
                for curve in bag.fcurves:
                    if curve.data_path in paths:
                        for key in curve.keyframe_points:
                            key.interpolation = "LINEAR"
    result = {"correctedFrames": int(np.any(lifts > .0001, axis=1).sum()),
              "uncorrectedDepthM": round(peak_depth, 4), "largestLiftM": round(float(eased.max()), 4)}
    if max_lift_m is not None:
        result["residualDepthM"] = round(residual_depth, 4)
    return result


def rescale_action_frames(actions, ratio):
    for action in actions:
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    bag = strip.channelbag(slot)
                    if bag:
                        for curve in bag.fcurves:
                            for point in curve.keyframe_points:
                                point.co.x = 1 + (point.co.x - 1) * ratio
                                point.handle_left.x = 1 + (point.handle_left.x - 1) * ratio
                                point.handle_right.x = 1 + (point.handle_right.x - 1) * ratio
                            curve.update()


def retarget(args):
    if not 1 <= args.fps <= 120:
        raise ValueError("Choose a frame rate between 1 and 120 FPS.")
    job = json.loads(args.job.read_text(encoding="utf-8-sig"))
    clips = job.get("clips", [])
    if not clips:
        raise ValueError("Add at least one clip to the job file.")
    names = [clip["name"] for clip in clips]
    if len(set(names)) != len(names) or any(not name.strip() for name in names):
        raise ValueError("Clip names must be nonempty and unique.")
    blend = args.out.with_suffix(".blend")
    glb = args.out.with_suffix(".glb")
    fresh_outputs(blend, glb)
    objects = load_objects(args.character, opening=True)
    meshes = character_meshes(objects, args.mesh)
    target = pick_rig(objects, args.rig)
    target.data.pose_position = "POSE"
    target_bones = bone_map(target, job.get("targetBones", {}))
    hanging = prepare_hanging(target, target_bones, meshes, job.get("hangingChains", []))
    cloth_floor = prepare_cloth_floor(target, meshes, hanging)
    plant_probes = None
    if any("handPlants" in clip for clip in clips):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from hand_plants import SkinProbes, bake_hand_plants
        plant_probes = SkinProbes(target, meshes, target_bones)
    if any(clip.get("robeFloorContact") for clip in clips):
        if any(clip.get("robeFloorContact") and "handPlants" not in clip for clip in clips):
            raise ValueError("robeFloorContact needs handPlants so the wrist supports can be preserved.")
        from body_floor import bake_body_floor, refine_floor_subframes
    if any(clip.get("accessoryFloorContact") for clip in clips):
        from accessory_floor import clear_long_accessories
    if any("restoreLeftPlant" in clip for clip in clips):
        from restore_support import restore_left_support
    skin_floor_clips = {clip["name"] for clip in clips if clip.get("skinFloorClearance")}
    if skin_floor_clips:
        from skin_floor_clearance import SkinFloorClearance, calibrate_palm_contacts, guard_hand_phases
    if any((clip.get("accessoryFloorContact") or "restoreLeftPlant" in clip or clip.get("skinFloorClearance"))
           and not clip.get("robeFloorContact") for clip in clips):
        raise ValueError("Accessory and skin floor passes require robeFloorContact on the same clip.")
    scene = bpy.context.scene
    original_actions = set(bpy.data.actions)
    if set(names) & {action.name for action in original_actions}:
        raise ValueError("Give incoming clips distinct names so the character's existing takes are preserved.")
    original_fps = scene.render.fps / scene.render.fps_base
    if original_actions and not math.isclose(original_fps, args.fps, abs_tol=0.01):
        raise ValueError(f"Use --fps {round(original_fps)} for this target to preserve existing animation timing.")
    target_animation = target.animation_data_create()
    for track in target_animation.nla_tracks:
        for strip in track.strips:
            if strip.action:
                strip.action.use_fake_user = True
    if target_animation.action:
        target_animation.action.use_fake_user = True

    # Give planted takes subframe keys without changing the timing of existing actions. Walk and run cycles get
    # fewer: enough that a landing heel doesn't sink between keys.
    if plant_probes:
        oversample = max(1, 400 // args.fps)
    elif any(clip.get("plantFeet") for clip in clips):
        oversample = max(1, LOCOMOTION_RATE // args.fps)
    else:
        oversample = 1
    bake_fps = args.fps * oversample
    baked_actions = []
    report = []
    for clip in clips:
        scene.render.fps, scene.render.fps_base = args.fps, 1.0
        before = set(bpy.data.actions)
        imported = load_objects((args.job.parent / clip["file"]).resolve())
        if clip.get("inPlace") and not clip.get("rootMotion"):
            raise ValueError(f"{clip['name']}: inPlace keeps the take's sway, so it needs rootMotion as well.")
        if clip.get("pathDriven") and any(clip.get(flag) for flag in ("inPlace", "plantFeet", "rootMotion")):
            raise ValueError(f"{clip['name']}: pathDriven expects the gameplay path to move the rig.")
        source = pick_rig(imported, clip.get("rig"))
        source_bones = bone_map(source, clip.get("bones", {}))
        imported_actions = set(bpy.data.actions) - before
        take = choose_take(source, imported_actions, clip.get("take"))
        baked, info = bake_clip(target, target_bones, source, source_bones, take, clip["name"],
                                bake_fps, clip.get("rootMotion", False), oversample, clip.get("inPlace", False),
                                clip.get("hipsScale", "torso"), clip.get("plantFeet", False),
                                path_driven=clip.get("pathDriven", False))
        contacts = info.pop("footContacts", None)
        if clip.get("plantFeet"):
            if contacts is None:
                raise ValueError(f"{clip['name']}: plantFeet works on inPlace takes.")
            # Bake again with each ankle raised by however far its sole went below the floor.
            source_rate = scene.render.fps, scene.render.fps_base
            soles = Soles(target, meshes)
            lifts = ankle_lifts(soles, info["frames"], target_bones, info.pop("travelDirection"))
            bpy.data.actions.remove(baked)
            scene.render.fps, scene.render.fps_base = source_rate
            baked, info = bake_clip(target, target_bones, source, source_bones, take, clip["name"], bake_fps, True,
                                    oversample, True, clip.get("hipsScale", "torso"), True, lifts)
            contacts = info.pop("footContacts")
            info.pop("travelDirection")
            info["ankleLiftCm"] = round(max(lift[side] for lift in lifts for side in lift) * 100, 2)
        scene.render.fps, scene.render.fps_base = bake_fps, 1.0
        baked_actions.append(baked)
        report.append(info)
        bpy.data.batch_remove([*imported, *imported_actions])
        baked.name = clip["name"]
        if clip.get("plantFeet"):
            info["plantFeet"] = plant_feet(target, soles, target_bones, contacts)
        if "handPlants" in clip:
            info["handPlants"] = bake_hand_plants(
                target, target_bones, plant_probes, clip["handPlants"], info["frames"], bake_fps,
            )
        if hanging:
            info["hangingLoop"] = hang_chains(target, hanging, info["frames"], bake_fps, oversample)
        if cloth_floor:
            # Keep deeply inverted poses from stretching a robe panel to reach a low-weight vertex.
            limit = 0.30 if "handPlants" in clip else None
            info["clothFloor"] = bake_cloth_floor(target, cloth_floor, info["frames"], max_lift_m=limit)
        if clip.get("plantFeet"):
            info["bodyLiftCm"] = lift_body_clear(target, target_bones, meshes, soles.floor - FOOT_CLEARANCE, info["frames"])
        if clip.get("robeFloorContact"):
            frames = range(1, info["frames"] + 1)
            if clip.get("accessoryFloorContact"):
                clear_long_accessories(target, meshes, plant_probes, frames)
            info["robeFloorContact"] = bake_body_floor(
                target, meshes, target_bones, plant_probes, clip["handPlants"], frames, bake_fps,
            )
            if clip.get("accessoryFloorContact"):
                clear_long_accessories(target, meshes, plant_probes, frames)
            info["robeFloorContact"]["refinedSubframes"] = refine_floor_subframes(target, target_bones, plant_probes, frames)
            if "restoreLeftPlant" in clip:
                restore_left_support(target, target_bones, plant_probes, frames, clip["restoreLeftPlant"])
                refine_floor_subframes(target, target_bones, plant_probes, frames)

    if oversample > 1:
        rescale_action_frames(baked_actions, 1 / oversample)
        for info in report:
            info["bakeSamples"] = info["frames"]
            info["frames"] = (info["frames"] - 1) // oversample + 1
    scene.render.fps, scene.render.fps_base = args.fps, 1.0
    if skin_floor_clips:
        skin = SkinFloorClearance(target, meshes, target_bones, plant_probes)
        skin_actions = [action for action in baked_actions if action.name in skin_floor_clips]
        skin.prepare(skin_actions)
        target_bones = bone_map(target, job.get("targetBones", {}))
        for clip in clips:
            if clip["name"] in skin_floor_clips:
                action = next(action for action in skin_actions if action.name == clip["name"])
                skin.bake(action, 2 * oversample)
                calibrate_palm_contacts(target, meshes, target_bones, plant_probes, clip, action, 2 * oversample)
                if clip.get("handFloorGuardPhases"):
                    guard_hand_phases(target, meshes, target_bones, plant_probes, action,
                                      clip["handFloorGuardPhases"], 2 * oversample)
    assign_action(target, baked_actions[0])
    scene.frame_start = 1
    scene.frame_end = report[0]["frames"]
    scene.frame_set(1)
    select_objects([target, *meshes])
    bpy.ops.file.pack_all()
    with TemporaryDirectory(prefix="furnace-animation-") as folder:
        staging = Path(folder)
        blend_staged = staging / blend.name
        glb_staged = staging / glb.name
        require_finished(bpy.ops.wm.save_as_mainfile(filepath=str(blend_staged), copy=True), blend_staged)
        # Keep the editable file's existing actions. Publish the takes listed in this job to GLB.
        for track in list(target.animation_data.nla_tracks):
            target.animation_data.nla_tracks.remove(track)
        assign_action(target, None)
        export_rate = oversample * (2 if any(clip.get("robeFloorContact") for clip in clips) else 1)
        if export_rate > 1:
            rescale_action_frames(baked_actions, export_rate)
            scene.render.fps = args.fps * export_rate
        for action in baked_actions:
            track = target.animation_data.nla_tracks.new()
            track.name = action.name
            track.strips.new(action.name, 1, action)
        target.animation_data.use_nla = True
        require_finished(bpy.ops.export_scene.gltf(
            filepath=str(glb_staged), export_format="GLB", use_selection=True,
            export_animation_mode="NLA_TRACKS", export_frame_range=False, export_anim_slide_to_zero=True,
            export_all_influences=bool(skin_floor_clips),
        ), glb_staged)
        with glb_staged.open("rb") as exported:
            magic, version, _, length, chunk_type = struct.unpack("<4sIII4s", exported.read(20))
            if (magic, version, chunk_type) != (b"glTF", 2, b"JSON"):
                raise ValueError("The exported GLB header is invalid.")
            data = json.loads(exported.read(length))
        if not data.get("skins") or sorted(item["name"] for item in data.get("animations", [])) != sorted(names):
            raise ValueError("The exported GLB is missing the target skin or one of the requested takes.")
        shutil.copyfile(blend_staged, blend)
        shutil.copyfile(glb_staged, glb)
    print(json.dumps({"blend": str(blend), "glb": str(glb), "clips": report}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="command", required=True)
    package = actions.add_parser("mixamo", help="Make an OBJ/MTL/texture ZIP for Mixamo auto-rigging")
    package.add_argument("--height", type=float, default=1.7, help="Height of the archive mesh in metres")
    package.add_argument("--yaw", type=float, default=0, help="Turn the archive mesh about Blender Z in degrees")
    package.add_argument("--pose-frame", type=int, help="Export a chosen neutral pose instead of the armature rest pose")
    package.add_argument("--rigged-fbx", action="store_true", help="Also export the existing rig as FBX with embedded textures")
    batch = actions.add_parser("retarget", help="Bake a batch of FBX or glTF humanoid clips onto a character")
    batch.add_argument("--job", type=lambda value: Path(value).resolve(), required=True)
    batch.add_argument("--fps", type=int, default=30)
    for command in (package, batch):
        command.add_argument("--character", type=lambda value: Path(value).resolve(), required=True)
        command.add_argument("--out", type=lambda value: Path(value).resolve(), required=True, help="Output path stem")
        command.add_argument("--rig", help="Exact armature object name when multiple rigs exist")
        command.add_argument("--mesh", action="append", default=[], help="Exact mesh object name, repeat as needed")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    try:
        if args.command == "mixamo":
            if not math.isfinite(args.height) or args.height <= 0 or not math.isfinite(args.yaw):
                raise ValueError("Height must be positive and yaw must be finite.")
            make_mixamo_package(args)
        else:
            retarget(args)
    except (ValueError, OSError, KeyError) as error:
        raise RuntimeError(f"Character pipeline: {error}") from error


if __name__ == "__main__":
    main()
