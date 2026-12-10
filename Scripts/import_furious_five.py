"""Import the Furious Five GLBs and record the generated Unreal assets."""

import json
import os
from pathlib import Path

import unreal


CONTENT = "/Game/Aetherbound/Characters/FuriousFive"
RIGS = {
    "dragon-master": "DragonMaster",
    "armed-turtle": "ArmedTurtle",
    "galan-monster": "GalanMonster",
    "panda": "Panda",
    "god-being": "GodBeing",
}
CLIPS = {"Cartwheel": 3.52, "MacacoSide": 3.28, "AuToRole": 4.0}
CLEAN = str.maketrans("", "", "_- .")


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def assets_under(path):
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([path])
    return [unreal.EditorAssetLibrary.load_asset(p) for p in
            unreal.EditorAssetLibrary.list_assets(path, True, False)]


def make_pipeline():
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    mesh = pipeline.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("import_static_meshes", False)
    mesh.set_editor_property("import_skeletal_meshes", True)
    mesh.set_editor_property("create_physics_asset", False)
    mesh.set_editor_property("use_high_precision_skin_weights", True)
    mesh.set_editor_property("bone_influence_limit", 12)
    animation = pipeline.get_editor_property("animation_pipeline")
    animation.set_editor_property("import_animations", True)
    animation.set_editor_property("use30_hz_to_bake_bone_animation", False)
    animation.set_editor_property("custom_bone_animation_sample_rate", 800)
    return pipeline


def import_rig(manager, path, source_path):
    pipeline = make_pipeline()
    params = unreal.ImportAssetParameters()
    params.set_editor_property("is_automated", True)
    params.set_editor_property("replace_existing", False)
    params.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    source = unreal.InterchangeManager.create_source_data(str(source_path))
    require(manager.can_translate_source_data(source), f"Interchange cannot read {source_path}")
    result = manager.import_asset(path, source, params)
    unreal.log(f"FURIOUS_IMPORT_RESULT {path} {result}")


def flag_skeletal_materials(mesh):
    """Mark the mesh's base materials for skeletal meshes, or a packaged game renders them with the default material."""
    changed = []
    for slot in mesh.get_editor_property("materials"):
        material = slot.get_editor_property("material_interface")
        base = material.get_base_material() if material else None
        if base and not base.get_editor_property("used_with_skeletal_mesh") and base not in changed:
            base.set_editor_property("used_with_skeletal_mesh", True)
            unreal.MaterialEditingLibrary.recompile_material(base)
            changed.append(base)
    return changed


def describe(slug, path):
    assets = assets_under(path)
    meshes = [asset for asset in assets if isinstance(asset, unreal.SkeletalMesh)]
    # The walk and run cycles come from Scripts/import_furious_five_cycles.py.
    sequences = [asset for asset in assets if isinstance(asset, unreal.AnimSequence) and "-locomotion" not in asset.get_name()]
    inventory = [(a.get_name(), a.get_class().get_name()) for a in assets if a]
    require(len(meshes) == 1, f"{slug} expected one skeletal mesh, found {inventory}")
    require(len(sequences) == 3, f"{slug} expected three sequences, found {inventory}")
    mesh = meshes[0]
    flag_skeletal_materials(mesh)
    skeleton = mesh.get_editor_property("skeleton")
    require(skeleton is not None, f"{slug} has no skeleton")
    imported = {}
    for clip, duration in CLIPS.items():
        matches = [sequence for sequence in sequences if clip.lower() in sequence.get_name().lower().translate(CLEAN)]
        require(len(matches) == 1, f"{slug} cannot identify {clip} from {inventory}")
        sequence = matches[0]
        require(sequence.get_editor_property("skeleton") == skeleton, f"{slug} {clip} uses a different skeleton")
        require(abs(sequence.get_play_length() - duration) < .001,
                f"{slug} {clip} imported at {sequence.get_play_length()} seconds, expected {duration}")
        try:
            sampling = sequence.get_editor_property("import_resample_framerate")
        except Exception:
            sampling = None
        imported[clip] = {"path": sequence.get_path_name(), "seconds": sequence.get_play_length(),
                          "import_rate": sampling}
    return {"mesh": mesh.get_path_name(), "skeleton": skeleton.get_path_name(), "clips": imported}


def main():
    sources = Path(unreal.Paths.project_dir()).resolve() / "Animation" / "FuriousFive" / "retargets"
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive"
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "Import.json"
    catalog = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    slugs = os.environ.get("AB_FURIOUS_RIGS", ",".join(RIGS)).split(",")
    for slug in slugs:
        folder = f"{CONTENT}/{RIGS[slug]}"
        if not assets_under(folder):
            import_rig(manager, folder, sources / f"{slug}-hand-plants.glb")
        unreal.log(f"FURIOUS_INVENTORY {slug} {[(a.get_name(), a.get_class().get_name()) for a in assets_under(folder) if a]}")
        catalog[slug] = describe(slug, folder)
        require(unreal.EditorAssetLibrary.save_directory(folder, False, True), f"Could not save {folder}")
        manifest.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        unreal.log(f"FURIOUS_IMPORT_OK {slug} {catalog[slug]}")


if __name__ == "__main__":
    main()
