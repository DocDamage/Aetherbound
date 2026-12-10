"""Author Verdanth's five maps, their fifteen detours, and reciprocal threshold travel."""

from functools import cache
import json
import math
import os
from pathlib import Path
from random import Random
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, tagged_start, travel_exit, wait_for_navigation, world_for
from verdanth_layout import BASIN, CANOPY, DISTRICTS, MARKET, TEMPLE, WATCH, discovery_id, neighbors


JUNGLE = "/Game/Jungle_Ruins_Kit"
FOREST = "/Game/Forest_village"
DOCKS = "/Game/Docks/VOL2_Powell"
PROPS = "/Game/Townsmith/Meshes/Props"
STONE = f"{JUNGLE}/Materials/MI_floor"
ROCK = f"{JUNGLE}/Materials/MI_big_rock"
TRIM = f"{JUNGLE}/Materials/MI_Pillar"
WOOD = f"{FOREST}/Materials/MI_wood_modules"
PLANK = f"{DOCKS}/Materials/Instances/MI_Wooden_Planks_Beams_01"
METAL = "/Game/Steampunk_Zepline_Station/Materials/Materials_instances/MI_Bronze_01"
PILLAR = f"{JUNGLE}/Meshes/Pillars/SM_pillar_01"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
OUT = Path(unreal.Paths.project_saved_dir()).resolve()/"Verdanth"
NAV = unreal.WBLevelTools


def v(point):
    return unreal.Vector(*point)


@cache
def asset(path):
    found = ASSETS.load_asset(path)
    if not found:
        raise RuntimeError(f"Missing Verdanth asset {path}")
    return found


@cache
def native(name):
    found = unreal.load_class(None, f"/Script/Aetherbound.{name}")
    if not found:
        raise RuntimeError(f"Missing Aetherbound class {name}")
    return found


class Scene:
    def __init__(self, district):
        self.district = district
        self.world = world_for(district.place.path)
        self.prefix = f"Verdanth {district.place.name} · "
        for actor in ACTORS.get_all_level_actors():
            if actor.get_actor_label().startswith(self.prefix):
                ACTORS.destroy_actor(actor)

    def actor(self, kind, name, location, rotation=None):
        actor = ACTORS.spawn_actor_from_class(kind, location, rotation or unreal.Rotator())
        if not actor:
            raise RuntimeError(f"Could not place {name}")
        actor.set_actor_label(self.prefix+name)
        return actor

    def block(self, name, center, size, material, *, rotation=None, collision=False, shape="Cube", hidden=False):
        actor = self.actor(unreal.StaticMeshActor, name, v(center), rotation)
        component = actor.static_mesh_component
        component.set_static_mesh(asset(f"/Engine/BasicShapes/{shape}"))
        component.set_material(0, asset(material))
        component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
        actor.set_actor_scale3d(v(size)/100.0)
        actor.set_actor_hidden_in_game(hidden)
        NAV.set_component_navigation(component, collision)
        return actor

    def prop(self, name, path, foot, dimensions, yaw=0):
        actor = self.actor(unreal.StaticMeshActor, name, v(foot))
        component = actor.static_mesh_component
        component.set_static_mesh(asset(path))
        component.set_collision_profile_name("NoCollision")
        NAV.set_component_navigation(component, False)
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        actor.set_actor_scale3d(unreal.Vector(dimensions[0]/max(2*extent.x, 1), dimensions[1]/max(2*extent.y, 1),
                                              dimensions[2]/max(2*extent.z, 1)))
        actor.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
        origin, scaled, _ = unreal.SystemLibrary.get_component_bounds(component)
        actor.set_actor_location(v(foot)+actor.get_actor_location()-origin+unreal.Vector(0, 0, scaled.z), False, True)
        return actor

    def placard(self, text, at, *, yaw=-90, size=24):
        actor = self.actor(unreal.TextRenderActor, f"{text} sign", v(at), unreal.Rotator(yaw=yaw))
        label = actor.get_editor_property("text_render")
        label.set_text(unreal.Text(text))
        label.set_world_size(size)
        label.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
        label.set_text_render_color(unreal.Color(255, 240, 191, 255))

    def glow(self, name, point, strength=450, color=(255, 191, 122)):
        actor = self.actor(unreal.PointLight, name, v(point))
        component = actor.get_editor_property("light_component")
        component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("light_color", unreal.Color(*color, 255))
        component.set_editor_property("intensity", strength)
        component.set_editor_property("attenuation_radius", 640)
        component.set_editor_property("cast_shadows", False)


def deck(scene, name, at, width, finish):
    x, y, z = at
    scene.block(name, (x, y, z-27), (width, width, 54), finish, collision=True)


def link(scene, name, a, b, width, material, a_deck, b_deck, rail=False):
    dx, dy = b[0]-a[0], b[1]-a[1]
    run = math.hypot(dx, dy)
    along = unreal.Vector(dx/run, dy/run, 0)
    across = unreal.Vector(-along.y, along.x, 0)
    reach = 0.5/max(abs(along.x), abs(along.y))
    # End just inside the square landings so the ramp does not make a step up at their far edges.
    a_trim = max(0, a_deck*reach-width*.25)
    b_trim = max(0, b_deck*reach-width*.25)
    if a_trim+b_trim > run*.65:
        a_trim *= run*.65/(a_trim+b_trim)
        b_trim = run*.65-a_trim
    start = v(a)+along*a_trim
    end = v(b)-along*b_trim
    rotation = unreal.MathLibrary.find_look_at_rotation(start, end)
    normal = unreal.MathLibrary.get_up_vector(rotation)
    middle = (start+end)*.5
    length = (end-start).length()
    center = middle-normal*20
    scene.block(name, (center.x, center.y, center.z), (length+62, width, 40), material,
                rotation=rotation, collision=True)
    if rail and length >= 420:
        for side in (-1, 1):
            beam = middle+across*side*(width*.5-26)+unreal.Vector(0, 0, 83)
            scene.block(f"{name} rail {side}", (beam.x, beam.y, beam.z), (length-145, 24, 24), WOOD, rotation=rotation)
            wall = beam-unreal.Vector(0, 0, 39)
            scene.block(f"{name} rail collision {side}", (wall.x, wall.y, wall.z), (length-150, 20, 87), WOOD,
                        rotation=rotation, collision=True, hidden=True)
            for index, alpha in enumerate((.20, .51, .80)):
                foot = start+(end-start)*alpha+across*side*(width*.5-26)+unreal.Vector(0, 0, 42)
                scene.block(f"{name} rail support {side}/{index}", (foot.x, foot.y, foot.z), (24, 24, 96), WOOD)


def route(scene):
    district = scene.district
    boardwalk = district.place in (BASIN, WATCH)
    floor = PLANK if boardwalk else STONE
    main = district.main
    # Wide stopping courts square up the diagonals and give the party room to turn.
    for index, point in enumerate(main):
        width = 710 if index in (0, len(main)-1) else district.court_width
        deck(scene, f"Main court {index}", point, width, floor)
        if boardwalk and index not in (0, len(main)-1):
            for side in (-1, 1):
                scene.block(f"Pier cap {index}/{side}", (point[0], point[1]+side*(width*.5-80), point[2]-132),
                            (width-90, 112, 205), WOOD)
    for i, (a, b) in enumerate(zip(main, main[1:])):
        a_width = 710 if i == 0 else district.court_width
        b_width = 710 if i == len(main)-2 else district.court_width
        link(scene, f"Main passage {i+1}", a, b, district.route_width, floor, a_width, b_width, boardwalk)
    for side in district.side_areas:
        court_width = 920 if district.place != MARKET else 1080
        finish = PLANK if boardwalk or side.character in ("lookout", "dock", "market") else STONE
        deck(scene, side.title, side.at, court_width, finish)
        for connection in side.connects:
            link(scene, f"{side.title} path from court {connection}", main[connection], side.at,
                 575 if boardwalk else 630, finish, district.court_width, court_width, boardwalk)
        add_discovery(scene, side)


def entry(scene, index, dest, door, style):
    point = scene.district.main[0 if index == 0 else -1]
    x, y, z = point
    inward = 1 if index == 0 else -1
    arrival_yaw = 0 if index == 0 else 180
    finish = STONE if style == "stone" else WOOD
    feet = (x, y, z)
    for lor in (-1, 1):
        side_y = y+lor*241
        if style == "stone":
            scene.prop(f"{door} pillar {lor}", PILLAR, (x, side_y, z), (176, 142, 375), 90)
            scene.prop(f"{door} wing {lor}", f"{JUNGLE}/Meshes/Stone/SM_stone_construction_01",
                       (x+inward*30, y+lor*491, z-140), (267, 336, 432), 90)
        else:
            scene.block(f"{door} pier {lor}", (x, side_y, z+175), (120, 111, 350), finish, collision=True)
            scene.prop(f"{door} outside pier {lor}", f"{FOREST}/Meshes/Kit/SM_fence_01",
                       (x, y+lor*470, z-36), (235, 125, 180), 90)
        scene.block(f"{door} jamb {lor}", (x, side_y, z+134), (138, 106, 268), finish,
                    collision=True, hidden=style == "stone")
        scene.prop(f"{door} waylamp {lor}", f"{DOCKS}/Meshes/SM_Lamp", (x+inward*84, side_y, z+216), (38, 46, 79))
        scene.glow(f"{door} lamp {lor}", (x+inward*105, side_y, z+266), 430)
    scene.block(f"{door} lintel", (x, y, z+348), (153, 610, 72), finish)
    scene.block(f"{door} sill", (x, y, z+1), (155, 370, 4), TRIM if style == "stone" else PLANK)
    scene.placard(door, (x+inward*82, y, z+357), yaw=arrival_yaw, size=30)
    for i in range(5):
        run = 295 + i*62
        top = z-15*(i+1)
        scene.block(f"{door} exterior step {i+1}", (x-inward*run, y, top-15), (108, 470, 30),
                    STONE if style == "stone" else PLANK, collision=True)
    gate = travel_exit(scene.prefix+f"{door} threshold", scene.district.place.exit_to(dest), dest.name,
                       dest.path, dest.from_place(scene.district.place), v(feet))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(88, 139, 114))
    arrival = tagged_start(scene.prefix+f"Arrival from {dest.name}", scene.district.place.from_place(dest),
                           unreal.Vector(x+inward*435, y, z)+CAPSULE_OFFSET, arrival_yaw)
    return gate, arrival


def statue(scene, name, foot, yaw=0):
    scene.prop(name, f"{JUNGLE}/Meshes/Stone/SM_stone_group_01", foot, (209, 187, 230), yaw)


def counter(scene, name, point, product=None):
    x, y, z = point
    scene.block(f"{name} worktop", (x, y, z+87), (205, 68, 18), WOOD)
    for side in (-1, 1):
        scene.block(f"{name} foot {side}", (x+side*73, y, z+46), (33, 43, 88), WOOD)
    if product:
        for side in (-1, 0, 1):
            scene.prop(f"{name} goods {side}", f"{PROPS}/{product}", (x+side*56, y, z+95), (38, 34, 45), side*34)


def side_architecture(scene, side):
    x, y, z = side.at
    kind = side.character
    label = side.title
    # Keep the near half of each landing open and place the point of interest behind the prompt.
    if kind == "well":
        scene.block("Fern Well drum", (x, y+264, z+39), (183, 183, 78), ROCK, shape="Cylinder")
        scene.block("Fern Well water surface", (x, y+264, z+80), (143, 143, 2), f"{JUNGLE}/Materials/MI_water_02", shape="Cylinder")
        scene.prop("Fern Well carved rim", f"{JUNGLE}/Meshes/Pillars/SM_pillar_base_01", (x, y+264, z+12), (235, 238, 65))
        statue(scene, "Fern Well water marks", (x+165, y+291, z), -28)
    elif kind in ("garden", "lookout"):
        for index, offset in enumerate((-284, -161, 167, 293)):
            scene.prop(f"{label} plants {index}", f"{JUNGLE}/Meshes/Plants/SM_plant_{5+index:02}",
                       (x+offset, y+296, z), (145, 135, 112+26*index), index*37)
        if kind == "garden":
            scene.block(f"{label} spill bed", (x, y+246, z+19), (295, 136, 39), ROCK)
            scene.prop(f"{label} orchid roots", f"{JUNGLE}/Meshes/Plants/SM_plant_16", (x, y+239, z+31), (180, 160, 136))
        else:
            scene.prop(f"{label} shelter", f"{FOREST}/Meshes/Kit/SM_small_roof_02",
                       (x, y+264, z+267), (430, 211, 130), 0)
            for side_offset in (-184, 184):
                scene.block(f"{label} shelter post {side_offset}", (x+side_offset, y+325, z+143), (34, 32, 286), WOOD)
            counter(scene, f"{label} sketch table", (x, y+232, z), "SM_Prop_Book_G")
    elif kind in ("dyes", "market", "ledger"):
        for offset in (-212, 0, 212):
            counter(scene, f"{label} counter {offset}", (x+offset, y+246, z),
                    {"dyes": "SM_Jar_01", "market": "SM_basketA_a1", "ledger": "SM_Bottle_01"}[kind])
        if kind != "ledger":
            scene.prop(f"{label} high eave", f"{FOREST}/Meshes/Kit/SM_small_roof_01", (x, y+338, z+295), (712, 279, 155))
            for offset in (-322, 322):
                scene.block(f"{label} high eave post {offset}", (x+offset, y+367, z+144), (45, 44, 288), WOOD)
        else:
            for i in range(4):
                scene.block(f"{label} gauge tube {i}", (x-139+91*i, y+313, z+165+18*i),
                            (28, 28, 136+36*i), METAL, shape="Cylinder")
    elif kind == "dock":
        scene.prop(f"{label} moored skiff", f"{DOCKS}/Meshes/SM_Boat_NN_17a", (x+38, y+588, z-126), (570, 187, 134), 8)
        for offset in (-208, 211):
            scene.block(f"{label} mooring post {offset}", (x+offset, y+336, z+58), (57, 55, 115), WOOD)
            scene.prop(f"{label} rope {offset}", f"{PROPS}/RopeWrapped/SM_Rope-Wrap-LongStraight",
                       (x+offset, y+318, z+58), (86, 35, 68), 90)
    elif kind == "archive":
        for index, offset in enumerate((-300, -148, 0, 148, 300)):
            scene.prop(f"{label} stela {index}", PILLAR, (x+offset, y+314, z), (109, 124, 267-20*abs(index-2)))
        counter(scene, f"{label} archive copies", (x, y+181, z), "SM_Prop_Book_G")
    elif kind == "choir":
        for i in range(5):
            angle = math.radians(28+31*i)
            scene.prop(f"{label} echo column {i}", PILLAR, (x+310*math.cos(angle), y+98+257*math.sin(angle), z),
                       (101, 104, 285+14*i), 90)
        scene.block("Choir listening stone", (x, y+177, z+44), (155, 139, 88), TRIM, shape="Cylinder")
    elif kind == "orrery":
        scene.block("Eclipse ring footing", (x, y+280, z+60), (295, 295, 120), ROCK, shape="Cylinder")
        scene.block("Eclipse ring field", (x, y+280, z+123), (265, 265, 7), METAL, shape="Cylinder")
        for i in range(5):
            angle = math.pi*.40*i
            scene.block(f"Eclipse notch {i}", (x+99*math.cos(angle), y+280+99*math.sin(angle), z+135),
                        (22, 22, 20), STONE, shape="Cylinder")
        scene.block("Eclipse sighting pin", (x, y+280, z+171), (18, 18, 100), TRIM, shape="Cylinder")
    else:
        for offset in (-180, 180):
            scene.prop(f"{label} column {offset}", PILLAR, (x+offset, y+326, z), (148, 145, 419))
        scene.block("River watch bell beam", (x, y+326, z+393), (484, 109, 68), WOOD)
        for offset, diameter in ((-87, 139), (87, 103)):
            scene.block(f"River watch bell {offset}", (x+offset, y+326, z+286), (diameter, diameter, 152), METAL, shape="Cone")
            scene.block(f"River watch clapper {offset}", (x+offset, y+326, z+205), (36, 36, 69), METAL, shape="Cylinder")
    scene.placard(label, (x, y+84, z+175), size=25)


def add_discovery(scene, side):
    side_architecture(scene, side)
    marker = scene.actor(native("ABDiscoveryMarker"), side.title+" discovery", v(side.at)+CAPSULE_OFFSET)
    marker.set_editor_property("discovery_id", discovery_id(scene.district, side))
    marker.set_editor_property("interaction_label", unreal.Text(f"Inspect {side.title}"))
    marker.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(109, 110, 116))
    record = unreal.ABDiscoveryEntry()
    record.set_editor_property("title", unreal.Text(side.title))
    record.set_editor_property("location", unreal.Text(scene.district.place.name))
    record.set_editor_property("details", unreal.Text(side.summary))
    marker.set_editor_property("entry", record)


def scatter(scene):
    district = scene.district
    number = DISTRICTS.index(district)
    rng = Random(4720+number)
    background = -465 if district.water else -340
    scene.block("Lower terrain mass", (0, 0, background-160), (18100, 14800, 319), ROCK)
    if district.water:
        scene.prop("River surface", f"{JUNGLE}/Meshes/Water/SM_water_plane", (0, 0, -112), (15800, 10700, 2))
    for sign in (-1, 1):
        for i in range(10):
            x = -5780+i*1270+rng.randrange(-170, 171)
            y = sign*(rng.randrange(2980, 3900)+(460 if district.water else 0))
            tall = rng.randrange(480, 920) if district.place != MARKET else rng.randrange(440, 670)
            scene.prop(f"Ridge rock {sign}/{i}", f"{JUNGLE}/Meshes/Rocks/SM_rock_{1+i%3:02}", (x, y, background-35),
                       (rng.randrange(980, 1580), rng.randrange(970, 1550), tall), 90*(i%4))
            if district.place != MARKET or i % 2 == 0:
                specimen = "SM_palm_tree_01" if district.place == WATCH and i % 3 == 0 else f"SM_tree_{1+i%3:02}"
                scene.prop(f"Canopy tree {sign}/{i}", f"{JUNGLE}/Meshes/Tree/{specimen}", (x+160, y+sign*284, background+tall*.54),
                           (rng.randrange(650, 950), rng.randrange(620, 890), rng.randrange(750, 1320)), 23*i)
    for i, point in enumerate(district.main[1:-1]):
        x, y, z = point
        sign = 1 if i%2 == 0 else -1
        for j, shift in enumerate((-259, 18, 294)):
            scene.prop(f"Pathside growth {i}/{j}", f"{JUNGLE}/Meshes/Plants/SM_plant_{1+(i*3+j)%17:02}",
                       (x+shift, y+sign*(district.court_width*.51+rng.randrange(14, 75)), z-49),
                       (rng.randrange(115, 230), rng.randrange(105, 191), rng.randrange(115, 222)), j*66)
    for side in district.side_areas:
        x, y, z = side.at
        for i, shift in enumerate((-338, -167, 174, 346)):
            scene.prop(f"{side.title} growth {i}", f"{JUNGLE}/Meshes/Plants/SM_plant_{10+i:02}",
                       (x+shift, y+414, z-18), (141, 138, 113), rng.randrange(0, 360))


def landmarks(scene):
    district = scene.district
    x, y, z = district.main[3]
    if district.place == CANOPY:
        for index, offset in enumerate((-740, 570)):
            scene.prop(f"Split boulder {index}", f"{JUNGLE}/Meshes/Rocks/SM_rock_0{index+1}",
                       (x+offset, y+759, z-175), (680, 530, 594), 90*index)
        scene.prop("Creekfall face", f"{JUNGLE}/Meshes/Stone/SM_stone_group_02", (x-1270, y+1070, -227), (880, 490, 554), 24)
    elif district.place == MARKET:
        for i, offset in enumerate((-1370, -760, 825, 1500)):
            house = "SM_small_circular_building" if i % 2 == 0 else "SM_small_wood_building"
            scene.prop(f"Rainmarket shop {i}", f"{FOREST}/Meshes/Kit/{house}", (x+offset, y+833+(i%2)*113, z-27),
                       (508, 455, 485+53*i), 180)
        for i, (who, offset) in enumerate((("Shopkeeper", 205), ("Pell", -190))):
            counter(scene, f"Street market stall {i}", (x+offset, y+567, z), "SM_Jar_02")
            actor = scene.actor(unreal.SkeletalMeshActor, f"Market vendor {i}", unreal.Vector(x+offset, y+634, z), unreal.Rotator(yaw=180))
            actor.skeletal_mesh_component.set_skeletal_mesh_asset(asset(f"/Game/Aetherbound/Characters/Townsfolk/{who}/SK_{who}"))
            actor.skeletal_mesh_component.set_collision_profile_name("NoCollision")
    elif district.place == BASIN:
        for i, offset in enumerate((-880, 590, 1300)):
            scene.prop(f"Flooded pillar {i}", PILLAR, (x+offset, y+800, -178), (220, 187, 365+37*i), yaw=15*i)
        scene.prop("Half-drowned stone court", f"{JUNGLE}/Meshes/Stone/SM_stone_construction_03", (x+710, y+1250, -260),
                   (1110, 660, 473), yaw=30)
    elif district.place == TEMPLE:
        scene.prop("Temple sanctuary dome", f"{JUNGLE}/Meshes/Dome/SM_dome_building_02", (x-594, y+974, z-232),
                   (1030, 826, 819), yaw=85)
        for i, offset in enumerate((-1507, -1175, 151, 591)):
            scene.prop(f"Temple aisle column {i}", PILLAR, (x+offset, y+746, z-87), (182, 172, 526), 13*i)
        scene.glow("Temple sanctuary light", (x-572, y+663, z+163), 660)
    else:
        scene.prop("Estuary lamp tower", f"{FOREST}/Meshes/Kit/SM_round_house02", (x-655, y+1050, -87), (657, 598, 998), yaw=180)
        scene.prop("Estuary landing skiff", f"{DOCKS}/Meshes/SM_Boat_NN_14d", (x+610, y+911, -123), (581, 254, 204), 17)
        scene.glow("Estuary watch beacon", (x-640, y+839, z+520), 950)


def lighting(scene):
    district = scene.district
    index = DISTRICTS.index(district)
    sun = scene.actor(unreal.DirectionalLight, "Daylight", unreal.Vector(0, 0, 835), unreal.Rotator(pitch=-49, yaw=-116+15*index))
    sunlight = sun.get_editor_property("light_component")
    sunlight.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sunlight.set_editor_property("intensity", 3.7)
    sunlight.set_editor_property("light_color", unreal.Color(*district.light, 255))
    sunlight.set_editor_property("atmosphere_sun_light", True)
    sky = scene.actor(unreal.SkyLight, "Sky fill", unreal.Vector(0, 0, 900))
    fill = sky.get_editor_property("light_component")
    fill.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fill.set_editor_property("real_time_capture", True)
    fill.set_editor_property("intensity", 1.13)
    fog = scene.actor(unreal.ExponentialHeightFog, "Canopy haze", unreal.Vector(0, 0, -222))
    fog.get_editor_property("component").set_editor_property("start_distance", 1650)
    fog.get_editor_property("component").set_editor_property("fog_max_opacity", .37)
    scene.actor(unreal.SkyAtmosphere, "Atmosphere", unreal.Vector())
    controller = scene.actor(native("ABEnvironmentController"), "Regional weather", unreal.Vector())
    settings = unreal.ABRegionalEnvironment()
    settings.set_editor_property("seed", 570+index)
    settings.set_editor_property("first_morning", unreal.ABWeather.CLEAR)
    settings.set_editor_property("rain_chance", .33 if district.water else .24)
    settings.set_editor_property("mist_chance", .35 if district.water else .18)
    settings.set_editor_property("clear_fog", .014 if district.water else .01)
    settings.set_editor_property("day_tint", unreal.LinearColor(*(component/255 for component in district.light), 1))
    for property_name, value in (("profile", settings), ("use_custom_profile", True), ("sun", sun), ("skylight", sky), ("fog", fog)):
        controller.set_editor_property(property_name, value)
    camera = scene.actor(native("ABCameraZone"), "Regional camera", unreal.Vector(0, 0, 160))
    camera.set_editor_property("zone_id", f"verdanth.{district.place.slug}.camera")
    camera.set_editor_property("priority", 2)
    camera.get_editor_property("bounds").set_box_extent(unreal.Vector(5400, 3170, 750))
    rule = camera.get_editor_property("local_settings")
    rule.set_editor_property("distance", 1145.0 if district.place != MARKET else 1220.0)
    rule.set_editor_property("fov", 54.0)
    rule.set_editor_property("focus_height", 45.0)
    rule.set_editor_property("follow_rotation", unreal.Rotator(yaw=84, pitch=-48 if district.water else -42))
    camera.set_editor_property("local_settings", rule)


def project(world, point, label):
    result = NAV.project_navigation_point(world, point, NAV_EXTENT)
    if not result or (result-point).length2d() > 28:
        raise RuntimeError(f"{label} misses Recast at {point}")
    return result


def path_length(world, a, b, label):
    path = NAV.find_navigation_path(world, a, b)
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"No complete Recast path for {label}: {a} → {b}")
    return round(path.get_path_length())


def commission(district):
    scene = Scene(district)
    scene.world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    scatter(scene)
    route(scene)
    landmarks(scene)
    lighting(scene)
    exits = [entry(scene, index, *destination) for index, destination in enumerate(neighbors(district.place))]
    first = exits[0][1].get_actor_location()
    tagged_start(scene.prefix+"Default arrival", "DefaultArrival", first+unreal.Vector(74, 138, 0), 0)
    volume = scene.actor(unreal.NavMeshBoundsVolume, "Regional navigation", unreal.Vector(0, 0, 140))
    if not NAV.configure_navigation_volume(volume, unreal.Vector(10900, 6140, 1700)):
        raise RuntimeError(f"Could not configure navigation in {district.place.name}")
    yield from wait_for_navigation(scene.world)
    tiles, projected = NAV.build_navigation_for_start(volume, first)
    if not tiles or not projected:
        raise RuntimeError(f"Missing Recast tiles or start in {district.place.name}")
    yield from wait_for_navigation(scene.world)
    travel = []
    coordinates = []
    for gate, arrival in exits:
        goal = project(scene.world, gate.get_actor_location(), gate.get_actor_label())
        landing = project(scene.world, arrival.get_actor_location(), arrival.get_actor_label())
        separation = path_length(scene.world, landing, goal, gate.get_actor_label())
        if separation < 330:
            raise RuntimeError(f"{arrival.get_actor_label()} overlaps its return threshold")
        coordinates.append(landing)
        travel.append({"exit_id": str(gate.get_editor_property("exit_id")),
                       "arrival_tag": str(arrival.get_editor_property("player_start_tag")), "apron_length_cm": separation})
    sides = {}
    for side in district.side_areas:
        sample = project(scene.world, v(side.at)+CAPSULE_OFFSET, side.title)
        approaches = [project(scene.world, v(district.main[index])+CAPSULE_OFFSET, side.title) for index in side.connects]
        sides[discovery_id(district, side)] = [path_length(scene.world, approach, sample, side.title) for approach in approaches]
    through = path_length(scene.world, coordinates[0], coordinates[1], district.place.name)
    if through < 7100 or not LEVELS.save_current_level():
        raise RuntimeError(f"Map {district.place.name} did not save or its main route is too short: {through} cm")
    return {"map": district.place.path, "tiles": tiles, "thresholds": travel, "through_cm": through, "detours_cm": sides}


def main():
    requested = os.environ.get("AB_VERDANTH_AREAS", "").split(",")
    districts = [district for district in DISTRICTS if requested == [""] or district.place.key in requested]
    if not districts:
        raise RuntimeError("No matching Verdanth areas requested")
    OUT.mkdir(parents=True, exist_ok=True)

    def run():
        report = {}
        for district in districts:
            entry_report = yield from commission(district)
            report[district.place.key] = entry_report
            (OUT/"Commission.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
            unreal.log(f"AB_VERDANTH_MAP_SAVED {entry_report}")
            yield
        unreal.log(f"AB_VERDANTH_COMMISSION_OK {len(report)} maps")

    operation = run()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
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
