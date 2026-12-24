#!/usr/bin/env python3
"""Skin, hair and boot colours of the players matched to the video (019 US2, FR-009, research R10).

    python tools/looks_calibrate.py SCENE [--rounds 2] [--attributes hair,boots] [--frames 10] [--quality high] [--dry-run]

SCENE is the folder under web/data/; camera, clip and detections come from the fidelity report's inputs (fidelity/inputs.json). The
scene is rendered through the viewer's fidelity hook (as tools/fidelity_report.py, one region per lens) on calibration frames that keep
at least GAP frames away from the report moments, so the report stays a held-out measurement. Per player and attribute the median linear
RGB of the render's region (skin without the head: the face is an image-AI picture) and of the part in the video, found by the person's
keypoints (forearms and knees, top of the head, below the ankles; not the render's pixels, which land on shirt or grass for thin parts), give a
ratio per frame; the tint is multiplied by the median ratio (each channel, at most a factor MAX_STEP per round) and the scene rendered
again, `--rounds` times. Attributes with fewer than MIN_FRAMES measurable frames keep their value and origin.

Writes `looks.skinVideo.<p>` (the skin tone from the video; `looks.skin`, the image-AI one, stays), `looks.hair.<p>.colour`,
`looks.kit.players.<p>.boots`, their origins (measured, video-calibration) and `looks.calibration = { frames, rounds }`, which the
report lists. The image-AI pictures stay unchanged on disk; the viewer brings the skin of an image-AI face to `skinVideo` (owner decision
2026-12-02: the image AI makes every player equally light, dark players must not get light skin). The skin is better taken from
tools/skin_video.py (the median of many video frames, one render for the light); `--attributes skin` stays for comparison. Run it after
the colour grade (tools/light_estimate.py --apply-grade): the render then has the video's exposure, so the tint is the skin
itself. --dry-run restores the scene afterwards.
Tests: tests/test_looks_calibrate.py, tests/test_looks_calibrate_video.py, tests/test_looks_calibrate_skin.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import fidelity_camera as fc  # noqa: E402
import fidelity_measure as fm  # noqa: E402
import fidelity_report as fr  # noqa: E402
import fidelity_video as fv  # noqa: E402
import keeper_role  # noqa: E402
import provenance  # noqa: E402
import scene_reference  # noqa: E402
import veo_camera  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ATTRIBUTES = ("skin", "hair", "boots")
REGION_OF = {"skin": "skin", "hair": "hair", "boots": "boots"}
ORIGIN_OF = {"skin": "skin", "hair": "hairColour", "boots": "boots"}
GAP = 3              # calibration frames keep this many frames away from every report moment (±2 left out)
MIN_FRAMES = 8
MIN_PIXELS = 6
HEAD_SHARE = 1 / 6   # the top of the silhouette left out of the skin (face)
MAX_STEP = 1.6       # largest change of a channel per round (factor)
CONF = 0.5           # keypoint confidence
SKIN_HUE = (40.0, 85.0)     # hue angle h_ab (°) of human skin in daylight; saturated red shirts lie below, grass far above
SKIN_CHROMA = (6.0, 45.0)   # chroma C*ab of skin; a red shirt is more saturated
SKIN_L = 8.0                # L* below which a pixel is shadow, not measurable skin (dark skin in an underexposed video lies near 20)
HAIR_A = -2.0               # hair is never green: a* below this is grass at the head's edge
TINT_HUE = (35.0, 75.0)     # hue angle of a whole skin tint (narrower than for single pixels: light to dark skin lies at 45-70°)
TINT_CHROMA = (10.0, 45.0)  # chroma of a whole skin tint (a grey-beige of 12 at hue 80° is no skin)
SLEEVE_DE = 15.0     # ΔE00 from the shirt below which a forearm pixel is a sleeve
SOURCE = "video-calibration"   # data-model source token


def srgb_to_linear(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255.0


def calibration_frames(frames, moments, count=10, gap=GAP):
    """`count` frames spread over the scene, each at least `gap` frames from every report moment."""
    allowed = [f for f in range(frames) if all(abs(f - m) >= gap for m in moments)]
    if not allowed:
        return []
    picks = np.linspace(0, len(allowed) - 1, min(count, len(allowed)) + 2)[1:-1]
    return sorted({allowed[int(round(i))] for i in picks})


def render_medians(beauty, region, wanted=ATTRIBUTES) -> dict:
    """{attribute: render linear RGB} of one player: the median of the render's region (eroded by 1 px); skin without the top HEAD_SHARE
    of the silhouette (the face is an image-AI picture). region: (H, W) region code, -1 outside the player."""
    out = {}
    rows = np.flatnonzero((region >= 0).any(axis=1))
    if not len(rows):
        return out
    head_end = rows[0] + int(round(HEAD_SHARE * (rows[-1] - rows[0] + 1)))
    kernel = np.ones((3, 3), np.uint8)
    for attr in wanted:
        sel = cv2.erode((region == fm.REGIONS.index(REGION_OF[attr])).astype(np.uint8), kernel) > 0
        if attr == "skin":
            sel[:head_end] = False
        if sel.sum() >= MIN_PIXELS:
            out[attr] = srgb_to_linear(np.median(beauty[sel][:, ::-1], axis=0))     # BGR -> RGB
    return out


def _ok(kp, *i):
    return all(kp[j, 2] >= CONF for j in i)


def _poly(shape, polygon):
    inside = np.zeros(shape, np.uint8)
    cv2.fillPoly(inside, [np.round(polygon).astype(np.int32)], 1)
    return inside > 0


def video_parts(shape, kp) -> dict:
    """{attribute: (H, W) bool} where the video shows the part, from the person's keypoints (COCO): skin on the forearms (elbow → wrist,
    30–95 %: no gloves) and around the knees (hip → knee 75–100 %, knee → ankle 0–15 %: between shorts and socks), hair above the eyes
    inside the head's width, boots below the ankles (100–130 % of the shank)."""
    kp = np.asarray(kp, float)
    out = {}
    skin = np.zeros(shape, bool)
    for e, w in ((7, 9), (8, 10)):
        if _ok(kp, e, w):
            length = float(np.hypot(*(kp[w, :2] - kp[e, :2])))
            skin |= _poly(shape, keeper_role._band(kp[e, :2], kp[w, :2], 0.3, 0.95, max(1.5, 0.15 * length)))
    for h, k, a in ((11, 13, 15), (12, 14, 16)):
        if _ok(kp, h, k, a):
            width = max(1.5, 0.12 * float(np.hypot(*(kp[k, :2] - kp[h, :2]))))
            skin |= _poly(shape, keeper_role._band(kp[h, :2], kp[k, :2], 0.75, 1.0, width))
            skin |= _poly(shape, keeper_role._band(kp[k, :2], kp[a, :2], 0.0, 0.15, width))
    out["skin"] = skin
    boots = np.zeros(shape, bool)
    for k, a in ((13, 15), (14, 16)):
        if _ok(kp, k, a):
            length = float(np.hypot(*(kp[a, :2] - kp[k, :2])))
            boots |= _poly(shape, keeper_role._band(kp[k, :2], kp[a, :2], 1.0, 1.3, max(1.5, 0.12 * length)))
    out["boots"] = boots
    hair = np.zeros(shape, bool)
    head = [j for j in (1, 2, 3, 4) if kp[j, 2] >= CONF]
    if len(head) >= 2:
        cx = float(kp[head, 0].mean())
        eye_y = float(kp[[j for j in head if j in (1, 2)] or head, 1].mean())
        width = float(np.ptp(kp[head, 0]))
        if _ok(kp, 5, 6):
            width = max(width, 0.35 * float(np.hypot(*(kp[6, :2] - kp[5, :2]))))
        width = max(width, 3.0)
        hair = _poly(shape, np.array([[cx - 0.45 * width, eye_y - 0.9 * width], [cx + 0.45 * width, eye_y - 0.9 * width],
                                      [cx + 0.45 * width, eye_y - 0.3 * width], [cx - 0.45 * width, eye_y - 0.3 * width]]))
    out["hair"] = hair
    return out


def video_medians(image, lab, mask, kp, wanted=ATTRIBUTES) -> dict:
    """{attribute: video linear RGB} of one person, found by their keypoints and not by the render's pixels (the silhouettes overlap too
    little for thin parts such as forearms: research R10). Skin keeps only pixels of skin colour (SKIN_HUE, SKIN_CHROMA, SKIN_L) that
    differ from the shirt, shorts and socks by more than SLEEVE_DE (sleeves, hems, an arm in front of the shirt); hair drops green
    pixels (HAIR_A)."""
    parts = video_parts(mask.shape, kp)
    garments = [c for c in keeper_role.part_colours(lab, mask, kp).values() if c is not None]   # shirt, shorts, socks
    lab = cv2.cvtColor(np.asarray(image, np.float32) / 255.0, cv2.COLOR_BGR2Lab)   # per pixel unsmoothed: red next to grass blurs to skin
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
    out = {}
    for attr in wanted:
        sel = parts[attr] & mask
        if attr == "hair":
            sel &= lab[..., 1] > HAIR_A
        if attr == "skin":
            sel &= (lab[..., 0] > SKIN_L) & (chroma > SKIN_CHROMA[0]) & (chroma < SKIN_CHROMA[1])
            sel &= (hue > SKIN_HUE[0]) & (hue < SKIN_HUE[1])
            for garment in garments:
                if sel.any():
                    ys, xs = np.nonzero(sel)
                    sel[ys, xs] = fm.ciede2000(lab[ys, xs], garment) > SLEEVE_DE
        if sel.sum() >= MIN_PIXELS:
            out[attr] = srgb_to_linear(np.median(image[sel][:, ::-1], axis=0))
    return out


def step(samples) -> np.ndarray | None:
    """Median video/render ratio per channel over the frames [(render, video)], limited to MAX_STEP; None below MIN_FRAMES."""
    if len(samples) < MIN_FRAMES:
        return None
    ratios = [v / np.maximum(r, 1e-4) for r, v in samples]
    return np.clip(np.median(ratios, axis=0), 1 / MAX_STEP, MAX_STEP)


def hex_to_rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def get_tint(looks, attr, pid):
    """Current tint (sRGB 0..255) or None when the scene has none for the player. Skin: the video's tone, else the one the figure shows
    (its image-AI face's skin, else the image-AI skin)."""
    if attr == "skin":
        face = (looks.get("face", {}).get(pid) or {}).get("skin")
        return looks.get("skinVideo", {}).get(pid) or face or looks.get("skin", {}).get(pid)
    if attr == "hair":
        return (looks.get("hair", {}).get(pid) or {}).get("colour")
    boots = ((looks.get("kit", {}).get("players", {}) or {}).get(pid) or {}).get("boots")
    return hex_to_rgb(boots) if boots else None


def set_tint(looks, attr, pid, rgb):
    rgb = [int(round(float(v))) for v in np.clip(rgb, 0, 255)]
    if attr == "skin":
        looks.setdefault("skinVideo", {})[pid] = rgb
    elif attr == "hair":
        looks["hair"][pid]["colour"] = rgb
    else:
        looks["kit"]["players"][pid]["boots"] = "#{:02x}{:02x}{:02x}".format(*rgb)


def plausible(attr, rgb) -> bool:
    """Whether a tint can be the attribute at all: skin of skin colour (TINT_HUE, TINT_CHROMA, SKIN_L), hair not green (HAIR_A); boots
    any colour. A step that leaves the range is a measurement that went wrong (pixels of grass or kit), not the player."""
    if attr == "boots":
        return True
    lab = cv2.cvtColor(np.float32([[np.clip(rgb, 0, 255)]]) / 255.0, cv2.COLOR_RGB2Lab)[0, 0]
    if attr == "hair":
        return bool(lab[1] > HAIR_A)
    chroma, hue = float(np.hypot(lab[1], lab[2])), float(np.degrees(np.arctan2(lab[2], lab[1])))
    return bool(lab[0] > SKIN_L and TINT_CHROMA[0] < chroma < TINT_CHROMA[1] and TINT_HUE[0] < hue < TINT_HUE[1])


def apply_steps(meta, steps) -> list:
    """Multiplies each tint by its step (linear RGB); returns [(player, attribute, old, new)]. A result that is not plausible for the
    attribute keeps the old tint."""
    changed = []
    for (pid, attr), s in steps.items():
        old = get_tint(meta["looks"], attr, pid)
        if old is None or s is None:
            continue
        new = linear_to_srgb(srgb_to_linear(old) * s)
        if not plausible(attr, new):
            print(f"{pid} {attr}: {old} -> {[int(round(v)) for v in new]} is not plausible, kept", flush=True)
            continue
        set_tint(meta["looks"], attr, pid, new)
        changed.append((pid, attr, old, get_tint(meta["looks"], attr, pid)))
    return changed


def measure_round(scene, folder, meta, tracks, cam, inputs, frames, attributes, quality):
    """{(player, attribute): [(render, video)]} over the frames and regions of one render of the scene."""
    import fidelity_render
    players = [e["id"] for e in meta["entities"] if e["kind"] == "player"]
    ids = [e["id"] for e in meta["entities"]]
    samples = {}
    for k, (lens_index, *box) in enumerate(scene_reference.regions(meta, tracks, cam, fr.REGION_MARGIN)):
        lens = veo_camera.LENSES[lens_index]
        view = fc.region_view(cam, lens, box)
        cache = folder / "fidelity" / ("calibration.npz" if k == 0 else f"calibration-{lens}.npz")
        video = fv.video_side(ROOT / inputs["video"], ROOT / inputs["detections"], lens_index, box, frames, players, cache)
        session = fidelity_render.RenderSession(scene, view, fc.remap_tables(cam, lens, box, view), quality)
        try:
            for f in frames:
                render = session.beauty_ids(f)
                code, region = fm.decode_ids(render["ids"])
                sil = fm.silhouettes(code, ids)
                v = video[f]
                lab = fm.to_lab(v["image"])
                for pid in players:
                    mi = v["assign"].get(pid)
                    if mi is None or pid not in sil:
                        continue
                    others = [m for i, m in enumerate(v["masks"]) if i != mi]
                    if fm.covered(fm.kp_box(v["kp"][pid]), others) > fm.COVERED_SHARE:
                        continue
                    rendered = render_medians(render["beauty"], np.where(sil[pid], region, -1), attributes)
                    seen = video_medians(v["image"], lab, v["masks"][mi], v["kp"][pid], attributes)
                    for attr in rendered.keys() & seen.keys():
                        samples.setdefault((pid, attr), []).append((rendered[attr], seen[attr]))
        finally:
            session.close()
    return samples


def back_up(folder: Path, meta: dict) -> None:
    """Keeps meta.json from before the first calibration as meta.json.pre-calibration: a further calibration leaves it, a scene built anew
    (not calibrated yet) replaces it."""
    backup = folder / "meta.json.pre-calibration"
    if not backup.exists() or "calibration" not in meta["looks"]:
        shutil.copyfile(folder / "meta.json", backup)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--attributes", default="hair,boots")   # skin: tools/skin_video.py (median of many frames, no step limit)
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--quality", choices=("high", "standard", "low"), default="high")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    attributes = tuple(x for x in a.attributes.split(",") if x)
    if any(x not in ATTRIBUTES for x in attributes):
        raise SystemExit(f"attributes: {', '.join(ATTRIBUTES)}")
    folder = ROOT / "web" / "data" / a.scene
    inputs = fr.resolve_inputs(folder)
    newer = fr.stale_build(ROOT / "web")
    if newer:
        raise SystemExit(f"the viewer build is older than its sources ({newer[0]} …): run nix develop --command pnpm -C web generate")
    meta, tracks = scene_reference.load_scene(folder)
    cam = veo_camera.load(ROOT / inputs["camera"])
    moments = json.loads((folder / "fidelity" / "moments.json").read_text())["frames"] if (folder / "fidelity" / "moments.json").exists() \
        else fv.default_moments(meta["frames"])
    frames = calibration_frames(meta["frames"], moments, a.frames)
    original = (folder / "meta.json").read_text()
    back_up(folder, meta)
    final = {}
    try:
        for r in range(a.rounds):
            samples = measure_round(a.scene, folder, meta, tracks, cam, inputs, frames, attributes, a.quality)
            steps = {key: step(s) for key, s in samples.items()}
            for pid, attr, old, new in apply_steps(meta, steps):
                final[(pid, attr)] = (final.get((pid, attr), (old,))[0], new, len(samples[(pid, attr)]))
            meta["looks"]["calibration"] = {"frames": frames, "rounds": r + 1}
            atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
            print(f"round {r + 1}: {sum(s is not None for s in steps.values())} tints changed", flush=True)
        for (pid, attr), (old, new, n) in sorted(final.items()):
            provenance.record(meta, pid, ORIGIN_OF[attr], "measured", SOURCE)
            print(f"{pid:16s} {attr:6s} {old} -> {new}  ({n} frames)")
        if not a.dry_run:
            atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    finally:
        if a.dry_run:
            atomic_write.write_text(folder / "meta.json", original)
    return 0


if __name__ == "__main__":
    sys.exit(main())
