"""Import the original ranged takes onto the existing regional combat rigs."""

import json
import os
from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_encounter_intake import normalize, package
from import_equipment_intake import import_item
from import_furious_five_cycles import assets_under, import_cycles


def commission():
    source = Path(os.environ["AB_REGIONAL_RANGED_ASSETS"])
    staged = json.loads((source / "RangedSources.json").read_text(encoding="utf-8"))
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    if (source / "SM_IronreachRailCrossbow.glb").is_file():
        import_item({"id": "IronreachRailCrossbow", "file": "SM_IronreachRailCrossbow.glb",
                     "source": "Dark Fantasy Crossbowman/Crossbow_Static"}, source)

    for model, take in staged.items():
        folder = package(model)
        mesh = assets.load_asset(f"{folder}/SK_{model}")
        if not isinstance(mesh, unreal.SkeletalMesh):
            raise RuntimeError(f"Import the regional combat rig before adding {model}'s ranged take")
        skeleton = mesh.get_editor_property("skeleton")
        clip_name = f"A_{model}_Ranged"
        clip = assets.load_asset(f"{folder}/{clip_name}") if assets.does_asset_exist(f"{folder}/{clip_name}") else None
        if not clip:
            glb = source / f"{model}-ranged.glb"
            import_cycles(manager, folder, glb, skeleton, 30)
            matches = [item for item in assets_under(folder).values()
                       if isinstance(item, unreal.AnimSequence) and
                       (item.get_name() == glb.stem or item.get_name().endswith(clip_name))]
            if len(matches) != 1:
                raise RuntimeError(f"Expected one {clip_name}, found {[item.get_name() for item in matches]}")
            clip = normalize(matches[0], folder, clip_name)
        if clip.get_editor_property("skeleton") != skeleton or abs(clip.get_play_length() - take["seconds"]) > .085:
            raise RuntimeError(f"{clip_name} imported with the wrong skeleton or duration")
        clip.set_editor_property("force_root_lock", True)
        if not assets.save_loaded_asset(clip):
            raise RuntimeError(f"Could not save {clip_name}")
        unreal.log(f"AB_REGIONAL_RANGED_IMPORTED {model} {take['source']} ({clip.get_play_length():.2f}s)")

    unreal.log(f"AB_REGIONAL_RANGED_IMPORT_OK {len(staged)} authored combat takes")


if __name__ == "__main__":
    try:
        commission()
    finally:
        unreal.SystemLibrary.quit_editor()
