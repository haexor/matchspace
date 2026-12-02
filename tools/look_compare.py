#!/usr/bin/env python3
"""Judgement sheets for the owner: render next to the video at chosen moments, before and after a change (022 research R9, SC-001).

    python tools/look_compare.py SCENE --label before|after-<story>|final [--moments FILE] [--build DIR] [--quality standard]

SCENE is the folder under web/data/; camera, clip and detections come from the fidelity report's inputs (fidelity/inputs.json). Per
moment and comparison region (one per lens, tools/scene_reference.py) the viewer renders the scene from the video lens through the
fidelity hook (tools/fidelity_render.py: the same framing as the video, no camera look), and the sheet shows the video frame and the
render side by side. Close-ups: for each close-up player the box of their silhouette at every moment, cut from video and render and
enlarged. Numbers: the median Lab of the render's skin pixels per close-up player and, when a `before` numbers file exists, the CIEDE2000
difference to it and whether the order dark to light is kept (SC-003).

The moments file (default data/work/look/SCENE/moments.json) is `{ "frames": [..], "players": [..] }`; players default to
DEFAULT_PLAYERS. `--build` renders with another viewer build (for `before`: a copy of main's web/.output/public). Writes
data/work/look/SCENE/<label>/*.png and data/work/look/SCENE/numbers-<label>.json. The pictures show minors and never leave data/work/
(git-ignored); only the numbers go into specs/022-photoreal-rendering/checks.md. Tests: tests/test_look_compare.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data" / "work"
DEFAULT_PLAYERS = ("own-15", "own-5", "own-1003", "own-6")
SHEET_HEIGHT = 540        # px of a region pair on the moment sheet
CLOSE_HEIGHT = 360        # px of a close-up pair
CLOSE_PAD = 6             # px around a silhouette's box
MIN_SKIN = 8              # skin pixels a close-up needs for its colour
ORDER_TOLERANCE = 1.0     # L*: two players closer than this count as equally light (their order is noise)
LABEL_COLOUR = (255, 255, 255)


def look_dir(scene, label=None, work=WORK):
    """data/work/look/SCENE[/label]; refuses names that would leave it."""
    for part in (scene, label):
        if part is not None and (not part or "/" in part or "\\" in part or part in (".", "..")):
            raise ValueError(f"not a plain name: {part!r}")
    out = Path(work) / "look" / scene
    return out / label if label else out


def read_moments(path, frames_in_scene):
    """(frames, players) of a moments file; frames outside the scene are dropped, players default to DEFAULT_PLAYERS."""
    data = json.loads(Path(path).read_text())
    frames = sorted({int(f) for f in data.get("frames", []) if 0 <= int(f) < frames_in_scene})
    if not frames:
        raise ValueError(f"{path}: no frames inside the scene (0..{frames_in_scene - 1})")
    return frames, list(data.get("players") or DEFAULT_PLAYERS)


def to_height(image, height):
    h, w = image.shape[:2]
    return cv2.resize(image, (max(1, round(w * height / h)), height), interpolation=cv2.INTER_CUBIC if height > h else cv2.INTER_AREA)


def labelled(image, text):
    out = image.copy()
    cv2.putText(out, text, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(out, text, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, LABEL_COLOUR, 1, cv2.LINE_AA)
    return out


def side_by_side(video, render, height, title=""):
    """Video left, render right, both at `height`, with a 4 px gap."""
    v, r = to_height(video, height), to_height(render, height)
    gap = np.full((height, 4, 3), 40, np.uint8)
    return np.hstack([labelled(v, f"video {title}".strip()), gap, labelled(r, "render")])


def stack(rows, gap=6):
    """Rows of different widths, left-aligned, on a dark ground."""
    width = max(r.shape[1] for r in rows)
    parts = []
    for r in rows:
        parts += [np.pad(r, ((0, gap), (0, width - r.shape[1]), (0, 0)), constant_values=24)]
    return np.vstack(parts)


def box_of(mask, pad=CLOSE_PAD):
    """[x0, y0, x1, y1) of a bool mask, padded and kept inside the picture; None for an empty mask."""
    ys, xs = np.nonzero(mask)
    if not len(ys):
        return None
    h, w = mask.shape
    return max(0, xs.min() - pad), max(0, ys.min() - pad), min(w, xs.max() + pad + 1), min(h, ys.max() + pad + 1)


def skin_lab(render_bgr, player_mask, region_code):
    """Median Lab (L 0..100) of the render's skin pixels of one player, or None below MIN_SKIN."""
    import fidelity_measure as fm
    sel = player_mask & (region_code == fm.REGIONS.index("skin"))
    if sel.sum() < MIN_SKIN:
        return None
    lab = cv2.cvtColor(np.asarray(render_bgr, np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    return np.median(lab[sel], axis=0)


def compare(numbers, before):
    """Adds skinDeltaE per player and orderKept against a `before` numbers dict: no pair of players swaps its order dark to light by
    more than ORDER_TOLERANCE (players about equally light before or after may swap)."""
    import fidelity_measure as fm
    now, then = numbers["skin"], before.get("skin", {})
    common = [p for p in now if now[p] is not None and then.get(p) is not None]
    numbers["skinDeltaE"] = {p: round(float(fm.ciede2000(now[p], then[p])), 2) for p in common}
    numbers["orderKept"] = all((then[a][0] - then[b][0]) * (now[a][0] - now[b][0]) >= 0
                               or max(abs(then[a][0] - then[b][0]), abs(now[a][0] - now[b][0])) < ORDER_TOLERANCE
                               for i, a in enumerate(common) for b in common[i + 1:])
    return numbers


def run(scene, label, moments_path, build, quality):
    import fidelity_camera as fc
    import fidelity_measure as fm
    import fidelity_render
    import fidelity_report as fr
    import fidelity_video as fv
    import scene_reference
    import veo_camera
    import video_io
    folder = ROOT / "web" / "data" / scene
    inputs = fr.resolve_inputs(folder)
    meta, tracks = scene_reference.load_scene(folder)
    cam = veo_camera.load(ROOT / inputs["camera"])
    frames, players = read_moments(moments_path, meta["frames"])
    out = look_dir(scene, label)
    out.mkdir(parents=True, exist_ok=True)
    cap = video_io.open_video(ROOT / inputs["video"])
    rows_by_frame, close_rows, skin = {f: [] for f in frames}, {p: [] for p in players}, {p: [] for p in players}
    for lens_index, *box in scene_reference.regions(meta, tracks, cam, fr.REGION_MARGIN):
        lens = veo_camera.LENSES[lens_index]
        view = fc.region_view(cam, lens, box)
        session = fidelity_render.RenderSession(scene, view, fc.remap_tables(cam, lens, box, view), quality, build=build)
        try:
            for f in frames:
                video = fv.read_region(cap, fv.video_frames(f)[0], lens_index, box)
                render = session.beauty_ids(f)
                rows_by_frame[f].append(side_by_side(video, render["beauty"], SHEET_HEIGHT, f"frame {f} · {lens}"))
                code, region = fm.decode_ids(render["ids"])
                masks = fm.silhouettes(code, session.legend["entities"])
                for p in players:
                    if p not in masks:
                        continue
                    lab = skin_lab(render["beauty"], masks[p], region)
                    if lab is not None:
                        skin[p].append(lab)
                    b = box_of(masks[p])
                    if b is not None:
                        x0, y0, x1, y1 = b
                        close_rows[p].append(side_by_side(video[y0:y1, x0:x1], render["beauty"][y0:y1, x0:x1], CLOSE_HEIGHT, f"{p} · {f}"))
        finally:
            session.close()
    for f, rows in rows_by_frame.items():
        if rows:
            cv2.imwrite(str(out / f"moment-{f:04d}.png"), stack(rows))
    for p, rows in close_rows.items():
        if rows:
            cv2.imwrite(str(out / f"closeup-{p}.png"), stack(rows))
    numbers = {"scene": scene, "label": label, "quality": quality, "frames": frames,
               "skin": {p: ([round(float(v), 2) for v in np.median(s, axis=0)] if s else None) for p, s in skin.items()}}
    before_path = look_dir(scene) / "numbers-before.json"
    if label != "before" and before_path.exists():
        compare(numbers, json.loads(before_path.read_text()))
    atomic_write.write_json(look_dir(scene) / f"numbers-{label}.json", numbers, trailing_newline=True, indent=1)
    return numbers


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--label", required=True)
    ap.add_argument("--moments", help="moments file (default data/work/look/SCENE/moments.json)")
    ap.add_argument("--build", help="viewer build to render with (a copy of web/.output/public), default this checkout's")
    ap.add_argument("--quality", choices=("high", "standard", "low"), default="standard")
    a = ap.parse_args(argv)
    moments = Path(a.moments) if a.moments else look_dir(a.scene) / "moments.json"
    numbers = run(a.scene, a.label, moments, a.build, a.quality)
    for p, lab in numbers["skin"].items():
        extra = f"  ΔE {numbers['skinDeltaE'][p]}" if p in numbers.get("skinDeltaE", {}) else ""
        print(f"{p:16s} skin Lab {lab}{extra}")
    if "orderKept" in numbers:
        print(f"order dark to light kept: {numbers['orderKept']}")
    print(f"-> {look_dir(a.scene, a.label).relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
