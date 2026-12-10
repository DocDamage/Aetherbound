"""Walk the coastal square, boardwalk and reciprocal Elderboom road in PIE."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (
    LEVELS, OUTPUT, actors, camera_framing, capture, check_arrival, depart, get_player, require, tap, wait,
    wait_until,
)
from commission_coastal_hometown import HOMETOWN, MEETING, PIER

RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
WEST = "Gamepad_FaceButton_Left"


def walk(player, xyz):
    world, pc, pawn = player
    navigation = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 180)
    start = navigation.project_navigation_point(world, pawn.get_actor_location(), extent)
    finish = navigation.project_navigation_point(world, unreal.Vector(*xyz), extent)
    require(start is not None and finish is not None, f"No navigable shoreline approach to {xyz}")
    path = navigation.find_navigation_path(pawn, start, finish)
    require(path and path.is_valid() and not path.is_partial(), f"Disconnected hometown point {xyz}")
    unreal.AIHelperLibrary.simple_move_to_location(pc, finish)
    yield from wait_until(lambda: (pawn.get_actor_location()-finish).length2d() < 105, 45,
                          f"Pawn stopped before reaching {finish}")
    pc.stop_movement()
    movement = pawn.get_editor_property("character_movement")
    movement.stop_movement_immediately()
    yield from wait(world, 0.35)
    require(movement.is_moving_on_ground(), f"Pawn is airborne at {xyz}")
    return round(path.get_path_length(), 1)


def play():
    player = yield from wait_until(lambda: get_player("L_CoastalHometown"), 180,
                                  "Hometown did not start in PIE")
    world, pc, pawn = player
    require("UEDPIE_" in world.get_path_name(), "Expected real PIE world")
    initial = yield from check_arrival(world, pawn, "DefaultArrival")
    yield from wait_until(pc.is_field_selection_open, 15, "Expected to choose a field representative")
    yield from tap(world, pc, "Down")
    yield from tap(world, pc, "Enter")
    representative = pc.get_field_representative()
    require(str(representative) == "ArmedTurtle" and not pc.is_field_selection_open(),
            "The field representative did not confirm")
    gate, = [exit_actor for exit_actor in actors(world, "ABTravelExit")
             if str(exit_actor.get_editor_property("exit_id")) == "hometown.to-elderboom"]
    departure = gate.get_actor_location()
    yield from walk(player, (departure.x, departure.y, departure.z))
    require(pc.find_travel_exit() == gate and not pc.has_completed_opening(),
            "Expected the locked inland departure before the reunion")
    yield from tap(world, pc, "E")
    yield from wait(world, 0.4)
    require(get_player("L_CoastalHometown") and not pc.has_completed_opening(),
            "The inland road opened before the reunion")
    unreal.log("AB_HOMETOWN_GATE_LOCKED_BEFORE_REUNION")
    scene, = actors(world, "ABOpeningGathering")
    interaction = scene.get_editor_property("interaction_bounds").get_world_location()
    yield from walk(player, (interaction.x, interaction.y, interaction.z))
    require(pc.find_opening_gathering() == scene, "The reunion prompt was unavailable at the square")
    yield from tap(world, pc, "E")
    require(scene.is_open_for(pc), "The reunion did not start")
    pages = 0
    while scene.is_open_for(pc):
        require(pages < 10, "The reunion did not finish")
        pages += 1
        # Both keys share the same Enhanced Input action, which needs a released frame.
        yield from wait(world, 0.08)
        yield from tap(world, pc, WEST if pages % 2 else "E")
    require(pc.has_completed_opening(), "The completed reunion did not unlock the town's road")
    meeting_distance = yield from walk(player, MEETING)
    meeting_framing = camera_framing(world, pawn, "fountain square", height_range=(10, 46))
    if RENDERED:
        yield from capture(world, pc, "HometownFountainSquare.png")
    pier_distance = yield from walk(player, PIER)
    pier_framing = camera_framing(world, pawn, "pier", height_range=(10, 48))
    if RENDERED:
        yield from capture(world, pc, "HometownHarbor.png")

    out = yield from depart(world, pc, pawn, "hometown.to-elderboom", "E")
    town = yield from wait_until(lambda: get_player("L_Elderboom"), 150, "Road did not travel to Elderboom")
    out.update((yield from check_arrival(town[0], town[2], "Elderboom.FromHometown")))
    require(town[1].get_field_representative() == representative, "Travel to Elderboom changed the appearance")
    if RENDERED:
        yield from capture(town[0], town[1], "ElderboomFromHometown.png")
    back = yield from depart(*town, "elderboom.to-hometown", WEST)
    require(300 <= back["approach_cm"] <= 1000, "Elderboom return needs a direct 3–10 m street approach")
    returned = yield from wait_until(lambda: get_player("L_CoastalHometown"), 150,
                                    "Road did not return to the hometown")
    back.update((yield from check_arrival(returned[0], returned[2], "Hometown.FromElderboom")))
    require(returned[1].get_field_representative() == representative and returned[1].has_completed_opening()
            and not returned[1].is_field_selection_open(), "Hometown return restarted the opening")
    report = {"rendered": RENDERED, "start": initial, "representative": str(representative),
              "departure_locked_before_reunion": True,
              "fountain": {"walk_cm": meeting_distance, **meeting_framing},
              "pier": {"walk_cm": pier_distance, **pier_framing},
              "outbound": out, "inbound": back}
    (OUTPUT / "CoastalHometownPIE.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_HOMETOWN_PIE_OK {report}")


def main():
    require(LEVELS.load_level(HOMETOWN), "Could not open hometown")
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
