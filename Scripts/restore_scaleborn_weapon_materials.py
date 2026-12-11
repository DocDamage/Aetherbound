"""Fill GLB material inputs that Unreal could not translate without shader baking."""

import json
import os
from pathlib import Path
import re
import shutil
import struct

import unreal


MATERIALS = unreal.MaterialEditingLibrary


def texture_kind(name):
    tokens = re.split(r"[^a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower())
    if any(token in tokens for token in ("normal", "normals", "normalmap")) or tokens[-1] in ("n", "nrm"):
        return "normal"
    if any(token in tokens for token in ("orm", "arm", "aorm", "occlusionroughnessmetallic")):
        return "packed"
    if any(token in tokens for token in ("albedo", "diffuse", "color", "colour", "basecolor", "diff", "tint")) or tokens[-1] in ("a", "c", "d", "bc", "col"):
        return "color"
    return None


def find_textures(material):
    candidates = {}
    base = material
    while isinstance(base, unreal.MaterialInstanceConstant):
        base = base.get_editor_property("parent")
    if not isinstance(base, unreal.Material):
        return candidates
    for parameter in MATERIALS.get_texture_parameter_names(material):
        texture = MATERIALS.get_material_instance_texture_parameter_value(material, parameter) if isinstance(
            material, unreal.MaterialInstanceConstant
        ) else MATERIALS.get_material_default_texture_parameter_value(base, parameter)
        if isinstance(texture, unreal.Texture2D):
            kind = texture_kind(str(parameter)) or texture_kind(texture.get_name())
            if kind:
                candidates.setdefault(kind, texture)
    for texture in MATERIALS.get_material_used_textures(material):
        if isinstance(texture, unreal.Texture2D):
            kind = texture_kind(texture.get_name())
            if kind:
                candidates.setdefault(kind, texture)
    if "color" not in candidates:
        registry = unreal.AssetRegistryHelpers.get_asset_registry()
        options = unreal.AssetRegistryDependencyOptions()
        for dependency in registry.get_dependencies(base.get_path_name().split(".")[0], options) or []:
            kind = texture_kind(str(dependency).split("/")[-1])
            if not kind or kind in candidates:
                continue
            for asset in registry.get_assets_by_package_name(dependency):
                if str(asset.asset_class_path.asset_name) == "Texture2D":
                    candidates[kind] = asset.get_asset()
                    break
    return candidates


def png_bytes(texture, cache):
    path = texture.get_path_name()
    if path not in cache:
        filename = cache.destination / f"Texture{len(cache)}.png"
        task = unreal.AssetExportTask()
        task.set_editor_property("object", texture)
        task.set_editor_property("filename", str(filename))
        task.set_editor_property("exporter", unreal.TextureExporterPNG())
        task.set_editor_property("automated", True)
        task.set_editor_property("prompt", False)
        task.set_editor_property("replace_identical", True)
        cache[path] = filename if unreal.Exporter.run_asset_export_task(task) and filename.is_file() else None
    filename = cache[path]
    return filename.read_bytes() if filename else b""


class TextureCache(dict):
    def __init__(self, destination):
        super().__init__()
        self.destination = destination
        destination.mkdir(parents=True, exist_ok=True)


def mesh_materials(mesh):
    property_name = "static_materials" if isinstance(mesh, unreal.StaticMesh) else "materials"
    return [slot.material_interface for slot in mesh.get_editor_property(property_name)]


def append_texture(document, binary, data, label):
    binary.extend(b"\0" * (-len(binary) % 4))
    views = document.setdefault("bufferViews", [])
    views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
    binary.extend(data)
    images = document.setdefault("images", [])
    images.append({"name": label, "bufferView": len(views) - 1, "mimeType": "image/png"})
    textures = document.setdefault("textures", [])
    textures.append({"name": label, "source": len(images) - 1})
    return {"index": len(textures) - 1}


def restore(entry, sources, destination, cache):
    path = sources / entry["file"]
    output = destination / entry["file"]
    with path.open("rb") as stream:
        stream.seek(12)
        json_length, _ = struct.unpack("<II", stream.read(8))
        document = json.loads(stream.read(json_length))
        binary_length, _ = struct.unpack("<II", stream.read(8))
        binary = bytearray(stream.read(binary_length))
    mesh = unreal.load_asset(entry["package"])
    if not mesh:
        raise RuntimeError(f"Could not load {entry['package']}")
    restored = 0
    retained = 0
    source_materials = mesh_materials(mesh)
    materials_by_name = {material.get_name(): material for material in source_materials if material}
    exported_materials = document.get("materials", [])
    # NullRHI omits material names. The mesh exporter emits primitives in source slot order.
    # Use index matching only when each source slot has its own exported material.
    for index, glb_material in enumerate(exported_materials):
        pbr = glb_material.get("pbrMetallicRoughness", {})
        if "baseColorTexture" in pbr or "baseColorFactor" in pbr:
            retained += 1
            continue
        material = materials_by_name.get(glb_material.get("name"))
        if not material and not glb_material.get("name") and len(exported_materials) == len(source_materials):
            material = source_materials[index]
        if not material:
            continue
        glb_material.setdefault("name", material.get_name())
        textures = find_textures(material)
        if "color" not in textures:
            continue
        color = textures["color"]
        base_color_data = png_bytes(color, cache)
        if not base_color_data:
            continue
        pbr["baseColorTexture"] = append_texture(document, binary, base_color_data, color.get_name())
        glb_material["pbrMetallicRoughness"] = pbr
        if "packed" in textures:
            packed = textures["packed"]
            data = png_bytes(packed, cache)
            if data:
                pbr["metallicRoughnessTexture"] = append_texture(document, binary, data, packed.get_name())
        else:
            pbr.setdefault("metallicFactor", 0.0)
        restored += 1
    if restored:
        document["buffers"][0]["byteLength"] = len(binary)
        encoded = json.dumps(document, separators=(",", ":")).encode("utf-8")
        encoded += b" " * (-len(encoded) % 4)
        binary.extend(b"\0" * (-len(binary) % 4))
        with output.open("wb") as stream:
            stream.write(struct.pack("<4sII", b"glTF", 2, 28 + len(encoded) + len(binary)))
            stream.write(struct.pack("<I4s", len(encoded), b"JSON"))
            stream.write(encoded)
            stream.write(struct.pack("<I4s", len(binary), b"BIN\0"))
            stream.write(binary)
    else:
        shutil.copyfile(path, output)
    return {"retained": retained, "restored": restored, "total": len(document.get("materials", []))}


def main():
    sources = Path(os.environ["AB_SCALEBORN_TEXTURED_EXPORT"]).resolve()
    destination = Path(os.environ["AB_SCALEBORN_WEAPON_EXPORT"]).resolve()
    cache = TextureCache(destination / "Textures")
    manifest = json.loads((sources / "WeaponExports.json").read_text(encoding="utf-8"))
    report = {}
    for entry in manifest:
        report[entry["id"]] = restore(entry, sources, destination, cache)
        unreal.log(f"AB_SCALEBORN_MATERIALS {entry['id']} {report[entry['id']]}")
        unreal.SystemLibrary.collect_garbage()
    shutil.copyfile(sources / "WeaponExports.json", destination / "WeaponExports.json")
    (destination / "MaterialTransfer.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
