"""Import the staged encounter and townsfolk rigs into stable project packages.

Run from Unreal Editor with AB_ENCOUNTER_INTAKE pointing at the staged GLBs.
Set AB_ENCOUNTER_CHARACTERS to a comma-separated subset for incremental use.
"""

import json
import os
from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_furious_five import assets_under, flag_skeletal_materials, require

CONTENT = "/Game/Aetherbound/Characters"
TOWNSFOLK = {"Pell", "Shopkeeper"}
DEFAULT_CHARACTERS = ("Cogpilgrim", "Pell", "Shopkeeper", "RoadTroll")


def package(character):
    group = "Townsfolk" if character in TOWNSFOLK else "Enemies"
    return f"{CONTENT}/{group}/{character}"


def make_pipeline(animations):
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    mesh = pipeline.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("import_static_meshes", False)
    mesh.set_editor_property("import_skeletal_meshes", True)
    mesh.set_editor_property("create_physics_asset", False)
    mesh.set_editor_property("use_high_precision_skin_weights", True)
    mesh.set_editor_property("bone_influence_limit", 8)
    animation = pipeline.get_editor_property("animation_pipeline")
    animation.set_editor_property("import_animations", animations)
    animation.set_editor_property("use30_hz_to_bake_bone_animation", True)
    return pipeline


def load_glb(manager, folder, source_path, animations):
    pipeline = make_pipeline(animations)
    params = unreal.ImportAssetParameters()
    params.set_editor_property("is_automated", True)
    params.set_editor_property("replace_existing", False)
    params.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    source = unreal.InterchangeManager.create_source_data(str(source_path))
    require(manager.can_translate_source_data(source), f"Interchange cannot translate {source_path}")
    result = manager.import_asset(folder, source, params)
    unreal.log(f"AB_ENCOUNTER_INTERCHANGE {folder} {result}")


def normalize(item, folder, name):
    target = f"{folder}/{name}"
    canonical = f"{target}.{name}"
    if item.get_path_name() != canonical:
        require(not unreal.EditorAssetLibrary.does_asset_exist(target), f"Canonical package already exists at {target}")
        require(unreal.EditorAssetLibrary.rename_asset(item.get_path_name(), target), f"Could not name {item} {target}")
        item = unreal.EditorAssetLibrary.load_asset(target)
    return item


def describe(character, folder, selected):
    inventory = {item.get_path_name(): item for item in assets_under(folder) if item}.values()
    meshes = [item for item in inventory if isinstance(item, unreal.SkeletalMesh)]
    sequences = [item for item in inventory if isinstance(item, unreal.AnimSequence)]
    require(len(meshes) == 1, f"Expected one skeletal {character} mesh, got {[mesh.get_name() for mesh in meshes]}")
    mesh = normalize(meshes[0], folder, f"SK_{character}")
    skeleton = mesh.get_editor_property("skeleton")
    require(skeleton is not None, f"{character} imported without a skeleton")
    flag_skeletal_materials(mesh)
    clips = {}
    for role, expected in selected.items():
        canonical = f"A_{character}_{role}"
        matches = [item for item in sequences if item.get_name().endswith(canonical)]
        require(len(matches) == 1, f"Could not identify {canonical} among {[seq.get_name() for seq in sequences]}")
        sequence = normalize(matches[0], folder, canonical)
        require(sequence.get_editor_property("skeleton") == skeleton, f"{canonical} uses a different skeleton")
        seconds = sequence.get_play_length()
        require(abs(seconds-expected["seconds"]) < .085, f"{canonical} duration {seconds} differs from its source")
        clips[role] = {"path": sequence.get_path_name(), "seconds": round(seconds, 5), "source": expected["source"]}
    bounds = mesh.get_imported_bounds()
    size = bounds.box_extent * 2.0
    min_z = bounds.origin.z-bounds.box_extent.z
    require(min(size.x, size.y, size.z) > 15 and 120 <= size.z <= 320,
            f"{character} has invalid imported character scale {size}")
    return {"mesh": mesh.get_path_name(), "skeleton": skeleton.get_path_name(), "size_cm": [size.x, size.y, size.z],
            "floor_cm": min_z, "material_slots": len(mesh.get_editor_property("materials")), "clips": clips}


def main():
    sources = Path(os.environ["AB_ENCOUNTER_INTAKE"])
    staged = json.loads((sources/"IntakeSources.json").read_text(encoding="utf-8"))
    output = Path(unreal.Paths.project_saved_dir()).resolve()/"EnemyIntake"
    output.mkdir(parents=True, exist_ok=True)
    manifest = output/"Import.json"
    catalog = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    requested = os.environ.get("AB_ENCOUNTER_CHARACTERS", ",".join(DEFAULT_CHARACTERS)).split(",")
    for character in requested:
        folder = package(character)
        exists = unreal.EditorAssetLibrary.does_directory_exist(folder)
        mesh_exists = exists and any(isinstance(item, unreal.SkeletalMesh) for item in assets_under(folder))
        if not mesh_exists:
            load_glb(manager, folder, sources/f"{character}.glb", bool(staged[character]["clips"]))
        catalog[character] = describe(character, folder, staged[character]["clips"])
        require(unreal.EditorAssetLibrary.save_directory(folder, False, True), f"Could not save {folder}")
        manifest.write_text(json.dumps(catalog, indent=2)+"\n", encoding="utf-8")
        unreal.log(f"AB_ENCOUNTER_INTAKE_CHARACTER_OK {character} {catalog[character]}")
    unreal.log("AB_ENCOUNTER_INTAKE_IMPORT_OK")


if __name__ == "__main__":
    try:
        main()
    finally:
        unreal.SystemLibrary.quit_editor()
