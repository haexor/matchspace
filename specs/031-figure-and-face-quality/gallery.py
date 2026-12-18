#!/usr/bin/env python3
"""The gallery of the inventory (feature 031, tasks T013 and T014): current players at six shot types, rendered from one build.

Usage (from the repository root, outside `nix develop`):
    .venv/bin/python specs/031-figure-and-face-quality/gallery.py --build data/work/figure-face-031/builds/start [--only D0|D1|D2|D2n|D3|D3q] [--scene SCENE] [--gpu intel|nvidia]

Distances (research R3): D0 wide, D1 broadcast, D2 close (the match viewer following one moving player at zoom 0, 6 and 12 wheel steps), D2n the player page
(neutral T-pose, whole body, studio light), D3 face front and D3q face three-quarter view. Writes data/work/figure-face-031/gallery/<id>.png, gallery.json
(shot id, file, scene, player, distance, pose and pending pixel-height fields) and one contact sheet per scene and distance.
The pictures show minors: they stay under data/work/ (git-ignored). Exit 1: a shot failed or is blank; exit 2: malformed shot list.
Contract: specs/031-figure-and-face-quality/contracts/gallery.md. Test: tests/test_gallery_shots.py.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "work" / "figure-face-031" / "gallery"
# scene: (moment of the moving shots in seconds, frame of the player page, players). The players cover both teams, light and dark skin, hair colours, broad and slim
# builds, a goalkeeper and the referee; `veo-szene-nah-ki` has image-AI faces for 19 players (and standard faces where the video holds too little), `veo-szene-722`
# is the panorama scene with standard faces only.
SCENES = {
    "veo-szene-nah-ki": (3.2, 80, ["own-15", "own-6", "own-1003", "own-1008", "opponent-1001", "opponent-7", "opponent-1004", "opponent-1008"]),
    "veo-szene-722": (8.0, 200, ["own-6", "own-9", "own-1", "own-2", "opponent-5", "opponent-7", "opponent-17"]),
}
PAGE_CROP = [0, 96, 1200, 704]   # the player page has a toolbar of 96 px on top of the 1200x800 picture
SHORT = {"veo-szene-nah-ki": "nahki", "veo-szene-722": "p722"}
# distance: (label, kind of shot, quality, zoom steps or camera of the player page "height,distance,turn"; the camera looks at the point at `height`,
# the head centre of the youth figure is at about 1.3 m)
DISTANCES = {
    "D0": ("wide, moving", "follow", "standard", 0),
    "D1": ("broadcast, moving", "follow", "standard", 6),
    "D2": ("close, moving", "follow", "high", 12),
    "D2n": ("close, neutral pose, whole body", "page", "high", "0.85,3.6,0"),
    "D3": ("face, front", "page", "high", "1.32,0.5,0"),
    "D3q": ("face, three-quarter", "page", "high", "1.32,0.5,35"),
}


def build_shots(scenes=None) -> list:
    shots = []
    for scene, (seconds, frame, players) in SCENES.items():
        if scenes and scene not in scenes:
            continue
        for player in players:
            for key, (label, kind, quality, how) in DISTANCES.items():
                shot = {"name": f"g-{SHORT[scene]}-{player}-{key}", "change": "gallery", "scene": scene, "kind": "image", "player": player, "quality": quality,
                        "distance": key, "pose": "moving" if kind == "follow" else "neutral"}
                if kind == "follow":
                    shot.update(time=seconds, zoom=how)
                else:
                    shot.update(page="player", query=f"cam={how}&turn=0&tpose=1&frame={frame}", crop=PAGE_CROP)
                shots.append(shot)
    return shots


def contact_sheets(rendered: list, out: Path) -> list:
    """One sheet per scene and distance: the players side by side, labelled with their ids (the gallery is not blind)."""
    import cv2
    import numpy as np
    sheets = []
    groups = {}
    for s in rendered:
        groups.setdefault((s["scene"], s["distance"]), []).append(s)
    for (scene, distance), group in groups.items():
        tiles = []
        for s in group:
            image = cv2.imread(str(out / f"{s['name']}.png"))
            if image is None:
                continue
            scale = 360 / image.shape[1]
            tile = cv2.resize(image, (360, max(1, int(image.shape[0] * scale))), interpolation=cv2.INTER_AREA)
            cv2.putText(tile, s["player"], (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(tile, s["player"], (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
            tiles.append(tile)
        if not tiles:
            continue
        columns = 4
        height = max(t.shape[0] for t in tiles)
        rows = []
        for i in range(0, len(tiles), columns):
            row = tiles[i:i + columns]
            row += [np.zeros((height, 360, 3), np.uint8)] * (columns - len(row))
            rows.append(np.hstack([cv2.copyMakeBorder(t, 0, height - t.shape[0], 0, 0, cv2.BORDER_CONSTANT) for t in row]))
        path = out / f"sheet-{SHORT[scene]}-{distance}.png"
        cv2.imwrite(str(path), np.vstack(rows))
        sheets.append(str(path))
    return sheets


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", required=True)
    ap.add_argument("--only", choices=sorted(DISTANCES))
    ap.add_argument("--scene", choices=sorted(SCENES))
    ap.add_argument("--gpu", choices=("intel", "nvidia"), default="intel")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import blind_pairs as bp
    shots = [s for s in build_shots([args.scene] if args.scene else None) if not args.only or s["distance"] == args.only]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    build = str(Path(args.build).resolve())
    meta = out / "gallery.json"
    previous = json.loads(meta.read_text()) if meta.exists() else None
    previous_build = str(Path(previous["build"]).resolve()) if previous and previous.get("build") else None
    if previous and previous_build != build:
        print(f"gallery: {meta} belongs to a different build; use a separate output directory", file=sys.stderr)
        return 2
    rendered, failed = [], []
    for s in shots:
        try:
            bp.render_shot(args.build, s, out / f"{s['name']}.png", gpu=args.gpu)
            rendered.append({**s, "file": f"{s['name']}.png", "playerHeightPx": None, "headHeightPx": None,
                             "measurementStatus": "pending", "console": "clean"})
        except bp.RenderError as err:
            failed.append(f"{s['name']}: {err}")
            print(f"gallery: {err}", file=sys.stderr)
    attempted = {s["name"] for s in shots}
    existing = [] if previous is None else [e for e in previous["shots"]
        if e["name"] not in attempted and (out / e.get("file", f"{e['name']}.png")).exists()]
    meta.write_text(json.dumps({"build": build, "shots": existing + rendered, "failed": failed}, indent=1))
    sheets = contact_sheets(existing + rendered, out)
    print(f"{len(rendered)} of {len(shots)} shots rendered, {len(sheets)} contact sheets, {len(failed)} failed -> {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
