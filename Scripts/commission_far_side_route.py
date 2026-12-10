"""Author the rail ridge, staffed outpost and reciprocal Meridian service gate."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_ironreach_industry import (
    GAME_MODE, STATION_MESH, CAFE, TOWN, asset, box, camera, daylight, discovery, lettering, material, mesh, prop,
)
from commission_meridian_observatory import MERIDIAN
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start, travel_exit, wait_for_navigation, world_for,
)


IRONREACH = "/Game/Aetherbound/World/Ironreach"
ROUTE = f"{IRONREACH}/FarSideRoute/L_FarSideRoute"
OUTPOST = f"{IRONREACH}/FarSideOutpost/L_FarSideOutpost"
OBSERVATORY = f"{IRONREACH}/FarSideObservatory/L_FarSideObservatory"
COUNCIL_ID = "ironreach.meridian.alignment-council"
CREW_DIRECTIONS_ID = "ironreach.far-side-outpost.crew-directions"
TOWNSFOLK = "/Game/Aetherbound/Characters/Townsfolk"
DISPATCHER_MESH = f"{TOWNSFOLK}/Shopkeeper/SK_Shopkeeper.SK_Shopkeeper"
MECHANIC_MESH = f"{TOWNSFOLK}/Pell/SK_Pell.SK_Pell"
CREW_DIRECTIONS = (840, 302, 0)
RAVINE_BRIDGE = (-950, 0, 0)
RIDGE_FOOT = (1360, 0, 0)
RIDGE_HEAD = (2240, 0, 192)
DANGER_WALK = (-200, 1170)
BATTLE_STAGE = (680, 400, 0)


@dataclass(frozen=True)
class Passage:
    label: str
    sill: tuple
    arrival: tuple
    yaw: int
    exit_id: str
    destination: str
    destination_label: str
    target_tag: str
    local_tag: str


MERIDIAN_GATE = Passage("Meridian Far-Side Gate", (470, -1120, 240), (470, -750, 240), 90,
                       "meridian.to-far-side-route", ROUTE, "Far-Side Rail Route", "FarSideRoute.FromMeridian",
                       "MeridianObservatory.FromFarSideRoute")
ROUTE_GATES = (
    Passage("Ridge Meridian Gate", (-2810, 0, 0), (-2440, 0, 0), 0, "far-side-route.to-meridian", MERIDIAN,
            "Meridian Observatory", "MeridianObservatory.FromFarSideRoute", "FarSideRoute.FromMeridian"),
    Passage("Ridge Outpost Gate", (2770, 0, 192), (2400, 0, 192), 180, "far-side-route.to-outpost", OUTPOST,
            "Far-Side Rail Outpost", "FarSideOutpost.FromRoute", "FarSideRoute.FromOutpost"),
)
OUTPOST_GATES = (
    Passage("Outpost Ridge Gate", (-1830, 0, 0), (-1460, 0, 0), 0, "far-side-outpost.to-route", ROUTE,
            "Far-Side Rail Route", "FarSideRoute.FromOutpost", "FarSideOutpost.FromRoute"),
    Passage("Outpost Observatory Gate", (1780, 0, 0), (1410, 0, 0), 180, "far-side-outpost.to-observatory",
            OBSERVATORY, "Far-Side Observatory", "FarSideObservatory.FromOutpost", "FarSideOutpost.FromObservatory"),
)


def tuple_at(vector):
    return vector.x, vector.y, vector.z


def basis(yaw):
    orientation = unreal.Rotator(yaw=yaw)
    return unreal.MathLibrary.get_forward_vector(orientation), unreal.MathLibrary.get_right_vector(orientation)


def clearance_guard(label, xyz, span, height=104):
    x, y, z = xyz
    prop(label, f"{STATION_MESH}/Modular/SM_Exterior_Fence_01_A", xyz, (*span, height),
         90 if span[0] < span[1] else 0)
    box(f"{label} Collision", (x, y, z + height / 2), (*span, height), material("Metal_03"), visible=False)


def tilted_box(label, center, size, surface, rotation, *, collision=True, visible=True):
    actor, component = mesh(label, "/Engine/BasicShapes/Cube", tuple_at(center), rotation, collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100)
    actor.set_actor_hidden_in_game(not visible)
    component.set_editor_property("cast_shadow", visible)
    component.set_material(0, surface)
    return actor


def inclined_walk(label, bottom, top, width):
    a, b = unreal.Vector(*bottom), unreal.Vector(*top)
    travel = b - a
    rotation = unreal.MathLibrary.make_rot_from_x(travel)
    up = unreal.MathLibrary.get_up_vector(rotation)
    side = unreal.MathLibrary.get_right_vector(rotation)
    center = (a + b) / 2
    length = travel.length() + 12
    tilted_box(label, center - up * 18, (length, width, 36), material("Stair_Concreate_01"), rotation)
    for sign in (-1, 1):
        edge = center + side * (sign * (width / 2 - 12))
        tilted_box(f"{label} Guard {sign}", edge + unreal.Vector(0, 0, 55), (length, 18, 111),
                   material("Metal_03"), rotation, visible=False)
        tilted_box(f"{label} Handrail {sign}", edge + unreal.Vector(0, 0, 111), (length, 17, 14),
                   material("Bronze_01"), rotation, collision=False)
        for index in range(1, 6):
            footing = a + travel * (index / 6) + side * (sign * (width / 2 - 12))
            box(f"{label} Rail Post {sign}/{index}", tuple_at(footing + unreal.Vector(0, 0, 55)), (19, 19, 106),
                material("Metal_03"), collision=False)
    for index in range(1, 9):
        footing = a + travel * (index / 9)
        tilted_box(f"{label} Grip {index}", footing + up * 1.4, (7, width - 26, 3), material("Bronze_01"),
                   rotation, collision=False)


def gateway(site, local_name, *, required=None):
    center = unreal.Vector(*site.sill)
    forward, side = basis(site.yaw)
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    rotation = unreal.Rotator(yaw=site.yaw)
    for sign in (-1, 1):
        edge = center + side * (sign * 144)
        tilted_box(f"{site.label} Foot {sign}", edge + unreal.Vector(0, 0, 26), (82, 58, 55), steel, rotation)
        tilted_box(f"{site.label} Post {sign}", edge + unreal.Vector(0, 0, 156), (63, 47, 263), bronze, rotation)
        leaf = tuple_at(edge - forward * 74 + unreal.Vector(0, 0, 26))
        spans = (26, 137, 181) if site.yaw == 90 else (137, 26, 181)
        mesh_yaw = 0 if site.yaw == 90 else 90
        prop(f"{site.label} Folded Leaf {sign}", f"{STATION_MESH}/interior_Set/SM_Main_Door_Gate_01", leaf, spans, mesh_yaw)
        lamp = tuple_at(edge + forward * 33 + unreal.Vector(0, 0, 155))
        prop(f"{site.label} Sconce {sign}", f"{STATION_MESH}/interior_Set/SM_Wall_Light_01", lamp, (38, 40, 65))
    lintel = tilted_box(f"{site.label} Lintel", center + unreal.Vector(0, 0, 291), (68, 359, 42), steel, rotation)
    lintel.set_editor_property("tags", [f"FarSideGate.{site.exit_id}"])
    tilted_box(f"{site.label} Sill", center - unreal.Vector(0, 0, 2), (110, 228, 10), bronze, rotation)
    for sign, word in ((1, site.destination_label), (-1, local_name)):
        mark = center + forward * (sign * 37) + unreal.Vector(0, 0, 291)
        lettering(f"{site.label} Sign {sign}", word, tuple_at(mark), site.yaw + (180 if sign < 0 else 0), 18)
    gate = travel_exit(site.label, site.exit_id, site.destination_label, site.destination, site.target_tag, center)
    gate.set_actor_rotation(rotation, True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(73, 112, 122))
    if required:
        gate.set_editor_property("required_discovery", required)
        gate.set_editor_property("locked_message", unreal.Text("Speak with the party at Meridian's telescope first."))
    arrival = tagged_start(f"{site.label} Inside Arrival", site.local_tag,
                           unreal.Vector(*site.arrival) + CAPSULE_OFFSET, site.yaw)
    return site, gate, arrival


def basin(prefix, rocks):
    stone = material("Cliff_02_A")
    box(f"{prefix} Canyon Floor", (0, 400, -888), (12020, 9800, 115), stone, collision=False)
    for index, (x, y, footprint, height) in enumerate(rocks, 1):
        prop(f"{prefix} Limestone {index}", f"{STATION_MESH}/Nature/SM_Cliff_0{1 + index % 3}_A",
             (x, y, -866), (*footprint, height), 90 * (index % 4))


def rails(label, x_west, x_east, y, z):
    steel = material("Metal_03")
    wood = material("Wooden_01")
    for offset in (-71, 71):
        box(f"{label} Rail {offset}", ((x_west + x_east) / 2, y + offset, z + 4), (x_east - x_west, 13, 8),
            steel, collision=False)
    for index, x in enumerate(range(x_west + 45, x_east, 135), 1):
        box(f"{label} Sleeper {index}", (x, y, z + 1), (31, 191, 4), wood, collision=False)


def ridge_route():
    paving = material("Concreate_Floor_02")
    steel = material("Metal_03")
    masonry = material("Brick_02")
    box("Ridge West Cut Road", (-2350, 0, -47), (1520, 655, 94), paving)
    box("Ridge Ravine Bridge Deck", (-1030, 0, -34), (1165, 528, 68), steel)
    box("Ridge Bridge Girder Underside", (-1030, 0, -92), (1182, 469, 52), steel, collision=False)
    box("Ridge Open Plateau", (531, 55, -45), (1981, 2080, 90), paving)
    box("Ridge Upper Landing", (2622, 0, 153), (872, 665, 78), paving)
    inclined_walk("Ridge Outpost Grade", (1505, 0, 0), (2203, 0, 192), 499)
    for side in (-1, 1):
        clearance_guard(f"Ridge Cut Guard {side}", (-2340, side * 310, 0), (1525, 27))
        for index, x in enumerate((-1463, -1182, -901, -620), 1):
            clearance_guard(f"Bridge Guard {side}/{index}", (x, side * 250, 0), (286, 27))
        clearance_guard(f"Ridge Upper Rim {side}", (2622, side * 315, 192), (872, 27))
        for index, x in enumerate((-1360, -680), 1):
            prop(f"Ridge Bridge Braced Leg {side}/{index}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                 (x, side * 205, -858), (109, 107, 745))
    for name, p, dims in (
        ("Cut dead-end keeper", (-3078, 0, 0), (27, 650)), ("Outpost end safety", (3040, 0, 192), (27, 653)),
        ("Ridge north rim", (545, 1083, 0), (1960, 28)), ("Ridge south rim", (545, -946, 0), (1970, 29)),
        ("Ridge west shelf south", (-435, -606, 0), (30, 666)), ("Ridge west shelf north", (-435, 673, 0), (31, 821)),
        ("Ridge east cliff south", (1502, -588, 0), (29, 709)), ("Ridge east cliff north", (1502, 662, 0), (30, 858)),
    ):
        clearance_guard(name, p, dims)
    for index, x in enumerate((-2890, -2030, -26, 1090), 1):
        prop(f"Ridge Signal {index}", f"{STATION_MESH}/interior_Set/SM_Standing_Light_01",
             (x, -266 if x < -400 else -566, 0), (54, 61, 185))
    for x in (-1480, -583):
        box(f"Ridge Bridge Abutment {x}", (x, 0, -180), (166, 654, 292), masonry, collision=False)
    rails("Ridge West Maintenance Line", -2945, -1630, 0, 0)
    rails("Ridge Bridge Maintenance Line", -1600, -459, 0, 0)
    rails("Ridge Plateau Maintenance Line", -444, 1472, 0, 0)
    prop("Ridge Overlook Shelter", f"{STATION_MESH}/Modular/SM_Clock_Tower_Roof_01_A",
         (-33, -700, 171), (485, 283, 174))
    for x in (-244, 181):
        box(f"Ridge Shelter Pier {x}", (x, -700, 91), (42, 39, 194), steel, collision=False)
    lettering("Ridge Track Sign", "Far-Side Rail Outpost", (-33, -723, 205), 90, 22)
    basin("Ridge", ((-2890, 1211, (1510, 1490), 1030), (-1670, -1215, (1870, 1390), 771),
                     (-990, 1430, (1520, 1560), 960), (260, 1660, (1810, 1590), 1083),
                     (1320, -1518, (1700, 1400), 817), (2730, 1260, (1890, 1580), 1144),
                     (3490, -775, (1520, 1390), 881), (15, -2240, (2100, 1440), 632)))


def crew(label, mesh_path, feet, yaw, height):
    pawn = place(unreal.SkeletalMeshActor, label, unreal.Vector(*feet), unreal.Rotator(yaw=yaw))
    component = pawn.get_component_by_class(unreal.SkeletalMeshComponent)
    model = asset(mesh_path)
    if not isinstance(model, unreal.SkeletalMesh):
        raise RuntimeError(f"{mesh_path} must be a rigged skeletal asset")
    component.set_skeletal_mesh_asset(model)
    component.set_collision_profile_name("NoCollision")
    pawn.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    if extent.z <= .001:
        raise RuntimeError(f"Skeletal bounds are invalid for {mesh_path}")
    scale = height / (2 * extent.z)
    pawn.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    pawn.set_actor_location(pawn.get_actor_location() + unreal.Vector(*feet) - center + unreal.Vector(0, 0, extent.z),
                            False, True)
    pawn.set_editor_property("tags", ["FarSideOutpost.Crew"])


def outpost():
    paving, steel, brick = material("Concreate_Floor_02"), material("Metal_03"), material("Brick_02")
    box("Outpost Service Yard", (0, 20, -40), (4320, 1670, 80), paving)
    for label, xyz, span in (
        ("South rim", (0, -790, 0), (4300, 23)), ("North rim", (0, 825, 0), (4300, 23)),
        ("West apron end", (-2137, 0, 0), (31, 1640)), ("East apron end", (2137, 0, 0), (31, 1640)),
    ):
        clearance_guard(f"Outpost {label}", xyz, span)
    for edge in (-1830, 1780):
        for side in (-1, 1):
            box(f"Outpost Approach Wing {edge}/{side}", (edge, side * 467, 55), (57, 640, 114), brick)
    for index, (x, y, width, height) in enumerate(((-1230, 618, 479, 300), (-443, 717, 492, 333),
                                                  (374, 726, 575, 374), (1330, 656, 480, 317)), 1):
        box(f"Outpost Utility Building {index}", (x, y, height / 2), (width, 308, height), brick)
        prop(f"Outpost Clerestory {index}", f"{CAFE}/Modular/SM_Cafe_Window_Wall_01_A",
             (x, y - 161, 107), (width - 75, 42, height - 114))
        prop(f"Outpost Utility Roof {index}", f"{STATION_MESH}/Modular/SM_Clock_Tower_Roof_01_A",
             (x, y, height - 8), (width + 32, 343, 146))
    # Rail geometry stays to the near side of the walkable concrete rendezvous.
    rails("Outpost Service Siding", -1650, 1651, -483, 0)
    prop("Outpost Cargo Trolley", f"{STATION_MESH}/interior_Set/SM_Cart_01", (-631, -484, 3), (224, 141, 122))
    for index, (x, y) in enumerate(((-930, 401), (-647, 435), (-380, -630), (1340, -613), (1130, 465)), 1):
        prop(f"Outpost Supply Box {index}", f"{TOWN}/Meshes/Props/SM_Crate_A_02", (x, y, 0), (86, 78, 72))
    for index, x in enumerate((-1240, -475, 208, 670, 1250), 1):
        prop(f"Outpost Lamps {index}", f"{STATION_MESH}/interior_Set/SM_Standing_Light_01", (x, -286, 0), (61, 59, 179))
    prop("Outpost Dispatch Desk", f"{CAFE}/Props/SM_Table_01_A", (1025, 353, 0), (164, 93, 87))
    box("Outpost Dispatch Desk Collision", (1025, 353, 40), (150, 87, 80), steel, visible=False)
    prop("Outpost Dispatch Waybill", f"{STATION_MESH}/interior_Set/SM_Papers_Folded_01", (1009, 343, 87), (55, 50, 5))
    box("Outpost Dispatch Plate", (975, 525, 229), (289, 13, 39), steel, collision=False)
    lettering("Outpost Dispatch", "Rail crew dispatch", (975, 516, 232), -90, 22)
    crew("Dispatcher Nera", DISPATCHER_MESH, (1026, 465, 0), 180, 173)
    crew("Rail watch Iven", MECHANIC_MESH, (-630, 337, 0), 180, 178)
    discovery("Outpost Crew Directions", CREW_DIRECTIONS_ID, CREW_DIRECTIONS, "The rail crew's directions",
              "Far-Side Rail Outpost", "Dispatcher Nera pointed past the eastern gate. Follow the old signal posts "
              "up to the far-side observatory. The higher room still has a sightline back to Meridian, and the "
              "station crew keep the last observer's log beside the scope.")
    basin("Outpost", ((-2100, 1550, (1400, 1270), 1028), (-870, 1660, (1620, 1320), 982),
                       (870, 1710, (1740, 1450), 1056), (2030, 1560, (1690, 1350), 1175),
                       (1980, -1440, (1440, 1340), 842), (-2180, -1730, (1440, 1510), 887)))


def meridian_gallery():
    paving, brass, steel = material("Concreate_Floor_02"), material("Bronze_01"), material("Metal_03")
    inclined_walk("Meridian Far-Side Service Ramp", (470, -233, 126), (470, -553, 240), 322)
    box("Meridian Far-Side Service Gallery", (470, -982, 207), (340, 866, 66), paving)
    box("Meridian Far-Side Gallery Fascia", (470, -982, 169), (353, 864, 42), steel, collision=False)
    for side in (-1, 1):
        x = 470 + side * 156
        clearance_guard(f"Meridian Side Gallery Rail {side}", (x, -959, 240), (23, 808), 108)
        for index, y in enumerate((-727, -1050, -1340), 1):
            prop(f"Meridian Gallery Strut {side}/{index}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                 (x, y, -620), (58, 55, 824))
    clearance_guard("Meridian Service Gallery End", (470, -1390, 240), (331, 26), 109)
    box("Meridian Far-Side Wall Sign Plate", (343, -276, 305), (264, 12, 40), brass, collision=False)
    lettering("Meridian Far-Side Wall Sign", "Far-Side rail route", (343, -285, 305), -90, 20)
    camera("Meridian Far-Side", "Service Gallery", (470, -1020, 335), (288, 452, 400), 7, 73, -40, 1190)


def nav_point(world, xyz):
    query = unreal.Vector(*xyz)
    found = unreal.WBLevelTools.project_navigation_point(world, query + CAPSULE_OFFSET, NAV_EXTENT)
    if found is None or (found - query).length2d() > 35 or abs(found.z - query.z) > 35:
        raise RuntimeError(f"No exact walkable Far-Side floor at {xyz}: {found}")
    return found


def path(world, start, finish):
    nav = unreal.WBLevelTools.find_navigation_path(world, start, finish)
    if not nav or not nav.is_valid() or nav.is_partial():
        raise RuntimeError(f"No complete Far-Side path between {start} and {finish}")
    return round(nav.get_path_length(), 1)


def verify(world, volume, start, entries, landmarks):
    yield from wait_for_navigation(world)
    count, projected = unreal.WBLevelTools.build_navigation_for_start(volume, start.get_actor_location())
    if not projected or count < 5:
        raise RuntimeError(f"Recast missed the starting floor of {world.get_name()}")
    result = {"nav_tiles": count, "gates": {}, "walks_cm": {}}
    for site, gate, arrival in entries:
        sill = nav_point(world, tuple_at(gate.get_actor_location() - CAPSULE_OFFSET))
        inside = nav_point(world, tuple_at(arrival.get_actor_location() - CAPSULE_OFFSET))
        forward, _ = basis(site.yaw)
        exterior = nav_point(world, tuple_at(unreal.Vector(*site.sill) - forward * 174))
        walk = path(world, inside, sill)
        through = path(world, inside, exterior)
        start_nav = unreal.WBLevelTools.project_navigation_point(world, start.get_actor_location(), NAV_EXTENT)
        from_start = path(world, start_nav, inside)
        if not 340 <= walk <= 420 or not 510 <= through <= 590:
            raise RuntimeError(f"The {site.label} landing is indirect: {walk=} {through=}")
        result["gates"][site.exit_id] = {"arrival": site.local_tag, "return_walk_cm": walk, "through_cm": through,
                                           "default_to_inward_cm": from_start, "yaw": site.yaw,
                                           "floor": site.sill, "landing": site.arrival}
    for (a_name, a), (b_name, b) in zip(landmarks, landmarks[1:]):
        result["walks_cm"][f"{a_name} to {b_name}"] = path(world, nav_point(world, a), nav_point(world, b))
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save the verified {world.get_name()}")
    unreal.log(f"AB_FAR_SIDE_MAP_SAVED {world.get_name()} {result}")
    return result


def commission_map(package, title, build, default, nav_center, nav_size, sites, cameras, landmarks):
    world = world_for(package)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    build()
    daylight(title)
    for setup in cameras:
        camera(title, *setup)
    initial = tagged_start(f"{title} Default Arrival", "DefaultArrival", unreal.Vector(*default) + CAPSULE_OFFSET, 0)
    entries = [gateway(site, title) for site in sites]
    volume = place(unreal.NavMeshBoundsVolume, f"{title} Recast", unreal.Vector(*nav_center), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(*nav_size)):
        raise RuntimeError(f"Could not configure {title} Recast")
    return (yield from verify(world, volume, initial, entries, landmarks))


def commission_meridian():
    world = world_for(MERIDIAN)
    yield from wait_for_navigation(world)
    actors = ACTORS.get_all_level_actors()
    missing = not any(actor.get_actor_label() == "Meridian Alignment Council" for actor in actors)
    if missing:
        raise RuntimeError("Commission the existing alignment council before attaching its unlocked gate")
    volume, = [actor for actor in actors if actor.get_actor_label() == "Meridian Route Navigation"]
    initial, = [actor for actor in actors if isinstance(actor, unreal.PlayerStart)
                and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
    meridian_gallery()
    fresh_exit = gateway(MERIDIAN_GATE, "Meridian Observatory", required=COUNCIL_ID)
    volume.set_actor_location(unreal.Vector(-850, -320, 120), False, True)
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(5820, 2420, 1220)):
        raise RuntimeError("Could not enlarge Meridian navigation to cover the additive service gallery")
    return (yield from verify(world, volume, initial, [fresh_exit], (
        ("Original chamber", (690, -49, 126)), ("Branch foot", (470, -218, 126)),
        ("Gallery head", (470, -643, 240)), ("Far-Side gate", MERIDIAN_GATE.sill),
    )))


def commission_ridge():
    return (yield from commission_map(
        ROUTE, "Far-Side Rail Route", ridge_route, (-2290, -104, 0), (-42, 50, 140), (6450, 2300, 935),
        ROUTE_GATES, (("Rail cut", (-2320, 0, 120), (822, 540, 450), 2, 67, -42, 1300),
                      ("Ravine", (-1050, 0, 132), (701, 511, 410), 3, 67, -40, 1450),
                      ("Plateau", (542, 50, 137), (1030, 1130, 445), 1, 84, -43, 1310),
                      ("Approach", (2320, 0, 228), (833, 510, 490), 3, 104, -42, 1250)),
        (("Inward", ROUTE_GATES[0].arrival), ("Bridge", RAVINE_BRIDGE), ("Plateau", (710, 0, 0)),
         ("Battle stage", BATTLE_STAGE), ("Grade foot", RIDGE_FOOT), ("Grade head", RIDGE_HEAD),
         ("Outpost apron", ROUTE_GATES[1].arrival)),
    ))


def commission_outpost():
    return (yield from commission_map(
        OUTPOST, "Far-Side Rail Outpost", outpost, (-1350, -155, 0), (0, 35, 120), (4470, 1810, 950),
        OUTPOST_GATES, (("Yard", (0, 0, 110), (1954, 845, 430), 1, 83, -42, 1270),
                        ("Ridge arrival", (-1750, 0, 110), (650, 425, 430), 3, 75, -43, 1190),
                        ("Crew", (841, 328, 109), (430, 290, 410), 4, 88, -38, 1080),
                        ("East gate", (1747, 0, 110), (640, 410, 421), 3, 105, -42, 1190)),
        (("Ridge apron", OUTPOST_GATES[0].arrival), ("Yard", (-200, 0, 0)), ("Crew directions", CREW_DIRECTIONS),
         ("Observatory apron", OUTPOST_GATES[1].arrival)),
    ))


def commission():
    flags = unreal.SystemLibrary.get_command_line().casefold().split()
    ridge_only = "-abfarsiderouteonly" in flags
    outpost_only = "-abfarsideoutpostonly" in flags
    meridian_only = "-abfarsidemeridianonly" in flags
    for package in (ROUTE, OUTPOST):
        if not ASSETS.does_asset_exist(package) and not LEVELS.new_level(package, False):
            raise RuntimeError(f"Could not bootstrap {package}")
    folder = Path(unreal.Paths.project_saved_dir()) / "FabImport"
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / "FarSideRouteCommission.json"
    partial = ridge_only or outpost_only or meridian_only
    report = json.loads(output.read_text(encoding="utf-8")) if partial and output.is_file() else {}
    if not outpost_only and not meridian_only:
        report["route"] = yield from commission_ridge()
    if not ridge_only and not meridian_only:
        if not ASSETS.does_asset_exist(OBSERVATORY):
            raise RuntimeError("Bootstrap the Far-Side Observatory before wiring the outpost gateway")
        for path_name in (DISPATCHER_MESH, MECHANIC_MESH):
            asset(path_name)
        report["outpost"] = yield from commission_outpost()
        report["crew_assets"] = [DISPATCHER_MESH, MECHANIC_MESH]
    if not ridge_only and not outpost_only:
        report["meridian"] = yield from commission_meridian()
    report["danger_walk_x"] = DANGER_WALK
    report["suggested_battle_stage_floor"] = BATTLE_STAGE
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_FAR_SIDE_COMMISSION_OK")


def main():
    job = commission()

    def tick(_):
        if job.gi_running:
            return
        try:
            next(job)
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
