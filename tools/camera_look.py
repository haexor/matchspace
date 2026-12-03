#!/usr/bin/env python3
"""The source camera's look, measured against the render (022 US4, research R6, SC-004).

    python tools/camera_look.py SCENE [--frames 10] [--dry-run]

Renders calibration frames (away from the fidelity report's moments) from the video lens through the fidelity hook, where the camera look
is off, and compares the free pitch (no player or ball in the render, eroded, pixel pairs that are pitch on both sides) with the video
crop of the same frame:

- sharpness: the fine gradient energy against that of a coarser copy, weighted by the coarse edge strength (pitch lines count, flat
  turf hardly). It does not depend on the contrast (lines in the render are a little brighter than in the video) and falls as the
  picture gets softer.
- noise: trimmed standard deviation of the luminance minus a Gaussian copy, on flat turf (low local spread).
- corner falloff: the turf's video / render luminance ratio fitted as c · (1 − v · r² / 2), r = 1 at the sides' middle as in the
  vignette shader.

The candidates are applied to the look-off render in Python with the formulas of the viewer's shaders (`apply_look`: Gaussian softness,
uniform grain of the same standard deviation, vignette), which is what the passes do to the picture, and chosen by bisection so that
sharpness and noise come within 25 % of the video (SC-004). Bloom and depth of field have no measure here and keep their defaults; motion
blur (`shutter`) is measured with the motion-blur pass.

The rendered pairs are kept in data/work/look/SCENE/camera-look-pairs.npz; `--reuse` measures them again without rendering.
Units: the lenses have 1024 lines; the viewer's values are given at 1080 lines (`camera-look.ts`), so the softness in lens pixels is
scaled by 1080/1024. Writes `meta.cameraLook` (data-model.md) after copying the meta to `meta.before-camera-look.json`; `--dry-run` prints
and writes nothing. Exit 2 with too few usable pixels (then `source: default` with the viewer's defaults, unless `--dry-run`).
Tests: tests/test_camera_look.py.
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

ROOT = Path(__file__).resolve().parent.parent
COARSE_SIGMA = 2.0         # px: the coarser copy of the sharpness measure
NOISE_TRIM = 0.01          # noise: share cut off on either side of the residual (left-over edges, specks)
FREE_ERODE = 9             # px: the free pitch is eroded by this (players drawn a little off in the video)
OUTLIER_DE = 25.0          # ΔE00 of a pixel pair above which it is no pitch on both sides
FLAT_SHARE = 0.5           # noise: the flattest share of the free pitch (local standard deviation below this quantile)
FLAT_WINDOW = 7            # px: window of that local standard deviation
MIN_PIXELS = 20_000        # usable pixels over all frames below which the look is not measured
ROUNDS = 3                 # alternating choices of softness and grain (contracts/cli.md: at most 3 rounds)
WITHIN = 0.25              # SC-004: a measure counts as matched within 25 % of the video
LENS_LINES = 1024          # lines of a lens image (veo_camera.LENS_SIZE)
VIEWER_LINES = 1080        # the lines the viewer's values are given at
MAX_SOFTNESS = 2.0 * LENS_LINES / VIEWER_LINES      # lens px: the viewer clamps softness to 2 (at 1080 lines)
MAX_NOISE = 0.1
MAX_VIGNETTE = 0.5
DEFAULTS = {"softness": 0.7, "noise": 0.015, "bloom": {"threshold": 1.0, "strength": 0.2, "radius": 0.3}, "vignette": 0.12,
            "shutter": 1 / 50, "focus": {"apertureMm": 2, "maxBlurPx": 3}}      # = DEFAULT_LOOK of web/app/lib/scene/camera-look.ts


def luminance(bgr):
    """Display luminance 0..1 (Rec. 709 weights on the sRGB values) of a BGR uint8 picture."""
    f = np.asarray(bgr, np.float32) / 255.0
    return 0.0722 * f[..., 0] + 0.7152 * f[..., 1] + 0.2126 * f[..., 2]


def _grad2(lum):
    gx = cv2.Sobel(lum, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    gy = cv2.Sobel(lum, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    return gx * gx + gy * gy


def sharpness(lum, mask):
    """Σ c·|∇I|² / Σ c², c = |∇(G_s * I)|², over the mask: the fine gradient energy against the coarse one, weighted by the coarse edge
    strength, so the pitch lines count and grain and compression noise on flat turf hardly do. The weights cancel any contrast;
    1 for a flat picture."""
    c = _grad2(cv2.GaussianBlur(lum, (0, 0), COARSE_SIGMA))[mask]
    den = float((c * c).sum())
    return float((c * _grad2(lum)[mask]).sum() / den) if den > 1e-20 else 1.0


def flat_mask(lum, mask, share=FLAT_SHARE):
    """The flattest `share` of the mask by local standard deviation in FLAT_WINDOW × FLAT_WINDOW (turf away from lines and edges)."""
    if not mask.any():
        return mask
    k = (FLAT_WINDOW, FLAT_WINDOW)
    mean = cv2.boxFilter(lum, cv2.CV_32F, k)
    sd = np.sqrt(np.maximum(cv2.boxFilter(lum * lum, cv2.CV_32F, k) - mean * mean, 0))
    return mask & (sd <= np.quantile(sd[mask], share))


def noise(lum, mask):
    """Standard deviation of the luminance minus a Gaussian copy (σ 1 px) on the mask, without the outer NOISE_TRIM on either side.
    (A median-based spread fails on 8-bit video: most flat pixels equal their neighbours exactly.)"""
    r = (lum - cv2.GaussianBlur(lum, (0, 0), 1.0))[mask]
    if r.size < 2:
        return 0.0
    lo, hi = np.quantile(r, [NOISE_TRIM, 1 - NOISE_TRIM])
    return float(r[(r >= lo) & (r <= hi)].std())


def radius2(shape):
    """r² of every pixel, the vignette shader's (2 (uv − 0.5))², 0 in the centre, 1 at the sides' middle, 2 in the corners."""
    h, w = shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (x + 0.5) / w, (y + 0.5) / h
    return ((u - 0.5) * 2) ** 2 + ((v - 0.5) * 2) ** 2


def falloff(video_lum, render_lum, mask):
    """v of video / render ≈ c · (1 − v · r² / 2), least squares over the mask; 0 when it brightens towards the corners."""
    ratio = video_lum[mask] / np.maximum(render_lum[mask], 1e-3)
    r2 = radius2(video_lum.shape)[mask]
    a = np.stack([np.ones_like(r2), -r2 / 2], axis=1)
    (c, cv), *_ = np.linalg.lstsq(a, ratio, rcond=None)
    return float(max(0.0, cv / c)) if c > 0 else 0.0


def apply_look(lum, softness_px=0.0, noise_sd=0.0, vignette=0.0, seed=0):
    """The viewer's passes on a luminance picture: Gaussian softness (σ in px), uniform grain of standard deviation `noise_sd`, vignette."""
    out = cv2.GaussianBlur(lum, (0, 0), softness_px) if softness_px > 0.05 else lum.copy()
    if noise_sd > 0:
        a = noise_sd * np.sqrt(3.0)
        out = out + np.random.default_rng(seed).uniform(-a, a, lum.shape).astype(np.float32)
    if vignette > 0:
        out = out * (1 - vignette * radius2(lum.shape) / 2)
    return np.clip(out, 0, 1)


def _bisect(f, target, lo, hi, rounds=24, falling=True):
    """x in [lo, hi] with f(x) ≈ target for a monotone f; lo when f(lo) is already on the far side."""
    if (f(lo) <= target) if falling else (f(lo) >= target):
        return lo
    for _ in range(rounds):
        mid = (lo + hi) / 2
        if (f(mid) > target) == falling:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def choose(pairs):
    """Chosen values and the evidence from [(video_lum, render_lum, free_mask)] pairs."""
    pairs_masks = [((v, r), m) for v, r, m in pairs]
    flat = [((v, r), flat_mask(r, m)) for v, r, m in pairs]
    video_sharp = float(np.median([sharpness(v, m) for (v, _), m in pairs_masks]))
    render_sharp = float(np.median([sharpness(r, m) for (_, r), m in pairs_masks]))
    video_noise = float(np.median([noise(v, m) for (v, _), m in flat]))
    render_noise = float(np.median([noise(r, m) for (_, r), m in flat]))
    soft, grain = 0.0, 0.0
    for _ in range(ROUNDS):          # grain adds fine detail and softness removes it: each is chosen with the other's last value
        soft = _bisect(lambda s: float(np.median([sharpness(apply_look(r, softness_px=s, noise_sd=grain), m) for (_, r), m in pairs_masks])),
                       video_sharp, 0.0, MAX_SOFTNESS)
        grain = _bisect(lambda n: float(np.median([noise(apply_look(r, softness_px=soft, noise_sd=n), m) for (_, r), m in flat])),
                        video_noise, 0.0, MAX_NOISE, falling=False)
    vignette = float(np.clip(np.median([falloff(v, r, m) for v, r, m in pairs]), 0, MAX_VIGNETTE))
    after_sharp = float(np.median([sharpness(apply_look(r, softness_px=soft, noise_sd=grain), m) for (_, r), m in pairs_masks]))
    after_noise = float(np.median([noise(apply_look(r, softness_px=soft, noise_sd=grain), m) for (_, r), m in flat]))
    return {
        "softnessPx": soft, "noise": grain, "vignette": vignette,
        "sharpness": {"video": video_sharp, "render": render_sharp, "withLook": after_sharp},
        "noiseMeasure": {"video": video_noise, "render": render_noise, "withLook": after_noise},
    }


def within(value, target, share=WITHIN):
    return abs(value - target) <= share * abs(target)


def camera_look_block(chosen, frames):
    """`meta.cameraLook` from the chosen values (viewer units)."""
    r = lambda x, n=4: round(float(x), n)        # noqa: E731
    return {
        "softness": r(min(2.0, chosen["softnessPx"] * VIEWER_LINES / LENS_LINES), 3),
        "noise": r(chosen["noise"]),
        "bloom": dict(DEFAULTS["bloom"]),
        "vignette": r(chosen["vignette"], 3),
        "shutter": DEFAULTS["shutter"],
        "focus": dict(DEFAULTS["focus"]),
        "measured": {
            "frames": list(frames),
            "sharpness": {k: r(v) for k, v in chosen["sharpness"].items()},
            "noise": {k: r(v, 5) for k, v in chosen["noiseMeasure"].items()},
            "blurPx": None,
        },
        "source": "video",
    }


def default_block(frames):
    return {**json.loads(json.dumps(DEFAULTS)), "measured": {"frames": list(frames), "sharpness": None, "noise": None, "blurPx": None},
            "source": "default"}


def free_pixels(render_bgr, ids_bgr, video_bgr):
    """Free pitch in both pictures: no entity in the render (eroded), inside the remapped region, colour pairs closer than OUTLIER_DE."""
    import fidelity_measure as fm
    code, _ = fm.decode_ids(ids_bgr)
    free = cv2.erode((code == 0).astype(np.uint8), np.ones((FREE_ERODE, FREE_ERODE), np.uint8)) > 0
    free &= cv2.erode((render_bgr.sum(axis=2) > 0).astype(np.uint8), np.ones((FREE_ERODE, FREE_ERODE), np.uint8)) > 0
    if free.any():
        lab = lambda bgr: cv2.cvtColor(np.asarray(bgr, np.float32) / 255.0, cv2.COLOR_BGR2Lab)      # noqa: E731
        de = np.zeros(free.shape, np.float32)
        de[free] = fm.ciede2000(lab(render_bgr)[free], lab(video_bgr)[free])
        free &= de < OUTLIER_DE
    return free


def pairs_file(scene):
    """data/work/look/SCENE/camera-look-pairs.npz: the measured pairs, for --reuse (pictures of minors: stays under data/work/)."""
    return ROOT / "data" / "work" / "look" / scene / "camera-look-pairs.npz"


def save_pairs(path, frames, pairs):
    path.parent.mkdir(parents=True, exist_ok=True)
    arrays = {"frames": np.asarray(frames)}
    for i, (v, r, m) in enumerate(pairs):
        arrays[f"v{i}"] = np.round(v * 255).astype(np.uint8)
        arrays[f"r{i}"] = np.round(r * 255).astype(np.uint8)
        arrays[f"m{i}"] = m
    np.savez_compressed(path, **arrays)


def load_pairs(path):
    data = np.load(path)
    n = sum(1 for k in data.files if k.startswith("v"))
    pairs = [(data[f"v{i}"].astype(np.float32) / 255, data[f"r{i}"].astype(np.float32) / 255, data[f"m{i}"]) for i in range(n)]
    return [int(f) for f in data["frames"]], pairs


def collect(folder, meta, cam, frames_wanted, quality="high"):
    import fidelity_camera as fc
    import fidelity_render
    import fidelity_report as fr
    import fidelity_video as fv
    import looks_calibrate
    import scene_reference
    import veo_camera
    import video_io
    newer = fr.stale_build(ROOT / "web")
    if newer:
        raise SystemExit(f"the viewer build is older than its sources ({newer[0]} …): run nix develop --command pnpm -C web generate")
    inputs = fr.resolve_inputs(folder)
    _, tracks = scene_reference.load_scene(folder)
    moments_file = folder / "fidelity" / "moments.json"
    moments = json.loads(moments_file.read_text())["frames"] if moments_file.exists() else fv.default_moments(meta["frames"])
    frames = looks_calibrate.calibration_frames(meta["frames"], moments, frames_wanted)
    cap = video_io.open_video(ROOT / inputs["video"])
    pairs = []
    for lens_index, *box in scene_reference.regions(meta, tracks, cam, fr.REGION_MARGIN):
        lens = veo_camera.LENSES[lens_index]
        view = fc.region_view(cam, lens, box)
        session = fidelity_render.RenderSession(folder.name, view, fc.remap_tables(cam, lens, box, view), quality)
        try:
            for f in frames:
                r = session.beauty_ids(f)
                video = fv.read_region(cap, fv.video_frames(f)[0], lens_index, box)
                free = free_pixels(r["beauty"], r["ids"], video)
                pairs.append((luminance(video), luminance(r["beauty"]), free))
        finally:
            session.close()
    return frames, pairs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reuse", action="store_true", help="measure the pairs of the last run again (camera-look-pairs.npz) instead of rendering")
    a = ap.parse_args(argv)
    import scene_reference
    import veo_camera
    import fidelity_report as fr
    folder = ROOT / "web" / "data" / a.scene
    meta, _ = scene_reference.load_scene(folder)
    cam = veo_camera.load(ROOT / fr.resolve_inputs(folder)["camera"])
    if a.reuse:
        frames, pairs = load_pairs(pairs_file(a.scene))
    else:
        frames, pairs = collect(folder, meta, cam, a.frames)
        if not a.dry_run:
            save_pairs(pairs_file(a.scene), frames, pairs)
    usable = int(sum(m.sum() for _, _, m in pairs))
    if usable < MIN_PIXELS:
        print(f"too few usable pixels: {usable} (need {MIN_PIXELS})")
        block, code = default_block(frames), 2
    else:
        chosen = choose(pairs)
        block, code = camera_look_block(chosen, frames), 0
        s, n = chosen["sharpness"], chosen["noiseMeasure"]
        print(f"pixels {usable} over {len(frames)} frames")
        print(f"sharpness  video {s['video']:.4f}  render {s['render']:.4f}  with look {s['withLook']:.4f}  "
              f"within 25 %: {within(s['withLook'], s['video'])}  -> softness {block['softness']} (1080 lines)")
        print(f"noise      video {n['video']:.5f}  render {n['render']:.5f}  with look {n['withLook']:.5f}  "
              f"within 25 %: {within(n['withLook'], n['video'])}  -> noise {block['noise']}")
        print(f"falloff    -> vignette {block['vignette']}")
    if a.dry_run:
        print("dry run: nothing written")
        return code
    shutil.copyfile(folder / "meta.json", folder / "meta.before-camera-look.json")
    meta["cameraLook"] = block
    atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"-> {(folder / 'meta.json').relative_to(ROOT)} (previous: meta.before-camera-look.json)")
    return code


if __name__ == "__main__":
    sys.exit(main())
