#!/usr/bin/env python3
"""Light of a scene from its video: sun direction, softness and sky share from the players' shadows (019 US3, FR-012, research R11).

    python tools/light_estimate.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json BACKGROUND.png [--every 5] [--debug DIR] [--fit-grade] [--dry-run]

Per sampled frame and player, the ground in a disc around the foot point (pitch coordinates, put into the image with the camera) is compared
with the median background of the run: pixels darker by the ratio SHADOW_RATIO at the same chromaticity (CHROMA_DIFF) are shadow; pixels
inside a detected person's box above its foot band are left out (the body, not its shadow). An elongated shadow (MIN_ELONGATION, at least
MIN_LENGTH long) gives the azimuth (away from the foot is away from the sun), the elevation (tan e = h / L, L the tip where the darkening
falls to half), the penumbra (10–90 % of the darkening across the shadow) and the contrast c = shadow / lit, which is the sky's share of the
ground irradiance (A / (A + S · sin e) = c). Fewer than MIN_SHADOW_FRAMES such shadows: the light is diffuse ("no shadows found:
overcast"), `sun: null`, no direction is invented. A goal's static shadow in the background is a second estimate (cross-check only).
The viewer normalises the lights so that a horizontal surface renders its albedo (the pitch photo shows its video colours).
`--fit-grade` renders calibration frames through the fidelity hook and fits a colour grade (3 × 3 matrix and offset, robust least
squares over the background pixels) only when the pitch ΔE is above PITCH_DE; it is kept as `gradeCandidate` and applied by the viewer
only with `--apply-grade` (tools/light_grade.py). Writes `meta.light` and `looks.origin.scene.light`;
`--debug DIR` (inside data/work/) writes the per-shadow estimates and a top view of the shadow points. Tests: tests/test_light_estimate.py.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import provenance  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHADOW_RATIO = (0.45, 0.9)   # brightness of shadow against the background median
CHROMA_DIFF = 0.03           # largest difference of the rg chromaticity: a shadow keeps the ground's colour
RADIUS, STEP = 3.0, 0.05     # m: ground disc around a foot point and its grid
LANE = 0.1                   # m: half width of the strip along the shadow's axis for its length
MIN_POINTS = 30
MIN_LENGTH = 0.5             # m
MIN_ELONGATION = 2.0         # major / minor axis
MIN_SHADOW_FRAMES = 20
PLAYER_HEIGHT = 1.6          # m, when the scene has none for a player
GOAL_HEIGHT = 2.44
GOAL_RADIUS = 6.0           # m: ground around a goal for its static shadow
FOOT_BAND = 0.12             # lowest share of a person box that may hold its own shadow
PITCH_DE = 3.0               # ΔE00 of the pitch after normalisation above which a colour grade is fitted


def disc(radius=RADIUS, step=STEP):
    r = np.arange(-radius, radius + step / 2, step)
    xy = np.stack(np.meshgrid(r, r), axis=-1).reshape(-1, 2)
    return xy[np.hypot(xy[:, 0], xy[:, 1]) <= radius]


def shadow_mask(seen, background):
    """(mask, ratio) of ground samples (n, 3) against the background (n, 3), both BGR."""
    s, b = seen.sum(axis=1), background.sum(axis=1)
    ratio = s / np.maximum(b, 1e-6)
    chroma = np.abs(seen[:, 1:] / np.maximum(s, 1e-6)[:, None] - background[:, 1:] / np.maximum(b, 1e-6)[:, None]).max(axis=1)
    mask = (ratio >= SHADOW_RATIO[0]) & (ratio <= SHADOW_RATIO[1]) & (chroma < CHROMA_DIFF)
    return mask, ratio


def _profile(values, weights, step=STEP):
    """Mean of weights in bins of values (start 0); bin centres and means (NaN in empty bins)."""
    idx = np.floor(values / step).astype(int)
    n = idx.max() + 1 if len(idx) else 0
    total, count = np.bincount(idx, weights, n), np.bincount(idx, None, n)
    with np.errstate(invalid="ignore"):
        return (np.arange(n) + 0.5) * step, total / count


def _crossing(centres, profile, level):
    """First bin centre from the start at which the profile has fallen to `level` (linear between the bins)."""
    for i in range(1, len(profile)):
        a, b = profile[i - 1], profile[i]
        if not np.isnan(a) and not np.isnan(b) and a > level >= b:
            return centres[i - 1] + (a - level) / (a - b) * (centres[i] - centres[i - 1])
    return None


def shadow_shape(offsets, mask, ratio, height):
    """Shape of one shadow from ground samples around its caster (offsets (n, 2) m from the foot point): {contact, contrast} for a round
    contact shadow, else also {sunAzimuthDeg, elevationDeg, lengthM, penumbraM}; None with too few shadow points."""
    pts = offsets[mask]
    if len(pts) < MIN_POINTS:
        return None
    dark = 1.0 - ratio
    core = mask & (dark >= 0.9 * dark[mask].max())
    out = {"contact": True, "contrast": round(float(np.median(ratio[core])), 4)}
    w, v = np.linalg.eigh(np.cov(pts.T))
    axis = v[:, 1] * (1 if v[:, 1] @ pts.mean(axis=0) >= 0 else -1)
    elongation = math.sqrt(w[1] / max(w[0], 1e-9))
    along, across = offsets @ axis, offsets @ np.array([-axis[1], axis[0]])
    lane = (np.abs(across) < LANE) & (along >= 0)
    centres, prof = _profile(along[lane], dark[lane])
    tip = _crossing(centres, prof, 0.5 * np.nanmax(prof)) if len(prof) else None
    if tip is None or tip < MIN_LENGTH or elongation < MIN_ELONGATION:
        return out
    strip = (along > 0.3 * tip) & (along < 0.7 * tip)
    centres, prof = _profile(np.abs(across[strip]), dark[strip])
    top = np.nanmax(prof)
    inner, outer = _crossing(centres, prof, 0.9 * top), _crossing(centres, prof, 0.1 * top)
    out.update(contact=False, sunAzimuthDeg=round((math.degrees(math.atan2(axis[1], axis[0])) + 180.0) % 360.0, 2) % 360.0,
               elevationDeg=round(math.degrees(math.atan2(height, tip)), 2), lengthM=round(float(tip), 3),
               penumbraM=None if inner is None or outer is None else round(float(outer - inner), 3))
    return out


def sky_share(contrast):
    """Share of the sky in the ground irradiance from the shadow contrast c = A / (A + S · sin e)."""
    return float(np.clip(contrast, 0.0, 1.0))


def _circular(degrees):
    a = np.radians(degrees)
    c, s = np.cos(a).mean(), np.sin(a).mean()
    mean = math.degrees(math.atan2(s, c)) % 360.0
    spread = math.degrees(math.sqrt(max(-2.0 * math.log(max(math.hypot(c, s), 1e-12)), 0.0)))
    return mean, spread


def aggregate(shapes, frames, goal=None) -> dict:
    """meta.light from the shadow shapes of all players and frames (data-model "Light estimate")."""
    shapes = [s for s in shapes if s]
    sun = [s for s in shapes if not s["contact"]]
    contrast = float(np.median([s["contrast"] for s in (sun or shapes)])) if shapes else None
    evidence = {"playerShadows": len(sun), "goalShadow": goal, "frames": frames}
    if len(sun) < MIN_SHADOW_FRAMES:
        return {"source": "default", "sun": None, "ambient": {"colour": [1.0, 1.0, 1.0], "share": 1.0}, "sunColour": [1.0, 1.0, 1.0],
                "softness": {"penumbraM": None, "contrast": None if contrast is None else round(contrast, 4)}, "grade": None,
                "evidence": evidence, "reason": "no shadows found: overcast"}
    azimuth, spread = _circular([s["sunAzimuthDeg"] for s in sun])
    penumbra = [s["penumbraM"] for s in sun if s["penumbraM"] is not None]
    return {"source": "measured",
            "sun": {"azimuthDeg": round(azimuth, 2) % 360.0, "elevationDeg": round(float(np.median([s["elevationDeg"] for s in sun])), 2),
                    "spreadDeg": round(spread, 2), "samples": len(sun)},
            "ambient": {"colour": [1.0, 1.0, 1.0], "share": round(sky_share(contrast), 4)}, "sunColour": [1.0, 1.0, 1.0],
            "softness": {"penumbraM": round(float(np.median(penumbra)), 3) if penumbra else None, "contrast": round(contrast, 4)},
            "grade": None, "evidence": evidence, "reason": None}


def validate(light) -> list:
    """Problems of a meta.light block (empty when valid)."""
    out = []
    sun = light.get("sun")
    if sun is not None:
        if not 0 <= sun.get("azimuthDeg", -1) < 360:
            out.append("sun.azimuthDeg outside [0, 360)")
        if not 0 < sun.get("elevationDeg", 0) < 90:
            out.append("sun.elevationDeg outside (0, 90)")
    share = (light.get("ambient") or {}).get("share")
    if share is None or not 0 <= share <= 1:
        out.append("ambient.share outside [0, 1]")
    if light.get("source") not in ("measured", "default"):
        out.append("source is neither measured nor default")
    return out


def fit_grade(render, video, rounds=3) -> dict:
    """Colour grade video ≈ matrix · render + offset (sRGB 0..1, (n, 3) each), robust: residuals above 3 MAD are dropped per round."""
    x = np.column_stack([render, np.ones(len(render))])
    keep = np.ones(len(render), bool)
    for _ in range(rounds):
        b, *_ = np.linalg.lstsq(x[keep], video[keep], rcond=None)
        res = np.linalg.norm(x @ b - video, axis=1)
        mad = np.median(np.abs(res[keep] - np.median(res[keep]))) + 1e-6
        keep = res <= np.median(res[keep]) + 3 * 1.4826 * mad
    return {"matrix": np.round(b[:3].T, 4).tolist(), "offset": np.round(b[3], 4).tolist()}


def needs_grade(pitch_de) -> bool:
    return pitch_de is not None and pitch_de > PITCH_DE


def sample(image, uv):
    """BGR samples (n, 3) at pixels uv (bilinear); NaN outside the image."""
    h, w = image.shape[:2]
    inside = (uv[:, 0] >= 0) & (uv[:, 0] < w - 1) & (uv[:, 1] >= 0) & (uv[:, 1] < h - 1)
    out = np.full((len(uv), 3), np.nan)
    if inside.any():
        m = uv[inside].astype(np.float32).reshape(-1, 1, 2)
        out[inside] = cv2.remap(image, m[..., 0], m[..., 1], cv2.INTER_LINEAR).reshape(-1, 3)
    return out


def _bodies(boxes):
    """Person boxes without their foot band: [(x0, y0, x1, y_foot_band)]."""
    return [(b[0], b[1], b[2], b[3] - FOOT_BAND * (b[3] - b[1])) for b in boxes]


def ground_shape(cam, lenses, frame, background, centre, height, boxes):
    """Shadow shape of a caster standing at `centre` (pitch m) in one frame (BGR, lenses stacked), or None."""
    import veo_camera
    offsets = disc()
    pts = np.column_stack([offsets + centre, np.zeros(len(offsets))])
    half = frame.shape[0] // 2
    for li, lens in enumerate(lenses):
        uv = veo_camera.project(cam, lens, pts)
        if np.isnan(uv).any() or not ((uv[:, 0] > 0) & (uv[:, 0] < frame.shape[1]) & (uv[:, 1] > 0) & (uv[:, 1] < half)).all():
            continue
        seen = sample(frame[li * half:(li + 1) * half], uv)
        bg = sample(background[li * half:(li + 1) * half], uv)
        valid = ~np.isnan(seen[:, 0]) & ~np.isnan(bg[:, 0])
        for x0, y0, x1, y1 in _bodies(boxes.get(lens, [])):
            valid &= ~((uv[:, 0] >= x0) & (uv[:, 0] <= x1) & (uv[:, 1] >= y0) & (uv[:, 1] <= y1))
        mask, ratio = shadow_mask(np.nan_to_num(seen), np.nan_to_num(bg, nan=1.0))
        return shadow_shape(offsets[valid], mask[valid], ratio[valid], height)
    return None


def goal_shape(cam, lenses, background, centre, radius=GOAL_RADIUS):
    """Static shadow of a goal in the background median: the ground around the goal against its own median colour (the lit ground)."""
    import veo_camera
    offsets = disc(radius, 2 * STEP)
    pts = np.column_stack([offsets + centre, np.zeros(len(offsets))])
    half = background.shape[0] // 2
    for li, lens in enumerate(lenses):
        uv = veo_camera.project(cam, lens, pts)
        seen = sample(background[li * half:(li + 1) * half], np.nan_to_num(uv, nan=-1.0))
        valid = ~np.isnan(seen[:, 0])
        if valid.mean() < 0.8:
            continue
        lit = np.median(seen[valid], axis=0)
        mask, ratio = shadow_mask(seen[valid], np.broadcast_to(lit, seen[valid].shape))
        return shadow_shape(offsets[valid], mask, ratio, GOAL_HEIGHT)
    return None


def main(argv=None) -> int:
    import scene_reference
    import veo_camera
    import video_io
    import fidelity_video as fv
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene"), ap.add_argument("camera"), ap.add_argument("clip"), ap.add_argument("detections"), ap.add_argument("background")
    ap.add_argument("--every", type=int, default=5)
    ap.add_argument("--debug")
    ap.add_argument("--fit-grade", action="store_true")
    ap.add_argument("--apply-grade", action="store_true", help="with --fit-grade: let the viewer apply the grade (owner decision)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.debug and not Path(a.debug).resolve().is_relative_to((ROOT / "data" / "work").resolve()):
        raise SystemExit("--debug must be inside data/work/ (the images show the pitch of a youth match)")
    folder = Path(a.scene)
    meta, tracks = scene_reference.load_scene(folder)
    cam, background = veo_camera.load(a.camera), cv2.imread(a.background).astype(np.float32)
    det = json.loads(Path(a.detections).read_text())
    players = [(i, e) for i, e in enumerate(meta["entities"]) if e["kind"] == "player"]
    cap = video_io.open_video(a.clip)
    shapes, frames = [], list(range(0, meta["frames"], a.every))
    for f in frames:
        vf = fv.video_frames(f)[0]
        cap.set(cv2.CAP_PROP_POS_FRAMES, vf)
        ok, image = cap.read()
        if not ok:
            continue
        boxes = {lens: det["frames"][min(vf, len(det["frames"]) - 1)].get(lens, []) for lens in veo_camera.LENSES}
        for i, e in players:
            xy = tracks[f, i, :2]
            if not np.isnan(xy[0]):
                s = ground_shape(cam, veo_camera.LENSES, image.astype(np.float32), background, xy, e.get("build", {}).get("heightM", PLAYER_HEIGHT), boxes)
                shapes.append(dict(s, player=e["id"], frame=f) if s else None)
    goal = None
    for side in (-1, 1):
        g = goal_shape(cam, veo_camera.LENSES, background, np.array([side * meta["pitch"]["length"] / 2, 0.0]))
        if g and not g["contact"]:
            goal = {k: g[k] for k in ("sunAzimuthDeg", "elevationDeg")}
    light = aggregate(shapes, len(frames), goal)
    problems = validate(light)
    if problems:
        raise SystemExit(f"invalid light estimate: {problems}")
    print(json.dumps(light, indent=1))
    if a.debug:
        out = Path(a.debug)
        out.mkdir(parents=True, exist_ok=True)
        atomic_write.write_json(out / "shadows.json", [s for s in shapes if s], indent=1)
    if a.dry_run:
        return 0
    meta["light"] = light
    provenance.record_scene(meta, "light", light["source"], "player-shadows" if light["source"] == "measured" else "overcast")
    atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    if a.fit_grade:
        import light_grade
        light_grade.run(folder, meta, cam, apply=a.apply_grade)
    return 0


if __name__ == "__main__":
    sys.exit(main())
