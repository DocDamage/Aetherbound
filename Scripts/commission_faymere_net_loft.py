"""Open the net loft at Faymere's quay.

The shop and back rigging bay follow the former warehouse and sail loft at
26 Foss Street in Dartmouth. The front has a wide service opening, and a
crosswall separates the public area from the workbench and cordage stores.
https://historicengland.org.uk/listing/heritage-gateway/results/record/c39bc47e-3b72-4a06-9863-681629e456a2/MDV74948

Run AB_NET_LOFT_STAGE=shell to create the interior. Run inner with the new map
open to save Recast navigation, then run outer from L_FaymereDocks.
"""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_bellkeepers_undercroft import discovery
from commission_faymere_docks import ARRIVAL, DISTRICT, DOCKS, DOCK_MESH, GAME_MODE, asset, block, prop
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, WORLDS, place, tagged_start, travel_exit, wait_for_navigation, world_for


MAP = "/Game/Aetherbound/World/Eldervale/FaymereNetLoft/L_FaymereNetLoft"
TITLE = "Faymere Net Loft"
DOCK_ENTRY = "faymere-docks.to-net-loft"
LOFT_EXIT = "net-loft.to-faymere-docks"
DOCK_TAG = "FaymereDocks.FromNetLoft"
LOFT_TAG = "NetLoft.FromFaymereDocks"
DOCK_DOOR = (-1470, 532, 0)
DOCK_RETURN = (-1470, 352, 0)
INNER_DOOR = (140, -250, 0)
INNER_START = (140, -132, 0)
COUNTER = (33, -133, 0)
WORK_BAY = (145, 150, 0)
SECRET = (4, 151, 0)
CLUE = "faymere-net-loft.order-board"
PACKET = "faymere-net-loft.flood-record"
NAV = unreal.WBLevelTools
PROPS = f"{DOCK_MESH}/Props"


def barrier(label, material, center, size):
    actor = block(f"Net Loft {label}", material, center, size)
    component = actor.static_mesh_component
    component.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
    NAV.set_camera_occlusion_trace(component, True)


def furnished(label, path, point, size, yaw=0, *, solid=False):
    name = f"Net Loft {label}"
    prop(name, f"{PROPS}/{path}", point, size, yaw)
    if solid:
        item = next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == f"Faymere Docks {name}")
        item.static_mesh_component.set_collision_profile_name("BlockAll")
        NAV.set_component_navigation(item.static_mesh_component, True)


def light(label, point, color, intensity):
    actor = place(unreal.PointLight, f"Net Loft {label}", unreal.Vector(*point), unreal.Rotator())
    component = actor.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity", intensity)
    component.set_editor_property("attenuation_radius", 445.0)
    r, g, b = color
    component.set_editor_property("light_color", unreal.Color(r=r, g=g, b=b, a=255))
    component.set_editor_property("specular_scale", 0.34)
    component.set_editor_property("cast_shadows", False)


def threshold(label, key, name, destination, tag, point):
    gate = travel_exit(label, key, name, destination, tag, unreal.Vector(*point))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(68, 74, 105))


def shell():
    if not ASSETS.does_asset_exist(MAP) and not LEVELS.new_level(MAP, False):
        raise RuntimeError("Could not create Faymere Net Loft")
    world = world_for(MAP)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    materials = f"{DOCKS}/Materials/instances"
    oak = asset(f"{materials}/MI_WoodPlanks")
    beam = asset(f"{materials}/MI_WoodBeam")
    brick = asset(f"{materials}/MI_Individual_Bricks")
    block("Net Loft floorboards", oak, (0, 0, -36), (600, 540, 72))
    for side in (-1, 1):
        barrier(f"side wall {side}", brick, (side * 286, 0, 147), (30, 557, 294))
    barrier("rear wall", brick, (0, 259, 147), (587, 25, 294))
    barrier("front West wall", brick, (-114, -255, 147), (358, 26, 294))
    barrier("front East wall", brick, (250, -255, 147), (80, 26, 294))
    barrier("door lintel", beam, (140, -255, 264), (141, 32, 52))
    block("Net Loft threshold", beam, (140, -259, -5), (138, 40, 12))
    barrier("rigging bay partition", beam, (-119, 40, 145), (325, 18, 290))
    barrier("rigging bay jamb", beam, (233, 40, 148), (30, 28, 296))
    barrier("rigging bay header", beam, (146, 40, 267), (174, 31, 49))

    furnished("sales counter", "Furniture/SM_Table_Rectangle", (-142, -104, 0), (204, 62, 103), solid=True)
    furnished("cordage on counter", "Ropes/SM_Rope_Bundle_01", (-200, -104, 102), (64, 52, 19))
    furnished("stock shelf", "Furniture/SM_Bar_Shelf", (-239, -9, 0), (51, 105, 174), 90, solid=True)
    furnished("mending table", "Furniture/SM_Table_Rectangle", (-144, 201, 0), (207, 63, 104), solid=True)
    furnished("long coils", "Ropes/SM_Rope_Bundle_02", (-197, 201, 104), (73, 50, 36))
    furnished("mending stool", "Furniture/SM_Stool_Short", (-193, 128, 0), (41, 39, 42))
    furnished("sealed backstock", "Crates/SM_Ship_Cargo_01", (233, 213, 0), (68, 63, 87), solid=True)
    furnished("loose compartment lid", "Crates/SM_Crate_Lid_A_01", (-17, 176, 0), (60, 58, 9))
    light("counter lantern glow", (-127, -109, 246), (235, 220, 194), 18.0)
    light("mending lantern glow", (-141, 200, 252), (222, 225, 236), 17.0)
    for label, at in (("counter lantern", (-62, -104, 102)), ("mending lantern", (-65, 203, 102))):
        furnished(label, "Lanterns/SM_Lantern", at, (26, 26, 40))

    board = discovery("Net loft order board", CLUE, (-127, -55, 0), "Unclaimed repair orders",
                      "Read the riggers' order board", "Look beneath the loose crate lid beside the mending table. "
                      "The old flood marks tell which quay to tie up at when the ferryman rings twice.", TITLE)
    board.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(60, 47, 98))
    mark = discovery("Net loft concealed flood record", PACKET, SECRET, "The ferryman's flood record",
                     "Lift the loose lid", "The ledger follows a ferryman who kept crossing after the warning bell. "
                     "On the last page, he marks the upper landing as a spare route for families on the west bank.", TITLE)
    mark.set_editor_property("required_discovery", CLUE)
    mark.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(56, 53, 100))
    shop = place(unreal.ABPartyShop, "Faymere quay outfitter", unreal.Vector(*COUNTER) + CAPSULE_OFFSET, unreal.Rotator())
    shop.set_editor_property("shop_name", unreal.Text("Quay outfitter"))
    shop.set_editor_property("stock_ids", ["gear.sharkhookspear", "gear.pirateisland_toolhatchet",
                                          "gear.soulslike_woodensword", "gear.medieval_linen_tunic"])
    shop.get_editor_property("bounds").set_box_extent(unreal.Vector(72, 57, 106))

    zone = place(unreal.ABCameraZone, "Net Loft interior camera", unreal.Vector(0, 0, 100), unreal.Rotator())
    zone.set_editor_property("zone_id", "faymere.net-loft.interior")
    zone.set_editor_property("priority", 8)
    zone.get_editor_property("bounds").set_box_extent(unreal.Vector(356, 348, 350))
    settings = zone.get_editor_property("local_settings")
    settings.set_editor_property("follow_rotation", unreal.Rotator(pitch=-55, yaw=56))
    settings.set_editor_property("distance", 720.0)
    settings.set_editor_property("focus_height", 52.0)
    settings.set_editor_property("check_collision", False)
    zone.set_editor_property("local_settings", settings)
    env = place(unreal.ABEnvironmentController, "Net Loft sheltered profile", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    env.set_editor_property("use_custom_profile", True)
    env.set_editor_property("profile", profile)
    tagged_start("Net Loft arrival from the quay", LOFT_TAG, unreal.Vector(*INNER_START) + CAPSULE_OFFSET, 90)
    tagged_start("Net Loft default arrival", "DefaultArrival", unreal.Vector(*INNER_START) + CAPSULE_OFFSET, 90)
    threshold("Net Loft door out", LOFT_EXIT, "Faymere Docks", DISTRICT, DOCK_TAG, INNER_DOOR)
    volume = place(unreal.NavMeshBoundsVolume, "Net Loft navigation", unreal.Vector(0, 0, 128), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(780, 730, 450)) or not LEVELS.save_current_level():
        raise RuntimeError("Could not save the net loft")


def validate(world, start, points):
    projected = [NAV.project_navigation_point(world, unreal.Vector(*point), unreal.Vector(45, 45, 60))
                 for point in (start, *points)]
    if any(point is None for point in projected):
        raise RuntimeError(f"Recast missed a net loft control point {projected}")
    routes = [NAV.find_navigation_path(world, projected[0], point) for point in projected[1:]]
    if any(not route or not route.is_valid() or route.is_partial() for route in routes):
        raise RuntimeError("The net loft has an unreachable door or station")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the verified net loft route")
    return [round(route.get_path_length()) for route in routes]


def build(stage):
    if stage == "shell":
        shell()
        return {"map": MAP}
    world = WORLDS.get_editor_world()
    if world.get_path_name().split(".", 1)[0] != (MAP if stage == "inner" else DISTRICT):
        raise RuntimeError(f"Open the correct map for net loft stage {stage}")
    if stage == "outer":
        threshold("Net Loft door from the quay", DOCK_ENTRY, TITLE, MAP, LOFT_TAG, DOCK_DOOR)
        tagged_start("Faymere Docks return from Net Loft", DOCK_TAG, unreal.Vector(*DOCK_RETURN) + CAPSULE_OFFSET, -90)
    yield from wait_for_navigation(world)
    if stage == "inner":
        volume = next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == "Net Loft navigation")
        tiles, projected = NAV.build_navigation_for_start(volume, unreal.Vector(*INNER_START) + CAPSULE_OFFSET)
        if not tiles or not projected:
            raise RuntimeError("Net loft navigation did not cover the arrival")
        points = (COUNTER, WORK_BAY, SECRET, (140, -221, 0))
        return {"tiles": tiles, "routes_cm": validate(world, INNER_START, points)}
    return {"routes_cm": validate(world, ARRIVAL, (DOCK_RETURN, (-1470, 500, 0)))}


if __name__ == "__main__":
    stage = os.environ["AB_NET_LOFT_STAGE"]
    task = build(stage)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if task.gi_running:
            return
        try:
            next(task)
            return
        except StopIteration as done:
            unreal.log(f"AB_FAYMERE_NET_LOFT_OK {stage} {done.value}")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
