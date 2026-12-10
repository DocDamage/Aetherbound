"""Build the Forgotten Catacombs and connect them to Crownfall's west aisle."""

import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start,
    travel_exit, validate_route, wait_for_navigation, world_for,
)

CROWNFALL = "/Game/Aetherbound/World/Eldervale/Crownfall/L_Crownfall"
CATACOMBS = "/Game/Aetherbound/World/Eldervale/Crownfall/ForgottenCatacombs/L_ForgottenCatacombs"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
CRYPT_DEPTH = 360
UPPER_START = (78, -42, 0)
RAMP_FOOT = (2060, 0, -CRYPT_DEPTH)
MEMORIAL = (3670, 0, -CRYPT_DEPTH)
PASSAGE_TURN = (3190, 1190, -CRYPT_DEPTH)
LADDER_TOP = (140, 286, 0)
LADDER_FOOT = (140, 566, -CRYPT_DEPTH)
VESTIBULE_LANDING = (-830, 30, 108)
VESTIBULE_THRESHOLD = (-1159, 30, 108)
CATHEDRAL_APPROACH = (-920, -660, 0)
CATHEDRAL_LANDING = (-1235, -660, 72)
CATHEDRAL_THRESHOLD = (-1570, -660, 72)
WARD_STAIR_THRESHOLD = (3225, 1910, -252)


def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Missing catacombs asset {path}")
    return result


def label(name):
    return f"Catacombs {name}"


def block(name, mesh, material, center, size, *, rotation=None, collision=True):
    actor = place(unreal.StaticMeshActor, label(name), unreal.Vector(*center), rotation or unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_material(0, material)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    return actor


def sign(name, message, position, *, yaw=90, size=25):
    actor = place(unreal.TextRenderActor, label(name), unreal.Vector(*position), unreal.Rotator(yaw=yaw, pitch=30))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(message))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_text_render_color(unreal.Color(248, 221, 171, 255))
    text.set_world_size(size)


def prop(name, mesh, at, height, yaw=0):
    position = unreal.Vector(*at)
    actor = place(unreal.StaticMeshActor, label(name), position, unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    scale = height / (2 * extent.z)
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + position - center + unreal.Vector(0, 0, extent.z),
                             False, True)


def point_light(name, at, colour, intensity, radius):
    actor = place(unreal.PointLight, label(name), unreal.Vector(*at), unreal.Rotator())
    light = actor.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", intensity)
    light.set_editor_property("light_color", unreal.Color(*colour, 255))
    light.set_editor_property("attenuation_radius", radius)
    light.set_editor_property("cast_shadows", False)


def stone_stairway(name, low_tread, yaw, threshold, risers, materials):
    cube, floor, masonry, trim = materials
    low = unreal.Vector(*low_tread)
    rotation = unreal.Rotator(yaw=yaw)
    forward = unreal.MathLibrary.get_forward_vector(rotation)
    across = unreal.MathLibrary.get_right_vector(rotation)
    rise = threshold[2] - low.z
    run = 43
    flight = run * risers
    offset = unreal.Vector(*threshold) - low
    portal = offset.x * forward.x + offset.y * forward.y
    width = 318

    def piece(suffix, distance, side, height, size, material):
        center = low + forward * distance + across * side + unreal.Vector(0, 0, height)
        return block(f"{name} {suffix}", cube, material, (center.x, center.y, center.z), size,
                     rotation=rotation)

    for index in range(risers):
        top = rise * (index + 1) / risers
        distance = run * (index + .5)
        piece(f"Step {index + 1}", distance, 0, (top - 24) / 2, (run + 2, width, top + 24), floor)
        for side in (-1, 1):
            piece(f"Step {index + 1} Rail {side}", distance, side * (width / 2 + 18), (top + 60) / 2,
                  (run + 2, 38, top + 60), masonry)

    landing_end = portal + 92
    length = landing_end - flight
    landing_center = (landing_end + flight) / 2
    piece("Landing", landing_center, 0, (rise - 24) / 2, (length, width, rise + 24), floor)
    for side in (-1, 1):
        piece(f"Landing Rail {side}", landing_center, side * (width / 2 + 18), rise / 2 + 44,
              (length, 38, rise + 88), masonry)
        piece(f"Door Jamb {side}", portal, side * (width / 2 + 13), rise + 145, (70, 68, 290), masonry)
    piece("Arch", portal, 0, rise + 279, (74, width + 94, 46), trim)
    piece("Door", portal + 87, 0, rise + 132, (33, width + 32, 264), trim)
    for side in (-1, 1):
        piece(f"Door Inset {side}", portal + 67, side * 85, rise + 128, (14, 42, 240), masonry)


def stair_gate(label, exit_id, destination_name, destination, tag, floor, yaw):
    gate = travel_exit(label, exit_id, destination_name, destination, tag, unreal.Vector(*floor))
    gate.set_actor_rotation(unreal.Rotator(yaw=yaw), True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(93, 142, 108))
    return gate


def build_layout(cube, floor, masonry, trim):
    for name, x1, x2, y1, y2, level in (
        ("Vestibule", -520, 550, -410, 410, 0),
        ("Lower Hall", 1750, 2530, -245, 245, -CRYPT_DEPTH),
        ("Memorial Chamber", 2510, 4110, -755, 755, -CRYPT_DEPTH),
        ("North Passage", 2850, 3530, 740, 1450, -CRYPT_DEPTH),
        ("Return Passage", -175, 2860, 900, 1480, -CRYPT_DEPTH),
        ("Ladder Landing", -175, 490, 415, 920, -CRYPT_DEPTH),
    ):
        block(name, cube, floor, ((x1+x2)/2, (y1+y2)/2, level-55), (x2-x1, y2-y1, 110))
    angle = math.atan2(CRYPT_DEPTH, 1200)
    thickness = 80
    ramp_center = (1150 - math.sin(angle)*thickness/2, 0, -CRYPT_DEPTH/2 - math.cos(angle)*thickness/2)
    block("Sloped Processional", cube, floor, ramp_center, (math.hypot(1200, CRYPT_DEPTH)+18, 370, thickness),
          rotation=unreal.Rotator(pitch=-math.degrees(angle)))

    for name, x, y, floor_z, sx, sy, height in (
        ("Vestibule West Wall", -525, -305, 0, 58, 210, 345),
        ("Vestibule West Wall North", -525, 317, 0, 58, 190, 345),
        ("Vestibule South Wall", 10, -416, 0, 1080, 58, 355),
        ("Vestibule North West Rail", -230, 410, 0, 570, 36, 92),
        ("Vestibule North East Rail", 389, 410, 0, 310, 36, 92),
        ("Vestibule Ramp Shoulder South", 550, -295, 0, 40, 220, 210),
        ("Vestibule Ramp Shoulder North", 550, 295, 0, 40, 220, 95),
        ("Lower Hall South Wall", 2135, -245, -360, 770, 54, 320),
        ("Lower Hall North Rail", 2135, 245, -360, 770, 37, 89),
        ("Chamber South Wall", 3310, -755, -360, 1610, 72, 370),
        ("Chamber East Wall", 4100, 0, -360, 72, 1530, 345),
        ("Chamber West Wall South", 2518, -510, -360, 55, 490, 300),
        ("Chamber West Wall North", 2518, 506, -360, 55, 495, 94),
        ("Chamber North Rail West", 2675, 751, -360, 320, 40, 96),
        ("Chamber North Rail East", 3823, 751, -360, 565, 40, 96),
        ("North Passage East Rail", 3530, 1108, -360, 40, 700, 102),
        ("Return Passage Outer Rail", 1425, 1475, -360, 3200, 55, 116),
        ("Ward Stair Outer Rail", 3478, 1475, -360, 132, 55, 116),
        ("Return Passage Inner Wall", 1690, 908, -360, 2390, 52, 275),
        ("Ladder Bay West Wall", -174, 940, -360, 55, 1110, 260),
        ("Ladder Bay East Wall", 487, 659, -360, 55, 480, 278),
        ("Ladder Shaft Face", 157, 397, -360, 662, 24, 356),
    ):
        block(name, cube, masonry, (x, y, floor_z + height/2), (sx, sy, height))
        if sx > sy and height < 120:
            block(f"{name} Coping", cube, trim, (x, y, floor_z+height-5), (sx, sy+12, 21), collision=False)
    for side, y in (("Far", -183), ("Near", 183)):
        block(f"Processional {side} Rail", cube, masonry, (1150, y, -CRYPT_DEPTH/2 + 45),
              (math.hypot(1200, CRYPT_DEPTH)+28, 39, 103), rotation=unreal.Rotator(pitch=-math.degrees(angle)))
    for name, x, y, z, sx, sy in (
        ("Vestibule Wall Base", 10, -380, 16, 1070, 24),
        ("Memorial Wall Base", 3310, -709, -342, 1560, 26),
        ("Memorial Wall Crown", 3310, -714, -34, 1550, 42),
        ("Memorial Back Wall Base", 4049, 0, -342, 50, 1390),
    ):
        block(name, cube, trim, (x, y, z), (sx, sy, 32), collision=False)

    materials = (cube, floor, masonry, trim)
    stone_stairway("Vestibule Door", (-516, 30, 0), 180, VESTIBULE_THRESHOLD, 6, materials)
    stone_stairway("Ward Stair", (3225, 1430, -360), 90, WARD_STAIR_THRESHOLD, 6, materials)


def furnish(cube, masonry, trim):
    pillar = asset("/Game/Crownfall/Assets/PillarV3/SM_S_PillarV3")
    lantern = asset("/Game/Hearthvale/Meshes/Details/SM_Lantern_a")
    monument = asset("/Game/Crownfall/Assets/PrayingWomanStatue/SM_S_FirekeeperPrayingStatue")
    for index, (x, y, z) in enumerate(((482, -236, 0), (2600, -224, -360), (3110, -650, -360),
                                      (3910, -650, -360), (3455, 932, -360), (660, 951, -360)), 1):
        prop(f"Stone Pilaster {index}", pillar, (x, y, z), 276)
    for index, (x, y) in enumerate(((2930, -418), (3350, -418), (3770, -418), (3730, 485)), 1):
        block(f"Stone Coffin {index}", cube, masonry, (x, y, -310), (186, 95, 100))
        block(f"Coffin Lid {index}", cube, trim, (x, y, -255), (201, 107, 27), collision=False)
        block(f"Coffin Seal {index}", cube, masonry, (x+29, y, -239), (25, 74, 10), collision=False)
    block("Memorial Plinth", cube, masonry, (3920, 85, -300), (200, 230, 120))
    block("Memorial Plinth Cap", cube, trim, (3920, 85, -237), (215, 245, 23), collision=False)
    prop("Keeper Statue", monument, (3920, 85, -225), 245, 140)

    for index, (x, y, z) in enumerate(((-370, -260, 0), (425, -263, 0), (2010, -175, -360),
                                        (2820, -610, -360), (3770, -88, -360), (3770, 258, -360),
                                        (3270, 855, -360), (2030, 1010, -360), (450, 1040, -360)), 1):
        block(f"Lantern Base {index}", cube, trim, (x, y, z+34), (48, 48, 68), collision=False)
        prop(f"Lantern {index}", lantern, (x, y, z+68), 50)
        point_light(f"Lantern Glow {index}", (x, y, z+153), (255, 193, 115), 320, 610)
    for index, (x, y, z, radius) in enumerate(((20, 170, 380, 1050), (1180, 240, 220, 1050),
                                                (3100, 360, 110, 1420), (1750, 1310, -20, 1300),
                                                (145, 905, -12, 800)), 1):
        point_light(f"Cool Fill {index}", (x, y, z), (163, 180, 207), 1500, radius)

    prop("Vestibule Door Lantern", lantern, (-1094, -152, 265), 46)
    point_light("Vestibule Door Glow", (-1050, 10, 337), (118, 188, 252), 930, 660)
    point_light("Vestibule Steps Fill", (-776, 30, 344), (195, 216, 244), 560, 575)
    prop("Ward Stair Lantern", lantern, (3053, 1843, -76), 46)
    point_light("Ward Stair Door Glow", (3200, 1829, 11), (120, 194, 243), 770, 620)

    sign("Entry Plaque", "Forgotten Catacombs", (-105, -351, 202), size=34)
    sign("Crownfall Sign", "Crownfall Cathedral", (-1117, 30, 404), yaw=0, size=21)
    sign("Memorial Plaque", "The Keepers' Rest", (3800, -194, -142), size=35)
    sign("Passage Sign", "Service passage", (3270, 665, -218))
    sign("Ladder Sign", "Ladder to entrance", (201, 552, -147), size=22)

    ladder = place(unreal.load_class(None, "/Script/Aetherbound.ABTraversalLadder"), label("Shortcut Ladder"),
                   unreal.Vector(140, 466, -CRYPT_DEPTH), unreal.Rotator(yaw=-90))
    ladder.set_editor_property("rise", CRYPT_DEPTH)
    ladder.set_editor_property("upper_landing_distance", 180.0)
    ladder.set_editor_property("lower_landing_distance", 100.0)
    mesh = asset("/Game/Hearthvale/Meshes/Furniture/SM_Ladder_A")
    for index in range(2):
        prop(f"Shortcut Ladder Mesh {index+1}", mesh, (140, 425, -360 + 186*index), 186)


def camera():
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    for name, center, extent, distance, pitch, priority in (
        ("Exploration Camera", (1530, 620, 0), (2890, 1470, 950), 1050, -44, 1),
        ("Memorial Camera", (3340, 50, -335), (790, 785, 300), 1370, -45, 3),
        ("Service Camera", (1480, 1190, -335), (1740, 340, 285), 940, -56, 4),
    ):
        actor = place(kind, label(name), unreal.Vector(*center), unreal.Rotator())
        actor.set_editor_property("zone_id", name.lower().replace(" ", "."))
        actor.set_editor_property("priority", priority)
        actor.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
        settings = actor.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch, yaw=-88))
        settings.set_editor_property("distance", distance)
        settings.set_editor_property("focus_height", 20.0)
        settings.set_editor_property("fov", 49.0)
        settings.set_editor_property("check_collision", False)
        actor.set_editor_property("local_settings", settings)


def nav_checks(world):
    # Check the long walk independently of the ladder, including both landings.
    points = [unreal.Vector(*point) + CAPSULE_OFFSET for point in
              (UPPER_START, RAMP_FOOT, MEMORIAL, PASSAGE_TURN, LADDER_FOOT, LADDER_TOP)]
    nav = unreal.WBLevelTools
    snapped = [nav.project_navigation_point(world, point, NAV_EXTENT) for point in points]
    if not all(point is not None and abs(point.z - (target.z - CAPSULE_OFFSET.z)) < 35
               for target, point in zip(points, snapped)):
        raise RuntimeError(f"Catacombs navigation missed an authored floor: {list(zip(points, snapped))}")
    lengths = []
    for start, goal in zip(snapped, snapped[1:]):
        path = nav.find_navigation_path(world, start, goal)
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"No complete catacombs path from {start} to {goal}")
        lengths.append(round(path.get_path_length()))
    return lengths


def commission():
    if not ASSETS.does_asset_exist(CROWNFALL):
        raise RuntimeError("Commission Crownfall before its catacombs")
    if not ASSETS.does_asset_exist(CATACOMBS) and not LEVELS.new_level(CATACOMBS, False):
        raise RuntimeError(f"Could not create {CATACOMBS}")
    world = world_for(CATACOMBS)
    game_mode = asset(GAME_MODE).generated_class()
    world.get_world_settings().set_editor_property("default_game_mode", game_mode)
    cube = asset("/Engine/BasicShapes/Cube")
    floor = asset("/Game/Crownfall/Assets/AltarAssets/MI_Stone2")
    masonry = asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone")
    trim = asset("/Game/Crownfall/Assets/AltarAssets/MI_Stone3")
    build_layout(cube, floor, masonry, trim)
    furnish(cube, masonry, trim)
    camera()
    default = tagged_start("PlayerStart", "DefaultArrival", unreal.Vector(*UPPER_START) + CAPSULE_OFFSET, 0)
    arrival = tagged_start(label("Arrival from Crownfall"), "Catacombs.FromCrownfall",
                           unreal.Vector(*VESTIBULE_LANDING) + CAPSULE_OFFSET, 0)
    gate = stair_gate(label("Return to Crownfall"), "catacombs.to-crownfall", "Crownfall Cathedral",
                      CROWNFALL, "Crownfall.FromCatacombs", VESTIBULE_THRESHOLD, 180)
    volume = place(unreal.NavMeshBoundsVolume, label("Navigation"), unreal.Vector(1450, 675, -84),
                   unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(5700, 3150, 1400)):
        raise RuntimeError("Could not set the Catacombs navigation bounds")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Catacombs did not build Recast navigation")
    lengths = nav_checks(world)
    returned = validate_route(world, default, gate, arrival)

    entry = yield from commission_cathedral_entrance()
    report = {"catacombs_tiles": tiles, "walking_legs_cm": lengths, "entrance": entry, "return": returned}
    folder = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "CatacombsCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_CATACOMBS_COMMISSION_OK {report}")


def commission_west_aisle():
    materials = (
        asset("/Engine/BasicShapes/Cube"),
        asset("/Game/Crownfall/Assets/AltarAssets/MI_Stone2"),
        asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone"),
        asset("/Game/Crownfall/Assets/AltarAssets/MI_Stone3"),
    )
    stone_stairway("Crownfall Crypt Door", (-1020, -660, 0), 180, CATHEDRAL_THRESHOLD, 4, materials)
    arrival = tagged_start("Crownfall Arrival from Catacombs", "Crownfall.FromCatacombs",
                           unreal.Vector(*CATHEDRAL_LANDING) + CAPSULE_OFFSET, 0)
    gate = stair_gate("Crownfall Entrance to Forgotten Catacombs", "crownfall.to-catacombs",
                      "Forgotten Catacombs", CATACOMBS, "Catacombs.FromCrownfall", CATHEDRAL_THRESHOLD, 180)
    sign("Crownfall Entrance Sign", "Forgotten Catacombs", (-1530, -660, 350), yaw=0, size=23)
    lamp = asset("/Game/Hearthvale/Meshes/Details/SM_Lantern_a")
    prop("Crownfall Entrance Lantern", lamp, (-1495, -837, 162), 51)
    point_light("Crownfall Entrance Glow", (-1465, -800, 200), (145, 202, 240), 72, 370)

    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    view = place(kind, "Crownfall Crypt Entrance Camera", unreal.Vector(-1255, -660, 180), unreal.Rotator())
    view.set_editor_property("zone_id", "crownfall.crypt-entrance")
    view.set_editor_property("priority", 5)
    view.get_editor_property("bounds").set_box_extent(unreal.Vector(480, 295, 435))
    settings = view.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-47, yaw=170))
    settings.set_editor_property("distance", 790.0)
    settings.set_editor_property("focus_height", 44.0)
    settings.set_editor_property("fov", 49.0)
    view.set_editor_property("local_settings", settings)
    return gate, arrival


def commission_cathedral_entrance():
    world = world_for(CROWNFALL)
    yield
    gate, arrival = commission_west_aisle()
    yield from wait_for_navigation(world)
    volume = next(actor for actor in ACTORS.get_all_level_actors()
                  if actor.get_actor_label() == "Crownfall Nave and Gallery Navigation")
    default = next(actor for actor in ACTORS.get_all_level_actors()
                   if isinstance(actor, unreal.PlayerStart) and
                   str(actor.get_editor_property("player_start_tag")) == "DefaultArrival")
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Crownfall did not rebuild navigation for the west-aisle stairs")
    return validate_route(world, default, gate, arrival)


def main():
    operation = commission()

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

    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
