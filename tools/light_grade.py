"""Colour grade of a scene against its video (tools/light_estimate.py --fit-grade; 019 US3, research R11).

Renders the calibration frames (away from the report moments, as tools/looks_calibrate.py) through the fidelity hook, one region per lens,
and compares the background pixels (no player, no ball in the render) with the video crop of the same frame. The pitch ΔE is the ΔE00 of
their median Lab colours, as the report measures it. Only when it is above light_estimate.PITCH_DE is a grade fitted (robust least
squares, sRGB 0..1). It is stored as `meta.light.gradeCandidate`; `meta.light.grade`, which the viewer applies to the whole picture,
is set only with `apply` (`light_estimate.py --apply-grade`): a grade matches every pixel to the video, the image-AI faces and kit
sheets included, which the owner rule keeps unchanged, so applying it is the owner's decision. Needs the viewer build.
Tests of the fit itself: tests/test_light_estimate.py.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

import atomic_write
import light_estimate as le

ROOT = Path(__file__).resolve().parent.parent
MAX_PIXELS = 200_000
OUTLIER_DE = 25.0      # ΔE00 of a pixel pair above which it is not pitch on both sides (a player in the video only)


def run(folder, meta, cam, frames_wanted=10, quality="high", apply=False):
    import fidelity_camera as fc
    import fidelity_measure as fm
    import fidelity_render
    import fidelity_report as fr
    import fidelity_video as fv
    import looks_calibrate
    import scene_reference
    import veo_camera
    import video_io
    folder = Path(folder)
    newer = fr.stale_build(ROOT / "web")
    if newer:
        raise SystemExit(f"the viewer build is older than its sources ({newer[0]} …): run nix develop --command pnpm -C web generate")
    inputs = fr.resolve_inputs(folder)
    _, tracks = scene_reference.load_scene(folder)
    moments_file = folder / "fidelity" / "moments.json"
    moments = json.loads(moments_file.read_text())["frames"] if moments_file.exists() else fv.default_moments(meta["frames"])
    frames = looks_calibrate.calibration_frames(meta["frames"], moments, frames_wanted)
    cap = video_io.open_video(ROOT / inputs["video"])
    render_px, video_px = [], []
    for lens_index, *box in scene_reference.regions(meta, tracks, cam, fr.REGION_MARGIN):
        lens = veo_camera.LENSES[lens_index]
        view = fc.region_view(cam, lens, box)
        session = fidelity_render.RenderSession(folder.name, view, fc.remap_tables(cam, lens, box, view), quality)
        try:
            for f in frames:
                r = session.beauty_ids(f)
                code, _ = fm.decode_ids(r["ids"])
                free = cv2.erode((code == 0).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
                free &= r["beauty"].sum(axis=2) > 0                       # outside the remapped region the crop is black
                video = fv.read_region(cap, fv.video_frames(f)[0], lens_index, box)
                render_px.append(r["beauty"][free])
                video_px.append(video[free])
        finally:
            session.close()
    render = np.concatenate(render_px).astype(np.float32) / 255.0
    video = np.concatenate(video_px).astype(np.float32) / 255.0
    lab = lambda bgr: cv2.cvtColor(bgr.reshape(-1, 1, 3), cv2.COLOR_BGR2Lab).reshape(-1, 3)      # noqa: E731
    r_lab, v_lab = lab(render), lab(video)
    keep = fm.ciede2000(r_lab, v_lab) < OUTLIER_DE
    pitch_de = float(fm.ciede2000(np.median(r_lab[keep], axis=0), np.median(v_lab[keep], axis=0)))
    print(f"pitch ΔE after normalisation {pitch_de:.2f} (grade above {le.PITCH_DE}) over {int(keep.sum())} pixels of {len(frames)} frames")
    grade = None
    if le.needs_grade(pitch_de):
        idx = np.flatnonzero(keep)
        idx = np.random.default_rng(0).choice(idx, min(len(idx), MAX_PIXELS), replace=False)
        grade = le.fit_grade(render[idx][:, ::-1], video[idx][:, ::-1])        # BGR -> RGB
        print(f"grade {grade}")
    meta["light"]["gradeCandidate"] = grade
    meta["light"]["grade"] = grade if apply else None
    meta["light"].setdefault("evidence", {})["pitchDeltaE"] = round(pitch_de, 4)
    atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return grade
