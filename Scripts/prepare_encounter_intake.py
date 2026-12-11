"""Stage a compact, source-preserving selection of the owned encounter GLBs."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
from zipfile import ZipFile


STAGES = {
    "Cogpilgrim": ("enemies for game/dark-fantasy-peculiar-heroes-41-cogpilgrim.zip",
                   "41_Cogpilgrim/Character/Cogpilgrim/GLB/Cogpilgrim.glb",
                   {"Idle": "idle", "Attack": "box_01", "Hit": "hit_to_body_01", "Defeat": "defeat_03",
                    "Special": "cast_a_spell"}),
    "RoadTroll": ("enemies for game/dark-fantasy-characters-complete-glb-15-troll.zip", "15_Troll/GLB/Troll.glb",
                  {"Idle": "km_idle_combat", "Attack": "km_attack_overhead", "Hit": "km_hit_front_inplace",
                   "Defeat": "km_death_forward_inplace"}),
    "Pell": ("villagers and npcs/Fantasy_Villagers_And_NPCs_20_GLB.zip", "models_glb/Peasant_Man_Rigged.glb", {}),
    "Shopkeeper": ("villagers and npcs/Fantasy_Villagers_And_NPCs_20_GLB.zip",
                   "models_glb/Peasant_Woman_Rigged.glb", {}),
    "HarborKeeper": ("villagers and npcs/Fantasy_Villagers_And_NPCs_20_GLB.zip",
                     "models_glb/Old_Woman_Rigged.glb", {}),
    "RoadWarden": ("villagers and npcs/Fantasy_Villagers_And_NPCs_20_GLB.zip",
                   "models_glb/Village_Elder_Rigged.glb", {}),
}
TOWNSFOLK = {"Pell", "Shopkeeper", "HarborKeeper", "RoadWarden"}
FORGE_ARCHIVE = "enemies for game/RPG_Bosses_Vol2_29_GLB.zip"
FORGE_MEMBER = "models_glb/Molten_Forge_Guardian.glb"


def read_glb(raw):
    signature, version, length, description_size, description_type = struct.unpack_from("<4sIII4s", raw)
    if (signature, version, length, description_type) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError("Expected an embedded glTF 2.0 binary scene")
    bin_offset = 20+description_size
    binary_size, binary_type = struct.unpack_from("<I4s", raw, bin_offset)
    if binary_type != b"BIN\0" or bin_offset+8+binary_size != length:
        raise ValueError("Expected one embedded binary payload")
    description = json.loads(raw[20:bin_offset])
    if len(description["buffers"]) != 1 or "uri" in description["buffers"][0]:
        raise ValueError("External glTF buffers are unsupported in this intake")
    return description, memoryview(raw)[bin_offset+8:]


def combine_skin(data, character):
    """Keep all body parts on one unchanged, shared skeleton and exclude loose prop meshes."""
    nodes = data["nodes"]
    bodies = [node for node in nodes if "mesh" in node and "skin" in node]
    if not bodies or len({node["skin"] for node in bodies}) != 1:
        raise ValueError(f"{character} must use a single skin")
    if len(bodies) > 1:
        parents = {child: index for index, node in enumerate(nodes) for child in node.get("children", [])}
        body_indices = [index for index, node in enumerate(nodes) if "mesh" in node and "skin" in node]
        placement = [(parents.get(index), *(nodes[index].get(key) for key in ("matrix", "translation", "rotation",
                                                                              "scale"))) for index in body_indices]
        if any(value != placement[0] for value in placement[1:]):
            raise ValueError(f"{character}'s skin pieces have different transforms")
    primitives = [primitive for node in bodies for primitive in data["meshes"][node["mesh"]]["primitives"]]
    if any("targets" in primitive for primitive in primitives):
        raise ValueError(f"{character}'s source has morph targets that need separate alignment")
    data["meshes"] = [{"name": f"SK_{character}", "primitives": primitives}]
    for node in nodes:
        if node is not bodies[0]:
            node.pop("mesh", None)
            if node in bodies[1:]:
                node.pop("skin", None)
    bodies[0]["mesh"] = 0
    bodies[0]["name"] = f"SK_{character}"


def accessor_slots(data):
    """Yield every mutable accessor reference used by the retained render and animation data."""
    for mesh in data["meshes"]:
        for primitive in mesh["primitives"]:
            yield from ((primitive["attributes"], key) for key in primitive["attributes"])
            if "indices" in primitive:
                yield primitive, "indices"
    for skin in data["skins"]:
        if "inverseBindMatrices" in skin:
            yield skin, "inverseBindMatrices"
    for animation in data["animations"]:
        for sampler in animation["samplers"]:
            yield sampler, "input"
            yield sampler, "output"


def compact_payload(data, binary):
    refs = list(accessor_slots(data))
    previous = data["accessors"]
    used = sorted({owner[key] for owner, key in refs})
    remap = {original: new for new, original in enumerate(used)}
    data["accessors"] = [previous[index] for index in used]
    for owner, key in refs:
        owner[key] = remap[owner[key]]

    owners = data["accessors"] + data.get("images", [])
    for accessor in data["accessors"]:
        if "sparse" in accessor:
            owners.extend((accessor["sparse"]["indices"], accessor["sparse"]["values"]))
    owners = [owner for owner in owners if "bufferView" in owner]
    previous_views = data["bufferViews"]
    view_ids = sorted({owner["bufferView"] for owner in owners})
    new_views = []
    packed = bytearray()
    for view_id in view_ids:
        view = dict(previous_views[view_id])
        if view.get("buffer") != 0 or view.get("extensions"):
            raise ValueError("Compressed or external buffer views are unsupported in this intake")
        offset = view.get("byteOffset", 0)
        packed.extend(b"\0" * (-len(packed) % 4))
        view["byteOffset"] = len(packed)
        packed.extend(binary[offset:offset+view["byteLength"]])
        new_views.append(view)
    index_map = {original: new for new, original in enumerate(view_ids)}
    for owner in owners:
        owner["bufferView"] = index_map[owner["bufferView"]]
    data["bufferViews"] = new_views
    packed.extend(b"\0" * (-len(packed) % 4))
    data["buffers"][0]["byteLength"] = len(packed)
    return packed


def write_glb(path, data, payload):
    header = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    header += b" " * (-len(header) % 4)
    with path.open("wb") as target:
        target.write(struct.pack("<4sIII4s", b"glTF", 2, 28+len(header)+len(payload), len(header), b"JSON"))
        target.write(header)
        target.write(struct.pack("<I4s", len(payload), b"BIN\0"))
        target.write(payload)


def normalize_centimeter_skin(data, payload, *, inverse_translation_in_centimeters=False):
    """Bake a vendor's centimetre root into its rest transforms and animation tracks."""
    scene = data["scenes"][data.get("scene", 0)]
    armature, = (data["nodes"][index] for index in scene["nodes"])
    scale, = set(armature.pop("scale"))
    if abs(scale-.01) > 1e-6 or any(key in armature for key in ("rotation", "translation", "matrix")):
        raise ValueError("Unexpected vendor armature transform")
    skin, = data["skins"]
    for index in skin["joints"]:
        joint = data["nodes"][index]
        if "translation" in joint:
            joint["translation"] = [value*scale for value in joint["translation"]]

    outputs = {animation["samplers"][channel["sampler"]]["output"]
               for animation in data["animations"] for channel in animation["channels"]
               if channel["target"]["path"] == "translation" and channel["target"]["node"] in skin["joints"]}
    for output in outputs:
        accessor = data["accessors"][output]
        if accessor["type"] != "VEC3" or accessor["componentType"] != 5126 or "sparse" in accessor:
            raise ValueError("Expected float joint translations")
        view = data["bufferViews"][accessor["bufferView"]]
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        stride = view.get("byteStride", 12)
        for index in range(accessor["count"]):
            offset = start + index * stride
            values = struct.unpack_from("<3f", payload, offset)
            struct.pack_into("<3f", payload, offset, *(value * scale for value in values))
        for limit in ("min", "max"):
            if limit in accessor:
                accessor[limit] = [value * scale for value in accessor[limit]]

    inverse_bind = data["accessors"][skin["inverseBindMatrices"]]
    if inverse_bind["type"] != "MAT4" or inverse_bind["componentType"] != 5126 or "sparse" in inverse_bind:
        raise ValueError("Expected float inverse bind transforms")
    view = data["bufferViews"][inverse_bind["bufferView"]]
    start = view.get("byteOffset", 0)+inverse_bind.get("byteOffset", 0)
    stride = view.get("byteStride", 64)
    entries = (0, 1, 2, 4, 5, 6, 8, 9, 10)
    if inverse_translation_in_centimeters:
        entries += (12, 13, 14)
    for index in range(inverse_bind["count"]):
        offset = start+index*stride
        matrix = list(struct.unpack_from("<16f", payload, offset))
        for entry in entries:
            matrix[entry] *= scale
        struct.pack_into("<16f", payload, offset, *matrix)


def prepare(root, output, character):
    archive_path, member, clips = STAGES[character]
    with ZipFile(root/archive_path) as archive:
        original = archive.read(member)
    data, binary = read_glb(original)
    combine_skin(data, character)
    original_clips = {clip["name"]: clip for clip in data["animations"]}
    data["animations"] = []
    durations = {}
    for role, source in clips.items():
        clip = original_clips[source]
        channel_times = [data["accessors"][sampler["input"]]["max"][0] for sampler in clip["samplers"]]
        clip["name"] = f"A_{character}_{role}"
        data["animations"].append(clip)
        durations[role] = {"source": source, "seconds": max(channel_times)}
    packed = compact_payload(data, binary)
    if character in TOWNSFOLK:
        normalize_centimeter_skin(data, packed)
    path = output/f"{character}.glb"
    write_glb(path, data, packed)
    return {"archive": archive_path, "member": member, "sha256": hashlib.sha256(original).hexdigest(),
            "source_bytes": len(original), "staged_bytes": path.stat().st_size, "joints": len(data["skins"][0]["joints"]),
            "clips": durations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--characters", nargs="*", choices=STAGES, default=tuple(STAGES))
    parser.add_argument("--forge-rig", type=Path, help="Output of rig_static_forge_guardian.py")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output/"IntakeSources.json"
    report = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    report.update({character: prepare(args.asset_root, args.output, character) for character in args.characters})
    if args.forge_rig:
        with ZipFile(args.asset_root/FORGE_ARCHIVE) as archive:
            original = archive.read(FORGE_MEMBER)
        forge = json.loads((args.forge_rig/"ForgeGuardianSource.json").read_text(encoding="utf-8"))
        if forge["sha256"] != hashlib.sha256(original).hexdigest():
            raise ValueError("The Blender source does not match the owned Forge Guardian archive")
        shutil.copyfile(args.forge_rig/"ForgeGuardian.glb", args.output/"ForgeGuardian.glb")
        report["ForgeGuardian"] = {**forge, "archive": FORGE_ARCHIVE, "member": FORGE_MEMBER}
    manifest.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
