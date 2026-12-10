"""Install the Brassport boarding gangway on Zeppelin Station's upper gallery."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_zeppelin_station import LANDMARKS, STATION, camera, floor_point, sign
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, NAV_EXTENT, place, tagged_start,
    travel_exit, validate_route, wait_for_navigation, world_for,
)


BRASSPORT = "/Game/Aetherbound/World/Ironreach/Brassport/L_BrassportLanding"
OUTBOUND_ID = "zeppelin.to-brassport"
INBOUND_ID = "brassport.to-zeppelin-station"
STATION_ARRIVAL = "ZeppelinStation.FromIronreach"
BRASSPORT_ARRIVAL = "Brassport.FromEldervale"
BERTH = (1190, 3605, 1130)
ARRIVAL = (810, 3605, 1130)
GANGWAY_END = (1350, 3605, 1130)
GATE_TAG = "AB.Zeppelin.IronreachGate"
HATCH_TAG = "AB.Zeppelin.PassengerHatch"
KIT = "/Game/Steampunk_Zepline_Station"
MATERIALS = f"{KIT}/Materials/Materials_instances"


def asset(path):
    loaded = ASSETS.load_asset(path)
    if not loaded:
        raise RuntimeError(f"Missing station boarding asset {path}")
    return loaded


def mesh(label, path, center, yaw, collision):
    actor = place(unreal.StaticMeshActor, f"Zeppelin Brassport {label}", unreal.Vector(*center),
                  unreal.Rotator(yaw=yaw))
    component = actor.static_mesh_component
    component.set_static_mesh(asset(path))
    component.set_collision_profile_name("BlockAll" if collision else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, collision)
    return actor, component


def block(label, position, size, material, collision=True):
    actor, component = mesh(label, "/Engine/BasicShapes/Cube", position, 0, collision)
    actor.set_actor_scale3d(unreal.Vector(*size) / 100)
    component.set_material(0, material)
    return actor


def detail(label, suffix, position, size, yaw=0):
    actor, component = mesh(label, f"{KIT}/Meshes/{suffix}", position, yaw, False)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    _, extent, _ = unreal.SystemLibrary.get_component_bounds(component)
    if yaw % 180 == 90:
        actor.set_actor_scale3d(unreal.Vector(size[1] / (2 * extent.y), size[0] / (2 * extent.x),
                                             size[2] / (2 * extent.z)))
    else:
        actor.set_actor_scale3d(unreal.Vector(size[0] / (2 * extent.x), size[1] / (2 * extent.y),
                                             size[2] / (2 * extent.z)))
    center, _, _ = unreal.SystemLibrary.get_component_bounds(component)
    actor.set_actor_location(actor.get_actor_location() + unreal.Vector(*position) - center, False, True)
    return actor, component


def boarding_gangway():
    x, y, floor = BERTH
    bronze = asset(f"{MATERIALS}/MI_Bronze_01")
    iron = asset(f"{MATERIALS}/MI_Metal_03")
    block("Gangway collision deck", (1318, y, floor - 4), (280, 231, 12), iron)
    detail("Gangway fitted deck", "Modular/SM_Exterior_Metal_Floor_01_A", (1318, y, floor + 1), (279, 229, 6))
    block("Threshold tread", (x, y, floor - 3), (60, 221, 14), bronze)
    for side, offset in (("South", -119), ("North", 119)):
        block(f"{side} pedestal", (x, y + offset, floor + 21), (75, 61, 52), iron)
        block(f"{side} jamb", (x, y + offset, floor + 139), (51, 42, 236), bronze)
        block(f"{side} bracket", (x, y + offset, floor + 225), (70, 72, 28), iron, collision=False)
        block(f"{side} gangway rail", (1329, y + offset, floor + 70), (236, 24, 128), iron)
        block(f"{side} gangway handrail", (1329, y + offset, floor + 136), (240, 30, 10), bronze)
        detail(f"{side} gate leaf", "interior_Set/SM_Main_Door_Gate_01",
               (x + 75, y + offset, floor + 100), (143, 27, 175), yaw=90)
        detail(f"{side} sconce", "interior_Set/SM_Wall_Light_01",
               (x - 35, y + offset, floor + 172), (26, 44, 58))
    header = block("Boarding lintel", (x, y, floor + 265), (65, 340, 44), bronze)
    header.set_editor_property("tags", [GATE_TAG])
    block("Destination plate", (x - 36, y, floor + 264), (12, 302, 35), iron, collision=False)
    sign("Brassport Boarding Sign", "BRASSPORT  /  BERTH 02", (x - 44, y, floor + 264), 180, 16)
    sign("Brassport Approach Sign", "Ironreach service  →", (339, 3718, floor + 157), 250, 15)

    # The original end wall remains the gangway's physical stop.
    block("Passenger hatch surround", (1450, y, floor + 123), (22, 223, 246), bronze, collision=False)
    hatch, hatch_mesh = detail("Passenger hatch", "interior_Set/SM_Door_01_A",
                               (1437, y, floor + 112), (15, 185, 224), yaw=180)
    hatch.set_editor_property("tags", [HATCH_TAG])
    hatch_mesh.set_material(0, iron)
    block("Hatch inspection plate", (1426, y, floor + 172), (8, 95, 34), bronze, collision=False)
    sign("Passenger Hatch Sign", "Boarding", (1421, y, floor + 171), 180, 12)

    light = place(unreal.PointLight, "Zeppelin Brassport Boarding Lamp", unreal.Vector(x - 113, y + 76, floor + 319),
                  unreal.Rotator())
    component = light.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity", 95.0)
    component.set_editor_property("light_color", unreal.Color(r=255, g=203, b=149, a=255))
    component.set_editor_property("attenuation_radius", 360.0)
    component.set_editor_property("specular_scale", .22)
    component.set_editor_property("volumetric_scattering_intensity", .15)
    component.set_editor_property("cast_shadows", False)
    camera("Zeppelin Brassport Boarding Camera", "zeppelin.brassport.boarding", (1000, y, floor + 150),
           (710, 237, 380), 710.0, -30, 9, 56.0, 4)


def distance(world, start, end):
    project = unreal.WBLevelTools.project_navigation_point
    first = project(world, start, NAV_EXTENT)
    last = project(world, end, NAV_EXTENT)
    if first is None or last is None or (last - end).length2d() > 35:
        raise RuntimeError(f"No Recast projection near {start} or {end}")
    path = unreal.WBLevelTools.find_navigation_path(world, first, last)
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"No complete Recast path from {start} to {end}")
    return round(path.get_path_length(), 1)


def commission():
    if not ASSETS.does_asset_exist(BRASSPORT):
        raise RuntimeError("Commission the Brassport Landing map before linking Zeppelin Station")
    world = world_for(STATION)
    yield from wait_for_navigation(world)
    actors = ACTORS.get_all_level_actors()
    existing_routes = {str(actor.get_editor_property("exit_id")): actor for actor in actors
                       if actor.get_class().get_name() == "ABTravelExit"}
    if not {"zeppelin.to-highcrest", "zeppelin.to-cabin"} <= existing_routes.keys():
        raise RuntimeError("The station is missing one of its original connections")
    initial, = [actor for actor in actors if isinstance(actor, unreal.PlayerStart)
                and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
    volume, = [actor for actor in actors if actor.get_actor_label() == "Zeppelin Station Navigation"]

    boarding_gangway()
    yield from wait_for_navigation(world)
    tile_count, projected = unreal.WBLevelTools.build_navigation_for_start(volume, initial.get_actor_location())
    if not projected or not tile_count:
        raise RuntimeError("The rebuilt station navigation did not cover its normal arrival")
    berth = floor_point(world, "Brassport gate", BERTH)
    arrival_pin = floor_point(world, "Arrival from Brassport", ARRIVAL)
    exterior = floor_point(world, "Brassport gangway", GANGWAY_END)

    arrival = tagged_start("Zeppelin Arrival from Brassport", STATION_ARRIVAL, arrival_pin + CAPSULE_OFFSET, 180)
    gate = travel_exit("Zeppelin Station Boarding to Brassport", OUTBOUND_ID, "Board for Brassport",
                       BRASSPORT, BRASSPORT_ARRIVAL, berth)
    gate.set_actor_rotation(unreal.Rotator(yaw=180), True)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(70, 106, 123))
    report = validate_route(world, initial, gate, arrival, save=False)
    approach = distance(world, arrival_pin, berth)
    through = distance(world, arrival_pin, exterior)
    if not (330 <= approach <= 460 and 490 <= through <= 650):
        raise RuntimeError(f"The boarding gate needs a clear direct walk, got {approach} cm and {through} cm")
    observation = floor_point(world, "Existing observation gallery", LANDMARKS["observation"])
    report.update(
        navigation_tiles=tile_count,
        named_gate_approach_cm=approach,
        through_gangway_cm=through,
        gallery_to_berth_cm=distance(world, observation, berth),
        berth_to_passenger_cabin_cm=distance(world, arrival_pin, existing_routes["zeppelin.to-cabin"].get_actor_location()),
        station_to_highcrest_cm=distance(world, initial.get_actor_location(),
                                         existing_routes["zeppelin.to-highcrest"].get_actor_location()),
        existing_native_lifts=sum(actor.get_class().get_name() == "ABTraversalLift" for actor in actors),
    )
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the station's tested Brassport gate")
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "ZeppelinIronreachCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_ZEPPELIN_IRONREACH_COMMISSION_OK {report}")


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
