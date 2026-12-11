"""Install the owned Hyper v4 footstep packages from their source editor project.

Run inside the Hyper Footstep System editor. Set AB_HYPER_DESTINATION to the
Aetherbound project directory. The package paths under /Game/Hyper are retained.
"""

import os
from pathlib import Path
import shutil

import unreal


ROOTS = (
    "/Game/Hyper/FootstepSystem/Blueprints/AC_CH_Footsteps",
    "/Game/Hyper/FootstepSystem/Blueprints/BP_WetFootsteps_Trigger",
    "/Game/Hyper/FootstepSystem/Blueprints/BP_ShallowWater_Trigger",
    "/Game/Hyper/Core/FootstepSystem/AnimationNotifies/AN_FootPlant_Left",
    "/Game/Hyper/Core/FootstepSystem/AnimationNotifies/AN_FootPlant_Right",
    *(f"/Game/Hyper/ResourcePack/PhysicalMaterials/PM_{name}" for name in ("Grass", "Rock", "Wood", "Sand", "Snow")),
)
EXTENSIONS = {".uasset", ".umap", ".uexp", ".ubulk", ".uptnl"}


def install():
    source = Path(unreal.Paths.project_content_dir()).resolve()
    destination = Path(os.environ["AB_HYPER_DESTINATION"]).resolve(strict=True)
    if not (destination / "Aetherbound.uproject").is_file() or source == destination / "Content":
        raise ValueError("Use the Hyper project editor and point AB_HYPER_DESTINATION at Aetherbound")
    destination /= "Content"
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(["/Game/Hyper"], False)
    options = unreal.AssetRegistryDependencyOptions(True, True, False, False, False)
    pending = list(ROOTS)
    visited = set()
    files = []
    while pending:
        package = pending.pop()
        if package in visited or not package.startswith("/Game/"):
            continue
        visited.add(package)
        location = source / package.removeprefix("/Game/")
        siblings = [item for item in location.parent.glob(location.name + ".*") if item.suffix in EXTENSIONS]
        if not siblings:
            raise FileNotFoundError(f"The Hyper source project is missing {package}")
        for item in siblings:
            target = destination / item.relative_to(source)
            if target.exists():
                if item.read_bytes() != target.read_bytes():
                    raise FileExistsError(f"The destination already has a different {target}")
            else:
                files.append((item, target))
        pending.extend(str(dep) for dep in registry.get_dependencies(package, options) or [])

    size = sum(item.stat().st_size for item, _ in files)
    if shutil.disk_usage(destination).free < size:
        raise OSError(f"The Hyper footstep dependencies need {size} bytes free")
    for item, target in files:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".importing")
        shutil.copyfile(item, temporary)
        temporary.replace(target)
    unreal.log(f"AB_HYPER_FOOTSTEPS_INSTALLED packages={len(visited)} copied={len(files)} bytes={size}")


if __name__ == "__main__":
    try:
        install()
    finally:
        unreal.SystemLibrary.quit_editor()
