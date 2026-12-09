"""Build the original Eldervale overworld terrain and landmarks as a local GLB."""

from math import cos, pi, sin
from pathlib import Path
import sys

import bpy
import numpy as np


sys.path.insert(0, str(Path(__file__).resolve().parent))
from eldervale_overworld_layout import (BRIDGE_HALF_LENGTH, BRIDGE_HALF_WIDTH, BRIDGE_X, BRIDGE_Y, LOCATIONS,
                                        MAX_X, MAX_Y, MIN_X, MIN_Y, ROAD, river_x, terrain_height)


def material(name, color, roughness=0.84):
    surface = bpy.data.materials.new(name)
    surface.use_nodes = True
    shader = surface.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    return surface


def blend(low, high, factor):
    return np.asarray(low) + (np.asarray(high) - low) * factor[..., None]


def terrain_material():
    width, height = 2048, 1024
    x, y = np.meshgrid(np.linspace(MIN_X, MAX_X, width), np.linspace(MIN_Y, MAX_Y, height))
    distance = np.full(x.shape, np.inf)
    for (ax, ay), (bx, by) in zip(ROAD, ROAD[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        distance = np.minimum(distance, np.hypot(x - ax - dx * t, y - ay - dy * t))

    broad = np.sin(x * 0.17 + np.sin(y * 0.12)) * np.cos(y * 0.22 - x * 0.08)
    fine = np.random.default_rng(47160).uniform(-1, 1, x.shape)
    forest = np.exp(-((x + 8) / 33) ** 2 - ((y + 9) / 35) ** 2)
    meadow = blend((0.29, 0.46, 0.23), (0.46, 0.57, 0.27), 0.5 + broad * 0.45)
    grass = blend(meadow, (0.24, 0.42, 0.28), forest * 0.73)

    river = np.abs(x - (31 + 7 * np.sin(y / 27) + 3 * np.sin(y / 11)))
    bank = np.clip((9.0 - river) / 4.8, 0, 1)
    grass = blend(grass, (0.31, 0.43, 0.33), bank)
    sand = blend((0.55, 0.41, 0.25), (0.73, 0.57, 0.35), 0.58 + fine * 0.17 + broad * 0.21)
    track = np.clip((4.05 - distance + broad * 0.38) / 1.15, 0, 1)
    for _, _, (cx, cy), _ in LOCATIONS:
        track = np.maximum(track, np.clip((4.5 - np.hypot(x - cx, y - cy)) / 1.5, 0, 1))
    color = np.clip(blend(grass, sand, track * track * (3 - 2 * track)) + fine[..., None] * 0.023, 0, 1)

    image = bpy.data.images.new("T_Eldervale_Atlas", width, height, alpha=False)
    image.file_format = "PNG"
    pixels = np.ones((height, width, 4), dtype=np.float32)
    pixels[:, :, :3] = np.where(color > 0.04045, ((color + 0.055) / 1.055) ** 2.4, color / 12.92)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    surface = material("M_Eldervale_GrassAndRoad", (0.3, 0.4, 0.24))
    node = surface.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    surface.node_tree.links.new(node.outputs["Color"], surface.node_tree.nodes.get("Principled BSDF").inputs["Base Color"])
    return surface


class Mesh:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.face_materials = []

    def shape(self, vertices, faces, surface):
        offset = len(self.vertices)
        self.vertices.extend(vertices)
        for face in faces:
            self.faces.append([offset + vertex for vertex in face])
            self.face_materials.append(surface)

    def beam(self, start, end, width, depth, surface):
        sx, sy, sz = start
        ex, ey, ez = end
        dx, dy = ex - sx, ey - sy
        length = (dx * dx + dy * dy) ** 0.5
        nx, ny = -dy * width / (2 * length), dx * width / (2 * length)
        base = [(sx - nx, sy - ny, sz), (ex - nx, ey - ny, ez),
                (ex + nx, ey + ny, ez), (sx + nx, sy + ny, sz)]
        self.shape(base + [(x, y, z + depth) for x, y, z in base],
                   [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], surface)

    def box(self, x, y, z, width, depth, height, surface):
        self.beam((x - width / 2, y, z), (x + width / 2, y, z), depth, height, surface)

    def finish(self, name, *, smooth=False, terrain_uv=False):
        mesh = bpy.data.meshes.new(name)
        # Blender and Unreal use opposite Y axes for the imported scene.
        mesh.from_pydata([(x, -y, z) for x, y, z in self.vertices], [], [face[::-1] for face in self.faces])
        slots = {surface: index for index, surface in enumerate(dict.fromkeys(self.face_materials))}
        for surface in slots:
            mesh.materials.append(surface)
        for polygon, surface in zip(mesh.polygons, self.face_materials):
            polygon.material_index = slots[surface]
            polygon.use_smooth = smooth
        if terrain_uv:
            uv = mesh.uv_layers.new(name="Atlas")
            for loop in mesh.loops:
                x, y, _ = self.vertices[loop.vertex_index]
                uv.data[loop.index].uv = ((x - MIN_X) / (MAX_X - MIN_X), (y - MIN_Y) / (MAX_Y - MIN_Y))
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)


def terrain():
    mesh = Mesh()
    xs = np.linspace(MIN_X, MAX_X, 137)
    ys = np.linspace(MIN_Y, MAX_Y, 97)
    surface = terrain_material()
    vertices = [(x, y, terrain_height(x, y)) for y in ys for x in xs]
    width = len(xs)
    faces = [(i, i + 1, i + width + 1, i + width)
             for i in range(len(vertices) - width) if i % width < width - 1]
    mesh.shape(vertices, faces, surface)
    mesh.finish("OverworldTerrain", smooth=True, terrain_uv=True)


def river_and_bridge(wood, timber):
    edge = material("M_Eldervale_River shallows", (0.071, 0.38, 0.37), 0.40)
    water = material("M_Eldervale_River", (0.034, 0.235, 0.30), 0.32)
    river = Mesh()
    rows = np.linspace(MIN_Y, MAX_Y, 105)
    cuts = (-6.1, -5.12, 5.12, 6.1)
    for y, next_y in zip(rows, rows[1:]):
        for lane, (left, right) in enumerate(zip(cuts, cuts[1:])):
            river.shape([(river_x(y) + left, y, -0.36), (river_x(y) + right, y, -0.36),
                         (river_x(next_y) + right, next_y, -0.36), (river_x(next_y) + left, next_y, -0.36)],
                        [(0, 1, 2, 3)], water if lane == 1 else edge)
    river.finish("OverworldRiver")

    bridge = Mesh()
    x0, x1 = BRIDGE_X - BRIDGE_HALF_LENGTH, BRIDGE_X + BRIDGE_HALF_LENGTH
    planks = np.linspace(x0, x1, 42)
    for left, right in zip(planks, planks[1:]):
        # A small rise in the middle leaves the banks flush with the deck.
        z0 = 1.87 + 0.49 * sin(pi * (left - x0) / (x1 - x0))
        z1 = 1.87 + 0.49 * sin(pi * (right - x0) / (x1 - x0))
        bridge.beam((left, BRIDGE_Y, z0), (right, BRIDGE_Y, z1), 2 * BRIDGE_HALF_WIDTH, 0.20, wood)
    for side in (-1, 1):
        y = BRIDGE_Y + side * (BRIDGE_HALF_WIDTH - 0.14)
        posts = [(x, y, 2.01 + 0.49 * sin(pi * (x - x0) / (x1 - x0))) for x in np.linspace(x0, x1, 9)]
        for x, y, z in posts:
            bridge.box(x, y, z, 0.25, 0.25, 0.99, timber)
        for (ax, ay, az), (bx, by, bz) in zip(posts, posts[1:]):
            bridge.beam((ax, ay, az + 0.81), (bx, by, bz + 0.81), 0.18, 0.15, wood)
    bridge.finish("OverworldBridge")


def boundaries():
    blocks = Mesh()
    invisible = material("M_Eldervale_Boundary", (0.2, 0.2, 0.2))
    for x in (MIN_X + 1.0, MAX_X - 1.0):
        blocks.box(x, 0, -5, 1, MAX_Y - MIN_Y, 44, invisible)
    for y in (MIN_Y + 1.0, MAX_Y - 1.0):
        blocks.box(0, y, -5, MAX_X - MIN_X, 1, 44, invisible)
    for low, high in ((MIN_Y, BRIDGE_Y - 3.15), (BRIDGE_Y + 3.15, MAX_Y)):
        rows = np.linspace(low, high, 37)
        for y, next_y in zip(rows, rows[1:]):
            for side in (-1, 1):
                blocks.beam((river_x(y) + side * 6.65, y, -3.0),
                            (river_x(next_y) + side * 6.65, next_y, -3.0), 0.40, 9, invisible)
    blocks.finish("OverworldBoundaries")


def cottage(mesh, x, y, w, d, h, wall, roof, trim, amber):
    z = terrain_height(x, y) - 0.24
    mesh.box(x, y, z, w, d, h, wall)
    a, b, c = w / 2 + 0.35, d / 2 + 0.31, h + 0.16
    ridge = c + 0.68 * a
    mesh.shape([(x - a, y - b, z + c), (x + a, y - b, z + c), (x, y - b, z + ridge),
                (x - a, y + b, z + c), (x + a, y + b, z + c), (x, y + b, z + ridge)],
               [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (0, 2, 5, 3), (1, 4, 5, 2)], roof)
    mesh.box(x + w * 0.26, y + d * 0.15, z + h - 0.15, 0.55, 0.58, w * 0.36, wall)
    mesh.box(x, y + d / 2, z + 0.22, 0.91, 0.22, h * 0.64, trim)
    for side in (-1, 1):
        mesh.box(x + side * w * 0.30, y + d / 2 + 0.06, z + h * 0.54, 0.62, 0.22, 0.61, trim)
        mesh.box(x + side * w * 0.30, y + d / 2 + 0.18, z + h * 0.54 + 0.09, 0.42, 0.03, 0.43, amber)


def landmarks(timber):
    models = Mesh()
    plaster = material("M_Eldervale_Limewash", (0.64, 0.49, 0.31))
    stone = material("M_Eldervale_RiverStone", (0.31, 0.36, 0.30))
    clay = material("M_Eldervale_CedarShingle", (0.34, 0.091, 0.047))
    slate = material("M_Eldervale_FaymereSlate", (0.063, 0.21, 0.23))
    amber = material("M_Eldervale_WindowAmber", (0.86, 0.43, 0.11))
    for x, y, w, d, h in ((-65, 11, 5.8, 4.8, 3.4), (-58, 8, 4.9, 5.8, 3.05), (-72, 16, 5.2, 4.5, 2.8),
                           (-68, 27, 5.6, 5.3, 3.2), (-55, 24, 4.6, 4.0, 2.8)):
        cottage(models, x, y, w, d, h, plaster, clay, timber, amber)
    for x, y, w, d, h in ((62, -34, 5.6, 4.7, 3.1), (72, -38, 5.0, 4.9, 2.8), (71, -24, 4.4, 5.0, 3.0),
                           (55, -27, 5.8, 4.6, 3.2)):
        cottage(models, x, y, w, d, h, stone, slate, timber, amber)
    for x, y in ((-16, -1), (-12, -3), (-9, -4), (-6, -2), (-4, 2)):
        models.box(x, y, terrain_height(x, y) - 0.18, 0.63, 0.79, 1.84, stone)
    models.finish("OverworldLandmarks")

    markers = Mesh()
    shades = (clay, material("M_Eldervale_WhisperwoodJade", (0.09, 0.27, 0.16)), slate)
    for (_, _, (x, y), _), shade in zip(LOCATIONS, shades):
        for i in range(20):
            p, q = 2 * pi * i / 20, 2 * pi * (i + 1) / 20
            xy = [(x + r * cos(theta), y + r * sin(theta)) for r, theta in ((2.8, p), (3.18, p), (3.18, q), (2.8, q))]
            markers.shape([(px, py, terrain_height(px, py) + 0.17) for px, py in xy], [(0, 1, 2, 3)], shade)
    markers.finish("OverworldMarkers")


def main(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    wood = material("M_Eldervale_BridgeOak", (0.37, 0.21, 0.09))
    timber = material("M_Eldervale_DarkTimber", (0.115, 0.061, 0.03))
    terrain()
    river_and_bridge(wood, timber)
    boundaries()
    landmarks(timber)
    output.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB")
    if "FINISHED" not in result or not output.is_file():
        raise RuntimeError("Could not export the Eldervale overworld")
    print(f"AB_OVERWORLD_GLB_OK {output}")


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
