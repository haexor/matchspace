#!/usr/bin/env python3
"""Interleaved frame-time runs of two viewer builds on the NVIDIA card (feature 031, moved out of feature 030).

Usage (from the repository root, outside `nix develop`, machine and card free):
    .venv/bin/python tools/frame_time_pair.py --old BUILD --new BUILD --scene SCENE --out FILE.json [--rounds 3] [--windows 5] [--player own-6] [--zoom 12]

Method of feature 029: tools/viewer_shot.py --frame-time --prime --headed --no-vsync --windows N (median of the windows after the first), 1280x800,
quality=standard by default (or --quality high), no grain, no cloth. The builds alternate (old, new, old, new, ...). Every run goes to the JSON file (build, ms, gpu, load before and after,
exit status, time); the screen shows only how many runs there are and whether all are valid, never the means, so that no number is read before a verdict
(a run before a blind round is a gate, the means are read afterwards). Pass the same build twice to learn the noise of the measure. Exit 1: a run failed.
A file lock serialises GPU use with the other tools (data/work/eval/gpu.lock). Tests: tests/test_frame_time_pair.py.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
QUERY = "film.grain=0&cloth=0"


def run_viewer(cmd: list, env: dict, cwd: Path):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def run_once(label: str, build: str, args, shot_png: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("PLAYWRIGHT_BROWSERS_PATH", "PLAYWRIGHT_GL_LIBRARY_PATH")}
    cmd = ["flock", str(ROOT / "data/work/eval/gpu.lock"), str(ROOT / ".venv/bin/python"), str(ROOT / "tools/viewer_shot.py"), args.scene, str(shot_png),
           "--time", str(args.time), "--player", args.player, "--mode", "follow", "--zoom", str(args.zoom), "--no-ui", "--width", "1280", "--height", "800",
           "--prime", "--headed", "--no-vsync", "--frame-time", "--windows", str(args.windows), "--build", build, "--query", f"quality={args.quality}&{QUERY}"]
    load = os.getloadavg()[0]
    done = run_viewer(cmd, env, ROOT)
    match = re.search(r"frame time: ([0-9.]+) ms .* on (.*)", done.stdout)
    return {"build": label, "ms": float(match.group(1)) if match else None, "gpu": match.group(2) if match else None, "loadBefore": load,
            "loadAfter": os.getloadavg()[0], "exit": done.returncode, "stderr": done.stderr[-500:], "time": time.strftime("%H:%M:%S")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--scene", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--windows", type=int, default=5)
    ap.add_argument("--quality", choices=("standard", "high", "low"), default="standard")
    ap.add_argument("--player", default="own-6")
    ap.add_argument("--zoom", type=int, default=12)
    ap.add_argument("--time", type=float, default=3.2)
    args = ap.parse_args(argv)
    if args.rounds < 1:
        ap.error("--rounds must be at least 1")
    if args.windows < 5:
        ap.error("--windows must be at least 5")
    (ROOT / "data/work/eval").mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shot_png = out.with_suffix(".png")
    runs = []
    for _ in range(args.rounds):
        for label, build in (("old", args.old), ("new", args.new)):
            runs.append(run_once(label, build, args, shot_png))
            out.write_text(json.dumps({"runs": runs}, indent=1))
    invalid = [r for r in runs if r["exit"] != 0 or r["ms"] is None or not r["gpu"] or "NVIDIA" not in r["gpu"]]
    print(f"{len(runs)} runs written to {out}: " + ("all valid" if not invalid else f"{len(invalid)} invalid"))
    return 1 if invalid else 0


if __name__ == "__main__":
    sys.exit(main())
