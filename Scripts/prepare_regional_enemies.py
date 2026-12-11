"""Extract the authored battle takes from the supplied, animated Dark Fantasy enemies."""

import argparse
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from prepare_encounter_intake import combine_skin, compact_payload, read_glb, write_glb


ARCHETYPES = {
    "Assassin": ("slash", "km_attack_thrust"),
    "Berserker": ("km_heavy_sweep_2h", "km_attack_overhead"),
    "Blademaster": ("km_attack_combo", "km_attack_thrust"),
    "Deepkin": ("km_attack_thrust", "km_attack_slash"),
    "Executioner": ("km_attack_overhead", "km_heavy_sweep_2h"),
    "Hellknight": ("km_attack_overhead", "km_attack_slash"),
    "Huntress": ("km_attack_thrust", "slash"),
    "IronSister": ("km_ground_slam", "km_attack_overhead"),
    "Minotaur": ("km_backhand_swat", "km_attack_overhead"),
    "Orc": ("km_attack_overhead_cleaver", "km_attack_overhead"),
    "PlagueHunter": ("km_attack_slash_canesword", "km_attack_thrust"),
    "Revenant": ("km_attack_overhead_sword", "km_attack_overhead"),
    "Shieldmaiden": ("km_attack_thrust", "km_attack_slash"),
}
RANGED_TAKES = {
    "Assassin": "km_throw_knives",
    "Crossbowman": "km_shoot_standing",
    "Huntress": "km_throw_overhand",
    "Ranger": "km_shoot_quick",
}

ROLES = {
    "Idle": ("km_idle_combat", "idle_inplace", "idle"),
    "Attack": ("km_attack_slash", "km_attack_overhead", "slash", "box_01"),
    "Run": ("km_run_forward_inplace", "run_inplace", "km_walk_forward_inplace", "walk_inplace"),
    "Hit": ("km_hit_front_inplace", "hit_to_body_01", "hurt"),
    "Guard": ("km_block", "km_guard_idle", "fold_arms", "frightened"),
    "Cast": ("cast_a_spell",),
    "Defeat": ("km_death_forward_inplace", "defeat_03", "defeat_02"),
}


def models(source):
    for archive in sorted(source.glob("dark-fantasy-*.zip")):
        with ZipFile(archive) as source_zip:
            members = [name for name in source_zip.namelist() if name.lower().endswith(".glb")
                       and "/weapons/" not in name.lower()]
        for name in members:
            member = PurePosixPath(name)
            character = member.stem
            if character not in ("Troll", "Cogpilgrim"):
                yield character, archive, name


def stage(output, asset):
    character, archive, member = asset
    with ZipFile(archive) as source:
        original = source.read(member)
    data, binary = read_glb(original)
    combine_skin(data, character)
    source_clips = {clip["name"]: clip for clip in data["animations"]}
    data["animations"] = []
    clips = {}
    for role, preferences in ROLES.items():
        candidates = ARCHETYPES.get(character, ()) + preferences if role == "Attack" else preferences
        selected = next((candidate for candidate in candidates if candidate in source_clips), None)
        if not selected:
            if role in ("Idle", "Attack", "Hit"):
                raise ValueError(f"{character} does not have a suitable {role} take")
            continue
        clip = source_clips[selected]
        seconds = max(data["accessors"][sampler["input"]]["max"][0] for sampler in clip["samplers"])
        clip["name"] = f"A_{character}_{role}"
        data["animations"].append(clip)
        clips[role] = {"source": selected, "seconds": seconds}
    final = output / f"{character}.glb"
    portable = final.with_suffix(".partial.glb")
    write_glb(portable, data, compact_payload(data, binary))
    portable.replace(final)
    return character, {"archive": archive.name, "member": member, "sha256": hashlib.sha256(original).hexdigest(),
                       "source_bytes": len(original), "staged_bytes": final.stat().st_size, "clips": clips,
                       "joints": len(data["skins"][0]["joints"]), "regional": True}


def keep_launcher_materials(data):
    def keep(array, slots, field):
        table = data.get(array, [])
        used = sorted({slot[field] for slot in slots if field in slot})
        new_indices = {old: new for new, old in enumerate(used)}
        for slot in slots:
            if field in slot:
                slot[field] = new_indices[slot[field]]
        data[array] = [table[index] for index in used]

    def texture_slots(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key.endswith("Texture") and isinstance(child, dict) and "index" in child:
                    yield child
                else:
                    yield from texture_slots(child)

    keep("materials", data["meshes"][0]["primitives"], "material")
    keep("textures", [slot for material in data["materials"] for slot in texture_slots(material)], "index")
    keep("images", data["textures"], "source")
    keep("samplers", data["textures"], "sampler")


def stage_ranged(output, asset):
    character, archive, member = asset
    with ZipFile(archive) as source:
        data, binary = read_glb(source.read(member))

    if character == "Crossbowman":
        # The source prop is separate from the body to allow equipping it on the firing pose.
        prop = next(node for node in data["nodes"] if node["name"] == "Crossbow_Static")
        launcher = dict(data, scenes=[{"nodes": [0]}], scene=0, nodes=[{"mesh": 0}],
                        meshes=[data["meshes"][prop["mesh"]]], skins=[], animations=[])
        launcher = deepcopy(launcher)
        keep_launcher_materials(launcher)
        write_glb(output / "SM_IronreachRailCrossbow.glb", launcher, compact_payload(launcher, binary))

    combine_skin(data, character)
    source_name = RANGED_TAKES[character]
    take = next(clip for clip in data["animations"] if clip["name"] == source_name)
    seconds = max(data["accessors"][sampler["input"]]["max"][0] for sampler in take["samplers"])
    take["name"] = f"A_{character}_Ranged"
    data["animations"] = [take]
    # Keep the skeleton and skin node for the animation translator, with no render materials.
    for mesh in data["meshes"]:
        for primitive in mesh["primitives"]:
            primitive.pop("material", None)
    for key in ("images", "materials", "samplers", "textures", "extensionsUsed", "extensionsRequired"):
        data.pop(key, None)
    write_glb(output / f"{character}-ranged.glb", data, compact_payload(data, binary))
    return character, {"source": source_name, "seconds": seconds}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--ranged-animations", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    assets = [entry for entry in models(args.source) if not args.only or entry[0] in args.only]
    if args.ranged_animations:
        staged = dict(stage_ranged(args.output, entry) for entry in assets if entry[0] in RANGED_TAKES)
        if not staged:
            raise ValueError("No matching ranged enemy sources")
        manifest = args.output / "RangedSources.json"
        report = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
        report.update(staged)
        manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Staged {len(staged)} original ranged enemy clips")
        return
    manifest = args.output / "IntakeSources.json"
    reports = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    failed = []
    with ThreadPoolExecutor(max_workers=3) as executor:
        for entry, result in [(item, executor.submit(stage, args.output, item)) for item in assets]:
            try:
                character, record = result.result()
                reports[character] = record
                print(f"Staged {character} ({len(record['clips'])} takes)", flush=True)
            except (ValueError, KeyError) as error:
                failed.append(entry[0])
                print(f"Could not stage {entry[0]}: {error}", flush=True)
    manifest.write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    if failed:
        raise SystemExit(f"Intake needs review for {', '.join(failed)}")


if __name__ == "__main__":
    main()
