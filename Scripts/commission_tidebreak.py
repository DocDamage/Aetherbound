"""Commission the five coastal Tidebreak maps, their branches and travel gates."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_ironreach_industry import GAME_MODE, asset, box, camera, daylight, discovery, lettering, light, material, prop
from regional_trailheads import CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit, wait_for_navigation, world_for

ROOT = "/Game/Aetherbound/World/Tidebreak"
ESTUARY = "/Game/Aetherbound/World/Verdanth/EstuaryWatch/L_EstuaryWatch"
DOCKS = "/Game/Hivemind/Medieval_Docks"
TOWN = "/Game/Townsmith"
POWELL = "/Game/Docks/VOL2_Powell/Meshes"
NAV = unreal.WBLevelTools


@dataclass(frozen=True)
class Branch:
    key: str
    name: str
    junction: int
    at: tuple
    size: tuple
    text: str
    back: int = -1


@dataclass(frozen=True)
class Coast:
    key: str
    name: str
    slug: str
    terrain: str
    spine: tuple
    branches: tuple

    @property
    def package(self):
        return f"{ROOT}/{self.key}/L_{self.key}"


COAST = (
    Coast("SaltwindApproach", "Saltwind Approach", "saltwind-approach", "dirt",
          ((-4840, 0, 0), (-3610, 0, 0), (-2180, 310, 0), (-580, 526, 0),
           (960, 100, 0), (2440, -485, 0), (3810, -244, 0), (4840, -244, 0)), (
        Branch("windbreak", "Windbreak Cairns", 2, (-2650, 2100, 120), (1190, 1100),
               "Estuary marks are carved on the inland faces. The same pattern points into Tidebreak when followed from the coast."),
        Branch("bench", "Tidewatch Bench", 3, (-125, 2230, 96), (1290, 1060),
               "A pilot marked the next high water at the first bell. The cliff bench gives crews a line of sight to the harbor.", 4),
        Branch("slip", "Old Slipway", 5, (2710, -2360, -45), (1480, 1000),
               "The keel grooves run seaward. The slip was abandoned when the storm moved the channel east."),
        Branch("watch", "Headland Shelter", 1, (-3340, -1910, 44), (1100, 940),
               "A service lamp remains filled. Fisherfolk keep a shelter on this side of the cliffs for sudden squalls.", 2),
    )),
    Coast("Driftmarket", "Driftmarket", "driftmarket", "brick",
          ((-4840, 0, 0), (-3550, 0, 0), (-2100, -340, 0), (-680, -370, 0),
           (900, 125, 0), (2450, 600, 0), (3800, 520, 0), (4840, 520, 0)), (
        Branch("wharf", "Ferry Wharf", 2, (-2160, -2410, -48), (1600, 1120),
               "A ferry tally lists crossings during the dark days. The next keeper signed the last line from Wreckwater."),
        Branch("storehouse", "Salt Storehouse", 3, (-560, 1760, 74), (1570, 1050),
               "These sacks were weighed for the citadel's relief stores. The warehouse lane still connects both markets.", 4),
        Branch("square", "Netmakers' Square", 4, (1430, -2010, 0), (1690, 1260),
               "The oldest net pattern uses a broken ring to mark the weeks of dangerous tides."),
        Branch("lantern", "Lantern Court", 6, (3650, 2370, 95), (1170, 1050),
               "The court's lamps face the sea. Visiting crews can signal the mist bridge from the east rail.", 5),
    )),
    Coast("TideglassMarsh", "Tideglass Marsh", "tideglass-marsh", "wood",
          ((-4820, 0, 0), (-3500, 0, 0), (-2100, 680, 0), (-620, 710, 0),
           (930, -610, 0), (2640, -695, 0), (3850, 250, 0), (4820, 250, 0)), (
        Branch("sluice", "Old Sluice", 2, (-1940, 2590, -46), (1150, 1050),
               "Someone cut a second notch below the flood setting. The inner pools can drain without opening the harbor."),
        Branch("hide", "Heron Hide", 3, (-330, 2350, 54), (1080, 990),
               "The lookout has a view of both high paths. Tidekeepers watched for birds to mark the turn.", 4),
        Branch("reed", "Reed Tally", 4, (670, -2390, -54), (1370, 1060),
               "Rows of Reed Tally posts mark the old path. A second row continues beneath the present water level."),
        Branch("survey", "Survey Scaffold", 6, (2810, 2250, 118), (1310, 1120),
               "A scaffold survey shows that the wreck was already half buried when the channels shifted.", 5),
    )),
    Coast("WreckwaterCove", "Wreckwater Cove", "wreckwater-cove", "dirt",
          ((-4830, 0, 0), (-3500, 0, 0), (-2100, -500, 0), (-540, -850, 0),
           (910, -510, 0), (2480, 450, 0), (3840, 575, 0), (4830, 575, 0)), (
        Branch("deck", "Broken Main Deck", 2, (-1850, 1920, 145), (1910, 1060),
               "The exposed timbers carry a maker's seal matching the lantern on the observatory relay.", 3),
        Branch("hold", "Salvage Hold", 3, (-480, -2780, -62), (1320, 1050),
               "Most of the cargo is spoiled. A copper case holds a tide schedule and a message meant for the citadel."),
        Branch("mast", "Mast Ridge", 5, (2580, 2490, 132), (1490, 1170),
               "The remains of the mast are visible from the ridge, along with the channel the ship missed."),
        Branch("winch", "Rescue Winch", 4, (1740, -2380, 38), (1460, 1090),
               "The rescue crew kept a spare line here. The winch lane joins the coast road beyond the sharp rocks.", 5),
    )),
    Coast("BreakwaterCitadel", "Breakwater Citadel", "breakwater-citadel", "brick",
          ((-4840, 0, 0), (-3540, 0, 0), (-2110, 420, 0), (-710, 400, 0),
           (890, -250, 0), (2400, -750, 0), (3840, -750, 0), (4520, -750, 0)), (
        Branch("armory", "Flood Barracks", 2, (-2380, 2180, 65), (1550, 1170),
               "The garrison kept blankets beside their arms. Whoever held the gate expected survivors, not an invasion."),
        Branch("flood", "Floodwheel Walk", 3, (-350, 2360, 135), (1540, 1050),
               "The wheel drove two locks from a single shaft. The old sluice tally explains why the smaller channel stayed dry.", 4),
        Branch("court", "Relief Court", 4, (1130, -2340, 84), (1640, 1140),
               "Shelter rolls list families arriving from both shores. Each took a lantern into the upper keep."),
        Branch("signal", "Beacon Observatory", 6, (3710, 1740, 84), (1740, 1330),
               "The final log compares two distant signals. Both arrived on the same rising tide. The keeper kept the reference marks so another party could check them.", 5),
    )),
)


def vec(values):
    return unreal.Vector(*values)


def stone(name="Brick_02"):
    return material(name)


def timber():
    return asset(f"{DOCKS}/Materials/instances/MI_WoodPlanks")


def surface(key):
    return {"dirt": lambda: asset(f"{DOCKS}/Materials/Masters/MI_Dirt_01"),
            "wood": timber, "brick": stone}[key]()


def link(label, first, second, width, finish, *, rail_collision=True):
    start, end = vec(first), vec(second)
    delta = end - start
    distance = delta.length()
    direction = delta * (1.0 / distance)
    rotation = unreal.MathLibrary.find_look_at_rotation(start, end)
    up = unreal.MathLibrary.get_up_vector(rotation)
    center = (start + end) * 0.5 - up * 25
    result = box(label, (center.x, center.y, center.z), (distance + 178, width, 50), finish)
    result.set_actor_rotation(rotation, True)
    if width < 520:
        trim = timber()
        across = unreal.MathLibrary.get_right_vector(rotation)
        for sign in (-1, 1):
            at = center + up * 58 + across * sign * (width / 2 - 5)
            rail = box(f"{label} Guard {sign}", (at.x, at.y, at.z),
                       (max(120, distance - 570), 25, 75), trim, collision=rail_collision)
            rail.set_actor_rotation(rotation, True)
            for division in range(1, 5):
                post = start + direction * (distance * division / 5) + across * sign * (width / 2 - 5)
                box(f"{label} Bollard {sign}/{division}", (post.x, post.y, post.z + 44),
                    (34, 34, 106), trim, collision=False)
    return result


def ramp_with_landings(label, first, second, width, finish):
    """Join raised decks without extending a slope above its upper deck."""
    start, end = vec(first), vec(second)
    length = (end - start).length()
    rotation = unreal.MathLibrary.find_look_at_rotation(start, end)
    center = (start + end) * 0.5 - unreal.MathLibrary.get_up_vector(rotation) * 25
    span = box(label, (center.x, center.y, center.z), (length, width, 50), finish)
    span.set_actor_rotation(rotation, True)
    heading = unreal.Rotator(yaw=rotation.yaw)
    forward = unreal.MathLibrary.get_forward_vector(heading)
    for name, threshold, direction in (("Lower", start, -1), ("Upper", end, 1)):
        center = threshold + forward * (direction * 44) - unreal.Vector(0, 0, 25)
        landing = box(f"{label} {name} Landing", (center.x, center.y, center.z), (104, width, 50), finish)
        landing.set_actor_rotation(heading, True)
    return span


def deck(label, at, size, finish, *, guard=True):
    x, y, z = at
    box(f"{label} Floor", (x, y, z - 68), (size[0], size[1], 136), finish)
    if guard:
        box(f"{label} Sea Guard", (x, y + (size[1] / 2 - 16) * (1 if y > 0 else -1), z + 45),
            (size[0] * .45, 30, 90), stone())


def basin(area):
    dirt, wood = surface("dirt"), timber()
    x0 = -550
    water = place(unreal.StaticMeshActor, f"{area.name} Open Water", unreal.Vector(x0, 0, -121), unreal.Rotator())
    component = water.static_mesh_component
    component.set_static_mesh(asset("/Engine/BasicShapes/Plane"))
    component.set_material(0, asset(f"{DOCKS}/Materials/instances/MI_Water"))
    component.set_collision_profile_name("NoCollision")
    component.set_editor_property("cast_shadow", False)
    water.set_actor_scale3d(unreal.Vector(290, 330, 1))
    for i, (x, y, h) in enumerate(((-5480, -1170, 510), (-4320, -2860, 490), (-3280, 3290, 720),
                                    (-1800, -3820, 470), (580, 3380, 550), (2070, -3550, 610),
                                    (2860, 3450, 770), (4850, -2610, 510), (5510, 1980, 590)), 1):
        cliff = f"{DOCKS}/Static_Meshes/Rock_Kit/SM_RockCliff_0{1+i%4}"
        prop(f"{area.name} Shore Rock {i}", cliff, (x, y, -420), (1180 + i*21, 980, h), 90*(i%4))
    for i, (x, y, z) in enumerate(area.spine):
        finish = surface(area.terrain)
        deck(f"{area.name} Reach {i}", (x, y, z), (1030, 860), finish, guard=False)
        if i:
            link(f"{area.name} Coast Walk {i}", area.spine[i-1], (x, y, z),
                 505 if area.terrain == "wood" else 770, finish)
        if 0 < i < len(area.spine)-1:
            prop(f"{area.name} Route Lantern {i}", f"{DOCKS}/Static_Meshes/Props/Lanterns/SM_Lantern",
                 (x, y + 355, z + 93), (44, 40, 77))
            box(f"{area.name} Lantern Mast {i}", (x, y + 356, z + 44), (26, 26, 104), wood, collision=False)
    return dirt


def fixture(area, branch, number):
    x, y, z = branch.at
    if area.key in ("Driftmarket", "BreakwaterCitadel"):
        wood = timber()
        finish = stone() if area.key == "BreakwaterCitadel" else wood
        # Open-roof structures keep the party legible from the field camera.
        box(f"{branch.name} Back Wall", (x+branch.size[0]*.24, y+291, z+166),
            (branch.size[0]*.40, 58, 338), finish)
        for n in (-1, 1):
            box(f"{branch.name} Post {n}", (x+n*280, y+58, z+168), (52, 52, 336), wood)
        prop(f"{branch.name} Timber Roof", f"{TOWN}/Meshes/Town_Kit/SM_Roof-Main-5m-A1",
             (x+branch.size[0]*.24, y+276, z+313), (branch.size[0]*.43, 410, 141))
        for i in range(3):
            prop(f"{branch.name} Crate {i}", f"{TOWN}/Meshes/Props/SM_Crate_A_01",
                 (x-310+i*96, y+176, z), (83, 71, 65))
        if area.key == "Driftmarket":
            prop(f"{branch.name} Market Stall", f"{TOWN}/Meshes/Props/SM_Market_Stand_01",
                 (x+302, y+91, z), (220, 145, 213))
        else:
            prop(f"{branch.name} Mooring Gear", f"{TOWN}/Meshes/Props/SM_CartWheel_01",
                 (x+341, y+196, z), (105, 36, 105), 90)
    elif area.key == "WreckwaterCove":
        for n in (-1, 0, 1):
            box(f"{branch.name} Hull Rib {n}", (x+n*335, y+256, z+128), (48, 48, 312), timber(),
                roll=n*15, collision=False)
        prop(f"{branch.name} Wreck Planks", f"{POWELL}/SM_Pier_Tall_Destroyed_Long",
             (x+100, y+194, z), (min(branch.size[0]-112, 1020), 305, 171))
        if number == 0:
            prop(f"{branch.name} Beached Skiff", f"{POWELL}/SM_Boat_NN_17a",
                 (x-275, y-300, z), (435, 180, 132))
    else:
        for index in (-1, 0, 1):
            prop(f"{branch.name} Shore Boulders {index}",
                 f"{DOCKS}/Static_Meshes/Rock_Kit/SM_RockCliff_0{2 + index}",
                 (x+index*285, y+271, z-109), (310, 248, 274+24*index))
        prop(f"{branch.name} Boat or Platform", f"{POWELL}/SM_BoatLift_01a" if area.key == "TideglassMarsh"
             else f"{POWELL}/SM_Boat_NN_14d", (x+240, y-249, z), (370, 147, 129), 90)
        for i, dx in enumerate((-354, 360)):
            prop(f"{branch.name} Shore Grass {i}", f"{POWELL}/SM_Grass_Dry_Tall_01a",
                 (x+dx, y-159, z), (124, 95, 124))
    box(f"{branch.name} Reading Plinth", (x-33, y+57, z + 45), (109, 49, 91), stone())
    lettering(f"{branch.name} Name", branch.name, (x-34, y+24, z+153), 270, 23)
    light(f"{branch.name} Ledger Light", (x-31, y-24, z+277), 14, 269)
    discovery(f"{branch.name} Discovery", f"tidebreak.{area.slug}.{branch.key}",
              (x-31, y-62, z), branch.name, area.name, branch.text)
    return (x - 31, y - 62, z)


def exits(area, index):
    if index == 0:
        yield (area.spine[0], 1, "EstuaryWatch", "Estuary Watch", ESTUARY, "estuary-watch")
    else:
        previous = COAST[index - 1]
        yield (area.spine[0], 1, previous.key, previous.name, previous.package, previous.slug)
    if index + 1 < len(COAST):
        following = COAST[index + 1]
        yield (area.spine[-1], -1, following.key, following.name, following.package, following.slug)


def entry(area, data):
    point, inward, key, name, package, slug = data
    x, y, z = point
    stem = f"{area.name} {name} Gate"
    for side in (-1, 1):
        box(f"{stem} Buttress {side}", (x, y+side*211, z+128), (136, 120, 275), stone())
        box(f"{stem} Cap {side}", (x, y+side*211, z+265), (148, 139, 48), stone())
    box(f"{stem} Arch", (x, y, z+301), (84, 448, 51), timber())
    box(f"{stem} Threshold", (x, y, z-3), (140, 369, 8), stone())
    lettering(f"{stem} Sign", name, (x+inward*77, y, z+322), 0 if inward > 0 else 180, 25)
    # A return crossing stays on the authored, guarded deck past the actual sill.
    deck(f"{stem} Outer Apron", (x-inward*226, y, z), (752, 614), surface(area.terrain))
    local = f"{area.key}.From{key}"
    target = f"{key}.From{area.key}"
    stage = (x+inward*418, y, z)
    arrival = tagged_start(f"{area.name} Arrival from {name}", local, vec(stage)+CAPSULE_OFFSET,
                           0 if inward > 0 else 180)
    trigger = travel_exit(f"{stem} Link", f"{area.slug}.to-{slug}", name, package, target, vec(point))
    trigger.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(133, 184, 155))
    return arrival, point, (x - inward*203, y, z)


def route_length(world, first, second):
    ext = unreal.Vector(76, 76, 136)
    points = [
        NAV.project_navigation_point(world, vec(point)+unreal.Vector(0, 0, 48), ext)
        for point in (first, second)
    ]
    for wanted, point in zip((first, second), points, strict=True):
        if point is None or (point - vec(wanted)).length2d() > 52 or abs(point.z - wanted[2]) > 40:
            raise RuntimeError(f"Navigation missed {wanted} in {world.get_name()}: {point}")
    path = NAV.find_navigation_path(world, *points)
    if path is None or not path.is_valid() or path.is_partial():
        mid = (vec(first) + vec(second)) * .5
        nav_mid = NAV.project_navigation_point(world, mid + unreal.Vector(0, 0, 48), ext)
        points = path.get_editor_property("path_points") if path else []
        end = points[-1] if points else None
        raise RuntimeError(f"No walkable path between {first} and {second} in {world.get_name()}, midpoint {nav_mid}, partial end {end}")
    return round(path.get_path_length()/100, 2)


def author_area(index):
    area = COAST[index]
    world = world_for(area.package)
    yield from wait_for_navigation(world)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    basin(area)
    daylight(area.name)
    camera(area.name, "Coast Field", (0, 0, 72), (5750, 3630, 820), 1, 40, -43, 1335)
    named = []
    for i, branch in enumerate(area.branches):
        deck(branch.name, branch.at, branch.size, surface("wood" if area.terrain == "wood" else "brick"))
        approach = 580 if branch.key == "signal" else 445
        link(f"{branch.name} Approach", area.spine[branch.junction], branch.at, approach, surface("wood"),
             rail_collision=branch.back < 0)
        if branch.back >= 0:
            link(f"{branch.name} Return Footpath", branch.at, area.spine[branch.back], 465, surface("wood"),
                 rail_collision=False)
        named.append(fixture(area, branch, i))
    routes = [entry(area, value) for value in exits(area, index)]
    start_at = (area.spine[0][0]+658, area.spine[0][1], 0)
    start = tagged_start(f"{area.name} Default", "DefaultArrival", vec(start_at)+CAPSULE_OFFSET, 0)
    volume = place(unreal.NavMeshBoundsVolume, f"{area.name} Navigation", unreal.Vector(0, 0, 125), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(11250, 6920, 1190)):
        raise RuntimeError(f"Failed to enclose {area.name} navigation")
    yield from wait_for_navigation(world)
    tiles, projected = NAV.build_navigation_for_start(volume, start.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError(f"Could not build {area.name} navigation")
    yield from wait_for_navigation(world)
    for i, (before, after) in enumerate(zip(area.spine, area.spine[1:]), 1):
        unreal.log(f"AB_TIDEBREAK_MAIN_SEGMENT {area.key} {i} {route_length(world, before, after)} m")
    report = {"map": area.package, "tiles": tiles, "main_route_m": route_length(world, start_at, area.spine[-2]),
              "branches": {}, "gates": []}
    for branch, point in zip(area.branches, named, strict=True):
        origin = area.spine[branch.junction]
        report["branches"][branch.key] = [route_length(world, origin, point), route_length(world, point, origin)]
        if branch.back >= 0:
            report["branches"][branch.key].append(route_length(world, point, area.spine[branch.back]))
    for arrival, sill, beyond in routes:
        at = arrival.get_actor_location() - CAPSULE_OFFSET
        home = (at.x, at.y, at.z)
        report["gates"].append({"tag": str(arrival.get_editor_property("player_start_tag")),
                                "approach_m": route_length(world, home, sill),
                                "through_m": route_length(world, beyond, home)})
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Failed saving {area.name}")
    unreal.log(f"AB_TIDEBREAK_MAP_SAVED {area.package} {report}")
    return report


def commission():
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport"
    output.mkdir(parents=True, exist_ok=True)
    report_file = output / "TidebreakCommission.json"
    requested = set(filter(None, os.environ.get("AB_TIDEBREAK_AREAS", "").split(",")))
    reports = json.loads(report_file.read_text(encoding="utf-8")) if requested and report_file.exists() else {}
    for index, area in enumerate(COAST):
        if requested and area.key not in requested:
            continue
        reports[area.key] = yield from author_area(index)
        report_file.write_text(json.dumps(reports, indent=2)+"\n", encoding="utf-8")
    unreal.log("AB_TIDEBREAK_COMMISSION_OK")


if __name__ == "__main__":
    operation = commission()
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
