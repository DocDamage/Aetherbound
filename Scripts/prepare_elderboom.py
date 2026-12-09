"""Stage the Elderboom arrival or its surrounding town from the owned GLB."""
import argparse
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path
import struct


def read_scene(stream):
    signature, version, _, length, tag = struct.unpack("<4sIII4s", stream.read(20))
    if (signature, version, tag) != (b"glTF", 2, b"JSON"):
        raise ValueError("Expected a glTF 2.0 binary scene")
    scene = json.loads(stream.read(length))
    _, tag = struct.unpack("<I4s", stream.read(8))
    if tag != b"BIN\0" or len(scene["buffers"]) != 1 or "uri" in scene["buffers"][0]:
        raise ValueError("Expected one embedded glTF buffer")
    return scene, stream.tell()


def transform(node, point):
    if "matrix" in node:
        matrix = node["matrix"]
        return tuple(sum(matrix[axis + 4 * i] * point[i] for i in range(3))
                     + matrix[axis + 12] for axis in range(3))
    px, py, pz = (a * b for a, b in zip(point, node.get("scale", (1, 1, 1))))
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    tx, ty, tz = (2 * (y * pz - z * py), 2 * (z * px - x * pz), 2 * (x * py - y * px))
    ox, oy, oz = node.get("translation", (0, 0, 0))
    return (px + w * tx + y * tz - z * ty + ox,
            py + w * ty + z * tx - x * tz + oy,
            pz + w * tz + x * ty - y * tx + oz)


def mesh_corners(scene, mesh):
    positions = [scene["accessors"][primitive["attributes"]["POSITION"]]
                 for primitive in scene["meshes"][mesh]["primitives"]]
    low = [min(accessor["min"][axis] for accessor in positions) for axis in range(3)]
    high = [max(accessor["max"][axis] for accessor in positions) for axis in range(3)]
    return [(x, y, z) for x in (low[0], high[0])
            for y in (low[1], high[1]) for z in (low[2], high[2])]


def world_corners(corners, chain):
    result = []
    for point in corners:
        for node in chain:
            point = transform(node, point)
        result.append(point)
    return result


def trim_scene(scene, center, half_width, *, outside=False):
    node_output = []

    @lru_cache(maxsize=None)
    def footprint(mesh):
        return mesh_corners(scene, mesh)

    def visit(index, parent_chain):
        node = dict(scene["nodes"][index])
        chain = (node, *parent_chain)
        children = [result for child in node.pop("children", [])
                    if (result := visit(child, chain)) is not None]
        if children:
            node["children"] = children

        mesh = node.get("mesh")
        if mesh is not None:
            world_points = world_corners(footprint(mesh), chain)
            intersects = all(
                min(p[axis] for p in world_points) <= coordinate + half_width
                and max(p[axis] for p in world_points) >= coordinate - half_width
                for axis, coordinate in zip((0, 2), center))
            if intersects == outside:
                node.pop("mesh")
        node.pop("extensions", None)  # The level uses its own Unreal lighting.
        if "mesh" not in node and not children:
            return None
        node_output.append(node)
        return len(node_output) - 1

    roots = [result for root in scene["scenes"][scene.get("scene", 0)]["nodes"]
             if (result := visit(root, ())) is not None]
    if not roots:
        raise ValueError("Requested area contains no scene geometry")

    selected = {key: {} for key in ("meshes", "materials", "textures", "images",
                                    "samplers", "accessors", "bufferViews")}
    output = {"asset": scene["asset"], "scene": 0, "scenes": [{"nodes": roots}],
              "nodes": node_output, **{key: [] for key in selected}}
    extensions_used = [name for name in scene.get("extensionsUsed", [])
                       if name != "KHR_lights_punctual"]
    if extensions_used:
        output["extensionsUsed"] = extensions_used
    if scene.get("extensionsRequired"):
        output["extensionsRequired"] = [name for name in scene["extensionsRequired"]
                                          if name in extensions_used]

    def include(kind, old):
        if old in selected[kind]:
            return selected[kind][old]
        item = dict(scene[kind][old])
        if kind == "meshes":
            item["primitives"] = [remap_primitive(p) for p in item["primitives"]]
        elif kind == "materials":
            item = remap_textures(item)
        elif kind == "textures":
            for field, array in (("source", "images"), ("sampler", "samplers")):
                if field in item:
                    item[field] = include(array, item[field])
        elif kind in ("accessors", "images"):
            if "bufferView" in item:
                item["bufferView"] = include("bufferViews", item["bufferView"])
            if kind == "accessors" and "sparse" in item:
                sparse = item["sparse"]
                item["sparse"] = dict(sparse)
                for field in ("indices", "values"):
                    item["sparse"][field] = dict(sparse[field],
                        bufferView=include("bufferViews", sparse[field]["bufferView"]))
        new = len(output[kind])
        selected[kind][old] = new
        output[kind].append(item)
        return new

    def remap_primitive(primitive):
        result = dict(primitive, attributes={
            channel: include("accessors", idx) for channel, idx in primitive["attributes"].items()
        })
        for key, array in (("indices", "accessors"), ("material", "materials")):
            if key in result:
                result[key] = include(array, result[key])
        if "targets" in result:
            result["targets"] = [{channel: include("accessors", idx) for channel, idx in target.items()}
                                 for target in result["targets"]]
        return result

    def remap_textures(material):
        if isinstance(material, list):
            return [remap_textures(item) for item in material]
        if not isinstance(material, dict):
            return material
        return {
            key: dict(value, index=include("textures", value["index"]))
            if key.endswith("Texture") and isinstance(value, dict) and "index" in value
            else remap_textures(value) for key, value in material.items()
        }

    for node in node_output:
        if "mesh" in node:
            node["mesh"] = include("meshes", node["mesh"])
    return output


def stage_vegetation_images(source, source_offset, scene, max_size):
    from PIL import Image

    replacements = {}
    for image in scene["images"]:
        name = image.get("name", "").casefold()
        if image.get("mimeType") != "image/png" or not any(
            token in name for token in ("blackalder", "flower_", "grass_clumps", "vmcobd0ja")
        ):
            continue
        index = image["bufferView"]
        view = scene["bufferViews"][index]
        source.seek(source_offset + view.get("byteOffset", 0))
        with Image.open(BytesIO(source.read(view["byteLength"]))) as picture:
            if max(picture.size) <= max_size:
                continue
            picture.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
            encoded = BytesIO()
            picture.save(encoded, format="PNG")
            replacements[index] = encoded.getvalue()
    return replacements


def write_scene(source, source_offset, scene, destination, replacements=None):
    replacements = replacements or {}
    source_ranges = []
    binary_size = 0
    for index, view in enumerate(scene["bufferViews"]):
        size = view["byteLength"]
        source_ranges.append((view.get("byteOffset", 0), size))
        if index in replacements:
            size = len(replacements[index])
            view["byteLength"] = size
        view["byteOffset"] = binary_size
        binary_size += (size + 3) & ~3

    scene["buffers"] = [{"byteLength": binary_size}]
    header = json.dumps(scene, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    header += b" " * (-len(header) % 4)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as out:
        out.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + binary_size, len(header), b"JSON"))
        out.write(header)
        out.write(struct.pack("<I4s", binary_size, b"BIN\0"))
        for index, (offset, size) in enumerate(source_ranges):
            payload = replacements.get(index)
            if payload is None:
                source.seek(source_offset + offset)
                payload = source.read(size)
                if len(payload) != size:
                    raise ValueError("Source GLB is truncated")
            out.write(payload)
            out.write(b"\0" * (-len(payload) % 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--center", type=float, nargs=2, default=(45.0, 15.0), metavar=("X", "Z"))
    parser.add_argument("--half-width", type=float, default=21.0)
    parser.add_argument("--outside-arrival", action="store_true",
                        help="Select the complement of the arrival, without duplicating its geometry")
    parser.add_argument("--vegetation-texture-size", type=int,
                        help="Limit tree and ground cover PNG dimensions in the staged copy. Requires Pillow.")
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve() or args.destination.exists():
        parser.error("Destination must be a new file")
    if args.vegetation_texture_size is not None and args.vegetation_texture_size <= 0:
        parser.error("Vegetation texture size must be positive")
    with args.source.open("rb") as source:
        scene, binary_offset = read_scene(source)
        staged = trim_scene(scene, args.center, args.half_width, outside=args.outside_arrival)
        images = (stage_vegetation_images(source, binary_offset, staged, args.vegetation_texture_size)
                  if args.vegetation_texture_size else {})
        write_scene(source, binary_offset, staged, args.destination, images)
    print(json.dumps({key: len(staged[key]) for key in ("nodes", "meshes", "materials", "images")}))


if __name__ == "__main__":
    main()
