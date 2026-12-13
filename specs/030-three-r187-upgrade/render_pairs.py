#!/usr/bin/env python3
"""Renders the old and the new viewer build for every shot of the blind comparison (feature 030, tasks T015 and T016).

Usage (from the repository root, outside `nix develop` so that the browser runs on the NVIDIA card, with the two builds copied to
data/work/blind-030/builds/old and builds/new):
    .venv/bin/python specs/030-three-r187-upgrade/render_pairs.py [--only image|clip]

Writes under data/work/blind-030/ (git-ignored, shows minors): renders/*.png|mp4, manifest.json (input of tools/blind_compare.py build) and
numbers.json (changed-pixel shares and mean differences per pair). The numbers are collected here and printed nowhere: they stay unread until the
owner has judged every pair (spec FR-013).
"""
import argparse
import json
import os
from pathlib import Path
import subprocess

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "data" / "work" / "blind-030"
BASE = "cloth=0&film.grain=0"
NEW_BUILD = "new"
SIZE = ("--width", "1200", "--height", "800")
# (name, change, scene, seconds, player, zoom, quality, extra query). Standard is the level the viewer opens with; the close-ups of skin and
# fabric also run at high, where the physical shading is at its fullest.
IMAGES = [
    ("full-a", "full", "veo-szene-nah-ki", 3.2, "own-6", 0, "standard", ""),
    ("full-b", "full", "veo-szene-722", 8.0, "own-6", 0, "standard", ""),
    ("edges-a", "edges", "veo-szene-nah-ki", 3.2, "own-6", 6, "standard", ""),
    ("edges-b", "edges", "veo-szene-722", 8.0, "own-6", 6, "standard", ""),
    ("light-a", "lighting", "veo-szene-nah-ki", 3.2, "own-6", 12, "high", ""),
    ("light-b", "lighting", "veo-szene-722", 8.0, "own-6", 12, "high", ""),
    ("light-c", "lighting", "veo-szene-nah-ki", 1.2, "own-6", 12, "standard", ""),
    ("light-d", "lighting", "veo-szene-722", 3.0, "own-9", 12, "standard", ""),
    ("shadow-a", "shadow", "veo-szene-nah-ki", 5.0, "own-6", 8, "standard", ""),
    ("shadow-b", "shadow", "veo-szene-722", 6.0, "own-6", 8, "standard", ""),
    ("occl-a", "occlusion", "veo-szene-nah-ki", 8.0, "own-6", 3, "standard", ""),
    ("occl-b", "occlusion", "veo-szene-722", 1.0, "own-6", 3, "standard", ""),
    ("low-a", "other", "veo-szene-nah-ki", 3.2, "own-6", 6, "low", ""),
]
# Round 2 (T020): the occlusion preference of round 1 re-judged on more distance shots, same method, two controls.
IMAGES_R2 = [
    ("r2-a", "occlusion", "veo-szene-nah-ki", 8.0, "own-6", 3, "standard", ""),
    ("r2-b", "occlusion", "veo-szene-nah-ki", 2.0, "own-6", 3, "standard", ""),
    ("r2-c", "occlusion", "veo-szene-nah-ki", 5.5, "own-6", 4, "standard", ""),
    ("r2-d", "occlusion", "veo-szene-nah-ki", 9.0, "own-6", 2, "standard", ""),
    ("r2-e", "occlusion", "veo-szene-722", 1.0, "own-6", 3, "standard", ""),
    ("r2-f", "occlusion", "veo-szene-722", 5.0, "own-9", 3, "standard", ""),
    ("r2-g", "occlusion", "veo-szene-722", 12.0, "own-6", 4, "standard", ""),
    ("r2-h", "occlusion", "veo-szene-722", 18.0, "own-9", 2, "standard", ""),
]
# Round 3 (T020): after the bloom blur was restored, pairs with bright pitch lines (the new side is the build `new-bloom`).
IMAGES_R3 = [
    ("r3-a", "other", "veo-szene-nah-ki", 8.0, "own-6", 3, "standard", ""),
    ("r3-b", "other", "veo-szene-nah-ki", 2.0, "own-6", 3, "standard", ""),
    ("r3-c", "other", "veo-szene-nah-ki", 4.0, "own-6", 2, "standard", ""),
    ("r3-d", "other", "veo-szene-722", 1.0, "own-6", 3, "standard", ""),
    ("r3-e", "other", "veo-szene-722", 12.0, "own-6", 3, "standard", ""),
    ("r3-f", "other", "veo-szene-722", 18.0, "own-9", 2, "standard", ""),
]
CONTROLS = ("r3-a", "r3-e", "light-a", "edges-a", "r2-a", "r2-e")        # rendered a second time on the old build: two renderings of identical content
CLIPS = [("clip-a", "shadow", "veo-szene-nah-ki", "from=3&to=4&speed=0.25"), ("clip-b", "edges", "veo-szene-nah-ki", "from=6&to=7&speed=0.25")]


def shoot(build: str, scene: str, out: Path, query: str, *, time=None, player=None, zoom=0, clip=False) -> None:
    env = {k: v for k, v in os.environ.items() if k not in ("PLAYWRIGHT_BROWSERS_PATH", "PLAYWRIGHT_GL_LIBRARY_PATH")}
    cmd = [str(ROOT / ".venv/bin/python"), str(ROOT / "tools/viewer_shot.py"), scene, str(out), *SIZE, "--no-ui", "--prime", "--headed",
           "--build", str(WORK / "builds" / (NEW_BUILD if build == "new" else build)), "--query", query]
    if clip:
        cmd += ["--page", "compare", "--clip"]
    else:
        cmd += ["--time", str(time), "--player", player, "--mode", "follow", "--zoom", str(zoom)]
    done = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    if done.returncode != 0 or not out.exists():
        raise SystemExit(f"{scene} {query}: {done.stdout[-300:]} {done.stderr[-300:]}")


def difference(a: Path, b: Path) -> dict:
    x, y = cv2.imread(str(a)).astype(int), cv2.imread(str(b)).astype(int)
    d = np.abs(x - y)
    return {"changedOver24": float((d.max(axis=2) > 24).mean()), "meanAbs": float(d.mean())}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", choices=("image", "clip"))
    ap.add_argument("--round", type=int, choices=(1, 2, 3), default=1, help="2: the occlusion re-judgement (data/work/blind-030-r2/), 3: pairs with pitch lines against the restored bloom blur (blind-030-r3/)")
    args = ap.parse_args()
    only = args.only
    images, clips = {1: (IMAGES, CLIPS), 2: (IMAGES_R2, []), 3: (IMAGES_R3, [])}[args.round]
    work = WORK if args.round == 1 else WORK.with_name(f"blind-030-r{args.round}")
    global NEW_BUILD
    NEW_BUILD = "new-bloom" if args.round == 3 else "new"
    out = work / "renders"
    out.mkdir(parents=True, exist_ok=True)
    manifest, numbers = [], {}
    for name, change, scene, t, player, zoom, quality, extra in images if only != "clip" else []:
        query = f"quality={quality}&{BASE}" + (f"&{extra}" if extra else "")
        paths = {side: out / f"{name}-{side}.png" for side in ("old", "new")}
        for side, path in paths.items():                  # interleaved per shot, so slow drift of the machine hits both builds alike
            shoot(side, scene, path, query, time=t, player=player, zoom=zoom)
        manifest.append({"change": change, "kind": "image", "old": str(paths["old"]), "new": str(paths["new"])})
        numbers[name] = {"change": change, **difference(paths["old"], paths["new"])}
        if name in CONTROLS:
            again = out / f"{name}-old2.png"
            shoot("old", scene, again, query, time=t, player=player, zoom=zoom)
            manifest.append({"change": change, "kind": "image", "old": str(paths["old"]), "new": str(again), "control": True})
            numbers[f"{name}-control"] = {"change": change, **difference(paths["old"], again)}
    for name, change, scene, query in clips if only != "image" else []:
        paths = {side: out / f"{name}-{side}.mp4" for side in ("old", "new")}
        for side, path in paths.items():
            shoot(side, scene, path, f"quality=standard&{BASE}&{query}", clip=True)
        manifest.append({"change": change, "kind": "clip", "old": str(paths["old"]), "new": str(paths["new"])})
    suffix = "" if only is None else f"-{only}"
    (work / f"manifest{suffix}.json").write_text(json.dumps({"pairs": manifest}, indent=1))
    (work / f"numbers{suffix}.json").write_text(json.dumps(numbers, indent=1))
    print(f"{len(manifest)} pairs written to {work / f'manifest{suffix}.json'}")


if __name__ == "__main__":
    main()
