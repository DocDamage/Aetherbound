"""Import the traversal retargets in AB_FURIOUS_TRAVERSAL onto the five existing game skeletons."""

import json
import os
from pathlib import Path
import struct
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_furious_five_cycles import CONTENT, RIGS, assets_under, import_cycles

FPS = 25


def glb_takes(path):
    with path.open("rb") as binary:
        if binary.read(4) != b"glTF":
            raise RuntimeError(f"Invalid glTF container: {path}")
        binary.read(8)
        size, chunk = struct.unpack("<I4s", binary.read(8))
        if chunk != b"JSON":
            raise RuntimeError(f"Missing animation header in {path}")
        data = json.loads(binary.read(size))
    return {take["name"]: max(data["accessors"][channel["input"]]["max"][0] for channel in take["samplers"])
            for take in data["animations"]}


def commission():
    directory = Path(os.environ["AB_FURIOUS_TRAVERSAL"])
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    assets = unreal.EditorAssetLibrary
    report = {}
    for slug, member in RIGS.items():
        hero_path = f"{CONTENT}/{member}"
        meshes = [asset for asset in assets_under(hero_path).values() if isinstance(asset, unreal.SkeletalMesh)]
        if len(meshes) != 1:
            raise RuntimeError(f"Expected one existing skeleton mesh for {member}")
        skeleton = meshes[0].get_editor_property("skeleton")
        glb = directory / f"{slug}-traversal.glb"
        expected = glb_takes(glb)
        if len(expected) != 16:
            raise RuntimeError(f"{member} is missing ladder or ledge takes")
        folder = f"{hero_path}/Traversal"
        import_cycles(manager, folder, glb, skeleton, FPS)
        sequences = list(assets_under(folder).values())
        report[member] = {}
        for name, duration in expected.items():
            matches = [asset for asset in sequences if isinstance(asset, unreal.AnimSequence) and
                       asset.get_name() == f"{slug}-traversal{name}"]
            if len(matches) != 1:
                raise RuntimeError(f"{member}: expected a single {name} take")
            sequence = matches[0]
            if sequence.get_editor_property("skeleton") != skeleton or abs(sequence.get_play_length() - duration) > .002:
                raise RuntimeError(f"{member}: {name} does not match the target skeleton and source duration")
            report[member][name] = sequence.get_path_name()
        if not assets.save_directory(folder, True, True):
            raise RuntimeError(f"Could not save {folder}")
        unreal.log(f"AB_FURIOUS_TRAVERSAL_RIG_OK {member} {len(expected)} takes")
    (directory / "UnrealTraversal.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    unreal.log(f"AB_FURIOUS_TRAVERSAL_IMPORT_OK {sum(map(len, report.values()))} takes")


if __name__ == "__main__":
    try:
        commission()
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.SystemLibrary.quit_editor()
