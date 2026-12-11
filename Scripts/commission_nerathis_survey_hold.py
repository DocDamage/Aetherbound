"""Author the optional survey vessel at Wreck Landing and verify its walkable routes."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_ironreach_industry as industry
import commission_nerathis_ruins as ruins
import commission_tidebreak as coast
from commission_tidebreak_chapter import LANDING
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for


MAP = f"{ruins.ROOT}/SurveyHold/L_SurveyHold"
TITLE = "Fifth Survey Hold"
LANDING_EXIT, HOLD_EXIT = "wreck-landing.to-survey-hold", "survey-hold.to-wreck-landing"
LANDING_TAG, HOLD_TAG = "WreckLanding.FromSurveyHold", "SurveyHold.FromLanding"
GANGWAY_INLAND = (-1520, 270, 0)
HATCH = (-1520, 556, 0)
RETURN = (-1520, 351, 0)
HOLD_START, HOLD_DOOR = (-632, 0, 0), (-855, 0, 0)
PUMP, POCKET = (200, -37, -112), (645, 113, -112)
CLUE, SECRET = "nerathis.survey-hold.pump-markings", "nerathis.survey-hold.sealed-ledger"
PROPS = f"{coast.DOCKS}/Static_Meshes/Props"
SHIP = f"{ruins.WRECK}/Ship_modules"
NAV = unreal.WBLevelTools


def timber_structure(label, at, size, surface, *, cutaway=False, collision=True):
    timber = industry.box(label, at, size, surface, collision=collision)
    if cutaway:
        component = timber.static_mesh_component
        component.set_editor_property("component_tags", ["AB.Occlusion.Wall"])
        NAV.set_camera_occlusion_trace(component, True)
    return timber


def light(label, at, intensity, radius, color):
    actor = industry.light(label, at, intensity, radius)
    component = actor.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("light_color", unreal.Color(r=color[0], g=color[1], b=color[2], a=255))
    return actor


def existing_route(exit_id):
    actors = ACTORS.get_all_level_actors()
    if any(isinstance(actor, unreal.ABTravelExit) and str(actor.get_editor_property("exit_id")) == exit_id
           for actor in actors):
        return next(actor for actor in actors if isinstance(actor, unreal.NavMeshBoundsVolume))
    return None


def finish_hold():
    authored = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    for label, at, intensity, radius, tint in (
        ("Crew hatch daylight", (-750, -25, 155), 28, 465, (170, 214, 235)),
        ("Pump lantern glow", (276, -155, 31), 10, 395, (242, 191, 131)),
        ("Hull break reflected water", (440, 249, 147), 29, 450, (122, 192, 207)),
        ("Aft lantern glow", (707, -150, 22), 10, 400, (233, 197, 150)),
        ("Survey Hold central bounce", (277, -26, 226), 9, 680, (156, 190, 208)),
        ("Survey Hold aft bounce", (622, 29, 226), 7, 560, (144, 178, 195)),
    ):
        if actor := authored.get(label):
            component = actor.get_component_by_class(unreal.PointLightComponent)
            component.set_editor_property("intensity", float(intensity))
            component.set_editor_property("attenuation_radius", float(radius))
            component.set_editor_property("light_color", unreal.Color(r=tint[0], g=tint[1], b=tint[2], a=255))
            actor.set_actor_location(coast.vec(at), False, True)
        else:
            light(label, at, intensity, radius, tint)
    for x in (-541, 32, 304, 577):
        beam = authored[f"Survey Hold deck beam {x}"]
        NAV.set_camera_occlusion_trace(beam.static_mesh_component, True)
        beam.static_mesh_component.set_editor_property("component_tags", ["AB.Occlusion.Roof"])
    for x, side in ((304, -1), (577, 1)):
        beam = authored[f"Survey Hold deck beam {x}"]
        # The missing upper deck leaves only the beam ends above the damaged cargo bay.
        beam.set_actor_location(unreal.Vector(x, side * 245, 223), False, True)
        beam.set_actor_scale3d(unreal.Vector(0.27, 1.5, 0.28))
    framing = industry.asset(f"{coast.DOCKS}/Materials/instances/MI_WoodBeam")
    for label, at, size in (
        ("Ballast chest collision", (485, 232, -81), (79, 85, 62)),
        ("Provision barrel collision", (537, -196, -61), (71, 71, 102)),
        ("Survey strongbox collision", (701, 203, -80), (81, 84, 64)),
    ):
        if label not in authored:
            industry.box(label, at, size, framing, visible=False)
    if "Survey Hold shaft motes" not in authored:
        motes = place(unreal.NiagaraActor, "Survey Hold shaft motes", unreal.Vector(434, 239, 129), unreal.Rotator())
        motes.set_actor_scale3d(unreal.Vector(0.31, 0.31, 0.31))
        effect = motes.get_component_by_class(unreal.NiagaraComponent)
        effect.set_asset(industry.asset("/Game/AncientRuins/VFX/NS_Dust_Particles"))


def shell():
    if not ASSETS.does_asset_exist(MAP) and not LEVELS.new_level(MAP, False):
        raise RuntimeError(f"Could not create {MAP}")
    world = world_for(MAP)
    if volume := existing_route(HOLD_EXIT):
        finish_hold()
        return world, volume
    world.get_world_settings().set_editor_property("default_game_mode", industry.asset(industry.GAME_MODE).generated_class())
    boards = coast.timber()
    framing = industry.asset(f"{coast.DOCKS}/Materials/instances/MI_WoodBeam")
    iron = industry.material("Metal_03")
    coast.deck("Survey Hold upper crew landing", (-615, 0, 0), (542, 442), boards, guard=False)
    coast.ramp_with_landings("Survey Hold cargo hatch ramp", (-349, 0, 0), (-11, 0, -112), 226, boards)
    coast.deck("Survey Hold lower aisle", (389, 0, -112), (812, 610), boards, guard=False)
    for side in (-1, 1):
        timber_structure(f"Crew landing side {side}", (-613, side * 226, 131), (566, 28, 262), framing,
                         cutaway=side < 0)
        timber_structure(f"Cargo hatch side {side}", (-178, side * 126, 76), (352, 33, 300), framing,
                         cutaway=side < 0)
        timber_structure(f"Hull planking {side}", (387, side * 315, 43), (830, 32, 310), framing,
                         cutaway=side < 0)
        for row, x in enumerate((30, 300, 575, 763)):
            industry.prop(f"Survey Hold oak frame {side}/{row}", f"{SHIP}/SM_beam",
                          (x, side * 295, -113), (31, 33, 312), yaw=90)
    timber_structure("Survey Hold aft bulkhead", (799, 0, 41), (29, 628, 306), framing, cutaway=True)
    for y in (-154, 154):
        timber_structure(f"Crew hatch jamb {y}", (-871, y, 122), (25, 136, 244), framing)
    timber_structure("Crew hatch header", (-871, 0, 263), (32, 462, 36), framing)
    for x in (-541, 32, 304, 577):
        timber_structure(f"Survey Hold deck beam {x}", (x, 0, 290 if x < 0 else 223),
                         (32, 466 if x < 0 else 640, 31), framing)
    # Mark the old mast step and keep the path between the ballast and the pump open.
    timber_structure("Cut mast step", (130, 215, -88), (133, 104, 48), framing)
    industry.prop("Surviving mast heel", f"{SHIP}/SM_broken_mast", (150, 233, -66), (99, 105, 190))
    timber_structure("Bilge pump foot", (232, -176, -90), (120, 87, 44), framing)
    timber_structure("Bilge pump tube", (230, -183, -2), (33, 33, 174), iron)
    timber_structure("Bilge pump handle", (194, -183, 83), (113, 22, 21), framing)
    cracked = industry.prop("Hull fracture ribs", f"{SHIP}/SM_broken_planks_03", (428, 285, 160), (326, 55, 148))
    cracked.static_mesh_component.set_editor_property("cast_shadow", False)

    for name, asset_name, at, size, yaw in (
        ("Hatch rope", "Ropes/SM_Rope_Bundle_01", (-695, 147, 0), (67, 54, 18), 0),
        ("Pump lantern", "Lanterns/SM_Lantern", (276, -155, -67), (28, 28, 41), 0),
        ("Ballast chest", "Crates/SM_Crate_B_01", (485, 232, -112), (84, 91, 62), 0),
        ("Barrel cradle", "SM_Barrel_01", (537, -196, -112), (77, 77, 105), 0),
        ("Provision sack", "SM_Sack_01", (450, -221, -112), (57, 56, 56), 90),
        ("Tied spare lantern", "Lanterns/SM_Lantern", (709, -173, -111), (28, 28, 41), 0),
        ("Survey strongbox", "Crates/SM_Crate_A_01", (701, 203, -112), (86, 92, 65), 0),
    ):
        industry.prop(name, f"{PROPS}/{asset_name}", at, size, yaw=yaw)
    visibility = place(unreal.ABDiscoveryPresentation, "Survey strongbox opening", coast.vec(POCKET), unreal.Rotator())
    visibility.set_editor_property("discovery_id", SECRET)
    lid = f"{PROPS}/Crates/SM_Crate_Lid_A_01"
    original = industry.prop("Strongbox closed plank lid", lid, (701, 203, -47), (88, 95, 11))
    opened = industry.prop("Strongbox removed plank lid", lid, (634, 222, -112), (89, 96, 10), yaw=90)
    visibility.set_editor_property("before_discovery", [original])
    visibility.set_editor_property("after_discovery", [opened])
    ruins.discovery("Read the pump markings", CLUE, PUMP, "Read the pump marks", "Five strokes on the pump", TITLE,
                    "Somebody cut five short strokes into the pump handle. The final stroke turns aft. A grease-pencil arrow "
                    "points past the provisions to a survey box under the starboard ribs.", single_use=True)
    ruins.discovery("Recover the sealed survey ledger", SECRET, POCKET, "Lift the survey box lid", "The last sounding", TITLE,
                    "The crew heard one bell from the seabed and a second from the empty sky. The survey ended on the third "
                    "night. The quartermaster set down both bearings so someone ashore could finish the work.",
                    after=CLUE, single_use=True)
    finish_hold()

    industry.camera(TITLE, "Deck cutaway", (-42, 0, 130), (1120, 470, 555), 8, 62, -57, 785.0)
    environment = place(unreal.ABEnvironmentController, "Survey Hold sheltered clock", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    environment.set_editor_property("use_custom_profile", True)
    environment.set_editor_property("profile", profile)
    ruins.arrival("Survey Hold default arrival", "DefaultArrival", HOLD_START, 0)
    ruins.arrival("Crew hatch from Wreck Landing", HOLD_TAG, HOLD_START, 0)
    gate = ruins.route_exit("Climb out through the crew hatch", HOLD_EXIT, "Nerathis Wreck Landing", LANDING,
                            LANDING_TAG, HOLD_DOOR)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(76, 82, 100))
    volume = place(unreal.NavMeshBoundsVolume, "Survey Hold Recast", unreal.Vector(-46, 0, 128), unreal.Rotator())
    if not NAV.configure_navigation_volume(volume, unreal.Vector(2030, 810, 665)):
        raise RuntimeError("Could not set the Survey Hold navigation bounds")
    return world, volume


def outer():
    world = world_for(LANDING)
    if volume := existing_route(LANDING_EXIT):
        fixture = next(actor for actor in ACTORS.get_all_level_actors() if actor.get_actor_label() == "Hatch lantern outside")
        fixture.get_component_by_class(unreal.PointLightComponent).set_editor_property("intensity", 7.0)
        return world, volume
    framing = industry.asset(f"{coast.DOCKS}/Materials/instances/MI_WoodBeam")
    coast.link("Survey vessel boarding boards", GANGWAY_INLAND, HATCH, 245, coast.timber())
    for side in (-1, 1):
        x = HATCH[0] + side * 86
        timber_structure(f"Survey vessel crew hatch stanchion {side}", (x, HATCH[1] + 23, 127), (31, 55, 255), framing)
        timber_structure(f"Gangplank safety rail {side}", (HATCH[0] + side * 115, 425, 48), (23, 246, 95), framing)
    timber_structure("Survey vessel crew hatch header", (HATCH[0], HATCH[1] + 23, 271), (208, 55, 35), framing)
    light("Hatch lantern outside", (-1467, 526, 175), 7, 268, (250, 186, 116))
    industry.prop("Hatch lantern bracket", f"{PROPS}/Lanterns/SM_Lantern", (-1467, 528, 152), (27, 27, 41))
    gate = ruins.route_exit("Board the Fifth Survey Vessel", LANDING_EXIT, TITLE, MAP, HOLD_TAG, HATCH)
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(85, 67, 107))
    ruins.arrival("Return to the survey vessel gangway", LANDING_TAG, RETURN, -90)
    volume = next(actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.NavMeshBoundsVolume))
    return world, volume


def commission(stage):
    if stage not in ("shell", "outer"):
        raise ValueError(f"Unknown Survey Hold authoring stage {stage}")
    world, volume = shell() if stage == "shell" else outer()
    start, targets = (HOLD_START, (PUMP, POCKET, HOLD_DOOR)) if stage == "shell" else (RETURN, (HATCH, (-1520, 0, 0)))
    yield from wait_for_navigation(world)
    tiles, projected = NAV.build_navigation_for_start(volume, coast.vec(start) + CAPSULE_OFFSET)
    if not tiles or not projected:
        raise RuntimeError(f"Recast did not cover the {stage} arrival")
    yield from wait_for_navigation(world)
    for point in targets:
        forward = coast.route_length(world, start, point)
        return_leg = coast.route_length(world, point, start)
        if min(forward, return_leg) <= 0:
            raise RuntimeError(f"Incomplete Survey Hold connection at {point}")
        unreal.log(f"AB_SURVEY_HOLD_NAV {stage} {point} {forward:.2f}/{return_leg:.2f} m")
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save Survey Hold {stage}")
    unreal.log(f"AB_SURVEY_HOLD_AUTHOR_OK {stage} {tiles} Recast tiles")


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


if __name__ == "__main__":
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    operation = commission(os.environ["AB_SURVEY_HOLD_STAGE"])
    handle = unreal.register_slate_post_tick_callback(tick)
