"""Stage the standalone weapon props supplied inside Scaleborn's character archives."""

import argparse
import json
from pathlib import Path, PurePosixPath
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy


def source_parts(archive, mesh):
    prefix = "T_" + mesh.stem.removeprefix("SM_").removesuffix("_L")
    return {
        "mesh": mesh,
        "color": texture_member(archive, f"{prefix}_BaseColor.png"),
        "normal": texture_member(archive, f"{prefix}_Normal_OpenGL.png"),
        "orm": texture_member(archive, f"{prefix}_ORM.png"),
    }


def texture_member(archive, name):
    return PurePosixPath(next(member for member in archive.namelist() if PurePosixPath(member).name == name))


def export_weapon(sources, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(sources["mesh"]), use_image_search=False)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes or not all(obj.data.uv_layers for obj in meshes):
        raise RuntimeError(f"Missing UV-mapped geometry in {sources['mesh']}")

    material = bpy.data.materials.new(output.stem.removeprefix("SM_"))
    material.use_nodes = True
    tree = material.node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    inputs = {}
    for role in ("color", "normal", "orm"):
        image = bpy.data.images.load(str(sources[role]))
        if role != "color":
            image.colorspace_settings.name = "Non-Color"
        if max(image.size) > 1024:
            scale = 1024 / max(image.size)
            image.scale(*(max(1, round(side * scale)) for side in image.size))
        inputs[role] = tree.nodes.new("ShaderNodeTexImage")
        inputs[role].image = image

    tree.links.new(inputs["color"].outputs["Color"], shader.inputs["Base Color"])
    normal = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(inputs["normal"].outputs["Color"], normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    channels = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(inputs["orm"].outputs["Color"], channels.inputs["Color"])
    tree.links.new(channels.outputs["Green"], shader.inputs["Roughness"])
    tree.links.new(channels.outputs["Blue"], shader.inputs["Metallic"])
    settings = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    settings.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    occlusion = tree.nodes.new("ShaderNodeGroup")
    occlusion.node_tree = settings
    tree.links.new(channels.outputs["Red"], occlusion.inputs["Occlusion"])

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.data.materials.clear()
        obj.data.materials.append(material)
        obj.select_set(True)
    result = bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB", use_selection=True)
    if "FINISHED" not in result or not output.is_file():
        raise RuntimeError(f"Could not stage {output.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scaleborn", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    source = args.scaleborn.resolve()
    intake = args.intake.resolve()
    manifest = intake / "EquipmentSources.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    existing = {entry["id"].casefold(): entry for entry in entries}
    staged = []

    archives = source / "Characters and Enemies to Add" / "Dark Fantasy Characters - 23 Rigged Heroes"
    for package in sorted(archives.glob("*.zip")):
        with ZipFile(package) as archive:
            models = [PurePosixPath(member) for member in archive.namelist()]
            for mesh in models:
                if mesh.suffix.casefold() != ".fbx" or mesh.parent.name != "Props" or not mesh.stem.startswith("SM_"):
                    continue
                identifier = mesh.stem.removeprefix("SM_")
                destination = intake / f"{mesh.stem}.glb"
                origin = f"Scaleborn/{package.relative_to(source).as_posix()}/{mesh}"
                item = existing.get(identifier.casefold())
                if item and item["source"] != origin:
                    raise ValueError(f"Equipment identifier collision for {identifier}")
                with TemporaryDirectory(dir=intake) as temporary:
                    sources = {}
                    for role, member in source_parts(archive, mesh).items():
                        path = Path(temporary) / member.name
                        path.write_bytes(archive.read(str(member)))
                        sources[role] = path
                    export_weapon(sources, destination)
                if item is None:
                    item = {"id": identifier, "file": destination.name, "source": origin, "alternate_sources": []}
                    entries.append(item)
                    existing[identifier.casefold()] = item
                staged.append(identifier)
    if not staged:
        raise RuntimeError(f"No standalone character weapons found in {archives}")
    temporary_manifest = manifest.with_suffix(".next")
    temporary_manifest.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary_manifest.replace(manifest)
    print(f"AB_SCALEBORN_CHARACTER_WEAPONS_OK {','.join(staged)}")


if __name__ == "__main__":
    main()
