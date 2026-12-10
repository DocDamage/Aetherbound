"""Build and connect Ashara's five authored desert areas."""

from dataclasses import dataclass
from functools import cache
import json
import math
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start, travel_exit,
    validate_route, wait_for_navigation, world_for,
)


WORLD = "/Game/Aetherbound/World"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
DEEPWAY = f"{WORLD}/Underdeep/DeepwayGate/L_DeepwayGate"
CANOPY = f"{WORLD}/Verdanth/CanopyRoad/L_CanopyRoad"
CANYON = "/Game/Canyon_Desert_biome/Meshes"
RUINS = "/Game/AncientRuins/Meshes"
TEMPLE = "/Game/Abandonned_Temple/Meshes"
CAFE = "/Game/Steampunk_Cafe/Meshes"
VILLAGE = "/Game/Forest_village/Meshes"
DOCKS = "/Game/Hivemind/Medieval_Docks/Materials/instances"
STATION = "/Game/Steampunk_Zepline_Station"
STATION_MESH = f"{STATION}/Meshes"
STATION_MAT = f"{STATION}/Materials/Materials_instances"
SAND = "/Game/RocksSet/Asset/Material/MaterialInstances/Tiling/MI_GroundDirt_03_01"
CLAY = "/Game/Steampunk_Cafe/Materials/MI_Brick_01"
STONE = f"{DOCKS}/MI_StoneFence_01"
WOOD = f"{DOCKS}/MI_WoodPlanks"
WATER = f"{DOCKS}/MI_Water"
BRASS = f"{STATION_MAT}/MI_Bronze_01"
IRON = f"{STATION_MAT}/MI_Metal_03"
PAVING = f"{STATION_MAT}/MI_Concreate_Floor_01"
SHADE = f"{STATION_MAT}/MI_Roof_02"
ARRIVAL_DEPTH = 370


@dataclass(frozen=True)
class Site:
    key: str
    name: str
    floor: tuple
    detail: str


@dataclass(frozen=True)
class Region:
    key: str
    tag: str
    name: str
    gate_west: tuple
    gate_east: tuple
    main: tuple
    sites: tuple

    @property
    def map(self):
        return f"{WORLD}/Ashara/{self.tag}/L_{self.tag}"


REGIONS = (
    Region("dustgate-pass", "DustgatePass", "Dustgate Pass", (-2820, 0, 0), (2940, 180, 0),
           ((-2180, 84, 0), (-1000, -110, 0), (285, 110, 0), (1470, -95, 0), (2290, 97, 0)), (
        Site("echo-shelf", "Echo Shelf", (-1500, 1150, 140),
             "Courier cuts mark a whistle returning twice from the inner canyon. The final tally starts measuring from the sheltered shelf, where a second reply can be heard over the wind."),
        Site("cutwind-watch", "Cutwind Watch", (-30, -1240, 196),
             "The lookout scratched a line from the dry cistern to three shining ridges. During the eclipse, the last watch kept its lamps covered so a faint pulse from the east would remain visible."),
        Site("salt-store", "Salt Store", (1710, 1100, 0),
             "The salt crates were left for the water crews. Beside their tags, a route note directs travelers through the Saffron Bazaar and down to the old cistern valves."),
    )),
    Region("saffron-bazaar", "SaffronBazaar", "Saffron Bazaar", (-2770, 0, 0), (2810, 0, 0),
           ((-2200, -48, 0), (-1030, 235, 0), (90, 360, 0), (950, 102, 0), (2150, -42, 0)), (
        Site("spice-yard", "Spice Yard", (-1550, -1040, 0),
             "The spice factors stopped charging water by the cup. Their debt slate records who helped carry jars up from the Sunken Cistern during the long dark."),
        Site("glassmakers-court", "Glassmakers' Court", (-150, 1105, 0),
             "A shard lets a beam pass in two separate pulses. The glassworkers wrapped it in the same brass wire used on the old relay lamps."),
        Site("tea-terrace", "Tea Terrace", (1550, -1120, 110),
             "A tea server kept a bowl of water beside the lamp. When the relay pulsed, the water trembled before the flame. Her note says the cistern crews kept the fuller record."),
    )),
    Region("sunken-cistern", "SunkenCistern", "Sunken Cistern", (-2830, 0, 0), (2830, 0, 0),
           ((-2270, 0, 0), (-1110, 0, 0), (20, 0, 0), (1170, 0, 0), (2200, 0, 0)), (
        Site("drawworks", "Drawworks", (-1610, 1065, 0),
             "An iron plate shows which sluices were kept open during the three dark days. Its second mark matches the two short pulses heard at Dustgate."),
        Site("submerged-bell", "Submerged Bell", (-40, -1080, -86),
             "There is a bell below the waterline. A nearby tally says it was struck once on each dark day, but on the third day a fourth ring answered from beyond the dunes."),
        Site("flood-archive", "Flood Archive", (1505, 1090, 126),
             "The archivist separated water damage by date. A map fragment identifies the fourth ring as a line toward the higher of two dunes, then toward Sunspire."),
    )),
    Region("glass-dunes", "GlassDunes", "Glass Dunes", (-3020, 0, 0), (3010, 70, 66),
           ((-2320, 55, 0), (-1600, 36, 55), (-1040, 30, 208), (-220, 22, 208), (560, 37, 130), (1840, 70, 66)), (
        Site("glass-garden", "Glass Garden", (-2160, 1215, 0),
             "Smooth faces on the glass point toward a buried lightning mast. Someone gathered dull shards into a line so travelers could follow it without looking straight into the reflected sun."),
        Site("bearing-obelisk", "Bearing Obelisk", (-410, -1210, 352),
             "The obelisk gives a second bearing as a row of short grooves. It points past Sunspire, where thick leaves broke the old signal sightline."),
        Site("windbreak-basin", "Windbreak Basin", (1565, -1165, 15),
             "Canvas scraps survived here in the lee of the ridge. The nearest pack note tells companions to take the Sunspire bridge while the shear wind is between gusts."),
    )),
    Region("sunspire-crossing", "SunspireCrossing", "Sunspire Crossing", (-2920, 0, 0), (2920, 0, 94),
           ((-2210, -95, 0), (-1000, 38, 0), (0, 0, 0), (760, 0, 0), (1140, 30, 92), (2210, 0, 94)), (
        Site("survey-ledge", "Survey Ledge", (-1850, -1180, 164),
             "The crossing was surveyed using a bronze plummet. Its chalk line marks where the stone road begins to slip into the woodland shade."),
        Site("lantern-resupply", "Lantern Resupply", (-1280, 1140, 0),
             "A repair slate lists three lanterns for the return crossing. The final line records a watcher who followed the sustained reply into Verdanth and left the eastern gate open."),
        Site("last-reservoir", "Last Reservoir", (1940, 1060, 94),
             "The reservoir waters the first roots on the far side of the bridge. Buried under the moss is a transit mark directing travelers through the Cutstone Sill to the Canopy Road."),
    )),
)


@cache
def asset(path):
    result = ASSETS.load_asset(path)
    if result is None:
        raise RuntimeError(f"Missing Ashara dependency {path}")
    return result


def native(name):
    return unreal.load_class(None, f"/Script/Aetherbound.{name}")


class Area:
    def __init__(self, region):
        self.region = region

    def label(self, name):
        return f"{self.region.name} {name}"

    def block(self, name, at, size, material, *, yaw=0, pitch=0, collision=True, hidden=False, shape="Cube"):
        actor = place(unreal.StaticMeshActor, self.label(name), unreal.Vector(*at), unreal.Rotator(yaw=yaw, pitch=pitch))
        component = actor.static_mesh_component
        component.set_static_mesh(asset(f"/Engine/BasicShapes/{shape}"))
        component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
        component.set_material(0, asset(material))
        unreal.WBLevelTools.set_component_navigation(component, collision)
        actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
        actor.set_actor_hidden_in_game(hidden)
        return actor

    def prop(self, name, mesh, base, size, yaw=0, *, arch=False, roof=False):
        actor = place(unreal.StaticMeshActor, self.label(name), unreal.Vector(*base), unreal.Rotator(yaw=yaw))
        component = actor.static_mesh_component
        component.set_static_mesh(asset(mesh))
        component.set_collision_profile_name("NoCollision")
        actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        if arch and yaw == 0 and extent.x > extent.y:
            yaw = 90
            actor.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
            _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        scale = [value / max(1.0, 2 * original) for value, original in zip(size, (extent.x, extent.y, extent.z), strict=True)]
        if yaw % 180 == 90:
            scale[0], scale[1] = scale[1], scale[0]
        actor.set_actor_scale3d(unreal.Vector(*scale))
        pivot, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*base) - pivot + unreal.Vector(0, 0, extent.z),
                                 False, True)
        unreal.WBLevelTools.set_component_navigation(component, False)
        if roof:
            component.set_editor_property("component_tags", ["AB.Occlusion.Roof"])
            unreal.WBLevelTools.set_camera_occlusion_trace(component, True)
        return actor

    def floor(self, name, base, size, material=SAND, thickness=82):
        x, y, z = base
        return self.block(name, (x, y, z - thickness / 2), (*size, thickness), material)

    def parapet(self, name, base, size, material=STONE, high=100):
        x, y, z = base
        return self.block(name, (x, y, z + high / 2), (*size, high), material)

    def ramp(self, name, start, stop, width, material=PAVING, *, rail=False):
        one, two = unreal.Vector(*start), unreal.Vector(*stop)
        direction = two - one
        pitch = math.atan2(direction.z, direction.length2d())
        yaw = math.atan2(direction.y, direction.x)
        normal = unreal.Vector(-math.sin(pitch) * math.cos(yaw), -math.sin(pitch) * math.sin(yaw), math.cos(pitch))
        delta = unreal.Vector(-math.sin(yaw), math.cos(yaw), 0)
        middle = (one + two) / 2
        center = middle - normal * 17
        rotation = {"yaw": math.degrees(yaw), "pitch": math.degrees(pitch)}
        self.block(name, (center.x, center.y, center.z), (direction.length() + 16, width, 34), material, **rotation)
        if rail:
            for side in (-1, 1):
                edge = middle + delta * (side * (width / 2 - 12))
                self.block(f"{name} Railing {side}", (edge.x, edge.y, edge.z + 54),
                           (direction.length() + 15, 25, 109), WOOD, **rotation)

    def lamp(self, name, at, intensity, radius, *, cool=False):
        actor = place(unreal.PointLight, self.label(name), unreal.Vector(*at), unreal.Rotator())
        light = actor.get_component_by_class(unreal.PointLightComponent)
        light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity", float(intensity))
        light.set_editor_property("attenuation_radius", float(radius))
        light.set_editor_property("light_color", unreal.Color(r=155, g=207, b=224, a=255) if cool else
                                  unreal.Color(r=255, g=188, b=119, a=255))
        light.set_editor_property("cast_shadows", False)

    def sign(self, name, caption, at, size=28, width=None):
        x, y, z = at
        self.block(name + " Backboard", at, (width or max(148, len(caption) * size * .57), 13, size * 1.82),
                   IRON, collision=False)
        actor = place(unreal.TextRenderActor, self.label(name), unreal.Vector(x, y - 15, z + size * .35),
                      unreal.Rotator(yaw=-90))
        text = actor.get_editor_property("text_render")
        text.set_text(unreal.Text(caption))
        text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
        text.set_world_size(size)
        text.set_text_render_color(unreal.Color(r=243, g=226, b=192, a=255))

    def frame(self, name, center, extent, priority, distance, yaw, pitch=-43):
        zone = place(native("ABCameraZone"), self.label(name + " Camera"), unreal.Vector(*center), unreal.Rotator())
        zone.set_editor_property("zone_id", f"ashara.{self.region.key}.{name.lower().replace(' ', '-')}")
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("fov", 52.0)
        settings.set_editor_property("focus_height", 43.0)
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
        zone.set_editor_property("local_settings", settings)

    def discovery(self, site):
        x, y, z = site.floor
        actor = place(native("ABDiscoveryMarker"), self.label(site.name + " Record"), unreal.Vector(*site.floor) + CAPSULE_OFFSET,
                      unreal.Rotator())
        discovery_id = f"ashara.{self.region.key}.{site.key}"
        actor.set_editor_property("discovery_id", discovery_id)
        actor.set_editor_property("interaction_label", unreal.Text(f"Examine {site.name} record"))
        entry = unreal.ABDiscoveryEntry()
        entry.set_editor_property("title", unreal.Text(site.name))
        entry.set_editor_property("location", unreal.Text(self.region.name))
        entry.set_editor_property("details", unreal.Text(site.detail))
        actor.set_editor_property("entry", entry)
        self.block(site.name + " Tally Plinth", (x, y + 141, z + 40), (132, 91, 80), STONE)
        self.prop(site.name + " Brass Tally", f"{RUINS}/SM_Stone_07", (x, y + 141, z + 81), (106, 67, 38), 90)
        self.sign(site.name + " Lettering", site.name, (x, y + 80, z + 119), size=25)
        self.frame(site.name, (x, y, z + 110), (510, 475, 415), 4, 1050, 86)
        return discovery_id, actor


def canyon_scenery(area, rocks, *, basin=-540):
    area.block("Lower Canyon Basin", (50, 450, basin - 76), (15700, 11400, 152), SAND, collision=False)
    for index, (x, y, width, depth, height) in enumerate(rocks, 1):
        area.prop(f"Weathered Crack {index:02}", f"{CANYON}/Cliff/SM_rock_0{1 + index % 7}",
                  (x, y, basin - 52), (width, depth, height), 90 * (index % 4))


def ground_edges(area, xmin, xmax, ymin, ymax, z):
    width, depth = xmax - xmin, ymax - ymin
    for name, start, span in (("West", (xmin + 8, (ymin + ymax) / 2, z), (27, depth - 3)),
                              ("East", (xmax - 8, (ymin + ymax) / 2, z), (27, depth - 3)),
                              ("North", ((xmin + xmax) / 2, ymax - 11, z), (width, 28)),
                              ("South", ((xmin + xmax) / 2, ymin + 11, z), (width, 28))):
        x, y, floor = start
        area.block(name + " Ground Edge Collision", (x, y, floor + 50), (*span, 101), STONE, hidden=True)


def floor_decor(area, placements):
    for i, (x, y, z, width, high) in enumerate(placements, 1):
        area.prop(f"Trail Stone {i:02}", f"{CANYON}/Stones/SM_stone_0{1 + i % 5}", (x, y, z - 7),
                  (width, width * .79, high), 90 * (i % 4))


def gatehouse(area, name, threshold, inward, style, destination):
    x, y, z = threshold
    name = name + " Gate"
    roof_material = IRON if style == "mine" else (BRASS if style in {"glass", "sun"} else STONE)
    span, height = (234, 280) if style == "mine" else (261, 282)
    for side in (-1, 1):
        jamb = y + side * (span / 2 + 27)
        point = (x, jamb, z + 140)
        post = area.block(f"{name} Jamb {side}", point, (78, 55, 280), STONE)
        post.set_editor_property("tags", [f"Ashara.{name.split()[0]}.Gate.Post"])
        area.block(f"{name} Fitting {side}", (x - inward * 43, jamb, z + 125), (13, 39, 248),
                   BRASS if style in {"mine", "sun", "glass"} else WOOD, collision=False)
        area.parapet(f"{name} Boundary Wing {side}", (x - inward * 26, y + side * 276, z), (111, 230), high=135)
        area.prop(f"{name} Sconce {side}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01",
                  (x + inward * 35, jamb + side * 9, z + 163), (37, 36, 54))
        area.lamp(f"{name} Sconce Spill {side}", (x + inward * 59, jamb, z + 190), 4.2, 242, cool=style == "water")
    area.block(f"{name} Lintel", (x, y, z + height + 13), (83, span + 113, 32), roof_material, collision=False)
    if style in {"water", "cutstone"}:
        area.prop(f"{name} Worn Arch", f"{RUINS}/SM_Medium_Arch_01_A", (x, y, z), (94, span + 134, height + 59), arch=True)
    if style == "caravan":
        area.block(f"{name} Sand Canopy", (x, y, z + height + 45), (171, span + 117, 22), CLAY, collision=False)
    area.sign(f"{name} Road Name", destination, (x + inward * 116, y - 156, z + 193), size=24)
    area.frame(name, (x + inward * 160, y, z + 126), (586, 521, 463), 3, 1190, 63 if inward > 0 else 117, -40)


def rest_shelter(area, name, base, size, *, roof=SHADE):
    x, y, z = base
    width, depth = size
    for side in (-1, 1):
        area.block(f"{name} Corner Post {side}", (x + side * (width / 2 - 20), y, z + 131), (32, 43, 264), WOOD)
        area.parapet(f"{name} Side Foot {side}", (x + side * (width / 2 - 20), y + depth / 2 - 35, z),
                      (43, depth - 8), CLAY, high=118)
    area.parapet(f"{name} Rear Wall", (x, y + depth, z), (width, 44), CLAY, high=265)
    area.block(f"{name} Shade", (x, y + depth * .74, z + 283), (width + 55, depth * .66, 21), roof, collision=False)


def crate(area, name, x, y, z, size=82):
    area.prop(name, f"{VILLAGE}/Door/SM_crate_01", (x, y, z), (size, size * .86, size * .78))


def palm(area, name, x, y, z, size, variant=1):
    area.prop(name, f"{CANYON}/Tree/SM_palm_tree_0{variant}", (x, y, z - 4), (size * .61, size * .62, size))


def dustgate(area):
    area.floor("Canyon Trail Bed", (0, 0, 0), (6540, 3380), thickness=147)
    ground_edges(area, -3270, 3270, -1690, 1690, 0)
    canyon_scenery(area, ((-3315, 487, 1450, 1310, 1040), (-2370, 1415, 1740, 1210, 1520),
                         (-951, 1930, 1980, 1330, 1410), (710, 1880, 1830, 1420, 1230),
                         (2395, 1525, 1760, 1200, 1185), (3350, 569, 1570, 1290, 1090),
                         (-2230, -1520, 1880, 1110, 865), (1090, -1630, 1300, 1090, 770),
                         (2830, -1420, 1610, 1070, 1010)))
    for i, (x, y, width, depth, height) in enumerate(((-2510, 598, 645, 381, 460), (-1000, 550, 530, 422, 355),
                                                      (740, -507, 670, 382, 330), (2094, 620, 664, 418, 373)), 1):
        area.prop(f"Inner Canyon Fin {i}", f"{CANYON}/Cliff/SM_rock_0{i}", (x, y, -80), (width, depth, height))
        area.block(f"Inner Canyon Collision {i}", (x, y, 97), (width * .66, depth * .60, 198), STONE, hidden=True)
    area.floor("Echo Shelf Terrace", (-1500, 1135, 140), (1000, 680), STONE, thickness=238)
    area.ramp("Echo Shelf Rock Ramp", (-1530, 471, 0), (-1530, 804, 140), 319, STONE, rail=True)
    area.parapet("Echo Shelf North Rim", (-1500, 1457, 140), (987, 46), high=115)
    area.prop("Courier Shelter Arch", f"{RUINS}/SM_Small_Arch_01", (-1676, 1250, 140), (232, 106, 245), yaw=90)
    area.prop("Courier Bench", f"{STATION_MESH}/Props/SM_Station_Bench_02_A", (-1769, 1006, 140), (148, 68, 84))
    area.floor("Cutwind Overlook Slab", (-30, -1192, 196), (930, 785), STONE, thickness=283)
    area.ramp("Watch Ridge Switchback", (-5, -448, 0), (-5, -805, 196), 312, STONE, rail=True)
    for part, base, size in (("Front", (-32, -1567, 196), (900, 41)), ("West", (-487, -1200, 196), (43, 767)),
                             ("East", (423, -1200, 196), (43, 765))):
        area.parapet(f"Watch {part} Safety", base, size)
    area.prop("Watch Half Tower", f"{RUINS}/SM_Main_Arch_01", (230, -1230, 196), (130, 317, 328), arch=True)
    area.prop("Broken Survey Pillar", f"{RUINS}/SM_Column_03", (-218, -1370, 196), (118, 105, 276))
    area.floor("Salt Keep Slate", (1730, 1110, 0), (871, 668), PAVING, 70)
    rest_shelter(area, "Salt Keep", (1744, 873, 0), (709, 468))
    for i, (x, y, size) in enumerate(((1450, 1058, 80), (1435, 1179, 114), (2001, 1029, 101), (1987, 1187, 89)), 1):
        crate(area, f"Salt Freight {i}", x, y, 0, size)
    floor_decor(area, ((-2496, -411, 0, 187, 70), (-2030, -546, 0, 99, 47), (-1130, 392, 0, 151, 72),
                       (-581, -583, 0, 167, 94), (452, 581, 0, 182, 87), (1002, -616, 0, 170, 68),
                       (2401, -536, 0, 181, 74), (2623, 569, 0, 125, 62)))
    area.frame("Canyon Traverse", (-220, 0, 130), (2300, 1270, 570), 1, 1300, 87, -42)


def saffron_bazaar(area):
    area.floor("Bazaar Ground", (0, 0, 0), (6470, 3460), SAND, 99)
    ground_edges(area, -3235, 3235, -1730, 1730, 0)
    canyon_scenery(area, ((-3270, 1380, 1300, 1300, 920), (-1820, 1900, 1790, 1280, 894),
                         (-200, 2070, 1730, 1330, 843), (1550, 1920, 1770, 1400, 884),
                         (3010, 1420, 1430, 1220, 834), (2475, -1835, 1380, 1190, 730),
                         (-2531, -1700, 1630, 1160, 762)), basin=-492)
    for side in (-1, 1):
        for i, x in enumerate((-2240, -908, 813, 2176), 1):
            y = side * (440 + (145 if i % 2 == 0 else 0))
            z = 0
            rest_shelter(area, f"Caravan Stall {side}/{i}", (x, y, z), (376 + 27 * (i % 2), 268),
                         roof=SHADE if i % 2 else CLAY)
            area.prop(f"Stall Counter {side}/{i}", f"{CAFE}/Modular/SM_Cafe_Bar_Table_01_A",
                      (x, y + 104, 0), (305, 71, 108))
            crate(area, f"Caravan Cargo {side}/{i}", x + 148, y + 176, 0, 65 + i * 3)
    area.block("Oasis Fountain Stone", (120, 14, 39), (299, 299, 78), STONE, shape="Cylinder")
    area.block("Oasis Fountain Water", (120, 14, 80), (253, 253, 3), WATER, shape="Cylinder", collision=False)
    area.prop("Fountain Spout", f"{RUINS}/SM_Column_01_B", (120, 14, 81), (56, 49, 107))
    for i, (x, y, size) in enumerate(((-280, -134, 565), (513, 195, 522), (-1950, -664, 469), (-512, 1240, 473),
                                      (1735, -1440, 554), (2560, 457, 513)), 1):
        palm(area, f"Courtyard Date Palm {i}", x, y, 0, size, 1 + i % 4)

    area.floor("Spice Yard Clay Patio", (-1550, -1020, 0), (802, 739), CLAY)
    rest_shelter(area, "Spice Factor", (-1486, -1311, 0), (657, 492))
    for i, (x, y, w) in enumerate(((-1806, -1134, 73), (-1702, -1307, 94), (-1328, -1141, 79), (-1354, -968, 95)), 1):
        crate(area, f"Spice Labelled Crate {i}", x, y, 0, w)
    area.prop("Spice Account Table", f"{CAFE}/Props/SM_Table_01_A", (-1516, -1246, 0), (182, 90, 83))
    area.prop("Spice Account Slips", f"{STATION_MESH}/interior_Set/SM_Papers_Folded_01", (-1521, -1250, 83), (74, 58, 14))

    area.floor("Glassmakers' Scored Yard", (-155, 1114, 0), (1040, 743), PAVING)
    rest_shelter(area, "Glass Annealing Hearth", (122, 1023, 0), (365, 333), roof=CLAY)
    area.prop("Annealing Gear Stand", f"{STATION_MESH}/interior_Set/SM_Gear_Machine_02", (193, 1245, 0), (196, 144, 255))
    area.prop("Glassmaker Worktable", f"{CAFE}/Props/SM_Table_01_A", (-381, 1218, 0), (204, 90, 84))
    for i, x in enumerate((-447, -394, -337), 1):
        area.block(f"Polished Lens {i}", (x, 1218, 90), (28, 34, 11), f"{STATION_MAT}/MI_Glass_03", shape="Cylinder", collision=False)
    area.lamp("Annealing Hearth Spill", (178, 1170, 132), 5.5, 403)

    area.floor("Tea Terrace Raised Patio", (1560, -1155, 110), (1011, 845), STONE, 166)
    area.ramp("Tea Terrace Stair-Ramp", (1550, -420, 0), (1550, -740, 110), 339, STONE, rail=True)
    area.parapet("Tea Terrace South Rail", (1552, -1556, 110), (990, 44))
    for i, x in enumerate((1208, 1504, 1832), 1):
        area.prop(f"Tea Table {i}", f"{CAFE}/Props/SM_Table_01_A", (x, -1376, 110), (126, 111, 81))
        area.prop(f"Tea Service {i}", f"{CAFE}/Props/SM_Teapot_01_A", (x + 14, -1389, 192), (35, 41, 25))
        area.prop(f"Tea Stool {i}", f"{VILLAGE}/Interior_props/SM_small_stool", (x, -1273, 110), (48, 42, 49))
    area.frame("Fountain Market", (12, 41, 120), (2240, 1080, 494), 1, 1215, 91)


def cistern(area):
    area.floor("Central Sluice Walk", (0, 0, 0), (6490, 641), STONE, 124)
    area.block("Cistern Water", (0, 0, -213), (6640, 3510, 9), WATER, collision=False)
    area.block("Cistern Bedrock", (0, 0, -566), (6870, 3760, 154), STONE, collision=False)
    for side in (-1, 1):
        y = side * 1740
        area.parapet(f"Cistern Distant Retaining Wall {side}", (0, y, -460), (6580, 113), high=570 if side < 0 else 720)
        for i, x in enumerate((-2950, -2250, -1250, -250, 810, 1930, 2850), 1):
            area.prop(f"Cistern Outer Pillar {side}/{i}", f"{TEMPLE}/Pillar/SM_pillar_03",
                      (x, y - side * 56, -211), (101, 88, 435 if side > 0 else 269))
    for i, x in enumerate((-2390, -1020, 218, 1300, 2575), 1):
        area.block(f"Main Channel Pier {i}", (x, 0, -220), (253, 597, 279), STONE, collision=False)
        area.prop(f"Cistern Traverse Arch {i}", f"{RUINS}/SM_Medium_Arch_01_A",
                  (x, 0, 0), (108, 579, 394), arch=True)
        area.lamp(f"Central Drain Reflection {i}", (x - 50, 242, 201), 7.8, 507, cool=i % 2 == 0)
    for i, (x, y, size) in enumerate(((-2800, 307, 608), (-2140, 307, 433), (-1000, 307, 641),
                                      (-183, 307, 963), (739, 307, 380), (2111, 307, 482), (2711, 307, 663),
                                      (-2460, -309, 1310), (-891, -309, 994), (704, -309, 1072),
                                      (2121, -309, 1470)), 1):
        area.parapet(f"Dam Walk Safety {i}", (x, y, 0), (size, 31), high=95)
    for side in (-1, 1):
        area.parapet(f"Drain Walk End Guard {side}", (side * 3211, 0, 0), (47, 606), high=109)

    area.floor("Drawworks Branch Bridge", (-1610, 508, 0), (354, 413), PAVING, 73)
    area.floor("Drawworks Valve Floor", (-1610, 1090, 0), (1081, 789), STONE, 375)
    area.parapet("Drawworks Back Rail", (-1610, 1461, 0), (1064, 48), high=119)
    for side in (-1, 1):
        area.parapet(f"Drawworks Bridge Rail {side}", (-1610 + side * 167, 529, 0), (30, 458), high=101)
        area.parapet(f"Drawworks Edge {side}", (-1610 + side * 517, 1086, 0), (41, 745), high=105)
    area.prop("Drawworks Pressure Drum", f"{STATION_MESH}/interior_Set/SM_Gear_Machine_01", (-1920, 1210, 0), (244, 216, 303))
    area.prop("Drawworks Iron Return", f"{STATION_MESH}/interior_Set/SM_Pipe_03_A", (-1237, 1248, 0), (269, 157, 247))
    area.lamp("Drawworks Lantern", (-1610, 1191, 219), 9.4, 494)

    area.ramp("Bell Vault Descending Bridge", (-40, -305, 0), (-40, -727, -86), 386, PAVING, rail=True)
    area.floor("Bell Vault Sunken Floor", (-40, -1086, -86), (1032, 736), STONE, 375)
    area.parapet("Bell Vault South Rail", (-40, -1432, -86), (1014, 43), high=99)
    for side in (-1, 1):
        area.parapet(f"Bell Vault Edge {side}", (-40 + side * 493, -1088, -86), (39, 706), high=103)
    area.prop("Bell Vault Ring", f"{STATION_MESH}/Modular/SM_Large_Gear_01_A", (-326, -1187, -85), (235, 91, 292))
    area.block("Bell Bronze Body", (237, -1264, 11), (160, 159, 191), BRASS, shape="Cylinder", collision=False)
    area.block("Bell Bronze Flare", (237, -1264, -71), (198, 195, 37), BRASS, shape="Cylinder", collision=False)
    area.lamp("Vault Blue Spill", (-40, -1213, 125), 10.8, 454, cool=True)

    area.ramp("Archive Raised Access", (1505, 298, 0), (1505, 741, 126), 410, PAVING, rail=True)
    area.floor("Flood Archive Raised Floor", (1505, 1108, 126), (1090, 755), STONE, 416)
    rest_shelter(area, "Flood Archive Reading Room", (1515, 1051, 126), (899, 413))
    for i, x in enumerate((1221, 1508, 1800), 1):
        area.prop(f"Flood Ledger Shelf {i}", f"{CAFE}/Props/SM_Libray_Cupboard_02_A", (x, 1371, 126), (176, 65, 211))
    area.lamp("Archive Warm Lamp", (1455, 1203, 312), 9.2, 491)
    area.frame("Underground Causeway", (42, 0, 132), (2760, 441, 515), 1, 1215, 89, -45)


def glass_dunes(area):
    canyon_scenery(area, ((-3310, 550, 1450, 1320, 1015), (-2410, 1600, 1720, 1450, 1084),
                         (-700, 1560, 1810, 1270, 1405), (1170, 1800, 1730, 1390, 935),
                         (2670, 1230, 1720, 1350, 1019), (-2390, -1530, 1620, 1280, 934),
                         (-340, -2100, 1720, 1410, 1126), (1735, -1630, 1520, 1200, 935),
                         (3310, -950, 1510, 1300, 990)), basin=-590)
    area.floor("West Comb Trail", (-2550, 0, 0), (1579, 839), SAND, 185)
    area.floor("High Dune Crest", (-522, 26, 208), (1442, 979), SAND, 442)
    area.floor("East Dune Shelf", (2006, 58, 66), (2420, 1009), SAND, 262)
    area.ramp("West Dune Switchback", (-1770, 25, 0), (-1235, 25, 208), 832, SAND, rail=True)
    area.ramp("East Dune Ramp", (196, 26, 208), (808, 37, 66), 896, SAND, rail=True)
    for i, (x, y, z, span) in enumerate(((-2852, 411, 0, 824), (-1840, 411, 0, 145), (-2552, -409, 0, 1570),
                                         (-525, 501, 208, 1400), (-1009, -449, 208, 431),
                                         (-25, -449, 208, 532), (1989, 552, 66, 2374), (-3229, 0, 0, 35),
                                         (2414, -431, 66, 1441), (978, -431, 66, 422), (3210, 0, 66, 39)), 1):
        area.parapet(f"Dune Trail Retaining Edge {i}", (x, y, z), (span, 31 if span > 95 else 838), high=89)
    area.floor("Glass Garden Walk", (-2160, 635, 0), (421, 488), STONE, 168)
    area.floor("Glass Garden Bed", (-2160, 1190, 0), (1050, 677), SAND, 242)
    for side in (-1, 1):
        area.parapet(f"Glass Garden Side Rim {side}", (-2160 + side * 509, 1180, 0), (39, 655), high=95)
        area.parapet(f"Glass Branch Rail {side}", (-2160 + side * 198, 626, 0), (31, 423), high=94)
    area.parapet("Glass Garden Far Rim", (-2160, 1510, 0), (1050, 36), high=94)
    for i, (x, y, size) in enumerate(((-2409, 1008, 155), (-2465, 1301, 219), (-1900, 963, 84),
                                      (-1868, 1279, 153), (-2290, 1422, 106)), 1):
        area.prop(f"Fused Dune Glass {i}", f"/Game/Fantasy_Crystal_Cave/Meshes/Crystals/SM_crystal_0{1 + i % 3}",
                  (x, y, -9), (size * .83, size * .82, size))

    area.ramp("Obelisk Cliff Spur", (-410, -446, 208), (-410, -909, 352), 349, STONE, rail=True)
    area.floor("Obelisk Ridge Platform", (-410, -1190, 352), (848, 596), STONE, 430)
    area.parapet("Obelisk Far Lip", (-410, -1472, 352), (841, 39), high=104)
    for side in (-1, 1):
        area.parapet(f"Obelisk Ridge Side {side}", (-410 + side * 409, -1196, 352), (37, 561), high=108)
    area.prop("Bearing Needle", f"{RUINS}/SM_Column_03", (-151, -1349, 352), (133, 117, 353))
    area.prop("Sanding Rock Base", f"{CANYON}/Cliff/SM_rock_02", (-415, -1485, 82), (687, 444, 264))

    area.ramp("Windbreak Hollow Spur", (1565, -392, 66), (1565, -855, 15), 404, SAND, rail=True)
    area.floor("Windbreak Basin Rest", (1565, -1165, 15), (1058, 720), SAND, 235)
    rest_shelter(area, "Windbreak Tent", (1845, -1382, 15), (330, 288), roof=CLAY)
    for side in (-1, 1):
        area.parapet(f"Windbreak Basin Rim {side}", (1565 + side * 512, -1158, 15), (37, 672), high=100)
    area.parapet("Windbreak Basin Far Lip", (1565, -1508, 15), (1040, 40), high=93)
    for i, x in enumerate((1245, 1398, 1888), 1):
        crate(area, f"Worn Crossing Pack {i}", x, -1287, 15, 73)
    area.frame("High Dune Crest", (-505, 20, 320), (991, 522, 490), 2, 1315, 78, -38)


def sunspire(area):
    canyon_scenery(area, ((-3210, 1040, 1900, 1400, 1128), (-2000, 1900, 1630, 1440, 1419),
                         (-1000, 1394, 1220, 1080, 1077), (868, 1560, 1240, 1270, 1204),
                         (2444, 1690, 1710, 1420, 1370), (3250, 587, 1740, 1330, 1430),
                         (-2080, -1720, 1840, 1360, 1126), (2070, -1770, 1730, 1290, 1249)), basin=-936)
    area.floor("West Survey Mesa", (-2013, 0, 0), (2549, 3220), SAND, 264)
    area.floor("Bridge Stone Cap", (59, 0, 0), (1632, 510), STONE, 152)
    area.ramp("Eastern Rise", (859, 0, 0), (1220, 0, 94), 477, PAVING, rail=True)
    area.floor("Eastern Suncut Terrace", (2232, 0, 94), (2035, 3200), SAND, 320)
    for i, (x, width) in enumerate(((-530, 319), (-221, 294), (120, 272), (439, 298), (722, 197)), 1):
        area.block(f"Bridge Pier Footing {i}", (x, 0, -459), (width, 497, 885), STONE, collision=False)
        area.prop(f"Bridge Span Rib {i}", f"{RUINS}/SM_Large_Arch_01", (x, -9, -788), (width + 103, 544, 657), arch=True)
    for side in (-1, 1):
        for i, x in enumerate((-602, -354, -102, 144, 391, 636, 838), 1):
            area.prop(f"Stone Crossing Rail {side}/{i}", f"{RUINS}/SM_Railing_01_A", (x, side * 238, 0), (251, 31, 117))
        area.parapet(f"Crossing Safety Collision {side}", (56, side * 242, 0), (1633, 39), high=125)
        area.parapet(f"West Lip {side}", (-744, side * 923, 0), (38, 1342), high=116)
        area.parapet(f"East Lip {side}", (1244, side * 923, 94), (38, 1342), high=116)
        area.parapet(f"West Perimeter {side}", (-2008, side * 1582, 0), (2522, 38), high=111)
        area.parapet(f"East Perimeter {side}", (2233, side * 1572, 94), (2020, 38), high=110)
    area.parapet("Far West Ridge Cap", (-3267, 0, 0), (40, 3155), high=106)
    area.parapet("Far East Ridge Cap", (3227, 0, 94), (40, 3145), high=105)

    area.floor("Survey Ledge Footing", (-1850, -1174, 164), (921, 743), STONE, 284)
    area.ramp("Survey Ledge Gangway", (-1850, -462, 0), (-1850, -807, 164), 331, STONE, rail=True)
    area.parapet("Survey Front Rim", (-1850, -1524, 164), (902, 43), high=102)
    area.prop("Bronze Survey Lens", f"{STATION_MESH}/Modular/SM_Large_Gear_01_A", (-1700, -1368, 164), (163, 71, 237))
    area.prop("Survey Marker", f"{RUINS}/SM_Column_03", (-2017, -1427, 164), (86, 92, 252))

    area.floor("Lantern Workers' Court", (-1280, 1135, 0), (981, 731), PAVING, 82)
    rest_shelter(area, "Lantern Workshop", (-1243, 931, 0), (829, 498))
    for i, (x, y) in enumerate(((-1583, 1225), (-1301, 1321), (-1022, 1260)), 1):
        area.prop(f"Repair Lantern {i}", f"{STATION_MESH}/interior_Set/SM_Standing_Light_01", (x, y, 0), (37, 43, 127))
        area.lamp(f"Repair Lamp Pool {i}", (x, y, 116), 4.7, 321)
        crate(area, f"Watch Supply Chest {i}", x + 81, y - 43, 0, 78)

    area.floor("Reservoir Garden Patio", (1971, 1060, 94), (1028, 813), PAVING, 149)
    area.block("Reservoir Basin Stone", (2125, 1276, 127), (371, 342, 66), STONE, shape="Cylinder")
    area.block("Reservoir Ecotone Water", (2125, 1276, 162), (330, 306, 4), WATER, shape="Cylinder", collision=False)
    for i, (x, y, size) in enumerate(((1741, 1247, 510), (2450, 1209, 641), (2630, 789, 575), (2830, 1190, 617)), 1):
        palm(area, f"Reservoir Date Palm {i}", x, y, 94, size, 1 + i % 4)
    for i, (x, y) in enumerate(((1748, 863), (2366, 1406), (2551, 932), (2615, 1302)), 1):
        area.prop(f"Headwater Fern {i}", f"{CANYON}/Grass/SM_plant_01_Group", (x, y, 91), (201, 165, 142))
    area.frame("Stone Crossing", (39, 0, 140), (1020, 532, 591), 2, 1390, 84, -37)


def daylight(area, index):
    sheltered = index == 2
    sun = place(unreal.DirectionalLight, area.label("Daylight"), unreal.Vector(0, 0, 1300),
                unreal.Rotator(pitch=-47 if sheltered else -40, yaw=-133 if sheltered else -52 + index * 11))
    sunlight = sun.get_editor_property("light_component")
    sunlight.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sunlight.set_editor_property("intensity", 2.3 if sheltered else 4.1)
    sunlight.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, area.label("Sky Fill"), unreal.Vector(0, 0, 1250), unreal.Rotator())
    skylight = sky.get_editor_property("light_component")
    skylight.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    skylight.set_editor_property("real_time_capture", True)
    skylight.set_editor_property("intensity", .78 if sheltered else 1.13)
    fog = place(unreal.ExponentialHeightFog, area.label("Distant Haze"), unreal.Vector(0, 0, -303), unreal.Rotator())
    fog_component = fog.get_editor_property("component")
    fog_component.set_editor_property("start_distance", 1130 if sheltered else 1520)
    fog_component.set_editor_property("fog_max_opacity", .46 if sheltered else .34)
    fog_component.set_editor_property("fog_density", .016 if sheltered else .008)
    place(unreal.SkyAtmosphere, area.label("Atmosphere"), unreal.Vector(), unreal.Rotator())
    environment = place(native("ABEnvironmentController"), area.label("Weather and Clock"), unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 922 + index * 33)
    profile.set_editor_property("first_morning", unreal.ABWeather.CLEAR)
    profile.set_editor_property("mist_chance", .22 if index in (0, 3) else .11)
    profile.set_editor_property("rain_chance", .12 if index < 4 else .19)
    profile.set_editor_property("clear_fog", .009 if index < 4 else .006)
    profile.set_editor_property("day_tint", unreal.LinearColor(1.0, .973 if index == 4 else .951, .886, 1.0))
    profile.set_editor_property("sheltered", sheltered)
    for name, value in (("profile", profile), ("use_custom_profile", True), ("sun", sun), ("skylight", sky), ("fog", fog)):
        environment.set_editor_property(name, value)


def neighbors(index):
    if index:
        west = REGIONS[index - 1]
        west_end = (west.key, west.tag, west.name, west.map)
    else:
        west_end = ("deepway-gate", "DeepwayGate", "Deepway Gate", DEEPWAY)
    if index + 1 < len(REGIONS):
        east = REGIONS[index + 1]
        east_end = (east.key, east.tag, east.name, east.map)
    else:
        east_end = ("canopy-road", "CanopyRoad", "Canopy Road", CANOPY)
    return west_end, east_end


def entry_pair(area, side, direction, threshold, style, other):
    x, y, z = threshold
    other_key, other_tag, name, other_map = other
    gatehouse(area, side, threshold, direction, style, name)
    arrival_name = f"{area.region.tag}.From{other_tag}"
    return_name = f"{other_tag}.From{area.region.tag}"
    point = unreal.Vector(x + ARRIVAL_DEPTH * direction, y, z)
    arrival = tagged_start(area.label(side + " Authored Arrival"), arrival_name, point + CAPSULE_OFFSET, 0 if direction > 0 else 180)
    gate = travel_exit(area.label(side + " Exit"), f"{area.region.key}.to-{other_key}", name, other_map, return_name,
                       unreal.Vector(*threshold))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(74, 117, 126))
    return gate, arrival


def navigation_report(world, region, home, edges, discoveries):
    nav = unreal.WBLevelTools

    def project(at, name):
        result = nav.project_navigation_point(world, at + CAPSULE_OFFSET, NAV_EXTENT)
        if result is None or (result - at).length2d() > 46.0 or abs(result.z - at.z) > 50.0:
            raise RuntimeError(f"{region.name} cannot safely reach {name}: expected {at}, projected {result}")
        return result

    def distance(start, stop, name):
        path = nav.find_navigation_path(world, start, stop)
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"{region.name} has a disconnected Recast segment at {name}: {start} → {stop}")
        return round(path.get_path_length(), 1)

    paired = [validate_route(world, home, gate, arrival, edges[1 - index][1], save=False)
              for index, (gate, arrival) in enumerate(edges)]
    starts = [project(arrival.get_actor_location() - CAPSULE_OFFSET, "arrival") for _, arrival in edges]
    exits = [project(gate.get_actor_location() - CAPSULE_OFFSET, "exit") for gate, _ in edges]
    main = [project(unreal.Vector(*sample), f"main trail {i + 1}") for i, sample in enumerate(region.main)]
    for index, (a, b) in enumerate(zip((starts[0], *main), (*main, starts[1]), strict=True), 1):
        distance(a, b, f"trail segment {index}")
        distance(b, a, f"return trail segment {index}")
    main_report = [distance(starts[0], exits[1], "eastward traverse"), distance(starts[1], exits[0], "westward traverse")]
    side_routes = []
    for site, (discovery_id, marker) in zip(region.sites, discoveries, strict=True):
        floor = project(marker.get_actor_location() - CAPSULE_OFFSET, site.name)
        close = min(main, key=lambda at: (at - floor).length2d())
        approach = distance(close, floor, site.name)
        if approach < 525:
            raise RuntimeError(f"{region.name} side site {site.name} is only {approach:.0f} cm off the main route")
        side_routes.append({"id": discovery_id, "floor_cm": [floor.x, floor.y, floor.z], "approach_cm": approach,
                            "return_cm": distance(floor, close, site.name + " return")})
    return {"map": region.map, "edges": paired, "main_walk_cm": main_report, "side_spaces": side_routes}


def commission(index):
    region = REGIONS[index]
    world = world_for(region.map)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    area = Area(region)
    (dustgate, saffron_bazaar, cistern, glass_dunes, sunspire)[index](area)
    daylight(area, index)
    area.frame("Regional Approach", (0, 0, 116), (3500, 1900, 570), 0, 1235, 87)
    label_styles = ("mine", "caravan", "water", "glass", "sun", "cutstone")
    west_name, east_name = neighbors(index)
    edges = (entry_pair(area, "West", 1, region.gate_west, label_styles[index], west_name),
             entry_pair(area, "East", -1, region.gate_east, label_styles[index + 1], east_name))
    x, y, z = region.gate_west
    home = tagged_start(area.label("Default Arrival"), "DefaultArrival", unreal.Vector(x + 500, y + 83, z) + CAPSULE_OFFSET, 0)
    discoveries = tuple(area.discovery(site) for site in region.sites)
    volume = place(unreal.NavMeshBoundsVolume, area.label("Route Navigation"), unreal.Vector(0, 0, 110), unreal.Rotator())
    nav = unreal.WBLevelTools
    if not nav.configure_navigation_volume(volume, unreal.Vector(6740, 3880, 1320)):
        raise RuntimeError(f"Could not configure Ashara navigation at {region.name}")
    yield from wait_for_navigation(world)
    tiles, projected = nav.build_navigation_for_start(volume, home.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError(f"Recast missed the {region.name} player start")
    yield
    report = navigation_report(world, region, home, edges, discoveries)
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {region.name}")
    report["nav_tiles"] = tiles
    unreal.log(f"AB_ASHARA_REGION_SAVED {region.key} {report}")
    return report


def run():
    selected = {key.strip() for key in os.environ.get("AB_ASHARA_LAYOUT", "").split(",") if key.strip()}
    unknown = selected - {region.key for region in REGIONS}
    if unknown:
        raise RuntimeError(f"Unknown Ashara areas {sorted(unknown)}")
    indices = [index for index, region in enumerate(REGIONS) if not selected or region.key in selected]
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport" / "AsharaCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    report = json.loads(output.read_text(encoding="utf-8")) if output.is_file() else {}
    for index in indices:
        report[REGIONS[index].key] = yield from commission(index)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ASHARA_COMMISSION_OK {len(indices)} map(s)")


def main():
    operation = run()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_delta):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration:
            pass
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
