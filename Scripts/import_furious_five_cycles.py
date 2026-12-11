"""Import the Furious Five walk and run cycles onto the members' existing skeletons.

Each <slug>-locomotion.glb comes from the retarget job retargets/<slug>-locomotion.json (see
Animation/FuriousFive/README.md). The GLBs carry the character mesh too, so they are not kept in the repository:
set AB_FURIOUS_CYCLES to the folder that holds them. Only the two animations are imported.
"""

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
# The cycles carry 100 keys a second (four per 25 fps frame) so fast foot landings don't sink between keys.
FPS = 100
CYCLES = {"Walk": 1.0, "Run": 0.72}
SOLE_POINTS = (20, 1000)  # each foot's flat sole and the points it tips onto
BODY_SHELLS = 6  # the hips, the three spine bones and the thighs


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def assets_under(path):
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([path])
    return {p: unreal.EditorAssetLibrary.load_asset(p) for p in unreal.EditorAssetLibrary.list_assets(path, True, False)}


def cycle_pipeline(skeleton, fps=FPS):
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    common = pipeline.get_editor_property("common_skeletal_meshes_and_animations_properties")
    common.set_editor_property("import_only_animations", True)
    common.set_editor_property("skeleton", skeleton)
    mesh = pipeline.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("import_static_meshes", False)
    mesh.set_editor_property("import_skeletal_meshes", False)
    mesh.set_editor_property("create_physics_asset", False)
    materials = pipeline.get_editor_property("material_pipeline")
    materials.set_editor_property("import_materials", False)
    textures = materials.get_editor_property("texture_pipeline")
    textures.set_editor_property("import_textures", False)
    animation = pipeline.get_editor_property("animation_pipeline")
    animation.set_editor_property("import_animations", True)
    animation.set_editor_property("use30_hz_to_bake_bone_animation", False)
    animation.set_editor_property("custom_bone_animation_sample_rate", fps)
    return pipeline


def import_cycles(manager, folder, source_path, skeleton, fps=FPS):
    pipeline = cycle_pipeline(skeleton, fps)
    params = unreal.ImportAssetParameters()
    params.set_editor_property("is_automated", True)
    params.set_editor_property("replace_existing", True)
    params.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    source = unreal.InterchangeManager.create_source_data(str(source_path))
    require(manager.can_translate_source_data(source), f"Interchange cannot read {source_path}")
    result = manager.import_asset(folder, source, params)
    unreal.log(f"FURIOUS_CYCLE_IMPORT {folder} {result}")


def main():
    project = Path(unreal.Paths.project_dir()).resolve()
    sources = Path(os.environ.get("AB_FURIOUS_CYCLES", project / "Animation" / "FuriousFive" / "retargets"))
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive"
    output.mkdir(parents=True, exist_ok=True)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    report = {}
    for slug in os.environ.get("AB_FURIOUS_RIGS", ",".join(RIGS)).split(","):
        folder = f"{CONTENT}/{RIGS[slug]}"
        before = assets_under(folder)
        meshes = [asset for asset in before.values() if isinstance(asset, unreal.SkeletalMesh)]
        require(len(meshes) == 1, f"{slug}: import the member with Scripts/import_furious_five.py first")
        skeleton = meshes[0].get_editor_property("skeleton")
        glb = sources / f"{slug}-locomotion.glb"
        require(glb.is_file(), f"{glb} is missing; bake it with retargets/{slug}-locomotion.json")
        import_cycles(manager, folder, glb, skeleton)
        after = assets_under(folder)
        added = {path: asset for path, asset in after.items() if path not in before}
        require(all(isinstance(asset, unreal.AnimSequence) for asset in added.values()),
                f"{slug}: the cycle import made more than animations: {sorted(added)}")
        report[slug] = {}
        for clip, seconds in CYCLES.items():
            name = f"{slug}-locomotion{clip}"
            matches = [asset for path, asset in after.items()
                       if isinstance(asset, unreal.AnimSequence) and asset.get_name() == name]
            require(len(matches) == 1, f"{slug}: expected {name} among {sorted(after)}")
            sequence = matches[0]
            require(sequence.get_editor_property("skeleton") == skeleton, f"{name} uses a different skeleton")
            require(abs(sequence.get_play_length() - seconds) < 0.001,
                    f"{name} imported at {sequence.get_play_length()} s, expected {seconds} s")
            report[slug][clip] = {"path": sequence.get_path_name(), "seconds": sequence.get_play_length()}
        # The animation blends count points on the skin of the soles as floor contacts (ABFuriousSoleData).
        points = unreal.ABFuriousSoleData.build(meshes[0])
        require(SOLE_POINTS[0] <= points <= SOLE_POINTS[1], f"{slug}: added {points} sole points, expected {SOLE_POINTS}")
        report[slug]["solePoints"] = points
        # The party animation keeps the hands out of the hips, spine and thighs (ABFuriousBodyData).
        shells = unreal.ABFuriousBodyData.build(meshes[0])
        require(shells == BODY_SHELLS, f"{slug}: fitted {shells} body shells, expected {BODY_SHELLS}")
        report[slug]["bodyShells"] = shells
        require(unreal.EditorAssetLibrary.save_directory(folder, True, True), f"Could not save {folder}")
        unreal.log(f"FURIOUS_CYCLES_OK {slug} {report[slug]}")
    (output / "Cycles.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    finally:
        if os.environ.get("AB_FURIOUS_QUIT", "1") == "1":
            unreal.SystemLibrary.quit_editor()
