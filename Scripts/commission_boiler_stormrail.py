"""Commission Boiler Tunnels or Stormrail Station after opening that map in Unreal Editor."""

from dataclasses import dataclass
from functools import cache
import json
import math
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import ASSETS, CAPSULE_OFFSET, LEVELS, WORLDS, place, tagged_start, travel_exit

IRONREACH = "/Game/Aetherbound/World/Ironreach"
BOILER = f"{IRONREACH}/BoilerTunnels/L_BoilerTunnels"
STORMRAIL = f"{IRONREACH}/Stormrail/L_StormrailStation"
FOUNDRY = f"{IRONREACH}/Foundry/L_IronreachFoundry"
MERIDIAN = f"{IRONREACH}/Meridian/L_MeridianObservatory"
BRASSPORT = f"{IRONREACH}/Brassport/L_BrassportLanding"
STATION = "/Game/Steampunk_Zepline_Station"
MESH = f"{STATION}/Meshes"
MATERIAL = f"{STATION}/Materials/Materials_instances"
CAFE = "/Game/Steampunk_Cafe"
SEWER = "/Game/Modular_Sewer_Kit"
PRESSURE_ID = "ironreach.boiler-tunnels.pressure-restored"
VALVE = (420, 510, 0)
BOILER_START = (-1370, 0, 0)
NORTH_WEST = (-785, 375, 0)
NORTH_EAST = (1180, 368, 0)
SOUTH_EAST = (1190, -358, 0)
SOUTH_WEST = (-765, -390, 0)
STATION_START = (-1200, 0, 0)
TICKET_HALL = (-340, 0, 0)
PLATFORM = (1190, 0, 0)
RAMP_BOTTOM = (1500, 0, 0)
RAMP_MID = (1836, 0, 76.8)
RAMP_TOP = (2130, 0, 144)
CLEARANCE = 255
ARRIVAL_DISTANCE = 140
STEP_RUN = 48
STEP_RISE = 18
STAIR_LANDING = 180
TRIGGER_DEPTH = 76
LOCAL_LIGHT_GAIN = .28
NAV = unreal.WBLevelTools


@dataclass(frozen=True)
class Door:
    name: str
    threshold: tuple[float, float, float]
    facing: tuple[int, int]
    exit_id: str
    map_path: str
    destination: str
    local_tag: str
    remote_tag: str
    locked: str = ""

    def at(self, distance=0, lateral=0, height=0):
        x, y, z = self.threshold
        dx, dy = self.facing
        return x+dx*distance-dy*lateral, y+dy*distance+dx*lateral, z+height

    @property
    def yaw(self):
        return math.degrees(math.atan2(self.facing[1], self.facing[0]))

    @property
    def arrival(self):
        return self.at(ARRIVAL_DISTANCE)


FOUNDRY_DOOR = Door("Foundry Stair", (-2210, 0, 144), (1, 0), "boiler-tunnels.to-foundry", FOUNDRY,
                    "Ironreach Foundry", "BoilerTunnels.FromFoundry", "IronreachFoundry.FromBoilerTunnels")
STORMRAIL_DOOR = Door("Station Hatch", (2350, 0, 0), (-1, 0), "boiler-tunnels.to-stormrail", STORMRAIL,
                      "Stormrail Station", "BoilerTunnels.FromStormrail", "StormrailStation.FromBoilerTunnels")
BRASSPORT_DOOR = Door("Brassport Bypass", (-800, -1100, 0), (0, 1), "boiler-tunnels.to-brassport", BRASSPORT,
                      "Brassport Landing", "BoilerTunnels.FromBrassport", "Brassport.FromBoilerTunnels",
                      "Restore boiler pressure at the regulator to open the Brassport bypass.")
BOILER_DOOR = Door("Boiler Stair", (-1900, 0, 108), (1, 0), "stormrail.to-boiler-tunnels", BOILER,
                   "Boiler Tunnels", "StormrailStation.FromBoilerTunnels", "BoilerTunnels.FromStormrail")
TRAIN_DOOR = Door("Meridian Boarding", (2300, 0, 144), (-1, 0), "stormrail.to-meridian", MERIDIAN,
                  "Meridian Observatory", "StormrailStation.FromMeridian", "MeridianObservatory.FromStormrail",
                  "Meridian service needs boiler pressure. Restore it in the Boiler Tunnels.")


@cache
def asset(path):
    result = ASSETS.load_asset(path)
    if not result:
        raise RuntimeError(f"Missing Ironreach construction asset {path}")
    return result


@cache
def material(name):
    return asset(f"{MATERIAL}/MI_{name}")


def mesh_actor(name, mesh, at, rotation, finish=None, *, collision=False, hidden=False, nav=None):
    actor = place(unreal.StaticMeshActor, f"Ironreach {name}", unreal.Vector(*at), rotation)
    component = actor.static_mesh_component
    component.set_static_mesh(asset(mesh))
    if finish:
        component.set_material(0, finish)
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    NAV.set_component_navigation(component, collision if nav is None else nav)
    actor.set_actor_hidden_in_game(hidden)
    return actor


def block(name, at, size, finish, *, pitch=0, yaw=0, roll=0, collision=True, hidden=False, nav=None,
          shape="Cube"):
    actor = mesh_actor(name, f"/Engine/BasicShapes/{shape}", at, unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll),
                       finish, collision=collision, hidden=hidden, nav=nav)
    actor.set_actor_scale3d(unreal.Vector(*size)/100)
    return actor


def fit(name, path, at, size, *, yaw=0, uniform=False, finish=None):
    actor = mesh_actor(name, path, at, unreal.Rotator(yaw=yaw), finish)
    component = actor.static_mesh_component
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    factors = [target/max(2*source, 1) for target, source in zip(size, (extent.x, extent.y, extent.z))]
    if uniform:
        factors = [min(factors)]*3
    elif yaw % 180 == 90:
        factors[0], factors[1] = factors[1], factors[0]
    elif yaw % 180 != 0:
        raise ValueError("Use uniform scaling for diagonal static props")
    actor.set_actor_scale3d(unreal.Vector(*factors))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*at) - center + unreal.Vector(0, 0, extent.z),
                             False, True)
    return actor


def slab(name, left, right, near, far, z, finish, *, collision=True):
    return block(name, ((left+right)/2, (near+far)/2, z-35), (right-left, far-near, 70), finish, collision=collision)


def portal_box(door, name, run, span, height, finish, **options):
    size = (run[1]-run[0], span[1]-span[0], height[1]-height[0])
    return block(f"{door.name} {name}", door.at(sum(run)/2, sum(span)/2, sum(height)/2), size, finish,
                 yaw=door.yaw, **options)


def plaque(name, lettering, at, yaw, width, size=24):
    direction = unreal.MathLibrary.get_forward_vector(unreal.Rotator(yaw=yaw))
    block(f"{name} Plate", at, (12, width, size*1.9), material("Metal_03"), yaw=yaw, collision=False)
    face = unreal.Vector(*at)+direction*9+unreal.Vector(0, 0, size*.46)
    actor = place(unreal.TextRenderActor, f"Ironreach {name}", face, unreal.Rotator(yaw=yaw))
    text = actor.get_editor_property("text_render")
    text.set_text(unreal.Text(lettering))
    text.set_world_size(size)
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_text_render_color(unreal.Color(r=240, g=223, b=182, a=255))


def light(name, at, strength, radius, rgb=(255, 176, 100)):
    actor = place(unreal.PointLight, f"Ironreach {name}", unreal.Vector(*at), unreal.Rotator())
    component = actor.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity", float(strength*LOCAL_LIGHT_GAIN))
    component.set_editor_property("attenuation_radius", float(radius))
    component.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    component.set_editor_property("cast_shadows", False)


def camera_zone(key, center, extent, yaw, *, distance=1120, pitch=-44, priority=2):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCameraZone")
    camera = place(kind, f"Ironreach {key} Camera", unreal.Vector(*center), unreal.Rotator())
    camera.set_editor_property("zone_id", f"ironreach.{key.casefold().replace(' ', '-')}")
    camera.set_editor_property("priority", priority)
    camera.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
    settings = camera.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(yaw=yaw, pitch=pitch))
    settings.set_editor_property("distance", float(distance))
    settings.set_editor_property("focus_height", 42.0)
    settings.set_editor_property("fov", 45.0)
    settings.set_editor_property("check_collision", False)
    camera.set_editor_property("local_settings", settings)


def doorway(door, *, vestibule=False):
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    stone = material("Brick_01")
    for direction in (-1, 1):
        span = tuple(sorted((direction*169, direction*211)))
        portal_box(door, f"Steel Door Jamb {direction:+}", (-52, 38), span, (0, CLEARANCE), steel)
        portal_box(door, f"Door Trim {direction:+}", (32, 42), span, (41, CLEARANCE), bronze, collision=False)
        portal_box(door, f"Throat Wall {direction:+}", (-121, 15), tuple(sorted((direction*200, direction*277))),
                   (-30, 316), stone)
        fixture_at = door.at(80, direction*228, 161)
        fit(f"{door.name} Lamp {direction:+}", f"{MESH}/interior_Set/SM_Wall_Light_01", fixture_at,
            (45, 47, 67), uniform=True)
        light(f"{door.name} Amber Spill {direction:+}", door.at(137, direction*211, 233),
              23 if vestibule else 48, 462)
    lintel = portal_box(door, "Structural Lintel", (-58, 42), (-236, 236), (CLEARANCE, CLEARANCE+52), steel,
                        nav=False)
    lintel.set_editor_property("tags", [f"IronreachDoorLintel.{door.name}"])
    portal_box(door, "Door Backstop", (-147, -124), (-244, 244), (-28, 300), steel)
    # The two leaves dress the backstop. The entrance aperture and its trigger remain unobstructed.
    wood = material("Wooden_01")
    for direction in (-1, 1):
        span = tuple(sorted((direction*3, direction*159)))
        portal_box(door, f"Door Leaf {direction:+}", (-123, -112), span, (4, 237), wood, collision=False)
        portal_box(door, f"Leaf Strap {direction:+}", (-113, -104), span, (125, 142), bronze, collision=False)
    label = "Meridian Observatory" if vestibule else door.destination
    plaque(f"{door.name} Destination", label, door.at(48, height=287), door.yaw, 342 if vestibule else 302,
           size=24 if vestibule else 25)


def tread_point(door, index):
    return door.at(STAIR_LANDING+(index+.5)*STEP_RUN, height=-(index+1)*STEP_RISE)


def stepped_entry(door, count):
    floor = material("Stair_Concreate_01")
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    portal_box(door, "Raised Landing", (-154, STAIR_LANDING), (-241, 241), (-245, 0), floor)
    for index in range(count):
        start = STAIR_LANDING+index*STEP_RUN
        top = -(index+1)*STEP_RISE
        tread = portal_box(door, f"Blocking Tread {index+1}", (start, start+STEP_RUN), (-225, 225), (-245, top), floor)
        tread.set_editor_property("tags", [f"IronreachTread.{door.name}.{index+1}"])
        portal_box(door, f"Tread Grip {index+1}", (start+STEP_RUN-8, start+STEP_RUN-2), (-216, 216),
                   (top+.5, top+2), bronze, collision=False)
    length = count*STEP_RUN
    angle = -math.degrees(math.atan2(count*STEP_RISE, length))
    for direction in (-1, 1):
        span = tuple(sorted((direction*214, direction*244)))
        portal_box(door, f"Landing Rail {direction:+}", (32, STAIR_LANDING), span, (-65, 105), steel)
        rail = door.at(STAIR_LANDING+length/2, direction*228, 43-count*STEP_RISE/2)
        block(f"{door.name} Sloping Guard {direction:+}", rail, (math.hypot(length,count*STEP_RISE)+14,29,112),
              steel, pitch=angle, yaw=door.yaw)
        block(f"{door.name} Stair Handrail {direction:+}", (rail[0], rail[1], rail[2]+61),
              (math.hypot(length,count*STEP_RISE)+18,34,15), bronze, pitch=angle, yaw=door.yaw, collision=False)
    doorway(door)
    camera_zone(door.name, door.at(260, height=91), (435, 315, 390), 160, distance=925, pitch=-45, priority=11)
    return door.at(STAIR_LANDING+length)[0]


def fence_run(name, start, finish, cross, z, *, along_x=True, finish_material=None, panel_width=235):
    steel = finish_material or material("Metal_03")
    shift = (finish-start)/2
    center = (start+shift, cross, z+58) if along_x else (cross, start+shift, z+58)
    dims = (finish-start, 24, 116) if along_x else (24, finish-start, 116)
    proxy = block(f"{name} Collision", center, dims, steel, hidden=True)
    proxy.set_editor_property("tags", ["IronreachSafetyRail"])
    count = max(1, math.ceil((finish-start)/panel_width))
    width = (finish-start)/count
    for index in range(count):
        coordinate = start+(index+.5)*width
        pos = (coordinate, cross, z) if along_x else (cross, coordinate, z)
        size = (width, 31, 115) if along_x else (31, width, 115)
        fit(f"{name} Panel {index+1}", f"{MESH}/Modular/SM_Exterior_Fence_01_A", pos, size,
            yaw=0 if along_x else 90)


def pressure_chamber():
    plate = material("Metal_03")
    brass = material("Bronze_01")
    floor = material("Concreate_Floor_02")
    brick = material("Brick_01")
    entry = stepped_entry(FOUNDRY_DOOR, 8)
    for name, left, right, near, far, top, finish in (
        ("Foundry Stair Walk", entry, -625, -650, 650, 0, floor),
        ("North Safety Gallery", -625, 1030, 158, 650, 0, floor),
        ("South Safety Gallery", -625, 1030, -650, -158, 0, floor),
        ("Stormrail Transfer Walk", 1030, 2525, -650, 650, 0, floor),
        ("Pressure Trough", -625, 1030, -158, 158, -220, brick),
        ("Brassport Bypass Landing", -1085, -518, -1245, -650, 0, floor),
    ):
        slab(name, left, right, near, far, top, finish)
    slab("Maintenance Ground", -3970, 4050, -1990, 1810, -335, brick, collision=False)
    for left, right, y, height, name in ((entry, 2540, 663, 431, "Boiler Back Wall"),
                                        (entry, -1098, -664, 107, "West South Rim"),
                                        (-504, 2540, -664, 107, "East South Rim")):
        block(name, ((right+left)/2, y, height/2-20), (right-left, 46, height), brick)
    block("Stormrail Exit Back Wall", (2513, 0, 186), (48, 1300, 372), brick)
    for side in (-1, 1):
        block(f"Bypass Wall {side:+}", (-800+side*281, -944, 77), (36, 590, 172), brick)
    block("Bypass Back Wall", (-800, -1253, 163), (601, 40, 326), brick)
    doorway(STORMRAIL_DOOR)
    doorway(BRASSPORT_DOOR)

    for side in (-1, 1):
        fence_run(f"Pressure Pit Side {side:+}", -633, 1043, side*158, 0)
    for end in (-625, 1030):
        fence_run(f"Pressure Pit End {end}", -158, 158, end, 0, along_x=False)
    for index, (x, name) in enumerate(((-410, "West compressor"), (236, "Central pump"), (840, "East compressor")), 1):
        block(f"{name} Foundation", (x, 0, -198), (302, 276, 44), plate)
        fit(name, f"{MESH}/interior_Set/SM_Gear_Machine_0{1+index%2}", (x, 0, -175), (269, 247, 324))
        light(f"{name} Hot Work", (x, 15, -8), 72, 388, (255, 118, 53))
    for index, (x, y, z) in enumerate(((-98, 0, -162), (535, 0, -156), (-340, 774, 106), (295, 774, 175),
                                      (1020, 774, 117), (1650, 775, 211)), 1):
        fit(f"Boiler Feeder Pipe {index}", f"{SEWER}/Meshes/Pipes/SM_pipe_03", (x, y, z), (405, 198, 218),
            uniform=True)
    for index, x in enumerate((-1370, -700, 62, 826, 1630, 2240), 1):
        block(f"Boiler Wall Rib {index}", (x, 622, 185), (58, 63, 370), plate)
        fit(f"Service Wall Sconce {index}", f"{MESH}/interior_Set/SM_Wall_Light_01", (x, 608, 197), (58, 52, 87))
        light(f"Boiler Walk Fill {index}", (x, 432, 286), 96, 949, (213, 221, 236) if index%2 == 0 else (255, 175, 99))
    for index, x in enumerate((-1350, -385, 487, 1470, 2170), 1):
        light(f"South Passage Fill {index}", (x, -422, 284), 72, 860, (184, 202, 219))
    light("Bypass Inspector Lamp", (-825, -839, 264), 63, 626)
    plaque("Boiler Warning", "Pressurized machinery", (-320, 188, 112), 90, 339, size=22)
    plaque("Valve Wayfinding", "Pressure regulator", (410, 610, 265), -90, 347, size=25)
    plaque("Stormrail Wayfinding", "Stormrail Station →", (1430, 602, 213), -90, 361, size=23)
    plaque("Bypass Wayfinding", "Brassport bypass", (-1108, -680, 156), 90, 291, size=22)

    block("Valve Pedestal", (420, 624, 62), (277, 100, 125), plate)
    fit("Pressure Control Cabinet", f"{MESH}/interior_Set/SM_Gear_Machine_01", (420, 627, 3), (242, 104, 217))
    wheel = fit("Pressure Valve Wheel", f"{MESH}/Modular/SM_Large_Bridge_Gear_01_A", (417, 566, 87),
                (116, 29, 115), yaw=90, finish=brass)
    wheel.set_editor_property("tags", ["IronreachPressureValve"])
    light("Pressure Gauge Light", (419, 525, 230), 126, 520)
    pressure_discovery()
    camera_zone("Boiler Walk", (35, 0, 65), (2600, 830, 590), 69, distance=1140)
    camera_zone("Pressure Valve", (439, 420, 95), (371, 230, 375), 86, distance=820, pitch=-39, priority=8)
    camera_zone("Brassport Bypass", (-800, -791, 96), (333, 521, 380), -89, distance=865, priority=10)


def pressure_discovery():
    kind = unreal.load_class(None, "/Script/Aetherbound.ABDiscoveryMarker")
    marker = place(kind, "Ironreach Pressure Regulator Discovery", unreal.Vector(*VALVE)+CAPSULE_OFFSET, unreal.Rotator())
    marker.set_editor_property("discovery_id", PRESSURE_ID)
    marker.set_editor_property("interaction_label", unreal.Text("Restore boiler pressure"))
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text("Boiler pressure restored"))
    entry.set_editor_property("location", unreal.Text("Boiler Tunnels"))
    entry.set_editor_property("details", unreal.Text("Two short strokes of the valve, then a full turn. The regulator holds "
                                                     "steady, the Brassport bypass is open, and Stormrail can release the "
                                                     "Meridian service brake."))
    marker.set_editor_property("entry", entry)


def ramp_deck():
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    floor = material("Stair_Concreate_01")
    start_x, stop_x, high = RAMP_BOTTOM[0], RAMP_TOP[0], RAMP_TOP[2]
    width, depth = 386, 48
    angle = math.atan2(high, stop_x-start_x)
    pitch = math.degrees(angle)
    length = math.hypot(high, stop_x-start_x)
    middle = (start_x+stop_x)/2
    ramp = block("Meridian Boarding Gangway Ramp", (middle+math.sin(angle)*depth/2, 0,
                  high/2-math.cos(angle)*depth/2), (length, width, depth), floor, pitch=pitch)
    ramp.set_editor_property("tags", ["IronreachStormrailRamp"])
    for side in (-1, 1):
        guard = block(f"Gangway Protected Edge {side:+}", (middle, side*186, high/2+49),
                      (length+12, 24, 119), steel, pitch=pitch, hidden=True)
        guard.set_editor_property("tags", ["IronreachSafetyRail", "IronreachStormrailGangwayGuard"])
        block(f"Gangway Bronze Handrail {side:+}", (middle, side*186, high/2+108),
              (length+15, 21, 15), bronze, pitch=pitch, collision=False)
        for index in range(6):
            x = start_x+35+index*112
            top = high*(x-start_x)/(stop_x-start_x)
            block(f"Gangway Guard Stanchion {side:+}.{index+1}", (x, side*185, top+52),
                  (19, 22, 111), steel, collision=False)
    for index in range(9):
        x = start_x + (index+.4)*(stop_x-start_x)/9
        top = high*(x-start_x)/(stop_x-start_x)
        block(f"Gangway Grip {index+1}", (x, 0, top+1.6), (7, 338, 2.8), bronze, pitch=pitch, collision=False)
    slab("Meridian Boarding Head Landing", stop_x-7, 2475, -196, 196, high, floor)
    for side in (-1, 1):
        fence_run(f"Meridian Vestibule Edge {side:+}", stop_x, 2270, side*189, high)


def railcar():
    steel = material("Metal_03")
    brass = material("Bronze_01")
    wood = material("Wooden_01")
    for side in (-1, 1):
        block(f"Stormrail Running Rail {side:+}", (3350, side*104, -90), (3320, 15, 19), steel, collision=False)
    for index in range(16):
        block(f"Track Sleeper {index+1}", (1790+index*198, 0, -110), (47, 310, 25), wood, collision=False)
    # The body is joined to the boarding sill; the wheelsets and drawbar stay below the landing.
    block("Meridian Car Underframe", (3158, 0, 75), (1518, 364, 95), steel, collision=False)
    for number, x in enumerate((2640, 3430, 3655), 1):
        block(f"Bogie Transom {number}", (x, 0, -5), (127, 285, 54), steel, collision=False)
        for side in (-1, 1):
            block(f"Train Wheel {number}.{side:+}", (x, side*105, -28), (108, 108, 25), steel,
                  roll=90, collision=False, shape="Cylinder")
            block(f"Train Wheel Hub {number}.{side:+}", (x, side*124, -28), (42, 42, 23), brass,
                  roll=90, collision=False, shape="Cylinder")
    block("Train Vestibule Coupler", (2410, 0, 7), (199, 77, 68), brass, collision=False)
    block("Meridian Train Floor", (3158, 0, 124), (1521, 374, 40), steel, collision=False)
    for side in (-1, 1):
        y = side*182
        block(f"Train {side:+} Lower Siding", (3156, y, 223), (1526, 40, 160), steel, collision=False)
        block(f"Train {side:+} Upper Siding", (3156, y, 439), (1526, 40, 66), steel, collision=False)
        for band in (240, 295):
            block(f"Train {side:+} Bronze Belt {band}", (3156, y+side*21, band), (1510, 7, 13), brass, collision=False)
        for index, x in enumerate((2555, 2812, 3068, 3325, 3582, 3829), 1):
            block(f"Train Side Mullion {side:+}.{index}", (x, y, 352), (56, 39, 145), steel, collision=False)
        for index, x in enumerate((2690, 2951, 3210, 3471, 3720), 1):
            fit(f"Stormrail Car Window {side:+}.{index}", f"{MESH}/interior_Set/SM_Window_01", (x, y, 299),
                (175, 36, 111), yaw=0)
    block("Train Central Roof", (3154, 0, 479), (1544, 241, 37), steel, collision=False)
    for side in (-1, 1):
        block(f"Train Roof Eave {side:+}", (3154, side*139, 467), (1550, 116, 38), steel,
              roll=-12*side, collision=False)
    block("Train Far End", (3926, 0, 307), (42, 371, 330), steel, collision=False)
    doorway(TRAIN_DOOR, vestibule=True)
    fit("Meridian Service Bell", f"{MESH}/interior_Set/SM_Wall_Light_01", (2378, -239, 277), (53, 53, 83),
        uniform=True)
    light("Meridian Boarding Lamp", (2244, -105, 324), 38, 421)


def station():
    brick = material("Brick_01")
    floor = material("Concreate_Floor_02")
    steel = material("Metal_03")
    bronze = material("Bronze_01")
    entry = stepped_entry(BOILER_DOOR, 6)
    slab("Stormrail Ticket Hall", entry, 655, -698, 698, 0, floor)
    slab("Stormrail Passenger Platform", 655, RAMP_BOTTOM[0]+9, -610, 610, 0, floor)
    slab("Stormrail Cliff Footing", -3120, 5510, -3250, 3100, -392, material("Cliff_02_A"), collision=False)
    slab("Stormrail Track Bed", 1510, 5090, -362, 358, -118, material("Cliff_01_A"), collision=False)
    ramp_deck()
    railcar()

    block("Ticket Hall Back Wall", (-426, 687, 210), (1962, 58, 420), brick)
    for index, x in enumerate((-1110, -468, 200, 630), 1):
        fit(f"Ticket Hall Metal Pier {index}", f"{MESH}/Modular/SM_Metal_Beam_01_A", (x, 654, 0), (91, 69, 419))
        light(f"Ticket Hall Pendant {index}", (x, 417, 321), 37, 615)
    fit("Ticket Desk", f"{CAFE}/Meshes/Modular/SM_Cafe_Bar_Table_02_A", (-177, 519, 0), (530, 132, 112))
    block("Ticket Desk Collision", (-177, 520, 47), (502, 107, 94), steel, hidden=True)
    fit("Ticket Register", f"{CAFE}/Meshes/Props/SM_Cash_Register_01_A", (-343, 515, 112), (77, 67, 50))
    fit("Printed Route Book", f"{CAFE}/Meshes/Props/SM_Book_Opened_01_A", (-95, 510, 112), (64, 46, 12))
    fit("Ticket Desk Board", f"{MESH}/interior_Set/SM_Ticket_Board_01", (-188, 648, 157), (465, 34, 173))
    fit("Stormrail Round Clock", f"{MESH}/interior_Set/SM_Large_Clock_01", (463, 658, 174), (189, 44, 180))
    plaque("Ticket Counter Name", "Stormrail ticket hall", (-173, 641, 371), -90, 393, size=28)
    for index, (x, y, yaw) in enumerate(((-1040, 510, 0), (-731, 522, 0), (432, -498, 0), (872, -494, 0)), 1):
        fit(f"Passenger Bench {index}", f"{MESH}/Props/SM_Station_Bench_02_A", (x, y, 0), (215, 72, 95), yaw=yaw)
        block(f"Passenger Bench Collision {index}", (x, y, 29), (202, 56, 57), steel, hidden=True)
    fit("Departure Timetable", f"{MESH}/Props/SM_Small_Ticket_Tower_01_A", (1073, 455, 0), (138, 128, 225))
    plaque("Platform Name", "Meridian service →", (1165, 575, 238), -90, 342, size=26)
    fit("Platform Cargo", f"{MESH}/interior_Set/SM_Cart_01", (655, 476, 0), (193, 138, 126))
    for side in (-1, 1):
        fence_run(f"Station Platform Rail {side:+}", 657, 1496, side*597, 0)
        span = sorted((side*196, side*601))
        fence_run(f"Gangway Approach Guard {side:+}", *span, 1483, 0, along_x=False)
    fence_run("Ticket Hall Cliff Guard", entry+20, 657, -689, 0)
    for side in (-1, 1):
        block(f"Station End Rail {side:+}", (entry+4, side*463, 49), (33, 433, 99), steel)
    for index, (x, y, height) in enumerate(((-2300, -1280, 285), (-830, -1230, 302), (380, -1160, 282),
                                           (1770, -1100, 241), (3480, -983, 191), (1480, 1220, 580),
                                           (4200, 1110, 492), (5250, 950, 510)), 1):
        fit(f"Stormrail Cliff Shelf {index}", f"{MESH}/Nature/SM_Cliff_0{1+index%3}_A", (x, y, -370),
            (1340, 1090, height), yaw=90*(index%4), uniform=True)
    for x in (755, 1430):
        for side in (-1, 1):
            block(f"Platform Footing {x}.{side:+}", (x, side*471, -204), (142, 120, 343), brick, collision=False)
    light("Platform Amber Lamp", (1410, 262, 274), 45, 637)
    camera_zone("Stormrail Ticket Hall", (-189, 0, 88), (1500, 745, 487), 67, distance=1130)
    camera_zone("Stormrail Boarding", (1790, 0, 120), (755, 483, 430), 28, distance=1140, pitch=-40, priority=8)


def world_settings(world, indoor):
    settings = world.get_world_settings()
    settings.set_editor_property("default_game_mode", asset("/Game/Aetherbound/Local/BP_ElderboomGameMode").generated_class())
    at = unreal.Vector(0, 0, 760)
    kind = unreal.load_class(None, "/Script/Aetherbound.ABEnvironmentController")
    weather = place(kind, "Ironreach Regional Environment", at, unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", indoor)
    profile.set_editor_property("seed", 421 if indoor else 799)
    profile.set_editor_property("clear_fog", .006 if indoor else .016)
    profile.set_editor_property("rain_chance", .14)
    profile.set_editor_property("day_tint", unreal.LinearColor(.92, .95, 1))
    weather.set_editor_property("use_custom_profile", True)
    weather.set_editor_property("profile", profile)
    if indoor:
        return
    sun = place(unreal.DirectionalLight, "Ironreach Stormrail Sun", at, unreal.Rotator(pitch=-33, yaw=-77))
    key = sun.get_editor_property("light_component")
    key.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    key.set_editor_property("intensity", 3.2)
    key.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Ironreach Stormrail Sky Fill", at, unreal.Rotator())
    fill = sky.get_editor_property("light_component")
    fill.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fill.set_editor_property("real_time_capture", True)
    fill.set_editor_property("intensity", 1.0)
    place(unreal.SkyAtmosphere, "Ironreach Stormrail Atmosphere", unreal.Vector(), unreal.Rotator())
    fog = place(unreal.ExponentialHeightFog, "Ironreach Stormrail Haze", unreal.Vector(0, 0, -200), unreal.Rotator())
    fog_component = fog.get_editor_property("component")
    fog_component.set_editor_property("fog_density", .009)
    fog_component.set_editor_property("start_distance", 1300.0)
    weather.set_editor_property("sun", sun)
    weather.set_editor_property("skylight", sky)


def physical_nav(world, coordinate):
    at = unreal.Vector(*coordinate)
    collision = unreal.SystemLibrary.line_trace_single(world, at+unreal.Vector(0, 0, 70), at-unreal.Vector(0, 0, 30),
        unreal.TraceTypeQuery.ECC_VISIBILITY, False, [], unreal.DrawDebugTrace.NONE, True)
    if not collision or abs(collision.to_tuple()[5].z-at.z) > 8:
        raise RuntimeError(f"No solid floor at {coordinate}: {collision}")
    location = NAV.project_navigation_point(world, at, unreal.Vector(62, 62, 85))
    if location is None or (location-at).length2d() > 47:
        raise RuntimeError(f"Missing Recast coverage at {coordinate}")
    return location


def walk_measure(world, points):
    nav = [physical_nav(world, at) for at in points]
    lengths = []
    for origin, goal in zip(nav, nav[1:]):
        route = NAV.find_navigation_path(world, origin, goal)
        if not route or not route.is_valid() or route.is_partial():
            raise RuntimeError(f"Ironreach route is disconnected between {origin} and {goal}")
        lengths.append(round(route.get_path_length(), 1))
    return lengths


def compile_level(world, is_boiler):
    if is_boiler:
        pressure_chamber()
        doors = (FOUNDRY_DOOR, STORMRAIL_DOOR, BRASSPORT_DOOR)
        start_at, center, extent = BOILER_START, (130, -230, 170), (5260, 2330, 1340)
        itinerary = (FOUNDRY_DOOR.arrival, BOILER_START, NORTH_WEST, VALVE, NORTH_EAST, STORMRAIL_DOOR.arrival,
                     SOUTH_EAST, SOUTH_WEST, BRASSPORT_DOOR.arrival)
        stair, count = FOUNDRY_DOOR, 8
    else:
        station()
        doors = (BOILER_DOOR, TRAIN_DOOR)
        start_at, center, extent = STATION_START, (180, 0, 240), (5280, 1620, 1320)
        itinerary = (BOILER_DOOR.arrival, STATION_START, TICKET_HALL, PLATFORM, RAMP_BOTTOM, RAMP_MID,
                     RAMP_TOP, TRAIN_DOOR.arrival)
        stair, count = BOILER_DOOR, 6
    world_settings(world, is_boiler)
    initial = tagged_start("PlayerStart", "DefaultArrival", unreal.Vector(*start_at)+CAPSULE_OFFSET, 0)
    volume = place(unreal.NavMeshBoundsVolume, "Ironreach District Navigation", unreal.Vector(*center), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(*extent)):
        raise RuntimeError("Could not define Ironreach navigation bounds")
    yield
    tiles, projected = NAV.build_navigation_for_start(volume, initial.get_actor_location())
    if not tiles or not projected:
        raise RuntimeError("Ironreach navigation did not cover the district start")
    legs = walk_measure(world, itinerary)
    stair_distances = walk_measure(world, [stair.arrival, *(tread_point(stair, index) for index in range(count))])
    connections = []
    for door in doors:
        link = travel_exit(f"Ironreach {door.name} Threshold", door.exit_id, door.destination, door.map_path,
                           door.remote_tag, unreal.Vector(*door.threshold))
        link.set_actor_rotation(unreal.Rotator(yaw=door.yaw), True)
        link.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(TRIGGER_DEPTH, 164, 115))
        if door.locked:
            link.set_editor_property("required_discovery", PRESSURE_ID)
            link.set_editor_property("locked_message", unreal.Text(door.locked))
        tagged_start(f"Ironreach {door.name} Return", door.local_tag, unreal.Vector(*door.arrival)+CAPSULE_OFFSET, door.yaw)
        distance, = walk_measure(world, (door.arrival, door.threshold))
        connections.append({"exit": door.exit_id, "return_tag": door.local_tag, "threshold": door.threshold,
                            "arrival": door.arrival, "heading": door.yaw, "requires_pressure": bool(door.locked),
                            "return_walk_cm": distance})
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {world.get_name()}")
    return {"map": world.get_name(), "nav_tiles": tiles, "walk_legs_cm": legs, "step_legs_cm": stair_distances,
            "connections": connections}


def main():
    world = WORLDS.get_editor_world()
    path = world.get_path_name().split(".", 1)[0] if world else ""
    if path not in (BOILER, STORMRAIL):
        raise RuntimeError("Open L_BoilerTunnels or L_StormrailStation as the editor startup map")
    operation = compile_level(world, path == BOILER)

    def tick(_):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration as finished:
            output = Path(unreal.Paths.project_saved_dir())/"FabImport"
            output.mkdir(parents=True, exist_ok=True)
            (output/f"{world.get_name()}Commission.json").write_text(json.dumps(finished.value, indent=2)+"\n", encoding="utf-8")
            unreal.log(f"AB_BOILER_STORMRAIL_COMMISSION_OK {finished.value}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)


if __name__ == "__main__":
    main()
