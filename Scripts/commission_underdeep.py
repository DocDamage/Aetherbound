"""Build the five Underdeep maps, their side chambers, and the relay connection."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_far_side_observatory import DISCOVERY_ID as RELAY_CHART_ID, OBSERVATORY, RELAY_CHART
from commission_far_side_route import Passage, clearance_guard, gateway, inclined_walk, nav_point, path
from commission_ironreach_industry import GAME_MODE, STATION_MESH, asset, box, camera, discovery, lettering, material, mesh, prop
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, wait_for_navigation, world_for


UNDERDEEP = "/Game/Aetherbound/World/Underdeep"
DUSTGATE = "/Game/Aetherbound/World/Ashara/DustgatePass/L_DustgatePass"
CAMP = "/Game/Cave_Camp"
CRYSTAL = "/Game/Fantasy_Crystal_Cave"
RUINS = "/Game/AncientRuins/Meshes"
ROCKS = "/Game/RocksSet/Asset/Mesh"


@dataclass(frozen=True)
class Room:
    key: str
    name: str
    x: int
    side: int
    width: int
    depth: int
    landmark: str
    note: str
    second_mouth: int = 0


@dataclass(frozen=True)
class Area:
    key: str
    name: str
    half_width: int
    style: str
    rooms: tuple
    entry_height: int = 0
    exit_height: int = 0

    @property
    def folder(self):
        return self.name.replace(" ", "")

    @property
    def package(self):
        return f"{UNDERDEEP}/{self.folder}/L_{self.folder}"


AREAS = (
    Area("relay-descent", "Relay Descent", 389, "relay", (
        Room("counterweight-log", "Counterweight Workshop", -680, 1, 936, 781, "machine",
             "The brass winch was built to lower survey gear, not riders. The loose counterweight was chained to its bed when the lower signal began to answer on its own."),
        Room("chime-register", "Chime Overlook", 490, -1, 1060, 840, "echo",
             "Two hammered notes and one long ring each came back a heartbeat early. The surveyors marked the echo at this rail before following the sound to the camp."),
        Room("survey-stake", "Surveyors' Niche", 1730, 1, 910, 710, "ledger",
             "The first deep survey placed Lantern Camp past this cut. The parallel notches on their stake show the dry route toward the aquifer."),
    ), entry_height=216),
    Area("lantern-camp", "Lantern Camp", 419, "camp", (
        Room("bunk-roll", "Resting Bay", -1540, 1, 1200, 850, "tent",
             "Six bunks, six names, and one unclaimed lantern. The final entry asks the night watch to leave it burning for anyone coming back from the aquifer."),
        Room("cookfire-plan", "Cookfire Hollow", -120, -1, 1130, 810, "cookfire",
             "The cook drew the underground route on a flour sack. Water filled the low channels; the north bank remained open when the lamps went out."),
        Room("signal-board", "Watchman's Traverse", 1255, 1, 1670, 746, "signals",
             "The watch tied red cloth to both approaches so a tired party could take this short traverse back to the main road. The longest signal always came from farther below.", 1710),
    )),
    Area("crystal-aquifer", "Crystal Aquifer", 347, "aquifer", (
        Room("water-measure", "Lower Sounding Deck", -1460, -1, 1070, 853, "water",
             "The sounding line should have gone slack here. Instead, the needle rose three marks without the pool moving. Someone wrote the reading on the depth board."),
        Room("refracted-bearing", "Prism Gallery", 50, 1, 1370, 960, "crystal",
             "Water carries the sound, but the crystal returns the bearing. A thin refraction in this gallery points toward the mining lamps at Veinward."),
        Room("dry-pump-record", "Sluice Chamber", 1560, -1, 1040, 800, "machine",
             "The crew left both sluices open in case the water rose again. They marked the dry ledge and packed the remaining spare valves for Veinward."),
    )),
    Area("veinward", "Veinward", 436, "veinward", (
        Room("ore-roll", "Ore Sorting Yard", -1490, 1, 1130, 795, "ore",
             "Veinward's carts carried half their usual weight this week. Bright ore was sealed apart after a batch made the lamps ring beside each other."),
        Room("stove-order", "Toolmakers' Hearth", -60, -1, 1210, 849, "forge",
             "The last job was to recut the Deepway lockplate. The toolmakers sent it ahead and kept a brass rubbing here to check the fit."),
        Room("assay-reading", "Assay Walk", 1450, 1, 1500, 774, "ledger",
             "The assayer kept face marks from the older cutting. Read east to west, the grooves match the bearing at Meridian and the return signal farther inland.", 1850),
    )),
    Area("deepway-gate", "Deepway Gate", 405, "deepway", (
        Room("air-register", "Ventilation Well", -1470, 1, 995, 855, "echo",
             "The wind here changes before dawn. Beyond the Deepway gate it carries heat and sand. The guards kept their cool water jars in this recess."),
        Room("old-toll-roll", "Closed Toll Hall", -230, -1, 1170, 853, "toll",
             "The final clerk waived the toll for travelers headed to Dustgate. The route climbs at the far end of the hall and emerges through Ashara's first cut."),
        Room("dustgate-marks", "Sunshaft Landing", 890, 1, 1020, 760, "sunshaft",
             "The sunlight reaches this landing once a day. The gate keeper wrote that the three short lead marks on the lintel still point toward Dustgate after the rockslide."),
    ), exit_height=144),
)


OBSERVATORY_GATE = Passage("Far-Side Underdeep Gate", (1888, -1041, 144), (1888, -671, 144), 90,
                           "far-side-observatory.to-relay-descent", AREAS[0].package, "Relay Descent",
                           "RelayDescent.FromFarSideObservatory", "FarSideObservatory.FromRelayDescent")


def links(index):
    region = AREAS[index]
    previous = AREAS[index - 1] if index else None
    following = AREAS[index + 1] if index + 1 < len(AREAS) else None
    name = region.folder
    west_key, west_title, west_folder, west_asset = ((previous.key, previous.name, previous.folder, previous.package)
                                                    if previous else ("far-side-observatory", "Far-Side Observatory",
                                                                      "FarSideObservatory", OBSERVATORY))
    east_key, east_title, east_folder, east_asset = ((following.key, following.name, following.folder, following.package)
                                                    if following else ("dustgate-pass", "Dustgate Pass", "DustgatePass", DUSTGATE))
    return (
        Passage(f"{region.name} West Gate", (-2500, 0, region.entry_height), (-2130, 0, region.entry_height), 0,
                f"{region.key}.to-{west_key}", west_asset, west_title, f"{west_folder}.From{name}", f"{name}.From{west_folder}"),
        Passage(f"{region.name} East Gate", (2490, 0, region.exit_height), (2120, 0, region.exit_height), 180,
                f"{region.key}.to-{east_key}", east_asset, east_title, f"{east_folder}.From{name}", f"{name}.From{east_folder}"),
    )


def clue_id(region, room):
    return f"underdeep.{region.key}.{room.key}"


def room_points(region, room):
    edge = region.half_width
    middle = room.side * (edge + 335 + room.depth / 2)
    return ((room.x, room.side * (edge - 85), 0), (room.x, middle - room.side * 248, 0),
            (room.x, middle, 0))


def floor(label, at, dimensions, surface, thickness=65):
    x, y, z = at
    box(label, (x, y, z - thickness / 2), (*dimensions, thickness), surface)


def glow(label, at, rgb, intensity=22, radius=720):
    actor = place(unreal.PointLight, label, unreal.Vector(*at), unreal.Rotator())
    component = actor.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("attenuation_radius", float(radius))
    component.set_editor_property("intensity", float(intensity))
    component.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    component.set_editor_property("specular_scale", .24)
    component.set_editor_property("cast_shadows", False)


def shot_light(region):
    shades = {"relay": (164, 181, 234), "camp": (234, 173, 117), "aquifer": (116, 169, 225),
              "veinward": (211, 154, 108), "deepway": (220, 183, 141)}
    rgb = shades[region.style]
    source = place(unreal.DirectionalLight, f"{region.name} Soft Cavern Light", unreal.Vector(0, 0, 940),
                   unreal.Rotator(pitch=-53, yaw=-32))
    component = source.get_editor_property("light_component")
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity", 1.85)
    component.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    background = place(unreal.ExponentialHeightFog, f"{region.name} Lower Haze", unreal.Vector(0, 0, -540),
                       unreal.Rotator())
    fog = background.get_editor_property("component")
    fog.set_editor_property("fog_density", .012 if region.style != "aquifer" else .021)
    fog.set_editor_property("start_distance", 890.0)
    fog.set_editor_property("fog_max_opacity", .32)
    clock = place(unreal.ABEnvironmentController, f"{region.name} Shared Clock", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    clock.set_editor_property("use_custom_profile", True)
    clock.set_editor_property("profile", profile)


def understone(region):
    if region.style == "camp":
        return asset(f"{CAMP}/Materials/MI_rock_02")
    if region.style == "aquifer":
        return asset(f"{CRYSTAL}/Material/MI_stone")
    return material("Concreate_Floor_02")


def rail_strip(label, x1, x2, y, z):
    if x2 - x1 >= 35:
        clearance_guard(label, ((x1 + x2) / 2, y, z), (x2 - x1, 22), 106)


def landscape(region):
    surface = understone(region)
    edge = region.half_width
    width = edge * 2
    if region.entry_height:
        floor("Relay Upper Passage", (-2260, 0, region.entry_height), (1190, width), surface)
        inclined_walk("Relay Lowering Ramp", (-1672, 0, region.entry_height), (-985, 0, 0), width - 34)
        floor("Relay Lower Passage", (931, 0, 0), (3838, width), surface)
        sections = ((-2830, -1680, region.entry_height), (-980, 2824, 0))
    elif region.exit_height:
        floor("Deepway Lower Artery", (-723, 0, 0), (4260, width), surface)
        inclined_walk("Deepway Daylight Ramp", (1398, 0, 0), (2015, 0, region.exit_height), width - 32)
        floor("Deepway Upper Gallery", (2422, 0, region.exit_height), (832, width), surface)
        sections = ((-2830, 1401, 0), (2016, 2824, region.exit_height))
    else:
        floor(f"{region.name} Underdeep Crossway", (0, 0, 0), (5690, width), surface)
        sections = ((-2830, 2824, 0),)
    for side in (-1, 1):
        joins = sorted(x for room in region.rooms if room.side == side for x in (room.x, room.second_mouth) if x)
        for segment, (start, end, z) in enumerate(sections, 1):
            cursor = start
            for x in (at for at in joins if start < at < end):
                rail_strip(f"{region.name} Guard {side}/{segment}/{x}", cursor, max(cursor, x - 176), side * (edge - 11), z)
                cursor = min(end, x + 176)
            rail_strip(f"{region.name} Guard {side}/{segment} Last", cursor, end, side * (edge - 11), z)
    for index, (x, z) in enumerate(((-2807, region.entry_height), (2811, region.exit_height)), 1):
        clearance_guard(f"{region.name} End Guard {index}", (x, 0, z), (28, width - 12), 108)
    for index, (x, z) in enumerate(((-2140, region.entry_height), (-1005, 0), (200, 0), (1720, 0),
                                    (2555, region.exit_height)), 1):
        if region.exit_height and x == 1720:
            continue
        prop(f"{region.name} Crossway Lamp {index}", f"{STATION_MESH}/interior_Set/SM_Standing_Light_01",
             (x, -edge + 92, z), (45, 46, 134))
        glow(f"{region.name} Crossway Light {index}", (x, -edge + 109, z + 238), (250, 164, 82), 12, 645)
    for index, x in enumerate((-2130, -1060, 0, 1050, 2100), 1):
        prop(f"{region.name} Backwall Rock {index}", f"{ROCKS}/SM_Rock_0{1+index%5}",
             (x, 1840 + (index % 2) * 180, -680), (1350, 905, 1840 + (index % 3) * 121), 90 * (index % 4))
        prop(f"{region.name} Near Ledge Rock {index}", f"{CAMP}/Meshes/Rocks/SM_rock_0{1+index%4}",
             (x + 231, -1960, -659), (1380, 756, 830), 90 * (index % 4))
    box(f"{region.name} Deep Ground", (0, 0, -732), (7950, 4810, 111), material("Cliff_02_A"), collision=False)
    if region.style == "aquifer":
        water, component = mesh("Aquifer Water Table", "/Engine/BasicShapes/Plane", (0, 0, -242), unreal.Rotator(), False)
        water.set_actor_scale3d(unreal.Vector(75, 39, 1))
        component.set_material(0, asset(f"{CRYSTAL}/Material/MI_water"))


def dorm_assets(label, x, y, side):
    for index, offset in enumerate((-260, -23, 216), 1):
        prop(f"{label} Camp Canopy {index}", f"{CAMP}/Meshes/Props_02/SM_tent_0{index}",
             (x + offset, y + side * 112, 0), (197, 176, 155), 180 if side > 0 else 0)
        prop(f"{label} Bedroll {index}", f"{CAMP}/Meshes/SM_bed", (x + offset, y + side * 61, 0), (113, 72, 26))


def feature(region, room):
    label = room.name
    _, _, center = room_points(region, room)
    x, y, _ = center
    s = room.side
    brass, steel, wood = material("Bronze_01"), material("Metal_03"), material("Wooden_01")
    if room.landmark == "tent":
        dorm_assets(label, x, y + 120 * s, s)
    elif room.landmark in ("machine", "forge"):
        for index, dx in enumerate((-258, 240), 1):
            box(f"{label} Machine Bed {index}", (x + dx, y + 145 * s, 22), (199, 157, 46), steel)
            prop(f"{label} Flywheel {index}", f"{STATION_MESH}/interior_Set/SM_Gear_Machine_0{index}",
                 (x + dx, y + 145 * s, 44), (180, 112, 204), 90)
            if room.landmark == "forge":
                glow(f"{label} Stove Glow {index}", (x + dx - 9, y + 79 * s, 131), (255, 119, 46), 20, 383)
    elif room.landmark in ("water", "crystal", "ore"):
        for index, (dx, dy) in enumerate(((-284, 151), (-157, 241), (203, 207), (300, 168)), 1):
            prop(f"{label} Crystal {index}", f"{CRYSTAL}/Meshes/Crystals/SM_crystal_0{index}",
                 (x + dx, y + dy * s, 0), (111, 93, 131 + index * 30), 90 * (index % 4))
        glow(f"{label} Mineral Shine", (x, y + 85 * s, 210), (102, 157, 246), 30, 668)
    elif room.landmark == "cookfire":
        for index, (dx, dy) in enumerate(((-87, 173), (51, 178), (-20, 246)), 1):
            prop(f"{label} Hearth Ring {index}", f"{CAMP}/Meshes/Small_rocks/SM_rock_0{1+index%2}",
                 (x + dx, y + dy * s, 0), (94, 86, 44))
        prop(f"{label} Logs", f"{CAMP}/Meshes/Props_02/SM_small_wood", (x, y + 194 * s, 2), (78, 72, 34))
        glow(f"{label} Warm Hearth", (x, y + 196 * s, 80), (255, 133, 60), 22, 460)
    elif room.landmark in ("signals", "echo", "sunshaft"):
        for index, dx in enumerate((-252, 230), 1):
            prop(f"{label} Resonator {index}", f"{STATION_MESH}/Modular/SM_Large_Gear_0{index}_A",
                 (x + dx, y + s * 158, 0), (193, 95, 184), 90)
            glow(f"{label} Lamp {index}", (x + dx, y + s * 98, 228), (255, 195, 109), 18, 451)
    else:
        for index, dx in enumerate((-258, 246), 1):
            prop(f"{label} Ledger Locker {index}", f"{CAMP}/Meshes/Props_02/SM_crate_group_0{index}",
                 (x + dx, y + s * 144, 0), (160, 103, 111))
    # The clue remains in reach from the open side of the counter.
    prop(f"{label} Note Stand", f"{CAMP}/Meshes/Props_02/SM_table_01", (x, y + s * 141, 0), (140, 78, 89))
    box(f"{label} Note Stand Collision", (x, y + s * 141, 41), (117, 67, 83), wood, visible=False)
    prop(f"{label} Field Note", f"{STATION_MESH}/interior_Set/SM_Papers_Folded_01",
         (x, y + s * 119, 89), (58, 55, 5), 180 if s < 0 else 0)
    box(f"{label} Plate", (x, y + s * 181, 151), (min(301, 15 * len(room.name)), 14, 37), brass, collision=False)
    lettering(f"{label} Inscription", room.name, (x, y + s * 171, 153), -90 if s > 0 else 90, 18)
    discovery(f"{label} Discovery", clue_id(region, room), center, room.name, region.name, room.note)


def side_room(region, room):
    surface = understone(region)
    edge, s = region.half_width, room.side
    _, _, center = room_points(region, room)
    x, middle, _ = center
    near = edge + 335
    room_width = room.width
    floor(f"{room.name} Floor", center, (room_width, room.depth), surface)
    for index, mouth in enumerate((x, room.second_mouth) if room.second_mouth else (x,), 1):
        floor(f"{room.name} Access Span {index}", (mouth, s * (edge + 173), 0), (359, 364),
              material("Metal_03") if region.style == "aquifer" else surface)
        for sign in (-1, 1):
            clearance_guard(f"{room.name} Span Rail {index}/{sign}", (mouth + sign * 166, s * (edge + 170), 0),
                            (18, 348), 100)
        # The native frame gives the mouth masonry shoulders while the flat deck stays aligned to Recast.
        prop(f"{room.name} Arch {index}", f"{RUINS}/SM_Small_Arch_01", (mouth, s * (edge + 56), 0), (361, 73, 265))
    for sign in (-1, 1):
        clearance_guard(f"{room.name} Side Guard {sign}", (x + sign * (room_width/2 - 16), middle, 0),
                        (24, room.depth - 9), 107)
    clearance_guard(f"{room.name} Back Guard", (x, s * (near + room.depth - 18), 0), (room_width, 26), 106)
    front = s * (near + 12)
    cursor = x - room_width / 2
    for index, mouth in enumerate(sorted((x, room.second_mouth) if room.second_mouth else (x,)), 1):
        rail_strip(f"{room.name} Front Rail {index}", cursor, mouth - 179, front, 0)
        cursor = mouth + 179
    rail_strip(f"{room.name} Front Last Rail", cursor, x + room_width / 2, front, 0)
    for index, dx in enumerate((-room_width * .36, room_width * .34), 1):
        prop(f"{room.name} Rock Rib {index}", f"{CAMP}/Meshes/Rocks/SM_stalactic_0{1+index}",
             (x + dx, s * (near + room.depth + 84), -490), (275, 248, 994), 90 * index)
    glow(f"{room.name} Warm Lantern", (x - 141, middle - s * 105, 291), (255, 198, 130), 21, 620)
    feature(region, room)


def paths(world, volume, default, gates, records):
    yield from wait_for_navigation(world)
    tiles, projected = unreal.WBLevelTools.build_navigation_for_start(volume, default.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError(f"Recast missed {world.get_name()} initial arrival")
    yield
    result = {"nav_tiles": tiles, "gates": {}, "off_route": {}}
    for site, _, _ in gates:
        threshold = nav_point(world, site.sill)
        landing = nav_point(world, site.arrival)
        forward = unreal.MathLibrary.get_forward_vector(unreal.Rotator(yaw=site.yaw))
        outside = unreal.Vector(*site.sill) - forward * 174
        exterior = nav_point(world, (outside.x, outside.y, outside.z))
        direct = path(world, landing, threshold)
        through = path(world, landing, exterior)
        if not 340 <= direct <= 405 or not 515 <= through <= 580:
            raise RuntimeError(f"{site.label} requires a direct approach. Measured {direct} cm and {through} cm.")
        result["gates"][site.exit_id] = {
            "arrival": site.local_tag, "destination_arrival": site.target_tag, "inward_cm": direct, "through_cm": through,
        }
    if len(gates) > 1:
        west = nav_point(world, gates[0][0].arrival)
        east = nav_point(world, gates[-1][0].arrival)
        result["gate_to_gate_cm"] = [path(world, west, east), path(world, east, west)]
    for label, mouth, landing, target in records:
        a, b, c = (nav_point(world, point) for point in (mouth, landing, target))
        result["off_route"][label] = {"main_to_mouth_cm": path(world, a, b), "mouth_to_clue_cm": path(world, b, c),
                                     "clue_to_main_cm": path(world, c, a), "clue_floor": target}
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save the verified {world.get_name()}")
    unreal.log(f"AB_UNDERDEEP_MAP_SAVED {world.get_name()} {result}")
    return result


def commission_area(index, region):
    world = world_for(region.package)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    landscape(region)
    shot_light(region)
    camera(region.name, "Crossway", (0, 0, 137), (2870, 440, 560), 1, 82, -43, 1230)
    for index_room, room in enumerate(region.rooms, 1):
        side_room(region, room)
        _, _, point = room_points(region, room)
        camera(region.name, room.name, (point[0], point[1] - room.side * 197, 131),
               (max(478, room.width / 2), room.depth / 2 + 225, 494), 2 + index_room,
               80 if room.side > 0 else 101, -42, 1125)
    default = tagged_start(f"{region.name} Default Arrival", "DefaultArrival",
                           unreal.Vector(-2015, -106, region.entry_height) + CAPSULE_OFFSET, 0)
    gates = [gateway(site, region.name) for site in links(index)]
    volume = place(unreal.NavMeshBoundsVolume, f"{region.name} Recast", unreal.Vector(0, 0, 110), unreal.Rotator())
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(5900, 4050, 1020)):
        raise RuntimeError(f"Could not set {region.name} Recast bounds")
    records = [(room.name, *room_points(region, room)) for room in region.rooms]
    result = yield from paths(world, volume, default, gates, records)
    result["discovery_ids"] = [clue_id(region, room) for room in region.rooms]
    return result


def commission_observatory():
    world = world_for(OBSERVATORY)
    yield from wait_for_navigation(world)
    current = ACTORS.get_all_level_actors()
    volume, = [actor for actor in current if actor.get_actor_label() == "Far-Side Route Navigation"]
    default, = [actor for actor in current if isinstance(actor, unreal.PlayerStart)
                and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
    inclined_walk("Far-Side Survey Platform Ramp", (1888, -63, 0), (1888, -362, 144), 292)
    floor("Far-Side Survey Platform", (1888, -833, 144), (315, 947), material("Concreate_Floor_02"))
    for side in (-1, 1):
        x = 1888 + side * 146
        clearance_guard(f"Far-Side Survey Platform Rail {side}", (x, -832, 144), (21, 934))
        for j, y in enumerate((-540, -934, -1194), 1):
            prop(f"Far-Side Survey Platform Brace {side}/{j}", f"{STATION_MESH}/Modular/SM_Metal_Beam_01_A",
                 (x, y, -655), (52, 59, 757))
    clearance_guard("Far-Side Survey Platform End Guard", (1888, -1294, 144), (303, 24))
    camera("Far-Side Observatory", "Survey Platform", (1888, -784, 236), (267, 494, 420), 8, 72, -41, 1090)
    add = gateway(OBSERVATORY_GATE, "Far-Side Observatory", required=RELAY_CHART_ID)
    add[1].set_editor_property("locked_message", unreal.Text("The relay chart records the bearing for the lower passage."))
    volume.set_actor_location(unreal.Vector(252, -300, 135), False, True)
    if not unreal.WBLevelTools.configure_navigation_volume(volume, unreal.Vector(4620, 2290, 1150)):
        raise RuntimeError("Could not extend the Observatory Recast bounds")
    return (yield from paths(world, volume, default, [add],
                             (("Relay chart to new landing", RELAY_CHART, (1888, -55, 0), OBSERVATORY_GATE.arrival),)))


def bootstrap():
    for region in AREAS:
        if not ASSETS.does_asset_exist(region.package) and not LEVELS.new_level(region.package, False):
            raise RuntimeError(f"Could not bootstrap {region.package}")
        unreal.log(f"AB_UNDERDEEP_BOOTSTRAP_OK {region.package}")


def commission():
    bootstrap()
    flags = unreal.SystemLibrary.get_command_line().lower().split()
    if "-abunderdeepbootstraponly" in flags:
        return
    only = next((flag.split("=", 1)[1] for flag in flags if flag.startswith("-abunderdeeparea=")), None)
    if only and only not in {region.key for region in AREAS} | {"observatory"}:
        raise RuntimeError(f"Unknown Underdeep commissioning area {only}")
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "UnderdeepCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    report = json.loads(output.read_text(encoding="utf-8")) if output.is_file() else {}
    for index, region in enumerate(AREAS):
        if not only or only == region.key:
            report[region.key] = yield from commission_area(index, region)
            output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not only or only == "observatory":
        report["far-side-observatory"] = yield from commission_observatory()
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_UNDERDEEP_COMMISSION_OK {list(report)}")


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
