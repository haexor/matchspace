#!/usr/bin/env python3
"""Face of each player as the video shows it: skin, head shape and hairline (019 US4, FR-015, FR-016, research R14).

    python tools/face_video.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json [--every 2] [--dry-run]

Frames in which a player faces the camera (nose, both eyes confident and the nose between the eyes and the ears: the head turned less than
about 45° from the viewing ray) and the head is at least MIN_HEAD_PX wide, inside the person masks of the comparison regions (cached by
tools/body_girth.py). Per frame: the crown is the top of the mask above the eyes, the eyes lie at half the head height (chin = eyes +
(eyes − crown)); shape = head width at the eyes / head height; skin = median of the mask pixels of the lower two thirds of the head that
are of skin colour and far from the player's hair colour; hairline = share of the head height from the crown down the middle column to
the first skin pixel. Per value a split-half check over alternating frames: halves that disagree beyond their noise leave the value
null. A player without MIN_FRAMES usable frames gets `source: default` with the reason. Writes `looks.faceVideo.<player> = { skin,
shape, hairline, frames, source, reason }` and the origins faceSkin, faceShape, hairline. Only reads the video; no image-AI picture is
touched. Tests: tests/test_face_video.py.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import fidelity_measure as fm  # noqa: E402
import provenance  # noqa: E402

CONF = 0.5
MIN_HEAD_PX = 12
MIN_FRAMES = 6
INNER = 0.7              # the nose lies within the inner share of the eye span (and of the ear span when both ears are seen)
HAIR_DE = 15.0           # ΔE00 from the player's hair colour below which a head pixel is hair
SKIN_HUE = (25.0, 85.0)  # hue angle h_ab (°) of skin, widened for faces in shade
SKIN_CHROMA = (5.0, 50.0)
SKIN_L = 12.0
SKIN_HALVES_DE = 5.0     # ΔE00 between the halves' skin above which the skin stays null
MIN_TOLERANCE = {"shape": 0.03, "hairline": 0.03}   # smallest disagreement of the halves that counts, below the pixel steps
HAIRLINE = (0.05, 0.45)  # possible hairline (share of the head height from the crown): above the eyes at 0.5
SOURCE = "video-face"


def frontal(kp) -> bool:
    """True when the head faces the camera (keypoints COCO, (17, 3))."""
    kp = np.asarray(kp, float)
    if min(kp[0, 2], kp[1, 2], kp[2, 2]) < CONF:
        return False
    def inside(a, b):
        lo, hi = sorted((kp[a, 0], kp[b, 0]))
        margin = (1 - INNER) / 2 * (hi - lo)
        return hi - lo > 0 and lo + margin <= kp[0, 0] <= hi - margin
    return inside(1, 2) and (min(kp[3, 2], kp[4, 2]) < CONF or inside(3, 4))


def skin_pixels(lab, hair_lab=None):
    """Bool of pixels (…, 3 Lab) of skin colour, far from the hair colour when it is known."""
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
    out = (lab[..., 0] > SKIN_L) & (chroma > SKIN_CHROMA[0]) & (chroma < SKIN_CHROMA[1]) & (hue > SKIN_HUE[0]) & (hue < SKIN_HUE[1])
    if hair_lab is not None:
        out &= fm.ciede2000(lab, np.asarray(hair_lab, float)) > HAIR_DE
    return out


def head_measure(image, mask, kp, hair_lab=None) -> dict | None:
    """{skin (Lab), shape, hairline, width} of one frontal head (BGR crop, person mask, keypoints), or None when it is not measurable."""
    kp = np.asarray(kp, float)
    if not frontal(kp):
        return None
    cx, eye_y = int(round(kp[0, 0])), float(kp[[1, 2], 1].mean())
    h, w = mask.shape
    if not 0 <= cx < w:
        return None
    column = np.flatnonzero(mask[:int(eye_y), cx])
    if not len(column):
        return None
    crown = int(column[0])
    height = 2.0 * (eye_y - crown)
    row = mask[int(round(eye_y))] if 0 <= int(round(eye_y)) < h else np.zeros(w, bool)
    left = right = cx
    while left > 0 and row[left - 1]:
        left -= 1
    while right < w - 1 and row[right + 1]:
        right += 1
    width = right - left + 1
    if width < MIN_HEAD_PX or height < MIN_HEAD_PX:
        return None
    lab = cv2.cvtColor(np.asarray(image, np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    chin = min(h, int(round(crown + height)))
    lower = np.zeros(mask.shape, bool)
    lower[int(round(crown + height / 3)):chin, left:right + 1] = True
    skin = lower & mask & skin_pixels(lab, hair_lab)
    if skin.sum() < 4:
        return None
    middle = skin_pixels(lab[crown:chin, cx], hair_lab) & mask[crown:chin, cx]
    first = np.flatnonzero(middle)
    hairline = float(first[0]) / height if len(first) else None
    if hairline is not None and not HAIRLINE[0] <= hairline <= HAIRLINE[1]:
        hairline = None                          # below the eyes: a forehead in shade, not the hairline
    return {"skin": np.median(lab[skin], axis=0), "shape": width / height, "hairline": hairline, "width": width}


def _halves_agree(values, tolerance) -> bool:
    a, b = np.asarray(values[0::2], float), np.asarray(values[1::2], float)
    if len(a) < 2 or len(b) < 2:
        return False
    noise = 2.0 * np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return abs(a.mean() - b.mean()) <= max(noise, tolerance)


def lab_to_rgb(lab):
    rgb = cv2.cvtColor(np.asarray(lab, np.float32).reshape(1, 1, 3), cv2.COLOR_Lab2RGB)[0, 0]
    return [int(round(float(np.clip(v, 0, 1)) * 255)) for v in rgb]


def decide(samples) -> dict:
    """looks.faceVideo entry from the per-frame measures [(frame, measure)] of one player."""
    samples = [m for _, m in sorted(samples, key=lambda s: s[0]) if m]
    if len(samples) < MIN_FRAMES:
        return {"skin": None, "shape": None, "hairline": None, "frames": len(samples), "source": "default",
                "reason": "no usable face" if not samples else "too few frontal frames"}
    skins = np.array([m["skin"] for m in samples])
    halves = float(fm.ciede2000(np.median(skins[0::2], axis=0), np.median(skins[1::2], axis=0)))
    out = {"skin": lab_to_rgb(np.median(skins, axis=0)) if halves <= SKIN_HALVES_DE else None, "frames": len(samples),
           "source": "video", "reason": None}
    for key in ("shape", "hairline"):
        values = [m[key] for m in samples if m[key] is not None]
        ok = len(values) >= MIN_FRAMES and _halves_agree(values, MIN_TOLERANCE[key])
        out[key] = round(float(np.median(values)), 4) if ok else None
    if out["skin"] is None and out["shape"] is None and out["hairline"] is None:
        out.update(source="default", reason="halves disagree")
    return out


def apply(meta, decisions) -> None:
    looks = meta.setdefault("looks", {})
    looks["faceVideo"] = decisions
    for p, d in decisions.items():
        for key, attribute in (("skin", "faceSkin"), ("shape", "faceShape"), ("hairline", "hairline")):
            provenance.record(meta, p, attribute, *(("measured", SOURCE) if d[key] is not None else ("default", "unreadable")))


def collect(folder, cam, clip, detections, every=2) -> dict:
    """{player: [(frame, measure)]} over the comparison regions (person masks and keypoints of tools/body_girth.py)."""
    import body_girth
    import fidelity_video as fv
    import scene_reference
    import veo_camera
    import video_io
    meta, tracks = scene_reference.load_scene(folder)
    ids = [e["id"] for e in meta["entities"] if e["kind"] == "player"]
    hair = {p: (meta.get("looks", {}).get("hair", {}).get(p) or {}).get("colour") for p in ids}
    hair_lab = {p: (cv2.cvtColor(np.float32([[c]]) / 255.0, cv2.COLOR_RGB2Lab)[0, 0] if c else None) for p, c in hair.items()}
    frames = list(range(0, meta["frames"], every))
    cap = video_io.open_video(clip)
    out = {p: [] for p in ids}
    clip_layout = fv.layout(cam)
    for k, (lens_index, *box) in enumerate(scene_reference.regions(meta, tracks, cam, body_girth.REGION_MARGIN)):
        cache = folder / "fidelity" / ("girth.npz" if k == 0 else f"girth-{veo_camera.LENSES[lens_index]}.npz")
        video = body_girth.video_masks(clip, detections, lens_index, box, frames, ids, cache, None, clip_layout)
        for f in frames:
            masks, assign, kp = video[f]
            wanted = [p for p, mi in assign.items() if mi is not None and frontal(kp[p])]
            if not wanted:
                continue
            image = fv.read_region(cap, fv.video_frames(f, clip_layout.fps)[0], lens_index, box, clip_layout.lenses)
            for p in wanted:
                out[p].append((f, head_measure(image, masks[assign[p]], kp[p], hair_lab[p])))
    return out


def main(argv=None) -> int:
    import veo_camera
    import json
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene"), ap.add_argument("camera"), ap.add_argument("clip"), ap.add_argument("detections")
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    folder = Path(a.scene)
    samples = collect(folder, veo_camera.load(a.camera), a.clip, a.detections, a.every)
    decisions = {p: decide(s) for p, s in samples.items()}
    for p, d in decisions.items():
        print(f"{p:16s} {d['source']:8s} frames {d['frames']:3d}  skin {d['skin']}  shape {d['shape']}  hairline {d['hairline']}"
              + (f"  ({d['reason']})" if d["reason"] else ""))
    if not a.dry_run:
        meta = json.loads((folder / "meta.json").read_text())
        apply(meta, decisions)
        atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
