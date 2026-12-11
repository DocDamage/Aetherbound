"""Prepare the regional soundtrack and the SFX library for Unreal's WAV importer."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import wave
from zipfile import ZipFile


def identifier(value):
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_")


def convert(source, destination, ffmpeg):
    if destination.is_file():
        with wave.open(str(destination), "rb") as audio:
            if audio.getsampwidth() == 2 and audio.getframerate() == 48000 and audio.getnframes() > 0:
                return
    temporary = destination.with_suffix(".partial.wav")
    subprocess.run(
        [ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-i", str(source),
         "-map_metadata", "-1", "-ar", "48000", "-c:a", "pcm_s16le", str(temporary)],
        check=True,
    )
    temporary.replace(destination)


def collect_music(folder, staging, extracted):
    packs = {}
    for archive in sorted(folder.glob("*.zip")):
        pack = identifier(archive.stem.split(" — ", 1)[0].title())
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if pack in packs:
            if packs[pack] != digest:
                raise ValueError(f"{archive.name} differs from the other copy of {pack}")
            continue
        packs[pack] = digest
        seen = set()
        with ZipFile(archive) as source:
            for member in source.namelist():
                input_name = PurePosixPath(member)
                if input_name.suffix.lower() not in (".mp3", ".wav"):
                    continue
                track = re.search(r"\b(\d{1,2})\.\s", input_name.stem)
                if not track or int(track.group(1)) in seen:
                    raise ValueError(f"Invalid or repeated track number in {archive.name}: {input_name.name}")
                number = int(track.group(1))
                seen.add(number)
                stem = f"M_{number:02d}"
                relative = Path("Music", pack, f"{stem}.wav")
                release_title = re.sub(r"[^\x20-\x7E]", " ", input_name.stem[track.end():]).strip()
                title = re.sub(r"\s+", " ", release_title)
                input_path = extracted / pack / f"{stem}{input_name.suffix.lower()}"
                input_path.parent.mkdir(parents=True, exist_ok=True)
                with source.open(member) as stream, input_path.open("wb") as target:
                    shutil.copyfileobj(stream, target)
                yield input_path, staging / relative, {
                    "file": relative.as_posix(), "kind": "music", "title": title,
                    "pack": pack, "track": number, "source": f"{archive.name}/{member}",
                }
        if seen != set(range(1, 21)):
            raise ValueError(f"{archive.name} does not have all twenty numbered tracks")


def collect_effects(folder, staging):
    names = set()
    for source in sorted(folder.rglob("*.wav")):
        relative = source.relative_to(folder)
        kind = "ambient" if relative.parts[0].casefold() == "loops" else "effect"
        category = "Ambient" if kind == "ambient" else identifier(source.parent.name)
        label = identifier(source.stem.removeprefix("ESM_MVG_"))
        stem = f"S_{label[:90]}"
        key = (category.casefold(), stem.casefold())
        if key in names:
            suffix = hashlib.sha256(relative.as_posix().encode()).hexdigest()[:8]
            stem += f"_{suffix}"
        names.add(key)
        output = Path("Effects", category, f"{stem}.wav")
        yield source, staging / output, {
            "file": output.as_posix(), "kind": kind, "category": category, "source": relative.as_posix(),
        }


def main(args):
    staging = args.output.resolve()
    jobs = list(collect_music(args.ost, staging, staging / "Extracted"))
    jobs += list(collect_effects(args.sfx, staging))
    for _, destination, _ in jobs:
        destination.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [executor.submit(convert, source, destination, args.ffmpeg) for source, destination, _ in jobs]
        for future in futures:
            future.result()
    (staging / "AudioSources.json").write_text(
        json.dumps([record for _, _, record in jobs], ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Prepared {len(jobs)} audio sources in {staging}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ost", required=True, type=Path)
    parser.add_argument("--sfx", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--workers", default=4, type=int)
    main(parser.parse_args())
