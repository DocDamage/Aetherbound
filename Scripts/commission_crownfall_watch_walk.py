"""Add a watch walk to the north wall of Crownfall Ruins.

A low parapet protects the walk, with a damaged bay and a timber service ladder.
https://historicengland.org.uk/images-books/photos/item/MP/GOC0018
https://cadw.gov.wales/chepstow-castle-access-guide
"""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_bellkeepers_undercroft import RUIN_ARRIVAL, discovery
from commission_crownfall_ruins import CROWN, NAV, RUINS, TEMPLE, asset, block, fit, frame, glow, path_length, project, slab
from commission_verdanth_underdeep_interiors import surface
from regional_trailheads import ACTORS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for


TITLE = "Crownfall Watch Walk"
SIGHTING = "crownfall-ruins.watch-beacon"
FACE_Y, DECK_Z = 1200, 220
LEDGE = (-1012, FACE_Y, DECK_Z)
LEDGE_HALF_WIDTH = 370
BLOCKED_GRIP = (-844, 1105, 0)
BROKEN_BAY = (-1184, 1296, DECK_Z)
SLATE = (-1112, 1450, DECK_Z)
LADDER = (-562, FACE_Y - 48, 0)
LADDER_HALF_WIDTH, HANDRAIL_EXTENSION = 40, 102
LADDER_BASE = (LADDER[0], LADDER[1] - 85, 0)
LADDER_TOP = (LADDER[0], LADDER[1] + 132, DECK_Z)
IRON = "/Game/Crownfall/Assets/ChandeliersSet"
VALE = "/Game/Hearthvale/Meshes"


def fixture(label, mesh, at, size, *, yaw=0, solid=False):
    actor = fit(f"Watch Walk {label}", mesh, at, size, yaw=yaw, uniform=True)
    component = actor.static_mesh_component
    component.set_collision_profile_name("BlockAll" if solid else "NoCollision")
    NAV.set_component_navigation(component, solid)
    return actor


def wall_and_deck():
    brick = asset(f"{CROWN}/MI_BrickStone")
    trim = asset(f"{CROWN}/MI_Stone3")
    oak = asset("/Game/Aetherbound/Art/WorkshopSurfaces/M_WorkshopWeatheredOak")
    paving = "/Game/PlumblineRelief/Textures/T_Relief_Slabs"
    flags = surface("M_CrownfallWatchFlags", paving + "_BC", paving + "_N", 265, .53)

    # Refit the end of the existing curtain with a solid platform above it. Keep the north cloister aisle open.
    block("Watch Walk curtain footing", (-963, 1375, 65), (962, 350, 130), brick)
    slab("Watch Walk flagstone landing", -1444, -482, FACE_Y, 1550, DECK_Z, flags)
    block("Watch Walk upper stone facing", (-963, FACE_Y + 2, 175), (962, 7, 88), brick, collision=False)
    block("Watch Walk drip course", (-963, FACE_Y - 4, 211), (962, 15, 16), trim, collision=False)

    for name, center, dimensions in (
        ("intact facing parapet", (-866, 1232, 260), (425, 64, 80)),
        ("north parapet", (-963, 1536, 268), (962, 54, 96)),
        ("west return", (-1433, 1367, 268), (48, 341, 96)),
        ("east return", (-490, 1367, 268), (48, 341, 96)),
    ):
        block(f"Watch Walk {name}", center, dimensions, brick)
        block(f"Watch Walk {name} coping", (center[0], center[1], center[2] + dimensions[2] * .5 + 8),
              (dimensions[0] + 8, dimensions[1] + 8, 16), trim, collision=False)

    for i, x in enumerate((-1350, -1145, -940, -735, -539)):
        block(f"Watch Walk north battlement {i + 1}", (x, 1536, 342), (94, 64, 61), brick)
        block(f"Watch Walk north battlement crown {i + 1}", (x, 1536, 379), (106, 76, 14), trim, collision=False)

    # Keep both parapet ends legible without obstructing the broken bay or ladder.
    block("Watch Walk broken west tooth", (-1402, 1231, 245), (86, 57, 50), brick)
    fixture("fractured coping", "/Game/AncientRuins/Meshes/SM_Stone_07", (-1347, 1241, DECK_Z),
            (76, 61, 46), yaw=34)
    for index, angle in enumerate((18, -31, 54)):
        fixture(f"fallen bay stone {index + 1}", f"/Game/AncientRuins/Meshes/SM_Stone_0{index+1}",
                (-1347 + index*65, 1144 - index*21, 0), (65, 53, 42), yaw=angle)

    for index, run in enumerate((1110, 1150)):
        height = 18 * (index + 1)
        slab(f"Watch Walk lost stair tread {index + 1}", -473, -319, run, run + 40, height, trim)
    fixture("fallen stair cheek", "/Game/AncientRuins/Meshes/SM_Stone_07", (-372, 1206, 0), (141, 94, 132), yaw=-22)
    # Pull the decorative cliff back from the new north parapet.
    fit("Outcrop 8", f"{TEMPLE}/Meshes/Cliff/SM_rock_03", (-1930, 2020, -88),
        (1180, 885, 420), yaw=205, uniform=True)

    ladder_y = LADDER[1] + 42
    total_rise = DECK_Z + HANDRAIL_EXTENSION
    for side in (-1, 1):
        block(f"Watch Walk ladder stile {side}", (LADDER[0] + side * LADDER_HALF_WIDTH, ladder_y, total_rise / 2),
              (12, 12, total_rise), oak)
    for z in range(14, DECK_Z, 32):
        block(f"Watch Walk pegged rung {z}", (LADDER[0], ladder_y, z), (80, 11, 9), oak, collision=False)
    ladder = place(unreal.ABTraversalLadder, "Crownfall Watch Walk service ladder",
                   unreal.Vector(*LADDER), unreal.Rotator(yaw=90))
    ladder.set_editor_property("rise", float(DECK_Z))
    ladder.set_editor_property("half_grip_width", float(LADDER_HALF_WIDTH))
    ladder.set_editor_property("upper_landing_distance", 132.0)
    ladder.set_editor_property("handrail_extension", float(HANDRAIL_EXTENSION))
    edge = place(unreal.ABClimbableLedge, "Crownfall Watch Walk curtain ledge",
                 unreal.Vector(*LEDGE), unreal.Rotator(yaw=90))
    edge.set_editor_property("half_width", float(LEDGE_HALF_WIDTH))
    edge.set_editor_property("landing_depth", 96.0)


def beacon():
    stone = asset(f"{CROWN}/MI_BrickStone")
    block("Watch Walk brazier plinth", (-1019, 1478, DECK_Z + 32), (104, 95, 64), stone)
    bowl = fixture("signal brazier", "/Game/Village/Environment/Asset/Mesh/Prop_V02/SM_Firepit_01a",
                   (-1019, 1478, DECK_Z + 64), (103, 92, 46))
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(bowl.static_mesh_component)
    flame = (center.x, center.y, center.z + extent.z - 13)
    fixture("signal basket of coals", f"{IRON}/SM_S_CoalAshPack", flame, (63, 63, 16))
    fixture("bellkeepers slate", "/Game/AncientRuins/Meshes/SM_Stone_07", (-1193, 1488, DECK_Z),
            (93, 57, 72), yaw=30, solid=True)
    fixture("supply coffer", f"{VALE}/Boxes/SM_Box_Wooden_A", (-1330, 1486, DECK_Z),
            (124, 91, 93), yaw=-8, solid=True)
    fixture("oil jar", f"{VALE}/Details/SM_Vase_b", (-1267, 1453, DECK_Z), (49, 51, 75))
    fixture("sentry rest", f"{VALE}/Furniture/SM_Bench_A", (-746, 1486, DECK_Z),
            (150, 56, 58), solid=True)

    fire = place(unreal.NiagaraActor, "Crownfall Watch Walk signal fire", unreal.Vector(*flame), unreal.Rotator())
    effect = fire.get_component_by_class(unreal.NiagaraComponent)
    effect.set_asset(asset("/Game/Crownfall/VFX/Systems/NS_Fire_System"))
    effect.set_auto_activate(False)
    fire.set_actor_scale3d(unreal.Vector(.23, .23, .23))
    fire.set_actor_hidden_in_game(True)
    light = glow("Watch Walk signal light", (flame[0], flame[1] - 17, flame[2] + 58), (255, 155, 85), 43, 400)
    light.set_actor_hidden_in_game(True)
    light.get_component_by_class(unreal.PointLightComponent).set_visibility(False)
    state = place(unreal.ABDiscoveryPresentation, "Crownfall Watch Walk beacon reveal", unreal.Vector(*flame), unreal.Rotator())
    state.set_editor_property("discovery_id", SIGHTING)
    state.set_editor_property("after_discovery", [light])
    state.set_editor_property("effects_after_discovery", [fire])
    marker = discovery("Crownfall watch slate discovery", SIGHTING, SLATE, "The Last Watch Signal",
                       "Read the slate and light the signal", "When the sun vanished, the watch lit this brazier "
                       "for the villages below. Each keeper counted three dawns before taking the signal down. "
                       "The newly lit coals can now be seen from the ruined cloister.", TITLE)
    marker.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(69, 30, 103))
    frame("Watch Walk", (-975, 1271, 176), (538, 348, 550), 76, distance=980, pitch=-46, priority=8)


def commission():
    world = world_for(RUINS)
    wall_and_deck()
    beacon()
    nav_volume, = [actor for actor in ACTORS.get_all_level_actors()
                   if actor.get_actor_label() == "Crownfall Ruins Cloister Navigation"]
    if not NAV.configure_navigation_volume(nav_volume, unreal.Vector(5160, 4000, 1250)):
        raise RuntimeError("Could not configure the Crownfall nav bounds")
    yield from wait_for_navigation(world)
    count, projected = NAV.build_navigation_for_start(nav_volume, unreal.Vector(-1090, 0, 0)+CAPSULE_OFFSET)
    if not count or not projected:
        raise RuntimeError("Recast did not rebuild the ruined cloister")
    yield from wait_for_navigation(world)
    for point_a, point_b in (
        ((-960, 885, 0), BLOCKED_GRIP), (BLOCKED_GRIP, LADDER_BASE), (RUIN_ARRIVAL, BLOCKED_GRIP),
        (BROKEN_BAY, SLATE), (SLATE, LADDER_TOP),
    ):
        a, b = project(world, point_a), project(world, point_b)
        unreal.log(f"AB_CROWNFALL_WATCH_RECAST {point_a} <-> {point_b} {path_length(world, a, b):.1f}/{path_length(world, b, a):.1f} cm")
    route = NAV.find_navigation_path(world, project(world, BLOCKED_GRIP), project(world, SLATE))
    if route and route.is_valid() and not route.is_partial():
        raise RuntimeError("The ruined wall can be reached without using a climb")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save Crownfall Watch Walk")
    unreal.log("AB_CROWNFALL_WATCH_WALK_AUTHORED parapet, ledge, ladder, and discoverable beacon")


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
        unreal.unregister_slate_post_tick_callback(callback)
        unreal.SystemLibrary.quit_editor()

    callback = unreal.register_slate_post_tick_callback(tick)
