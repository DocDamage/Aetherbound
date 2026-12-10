"""Place the Silent Watch quest, the Hollow Sentinel, and the Ward Stair."""

import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_eldervale_discoveries import KEEP, at_start, native_actors
from commission_forgotten_catacombs import CATACOMBS, CROWNFALL, asset, block, prop, sign
from regional_trailheads import ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit, world_for

REQUEST = (1930, 865, 0)
WARD = (3280, 120, -360)
CHECKPOINT = (2260, 0, -360)
STAIR = (3225, 1095, -360)
WARD_EXIT = "catacombs.ward-stair"
LOCAL = "/Game/Aetherbound/Local/CatacombsQuest"


def project(world, position):
    sample = unreal.Vector(*position) if isinstance(position, tuple) else position
    point = unreal.WBLevelTools.project_navigation_point(world, sample, unreal.Vector(70, 70, 150))
    if point is None or (point - sample).length2d() > 65 or abs(point.z - sample.z) > 32:
        raise RuntimeError(f"Position is outside its authored walkable floor near {sample}")
    return point


def verify_path(world, origin, target):
    path = unreal.WBLevelTools.find_navigation_path(world, origin, target)
    if not path or not path.is_valid() or path.is_partial():
        raise RuntimeError(f"No walkable route from {origin} to {target}")
    return round(path.get_path_length(), 2)


def ring_material():
    saved = f"{LOCAL}/M_WardPulse"
    if ASSETS.does_asset_exist(saved):
        return asset(saved)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    material = tools.create_asset("M_WardPulse", LOCAL, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    edit = unreal.MaterialEditingLibrary

    def node(kind, x, y, **properties):
        result = edit.create_material_expression(material, kind, x, y)
        for name, value in properties.items():
            result.set_editor_property(name, value)
        return result

    uv = node(unreal.MaterialExpressionTextureCoordinate, -1000, 210)
    center = node(unreal.MaterialExpressionConstant2Vector, -1000, 345, r=0.5, g=0.5)
    distance = node(unreal.MaterialExpressionDistance, -790, 240)
    radius = node(unreal.MaterialExpressionSubtract, -625, 240, const_b=0.46)
    band = node(unreal.MaterialExpressionAbs, -455, 240)
    width = node(unreal.MaterialExpressionSubtract, -315, 240, const_a=0.020)
    mask = node(unreal.MaterialExpressionMultiply, -145, 240, const_b=100.0)
    glow = node(unreal.MaterialExpressionVectorParameter, -145, -20, parameter_name="Glow",
                default_value=unreal.LinearColor(2.0, 0.44, 0.055))
    for source, target, slot in (
        (uv, distance, "A"), (center, distance, "B"), (distance, radius, "A"),
        (radius, band, ""), (band, width, "B"), (width, mask, "A"),
    ):
        if not edit.connect_material_expressions(source, "", target, slot):
            raise RuntimeError(f"Could not connect the pulse material input {slot}")
    edit.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    edit.connect_material_property(mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    edit.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, False):
        raise RuntimeError("Could not save the ward pulse material")
    return material


def build_archive(world):
    point = project(world, REQUEST)
    distance = verify_path(world, project(world, at_start("DefaultArrival") - CAPSULE_OFFSET), point)
    entry, = native_actors("ABDiscoveryMarker")
    if (point - entry.get_actor_location()).length2d() < 355:
        raise RuntimeError("The archive request overlaps the Garrison Roll")
    kind = unreal.load_class(None, "/Script/Aetherbound.ABCatacombsArchive")
    place(kind, "Archivist's Request", point + CAPSULE_OFFSET, unreal.Rotator())
    wood = asset("/Game/Hearthvale/Material/Instances/MI_WoodPlanks_A_Dark")
    cube = asset("/Engine/BasicShapes/Cube")
    block("Archive Request Reading Stand", cube, wood, (point.x, point.y + 104, 43), (75, 48, 86), collision=False)
    prop("Archive Request Letter", asset("/Game/Hearthvale/Meshes/Details/SM_Paper_Pin_A"),
         (point.x, point.y + 101, 86), 8)
    sign("Archive Request Sign", "Archivist's request", (point.x, point.y + 98, 144), yaw=105, size=22)
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the Royal Archive request")
    return {"request_floor_cm": [point.x, point.y, point.z], "walk_from_default_cm": distance}


def build_catacombs(world):
    center = project(world, WARD)
    approach = project(world, center + unreal.Vector(-445, 0, 0))
    close = project(world, center + unreal.Vector(-155, 0, 0))
    retry = project(world, CHECKPOINT)
    exit_point = project(world, STAIR)
    initial = project(world, at_start("DefaultArrival") - CAPSULE_OFFSET)
    walk = verify_path(world, initial, approach)
    verify_path(world, approach, close)
    retry_walk = verify_path(world, retry, approach)
    stair_walk = verify_path(world, close, exit_point)
    if (retry - center).length2d() < 760 or stair_walk < 600:
        raise RuntimeError("The retry checkpoint and Ward Stair must be separate from the encounter")

    kind = unreal.load_class(None, "/Script/Aetherbound.ABCatacombsWard")
    ward = place(kind, "Hollow Sentinel", center, unreal.Rotator())
    sentinel = ward.get_editor_property("sentinel")
    sentinel.set_static_mesh(asset("/Game/Crownfall/Assets/KnightSet/SM_S_KnightPosed"))
    sentinel.set_relative_location(unreal.Vector(), False, True)
    sentinel.set_relative_scale3d(unreal.Vector(1, 1, 1))
    sentinel.set_relative_rotation(unreal.Rotator(yaw=180), False, True)
    _, mesh_extent, _ = unreal.SystemLibrary.get_component_bounds(sentinel)
    size = 210.0 / (mesh_extent.z * 2)
    sentinel.set_relative_scale3d(unreal.Vector(size, size, size))
    mesh_center, mesh_extent, _ = unreal.SystemLibrary.get_component_bounds(sentinel)
    sentinel.set_relative_location(center - mesh_center + unreal.Vector(0, 0, mesh_extent.z), False, True)

    ring = ward.get_editor_property("telegraph")
    ring.set_static_mesh(asset("/Engine/BasicShapes/Plane"))
    ring.set_material(0, ring_material())
    # The visual ring at UV radius 0.46 matches the 265 cm pulse.
    ring.set_relative_location(unreal.Vector(0, 0, 3), False, True)
    ring.set_relative_scale3d(unreal.Vector(265 / 46.0, 265 / 46.0, 1.0))

    tagged_start("Lower Hall Ward Retry", "Catacombs.FromWardDefeat", retry + CAPSULE_OFFSET, 0)
    stone = asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone")
    gold = asset("/Game/Crownfall/Assets/AltarAssets/MI_Gold")
    cube = asset("/Engine/BasicShapes/Cube")
    block("Ward Seal Base", cube, stone, (approach.x, approach.y + 109, approach.z + 32),
          (60, 48, 64), collision=False)
    block("Ward Seal Gold", cube, gold, (approach.x, approach.y + 109, approach.z + 65),
          (46, 40, 12), collision=False)
    sign("Ward Seal Sign", "Ward Seal", (approach.x, approach.y + 109, approach.z + 125), yaw=90)
    gate = travel_exit("Ward Stair to Crownfall", WARD_EXIT, "Crownfall via the Ward Stair",
                       CROWNFALL, "Crownfall.FromCatacombs", exit_point)
    gate.set_editor_property("requires_catacombs_clear", True)
    arch = asset("/Game/Crownfall/Assets/NaveAssets/SM_S_ArchDoorV1")
    prop("Ward Stair Arch", arch, (exit_point.x + 130, exit_point.y - 14, exit_point.z), 276, -90)
    sign("Ward Stair Sign", "Ward Stair", (exit_point.x + 64, exit_point.y - 38, exit_point.z + 183), yaw=90)
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the Forgotten Catacombs quest")
    return {
        "activation_floor_cm": [approach.x, approach.y, approach.z],
        "retry_floor_cm": [retry.x, retry.y, retry.z],
        "stair_floor_cm": [exit_point.x, exit_point.y, exit_point.z], "default_to_ward_cm": walk,
        "retry_to_ward_cm": retry_walk, "ward_to_stair_cm": stair_walk,
    }


def main():
    def commission():
        world = world_for(KEEP)
        yield
        archive = build_archive(world)
        world = world_for(CATACOMBS)
        yield
        ward = build_catacombs(world)
        folder = Path(unreal.Paths.project_saved_dir()) / "FabImport"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "CatacombsQuestCommission.json").write_text(
            json.dumps({"archive": archive, "catacombs": ward}, indent=2) + "\n", encoding="utf-8")
        unreal.log(f"AB_CATACOMBS_QUEST_COMMISSION_OK archive={archive} catacombs={ward}")

    operation = commission()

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

    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
