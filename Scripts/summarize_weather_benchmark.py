"""Summarize the frame rows written by UE's packaged weather benchmark."""

import argparse
import csv
import json
from math import ceil
from pathlib import Path
import re
from statistics import fmean


def read_frames(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        columns = next(reader)
        indices = {name: columns.index(name) for name in
                   ("FrameTime", "GPUTime", "GameThreadTime", "RenderThreadTime", "PhysicalUsedMB")}
        frames = {name: [] for name in indices}
        for row in reader:
            index = indices["FrameTime"]
            if index < len(row) and re.fullmatch(r"\d+(\.\d+)?", row[index]):
                for name, index in indices.items():
                    if index < len(row) and row[index]:
                        frames[name].append(float(row[index]))
    if not all(frames.values()):
        raise ValueError(f"Missing frame or memory samples in {path}")
    return frames


def summarize(frames):
    times = sorted(frames["FrameTime"])
    return {
        "frames": len(times),
        "average_fps": round(1000 / fmean(times), 2),
        "average_frame_ms": round(fmean(times), 2),
        "p95_frame_ms": round(times[ceil(.95 * len(times)) - 1], 2),
        "p99_frame_ms": round(times[ceil(.99 * len(times)) - 1], 2),
        "worst_frame_ms": round(times[-1], 2),
        "average_gpu_ms": round(fmean(frames["GPUTime"]), 2),
        "average_game_thread_ms": round(fmean(frames["GameThreadTime"]), 2),
        "average_render_thread_ms": round(fmean(frames["RenderThreadTime"]), 2),
        "peak_physical_mb": round(max(frames["PhysicalUsedMB"]), 1),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    folder = parser.parse_args().run_directory
    courses = []
    report = {"gpu": (folder / "gpu.txt").read_text(encoding="utf-8-sig").strip(),
              "resolution": "1920x1080", "rhi": "D3D12", "quality": "Epic", "conditions": {}}
    for weather in ("clear", "rain"):
        runs = []
        samples = {}
        for path in sorted(folder.glob(f"*-{weather}/Elderboom-{weather}.csv")):
            text = (path.parent / "run.log").read_text(encoding="utf-8", errors="replace")
            course = re.search(r"AB_WEATHER_BENCHMARK_COURSE \w+ length_cm=(.+)", text)
            completion = re.search(r"AB_WEATHER_BENCHMARK_OK \w+ measured_seconds=(\d+\.\d+) warmup_peak_ms=(\d+\.\d+)", text)
            if not (course and completion and f"AB_WEATHER_BENCHMARK_CAPTURE {weather} size=1920x1080" in text):
                raise ValueError(f"Missing successful course metadata for {path}")
            courses.append(course[1])
            frames = read_frames(path)
            for name, values in frames.items():
                samples.setdefault(name, []).extend(values)
            runs.append({"folder": path.parent.name, "seconds": float(completion[1]),
                         "warmup_peak_ms": float(completion[2]), **summarize(frames)})
        if len(runs) != 2:
            raise ValueError(f"Expected two {weather} passes, got {len(runs)}")
        report["conditions"][weather] = {**summarize(samples), "runs": runs}
    if len(set(courses)) != 1:
        raise ValueError("Course length or endpoints changed across passes")
    report["course_cm"] = float(courses[0].split()[0])
    output = folder / "summary.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(output)
    for weather, results in report["conditions"].items():
        print(f"{weather} {results['average_fps']:.2f} FPS, {results['p95_frame_ms']:.2f} ms p95")


if __name__ == "__main__":
    main()
