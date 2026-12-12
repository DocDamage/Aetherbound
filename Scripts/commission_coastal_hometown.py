"""Build the coastal hometown and its reciprocal road.

Use -ABHometownRoadOnly to refresh Elderboom's end after the hometown has been commissioned.
"""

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


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
ELDERBOOM = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
DOCKS = "/Game/Hivemind/Medieval_Docks"
POWELL = "/Game/Docks/VOL2_Powell"
TOWN = "/Game/Townsmith"
VILLAGE = "/Game/Village/Environment/Asset"
INITIAL = (940, 200, 0)
MEETING = (0, 0, 0)
FOUNTAIN = (-400, 0, 0)
PIER = (-1960, 285, -96)
INLAND_EXIT = (2380, 0, 0)
INLAND_START = (1850, 0, 0)


def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Missing coastal hometown dependency {path}")
    return result


def mesh_actor(label, mesh, position, rotation, collision=False):
    actor = place(unreal.StaticMeshActor, f"Hometown {label}", position, rotation)
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor, component


def block(label, material, xyz, size, *, collision=True, rotation=None):
    cube = asset("/Engine/BasicShapes/Cube")
    actor, component = mesh_actor(label, cube, unreal.Vector(*xyz), rotation or unreal.Rotator(), collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100.0)
    component.set_material(0, material)
    return actor


def prop(label, path, base, size, yaw=0, *, cast_shadow=True):
    position = unreal.Vector(*base)
    actor, component = mesh_actor(label, asset(path), position, unreal.Rotator(yaw=yaw))
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    x, y = (extent.y, extent.x) if yaw % 180 == 90 else (extent.x, extent.y)
    width, depth = (size[1], size[0]) if yaw % 180 == 90 else size[:2]
    actor.set_actor_scale3d(unreal.Vector(width/(2*x), depth/(2*y), size[2]/(2*extent.z)))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + position - center + unreal.Vector(0,0,extent.z),
                             False, True)
    component.set_editor_property("cast_shadow", cast_shadow)
    return actor


def sign(label, title, xyz, yaw, size=30):
    actor = place(unreal.TextRenderActor, f"Hometown {label}", unreal.Vector(*xyz),
                  unreal.Rotator(pitch=22, yaw=yaw))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(title))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(size)
    text.set_text_render_color(unreal.Color(255, 239, 198, 255))


def hardscape():
    stone = asset(f"{TOWN}/Materials/Instances/MI_Trim-Stone1")
    dirt = asset(f"{DOCKS}/Materials/Masters/MI_Dirt_01")
    wood = asset(f"{DOCKS}/Materials/instances/MI_WoodPlanks")
    for label, center, size, surface in (
        ("Fountain Court", (-25, 0, -130), (1700, 1710, 260), stone),
        ("Quay Promenade", (-967, 0, -152), (220, 1750, 300), stone),
        ("Inland Road", (1685, 0, -85), (1790, 630, 170), dirt),
        ("North Bluff", (650, 1635, -260), (4470, 2100, 510), dirt),
        ("South Bluff", (650, -1635, -260), (4470, 2100, 510), dirt),
        ("Pier Deck", (-1640, 281, -129), (1390, 450, 66), wood),
    ):
        block(label, surface, center, size)

    for i in range(4):
        for j in range(4):
            path = "SM_Cobbles_4M" if (i+j)%2 else "SM_Cobble_A"
            prop(f"Court Setts {i+1}-{j+1}", f"{DOCKS}/Static_Meshes/Cobblestone_Road/{path}",
                 (-630+i*400, -601+j*400, -11), (398, 398, 12))
    for i in range(3):
        top = -24*(i+1)
        block(f"Quay Tread {i+1}", wood, (-1094-i*53, 281, top-68), (54, 446, 136))
    for i in range(6):
        x = -1140-i*202
        prop(f"Pier Planks {i+1}", f"{DOCKS}/Static_Meshes/Building_Kit/WoodenFloor/SM_WoodFloor_A_01",
             (x, 281, -108), (201, 446, 13))
        for y in (78, 484):
            prop(f"Pier Pile {i+1}-{y}", f"{DOCKS}/Static_Meshes/Building_Kit/Logs/SM_Log_A",
                 (x, y, -334), (46, 46, 301))
    for label, xyz, size in (
        ("Quay South Sea Wall", (-1015,-459,51), (40, 947, 112)),
        ("Quay North Sea Wall", (-1015,694,51), (40, 374, 112)),
        ("Quay North End Wall", (-855,861,50), (320, 42, 112)),
        ("Quay South End Wall", (-855,-861,50), (320, 42, 112)),
        ("Pier North Rail", (-1740,506,-43), (1270, 26, 112)),
        ("Pier South Rail", (-1740,55,-43), (1270, 26, 112)),
        ("Pier Head Rail", (-2329,281,-40), (30, 455, 117)),
        ("West Court South Wall", (-825,-860,51), (665, 36, 115)),
        ("West Court North Wall", (-825,860,51), (665, 36, 115)),
        ("Inland North Wall", (1650,332,32), (1630, 42, 82)),
        ("Inland South Wall", (1650,-332,32), (1630, 42, 82)),
        ("Far Road Edge", (2592,0,52), (65, 708, 120)),
    ):
        block(label, wood if label.startswith("Pier") else stone, xyz, size)

    sea, component = mesh_actor("Open Sea", asset("/Engine/BasicShapes/Plane"),
                                unreal.Vector(-11800,0,-258), unreal.Rotator())
    sea.set_actor_scale3d(unreal.Vector(223, 310, 1))
    component.set_material(0, asset(f"{DOCKS}/Materials/instances/MI_Water"))
    component.set_editor_property("cast_shadow", False)

    for i, (point, size) in enumerate((
        ((-1250,-1220,-300), (1050,1150,510)), ((-1195,1350,-315), (1060,1125,495)),
        ((-1980,-1490,-302), (1020,820,320)), ((-2040,1490,-300), (720,895,289)),
        ((-5990,-2170,-277), (1025,1650,471)), ((-7210,-1390,-276), (1680,1160,359)),
    ), 1):
        prop(f"Shore Outcrop {i}", f"{DOCKS}/Static_Meshes/Rock_Kit/SM_RockCliff_0{(i-1)%4+1}",
             point, size)
    for index, y in enumerate((-156, 711), 1):
        prop(f"Fishing Boat {index}", f"{POWELL}/Meshes/SM_Boat_NN_17a",
             (-1710-index*56, y, -278), (426, 164, 122), 180 if index%2 else 0)
    for i in range(2):
        prop(f"Pier Catch Crate {i+1}", f"{DOCKS}/Static_Meshes/Props/Crates/SM_Crate_A_01",
             (-2100, 115+i*70, -95), (64, 55, 49))
    protect_coastal_walkways()


def protect_coastal_walkways():
    stone = asset(f"{TOWN}/Materials/Instances/MI_Trim-Stone1")
    dirt = asset(f"{DOCKS}/Materials/Masters/MI_Dirt_01")
    wood = asset(f"{TOWN}/Materials/Instances/MI_Trim-Wood1")

    for side, name in ((1, "North"), (-1, "South")):
        # The original 270 cm gap between the road and bluff had no floor.
        block(f"{name} Road Shoulder", dirt, (1840, side * 450, -65), (2110, 294, 126))
        block(f"{name} Seawall Extension", stone, (-1327, side * 594, 60), (540, 46, 140))

    def fence(label, x1, y1, x2, y2, deck):
        dx, dy = x2 - x1, y2 - y1
        span = math.hypot(dx, dy)
        turn = unreal.Rotator(yaw=math.degrees(math.atan2(dy, dx)))
        x, y = (x1 + x2) / 2, (y1 + y2) / 2
        guard = block(f"{label} Collision", wood, (x, y, deck + 57), (span + 30, 36, 146), rotation=turn)
        guard.set_actor_hidden_in_game(True)
        for height in (42, 108):
            block(f"{label} Rail {height}", wood, (x, y, deck + height), (span + 16, 16, 15),
                  rotation=turn, collision=False)
        bays = math.ceil(span / 240)
        for i in range(bays + 1):
            t = i / bays
            block(f"{label} Post {i + 1}", wood, (x1 + dx*t, y1 + dy*t, deck + 60), (26, 26, 128),
                  rotation=turn, collision=False)

    for side, name in ((1, "North"), (-1, "South")):
        fence(f"{name} Bluff Seaward Fence", -1566, side*594, -1566, side*2660, -5)
        fence(f"{name} Bluff Boundary Fence", -1566, side*2660, 2860, side*2660, -5)
        fence(f"{name} Bluff Inland Fence", 2860, side*2660, 2860, side*318, -5)
        fence(f"{name} Road End Fence", 2860, side*318, 2580, side*318, -4)

    # Close the joints at the pier stairs and extend the climbable-height deck rails.
    fence("Pier Seaward Fence", -2325, 68, -2325, 495, -96)
    for y, name in ((68, "South"), (495, "North")):
        fence(f"Pier {name} Approach Fence", -2325, y, -1045, y, -50)


def house(name, x, y, width, height, north):
    kit = f"{TOWN}/Meshes/Town_Kit"
    stone = asset(f"{TOWN}/Materials/Instances/MI_Trim-Stone1")
    trim = asset(f"{TOWN}/Materials/Instances/MI_Trim-Wood1")
    depth = 440
    face = y - (depth/2+11)*(1 if north else -1)
    yaw = 180 if north else 0
    block(f"{name} Plinth", stone, (x,y,height/2-3), (width,depth,height+6))
    prop(f"{name} Timber", f"{kit}/SM_Wall-HalfTimber-A", (x,face,0), (width,32,height), yaw)
    prop(f"{name} Roof", f"{kit}/SM_Roof-Main-5m-A1", (x,y,height-6), (width+118,depth+106,214), yaw)
    prop(f"{name} Door", f"{kit}/SM_Door-Single-A", (x-72,face-20 if north else face+20,0),
         (110,22,209), yaw)
    prop(f"{name} Window", f"{kit}/SM_Window-Single-C", (x+width/4,face-20 if north else face+20,126),
         (102,20,124), yaw)
    for i, corner in enumerate((x-width/2+20, x+width/2-20), 1):
        block(f"{name} Corner Beam {i}", trim, (corner,face,height/2), (28,48,height), collision=False)
    return face


def furnish():
    for name, x, y, width, height, north in (
        ("Netmaker Cottage", -575, 1075, 499, 332, True),
        ("Harbor Inn", 70, 1112, 655, 418, True),
        ("Net Loft", 741, 1160, 548, 398, True),
        ("Pilot House", -542, -1112, 565, 366, False),
        ("Salt Store", 92, -1144, 640, 405, False),
        ("Road Cottage", 768, -1120, 535, 352, False),
    ):
        house(name, x, y, width, height, north)
    prop("Inn Board", f"{TOWN}/Meshes/Props/SM_TavernSign_01", (153,838,208), (118,26,84))
    prop("Fountain", f"{VILLAGE}/Mesh/Prop_V01/SM_fountain_01a", FOUNTAIN, (326,326,192))
    prop("Fountain Water", f"{VILLAGE}/Mesh/Prop_V01/SM_fountain_Water_01a", (-400,0,74),
         (228,228,16), cast_shadow=False)
    basin, _ = mesh_actor("Fountain Basin Collision", asset("/Engine/BasicShapes/Cylinder"),
                          unreal.Vector(-400,0,43), unreal.Rotator(), collision=True)
    basin.set_actor_scale3d(unreal.Vector(3.18,3.18,.86))
    basin.set_actor_hidden_in_game(True)
    for i,(x,y,color) in enumerate(((-551,585,"Red"),(114,652,"Blue"),(-124,-667,"Green")),1):
        prop(f"Market Stall {i}", f"{TOWN}/Meshes/Props/SM_Market_Stand_01", (x,y,0), (235,125,191))
        fabric = asset(f"{TOWN}/Materials/Instances/MI_Cloth_Market_{color}")
        block(f"Market Awning {i}", fabric, (x,y,183), (249,143,10),
              collision=False, rotation=unreal.Rotator(roll=16))
        prop(f"Market Goods {i}", f"{VILLAGE}/Mesh/Prop_V02/SM_Crate_01a", (x-62,y,76), (61,54,29))
    for i,(x,y) in enumerate(((-687,-515),(-689,487),(760,535),(740,-525)),1):
        prop(f"Market Lantern {i}", f"{DOCKS}/Static_Meshes/Props/Lanterns/SM_Lantern",
             (x,y,78), (40,42,70))
    for side in (-1,1):
        for i in range(4):
            x = 1240 + 414*i
            y = side*(616+157*(i%2))
            prop(f"Road Pine {side}/{i+1}", f"{VILLAGE}/Foliage/Mesh/SM_PineTree_Spring_0{1+i%3}a",
                 (x,y,-7), (326,316,690))
    sign("Harbor Sign", "Harbor", (-770,385,173), 21)
    sign("Road Sign", "Elderboom", (2350,-205,206), 150)


def lighting_and_camera():
    sun = place(unreal.DirectionalLight, "Hometown Morning Sun", unreal.Vector(0,0,850),
                unreal.Rotator(pitch=-33,yaw=31))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 4.4)
    light.set_editor_property("light_color", unreal.Color(255,233,205,255))
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Hometown Skylight", unreal.Vector(0,0,1100), unreal.Rotator())
    sky_light = sky.get_editor_property("light_component")
    sky_light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_light.set_editor_property("real_time_capture", True)
    place(unreal.SkyAtmosphere, "Hometown Atmosphere", unreal.Vector(0,0,0), unreal.Rotator())
    place_hometown_sky()

    camera = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    for label, xyz, extents, priority, distance, pitch, yaw in (
        ("Road", (1560,0,100), (1150,725,550), 1, 1180, -42, 147),
        ("Court", (-70,0,100), (845,942,465), 2, 1420, -44, 150),
        ("Pier", (-1700,291,0), (770,447,417), 3, 1240, -36, 161),
    ):
        zone = place(camera, f"Hometown {label} Camera", unreal.Vector(*xyz), unreal.Rotator())
        zone.set_editor_property("zone_id", f"coastal-hometown.{label.lower()}")
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extents))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=pitch,yaw=yaw))
        settings.set_editor_property("distance", float(distance))
        settings.set_editor_property("focus_height", 45.0)
        settings.set_editor_property("fov", 51.0)
        settings.set_editor_property("check_collision", False)
        zone.set_editor_property("local_settings", settings)


def place_hometown_sky():
    sky_class = unreal.load_class(None, "/Game/GoodSkyV3/Blueprints/BP_GoodSkyV3.BP_GoodSkyV3_C")
    if not sky_class:
        raise RuntimeError("Add the Good SKY V3 pack under Content/GoodSkyV3")
    sky = place(sky_class, "Hometown Good SKY", unreal.Vector(), unreal.Rotator())
    for mesh in sky.get_components_by_class(unreal.StaticMeshComponent):
        mesh.set_collision_profile_name("NoCollision")
        mesh.set_editor_property("cast_shadow", False)
        unreal.WBLevelTools.set_component_navigation(mesh, False)
    return sky


def place_armorer():
    shop_type = unreal.load_class(None, "/Script/Aetherbound.ABPartyShop")
    at = unreal.Vector(114, 532, 0)
    shop = place(shop_type, "Harbor Armorer", at + CAPSULE_OFFSET, unreal.Rotator())
    shop.get_editor_property("bounds").set_box_extent(unreal.Vector(89, 72, 105))
    shop.set_editor_property("shop_name", unreal.Text("Harbor armorer"))
    shop.set_editor_property("stock_ids", [
        "eldervale.crimson-sword", "eldervale.stone-war-axe", "eldervale.watch-shield", "ironreach.work-leather",
    ])
    shop.set_editor_property("imported_min_rank", 1)
    shop.set_editor_property("imported_max_rank", 2)
    sign("Armorer Sign", "Armorer", (114, 584, 202), 270, 24)
    return shop


def path_length(world, origin, target):
    nav = unreal.WBLevelTools
    start = nav.project_navigation_point(world, origin, NAV_EXTENT)
    finish = nav.project_navigation_point(world, target, NAV_EXTENT)
    if start is None or finish is None or (target-finish).length2d() > 50:
        raise RuntimeError(f"Navigation missed authored point {target}")
    path = nav.find_navigation_path(world, start, finish)
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"Navigation cannot reach {target}")
    return round(path.get_path_length(), 1)


def coastal_map():
    if not ASSETS.does_asset_exist(HOMETOWN) and not LEVELS.new_level(HOMETOWN, False):
        raise RuntimeError(f"Could not create {HOMETOWN}")
    world = world_for(HOMETOWN)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    hardscape()
    furnish()
    place_armorer()
    lighting_and_camera()
    start = tagged_start("Hometown Arrival", "DefaultArrival", unreal.Vector(*INITIAL)+CAPSULE_OFFSET, 150)
    arrival = tagged_start("Hometown Arrival from Elderboom", "Hometown.FromElderboom",
                           unreal.Vector(*INLAND_START)+CAPSULE_OFFSET, 180)
    gate = travel_exit("Hometown Road to Elderboom", "hometown.to-elderboom", "Elderboom", ELDERBOOM,
                       "Elderboom.FromHometown", unreal.Vector(*INLAND_EXIT))
    volume = place(unreal.NavMeshBoundsVolume, "Hometown Navigation", unreal.Vector(110,0,10), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(5270,2350,1080)):
        raise RuntimeError("Could not define the hometown navigation bounds")
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, start.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError(f"Recast did not cover the hometown start ({tiles} tiles)")
    from_spawn = start.get_actor_location()
    report = validate_route(world, start, gate, arrival, save=False)
    report.update(nav_tiles=tiles, meeting_floor_cm=MEETING, pier_floor_cm=PIER,
                  meet_path_cm=path_length(world, from_spawn, unreal.Vector(*MEETING)),
                  pier_path_cm=path_length(world, from_spawn, unreal.Vector(*PIER)))
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the tested coastal hometown")
    unreal.log(f"AB_HOMETOWN_MAP_SAVED {report}")
    return report


def elderboom_road():
    world = world_for(ELDERBOOM)
    yield
    initial, = [actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)
                and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
    existing = [actor.get_actor_location() for actor in ACTORS.get_all_level_actors()
                if actor.get_class().get_name() in (
                    "ABTravelExit", "ABBuildingDoor", "ABWaystation", "ABDiscoveryMarker",
                    "ABPartyBattleEncounter",
                )
                and actor.get_actor_label() != "Elderboom Road to Coastal Hometown"]
    nav = unreal.WBLevelTools
    extent = unreal.Vector(78, 78, 1000)
    candidates = ((2470, 2140), (2520, 2140), (2390, 1680), (2660, 510), (2180, 700), (2910, 2100),
                  (3570, 2520), (3070, 2730), (3900, 2550), (4150, 2430), (2150, 2990))
    arrival_offsets = (
        (470, 0), (400, 245), (325, 350), (0, 470), (-325, 350), (-470, 0), (-325, -350),
        (0, -470), (325, -350), (400, -245), (0, 370), (0, -370),
    )

    def clear_floor(x, y, z, clearance):
        sample = unreal.Vector(x, y, z)
        projected = nav.project_navigation_point(world, sample, extent)
        if projected is None or (sample - projected).length2d() > 75:
            return None
        return projected if all((projected - other).length2d() >= clearance for other in existing) else None

    def approach(a, b):
        try:
            return path_length(world, a, b)
        except RuntimeError:
            return None

    for x, y in candidates:
        destination = clear_floor(x, y, 145, 420)
        if destination is None or not approach(initial.get_actor_location(), destination):
            continue
        for dx, dy in arrival_offsets:
            recovery = clear_floor(destination.x + dx, destination.y + dy, destination.z, 420)
            if recovery is None or abs(recovery.z - destination.z) > 82:
                continue
            street = recovery - destination
            separation = street.length2d()
            distance = approach(recovery, destination)
            if not distance or not 300 <= separation <= 700 or not 300 <= distance <= min(1000, 1.5 * separation):
                continue
            if not approach(initial.get_actor_location(), recovery):
                continue

            heading = math.degrees(math.atan2(street.y, street.x))
            tangent = street / separation
            side = unreal.Vector(-tangent.y, tangent.x, 0)
            for offset in (225, -225, 145, -145, 85, -85):
                sign_origin = destination + tangent * 150 + side * offset
                post = clear_floor(sign_origin.x, sign_origin.y, destination.z, 320)
                if post is not None:
                    break
            else:
                continue
            arrival = tagged_start("Elderboom Arrival from Hometown", "Elderboom.FromHometown",
                                   recovery+CAPSULE_OFFSET, heading)
            gate = travel_exit("Elderboom Road to Coastal Hometown", "elderboom.to-hometown",
                               "Coastal Hometown", HOMETOWN, "Hometown.FromElderboom", destination, post)
            report = validate_route(world, initial, gate, arrival)
            report.update(return_walk_cm=distance, return_separation_cm=round(separation, 1))
            return report
    raise RuntimeError("No Elderboom street has a clear hometown departure and a direct return landing")


def main():
    unreal.log("AB_HOMETOWN_BEGIN")

    def commission():
        folder = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / "CoastalHometownCommission.json"
        road_only = "-abhometownroadonly" in unreal.SystemLibrary.get_command_line().casefold().split()
        report = json.loads(output.read_text(encoding="utf-8")) if road_only and output.is_file() else {}
        if not road_only:
            report["hometown"] = yield from coastal_map()
        elderboom = yield from elderboom_road()
        report["elderboom"] = elderboom
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        unreal.log(f"AB_HOMETOWN_COMMISSION_OK {elderboom}")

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
