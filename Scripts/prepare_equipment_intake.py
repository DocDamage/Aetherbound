"""Stage the owned equipment source meshes for import into Unreal 5.8."""

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from zipfile import ZipFile


def item_id(name):
    return re.sub(r"[^A-Za-z0-9_]+", "_", name.removeprefix("SM_")).strip("_")


def item_key(name):
    return item_id(name).replace("_", "").casefold()


def archive_models(archive, extensions):
    with ZipFile(archive) as source:
        for member in sorted(source.namelist()):
            name = PurePosixPath(member)
            if name.suffix.lower() in extensions:
                yield name, source.open(member)


def stage_equipment(asset_source, scaleborn, output, native_exports=()):
    output.mkdir(parents=True, exist_ok=True)
    items = {}

    def stage(name, extension, stream, source):
        identifier = item_id(name)
        key = item_key(identifier)
        if key in items:
            items[key]["alternate_sources"].append(source)
            return
        filename = f"SM_{identifier}{extension}"
        with (output / filename).open("wb") as destination:
            shutil.copyfileobj(stream, destination)
        items[key] = {"id": identifier, "file": filename, "source": source, "alternate_sources": []}

    nightfall = scaleborn / "Nightfall_Armory_3D_Swords_v1.0.zip"
    for archive in (
        asset_source / "Fantasy_Weapons_Armor_Vol2_91_GameReady_GLB_Light.zip",
        asset_source / "RPG_Armor_Helms_Outfits_18_GLB.zip",
        nightfall,
    ):
        for name, stream in archive_models(archive, (".glb",)):
            with stream:
                identifier = re.sub(r"^\d{2}_", "", name.stem) if archive == nightfall else name.stem
                source = f"{archive.name}/{name}"
                if archive == nightfall:
                    source = f"Scaleborn/{source}"
                stage(identifier, ".glb", stream, source)

    exports = scaleborn / "ScalebornUnreal" / "Saved"
    groups = (
        ("NewWeaponImport", ".glb"),
        ("RiderLoadoutImport", ".glb"),
        ("CampArmoryImport/Equipped", ".fbx"),
    )
    for folder, extension in groups:
        source_folder = exports / folder
        if not source_folder.is_dir():
            raise FileNotFoundError(source_folder)
        for path in sorted(source_folder.glob(f"*{extension}")):
            if path.stem == "SM_DairyCow":
                continue
            with path.open("rb") as stream:
                stage(path.stem, extension, stream, f"Scaleborn/{folder}/{path.name}")

    # The dual-blade archive also includes disassembled pieces and a display pedestal.
    # Its complete FBX is the source for the weapon.
    archive = scaleborn / "Espadas_del_caos__God_Of_War-7bd0562b" / "obj_fbx.zip"
    member = "OBJ & FBX/Espada del caos.fbx"
    with ZipFile(archive) as source, source.open(member) as stream:
        stage("ChainedBlade", ".fbx", stream, f"Scaleborn/{archive.relative_to(scaleborn).as_posix()}/{member}")

    equivalent_sources = []
    for exports_folder in native_exports:
        exports_manifest = json.loads((exports_folder / "WeaponExports.json").read_text(encoding="utf-8"))
        for entry in exports_manifest:
            source = f"Scaleborn/{entry['package']}"
            if "equivalent_to" in entry:
                equivalent_sources.append((item_key(entry["equivalent_to"]), source))
                continue
            path = exports_folder / entry["file"]
            with path.open("rb") as stream:
                stage(entry["id"], ".glb", stream, source)
    for key, source in equivalent_sources:
        if key not in items:
            raise ValueError(f"Missing equipment source for {source} (expected {key})")
        if source not in items[key]["alternate_sources"]:
            items[key]["alternate_sources"].append(source)

    manifest = output / "EquipmentSources.json"
    manifest.write_text(json.dumps(list(items.values()), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Staged {len(items)} distinct equipment sources at {manifest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--asset-source", required=True, type=Path)
    parser.add_argument("--scaleborn", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--native-exports", type=Path, action="append", default=[])
    args = parser.parse_args()
    stage_equipment(args.asset_source, args.scaleborn, args.output, args.native_exports)
