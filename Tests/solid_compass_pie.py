"""Verify Solid Compass widgets, route inputs and map travel on the Tidebreak coast."""

import json
import os
from pathlib import Path
import shutil
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, actors, check_arrival, command, depart, get_player, require, tap, wait_until


MAP = "/Game/Aetherbound/World/Tidebreak/SaltwindApproach/L_SaltwindApproach"
WEST = "saltwind-approach.to-estuary-watch"
EAST = "saltwind-approach.to-driftmarket"
NO_PLUGIN = os.environ.get("AB_COMPASS_WITHOUT_PLUGIN") == "1"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def widgets(name, *, in_viewport=False):
    kind = unreal.load_class(None, f"/SolidCompassSystem/Wdgets/{name}.{name}_C")
    require(kind, f"The installed plugin did not load {name}")
    return [widget for widget in unreal.ObjectIterator(kind) if not widget.get_name().startswith("Default__")
            and (not in_viewport or widget.is_in_viewport())]


def capture_compass(world, pc):
    screenshots = Path(unreal.Paths.screen_shot_dir())
    existing = set(screenshots.glob("*.png"))
    command(world, pc, "Shot ShowUI")
    screenshot = yield from wait_until(lambda: next(iter(set(screenshots.glob("*.png")) - existing), None),
                                       15, "The game viewport did not save the compass screenshot")
    shutil.copyfile(screenshot, OUTPUT / "SolidCompassTidebreak.png")


def run():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_SaltwindApproach"), 100, "Saltwind did not open")
    yield from check_arrival(world, pawn, "DefaultArrival")
    if NO_PLUGIN:
        yield from tap(world, pc, "P")
        require(not pc.is_compass_visible() and str(pc.get_route_ping_id()) == "None", "Missing plugin changed field input")
        require(pawn.get_editor_property("character_movement").is_moving_on_ground(), "Missing plugin disturbed exploration")
        unreal.log("AB_SOLID_COMPASS_OPTIONAL_OK")
        return

    yield from wait_until(pc.is_compass_visible, 8, "Solid Compass did not enter the viewport")
    require(len(widgets("WBP_CompassWidget", in_viewport=True)) == 1, "Expected exactly one vendor compass widget")
    yield from tap(world, pc, "P")
    require(str(pc.get_route_ping_id()) == WEST, "P did not mark the nearest walkable route to Estuary Watch")
    require(len(widgets("WBP_BarIndicatorWidgetWidget")) == 1, "The vendor bar did not create a route indicator")
    require(len(widgets("WBP_ScreenSpaceIndicatorWidget")) == 1, "The vendor HUD did not create a screen ping")
    if RENDERED:
        yield from capture_compass(world, pc)

    yield from tap(world, pc, "J")
    require(pc.is_journal_open() and not pc.is_compass_visible(), "Opening the journal did not hide the compass")
    yield from tap(world, pc, "P")
    require(str(pc.get_route_ping_id()) == WEST, "The journal accepted a route input")
    yield from tap(world, pc, "J")
    require(pc.is_compass_visible() and str(pc.get_route_ping_id()) == WEST, "Closing the journal lost the active ping")
    yield from tap(world, pc, "Gamepad_LeftTrigger")
    require(str(pc.get_route_ping_id()) == "None", "Left trigger did not clear the route")
    yield from tap(world, pc, "Gamepad_LeftTrigger")
    require(str(pc.get_route_ping_id()) == WEST, "Left trigger did not mark the route")

    exit_actor, = [item for item in actors(world, "ABTravelExit") if str(item.get_editor_property("exit_id")) == WEST]
    previous_lock = exit_actor.get_editor_property("required_discovery")
    exit_actor.set_editor_property("required_discovery", unreal.Name("Test.Compass.RouteLock"))
    yield from wait_until(lambda: str(pc.get_route_ping_id()) == "None", 5, "A route lock did not clear the active ping")
    yield from tap(world, pc, "P")
    require(str(pc.get_route_ping_id()) == EAST, "The compass did not skip the locked route")
    yield from tap(world, pc, "P")
    exit_actor.set_editor_property("required_discovery", previous_lock)
    yield from tap(world, pc, "P")
    require(str(pc.get_route_ping_id()) == WEST, "The released route was not available for marking")
    travel = yield from depart(world, pc, pawn, WEST, "E")
    estuary = yield from wait_until(lambda: get_player("L_EstuaryWatch"), 100, "The marked route did not open")
    world, pc, pawn = estuary
    arrival = yield from check_arrival(world, pawn, "EstuaryWatch.FromSaltwindApproach")
    require(pc.is_compass_visible() and str(pc.get_route_ping_id()) == "None" and
            len(widgets("WBP_CompassWidget", in_viewport=True)) == 1, "Travel carried the old ping or duplicated the compass")
    report = {"keyboard": "P", "gamepad": "Left Trigger", "bar_widget": True, "screen_widget": True,
              "journal_visibility": True, "route_lock": True, "travel": travel, "arrival": arrival}
    (OUTPUT / "SolidCompassPIE.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log(f"AB_SOLID_COMPASS_PIE_OK {report}")


def main():
    require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "").startswith("AetherboundSolidCompassPIE_"),
            "Use an isolated Solid Compass test save")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    require(LEVELS.load_level(MAP), "Could not load the Solid Compass test level")
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = run()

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
