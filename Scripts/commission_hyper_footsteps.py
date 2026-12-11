"""Bind the five field rigs and production floor materials to Hyper Footstep v4."""

from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import ACTORS, LEVELS, world_for


PARTY = "/Game/Aetherbound/Characters/FuriousFive"
WORLD = "/Game/Aetherbound/World"
REGIONS = {
    "Eldervale": ("CoastalHometown", "FaymereNetLoft", "BellkeepersUndercroft"),
    "Verdanth": ("CanopyRoad", "Rainmarket", "VinewaterBasin", "RootTemple", "EstuaryWatch"),
    "Ashara": ("DustgatePass", "SaffronBazaar", "SunkenCistern", "GlassDunes", "SunspireCrossing"),
    "Frostheim": ("SnowlinePass", "Ridgehold", "GlacierVault"),
}
MATERIALS = {
    "Grass": ("/Game/Kingdom_Capital/Materials/MI_grass", "/Game/God_city/Materials/MI_grass"),
    "Rock": ("/Game/Townsmith/Materials/Instances/MI_Trim-Stone1", "/Game/Jungle_Ruins_Kit/Materials/MI_floor",
             "/Game/DragonCave/Materials/MI_StoneFloor02", "/Game/Hivemind/Medieval_Docks/Materials/instances/MI_StoneFence_01",
             f"{WORLD}/Eldervale/BellkeepersUndercroft/Materials/M_Bellkeeper_Slabs"),
    "Wood": ("/Game/Hivemind/Medieval_Docks/Materials/instances/MI_WoodPlanks",
             "/Game/Docks/VOL2_Powell/Materials/Instances/MI_Wooden_Planks_Beams_01"),
    "Sand": ("/Game/RocksSet/Asset/Material/MaterialInstances/Tiling/MI_GroundDirt_03_01",),
    "Snow": ("/Game/Village/Master_Material/MasterShader_Meshingun/Material/Temp_Material/MI_Pavement_01a_Snow",),
}


def save(asset):
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")


def set_collision_surfaces(physical_by_material):
    for region, levels in REGIONS.items():
        for name in levels:
            path = f"{WORLD}/{region}/{name}/L_{name}"
            if not unreal.EditorAssetLibrary.does_asset_exist(path):
                raise FileNotFoundError(f"Missing the production level {path}")
            world_for(path)
            assigned = 0
            for actor in ACTORS.get_all_level_actors():
                for mesh in actor.get_components_by_class(unreal.StaticMeshComponent):
                    if mesh.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:
                        continue
                    physical = physical_by_material.get(mesh.get_material(0))
                    if not physical:
                        continue
                    body = mesh.get_editor_property("body_instance")
                    if body.get_editor_property("phys_material_override") == physical:
                        continue
                    actor.modify()
                    mesh.modify()
                    # Collision traces on scaled modular floors can use the mesh's stock material.
                    mesh.set_phys_material_override(physical)
                    assigned += 1
            if assigned and not LEVELS.save_current_level():
                raise RuntimeError(f"Could not save the collision surfaces in {name}")
            unreal.log(f"AB_HYPER_COLLISION_SURFACES {name} installed={assigned}")


def commission():
    assets = unreal.EditorAssetLibrary
    for warrior, stem in (("DragonMaster", "dragon-master"), ("ArmedTurtle", "armed-turtle"),
                          ("GalanMonster", "galan-monster"), ("Panda", "panda"), ("GodBeing", "god-being")):
        mesh = assets.load_asset(f"{PARTY}/{warrior}/{stem}-hand-plants")
        if not mesh or not unreal.WBLevelTools.ensure_footstep_sockets(mesh):
            raise RuntimeError(f"Could not give {warrior} the two Hyper foot sockets")
        save(mesh)
        unreal.log(f"AB_HYPER_FOOTSTEP_SOCKETS {warrior} left=foot_l right=foot_r")
    physical_by_material = {}
    for surface, maps in MATERIALS.items():
        physical = assets.load_asset(f"/Game/Hyper/ResourcePack/PhysicalMaterials/PM_{surface}")
        if not isinstance(physical, unreal.PhysicalMaterial):
            raise RuntimeError(f"Missing the Hyper {surface} material")
        for path in maps:
            material = assets.load_asset(path)
            if not isinstance(material, unreal.MaterialInterface):
                raise RuntimeError(f"Missing the production floor material {path}")
            material.set_editor_property("phys_material", physical)
            save(material)
            physical_by_material[material] = physical
            unreal.log(f"AB_HYPER_SURFACE {surface} {path}")
    set_collision_surfaces(physical_by_material)
    unreal.log("AB_HYPER_FOOTSTEPS_COMMISSIONED")


if __name__ == "__main__":
    try:
        commission()
    finally:
        unreal.SystemLibrary.quit_editor()
