"""Create, undo, redo, save and play a reciprocal route using World Builder's authoring API."""

import json
from pathlib import Path
import sys
import traceback
import uuid

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, WORLDS, actors, check_arrival, depart, get_player, require, wait,
                               wait_until)

ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
EDITOR_ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
TRAILHEADS = unreal.WBTrailheadTools
NAV = unreal.WBLevelTools
HOME = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
FIXTURE = f"/Game/Aetherbound/World/Eldervale/Elderboom/WBTrailheadTest_{uuid.uuid4().hex}"
FIRST = f"{FIXTURE}/L_TrailheadA"
SECOND = f"{FIXTURE}/L_TrailheadB"
ROUTE_ID = "automation"


def succeeded(error, message):
    require(not str(error), f"{message}. {error}")


def save_fixture(path):
    require(LEVELS.new_level(path, False), f"Could not create {path}")
    yield
    world = WORLDS.get_editor_world()
    mode = unreal.load_class(None, "/Script/Aetherbound.ABExplorationMode")
    world.get_world_settings().set_editor_property("default_game_mode", mode)
    # The blank template may include a default Player Start.
    for actor in EDITOR_ACTORS.get_all_level_actors():
        if isinstance(actor, unreal.PlayerStart):
            EDITOR_ACTORS.destroy_actor(actor)
    floor = EDITOR_ACTORS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -50))
    mesh = floor.static_mesh_component
    mesh.set_static_mesh(ASSETS.load_asset("/Engine/BasicShapes/Cube"))
    mesh.set_collision_profile_name("BlockAll")
    floor.set_actor_location(unreal.Vector(0, 0, -50), False, True)
    floor.set_actor_scale3d(unreal.Vector(30, 30, 1))
    NAV.set_component_navigation(mesh, True)
    start = EDITOR_ACTORS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(-1080, 0, 94))
    start.set_editor_property("player_start_tag", "DefaultArrival")
    bounds = EDITOR_ACTORS.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(0, 0, 200))
    require(NAV.configure_navigation_volume(bounds, unreal.Vector(2800, 2800, 650)), "Could not fit fixture Recast bounds")
    yield
    yield from wait_until(lambda: not unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world),
                          30, "Fixture navigation stayed locked")
    tiles, projected = NAV.build_navigation_for_start(bounds, start.get_actor_location())
    require(tiles > 0 and projected, "The fixture navmesh did not contain its start")
    require(LEVELS.save_current_level(), f"Could not save navigation for {path}")


def endpoint(path, name, y):
    draft = unreal.WBTrailheadEndpoint()
    draft.set_editor_property("map", ASSETS.load_asset(path))
    draft.set_editor_property("name", unreal.Text(name))
    draft.set_editor_property("arrival", unreal.Vector(-680, y, 94))
    draft.set_editor_property("departure", unreal.Vector(665, y, 94))
    return draft


def pair_state(drafts, exists):
    for index, draft in enumerate(drafts):
        side = "ab"[index]
        suffix = "ab"[1 - index]
        world = draft.get_editor_property("map")
        exits = [item for item in actors(world, "ABTravelExit")
                 if str(item.get_editor_property("exit_id")) == f"trailhead.{ROUTE_ID}.exit.{side}"]
        starts = [item for item in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
                  if str(item.get_editor_property("player_start_tag")) == f"trailhead.{ROUTE_ID}.arrival.{side}"]
        require(len(exits) == int(exists) and len(starts) == int(exists),
                f"End {side.upper()} did not have the expected actor count: {len(exits)} departures, {len(starts)} arrivals")
        if exists:
            require(str(exits[0].get_editor_property("destination_start")) == f"trailhead.{ROUTE_ID}.arrival.{suffix}",
                    "The new exit points to the wrong return tag")
            require(exits[0].get_editor_property("destination") == drafts[1 - index].get_editor_property("map"),
                    "The new exit points to the wrong map")


def author():
    yield from save_fixture(FIRST)
    first = endpoint(FIRST, "Trailhead A", 110)
    error, staged_first = TRAILHEADS.stage_trailhead_endpoint(first)
    succeeded(error, "Could not validate end A in its open map")
    yield from save_fixture(SECOND)
    second = endpoint(SECOND, "Trailhead B", -110)
    error, staged_second = TRAILHEADS.stage_trailhead_endpoint(second)
    succeeded(error, "Could not validate end B in its open map")
    drafts = [first, second]
    # End A was reloaded as an inactive package when opening B.
    first.set_editor_property("map", ASSETS.load_asset(FIRST))
    staged = [staged_first, staged_second]
    error, first_preview, second_preview = TRAILHEADS.preview_trailhead_pair(*drafts, *staged, ROUTE_ID)
    succeeded(error, "Preview rejected the two walkable maps")
    distances = [preview.get_editor_property("distance_cm") for preview in (first_preview, second_preview)]
    require(all(1300 < length < 1400 for length in distances), f"Wrong preview distances: {distances}")
    pair_state(drafts, False)

    point = drafts[0].get_editor_property("arrival")
    old_arrival = unreal.Vector(point.x, point.y, point.z)
    drafts[0].set_editor_property("arrival", old_arrival + unreal.Vector(10, 0, 0))
    error = TRAILHEADS.create_trailhead_pair(*drafts, *staged, ROUTE_ID)
    require("validate this end" in str(error), f"The altered point reused an earlier validation: {error}")
    pair_state(drafts, False)
    drafts[0].set_editor_property("arrival", old_arrival)

    point = drafts[1].get_editor_property("arrival")
    good = unreal.Vector(point.x, point.y, point.z)
    drafts[1].set_editor_property("arrival", unreal.Vector(18000, -20000, 94))
    error = TRAILHEADS.create_trailhead_pair(*drafts, *staged, ROUTE_ID)
    require("Recast" in str(error), f"The bad arrival was not rejected by Recast: {error}")
    pair_state(drafts, False)
    drafts[1].set_editor_property("arrival", good)

    succeeded(TRAILHEADS.create_trailhead_pair(*drafts, *staged, ROUTE_ID), "Could not create the reciprocal pair")
    pair_state(drafts, True)
    succeeded(TRAILHEADS.save_trailhead_maps(*drafts, ROUTE_ID), "Could not save both trailhead maps")
    error = TRAILHEADS.create_trailhead_pair(*drafts, *staged, ROUTE_ID)
    require("already" in str(error), f"Duplicate creation was not rejected: {error}")
    pair_state(drafts, True)

    editor_world = WORLDS.get_editor_world()
    unreal.SystemLibrary.execute_console_command(editor_world, "TRANSACTION UNDO")
    yield
    pair_state(drafts, False)
    unreal.SystemLibrary.execute_console_command(editor_world, "TRANSACTION REDO")
    yield
    pair_state(drafts, True)
    succeeded(TRAILHEADS.save_trailhead_maps(*drafts, ROUTE_ID), "Could not save both trailhead maps")
    require(all(ASSETS.does_asset_exist(path) for path in (FIRST, SECOND)), "A saved fixture map is missing")
    return distances


def play():
    distances = yield from author()
    require(LEVELS.load_level(FIRST), "Could not reopen the first saved map")
    yield
    LEVELS.editor_request_begin_play()
    first = yield from wait_until(lambda: get_player("L_TrailheadA"), 60, "PIE did not open end A")
    yield from check_arrival(first[0], first[2], "DefaultArrival")
    outbound = yield from depart(*first, f"trailhead.{ROUTE_ID}.exit.a", "E")
    second = yield from wait_until(lambda: get_player("L_TrailheadB"), 45, "End A did not travel to end B")
    outbound.update((yield from check_arrival(second[0], second[2], f"trailhead.{ROUTE_ID}.arrival.b")))
    inbound = yield from depart(*second, f"trailhead.{ROUTE_ID}.exit.b", "Gamepad_FaceButton_Left")
    returned = yield from wait_until(lambda: get_player("L_TrailheadA"), 45, "End B did not travel back to end A")
    inbound.update((yield from check_arrival(returned[0], returned[2], f"trailhead.{ROUTE_ID}.arrival.a")))
    report = {"preview_cm": distances, "one_undo_and_redo_for_both_maps": True, "rejected_off_mesh_arrival": True,
              "saved_both_maps": True, "outbound": outbound, "return": inbound}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "TrailheadEditorPIE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_TRAILHEAD_EDITOR_PIE_OK {report}")

    LEVELS.editor_request_end_play()
    yield from wait_until(lambda: not WORLDS.get_game_world(), 30, "PIE did not end before fixture cleanup")
    require(LEVELS.load_level(HOME), "Could not return to the normal editor map")
    yield
    if not ASSETS.delete_directory(FIXTURE):
        unreal.log_warning(f"Could not remove the isolated World Builder test fixture at {FIXTURE}")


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
        LEVELS.editor_request_end_play()
    unreal.unregister_slate_post_tick_callback(handle)
    unreal.SystemLibrary.quit_editor()


unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
