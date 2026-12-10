"""The playable gate, terrace and gallery layout for Highcrest Capital."""

import math

import unreal

from regional_trailheads import ASSETS, place

KIT = "/Game/Kingdom_Capital"


def load(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Highcrest asset is missing: {path}")
    return result


def district_paving():
    path = "/Game/Aetherbound/World/Eldervale/Highcrest/MI_HighcrestPaving"
    if ASSETS.does_asset_exist(path):
        material = load(path)
    else:
        material = ASSETS.duplicate_asset(f"{KIT}/Materials/MI_floor", path)
        if not material:
            raise RuntimeError("Could not create Highcrest's local paving material")
    editing = unreal.MaterialEditingLibrary
    for parameter, value in (("Tiling", 6.0), ("Height Ratio (S)", 0.012)):
        editing.set_material_instance_scalar_parameter_value(material, parameter, value)
        current = editing.get_material_instance_scalar_parameter_value(material, parameter)
        if not math.isclose(current, value, abs_tol=1e-6):
            raise RuntimeError(f"Could not set Highcrest paving parameter {parameter} to {value}")
    if not ASSETS.save_loaded_asset(material):
        raise RuntimeError("Could not save Highcrest's paving material")
    return material


def build_highcrest_district():
    cube = load("/Engine/BasicShapes/Cube")
    cylinder = load("/Engine/BasicShapes/Cylinder")
    paving = district_paving()
    wall = load(f"{KIT}/Materials/MI_bricks")
    trim = load(f"{KIT}/Materials/MI_Trim")
    stone = load(f"{KIT}/Materials/MI_stones")
    cloth = load("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_Old")

    def solid(name, location, size, material, *, shape=cube, rotation=None, collision=True):
        actor = place(unreal.StaticMeshActor, f"Highcrest {name}", unreal.Vector(*location),
                      rotation or unreal.Rotator())
        component = actor.static_mesh_component
        component.set_static_mesh(shape)
        component.set_material(0, material)
        component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
        unreal.WBLevelTools.set_component_navigation(component, collision)
        actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)

    def prop(name, path, location, height, yaw=0):
        mesh = load(path if path.startswith("/Game/") else f"{KIT}/Meshes/{path}")
        at = unreal.Vector(*location)
        actor = place(unreal.StaticMeshActor, f"Highcrest {name}", at, unreal.Rotator(yaw=yaw))
        component = actor.static_mesh_component
        component.set_static_mesh(mesh)
        component.set_collision_profile_name("NoCollision")
        unreal.WBLevelTools.set_component_navigation(component, False)
        actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
        _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        scale = height / (2 * extent.z)
        actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
        bottom = center - unreal.Vector(0, 0, extent.z)
        actor.set_actor_location(actor.get_actor_location() + at - bottom, False, True)

    # The station gallery opens directly onto the upper promenade.
    for name, x1, x2, y1, y2, level in (
        ("Gate Court", -15120, -10900, 12580, 15850, 7100),
        ("Upper Promenade", -19720, -16570, 4800, 15520, 7700),
        ("Station Gallery", -16590, -14430, 7970, 12500, 7700),
    ):
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        solid(f"{name} Foundation", (cx, cy, level-670), (x2-x1, y2-y1, 1200), wall)
        solid(f"{name} Paving", (cx, cy, level-35), (x2-x1, y2-y1, 70), paving)
    for step in range(30):
        z = 7100 + 20 * (step + 1)
        solid(f"Marble Stair Tread {step+1:02}", (-15110-(step+.5)*50, 14100, z-180), (52, 870, 360), paving)
    rise_angle = math.degrees(math.atan2(600, 1500))
    for name, y in (("South", 13650), ("North", 14550)):
        solid(f"Marble Stair {name} Balustrade", (-15860, y, 7435), (1635, 38, 165), wall,
              rotation=unreal.Rotator(pitch=-rise_angle))
        solid(f"Marble Stair {name} Coping", (-15889, y, 7512), (1620, 59, 20), trim,
              rotation=unreal.Rotator(pitch=-rise_angle), collision=False)

    # The near edges stay low enough to read the route from the following camera.
    for name, x, y, z, sx, sy in (
        ("Court South", -13010, 12597, 7100, 4215, 44),
        ("Court North", -13010, 15828, 7100, 4215, 44),
        ("Court East", -10922, 14211, 7100, 44, 3270),
        ("Court West South", -15114, 13118, 7100, 50, 1080),
        ("Court West North", -15114, 15191, 7100, 50, 1320),
        ("Promenade North", -18150, 15500, 7700, 3130, 48),
        ("Promenade West", -19697, 10158, 7700, 48, 10715),
        ("Terrace South", -18150, 4825, 7700, 3150, 48),
        ("Terrace East South", -16595, 6390, 7700, 48, 3180),
        ("Promenade East North", -16595, 15130, 7700, 48, 767),
        ("Promenade East Middle", -16595, 13075, 7700, 48, 1140),
        ("Gallery South", -15515, 7995, 7700, 2160, 48),
        ("Gallery North", -15515, 12475, 7700, 2160, 48),
        ("Gallery East", -14455, 10235, 7700, 48, 4530),
    ):
        solid(f"{name} Parapet", (x, y, z+60), (sx, sy, 120), wall)
        solid(f"{name} Cap", (x, y, z+117), (sx+12, sy+12, 18), trim, collision=False)

    # Native arcades and rotundas establish a skyline while leaving the road open at ground level.
    for name, number, x, y, z, height in (
        ("Gate North Rotunda", 2, -10980, 15450, 6220, 2400),
        ("Gate South Rotunda", 2, -10860, 12720, 6220, 2520),
        ("Upper West Rotunda", 5, -20220, 11900, 6500, 3450),
        ("Crownfall Terrace Tower", 9, -19850, 5800, 6300, 3200),
        ("Station Gallery Tower", 1, -14195, 8300, 6550, 2740),
        ("Skyline East Tower", 4, -12800, 9640, 5500, 3880),
        ("Skyline North Tower", 1, -15000, 18200, 5500, 3400),
    ):
        prop(name, f"Buildings/SM_circular_module_{number:02}", (x, y, z), height, 10)
    for index, (x, y, level) in enumerate((
        (-13850, 12930, 7100), (-12850, 12930, 7100), (-11850, 12930, 7100),
        (-19340, 13680, 7700), (-19340, 12500, 7700), (-19340, 11000, 7700),
        (-19340, 9800, 7700), (-19340, 8430, 7700), (-19340, 7100, 7700),
        (-15000, 8520, 7700), (-15000, 9660, 7700), (-15000, 11710, 7700),
    ), 1):
        prop(f"Marble Screen Column {index}", "Pillar/SM_pillar_03", (x, y, level), 635)
    for side, y in (("South", 13865), ("North", 14505)):
        prop(f"Gate Doorway {side} Post", "Pillar/SM_pillar_03", (-11490, y, 7100), 290)
    solid("Gate Doorway Lintel", (-11490, 14185, 7410), (115, 710, 42), trim, collision=False)
    for index, (name, location, yaw) in enumerate((
        ("City Gate Banner", (-11120, 14430, 7340), 90),
        ("Market Banner", (-14020, 12970, 7390), 20),
        ("Terrace Banner", (-19210, 13240, 8060), 100),
        ("Castle Road Banner", (-19230, 9680, 8050), 100),
        ("Gallery Banner", (-14620, 11240, 8060), -80),
    ), 1):
        prop(name, f"Flags/SM_flag_{1 + index % 4:02}", location, 390, yaw)
    for index, (x, y, level) in enumerate((
        (-11700, 15510, 7100), (-14780, 15500, 7100), (-19240, 15020, 7700),
        (-19250, 11570, 7700), (-19250, 9050, 7700), (-19250, 5480, 7700),
        (-14870, 8290, 7700), (-14870, 12210, 7700),
    ), 1):
        solid(f"Cypress Planter {index}", (x, y, level+23), (205, 205, 46), stone, shape=cylinder)
        prop(f"Cypress {index}", f"Cypress/SM_cypress_{1 + index % 4:02}", (x, y, level+45), 560, 30 * index)

    # Limestone fountain and a row of merchants' tables make the plaza and gate court distinct landmarks.
    solid("Plaza Fountain Foundation", (-18300, 11090, 7752), (530, 530, 104), stone, shape=cylinder)
    solid("Plaza Fountain Rim", (-18300, 11090, 7809), (554, 554, 23), trim, shape=cylinder, collision=False)
    solid("Plaza Fountain Plinth", (-18300, 11090, 7860), (116, 116, 112), paving, shape=cylinder)
    prop("Fountain Monument", "Pillar/SM_pillar_03", (-18300, 11090, 7916), 250)
    stall_y = 13650
    for index, x in enumerate((-14220, -13230, -12240), 1):
        solid(f"Market Table {index}", (x, stall_y, 7146), (218, 98, 92), cloth)
        solid(f"Market Counter {index}", (x, stall_y, 7194), (236, 111, 15), trim, collision=False)
        prop(f"Market Basket {index}", "/Game/Hearthvale/Meshes/Details/SM_Basket_A", (x-54, stall_y, 7202), 36)
        prop(f"Market Crate {index}", "/Game/Hearthvale/Meshes/Boxes/SM_Box_Wooden_B",
             (x+155, stall_y, 7100), 88)
