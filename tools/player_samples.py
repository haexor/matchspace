#!/usr/bin/env python3
"""Samples of every player from the video at regular times: a cut-out picture and the colours of skin and kit (owner request 2026-12-02).

    python tools/player_samples.py SCENE [--every 2] [--crop-every 12] [--out data/work/samples]

SCENE is the folder under web/data/; camera, clip and detections come from the fidelity report's inputs (fidelity/inputs.json). Every
`--every` scene frame is read from the video inside the comparison regions with the person masks of tools/body_girth.py (cached, the same
frames as tools/face_video.py), and per visible, not covered player measured:

- faceSkin: median skin of a frontal head (tools/face_video.head_measure), Lab;
- limbSkin: median skin on the forearms and around the knees (tools/looks_calibrate.video_medians), linear RGB;
- shirt, shorts, socks: median colour of the kit parts (tools/keeper_role.part_colours), Lab.

Per frame and lens the turf is measured too: the median Lab of the region's pixels outside every person mask that are of turf colour (TURF_A),
the scene's exposure reference on a pitch whose turf keeps its colour (artificial turf, tools/skin_video.py).

Every `--crop-every` frame the player's cut-out (mask as alpha) is saved as OUT/SCENE/PLAYER/fFRAME.png. The samples are a time line:
the kit's colours over the match (dirt), the skin as the median over many frames. Pictures of the players stay local (git-ignored
data/work/); only numbers leave this folder. Writes OUT/SCENE/samples.json = { scene, every, cropEvery, players: { PLAYER: [ sample ] },
turf: [ { frame, lens, lab, pixels } ] }.
Tests: tests/test_player_samples.py.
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
PAD = 4                  # pixels around the mask's box of a cut-out
COVERED_SHARE = 0.3      # a player covered by another person beyond this share of the keypoint box is not measured
TURF_A = -8.0            # a* below which a pixel outside the people is turf (lines, boards and shadows of people are not)
MIN_TURF = 500           # turf pixels a frame needs


def _round(values, digits=4):
    return None if values is None else [round(float(v), digits) for v in values]


def crop(image, mask, pad=PAD):
    """(BGRA cut-out, [x, y, w, h]) of one person: the mask's box plus `pad`, the mask as alpha; None for an empty mask."""
    ys, xs = np.nonzero(mask)
    if not len(ys):
        return None
    h, w = mask.shape
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = min(w, xs.max() + pad + 1), min(h, ys.max() + pad + 1)
    out = cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1]), cv2.COLOR_BGR2BGRA)
    out[..., 3] = np.where(mask[y0:y1, x0:x1], 255, 0).astype(np.uint8)
    return out, [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]


def measure(image, mask, kp, hair_lab=None, lab=None) -> dict:
    """{faceSkin, limbSkin, shirt, shorts, socks} of one person in one frame; a value that is not measurable is None."""
    import face_video
    import fidelity_measure as fm
    import keeper_role
    import looks_calibrate as lc
    head = face_video.head_measure(image, mask, kp, hair_lab)
    lab = fm.to_lab(image) if lab is None else lab
    limbs = lc.video_medians(image, lab, mask, kp, ("skin",)).get("skin")
    parts = keeper_role.part_colours(lab, mask, kp)
    return {"faceSkin": _round(head["skin"], 2) if head else None, "limbSkin": _round(limbs),
            **{p: _round(parts.get(p), 2) for p in ("shirt", "shorts", "socks")}}


def turf(image, masks, lab=None) -> tuple:
    """(median Lab of the turf pixels outside every person mask, count) of one frame; (None, count) below MIN_TURF."""
    import fidelity_measure as fm
    lab = fm.to_lab(image) if lab is None else lab
    free = np.ones(image.shape[:2], bool)
    for m in masks:
        free &= ~m
    sel = free & (lab[..., 1] < TURF_A)
    n = int(sel.sum())
    return (np.median(lab[sel], axis=0) if n >= MIN_TURF else None), n


def collect(folder, cam, clip, detections, every=2, crop_every=12, out_dir=None) -> tuple:
    """({player: [sample]}, [turf]) over the comparison regions; cut-outs to out_dir/PLAYER/ when out_dir is given."""
    import body_girth
    import fidelity_measure as fm
    import fidelity_video as fv
    import frame_camera
    import scene_reference
    import video_io
    meta, tracks = scene_reference.load_scene(folder)
    ids = [e["id"] for e in meta["entities"] if e["kind"] == "player"]
    hair = {p: (meta.get("looks", {}).get("hair", {}).get(p) or {}).get("colour") for p in ids}
    hair_lab = {p: (cv2.cvtColor(np.float32([[c]]) / 255.0, cv2.COLOR_RGB2Lab)[0, 0] if c else None) for p, c in hair.items()}
    frames = list(range(0, meta["frames"], every))
    cap = video_io.open_video(clip)
    out = {p: [] for p in ids}
    seen = set()
    turfs, turf_seen = [], set()
    clip_layout = fv.layout(cam)
    for k, (lens_index, *box) in enumerate(scene_reference.regions(meta, tracks, cam, body_girth.REGION_MARGIN)):
        lens = frame_camera.lens_names(cam)[lens_index]
        cache = folder / "fidelity" / ("girth.npz" if k == 0 else f"girth-{lens}.npz")
        video = body_girth.video_masks(clip, detections, lens_index, box, frames, ids, cache, None, clip_layout)
        for f in frames:
            masks, assign, kp = video[f]
            wanted = [p for p, mi in assign.items() if mi is not None and (p, f) not in seen]
            if not wanted and (f, lens) in turf_seen:
                continue
            image = fv.read_region(cap, fv.video_frames(f, clip_layout.fps)[0], lens_index, box, clip_layout.lenses)
            lab = fm.to_lab(image)
            if (f, lens) not in turf_seen:
                turf_lab, n = turf(image, masks, lab)
                if turf_lab is not None:
                    turf_seen.add((f, lens))
                    turfs.append({"frame": f, "lens": lens, "lab": _round(turf_lab, 2), "pixels": n})
            for p in wanted:
                mi = assign[p]
                others = [m for i, m in enumerate(masks) if i != mi]
                if fm.covered(fm.kp_box(kp[p]), others) > COVERED_SHARE:
                    continue
                seen.add((p, f))
                sample = {"frame": f, "lens": lens, **measure(image, masks[mi], kp[p], hair_lab[p], lab), "crop": None}
                if out_dir is not None and f % crop_every == 0:
                    cut = crop(image, masks[mi])
                    if cut is not None:
                        path = Path(out_dir) / p / f"f{f:04d}.png"
                        path.parent.mkdir(parents=True, exist_ok=True)
                        cv2.imwrite(str(path), cut[0])
                        sample["crop"] = {"file": f"{p}/{path.name}", "box": cut[1]}
                out[p].append(sample)
    for p in out:
        out[p].sort(key=lambda s: s["frame"])
    return out, sorted(turfs, key=lambda t: (t["frame"], t["lens"]))


def main(argv=None) -> int:
    import fidelity_report as fr
    import veo_camera
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--crop-every", type=int, default=12)
    ap.add_argument("--out", default="data/work/samples")
    a = ap.parse_args(argv)
    folder = ROOT / "web" / "data" / a.scene
    inputs = fr.resolve_inputs(folder)
    cam = veo_camera.load(ROOT / inputs["camera"])
    out_dir = ROOT / a.out / a.scene
    players, turfs = collect(folder, cam, ROOT / inputs["video"], ROOT / inputs["detections"], a.every, a.crop_every, out_dir)
    atomic_write.write_json(out_dir / "samples.json", {"scene": a.scene, "every": a.every, "cropEvery": a.crop_every, "players": players,
                                                       "turf": turfs}, trailing_newline=True, indent=1)
    for p, s in sorted(players.items()):
        print(f"{p:16s} samples {len(s):3d}  face {sum(x['faceSkin'] is not None for x in s):3d}  limbs "
              f"{sum(x['limbSkin'] is not None for x in s):3d}  crops {sum(x['crop'] is not None for x in s):3d}")
    if turfs:
        print(f"turf: {len(turfs)} frames, median L* {np.median([t['lab'][0] for t in turfs]):.1f}")
    print(f"-> {out_dir.relative_to(ROOT)}/samples.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
