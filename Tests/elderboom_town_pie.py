"""Verify town-wide navigation and every authored building's entry and return in PIE."""

import json
import os
from pathlib import Path
import time
import traceback
import unreal


MAP = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
OUTPUT = Path(unreal.Paths.project_saved_dir()).resolve() / "FabImport"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def await_condition(condition, timeout, message):
    deadline = time.monotonic() + timeout
    while not condition():
        require(time.monotonic() < deadline, message)
        yield


def wait(world, seconds):
    end = unreal.GameplayStatics.get_time_seconds(world) + seconds
    yield from await_condition(lambda: unreal.GameplayStatics.get_time_seconds(world) >= end, 40,
                               "PIE stopped ticking")


def tap(world, pc, key):
    unreal.SystemLibrary.execute_console_command(world, f"Input.+key {key}", pc)
    yield from wait(world, 0.14)
    unreal.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)


def capture(world, pc, filename):
    if os.environ.get("AB_ELDERBOOM_SKIP_PREVIEWS") == "1":
        return
    path = (OUTPUT / filename).as_posix()
    unreal.SystemLibrary.execute_console_command(world, f'HighResShot 1280x720 filename="{path}"', pc)
    yield from wait(world, 0.7)


def verify_exterior_view(world, pc, pawn, label):
    yield from wait(world, 1.2)
    camera = unreal.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location()
    player = pawn.get_actor_location()
    distance = (camera - player).length()
    require(distance >= 625.0, f"{label} collapsed the camera to {distance:.1f} cm")
    for height in (28, 68):
        point = player + unreal.Vector(0, 0, height)
        ignored = [pawn]
        for _ in range(16):
            hit = unreal.SystemLibrary.line_trace_single(world, camera, point, unreal.TraceTypeQuery.ECC_VISIBILITY,
                                                        True, ignored, unreal.DrawDebugTrace.NONE, True)
            if not hit:
                break
            actor, component = hit.to_tuple()[9:11]
            require(actor and pc.is_component_hidden_from_camera(component),
                    f"{label} blocks the player behind {actor.get_actor_label() if actor else hit}")
            ignored.append(actor)
        else:
            raise AssertionError(f"{label} exceeded the sightline trace budget")
    return distance


def enter_room(world, pc, pawn, door, binding, *, verify_view=False):
    require(pawn.set_actor_location(door.get_actor_location(), False, True),
            f"Could not approach {door.get_actor_label()}")
    yield from wait(world, 0.2)
    require(pc.find_building_door() == door, f"{door.get_actor_label()} is outside interaction reach")
    name = str(door.get_editor_property("building_name"))
    require(str(pc.get_building_interaction_prompt()).endswith(f"Enter {name}"),
            f"The prompt did not identify {name}")
    distance = None
    if verify_view:
        distance = yield from verify_exterior_view(world, pc, pawn, door.get_actor_label())
    yield from tap(world, pc, binding)
    yield from await_condition(lambda: pawn.get_actor_location().x < -40000.0, 18,
                               f"{door.get_actor_label()} did not stream and enter its interior")
    yield from wait(world, 0.35)
    return distance


def walk_to_interaction(pawn, target, reached, name):
    deadline = time.monotonic() + 8
    while not reached():
        require(time.monotonic() < deadline, f"Could not reach {name}")
        delta = target - pawn.get_actor_location()
        delta.z = 0
        if delta.length() > 1.0:
            pawn.add_movement_input(delta / delta.length(), 1.0, False)
        yield


def only_lamp(world):
    lamp_class = unreal.load_class(None, "/Script/Aetherbound.ABRoomLamp")
    lamps = unreal.GameplayStatics.get_all_actors_of_class(world, lamp_class)
    require(len(lamps) == 1, f"Expected one lamp in the loaded interior, got {len(lamps)}")
    return lamps[0]


def play():
    yield from await_condition(lambda: WORLDS.get_game_world()
                               and unreal.GameplayStatics.get_player_pawn(WORLDS.get_game_world(), 0),
                               140, "The Elderboom PIE world did not load")
    world = WORLDS.get_game_world()
    pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
    pc = unreal.GameplayStatics.get_player_controller(world, 0)
    movement = pawn.get_editor_property("character_movement")
    interaction_class = unreal.load_class(None, "/Script/AdvancedInteractionSystem.InteractionComponent")
    interaction = pawn.get_component_by_class(interaction_class)
    require(interaction is not None, "The field pawn did not create the plugin interaction component")
    door_class = unreal.load_class(None, "/Script/Aetherbound.ABBuildingDoor")
    manifest = json.loads((OUTPUT / "ElderboomBuildingManifest.json").read_text(encoding="utf-8"))
    expected = {f"elderboom.{entry['id']}": entry for entry in manifest}
    require(len(expected) >= 20 and all(row["status"] == "authored" for row in expected.values()),
            "The complete town building roster has not been commissioned")
    doors = unreal.GameplayStatics.get_all_actors_of_class(world, door_class)
    actual = {str(door.get_editor_property("building_id")): door for door in doors}
    require(len(doors) == len(expected) and actual.keys() == expected.keys(),
            f"The running map has {len(doors)} doors for {len(expected)} declared buildings")

    if os.environ.get("AB_ELDERBOOM_VERIFY_BUILDING_SAVES") == "1":
        missing = [key for key in expected if not pc.has_visited_building(key)]
        require(not missing, f"Visit state did not survive PIE restart for {missing}")
        yield from enter_room(world, pc, pawn, actual["elderboom.brewhouse"], "E")
        require(only_lamp(world).is_lit(), "The brewhouse inherited the inn's lamp state")
        exits = [door for door in unreal.GameplayStatics.get_all_actors_of_class(world, door_class)
                 if door.get_editor_property("interior_exit")]
        require(len(exits) == 1, "The brewhouse exit did not load")
        yield from walk_to_interaction(pawn, exits[0].get_actor_location(), lambda: pc.find_building_door() == exits[0],
                                       "the brewhouse exit")
        yield from tap(world, pc, "E")
        yield from await_condition(
            lambda: len(unreal.GameplayStatics.get_all_actors_of_class(world, door_class)) == len(doors),
            8, "The brewhouse did not unload")
        yield from enter_room(world, pc, pawn, actual["elderboom.inn"], "E")
        require(not only_lamp(world).is_lit(), "The inn lamp relit after the game restarted")
        unreal.log(f"AB_ELDERBOOM_BUILDING_SAVE_OK {len(expected)} buildings")
        return

    require(not str(pc.get_building_interaction_prompt()), "A distant building offers an interaction at Player Start")
    inn = actual["elderboom.inn"]
    origin = pawn.get_actor_location()
    pawn.set_actor_location(inn.get_actor_location(), False, True)
    yield from await_condition(lambda: interaction.get_editor_property("current_interactable_actor") == inn, 5,
                               "The plugin's automatic scan did not acquire the inn entrance")
    yield from capture(world, pc, "ElderboomInnInteraction.png")
    pawn.set_actor_location(origin, False, True)
    yield from await_condition(lambda: not interaction.get_editor_property("current_interactable_actor"), 5,
                               "The plugin held onto the inn after leaving its reach")
    yield from tap(world, pc, "E")
    require(not pc.has_visited_building("elderboom.inn") and pawn.get_actor_location().x > -10000.0,
            "The out-of-range inn entered or marked itself visited")
    unreal.log("AB_ELDERBOOM_INTERACTION_FOCUS_OK inn acquired and cleared by the plugin")

    terrain = set()
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor):
        mesh = actor.static_mesh_component.get_editor_property("static_mesh")
        if mesh and mesh.get_name().casefold().startswith("landscapecomponent"):
            terrain.add(actor.get_path_name())
    require(len(terrain) == 64, f"Expected all 64 source terrain tiles, got {len(terrain)}")
    nav = unreal.WBLevelTools
    start = nav.project_navigation_point(world, pawn.get_actor_location(), unreal.Vector(65, 65, 180))
    require(start is not None, "The town Player Start has no navigation")

    paths = {}
    for key, door in actual.items():
        surface = nav.project_navigation_point(world, door.get_actor_location(), unreal.Vector(50, 50, 150))
        require(surface is not None, f"{key} has no walkable approach")
        path = nav.find_navigation_path(pawn, start, surface)
        require(path and path.is_valid() and not path.is_partial(), f"{key} is disconnected from the arrival")
        paths[key] = surface, path.get_path_length()

    farthest = max(paths, key=lambda key: paths[key][1])
    target, distance = paths[farthest]
    require(distance >= 3500, f"The farthest building is only {distance:.0f} cm away")
    unreal.AIHelperLibrary.simple_move_to_location(pc, target)
    yield from await_condition(lambda: (pawn.get_actor_location() - target).length2d() <= 60,
                               55, f"The pawn could not follow the full route to {farthest}")
    require(movement.is_moving_on_ground(), "The pawn left the ground at the end of the town route")
    pc.stop_movement()
    yield from wait(world, 1.2)
    camera = unreal.GameplayStatics.get_player_camera_manager(world, 0)
    camera_distance = (camera.get_camera_location() - pawn.get_actor_location()).length()
    require(camera_distance >= 700.0, f"The orchard framing collapsed to {camera_distance:.1f} cm")
    yield from capture(world, pc, "ElderboomTownRoute.png")

    visited = []
    for index, (key, door) in enumerate(sorted(actual.items())):
        key_binding = "E" if index % 2 == 0 else "Gamepad_FaceButton_Left"
        approach_view = yield from enter_room(world, pc, pawn, door, key_binding, verify_view=True)
        require(movement.is_moving_on_ground(), f"{key} has an unsafe interior spawn")
        require(pc.has_visited_building(key), f"{key} visit state was not recorded")
        inside = [candidate for candidate in unreal.GameplayStatics.get_all_actors_of_class(world, door_class)
                  if candidate.get_editor_property("interior_exit")]
        require(len(inside) == 1, f"{key} expected one loaded exit, got {len(inside)}")
        exit_door = inside[0]
        room = expected[key]["room"]
        layout = expected[key].get("layout", room)
        require(f"L_Elderboom{layout}_LevelInstance" in exit_door.get_outer().get_path_name(),
                f"{key} did not stream its assigned layout {layout}")
        room_actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
        furnishings = [actor for actor in room_actors if actor.get_outer() == exit_door.get_outer()
                       and actor.get_actor_label().startswith("Furnishing ")]
        require(len(furnishings) >= 6, f"{key} was not furnished")
        if key in {"elderboom.chapel", "elderboom.herbalist", "elderboom.rowan-cottage"}:
            yield from capture(world, pc, f"ElderboomInterior{room}.png")

        lamp = only_lamp(world)
        if key == "elderboom.inn":
            yield from walk_to_interaction(pawn, lamp.get_actor_location(), lambda: pc.find_interior_lamp() == lamp,
                                           "the inn lamp")
            if not lamp.is_lit():
                yield from tap(world, pc, key_binding)
            require(lamp.is_lit(), "The inn lamp did not light")
            require(str(pc.get_building_interaction_prompt()).endswith("Extinguish lamp"),
                    "The lit lamp's prompt does not offer to extinguish it")
            yield from capture(world, pc, "ElderboomInteriorTavern.png")
            yield from tap(world, pc, key_binding)
            require(not lamp.is_lit(), "The inn lamp did not extinguish")
            require(str(pc.get_building_interaction_prompt()).endswith("Light lamp"),
                    "The extinguished lamp's prompt did not update after the interaction")
        yield from walk_to_interaction(pawn, exit_door.get_actor_location(),
                                       lambda: pc.find_building_door() == exit_door, f"the exit for {key}")
        require(str(pc.get_building_interaction_prompt()).endswith("Leave"), f"{key} did not show the exit prompt")
        yield from tap(world, pc, key_binding)
        yield from await_condition(lambda: pawn.get_actor_location().x > -10000.0, 8,
                                   f"{key} did not return to the exterior door")
        arrival = door.get_editor_property("arrival_point").get_world_location()
        yield from wait(world, 0.25)
        require((pawn.get_actor_location() - arrival).length2d() <= 48 and movement.is_moving_on_ground(),
                f"{key} has an unsafe return point")
        return_view = yield from verify_exterior_view(world, pc, pawn, f"{key} return")
        yield from await_condition(
            lambda: len(unreal.GameplayStatics.get_all_actors_of_class(world, door_class)) == len(doors),
            8, f"{key} interior stayed loaded after exiting")
        visited.append({"id": key, "interior": room, "layout": layout, "furnishings": len(furnishings),
                        "path_cm": paths[key][1], "entry_input": key_binding, "safe_return": True,
                        "approach_camera_distance_cm": approach_view, "return_camera_distance_cm": return_view})
        unreal.log(f"AB_ELDERBOOM_BUILDING_PIE_OK {key}")

    report = {"terrain_tiles": len(terrain), "longest_walk_building": farthest, "longest_walk_cm": distance,
              "orchard_camera_distance_cm": camera_distance,
              "buildings": visited}
    (OUTPUT / "ElderboomTownPIE.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_ELDERBOOM_TOWN_PIE_OK {len(visited)} buildings")


def tick(_delta):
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


if not LEVELS.load_level(MAP):
    raise RuntimeError(f"Could not load {MAP}")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
