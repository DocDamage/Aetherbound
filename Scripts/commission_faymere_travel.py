"""Author and validate the Whisperwood–Faymere trail in the local maps."""

import json
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import (ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, ground, place, tagged_start,
                                 travel_exit, validate_route, wait_for_navigation, world_for)

FOREST = "/Game/Aetherbound/World/Eldervale/Whisperwood/L_Whisperwood"
FAYMERE = "/Game/Aetherbound/World/Eldervale/Faymere/L_Faymere"
GAME_MODE = "/Game/Aetherbound/Local/BP_ElderboomGameMode"
FOREST_ARRIVAL = "Whisperwood.FromFaymere"
FAYMERE_ARRIVAL = "Faymere.FromWhisperwood"
TERRAIN = ("landscape", "landscape2")
ALDER_MATERIALS = "/Game/ElderBoomHollow/ElderBoomHollow/Materials"


def prepare_mesh(assets, mesh, walkable, alder_materials):
    dirty = False
    if walkable:
        body = mesh.get_editor_property("body_setup")
        if not body:
            raise RuntimeError(f"{mesh.get_name()} has no collision body")
        collision = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        if body.get_editor_property("collision_trace_flag") != collision:
            body.set_editor_property("collision_trace_flag", collision)
            dirty = True
        if not mesh.get_editor_property("has_navigation_data"):
            mesh.set_editor_property("has_navigation_data", True)
            dirty = True

    if alder_materials and mesh.get_name().casefold().startswith("sm_blackalder"):
        for slot, data in enumerate(mesh.get_editor_property("static_materials")):
            material = data.material_interface
            if not material or material.get_path_name().startswith(ALDER_MATERIALS):
                continue
            kind = next((kind for kind in alder_materials if kind.casefold() in material.get_name().casefold()), None)
            if kind:
                mesh.set_material(slot, alder_materials[kind])
                dirty = True
    if dirty and not assets.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Could not save {mesh.get_name()}")


def prepare_faymere_geometry():
    alder_materials = {kind: ASSETS.load_asset(f"{ALDER_MATERIALS}/MI_BlackAlder_{suffix}")
                       for kind, suffix in (("Trunk", "Trunk_02"), ("Tileable", "Tileable"),
                                            ("TwoSided", "TwoSided"), ("Decoration", "Decoration"))}
    if not all(alder_materials.values()):
        raise RuntimeError("Restore the Elderboom alder materials before commissioning Faymere")
    prepared = set()
    terrain_count = 0
    for actor in ACTORS.get_all_level_actors():
        for component in actor.get_components_by_class(unreal.StaticMeshComponent):
            mesh = component.get_editor_property("static_mesh")
            if not mesh:
                continue
            name = mesh.get_name().casefold()
            is_terrain = name in TERRAIN
            terrain_count += is_terrain
            is_alder = name.startswith("sm_blackalder")
            is_cover = name.startswith(("cimen", "sgyvb_tier", "xeoocabdw_tier", "s_crownbeard"))
            is_water = any(material and material.get_name() in ("M_Water_Ocean", "M_River")
                           for material in component.get_materials())
            is_structure = not is_water and any(part in name for part in ("wall", "gable", "roof", "baca"))
            walkable = is_terrain or is_structure or name.startswith(("floor_all", "object_2", "01_all"))
            if mesh.get_path_name() not in prepared:
                prepare_mesh(ASSETS, mesh, walkable, alder_materials)
                prepared.add(mesh.get_path_name())

            if walkable:
                component.set_collision_profile_name("BlockAll")
            elif is_cover or is_water or is_alder:
                component.set_collision_profile_name("NoCollision" if not is_alder else "OverlapAll")
            if is_cover:
                component.set_editor_property("cast_shadow", False)
            unreal.WBLevelTools.set_component_navigation(component, walkable)
            if is_structure or is_alder:
                tag = ("AB.Occlusion.Vegetation" if is_alder else
                       "AB.Occlusion.Roof" if "roof" in name or "gable" in name else "AB.Occlusion.Wall")
                tags = list(component.component_tags)
                if "AB.Occlusion.KeepVisible" not in tags:
                    if tag not in tags:
                        component.set_editor_property("component_tags", [*tags, tag])
                    unreal.WBLevelTools.set_camera_occlusion_trace(component, True)
    if terrain_count != 2:
        raise RuntimeError(f"Expected two imported riverbanks, found {terrain_count}")


def faymere_ground(world, point):
    return ground(world, *point, terrain_labels=TERRAIN, top=6200, bottom=-1000)


def commission_faymere():
    world = world_for(FAYMERE)
    mode = ASSETS.load_asset(GAME_MODE)
    world.get_world_settings().set_editor_property("default_game_mode", mode.generated_class())
    bounds_label = "Faymere River Village Navigation"
    needs_navigation = not any(actor.get_actor_label() == bounds_label for actor in ACTORS.get_all_level_actors())
    if needs_navigation:
        prepare_faymere_geometry()
        if not LEVELS.save_current_level():
            raise RuntimeError("Could not save Faymere collision")
        world = world_for(FAYMERE)
    yield

    at = unreal.Vector(0, 0, 1800)
    sun = place(unreal.DirectionalLight, "Faymere Morning Sun", at, unreal.Rotator(pitch=-37, yaw=-33))
    light = sun.get_editor_property("light_component")
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 4.2)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Faymere Skylight", at, unreal.Rotator())
    sky.get_editor_property("light_component").set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    place(unreal.SkyAtmosphere, "Faymere Atmosphere", unreal.Vector(0, 0, 0), unreal.Rotator())

    initial = tagged_start("Faymere Arrival", "DefaultArrival", faymere_ground(world, (-1100, 3500)) + CAPSULE_OFFSET, -90)
    arrival = tagged_start("Faymere Arrival from Whisperwood", FAYMERE_ARRIVAL,
                           faymere_ground(world, (-900, 4300)) + CAPSULE_OFFSET, -90)
    gate = travel_exit("Faymere Riverside Trail to Whisperwood", "faymere.to-whisperwood", "Whisperwood Forest",
                       FOREST, FOREST_ARRIVAL, faymere_ground(world, (-1700, 4500)),
                       faymere_ground(world, (-1900, 4500)))
    if needs_navigation:
        bounds = place(unreal.NavMeshBoundsVolume, bounds_label, at, unreal.Rotator())
        if not unreal.WBLevelTools.configure_navigation_volume(bounds, unreal.Vector(19000, 14800, 4400)):
            raise RuntimeError("Could not configure the Faymere navigation volume")
        yield from wait_for_navigation(world)
        count, projected = unreal.WBLevelTools.build_navigation_for_start(bounds, initial.get_actor_location())
        if not count or not projected:
            raise RuntimeError(f"Recast did not cover the Faymere arrival ({count} tiles)")
        unreal.log(f"Faymere navigation has {count} active tiles")
    return validate_route(world, initial, gate, arrival)


def commission_forest():
    world = world_for(FOREST)
    starts = {str(actor.get_editor_property("player_start_tag")): actor
              for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)}
    arrival = tagged_start("Whisperwood Arrival from Faymere", FOREST_ARRIVAL,
                           ground(world, -18300, -3700) + CAPSULE_OFFSET, 180)
    gate = travel_exit("Whisperwood Trail to Faymere", "whisperwood.to-faymere", "Faymere River Village",
                       FAYMERE, FAYMERE_ARRIVAL, ground(world, -17700, -3700), ground(world, -17700, -3100))
    yield
    return validate_route(world, starts["DefaultArrival"], gate, arrival, starts["Whisperwood.FromElderboom"])


def run():
    faymere = yield from commission_faymere()
    forest = yield from commission_forest()
    report = {"faymere": faymere, "whisperwood": forest}
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport" / "FaymereCommission.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_FAYMERE_COMMISSION_OK {report}")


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
    unreal.SystemLibrary.quit_editor()


unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = run()
handle = unreal.register_slate_post_tick_callback(tick)
