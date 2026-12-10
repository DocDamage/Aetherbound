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
        ("Vestibule West Wall", -525, 0, 0, 58, 825, 345),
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
        ("Return Passage Outer Rail", 1684, 1475, -360, 3720, 55, 116),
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

    sign("Entry Plaque", "Forgotten Catacombs", (-105, -351, 202), size=34)
    sign("Crownfall Sign", "Crownfall Cathedral", (-342, -222, 172))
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
        ("Exploration Camera", (1800, 550, 0), (2550, 1200, 950), 1050, -44, 1),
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
                           unreal.Vector(*UPPER_START) + CAPSULE_OFFSET + unreal.Vector(132, 0, 0), 0)
    gate = travel_exit(label("Return to Crownfall"), "catacombs.to-crownfall", "Crownfall Cathedral",
                       CROWNFALL, "Crownfall.FromCatacombs", unreal.Vector(-411, 0, 0))
    volume = place(unreal.NavMeshBoundsVolume, label("Navigation"), unreal.Vector(1800, 510, -84),
                   unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(4800, 2600, 1400)):
        raise RuntimeError("Could not set the Catacombs navigation bounds")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Catacombs did not build Recast navigation")
    lengths = nav_checks(world)
    returned = validate_route(world, default, gate, arrival)

    world = world_for(CROWNFALL)
    yield
    gate, arrival = commission_west_aisle()
    default = next(actor for actor in ACTORS.get_all_level_actors()
                   if isinstance(actor, unreal.PlayerStart) and
                   str(actor.get_editor_property("player_start_tag")) == "DefaultArrival")
    entry = validate_route(world, default, gate, arrival)
    report = {"catacombs_tiles": tiles, "walking_legs_cm": lengths, "entrance": entry, "return": returned}
    folder = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "CatacombsCommission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_CATACOMBS_COMMISSION_OK {report}")


def commission_west_aisle():
    position = unreal.Vector(-975, -615, 0)
    arrival = tagged_start("Crownfall Arrival from Catacombs", "Crownfall.FromCatacombs",
                           unreal.Vector(-1200, -350, 0) + CAPSULE_OFFSET, 32)
    gate = travel_exit("Crownfall Entrance to Forgotten Catacombs", "crownfall.to-catacombs",
                       "Forgotten Catacombs", CATACOMBS, "Catacombs.FromCrownfall", position)
    sign("Crownfall Entrance Sign", "Forgotten Catacombs", (-1100, -655, 176), size=25)
    lamp = asset("/Game/Hearthvale/Meshes/Details/SM_Lantern_a")
    prop("Crownfall Entrance Lantern", lamp, (-1120, -603, 3), 75)
    point_light("Crownfall Entrance Glow", (-1120, -603, 108), (165, 200, 255), 135, 390)
    return gate, arrival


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
