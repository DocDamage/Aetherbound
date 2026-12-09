"""Record source terrain and building candidates for authoring Elderboom."""

import argparse
from collections import Counter
from functools import lru_cache
import json
from math import dist
from pathlib import Path

from prepare_elderboom import mesh_corners, read_scene, world_corners


def bounds_cm(points):
    # Interchange converts glTF X, Z, Y in metres to Unreal X, Y, Z in centimetres.
    axes = [[point[axis] for point in points] for axis in (0, 2, 1)]
    return [[round(min(axis) * 100, 2) for axis in axes],
            [round(max(axis) * 100, 2) for axis in axes]]


def roof_footprints(architecture):
    panels = [row for row in architecture if row["kind"] == "roof" and row["mesh"].casefold().startswith("wall_")]
    candidates = []
    while panels:
        group = [panels.pop(0)]
        for panel in group:
            low, high = panel["bounds_cm"]
            for other in panels[:]:
                other_low, other_high = other["bounds_cm"]
                overlap = [min(high[axis], other_high[axis]) - max(low[axis], other_low[axis]) for axis in range(2)]
                # Roof halves nearly meet across the ridge and share most of their length.
                if min(overlap) >= -55.0 and max(overlap) >= 140.0:
                    group.append(other)
                    panels.remove(other)
        candidates.append({
            "source_panels": sorted(piece["source_node"] for piece in group),
            "labels": sorted(piece["label"] for piece in group),
            "bounds_cm": [
                [min(piece["bounds_cm"][0][axis] for piece in group) for axis in range(3)],
                [max(piece["bounds_cm"][1][axis] for piece in group) for axis in range(3)],
            ],
        })
    return candidates


def source_inventory(scene):
    nodes = scene["nodes"]
    counts = Counter()
    architecture = []
    terrain = []

    @lru_cache(maxsize=None)
    def describe(mesh_id):
        mesh = scene["meshes"][mesh_id]
        name = mesh.get("name", f"Mesh {mesh_id}")
        materials = sorted({scene["materials"][p["material"]].get("name", "")
                            for p in mesh["primitives"] if "material" in p})
        label = name.casefold()
        if label.startswith("landscapecomponent"):
            kind = "terrain"
        elif "water" in " ".join(materials).casefold():
            kind = "water"
        elif materials and all("roof" in material.casefold() for material in materials):
            kind = "roof"
        elif "door" in label:
            kind = "door"
        elif any(word in label for word in ("wall", "gable", "beam", "castle", "fence", "step", "floor")):
            kind = "structure"
        else:
            kind = "decoration"
        return name, materials, kind

    def visit(index, ancestors):
        node = nodes[index]
        chain = (node, *ancestors)
        if "mesh" in node:
            mesh_id = node["mesh"]
            name, materials, kind = describe(mesh_id)
            if kind != "decoration":
                points = world_corners(mesh_corners(scene, mesh_id), chain)
                bounds = bounds_cm(points)
                if kind == "structure" and name.casefold().startswith("wall_") and bounds[0][2] > 200.0:
                    base, normal = world_corners([(0, 0, 0), (0, 0, 1)], chain)
                    length = dist(base, normal)
                    if length and 0.45 <= abs(normal[1] - base[1]) / length <= 0.96:
                        kind = "roof"
                row = {"source_node": index, "label": node.get("name", name), "mesh": name,
                       "kind": kind, "bounds_cm": bounds, "materials": materials}
                (terrain if kind == "terrain" else architecture).append(row)
            counts[kind] += 1
        for child in node.get("children", []):
            visit(child, chain)

    for index in scene["scenes"][scene.get("scene", 0)]["nodes"]:
        visit(index, ())
    if not terrain or not architecture:
        raise ValueError("The source scene does not contain a village and terrain")

    return {
        "source_nodes": len(nodes),
        "mesh_instances_by_kind": dict(sorted(counts.items())),
        "terrain_bounds_cm": [
            [min(tile["bounds_cm"][0][axis] for tile in terrain) for axis in range(3)],
            [max(tile["bounds_cm"][1][axis] for tile in terrain) for axis in range(3)],
        ],
        "terrain": terrain,
        "architecture": architecture,
        "roof_footprints": roof_footprints(architecture),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--manifest", type=Path, help="Verify that the authored roster covers the source roof groups")
    args = parser.parse_args()
    with args.source.open("rb") as stream:
        scene, _ = read_scene(stream)
    result = source_inventory(scene)
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    args.destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["mesh_instances_by_kind"], sort_keys=True))
    if args.manifest:
        roster = json.loads(args.manifest.read_text(encoding="utf-8"))
        detected = {tuple(row["labels"]) for row in result["roof_footprints"]}
        authored = {tuple(sorted(f"Wall_400x{number}" for number in row["source_roof_panels"]))
                    for row in roster if row["status"] == "authored"}
        if authored != detected or len(roster) != len(detected):
            raise RuntimeError(f"Unmatched source footprints: {sorted(detected - authored)}; "
                               f"unmatched authored entries: {sorted(authored - detected)}")
        print(f"Matched all {len(detected)} source roof footprints to commissioned doors")


if __name__ == "__main__":
    main()
