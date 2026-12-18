#!/usr/bin/env python3
"""Renders old and new viewer builds for a list of shots and writes the manifest of tools/blind_compare.py (feature 031, moved out of feature 030).

Usage (from the repository root, outside `nix develop`):
    .venv/bin/python tools/blind_pairs.py --old BUILD --new BUILD --shots SHOTS.json --out DIR [--only image|clip] [--gpu intel|nvidia]

SHOTS.json: {"shots": [{"name", "change" (lower-case slug), "scene", "kind": "image"|"clip" (default image), "time", "player", "zoom", "page" (player|squad: the page of one figure or
the squad instead of the match viewer; then the frame and camera are in "query"), "crop": [x, y, width, height] (cut out of an image shot, for example
without the page's toolbar), "quality" (default standard), "query" (extra viewer parameters), "control": true (renders the old build a second time as a control pair)}]}. A build is a copy of
web/.output/public. Writes DIR/renders/*.png|mp4, DIR/manifest.json (input of `blind_compare.py build`) and DIR/numbers.json (changed-pixel share and mean
difference per pair). The numbers are written and never printed: they stay unread until the owner has judged every pair. Old and new are rendered in turn for
every shot so that slow drift of the machine hits both alike. `--gpu intel` (default) runs the browser on the integrated GPU, `nvidia` uses PRIME offload
(the card must be free). Everything shows minors: keep DIR under data/work/ (git-ignored). Exit 2: malformed shot list; exit 1: a render failed or is blank.
Contract: specs/031-figure-and-face-quality/contracts/gallery.md. Tests: tests/test_blind_pairs.py.
"""
import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASE_QUERY = "cloth=0&film.grain=0"
SIZE = (1200, 800)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
CHANGE = re.compile(r"[a-z][a-z0-9-]{0,31}")
ATTEMPTS = 2
PAGES = {"player", "squad"}   # pages that show one figure or the squad without the pitch (the shot gives the frame and camera in its query)


class ShotsError(Exception):
    pass


class RenderError(Exception):
    pass


def read_shots(path: Path) -> list:
    try:
        shots = json.loads(Path(path).read_text())["shots"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise ShotsError(f"cannot read the shot list {path}: {err}") from err
    if not isinstance(shots, list) or not shots:
        raise ShotsError("the shot list has no shots")
    seen = set()
    for i, s in enumerate(shots):
        if (not isinstance(s, dict) or not isinstance(s.get("name"), str) or not NAME.fullmatch(s["name"])
                or not isinstance(s.get("change"), str) or not CHANGE.fullmatch(s["change"]) or not isinstance(s.get("scene"), str)
                or not s["scene"].strip() or s.get("kind", "image") not in ("image", "clip")):
            raise ShotsError(f"shot {i}: needs name, change (a lower-case slug), scene and kind image|clip")
        if s["name"] in seen:
            raise ShotsError(f"shot {i}: the name {s['name']} is used twice")
        seen.add(s["name"])
        if s.get("page") is not None and (not isinstance(s["page"], str) or s["page"] not in PAGES):
            raise ShotsError(f"shot {i}: page must be one of {', '.join(sorted(PAGES))}")
        if s.get("page") and (not isinstance(s.get("player"), str) or not s["player"].strip()):
            raise ShotsError(f"shot {i}: a shot of the {s['page']} page needs a nonempty player id")
        if s.get("kind", "image") == "image" and not s.get("page") and (
            not isinstance(s.get("player"), str) or not s["player"].strip() or s.get("time") is None
        ):
            raise ShotsError(f"shot {i}: an image shot of the match viewer needs player and time")
        if s.get("time") is not None and (
            not isinstance(s["time"], (int, float)) or isinstance(s["time"], bool) or not math.isfinite(s["time"])
        ):
            raise ShotsError(f"shot {i}: time must be a finite number of seconds")
        if s.get("zoom") is not None and (not isinstance(s["zoom"], int) or isinstance(s["zoom"], bool) or s["zoom"] < 0):
            raise ShotsError(f"shot {i}: zoom must be a nonnegative whole number")
        if s.get("quality") is not None and s["quality"] not in ("standard", "high", "low"):
            raise ShotsError(f"shot {i}: quality must be standard, high or low")
        if s.get("query") is not None and not isinstance(s["query"], str):
            raise ShotsError(f"shot {i}: query must be a string")
        if s.get("control") is not None and not isinstance(s["control"], bool):
            raise ShotsError(f"shot {i}: control must be a boolean")
        if s.get("crop") is not None and (
            not isinstance(s["crop"], list) or len(s["crop"]) != 4
            or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in s["crop"])
            or s["crop"][2] == 0 or s["crop"][3] == 0
        ):
            raise ShotsError(f"shot {i}: crop is [x, y, width, height] in whole pixels")
        if s.get("distance") is not None and (not isinstance(s["distance"], str) or not s["distance"].strip()):
            raise ShotsError(f"shot {i}: distance must be a nonempty string")
    metric_keys = [s["name"] for s in shots if s.get("kind", "image") == "image"]
    metric_keys += [f"{s['name']}-control" for s in shots if s.get("kind", "image") == "image" and s.get("control")]
    if len(metric_keys) != len(set(metric_keys)):
        raise ShotsError("image shot names and generated control metric keys must be unique")
    return shots


def viewer_command(build: str, shot: dict, out: Path, *, gpu: str = "intel", size=SIZE, base: str = BASE_QUERY) -> list:
    query = f"quality={shot.get('quality', 'standard')}&{base}" + (f"&{shot['query']}" if shot.get("query") else "")
    cmd = [str(ROOT / ".venv/bin/python"), str(ROOT / "tools/viewer_shot.py"), shot["scene"], str(out), "--width", str(size[0]), "--height", str(size[1]),
           "--no-ui", "--headed", "--build", str(build), "--query", query]
    if gpu == "nvidia":
        cmd.append("--prime")
    if shot.get("kind", "image") == "clip":
        return cmd + ["--page", "compare", "--clip"]
    if shot.get("page"):
        return cmd + ["--page", shot["page"], "--player", shot["player"]]
    return cmd + ["--time", str(shot["time"]), "--player", shot["player"], "--mode", "follow", "--zoom", str(shot.get("zoom", 0))]


def run_viewer(cmd: list, env: dict, cwd: Path):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def render_shot(build, shot: dict, out: Path, *, gpu: str = "intel", size=SIZE, base: str = BASE_QUERY) -> Path:
    """Renders one shot of one build into `out`; raises RenderError when the browser fails or the picture is blank."""
    env = {k: v for k, v in os.environ.items() if k not in ("PLAYWRIGHT_BROWSERS_PATH", "PLAYWRIGHT_GL_LIBRARY_PATH")}
    out.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(ATTEMPTS):       # a page can fail to load once for reasons of the machine (network change, a busy host): one more try
        out.unlink(missing_ok=True)
        done = run_viewer(viewer_command(build, shot, out, gpu=gpu, size=size, base=base), env, ROOT)
        if done.returncode == 0 and out.exists():
            break
    else:
        raise RenderError(f"{shot['name']} ({build}): exit {done.returncode} {done.stdout[-200:]} {done.stderr[-200:]}")
    if out.suffix == ".png":
        image = cv2.imread(str(out))
        if image is not None and shot.get("crop"):             # the page's toolbar stays out of the picture
            x, y, w, h = shot["crop"]
            image = image[y:y + h, x:x + w]
            if image.size == 0:
                raise RenderError(f"{shot['name']} ({build}): the crop is outside the picture")
            cv2.imwrite(str(out), image)
        if image is None or image.size == 0 or float(image.std()) < 2.0:
            raise RenderError(f"{shot['name']} ({build}): the picture is blank")
    return out


def difference(a: Path, b: Path) -> dict:
    x, y = cv2.imread(str(a)).astype(int), cv2.imread(str(b)).astype(int)
    d = np.abs(x - y)
    return {"changedOver24": float((d.max(axis=2) > 24).mean()), "meanAbs": float(d.mean())}


def render_pairs(old, new, shots: list, out: Path, *, only=None, gpu: str = "intel", size=SIZE, base: str = BASE_QUERY) -> tuple:
    renders = out / "renders"
    renders.mkdir(parents=True, exist_ok=True)
    manifest, numbers = [], {}
    for s in shots:
        kind = s.get("kind", "image")
        if only and only != kind:
            continue
        ext = "png" if kind == "image" else "mp4"
        paths = {side: renders / f"{s['name']}-{side}.{ext}" for side in ("old", "new")}
        for side, build in (("old", old), ("new", new)):
            render_shot(build, s, paths[side], gpu=gpu, size=size, base=base)
        pair = {"name": s["name"], "change": s["change"], "kind": kind, "old": str(paths["old"]), "new": str(paths["new"])}
        if s.get("distance") is not None:
            pair["distance"] = s["distance"]
        manifest.append(pair)
        if kind == "image":
            numbers[s["name"]] = {"change": s["change"], **difference(paths["old"], paths["new"])}
        if s.get("control"):
            again = renders / f"{s['name']}-old2.{ext}"
            render_shot(old, s, again, gpu=gpu, size=size, base=base)
            control_pair = {**pair, "new": str(again), "control": True}
            manifest.append(control_pair)
            if kind == "image":
                numbers[f"{s['name']}-control"] = {"change": s["change"], **difference(paths["old"], again)}
    return manifest, numbers


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--shots", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", choices=("image", "clip"))
    ap.add_argument("--gpu", choices=("intel", "nvidia"), default="intel")
    ap.add_argument("--base", default=BASE_QUERY, help="query parameters every shot gets (default: no cloth, no grain)")
    args = ap.parse_args(argv)
    try:
        shots = read_shots(Path(args.shots))
    except ShotsError as err:
        print(f"blind_pairs: {err}", file=sys.stderr)
        return 2
    out = Path(args.out)
    try:
        manifest, numbers = render_pairs(args.old, args.new, shots, out, only=args.only, gpu=args.gpu, base=args.base)
    except RenderError as err:
        print(f"blind_pairs: render failed: {err}", file=sys.stderr)
        return 1
    suffix = f"-{args.only}" if args.only else ""
    (out / f"manifest{suffix}.json").write_text(json.dumps({"pairs": manifest}, indent=1))
    (out / f"numbers{suffix}.json").write_text(json.dumps(numbers, indent=1))
    print(f"{len(manifest)} pairs written to {out / f'manifest{suffix}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
