"""Walk Rivet Market and the Foundry, use their shared gates, and retain both notes in PIE."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, tap, wait,
    wait_until,
)
from commission_ironreach_industry import (
    CATWALK, FOUNDRY_GATES, LOADING_DOOR, MARKET, MARKET_ACCOUNT_ID, MARKET_GATES, PRESSURE_REPORT_ID,
    RAMP_FOOT, SHOP_FLOOR,
)


WEST = "Gamepad_FaceButton_Left"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().casefold().split()
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")


def clock(world):
    controller, = actors(world, "ABEnvironmentController")
    current = controller.get_world_clock()
    require(current is not None, "Ironreach's world clock did not start")
    return current


def photo(player, filename):
    world, pc, pawn = player
    yield from wait(world, .45)
    framing = camera_framing(world, pawn, filename, height_range=(12, 53))
    if RENDERED:
        yield from capture(world, pc, filename + ".png")
    return framing


def walk(player, target, name, *, proximity=64, prompt=None):
    world, pc, pawn = player
    nav = unreal.WBLevelTools
    extent = unreal.Vector(62, 62, 157)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    goal = nav.project_navigation_point(world, target, extent)
    require(start is not None and goal is not None and (target - goal).length2d() < 50,
            f"Recast did not project {name}")
    path = nav.find_navigation_path(pawn, start, goal)
    require(path and path.is_valid() and not path.is_partial(), f"No complete walk to {name}")
    length = path.get_path_length()
    unreal.log(f"AB_IRONREACH_INDUSTRY_WALK {name} {length:.1f} cm")
    movement = pawn.get_editor_property("character_movement")
    half_height = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
    unreal.AIHelperLibrary.simple_move_to_location(pc, goal)

    def reached():
        at = pawn.get_actor_location()
        return (movement.is_moving_on_ground() and abs(at.z - goal.z - half_height) < 37 and
                ((at - goal).length2d() < proximity or (prompt is not None and prompt())))

    yield from wait_until(reached, 36, f"The field pawn did not walk to {name}")
    pc.stop_movement()
    movement.stop_movement_immediately()
    yield from wait(world, .20)
    return {"walk_cm": round(length, 1), "nav_floor_z_cm": round(goal.z, 1)}


def gate_at(world, site):
    gate, = [actor for actor in actors(world, "ABTravelExit")
             if str(actor.get_editor_property("exit_id")) == site.exit_id]
    label = f"IronreachGate.{site.label.replace(' ', '')}"
    frame, = [actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
              if actor.actor_has_tag(label)]
    require((frame.get_actor_location() - gate.get_actor_location()).length2d() < 5,
            f"{site.label} travel trigger missed its physical frame")
    return gate


def arrival(player, site):
    world, pc, pawn = player
    report = yield from check_arrival(world, pawn, site.local_start)
    gate = gate_at(world, site)
    delta = pawn.get_actor_location() - gate.get_actor_location()
    heading = unreal.MathLibrary.get_forward_vector(pawn.get_actor_rotation()).x
    require(abs(delta.y) < 15 and 350 <= delta.x * site.heading <= 395 and heading * site.heading > .94 and
            pc.find_travel_exit() is None, f"{site.local_start} did not arrive just inside its doorway facing inward")
    report["door_depth_cm"] = round(delta.x * site.heading, 1)
    report["heading_x"] = round(heading, 3)
    return report


def through(player, site):
    world, pc, pawn = player
    gate = gate_at(world, site)
    point = gate.get_actor_location()
    inside = unreal.Vector(*site.arrival)
    if (pawn.get_actor_location() - inside).length2d() > 60:
        yield from walk(player, inside, f"{site.label} approach")
    require(pc.find_travel_exit() is None, f"{site.label} return prompt covers the inside landing")
    outside = point - unreal.Vector(site.heading * 179, 0, 0)
    report = yield from walk(player, outside, f"{site.label} outside apron", proximity=58)
    require((pawn.get_actor_location().x - point.x) * site.heading < -85,
            f"The player did not physically clear {site.label}")
    back = yield from walk(player, inside, f"{site.label} back inside")
    report["back_inside_cm"] = back["walk_cm"]
    return report


def discovery(player, entry):
    world, pc, _ = player
    marker, = [actor for actor in actors(world, "ABDiscoveryMarker")
               if str(actor.get_editor_property("discovery_id")) == entry]
    report = yield from walk(player, marker.get_actor_location(), entry, prompt=lambda: pc.find_discovery() == marker)
    require(pc.find_discovery() == marker and not pc.has_discovered(entry), f"Could not approach the new journal entry {entry}")
    count = pc.get_discovery_count()
    yield from tap(world, pc, "E")
    require(pc.is_journal_open() and str(pc.get_journal_selection()) == entry and pc.has_discovered(entry) and
            pc.get_discovery_count() == count + 1, f"The journal did not record {entry}")
    yield from tap(world, pc, "J")
    require(not pc.is_journal_open(), "The journal did not close after reading")
    return report


def play():
    market = yield from wait_until(lambda: get_player("L_RivetMarket"), 140, "Rivet Market did not start")
    world, pc, pawn = market
    require("UEDPIE_" in world.get_path_name(), "The Ironreach industry route needs genuine PIE")
    start = yield from check_arrival(world, pawn, "DefaultArrival")
    same_clock = clock(world)
    before = same_clock.get_hour()
    market_west = yield from through(market, MARKET_GATES[0])
    market_west["framing"] = yield from photo(market, "RivetMarketBrassportGate")
    worker = yield from discovery(market, MARKET_ACCOUNT_ID)
    worker["framing"] = yield from photo(market, "RivetMarketWorkersLane")
    outgoing = yield from depart(*market, MARKET_GATES[1].exit_id, "E")

    foundry = yield from wait_until(lambda: get_player("L_IronreachFoundry"), 140, "The foundry gate did not travel")
    world, pc, pawn = foundry
    outgoing["arrival"] = yield from arrival(foundry, FOUNDRY_GATES[0])
    outgoing["arrival"]["framing"] = yield from photo(foundry, "FoundryArrivalFromRivetMarket")
    require(clock(world) == same_clock and pc.has_discovered(MARKET_ACCOUNT_ID),
            "The foundry lost the workers' account or shared clock")
    loading_gate = yield from through(foundry, FOUNDRY_GATES[0])
    hall = yield from walk(foundry, unreal.Vector(*LOADING_DOOR), "foundry hall doorway")
    floor = yield from walk(foundry, unreal.Vector(*SHOP_FLOOR), "foundry shop floor")
    floor["framing"] = yield from photo(foundry, "IronreachFoundryShopFloor")
    yield from walk(foundry, unreal.Vector(*RAMP_FOOT), "catwalk ramp foot")
    catwalk = yield from walk(foundry, unreal.Vector(*CATWALK), "raised foundry catwalk")
    require(catwalk["nav_floor_z_cm"] - floor["nav_floor_z_cm"] > 255, "The player did not climb to the catwalk")
    pressure = yield from discovery(foundry, PRESSURE_REPORT_ID)
    pressure["framing"] = yield from photo(foundry, "IronreachFoundryPressureCatwalk")
    boiler = yield from through(foundry, FOUNDRY_GATES[1])
    boiler["framing"] = yield from photo(foundry, "IronreachFoundryBoilerGate")
    incoming = yield from depart(*foundry, FOUNDRY_GATES[0].exit_id, WEST)

    market = yield from wait_until(lambda: get_player("L_RivetMarket"), 140, "The foundry did not return to the market")
    world, pc, pawn = market
    incoming["arrival"] = yield from arrival(market, MARKET_GATES[1])
    incoming["arrival"]["framing"] = yield from photo(market, "RivetMarketArrivalFromFoundry")
    market_east = yield from through(market, MARKET_GATES[1])
    require(clock(world) == same_clock and same_clock.get_hour() > before and
            pc.has_discovered(MARKET_ACCOUNT_ID) and pc.has_discovered(PRESSURE_REPORT_ID),
            "The regional round trip lost the clock or one of the discovered notes")
    report = {"rendered": RENDERED, "market_start": start, "to_foundry": outgoing, "to_market": incoming,
              "gates": {"market_west": market_west, "market_east": market_east, "foundry_loading": loading_gate,
                        "foundry_boiler": boiler},
              "foundry": {"hall": hall, "floor": floor, "catwalk": catwalk},
              "worker_account": worker, "pressure_hold": pressure, "journal_preserved": True}
    (OUTPUT / "IronreachIndustryPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_IRONREACH_INDUSTRY_PIE_OK {report}")


def main():
    require(re.fullmatch(r"AetherboundIronreachIndustryPIE_[0-9a-f]{32}", SLOT),
            "Use a fresh AetherboundIronreachIndustryPIE GUID save slot")
    require(LEVELS.load_level(MARKET), "Could not open Rivet Market")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    OUTPUT.mkdir(parents=True, exist_ok=True)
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
