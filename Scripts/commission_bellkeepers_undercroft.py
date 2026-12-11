"""Build the bellkeeper's stores and their hidden stair off the ruined cloister.

The stone paving uses the cobble and slab texture pairs from the locally owned
Plumbline Relief pack at /Game/PlumblineRelief/Textures.

After commissioning Crownfall Ruins, run the script in the editor three times.
Set AB_UNDERCROFT_STAGE to shell, inner, and outer in order. For inner and outer,
start the editor on L_BellkeepersUndercroft and L_CrownfallRuins respectively
so Recast can build after the newly saved map has finished loading.
"""

import json
import os
from pathlib import Path
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_crownfall_ruins import ANCIENT, CROWN, RUINS, asset, block, daylight, fit, frame, glow, path_length, project, slab
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, WORLDS, place, tagged_start, travel_exit, world_for

ROOT = "/Game/Aetherbound/World/Eldervale/BellkeepersUndercroft"
MAP = f"{ROOT}/L_BellkeepersUndercroft"
HALL = "/Game/Hearthvale/Meshes"
TEXTURES = "/Game/PlumblineRelief/Textures"
NAV = unreal.WBLevelTools
NAME = "Bellkeeper's Undercroft"
RUIN_TAG = "CrownfallRuins.FromUndercroft"
INNER_TAG = "Undercroft.FromCrownfallRuins"
RUIN_GATE = "crownfall-ruins.to-undercroft"
INNER_GATE = "undercroft.to-crownfall-ruins"
CLUE_ID = "crownfall-ruins.bellkeepers-marks"
LEDGER_ID = "undercroft.bellkeepers-ledger"
RUIN_DOOR = (1260, 1670, 0)
RUIN_ARRIVAL = (1260, 1280, 0)
RUIN_CLUE = (1110, 1120, 0)
RETURN_DOOR = (-1930, 0, 0)
INNER_ARRIVAL = (-1550, 0, 0)
LOWER = -108
PANTRY = (215, 503, LOWER)
LEDGER = (440, -540, LOWER)


def paved_material(stem, scale, *, repair=False):
    name = f"M_Bellkeeper_{stem}"
    folder = f"{ROOT}/Materials"
    path = f"{folder}/{name}"
    editor = unreal.MaterialEditingLibrary
    if ASSETS.does_asset_exist(path):
        material = asset(path)
        if not repair:
            return material
        editor.delete_all_material_expressions(material)
    else:
        ASSETS.make_directory(folder)
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew())
    world = editor.create_material_expression(material, unreal.MaterialExpressionWorldPosition, -790, 10)
    plane = editor.create_material_expression(material, unreal.MaterialExpressionComponentMask, -590, 10)
    plane.set_editor_property("r", True)
    plane.set_editor_property("g", True)
    tile = editor.create_material_expression(material, unreal.MaterialExpressionDivide, -390, 10)
    tile.set_editor_property("const_b", float(scale))
    if not (editor.connect_material_expressions(world, "", plane, "") and
            editor.connect_material_expressions(plane, "", tile, "A")):
        raise RuntimeError(f"Could not connect world-aligned paving coordinates for {path}")
    for suffix, channel, y, sample in (("BC", unreal.MaterialProperty.MP_BASE_COLOR, -70, None),
                                       ("N", unreal.MaterialProperty.MP_NORMAL, 225, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)):
        texture = editor.create_material_expression(material, unreal.MaterialExpressionTextureSample, -150, y)
        texture.set_editor_property("texture", asset(f"{TEXTURES}/T_Relief_{stem}_{suffix}"))
        if sample is not None:
            texture.set_editor_property("sampler_type", sample)
        if not (editor.connect_material_expressions(tile, "", texture, "UVs") and
                editor.connect_material_property(texture, "RGB", channel)):
            raise RuntimeError(f"Could not connect {suffix} paving texture for {path}")
    roughness = editor.create_material_expression(material, unreal.MaterialExpressionConstant, -145, 492)
    roughness.set_editor_property("r", .82)
    if not editor.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS):
        raise RuntimeError(f"Could not connect paving roughness for {path}")
    editor.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, False):
        raise RuntimeError(f"Could not save {path}")
    return material


def discovery(label, key, at, title, prompt, detail, location):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABDiscoveryMarker")
    marker = place(kind, label, unreal.Vector(*at) + CAPSULE_OFFSET, unreal.Rotator())
    entry = unreal.ABDiscoveryEntry()
    for property_name, value in (("title", title), ("location", location), ("details", detail)):
        entry.set_editor_property(property_name, unreal.Text(value))
    marker.set_editor_property("discovery_id", key)
    marker.set_editor_property("interaction_label", unreal.Text(prompt))
    marker.set_editor_property("entry", entry)
    return marker


def wall(label, x, y, z, dims, stone, *, cutaway=False):
    actor = block(f"Undercroft {label}", (x, y, z), dims, stone)
    if cutaway:
        component = actor.static_mesh_component
        component.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
        NAV.set_camera_occlusion_trace(component, True)
    return actor


def furnished(label, relative, at, dims, yaw=0, *, collision=True):
    path = relative if relative.startswith("/Game/") else f"{HALL}/{relative}"
    item = fit(f"Undercroft {label}", path, at, dims, yaw=yaw, uniform=True)
    if collision:
        component = item.static_mesh_component
        component.set_collision_profile_name("BlockAll")
        NAV.set_component_navigation(component, True)
    return item


def arch(label, x, y, floor, stone, *, yaw=0):
    lengthwise = yaw != 0
    for sign in (-1, 1):
        at = (x+sign*207, y, floor+125) if lengthwise else (x, y+sign*207, floor+125)
        dims = (48, 106, 250) if lengthwise else (106, 48, 250)
        wall(f"{label} jamb {sign}", *at, dims, stone)
    at = (x, y, floor+292)
    dims = (465, 102, 86) if lengthwise else (104, 465, 86)
    wall(f"{label} lintel", *at, dims, stone, cutaway=True)


def level_shell(stone, paving):
    slab("Undercroft entrance landing", -2060, -1390, -234, 234, 0, paving)
    for index in range(6):
        start = -1390 + index * 62
        inset = -18 * (index + 1)
        slab(f"Undercroft west stair tread {index+1}", start, start+62, -172, 172, inset, paving)
        block(f"Undercroft stair edge {index+1}", (start+2, 0, inset+.7), (4, 342, 1.4), stone, collision=False)
    slab("Undercroft passage", -1018, -120, -172, 172, LOWER, paving)
    slab("Undercroft service cross passage", -120, 755, -235, 235, LOWER, paving)
    slab("Undercroft pantry floor", -120, 755, 235, 825, LOWER, paving)
    slab("Undercroft ledger floor", -120, 755, -825, -235, LOWER, paving)

    wall("entrance landing return", -1560, 225, 125, (340, 43, 250), stone, cutaway=True)
    for y in (-199, 199):
        wall(f"stair parapet {y}", -1204, y, 130, (372, 39, 505), stone, cutaway=y < 0)
        wall(f"passage wall {y}", -568, y, LOWER+157, (900, 48, 314), stone, cutaway=y < 0)
    wall("chamber outer wall -817", 315, -817, LOWER+160, (909, 45, 320), stone, cutaway=True)
    wall("chamber outer wall 817", 315, 817, LOWER+32, (909, 45, 64), stone)
    pantry_wall = wall("pantry camera-side upper wall", 315, 817, LOWER+192, (909, 45, 256), stone)
    for x in (-144, 748):
        for y in (-521, 521):
            wall(f"chamber return {x} {y}", x, y, LOWER+160, (47, 595, 320), stone, cutaway=y < 0)
    for x in (154, 672):
        wall(f"ledger wall pier {x}", x, -787, LOWER+148, (45, 34, 296), stone)
    wall("service passage end", 748, 0, LOWER+160, (47, 477, 320), stone)
    for y in (-235, 235):
        for x, width in ((-14, 227), (625, 243)):
            wall(f"service partition {x} {y}", x, y, LOWER+156, (width, 44, 312), stone, cutaway=y < 0)
        arch(f"{'ledger' if y < 0 else 'pantry'} opening", 307, y, LOWER, stone, yaw=90)
    arch("west opening", -1920, 0, 0, stone)
    arch("passage opening", -925, 0, LOWER, stone)

    covering = [pantry_wall]
    for tag, x, y, dx, dy, z in (("stairs", -1235, 0, 465, 430, 308), ("passage", -562, 0, 935, 420, LOWER+316),
                               ("pantry", 314, 525, 900, 625, LOWER+316), ("register", 314, -525, 900, 625, LOWER+316),
                               ("cross passage", 314, 0, 900, 475, LOWER+316)):
        covering.append(block(f"Undercroft {tag} roofing", (x, y, z), (dx, dy, 36), stone, collision=False))
    visibility = unreal.load_class(None, "/Script/Aetherbound.ABFloorVisibilityVolume")
    cutaway = place(visibility, "Undercroft roof cutaway", unreal.Vector(-380, 0, 120), unreal.Rotator())
    cutaway.get_editor_property("bounds").set_box_extent(unreal.Vector(1290, 880, 540))
    upper = unreal.ABFloorVisibilityLevel()
    upper.set_editor_property("surface_height", 175.0)
    upper.set_editor_property("geometry", covering)
    cutaway.set_editor_property("floors", [upper])


def dress():
    furnished("pantry storage rack", "Furniture/SM_Rack_A", (635, 498, LOWER), (92, 208, 185), 90)
    furnished("barrel cradle", "Barrels/SM_Barrel_Rack", (22, 740, LOWER), (175, 115, 126), 0)
    for index, (x, y, yaw) in enumerate(((610, 741, 8), (655, 668, 20), (25, 405, -35))):
        furnished(f"pantry vessel {index+1}", "Barrels/SM_Barrel_A", (x, y, LOWER), (58, 57, 72), yaw)
    furnished("grain sacks", "Details/SM_Bag_A", (556, 660, LOWER), (70, 58, 56), 17)
    furnished("oil vessel", "Details/SM_Pot_Ground_A", (303, 723, LOWER), (78, 72, 92), -10)
    furnished("sorting basket", "Details/SM_Basket_Large_A", (220, 753, LOWER), (66, 68, 56), 23)
    desk = furnished("ledger table", "Furniture/SM_Table_F", (435, -686, LOWER), (196, 72, 86), 90)
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(desk.static_mesh_component)
    furnished("bellkeeper's register", "/Game/Crownfall/Assets/SmallAssets/SM_S_BookOfEddrick",
              (center.x-26, center.y, center.z+extent.z), (52, 39, 10), 12, collision=False)
    furnished("registry chair", "Furniture/SM_Chair_D", (411, -760, LOWER), (71, 73, 106), 180)
    furnished("instrument chest", "Boxes/SM_Box_Wooden_A", (620, -751, LOWER), (78, 60, 74), -8)
    furnished("register service bench", "Furniture/SM_Bench_A", (47, -690, LOWER), (152, 62, 64), 90)
    for index, (x, y, z, yaw) in enumerate(((-1695, 199, 159, 0), (-1145, 162, 151, 0),
            (-676, 158, LOWER+161, 0), (-204, 158, LOWER+157, 0),
            (718, 80, LOWER+169, 90), (719, 575, LOWER+160, 90)), 1):
        furnished(f"working lantern {index}", "Candle/SM_Wallcandlestick_A", (x, y, z),
                  (48, 45, 56), yaw, collision=False)
        glow(f"Undercroft lamp {index}", (x - 23 if yaw else x, y if yaw else y - 24, z+48),
             (249, 212, 157), 39 if index < 5 else 34, 460)
    glow("Undercroft door bounce", (-1848, 0, 160), (179, 202, 233), 65, 550)
    glow("Undercroft pantry bounce", (285, 575, LOWER+260), (191, 202, 216), 42, 590)
    glow("Undercroft ledger bounce", (159, -525, LOWER+260), (200, 207, 220), 35, 570)
    desk_light = (center.x+34, center.y+7, center.z+extent.z)
    furnished("working lantern 7", "Details/SM_Lantern_b", desk_light, (31, 31, 40), 0, collision=False)
    glow("Undercroft lamp 7", (desk_light[0], desk_light[1]+18, desk_light[2]+54), (252, 214, 152), 26, 510)
    discovery("Bellkeeper's ledger discovery", LEDGER_ID, LEDGER, "Bellkeeper's Ledger", "Read the bellkeeper's ledger",
              "The keeper reserved one store of lamp oil for each eclipse night. A second list names five closed doors. "
              "When the third bell fell silent, the last keeper took the small key to the nave instead of sounding the alarm.", NAME)


def build_shell():
    slabs = paved_material("Slabs", 280)
    stone = asset(f"{CROWN}/MI_BrickStone")
    if ASSETS.does_asset_exist(MAP):
        inner = world_for(MAP)
    else:
        if not LEVELS.new_level(MAP, False):
            raise RuntimeError(f"Could not create {MAP}")
        inner = WORLDS.get_editor_world()
    # The established ruins profile supplies the same explorer and camera used on the other side of the door.
    daylight(inner)
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight):
            actor.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", .015)
        elif isinstance(actor, unreal.SkyLight):
            actor.get_component_by_class(unreal.SkyLightComponent).set_editor_property("intensity", .09)
        elif isinstance(actor, unreal.ABEnvironmentController):
            profile = actor.get_editor_property("profile")
            profile.set_editor_property("sheltered", True)
            actor.set_editor_property("profile", profile)
    level_shell(stone, slabs)
    dress()
    frame("Undercroft Passage", (-780, 0, 130), (1210, 900, 450), -107, distance=1030, pitch=-50)
    frame("Undercroft Store Rooms", (400, 0, 85), (430, 860, 465), -118, distance=1010, pitch=-52, priority=12)
    exit_actor = travel_exit("Undercroft return doorway", INNER_GATE, "Crownfall Ruins", RUINS, RUIN_TAG, unreal.Vector(*RETURN_DOOR))
    exit_actor.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(69, 146, 118))
    tagged_start("Undercroft arrival from ruins", INNER_TAG, unreal.Vector(*INNER_ARRIVAL) + CAPSULE_OFFSET, 0)
    tagged_start("Undercroft default arrival", "DefaultArrival", unreal.Vector(*INNER_ARRIVAL) + CAPSULE_OFFSET, 0)
    volume = place(unreal.NavMeshBoundsVolume, "Undercroft navigation", unreal.Vector(-640, 0, 140), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(3350, 1940, 800)):
        raise RuntimeError("Could not configure undercroft Recast bounds")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the undercroft shell")
    return {"shell": MAP}


def build_inner(inner):
    volume = level_actor("Undercroft navigation")
    arrival = level_actor("Undercroft arrival from ruins")
    tiles, projected = NAV.build_navigation_for_start(volume, arrival.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Undercroft navigation did not build")
    entry = project(inner, INNER_ARRIVAL)
    inner_routes = {name: path_length(inner, entry, project(inner, position)) for name, position in
                    (("pantry", PANTRY), ("ledger", LEDGER), ("return", RETURN_DOOR))}
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the undercroft")

    return {"undercroft": inner_routes, "nav_tiles": tiles}


def level_actor(label):
    return next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == label)


def build_outer(ruins):
    cobble = paved_material("Cobble", 255)
    stone = asset(f"{CROWN}/MI_BrickStone")
    # Preserve the old curtain wall on either side of the revealed stair landing.
    block("Curtain Wall North", (-352, 1371, 33), (2804, 70, 90), stone)
    block("Curtain Wall North East Return", (1858.5, 1371, 33), (775, 70, 90), stone)
    slab("Undercroft cloister throat", 1050, 1470, 1328, 1875, 0, cobble)
    arch("cloister stair opening", RUIN_DOOR[0], RUIN_DOOR[1], 0, stone, yaw=90)
    for side in (-1, 1):
        wall(f"cloister stair ledger wall {side}", 1260+side*212, 1550, 58, (56, 407, 126), stone)
    furnished("marked split corbel", f"{ANCIENT}/SM_Stone_07", (1037, 1188, 0), (85, 79, 114), 33)
    glow("Undercroft cloister candle", (1081, 1172, 153), (245, 178, 108), 106, 375)
    discovery("Bellkeeper's marks discovery", CLUE_ID, RUIN_CLUE, "Bellkeeper's marks", "Examine the marked corbel",
              "Three shallow squares match the cuts beneath the north curtain wall. The last keeper marked the service stair "
              "so it could be found by lantern light after the cloister fell.", "Crownfall Ruins")
    gate = travel_exit("Crownfall hidden service stair", RUIN_GATE, NAME, MAP, INNER_TAG, unreal.Vector(*RUIN_DOOR))
    gate.set_actor_rotation(unreal.Rotator(yaw=90), True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(68, 151, 118))
    gate.set_editor_property("required_discovery", CLUE_ID)
    gate.set_editor_property("locked_message", unreal.Text("The cuts on the north cloister corbel match this stair."))
    outer = tagged_start("Crownfall arrival from the undercroft", RUIN_TAG, unreal.Vector(*RUIN_ARRIVAL) + CAPSULE_OFFSET, -90)
    volume = level_actor("Crownfall Ruins Cloister Navigation")
    if not NAV.configure_navigation_volume(volume, unreal.Vector(5160, 4000, 1250)):
        raise RuntimeError("Could not extend Recast to the secret stair")
    yield
    outer_tiles, projected = NAV.build_navigation_for_start(volume, outer.get_actor_location())
    if not outer_tiles or not projected:
        raise RuntimeError("Cloister navigation did not reach the stair")
    entry = project(ruins, RUIN_ARRIVAL)
    outer_routes = {name: path_length(ruins, entry, project(ruins, position)) for name, position in
                    (("marks", RUIN_CLUE), ("secret door", RUIN_DOOR), ("north arcade", (290, 932, 0)))}
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the hidden doorway")
    return {"cloister": outer_routes, "nav_tiles": outer_tiles}


def build(stage):
    if stage == "shell":
        return build_shell()
    world = WORLDS.get_editor_world()
    expected = {"inner": MAP, "outer": RUINS}[stage]
    if not world or world.get_path_name().split(".", 1)[0] != expected:
        raise RuntimeError(f"Start Unreal Editor with {expected} for the {stage} stage")
    deadline = time.monotonic() + 30
    while unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Editor navigation stayed locked while loading {expected}")
        yield
    if stage == "inner":
        return build_inner(world)
    return (yield from build_outer(world))


def main():
    stage = os.environ.get("AB_UNDERCROFT_STAGE", "shell")
    operation = build(stage)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration as completed:
            report = Path(os.environ.get("AB_UNDERCROFT_REPORT", Path(unreal.Paths.project_saved_dir()) / "Undercroft.json"))
            report.write_text(json.dumps(completed.value, indent=2)+"\n", encoding="utf-8")
            unreal.log(f"AB_BELLKEEPERS_UNDERCROFT_OK {completed.value}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
