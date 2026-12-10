"""Build Splitbank Hamlet and join it to two navigable points in Whisperwood."""

from functools import cache
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, ground, place, tagged_start,
    travel_exit, validate_route, wait_for_navigation, world_for,
)


FOREST = "/Game/Aetherbound/World/Eldervale/Whisperwood/L_Whisperwood"
HAMLET = "/Game/Aetherbound/World/Eldervale/Whisperwood/Hamlet/L_WhisperwoodHamlet"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
KIT = "/Game/Forest_village/Meshes"
WOOD = "/Game/WoodenStructures/Asset/Mesh/ModularWood"
ROCKS = "/Game/RocksSet/Asset"
BIRCH = "/Game/StyleHex_Studio/Stylized_Anime_Series/FREE_Stylized_Birch_Forest/Meshes/Trees"
RIVER_MATERIALS = "/Game/Hivemind/Medieval_Docks/Materials/instances"
DECK_HEIGHT = 88
BRIDGE = (0, 0, DECK_HEIGHT)
TALLY = (-970, 373, 0)
TALLY_ID = "eldervale.whisperwood.hamlet-tally"
GATE_POST_OFFSET = 158
GATE_LANDING_DEPTH = 350
SIDES = (
    ("West", -1, "whisperwood.to-hamlet-west", "hamlet.to-whisperwood-west"),
    ("East", 1, "whisperwood.to-hamlet-east", "hamlet.to-whisperwood-east"),
)


@cache
def asset(path):
    obj = ASSETS.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing Splitbank dependency {path}")
    return obj


def mesh_actor(label, mesh, position, yaw=0, collision=False):
    actor = place(unreal.StaticMeshActor, f"Splitbank {label}", unreal.Vector(*position), unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(mesh))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor, component


def block(label, material, xyz, size, *, hidden=False):
    actor, component = mesh_actor(label, "/Engine/BasicShapes/Cube", xyz, collision=True)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    component.set_material(0, material)
    actor.set_actor_hidden_in_game(hidden)
    return actor


def prop(label, mesh, base, size, yaw=0, *, vegetation=False):
    actor, component = mesh_actor(label, mesh, base, yaw)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    x, y = (extent.y, extent.x) if yaw % 180 == 90 else (extent.x, extent.y)
    width, depth = (size[1], size[0]) if yaw % 180 == 90 else size[:2]
    actor.set_actor_scale3d(unreal.Vector(width / (2 * x), depth / (2 * y), size[2] / (2 * extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*base) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    if vegetation:
        component.set_editor_property("component_tags", ["AB.Occlusion.Vegetation"])
        unreal.WBLevelTools.set_camera_occlusion_trace(component, True)
    return actor


@cache
def lantern_material():
    name = "M_SplitbankAmberLantern"
    directory = HAMLET.rsplit("/", 1)[0] + "/Art"
    path = f"{directory}/{name}"
    graph = unreal.MaterialEditingLibrary
    if ASSETS.does_asset_exist(path):
        material = asset(path)
        graph.delete_all_material_expressions(material)
    else:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, directory, unreal.Material, unreal.MaterialFactoryNew())
    samples = {}
    for i, channel in enumerate(("D", "E")):
        texture = asset(f"/Game/Forest_village/Textures/T_lantern/T_lantern_{channel}")
        sample = graph.create_material_expression(material, unreal.MaterialExpressionTextureSample, -540, i * 260)
        sample.set_editor_property("texture", texture)
        sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
                                   if texture.get_editor_property("srgb")
                                   else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        samples[channel] = sample
    amber = graph.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -540, 530)
    amber.set_editor_property("constant", unreal.LinearColor(.24, .095, .031, 1.0))
    glow = graph.create_material_expression(material, unreal.MaterialExpressionMultiply, -280, 260)
    roughness = graph.create_material_expression(material, unreal.MaterialExpressionConstant, -270, 450)
    roughness.set_editor_property("r", .68)
    if not all((graph.connect_material_property(samples["D"], "RGB", unreal.MaterialProperty.MP_BASE_COLOR),
                graph.connect_material_expressions(samples["E"], "RGB", glow, "A"),
                graph.connect_material_expressions(amber, "", glow, "B"),
                graph.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR),
                graph.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS))):
        raise RuntimeError("Could not connect the Splitbank amber lantern surface")
    graph.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, False):
        raise RuntimeError("Could not save the Splitbank amber lantern material")
    return material


def lantern(label, position, size):
    model = prop(label, f"{KIT}/Lantern/SM_lantern", position, size)
    model.static_mesh_component.set_material(0, lantern_material())


def sign(label, text, position, yaw=-90, size=26, pitch=25):
    actor = place(unreal.TextRenderActor, f"Splitbank {label}", unreal.Vector(*position),
                  unreal.Rotator(pitch=pitch, yaw=yaw))
    lettering = actor.get_editor_property("text_render")
    lettering.set_text(unreal.Text(text))
    lettering.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    lettering.set_world_size(size)
    lettering.set_text_render_color(unreal.Color(r=242, g=230, b=190, a=255))


def entrance_camera(label, anchor, inward):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    zone = place(kind, "Splitbank " + label + " Gate Camera", anchor + unreal.Vector(inward * 255, 0, 155),
                 unreal.Rotator())
    zone.set_editor_property("zone_id", "splitbank.gate." + label.lower().replace(" ", "-"))
    zone.set_editor_property("priority", 4)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(510, 535, 430))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-34, yaw=55 if inward > 0 else 125))
    settings.set_editor_property("distance", 1260.0)
    settings.set_editor_property("focus_height", 45.0)
    settings.set_editor_property("fov", 52.0)
    zone.set_editor_property("local_settings", settings)


def trail_gateway(world, side, anchor, inward, *, in_forest):
    """Dress both sides of a link with the same timber and signal lights."""
    label = ("Forest " if in_forest else "Hamlet ") + side
    prefix = label + " Gate"
    name = "West Birch Gate" if side == "West" else "East Creek Gate"
    signal = unreal.Color(r=255, g=171, b=104, a=255)
    timber = f"{KIT}/Kit/SM_wood_beam"
    trim = asset("/Game/Forest_village/Materials/MI_wood_modules")

    def elevation(x, y):
        if in_forest:
            return ground(world, x, y, top=anchor.z + 500, bottom=anchor.z - 500).z
        return anchor.z

    bases = {bank: elevation(anchor.x, anchor.y + bank * GATE_POST_OFFSET) - 7 for bank in (-1, 1)}
    underside = max(bases.values()) + 280
    for bank, base_z in bases.items():
        y = anchor.y + bank * GATE_POST_OFFSET
        height = underside - base_z + 9
        post = prop(f"{prefix} Upright {bank}", timber, (anchor.x, y, base_z), (45, 44, height))
        post.set_editor_property("tags", [f"Splitbank.Gate.{side}.Post"])
        block(f"{prefix} Upright Collision {bank}", trim, (anchor.x, y, base_z + height / 2),
              (44, 42, height), hidden=True)
        prop(f"{prefix} Stone Foot {bank}", f"{ROCKS}/Mesh/SM_RockBoulder_02",
             (anchor.x, y + bank * 11, base_z - 5), (97, 98, 68), 90)
        wing_x, wing_y = anchor.x + inward * 29, anchor.y + bank * 316
        wing_z = elevation(wing_x, wing_y)
        prop(f"{prefix} Fence Wing {bank}", f"{WOOD}/SM_WoodenFence_01",
             (wing_x, wing_y, wing_z - 14), (76, 268, 123), 90)
        for i, (distance, spread, width) in enumerate(((-123, 278, 153), (-96, 440, 193)), 1):
            x, y = anchor.x + inward * distance, anchor.y + bank * spread
            prop(f"{prefix} Boundary Boulder {bank}/{i}", f"{ROCKS}/Mesh/SM_RockBoulder_0{i}",
                 (x, y, elevation(x, y) - 17), (width, width, width * .65), 90)

    lintel = prop(f"{prefix} Lintel", timber, (anchor.x, anchor.y, underside), (65, 408, 43), 90)
    lintel.set_editor_property("tags", [f"Splitbank.Gate.{side}.Lintel"])
    if side == "West":
        prop(prefix + " Timber Cap", f"{KIT}/Kit/SM_plank_single", (anchor.x, anchor.y, underside + 42),
             (105, 450, 28), 90)
    else:
        prop(prefix + " Shingled Cap", f"{KIT}/Kit/SM_roof_square", (anchor.x, anchor.y, underside + 31),
             (175, 472, 114))
    for i, bank in enumerate((-1, 1), 1):
        y = anchor.y + bank * 138
        lantern(f"{prefix} Lantern {i}", (anchor.x, y, underside - 76), (36, 38, 60))
        glow = place(unreal.PointLight, f"Splitbank {prefix} Light {i}",
                     unreal.Vector(anchor.x + inward * 13, y, underside - 63), unreal.Rotator())
        light = glow.get_component_by_class(unreal.PointLightComponent)
        light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity", 7.0)
        light.set_editor_property("attenuation_radius", 215.0)
        light.set_editor_property("light_color", signal)
        light.set_editor_property("cast_shadows", False)
    plaque_x, plaque_y = anchor.x + inward * 108, anchor.y - 176
    plaque_z = elevation(plaque_x, plaque_y) + 178
    prop(prefix + " Placard", f"{KIT}/Kit/SM_plank_single", (plaque_x, plaque_y, plaque_z), (212, 19, 48))
    sign(prefix + " Name", name, (plaque_x, plaque_y - 24, plaque_z + 34), size=24, pitch=0)
    entrance_camera(label, anchor, inward)


def remove_old_wayposts(labels):
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() in labels:
            ACTORS.destroy_actor(actor)


def stone_banks():
    """Dress the existing collision banks with an irregular rubble shoreline."""
    for side in (-1, 1):
        for i, y in enumerate((-948, -743, -566, -381, -228, 231, 378, 551, 730, 952)):
            x = side * (572 - (i * 41 % 58))
            depth = 178 + (i * 19 % 67)
            prop(f"Creek Revetment {side}/{i}", f"{ROCKS}/Mesh/SM_RockBoulder_0{1 + i % 3}",
                 (x, y, -174), (148 + i * 31 % 79, depth, 156 + i * 13 % 55), 90 * (i % 4))
        for bank in (-1, 1):
            for i, x in enumerate((684, 774, 914, 1049, 1196, 1354, 1536, 1687)):
                y = bank * (586 + i * 39 % 47)
                width = 124 + i * 23 % 57
                prop(f"Trail Bank Stone {side}/{bank}/{i}", f"{ROCKS}/Mesh/SM_RockBoulder_0{1 + i % 3}",
                     (side * x, y, -69), (width, 91 + i * 13 % 57, 73 + i * 17 % 43), 90 * (i % 4))


def terrain_and_footbridge():
    trail = asset(f"{ROCKS}/Material/MaterialInstances/Tiling/MI_GroundDirt_03_01")
    moss = asset("/Game/Forest_village/Materials/MI_moss")
    trim = asset("/Game/Forest_village/Materials/MI_wood_modules")
    floor = asset(f"{RIVER_MATERIALS}/MI_WoodPlanks")
    for label, side in (("West", -1), ("East", 1)):
        block(f"{label} Trail Bank", trail, (side * 1210, 0, -105), (1232, 1190, 210))
        block(f"{label} Outer Woodland", moss, (side * 2675, 0, -194), (4150, 5700, 260))
        for border in (-1, 1):
            block(f"{label} Trail Perimeter {border}", trail, (side * 1225, border * 615, 36),
                  (1220, 41, 94), hidden=True)
        for bank in (-1, 1):
            block(f"{label} Creek Bank Edge {bank}", trail, (side * 600, bank * 435, 39),
                  (38, 328, 105), hidden=True)
        block(f"{label} Reserve Trail End", trail, (side * 1795, 0, 46), (45, 1200, 125), hidden=True)

        for i in range(4):
            x, top = side * (416 + 72 * i), DECK_HEIGHT - 22 * i
            block(f"{label} Stair {i + 1}", trim, (x, 0, top - 108), (74, 420, 216), hidden=True)
            tread = prop(f"{label} Stair Tread {i + 1}", f"{WOOD}/SM_WoodenFloor_02", (x, 0, top - 19),
                         (74, 420, 19))
            tread.static_mesh_component.set_material(0, floor)
        for y in (-211, 211):
            block(f"{label} Stair Barrier {y}", trim, (side * 528, y, 86), (307, 26, 148), hidden=True)
            prop(f"{label} Stair Rail {y}", f"{WOOD}/SM_WoodenFence_01", (side * 522, y, 25), (306, 35, 119), 0)
    block("Bridge Span Collision", trim, (0, 0, DECK_HEIGHT - 29), (762, 420, 58), hidden=True)
    for i, x in enumerate((-304, -152, 0, 152, 304), 1):
        boards = prop(f"Bridge Boards {i}", "/Engine/BasicShapes/Cube", (x, 0, DECK_HEIGHT - 18), (153, 426, 18))
        boards.static_mesh_component.set_material(0, floor)
        for y in (-207, 207):
            prop(f"Bridge Rail {i}/{y}", f"{WOOD}/SM_WoodenFence_03", (x, y, DECK_HEIGHT), (152, 33, 112))
    for y in (-209, 209):
        block(f"Bridge Rail Collision {y}", trim, (0, y, 146), (770, 32, 122), hidden=True)
    for x in (-273, 0, 273):
        for y in (-181, 181):
            prop(f"Bridge Timber Pile {x}/{y}", f"{KIT}/Kit/SM_wood_beam", (x, y, -176), (70, 61, 253))
    water, component = mesh_actor("Splitbank Creek", "/Engine/BasicShapes/Plane", (0, 0, -136))
    water.set_actor_scale3d(unreal.Vector(18, 62, 1))
    component.set_material(0, asset(f"{RIVER_MATERIALS}/MI_Water"))
    component.set_editor_property("cast_shadow", False)
    stone_banks()


def dress_hamlet():
    wood = asset("/Game/Forest_village/Materials/MI_wood")
    for name, x, y, width, height, variant, yaw in (
        ("Forester Hut", -1120, 690, 460, 320, "SM_round_house", 180),
        ("Lantern House", 1040, 666, 478, 370, "SM_round_house02", 180),
        ("Timber Store", 1350, -782, 407, 290, "SM_small_wood_building", 0),
    ):
        prop(f"{name} Floor", f"{KIT}/Kit/SM_plateform", (x, y, -108), (width + 125, width + 110, 106))
        prop(name, f"{KIT}/Kit/{variant}", (x, y, -3), (width, width, height), yaw)
        prop(f"{name} Roof", f"{KIT}/Kit/SM_roof_circular_01" if name != "Timber Store" else f"{KIT}/Kit/SM_roof_square",
             (x, y, height - 18), (width + 105, width + 87, 186), yaw)
        block(f"{name} Year-round Barrier", wood, (x, y, height / 2), (width - 36, width - 36, height), hidden=True)
    for i, (x, y) in enumerate(((-1085, 413), (-1243, 450), (1140, 419), (1320, -580)), 1):
        prop(f"Village Household Goods {i}", f"{KIT}/Door/SM_crate_0{1 + i % 2}", (x, y, 3), (64, 62, 54))
    for i, (x, y, z, width) in enumerate((
        (-140, 706, -145, 205), (-385, 435, -135, 152), (310, 681, -160, 193), (507, 537, -142, 162),
        (-565, -584, -130, 186), (495, -448, -151, 159), (275, -1057, -145, 235),
        (-1460, -471, -7, 131), (1510, 534, 0, 132), (-486, 1320, -139, 411), (492, -1320, -139, 305),
    ), 1):
        prop(f"Creek Boulder {i}", f"{ROCKS}/Mesh/SM_RockBoulder_0{1 + i % 3}", (x, y, z),
             (width, width, width * .65), 90 * (i % 4))

    for side in (-1, 1):
        for i in range(13):
            x = side * (680 + (i % 7) * 554 + (i // 7) * 92)
            y = (757 + (i % 3) * 312) * (1 if i < 7 else -1)
            path = (f"{BIRCH}/SM_Fsbf_Tree_Birch_{1 + i % 4}" if i in (5, 6, 11, 12)
                    else f"{KIT}/Vegetation/SM_pine_tree_01")
            size = 570 + (i * 53 % 192)
            prop(f"Woodland Tree {side}/{i + 1}", path, (x, y, -88),
                 (size * .48, size * .47, size), vegetation=True)
        for i in range(7):
            x = side * (730 + i * 350)
            y = -602 - 180 * (i % 2)
            prop(f"Fern Strip {side}/{i + 1}", f"{KIT}/Plants/SM_Plant_0{3 + i % 2}",
                 (x, y, -17), (175, 132, 107), vegetation=True)
    for i, (x, y, z) in enumerate(((-613, 210, 95), (613, 210, 95), (25, 251, 168)), 1):
        lantern(f"Bridge Lamp {i}", (x, y, z), (48, 48, 82))
        actor = place(unreal.PointLight, f"Splitbank Bridge Glow {i}", unreal.Vector(x, y - 18, z + 58),
                      unreal.Rotator())
        light = actor.get_component_by_class(unreal.PointLightComponent)
        light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity", 7.0)
        light.set_editor_property("attenuation_radius", 225.0)
        light.set_editor_property("light_color", unreal.Color(r=255, g=171, b=104, a=255))
        light.set_editor_property("cast_shadows", False)

    kind = unreal.load_class(None, "/Script/Aetherbound.ABDiscoveryMarker")
    mark = place(kind, "Splitbank Bridge Tally", unreal.Vector(*TALLY) + CAPSULE_OFFSET, unreal.Rotator())
    mark.set_editor_property("discovery_id", TALLY_ID)
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("Bridge tally"))
    entry.set_editor_property("location", unreal.Text("Splitbank Hamlet"))
    entry.set_editor_property(
        "details", unreal.Text("The bridgekeepers marked the height of each spring flood. The highest notch is level "
                               "with the old sill. They raised the deck and kept the birch path open."))
    mark.set_editor_property("entry", entry)
    prop("Bridge Tally Plaque", f"{KIT}/Kit/SM_plank_single", (-943, 486, 42), (109, 13, 106))
    sign("Bridge Tally Inscription", "Bridge tally", (-950, 471, 156), size=21)
    sign("Hamlet Centre Sign", "Splitbank Hamlet", (12, 215, 260), size=30)


def lighting_and_views():
    sun = place(unreal.DirectionalLight, "Splitbank Dappled Sun", unreal.Vector(0, 0, 410),
                unreal.Rotator(pitch=-39, yaw=-22))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 4.4)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Splitbank Sky Fill", unreal.Vector(0, 0, 480), unreal.Rotator())
    sky_light = sky.get_editor_property("light_component")
    sky_light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_light.set_editor_property("real_time_capture", True)
    sky_light.set_editor_property("intensity", 1.0)
    place(unreal.SkyAtmosphere, "Splitbank Atmosphere", unreal.Vector(), unreal.Rotator())
    fog = place(unreal.ExponentialHeightFog, "Splitbank Moss Fog", unreal.Vector(0, 0, -70), unreal.Rotator())
    fog_component = fog.get_editor_property("component")
    fog_component.set_editor_property("fog_density", .004)
    fog_component.set_editor_property("start_distance", 1050.0)
    fog_component.set_editor_property("fog_max_opacity", .37)
    environment_class = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    environment = place(environment_class, "Splitbank Regional Environment", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("seed", 178)
    profile.set_editor_property("first_morning", unreal.ABWeather.MIST)
    profile.set_editor_property("mist_chance", .40)
    profile.set_editor_property("rain_chance", .18)
    profile.set_editor_property("clear_fog", .004)
    profile.set_editor_property("day_tint", unreal.LinearColor(1.0, .969, .91, 1.0))
    environment.set_editor_property("profile", profile)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("sun", sun)
    environment.set_editor_property("skylight", sky)
    environment.set_editor_property("fog", fog)
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    for label, extent, priority, distance, pitch, yaw in (
        ("Clearing", (1900, 750, 540), 1, 1080, -43, 82),
        ("Creek", (550, 490, 420), 2, 1170, -41, 84),
    ):
        zone = place(kind, "Splitbank " + label + " Camera", unreal.Vector(0, 0, 120), unreal.Rotator())
        zone.set_editor_property("zone_id", "whisperwood-hamlet." + label.lower())
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=yaw))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("focus_height", 39.0)
        settings.set_editor_property("fov", 50.0)
        zone.set_editor_property("local_settings", settings)


def full_path(world, start, target):
    path = unreal.WBLevelTools.find_navigation_path(world, start, target)
    return path if path and path.is_valid() and not path.is_partial() else None


def commission_hamlet():
    if not ASSETS.does_asset_exist(HAMLET) and not LEVELS.new_level(HAMLET, False):
        raise RuntimeError("Could not create Splitbank Hamlet")
    world = world_for(HAMLET)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    terrain_and_footbridge()
    dress_hamlet()
    lighting_and_views()
    remove_old_wayposts({"Splitbank West Woodland Trail Sign", "Splitbank East Woodland Trail Sign"})
    default = tagged_start("Splitbank Default Arrival", "DefaultArrival", unreal.Vector(-1130, 153, 94), 0)
    arrivals, gates = {}, {}
    for side, direction, _, return_exit in SIDES:
        threshold = unreal.Vector(direction * 1650, 0, 0)
        trail_gateway(world, side, threshold, -direction, in_forest=False)
        arrivals[side] = tagged_start(f"Splitbank Arrival from {side} Whisperwood", f"Hamlet.FromWhisperwood{side}",
                                      threshold + CAPSULE_OFFSET + unreal.Vector(-direction * GATE_LANDING_DEPTH, 0, 0),
                                      0 if direction < 0 else 180)
        gates[side] = travel_exit(f"Splitbank {side} Woodland Trail", return_exit, f"{side} Whisperwood Trail",
                                   FOREST, f"Whisperwood.FromHamlet{side}", threshold)
        gates[side].get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(74, 106, 125))
    volume = place(unreal.NavMeshBoundsVolume, "Splitbank Route Recast", unreal.Vector(0, 0, 300), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(3850, 1400, 1140)):
        raise RuntimeError("Could not add Recast to Splitbank Hamlet")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Splitbank's player start is outside Recast")
    yield
    nav = unreal.WBLevelTools
    bridge = nav.project_navigation_point(world, unreal.Vector(*BRIDGE) + CAPSULE_OFFSET, NAV_EXTENT)
    if bridge is None or abs(bridge.z - DECK_HEIGHT) > 25:
        raise RuntimeError("The raised footbridge is outside Recast")
    for side in arrivals:
        validate_route(world, default, gates[side], arrivals[side], *arrivals.values(), save=False)
        if not full_path(world, arrivals[side].get_actor_location(), bridge):
            raise RuntimeError(f"Splitbank's {side.lower()} arrival cannot reach the raised bridge")
    hops = [full_path(world, arrivals[side].get_actor_location(), gates[other].get_actor_location())
            for side, other in (("West", "East"), ("East", "West"))]
    if not all(hops) or not LEVELS.save_current_level():
        raise RuntimeError("Could not save the connected Splitbank Hamlet")
    return {"map": HAMLET, "nav_tiles": tiles, "bridge_deck_cm": DECK_HEIGHT,
            "through_hamlet_cm": [round(path.get_path_length(), 1) for path in hops]}


def choose_forest_sites(world, default):
    nav = unreal.WBLevelTools
    relevant = {"ABTravelExit", "ABDiscoveryMarker", "ABWaystation", "PlayerStart"}
    exclusions = [actor.get_actor_location() for actor in ACTORS.get_all_level_actors()
                  if actor.get_class().get_name() in relevant and "Splitbank" not in actor.get_actor_label()]
    extent = unreal.Vector(62, 62, 920)
    start_ground = nav.project_navigation_point(world, default.get_actor_location(), NAV_EXTENT)
    if start_ground is None:
        raise RuntimeError("Whisperwood's existing arrival is outside Recast")

    def spot(x, y):
        point = nav.project_navigation_point(world, unreal.Vector(x, y, start_ground.z), extent)
        if point is None or math.hypot(point.x - x, point.y - y) > 55:
            return None
        if any((point - other).length2d() < 410 for other in exclusions):
            return None
        return point

    def candidates(direction):
        xs = (-22400, -22150, -21900, -21650) if direction < 0 else (-17350, -17600, -17850, -18100)
        # The Faymere exit's sign stands at Y=-3100. Face the east branch across the clearing from it.
        ys = (-2780, -3020, -3310, -4260, -4520, -4760) if direction < 0 else (-2290, -2450, -2600)
        for x in xs:
            for y in ys:
                gate = spot(x, y)
                if gate is None:
                    continue
                landing = spot(gate.x - direction * GATE_LANDING_DEPTH, gate.y)
                if landing is not None and full_path(world, start_ground, gate) and full_path(world, landing, gate):
                    yield gate, landing
    east_options = list(candidates(1))
    for west in candidates(-1):
        for east in east_options:
            original = full_path(world, west[0], east[1])
            reverse = full_path(world, east[0], west[1])
            if original and reverse and min(original.get_path_length(), reverse.get_path_length()) > 3400:
                return {"West": west, "East": east}, [original.get_path_length(), reverse.get_path_length()]
    raise RuntimeError("Could not find separated forest trailheads with a longer existing Recast walk")


def commission_forest():
    world = world_for(FOREST)
    yield
    default, = [actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)
                and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
    sites, original = choose_forest_sites(world, default)
    remove_old_wayposts({"Splitbank West Forest Trail Post", "Splitbank West Forest Trail Sign",
                          "Splitbank East Forest Trail Post", "Splitbank East Forest Trail Sign"})
    report = {}
    for side, direction, to_hamlet, _ in SIDES:
        point, arrival_point = sites[side]
        trail_gateway(world, side, point, -direction, in_forest=True)
        arrival = tagged_start(f"Whisperwood Arrival from Splitbank {side}", f"Whisperwood.FromHamlet{side}",
                               arrival_point + CAPSULE_OFFSET, 0 if direction < 0 else 180)
        gate = travel_exit(f"Whisperwood Splitbank {side} Trail", to_hamlet, "Splitbank Hamlet",
                           HAMLET, f"Hamlet.FromWhisperwood{side}", point)
        gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(74, 106, 125))
        report[side.lower()] = validate_route(world, default, gate, arrival, save=False)
    volume, = [actor for actor in ACTORS.get_all_level_actors()
               if actor.get_actor_label() == "Whisperwood Trail Navigation"]
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Whisperwood's trail gateway changes cut the original Recast route")
    yield
    for side in ("west", "east"):
        route = report[side]
        if not full_path(world, unreal.Vector(*route["arrival_cm"]), unreal.Vector(*route["exit_cm"])):
            raise RuntimeError(f"Whisperwood's {side} threshold is disconnected after rebuilding Recast")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save Whisperwood's Splitbank branches")
    return {"trailheads": report, "forest_walk_cm": [round(cm, 1) for cm in original]}


def run():
    hamlet = yield from commission_hamlet()
    forest = yield from commission_forest()
    report = {"hamlet": hamlet, "forest": forest}
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport" / "WhisperwoodHamletCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_WHISPERWOOD_HAMLET_COMMISSION_OK {report}")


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
