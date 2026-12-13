#!/usr/bin/env python3
"""Interleaved frame-time runs of the old and the new viewer build on the NVIDIA card (feature 030, task T018).

Usage (from the repository root, outside `nix develop`, machine and card free, both builds in data/work/blind-030/builds/):
    .venv/bin/python specs/030-three-r187-upgrade/frame_time.py [--rounds 3]

Method of feature 029: tools/viewer_shot.py --frame-time --prime --headed --no-vsync --windows 5 (median of the windows after the first), scene
veo-szene-nah-ki, player own-6, zoom 12, 1280x800, quality=high, no grain, no cloth. Old and new alternate within every round. The result goes to
data/work/blind-030/numbers-frame.json and is printed nowhere (it stays unread until the owner has judged, spec FR-013).
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "data" / "work" / "blind-030"
QUERY = "quality=high&film.grain=0&cloth=0"


def run(build: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("PLAYWRIGHT_BROWSERS_PATH", "PLAYWRIGHT_GL_LIBRARY_PATH")}
    cmd = ["flock", str(ROOT / "data/work/eval/gpu.lock"), str(ROOT / ".venv/bin/python"), str(ROOT / "tools/viewer_shot.py"), "veo-szene-nah-ki",
           str(WORK / "frame-shot.png"), "--time", "3.2", "--player", "own-6", "--mode", "follow", "--zoom", "12", "--no-ui", "--width", "1280",
           "--height", "800", "--prime", "--headed", "--no-vsync", "--frame-time", "--windows", "5", "--build", str(WORK / "builds" / build),
           "--query", QUERY]
    load = os.getloadavg()[0]
    done = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    match = re.search(r"frame time: ([0-9.]+) ms .* on (.*)", done.stdout)
    return {"build": build, "ms": float(match.group(1)) if match else None, "gpu": match.group(2) if match else None, "loadBefore": load,
            "loadAfter": os.getloadavg()[0], "exit": done.returncode, "time": time.strftime("%H:%M:%S")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rounds", type=int, default=3)
    runs = []
    for _ in range(ap.parse_args().rounds):
        runs += [run("old"), run("new")]
        (WORK / "numbers-frame.json").write_text(json.dumps({"runs": runs}, indent=1))
    print(f"{len(runs)} runs written")


if __name__ == "__main__":
    main()
