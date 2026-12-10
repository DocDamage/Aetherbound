"""Fit each Furious Five member's body shells and hand points and save them on its skeleton.

The party animation keeps the members' hands out of their hips, spine and thighs with these (ABFuriousBodyData).
The cycle importer rebuilds them as well; run this on its own after changing a member's mesh.
"""

import json
import os
from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()).resolve() / "Scripts"))
from import_furious_five_cycles import BODY_SHELLS, CONTENT, RIGS, assets_under, require


def main():
    output = Path(unreal.Paths.project_saved_dir()).resolve() / "FuriousFive"
    output.mkdir(parents=True, exist_ok=True)
    report = {}
    for slug in os.environ.get("AB_FURIOUS_RIGS", ",".join(RIGS)).split(","):
        folder = f"{CONTENT}/{RIGS[slug]}"
        meshes = [asset for asset in assets_under(folder).values() if isinstance(asset, unreal.SkeletalMesh)]
        require(len(meshes) == 1, f"{slug}: import the member with Scripts/import_furious_five.py first")
        shells = unreal.ABFuriousBodyData.build(meshes[0])
        require(shells == BODY_SHELLS, f"{slug}: fitted {shells} body shells, expected {BODY_SHELLS}")
        skeleton = meshes[0].get_editor_property("skeleton")
        require(unreal.EditorAssetLibrary.save_loaded_asset(skeleton, False), f"Could not save {skeleton.get_path_name()}")
        report[slug] = {"skeleton": skeleton.get_path_name(), "bodyShells": shells}
        unreal.log(f"FURIOUS_BODY_OK {slug} {report[slug]}")
    (output / "Bodies.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    finally:
        if os.environ.get("AB_FURIOUS_QUIT", "1") == "1":
            unreal.SystemLibrary.quit_editor()
