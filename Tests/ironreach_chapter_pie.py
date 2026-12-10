"""Walk the Ironreach chapter, exercise the pressure gates and verify the saved chart."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, WORLDS, actors, capture, check_arrival, get_player, require, tap, wait, wait_until,
)
from commission_brassport_landing import BRASSPORT, PRESSURE_DISCOVERY
from commission_ironreach_story import (
    BRANCH_EAST, BRANCH_LEDGER, BRANCH_RAMP, BRANCH_STAIR, BRANCH_WEST, BRIEFING, COUNCIL,
    INSPECTION, QUEST, RETURN_LINE,
)


NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(65, 65, 180)
WEST = "Gamepad_FaceButton_Left"
MARKET = "L_RivetMarket"
FOUNDRY = "L_IronreachFoundry"
TUNNELS = "L_BoilerTunnels"
STORMRAIL = "L_StormrailStation"
MERIDIAN = "L_MeridianObservatory"
PORT = "L_BrassportLanding"
WORKER = "ironreach.rivet-market.worker-account"
FOUNDRY_REPORT = "ironreach.foundry.pressure-hold"
CHART = "ironreach.meridian.eclipse-chart"
COMMAND = unreal.SystemLibrary.get_command_line().lower().split()
RENDERED = "-nullrhi" not in COMMAND
RELOAD = "-abironreachchapterreload" in COMMAND
WARRIORS = {"DragonMaster", "Armed Turtle", "Galan Monster", "Panda", "God Being"}


def identified(world, class_name, property_name, identifier):
    matches = [actor for actor in actors(world, class_name)
               if str(actor.get_editor_property(property_name)) == identifier]
    require(len(matches) == 1, f"Expected exactly one {identifier}, found {len(matches)}")
    return matches[0]


def clock_for(player):
    controllers = actors(player[0], "ABEnvironmentController")
    require(len(controllers) == 1, f"{player[0].get_name()} needs one environment controller")
    clock = controllers[0].get_world_clock()
    require(clock is not None, f"{player[0].get_name()} did not initialize the chapter clock")
    return clock


def approach(player, at, is_ready):
    world, pc, pawn = player
    movement = pawn.get_editor_property("character_movement")
    start = NAV.project_navigation_point(world, pawn.get_actor_location(), EXTENT)
    goal = NAV.project_navigation_point(world, at, EXTENT)
    require(start is not None and goal is not None, f"No regional navigation at {at}")
    route = NAV.find_navigation_path(pawn, start, goal)
    require(route and route.is_valid() and not route.is_partial(), f"Disconnected approach to {at}")
    if not is_ready():
        unreal.AIHelperLibrary.simple_move_to_location(pc, goal)
        yield from wait_until(lambda: is_ready() and movement.is_moving_on_ground(), 50,
                              f"Could not reach {at} on foot")
    pc.stop_movement()
    movement.stop_movement_immediately()
    require(movement.is_moving_on_ground(), f"Airborne at {at}")
    return round(route.get_path_length(), 1)


def arrive(player, tag, check_heading=True):
    world, _, pawn = player
    arrival = yield from check_arrival(world, pawn, tag)
    require(arrival["offset_cm"] < 1, f"Arrival {tag} missed the paired threshold")
    if check_heading:
        start = next(actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
                     if str(actor.get_editor_property("player_start_tag")) == tag)
        angle = abs((pawn.get_actor_rotation().yaw - start.get_actor_rotation().yaw + 180) % 360 - 180)
        require(angle < 5, f"{tag} did not land facing along its approach")
        arrival["heading_error_degrees"] = round(angle, 2)
    return arrival


def press_exit(world, pc, exit_id, key):
    release_at = unreal.GameplayStatics.get_time_seconds(world) + .15
    require(NAV.send_pie_key(pc, key, True), f"Could not use {key} at {exit_id}")
    yield from wait_until(lambda: WORLDS.get_game_world() != world
                          or unreal.GameplayStatics.get_time_seconds(world) >= release_at,
                          45, f"Input froze at {exit_id}")
    if WORLDS.get_game_world() == world:
        require(NAV.send_pie_key(pc, key, False), f"Could not release {key}")


def use_exit(player, exit_id, level, tag, key="E"):
    world, pc, _ = player
    gate = identified(world, "ABTravelExit", "exit_id", exit_id)
    distance_cm = yield from approach(player, gate.get_actor_location(), lambda: pc.find_travel_exit() == gate)
    unreal.log(f"AB_IRONREACH_CHAPTER_DEPART {exit_id} walk_cm={distance_cm}")
    yield from press_exit(world, pc, exit_id, key)
    destination = yield from wait_until(lambda: get_player(level), 145, f"{exit_id} did not open {level}")
    result = yield from arrive(destination, tag)
    return destination, {"exit": exit_id, "walk_cm": distance_cm, **result}


def locked(player, exit_id):
    world, pc, _ = player
    gate = identified(world, "ABTravelExit", "exit_id", exit_id)
    distance = yield from approach(player, gate.get_actor_location(), lambda: pc.find_travel_exit() == gate)
    require(str(gate.get_editor_property("required_discovery")) == PRESSURE_DISCOVERY,
            f"{exit_id} lost the pressure restriction")
    yield from press_exit(world, pc, exit_id, "E")
    require(WORLDS.get_game_world() == world, f"{exit_id} allowed travel before pressure was restored")
    yield from wait(world, .6)
    require(WORLDS.get_game_world() == world and not pc.has_discovered(PRESSURE_DISCOVERY),
            f"{exit_id} allowed travel before pressure was restored")
    return {"exit": exit_id, "walk_cm": distance}


def read(player, discovery_id):
    world, pc, _ = player
    marker = identified(world, "ABDiscoveryMarker", "discovery_id", discovery_id)
    distance = yield from approach(player, marker.get_actor_location(), lambda: pc.find_discovery() == marker)
    yield from tap(world, pc, "E")
    require(pc.has_discovered(discovery_id) and pc.is_journal_open() and
            str(pc.get_journal_selection()) == discovery_id, f"{discovery_id} did not save and open in the journal")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "The journal did not close")
    return distance


def shot(player, name):
    if RENDERED:
        yield from wait(player[0], .5)
        yield from capture(*player[:2], f"{name}.png")
        require((OUTPUT / f"{name}.png").exists(), f"Could not capture {name}")


def walk_to(player, point):
    pawn = player[2]
    location = unreal.Vector(*point)
    half = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()

    def on_floor():
        feet = pawn.get_actor_location() - unreal.Vector(0, 0, half)
        return (feet - location).length2d() < 56 and abs(feet.z - location.z) < 30

    return (yield from approach(player, location + unreal.Vector(0, 0, half), on_floor))


def scene(player, story, expected_speakers, preview):
    world, pc, pawn = player
    actor = identified(world, "ABOpeningGathering", "story_discovery", story)
    bounds = actor.get_editor_property("interaction_bounds").get_world_location()
    distance = yield from approach(player, bounds, lambda: pc.find_opening_gathering() == actor)
    representative = pc.get_field_representative()
    previous_view = pc.get_view_target()
    require(actor.get_visible_cast_count() == 0, "Dialogue cast leaked into exploration")
    yield from tap(world, pc, "E")
    require(actor.is_open_for(pc) and actor.get_visible_cast_count() == 5 and pc.get_view_target() == actor,
            f"{story} did not stage all five warriors")
    start = pawn.get_actor_location()
    yield from tap(world, pc, "W")
    require((pawn.get_actor_location()-start).length() < 3.0, "Field input moved the pawn during dialogue")
    yield from shot(player, preview)
    pages = []
    while actor.is_open_for(pc):
        require(len(pages) < 10, f"{story} failed to finish after {[page['speaker'] for page in pages]}")
        pages.append({"speaker": str(actor.get_speaker()), "line": str(actor.get_line())})
        yield from tap(world, pc, WEST if len(pages) % 2 else "E")
        yield from wait(world, .08)
    require({page["speaker"] for page in pages} == expected_speakers, f"Unexpected speakers in {story}")
    require(pc.has_discovered(story) and actor.is_completed() and actor.get_visible_cast_count() == 0 and
            pc.get_view_target() == previous_view and pc.get_field_representative() == representative,
            "The story did not save or restore the previous field camera and warrior")
    return {"walk_cm": distance, "pages": pages}


def station_state(player, active):
    state = identified(player[0], "ABDiscoveryPresentation", "discovery_id", PRESSURE_DISCOVERY)
    require(state.is_after_discovery() == active, "Stormrail did not reflect the saved boiler pressure")
    for name, visible in (("before_discovery", not active), ("after_discovery", active)):
        lights = [actor.get_editor_property("light_component") for actor in state.get_editor_property(name)
                  if isinstance(actor, unreal.PointLight)]
        require(lights and all(light.is_visible() == visible for light in lights),
                f"Stormrail's {name} lights have the wrong visibility")
    steam, = state.get_editor_property("effects_after_discovery")
    require(steam.get_component_by_class(unreal.NiagaraComponent).is_active() == active,
            "Locomotive steam did not follow the service state")


def journal_objective(player, preview=""):
    world, pc, _ = player
    yield from tap(world, pc, "J")
    require(pc.is_journal_open() and str(pc.get_journal_selection()) == QUEST,
            "The Ironreach journal did not open to the chapter objective")
    if preview:
        yield from shot(player, preview)
    yield from tap(world, pc, "J")


def play():
    player = yield from wait_until(lambda: get_player(PORT), 160, "Brassport did not start in PIE")
    require("UEDPIE_" in player[0].get_path_name(), "Expected PIE")
    yield from arrive(player, "DefaultArrival", False)
    clock = clock_for(player)
    initial_hours = clock.get_day() * 24 + clock.get_hour()
    records = (BRIEFING, WORKER, FOUNDRY_REPORT, RETURN_LINE, INSPECTION, PRESSURE_DISCOVERY, CHART, COUNCIL)
    report = {"rendered": RENDERED, "reload": RELOAD, "travel": []}

    def transfer(current, exit_id, level, tag, key="E"):
        result, leg = yield from use_exit(current, exit_id, level, tag, key)
        require(clock_for(result) == clock, f"{exit_id} replaced the regional clock")
        report["travel"].append(leg)
        return result

    if RELOAD:
        require(all(player[1].has_discovered(record) for record in records), "Reload lost a chapter journal entry")
        yield from journal_objective(player)
        yield from transfer(player, "brassport.to-boiler-tunnels", TUNNELS, "BoilerTunnels.FromBrassport", WEST)
    else:
        require(not any(player[1].has_discovered(record) for record in records), "Expected a fresh chapter test save")
        yield from journal_objective(player, "IronreachInitialObjective")
        report["locked_shortcut"] = yield from locked(player, "brassport.to-boiler-tunnels")
        yield from shot(player, "IronreachBrassportMaintenanceDoor")
        player = yield from transfer(player, "brassport.to-rivet-market", MARKET, "RivetMarket.FromBrassport")
        yield from shot(player, "IronreachRivetMarketArrival")
        report["market_conversation"] = yield from scene(player, BRIEFING, {"Riveter Pell", "Panda", "Armed Turtle",
                                                                            "DragonMaster"}, "IronreachPellDispatch")
        report["worker_walk_cm"] = yield from read(player, WORKER)
        player = yield from transfer(player, "rivet-market.to-foundry", FOUNDRY, "IronreachFoundry.FromRivetMarket", WEST)
        report["foundry_report_walk_cm"] = yield from read(player, FOUNDRY_REPORT)
        yield from shot(player, "IronreachFoundryCatwalk")
        report["foundry_gauge_walk_cm"] = yield from read(player, RETURN_LINE)
        yield from shot(player, "IronreachFoundryReturnGauge")
        player = yield from transfer(player, "ironreach-foundry.to-boiler-tunnels", TUNNELS, "BoilerTunnels.FromFoundry")
        player = yield from transfer(player, "boiler-tunnels.to-stormrail", STORMRAIL, "StormrailStation.FromBoilerTunnels")
        station_state(player, False)
        report["station_suspended"] = True
        yield from walk_to(player, (-101, 274, 0))
        yield from shot(player, "IronreachStormrailSuspended")
        report["locked_train"] = yield from locked(player, "stormrail.to-meridian")
        player = yield from transfer(player, "stormrail.to-boiler-tunnels", TUNNELS, "BoilerTunnels.FromStormrail", WEST)
        report["inspection_walk_cm"] = []
        for point in (BRANCH_WEST, BRANCH_STAIR, BRANCH_LEDGER):
            report["inspection_walk_cm"].append((yield from walk_to(player, point)))
        report["inspection_walk_cm"].append((yield from read(player, INSPECTION)))
        yield from shot(player, "IronreachInspectionPassage")
        for point in (BRANCH_RAMP, BRANCH_EAST):
            report["inspection_walk_cm"].append((yield from walk_to(player, point)))
        report["valve_walk_cm"] = yield from read(player, PRESSURE_DISCOVERY)
        yield from shot(player, "IronreachBoilerPressureValve")
        player = yield from transfer(player, "boiler-tunnels.to-brassport", PORT, "Brassport.FromBoilerTunnels")
        player = yield from transfer(player, "brassport.to-boiler-tunnels", TUNNELS, "BoilerTunnels.FromBrassport", WEST)
        player = yield from transfer(player, "boiler-tunnels.to-stormrail", STORMRAIL, "StormrailStation.FromBoilerTunnels")
        station_state(player, True)
        report["station_boarding"] = True
        yield from walk_to(player, (-101, 274, 0))
        yield from shot(player, "IronreachStormrailReopened")
        player = yield from transfer(player, "stormrail.to-meridian", MERIDIAN, "MeridianObservatory.FromStormrail")
        report["chart_walk_cm"] = yield from read(player, CHART)
        yield from shot(player, "IronreachMeridianChartRoom")
        report["observatory_council"] = yield from scene(player, COUNCIL, WARRIORS, "IronreachMeridianCouncil")
        player = yield from transfer(player, "meridian.to-stormrail", STORMRAIL, "StormrailStation.FromMeridian", WEST)
        player = yield from transfer(player, "stormrail.to-boiler-tunnels", TUNNELS, "BoilerTunnels.FromStormrail", WEST)
        player = yield from transfer(player, "boiler-tunnels.to-foundry", FOUNDRY, "IronreachFoundry.FromBoilerTunnels", WEST)
        player = yield from transfer(player, "ironreach-foundry.to-rivet-market", MARKET, "RivetMarket.FromFoundry", WEST)
        player = yield from transfer(player, "rivet-market.to-brassport", PORT, "Brassport.FromRivetMarket", WEST)
        require(all(player[1].has_discovered(record) for record in records), "The round trip lost a chapter journal entry")
        require(player[1].has_discovered(COUNCIL), "The Ironreach council did not finish the chapter")
        yield from journal_objective(player, "IronreachCompletedObjective")
        identified(player[0], "ABTravelExit", "exit_id", "brassport.to-zeppelin-station")

    report["journal"] = list(records)
    report["elapsed_world_hours"] = round(clock.get_day() * 24 + clock.get_hour() - initial_hours, 5)
    name = "IronreachChapterReload.json" if RELOAD else "IronreachChapterPIE.json"
    (OUTPUT / name).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_IRONREACH_CHAPTER_PIE_OK reload={RELOAD} arrivals={len(report['travel'])}")


def main():
    require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "").startswith("AetherboundIronreachChapterPIE_"),
            "Use a new isolated AB_BUILDING_PIE_SAVE_SLOT for Ironreach")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    editor = WORLDS.get_editor_world()
    require(editor.get_path_name().split(".", 1)[0] == BRASSPORT or LEVELS.load_level(BRASSPORT),
            "Could not open Brassport")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play()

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
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
