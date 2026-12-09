"""Editor helpers for commissioning reciprocal regional trailheads."""

import time

import unreal


CAPSULE_OFFSET = unreal.Vector(0, 0, 94)
NAV_EXTENT = unreal.Vector(55, 55, 175)
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
WORLDS = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)


def world_for(path):
    if not LEVELS.load_level(path):
        raise RuntimeError(f"Could not open {path}")
    return WORLDS.get_editor_world()


def ground(world, x, y, *, terrain_labels=(), top=2300, bottom=-700):
    ignored = []
    # The route uses terrain height even where foliage overhangs the trail.
    for _ in range(12):
        trace = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, top),
            unreal.Vector(x, y, bottom), unreal.TraceTypeQuery.ECC_VISIBILITY, True,
            ignored, unreal.DrawDebugTrace.NONE, True)
        if not trace:
            break
        data = trace.to_tuple()
        actor, position, normal = data[9], data[5], data[7]
        label = actor.get_actor_label().casefold() if actor else ""
        if (isinstance(actor, unreal.LandscapeProxy) or "landscapecomponent" in label or
                label in terrain_labels) and normal.z >= 0.82:
            return position
        if not actor:
            break
        ignored.append(actor)
    raise RuntimeError(f"No safe terrain at ({x}, {y})")


def place(actor_class, label, position, rotation):
    actor = next((item for item in ACTORS.get_all_level_actors() if item.get_actor_label() == label), None)
    if actor:
        actor.set_actor_location(position, False, True)
        actor.set_actor_rotation(rotation, True)
    else:
        actor = ACTORS.spawn_actor_from_class(actor_class, position, rotation)
        if not actor:
            raise RuntimeError(f"Could not place {label}")
        actor.set_actor_label(label)
    return actor


def tagged_start(label, tag, position, yaw):
    start = place(unreal.PlayerStart, label, position, unreal.Rotator(yaw=yaw))
    start.set_editor_property("player_start_tag", tag)
    return start


def waypost(label, text, at):
    wood = unreal.load_asset("/Game/Hearthvale/Meshes/Planks/SM_Beam_A_300")
    if not wood:
        raise RuntimeError("Could not load the Hearthvale trail marker beam")
    post = place(unreal.StaticMeshActor, f"{label} Post", at, unreal.Rotator(pitch=90))
    post.static_mesh_component.set_static_mesh(wood)
    post.static_mesh_component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(post.static_mesh_component, False)
    marker = place(unreal.TextRenderActor, f"{label} Sign", at + unreal.Vector(-15, 15, 267), unreal.Rotator(yaw=135))
    lettering = marker.get_editor_property("text_render")
    lettering.set_text(unreal.Text(text))
    lettering.set_world_size(34.0)
    lettering.set_text_render_color(unreal.Color(255, 236, 184, 255))


def map_label(label, display, position):
    marker = place(unreal.TextRenderActor, label, position + unreal.Vector(90, -90, 430),
                   unreal.Rotator(pitch=45, yaw=135))
    text = marker.get_editor_property("text_render")
    text.set_text(unreal.Text(display))
    text.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    text.set_world_size(105.0)
    text.set_text_render_color(unreal.Color(255, 246, 212, 255))


def travel_exit(label, exit_id, name, map_path, start_tag, position, sign_position=None):
    kind = unreal.load_class(None, "/Script/Aetherbound.ABTravelExit")
    target = ASSETS.load_asset(map_path)
    if not target:
        raise RuntimeError(f"Missing reciprocal level {map_path}")
    gate = place(kind, label, position + CAPSULE_OFFSET, unreal.Rotator())
    gate.set_editor_property("exit_id", exit_id)
    gate.set_editor_property("destination_name", unreal.Text(name))
    gate.set_editor_property("destination", target)
    gate.set_editor_property("destination_start", start_tag)
    if sign_position is not None:
        waypost(label, name, sign_position)
    return gate


def wait_for_navigation(world):
    limit = time.monotonic() + 90.0
    yield
    while unreal.NavigationSystemV1.is_navigation_being_built_or_locked(world):
        if time.monotonic() > limit:
            raise RuntimeError("Navigation did not finish")
        yield


def validate_route(world, initial, gate, arrival, *other_starts, save=True):
    projected = []
    for actor in (gate, initial, arrival, *other_starts):
        sample = actor.get_actor_location()
        nav_point = unreal.WBLevelTools.project_navigation_point(world, sample, NAV_EXTENT)
        if nav_point is None or (nav_point - sample).length2d() > 55:
            raise RuntimeError(f"{actor.get_actor_label()} is outside its walkable trail")
        projected.append(nav_point)
    for point in projected[1:]:
        path = unreal.WBLevelTools.find_navigation_path(world, point, projected[0])
        if not path or not path.is_valid() or path.is_partial():
            raise RuntimeError(f"A spawn cannot reach {gate.get_actor_label()}")
    if (gate.get_actor_location() - arrival.get_actor_location()).length2d() < 300:
        raise RuntimeError("The arrival is too close to the return exit")
    if save and not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {world.get_name()}")
    return {"exit_id": str(gate.get_editor_property("exit_id")),
            "exit_cm": [gate.get_actor_location().x, gate.get_actor_location().y, gate.get_actor_location().z],
            "arrival_tag": str(arrival.get_editor_property("player_start_tag")),
            "arrival_cm": [arrival.get_actor_location().x, arrival.get_actor_location().y, arrival.get_actor_location().z]}
