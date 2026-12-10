"""Walk to the fountain and verify the opening reunion through player input."""

import json
import os
from pathlib import Path
import re
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, actors, capture, get_player, require, tap, wait, wait_until


HOMETOWN = "/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown"
SHORT_MAP = "L_CoastalHometown"
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")
RELOAD = os.environ.get("AB_OPENING_GATHERING_PIE_RELOAD") == "1"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()
CAST = {"DragonMaster", "Armed Turtle", "Galan Monster", "Panda", "God Being"}


def run():
    world, pc, pawn = yield from wait_until(lambda: get_player(SHORT_MAP), 180, "The hometown did not start in PIE")
    require("UEDPIE_" in world.get_path_name(), "Expected the real hometown in PIE")
    scene, = actors(world, "ABOpeningGathering")
    require(scene.get_visible_cast_count() == 0, "Cutscene cast appeared in field exploration")

    if RELOAD:
        require(pc.has_completed_opening() and scene.is_completed(), "The save did not restore the gathering")
        require(not pc.is_field_selection_open() and not scene.is_open_for(pc) and not str(scene.get_prompt()),
                "The completed scene or starting selection reopened")
        unreal.log("AB_OPENING_GATHERING_RELOAD_OK")
        return

    yield from wait_until(pc.is_field_selection_open, 15, "Choose a field representative before the journey")
    for _ in range(3):
        yield from tap(world, pc, "Gamepad_DPad_Down")
    yield from tap(world, pc, "Enter")
    require(not pc.is_field_selection_open() and str(pc.get_field_representative()).casefold() == "panda",
            "Choosing Panda did not change the visible representative")
    require(not pc.has_completed_opening(), "The scene completed before the first interaction")

    nav = unreal.WBLevelTools
    extent = unreal.Vector(65, 65, 175)
    start = nav.project_navigation_point(world, pawn.get_actor_location(), extent)
    bounds = scene.get_editor_property("interaction_bounds")
    target = nav.project_navigation_point(world, bounds.get_world_location(), extent)
    require(start is not None and target is not None, "The walk to the fountain is off the navmesh")
    route = nav.find_navigation_path(pawn, start, target)
    require(route and route.is_valid() and not route.is_partial(), "The fountain is disconnected")
    unreal.AIHelperLibrary.simple_move_to_location(pc, target)
    yield from wait_until(lambda: pc.find_opening_gathering() == scene, 35, "The square's reunion prompt is unreachable")
    yield from tap(world, pc, "E")
    require(scene.is_open_for(pc) and scene.get_visible_cast_count() == 5 and pc.get_view_target() == scene,
            "All five warriors and the scene camera must appear during the reunion")
    position = pawn.get_actor_location()
    yield from tap(world, pc, "W")
    require((pawn.get_actor_location() - position).length() < 3.0, "Field movement continued during the cutscene")
    if RENDERED:
        yield from capture(world, pc, "CoastalHometownGathering.png")

    pages = []
    while scene.is_open_for(pc):
        require(len(pages) < 10, "The dialogue did not finish")
        pages.append({"speaker": str(scene.get_speaker()), "line": str(scene.get_line())})
        yield from tap(world, pc, "Gamepad_FaceButton_Left" if len(pages) % 2 else "E")
        yield from wait(world, 0.08)
    require({page["speaker"] for page in pages} == CAST, "A warrior missed their line")
    story = " ".join(page["line"].lower() for page in pages)
    for fragment in ("dark crescent", "every planet", "three days", "five generations", "raised", "road to elderboom"):
        require(fragment in story, f"The reunion did not cover {fragment}")
    require(pc.has_completed_opening() and scene.is_completed() and not str(scene.get_prompt()),
            "The scene was not completed and saved")
    require(scene.get_visible_cast_count() == 0 and pc.get_view_target() == pawn,
            "Field exploration did not regain its one visible warrior and camera")
    require(str(pc.get_field_representative()).casefold() == "panda", "The scene changed the representative")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0), "The isolated save was not written")
    yield from wait(world, 0.2)
    resume_position = pawn.get_actor_location()
    yield from tap(world, pc, "W")
    require((pawn.get_actor_location() - resume_position).length() > 5.0, "Field controls did not resume")
    report = {"walk_cm": route.get_path_length(), "cast": sorted(CAST), "pages": pages,
              "representative": str(pc.get_field_representative()), "completed": pc.has_completed_opening()}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "CoastalHometownGatheringPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_OPENING_GATHERING_PIE_OK")


def main():
    require(re.fullmatch(r"AetherboundOpeningGatheringPIE_[0-9a-f]{32}", SLOT),
            "Provide an isolated AB_BUILDING_PIE_SAVE_SLOT.")
    require(unreal.GameplayStatics.does_save_game_exist(SLOT, 0) == RELOAD,
            "Use a fresh slot for the opening and the same slot for its reload.")
    require(LEVELS.load_level(HOMETOWN), "Could not open the coastal hometown")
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
