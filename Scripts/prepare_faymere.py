"""Convert the owned Faymere FBX and its companion OBJ textures to a local GLB."""

import argparse
from pathlib import Path
import sys

import bpy


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fbx", type=Path)
    parser.add_argument("obj_textures", type=Path)
    parser.add_argument("output", type=Path)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:])


def texture(material, path, *, normal=False):
    if not path.is_file():
        return None
    image = bpy.data.images.load(str(path), check_existing=True)
    if min(image.size) <= 1:
        return None
    if normal:
        image.colorspace_settings.name = "Non-Color"
    if max(image.size) > 1024:
        size = max(image.size)
        image.scale(*(max(1, round(1024 * side / size)) for side in image.size))
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    return node


def adapt_materials(fbx_folder, obj_folder):
    for material in bpy.data.materials:
        name = material.name
        material.use_nodes = True
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
        # The FBX leaves many exporter placeholder images connected to the shader.
        for node in list(nodes):
            if node.type == "TEX_IMAGE":
                nodes.remove(node)
        shader.inputs["Alpha"].default_value = 1.0
        shader.inputs["Roughness"].default_value = 0.83
        is_water = name in {"M_River", "M_Water_Ocean"}
        is_cover = name.startswith(("MI_Crownbeard", "MI_Grass_Clumps", "MI_sgyvB", "MI_xeoocabdw"))
        if is_water:
            shader.inputs["Base Color"].default_value = (0.024, 0.105, 0.13, 1.0)
            shader.inputs["Roughness"].default_value = 0.21
        elif "BlackAlder" in name or is_cover:
            shader.inputs["Base Color"].default_value = ((0.145, 0.105, 0.069, 1.0)
                if "Trunk" in name or "Tileable" in name else (0.11, 0.19, 0.073, 1.0))
        else:
            shader.inputs["Base Color"].default_value = (0.28, 0.21, 0.15, 1.0)

        albedo = texture(material, fbx_folder / f"{name}_BaseColor_0.png") if is_cover else None
        albedo = albedo or texture(material, obj_folder / f"{name}_D.bmp")
        if albedo and not is_water:
            links.new(albedo.outputs["Color"], shader.inputs["Base Color"])
            if is_cover and albedo.image.channels == 4 and albedo.image.filepath.lower().endswith(".png"):
                links.new(albedo.outputs["Alpha"], shader.inputs["Alpha"])
                material.surface_render_method = "DITHERED"
                material.use_backface_culling = False

        normal = texture(material, obj_folder / f"{name}_N.bmp", normal=True)
        normal = normal or texture(material, fbx_folder / f"{name}_Normal_0.png", normal=True)
        if normal:
            tangent = nodes.new("ShaderNodeNormalMap")
            links.new(normal.outputs["Color"], tangent.inputs["Color"])
            links.new(tangent.outputs["Normal"], shader.inputs["Normal"])


def main():
    args = arguments()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(args.fbx.resolve()), use_image_search=False)
    adapt_materials(args.fbx.resolve().parent, args.obj_textures.resolve())
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes or not {"Landscape", "Landscape2"} <= {obj.name for obj in meshes}:
        raise RuntimeError("The Faymere source is missing the two riverbank terrain meshes")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(args.output.resolve()), export_format="GLB",
                                       use_selection=True, export_image_format="AUTO")
    if "FINISHED" not in result or not args.output.is_file():
        raise RuntimeError("Faymere GLB export failed")
    print(f"AB_FAYMERE_GLB_OK {len(meshes)} placed meshes in {args.output}")


if __name__ == "__main__":
    main()
