"""Import or query the private Aetherbound Fab catalog."""
import argparse
import json
from pathlib import Path
import shutil
from uuid import UUID


PROJECT = Path(__file__).resolve().parents[1]
CATALOG = PROJECT / "AssetRegistry" / "Local" / "catalog.json"
EDITORIAL = PROJECT / "AssetRegistry" / "Eldervale.json"
PAYLOAD_EXTENSIONS = {".fbx", ".glb", ".gltf", ".obj", ".blend", ".uasset", ".umap", ".zip", ".7z", ".png", ".wav"}


def read_json(path):
    payload = path.read_bytes()
    encoding = "utf-16" if payload.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return json.loads(payload.decode(encoding))


def scan_cache(path, uid):
    results = []
    for listing in path.glob(f"*-{uid[:8]}"):
        for folder in listing.iterdir():
            if not folder.is_dir():
                continue
            metadata_path = folder / "metadata"
            if metadata_path.is_file() and read_json(metadata_path).get("listing", {}).get("uid") != uid:
                continue
            payloads = sorted(str(item) for item in folder.rglob("*")
                              if item.suffix.lower() in PAYLOAD_EXTENSIONS
                              and item.is_file() and item.stat().st_size > 0)
            manifest = folder / "manifest"
            results.append({"format": folder.name, "path": str(folder.resolve()),
                            "payload_count": len(payloads), "example_payload": next(iter(payloads), None),
                            "manifest_path": str(manifest.resolve()) if manifest.is_file() else None,
                            "id_source": "metadata.uid" if metadata_path.is_file() else "cache folder UID prefix"})
    return results


def scan_native(vaults, evidence):
    results = []
    for vault in vaults:
        content = vault / evidence.get("folder", ".") / "data" / "Content"
        if not evidence or not content.is_dir():
            continue
        maps = [path for path in evidence["maps"] if (content / path).is_file()]
        if maps:
            results.append({"path": str(content.resolve()), "demo_maps": maps, "id_source": "native content path"})
    return results


def import_catalog(export, vaults, legacy_path, observations_path):
    data = read_json(export)
    if not data.get("complete") or data.get("error"):
        raise ValueError("Import requires a complete Fab export")
    assets = data["assets"]
    uids = [str(UUID(item["uid"])) for item in assets]
    if len(set(uids)) != len(assets) or data.get("unique_assets", len(assets)) != len(assets):
        raise ValueError("Export count or listing IDs do not match")
    for item in assets:
        if not item["title"] or not item["url"]:
            raise ValueError(f"Title or URL is missing for {item['uid']}")

    editorial = read_json(EDITORIAL)
    legacy = read_json(legacy_path) if legacy_path else {}
    observations = read_json(observations_path) if observations_path.is_file() else {}
    indexed_vaults = [(vault / "FabLibrary" if (vault / "FabLibrary").is_dir() else vault) for vault in vaults]
    records = []
    for item, uid in zip(assets, uids):
        entry = {**item, "download_status": "unknown", "import_status": "unverified",
                 "installation_status": "unknown", "local_asset_path": None,
                 "demo_maps": [], "assigned_region": None, "assigned_location": None,
                 "dependencies": None, "integration_status": "unassessed",
                 "performance_results": None, "validation_results": None, "notes": [],
                 "editorial_category": None}
        cache = [record for path in indexed_vaults for record in scan_cache(path, uid)]
        native = scan_native(vaults, legacy.get(uid, {}))
        example_payload = next((record["example_payload"] for record in cache if record["example_payload"]), None)
        if native or example_payload:
            entry["download_status"] = "local payload verified"
            entry["local_asset_path"] = native[0]["path"] if native else example_payload
        elif cache and any(record["manifest_path"] for record in cache):
            entry["download_status"] = "manifest only"
        entry["demo_maps"] = [name for source in native for name in source["demo_maps"]]
        entry["observed_cache_formats"] = sorted({record["format"] for record in cache})
        entry["evidence"] = {"ownership": "Fab export", "cache": cache, "native": native}
        entry.update(editorial.get(uid, {}))
        override = observations.get(uid, {})
        for field in ("installation_status", "integration_status", "import_status", "dependencies",
                      "performance_results", "validation_results", "notes"):
            if field in override:
                entry[field] = override[field]
        if "evidence" in override:
            entry["evidence"]["manual_verification"] = override["evidence"]
        records.append(entry)

    CATALOG.parent.mkdir(parents=True, exist_ok=True)
    history = CATALOG.parent / "Exports"
    history.mkdir(exist_ok=True)
    archive_name = export.name
    archive = history / archive_name
    if archive.exists() and archive.read_bytes() != export.read_bytes():
        raise ValueError(f"An export with different content already uses the name {archive_name}")
    if not archive.exists():
        shutil.copyfile(export, archive)
    pending = CATALOG.with_suffix(".json.tmp")
    pending.write_text(json.dumps({"schema_version": 1, "source_export": archive_name,
                                   "exported_at": data.get("exported_at"), "assets": records},
                                  ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pending.replace(CATALOG)
    print(f"Indexed {len(records)} Fab listings in {CATALOG}")


def search_catalog(query, region, status):
    listing_filter = query.casefold()
    for item in read_json(CATALOG)["assets"]:
        fields = (item["uid"], item["title"], item["url"], item.get("publisher"), item.get("type"))
        if not any(listing_filter in str(field or "").casefold() for field in fields):
            continue
        if region and item.get("assigned_region") != region:
            continue
        if status and item["import_status"] != status:
            continue
        print(f'{item["title"]} | {item["download_status"]} | {item["import_status"]} | {item["url"]}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    importer = subcommands.add_parser("import")
    importer.add_argument("export", type=Path)
    importer.add_argument("--vault", type=Path, action="append", default=[])
    importer.add_argument("--legacy", type=Path)
    importer.add_argument("--observations", type=Path, default=CATALOG.parent / "observations.json")
    search = subcommands.add_parser("search")
    search.add_argument("query", nargs="?", default="")
    search.add_argument("--region")
    search.add_argument("--status")
    args = parser.parse_args()

    if args.command == "import":
        import_catalog(args.export, args.vault, args.legacy, args.observations)
    else:
        search_catalog(args.query, args.region, args.status)


if __name__ == "__main__":
    main()
