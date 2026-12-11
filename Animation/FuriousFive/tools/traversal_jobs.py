"""Prepare reproducible Blender retarget jobs for the installed ladder and wall takes."""

import argparse
import json
from pathlib import Path


RIGS = ("armed-turtle", "dragon-master", "galan-monster", "god-being", "panda")
LADDER = {
    "LadderIdle": "Idle_Loop_L",
    "LadderUpLeft": "Move_Up_L",
    "LadderUpRight": "Move_Up_R",
    "LadderDownLeft": "Move_Down_L",
    "LadderDownRight": "Move_Down_R",
    "LadderMountBottom": "Bottom_Enter",
    "LadderMountTop": "Up_Enter",
    "LadderDismountBottom": "Bottom_Exit_L",
    "LadderDismountTop": "Up_Exit_L",
}
WALL = {
    "LedgeHang": "Hanging Idle.fbx",
    "LedgeShimmyLeft": "Left Shimmy.fbx",
    "LedgeShimmyRight": "Right Shimmy.fbx",
    "LedgeCatch": "Mixamo Ledge and Cover/Jumping To Hanging - Ledge Hit To Hanging Braced.fbx",
    "LedgeMantle": "Mixamo Ledge and Cover/Climbing - Pulling Up To A Ledge.fbx",
    "LedgeLower": "Drop To Freehang.fbx",
    "LedgeRelease": "Freehang Drop.fbx",
}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--ladder", type=Path, required=True, help="Exported Free Ladder Animation Set FBX takes")
    cli.add_argument("--wall", type=Path, required=True, help="Scaleborn's new animations folder")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    reference = Path(__file__).resolve().parents[1] / "retargets"
    clips = {name: args.ladder / f"AS_Neutral_Ladder_{suffix}.fbx" for name, suffix in LADDER.items()}
    clips.update({name: args.wall / relative for name, relative in WALL.items()})
    for path in clips.values():
        if not path.is_file():
            raise FileNotFoundError(path)

    args.out.mkdir(parents=True, exist_ok=True)
    for rig in RIGS:
        previous = json.loads((reference / f"{rig}-locomotion.json").read_text(encoding="utf-8"))
        chains = [{**(chain if isinstance(chain, dict) else {"bones": chain}), "floor": False}
                  for chain in previous.get("hangingChains", [])]
        job = {"hangingChains": chains,
               "clips": [{"name": name, "file": path.resolve().as_posix(), "pathDriven": True}
                         for name, path in clips.items()]}
        (args.out / f"{rig}-traversal.json").write_text(json.dumps(job, indent=2)+"\n", encoding="utf-8")
    print(f"Prepared {len(clips)} traversal takes for each of {len(RIGS)} rigs")


if __name__ == "__main__":
    main()
