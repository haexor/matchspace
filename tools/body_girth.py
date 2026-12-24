#!/usr/bin/env python3
"""Body girth per player from the video (019 US2, FR-008, research R9).

    python tools/body_girth.py web/data/SCENE CAMERA.json CLIP.mp4 DET.json [--ai-dir AI_DIR] [--every 2] [--dry-run]

Person masks (YOLO, as the fidelity report: tools/fidelity_video.py) on the scene's comparison regions (one per lens that shows the scene)
every `--every` scene frames, each assigned to its player by the scene's keypoints; the torso's yaw against the viewing ray from the scene's shoulder joints decides front
and side frames; tools/girth_measure.py turns the widths into a girth factor and a class (`slim | average | broad`). Masks touching the
region border or overlapping another player's keypoint box are not measured.

Writes per player `entities[].build.girth` (factor, 1 = average), `build.girthClass`, `build.girthFrames = { front, side }` and
`looks.origin.<p>.girth` (tools/provenance.py); `entities[].figure` names the class preset (`<team preset>-<class>`) when that figure is
built (web/models/player/presets.json), otherwise a warning names `python tools/template_build.py <preset>`. Players with fewer than 15
usable frames use the image-AI views `AI_DIR/<player>/front.png` and `left.png`/`right.png` (older runs: `vorn`, `links`, `rechts`) when `--ai-dir` is given (origin image-ai),
otherwise they stay `average` with origin default. Masks are cached in `fidelity/girth.npz` (`girth-<lens>.npz` for a second lens) of the scene (git-ignored, like the video).
Tests: tests/test_body_girth.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import appearance  # noqa: E402
import atomic_write  # noqa: E402
import body_collision  # noqa: E402
import check_motion  # noqa: E402
import fidelity_measure as fm  # noqa: E402
import fidelity_video as fv  # noqa: E402
import frame_camera  # noqa: E402
import girth_measure as gm  # noqa: E402
import provenance  # noqa: E402
import scene_reference  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIGURES = ROOT / "web" / "models" / "player"
REGION_MARGIN = 90          # as tools/fidelity_report.py
OVERLAP = 0.1               # keypoint boxes of two players overlapping by this share of the smaller one: not measured
REFEREE_PRESET = "adult-male"
SOURCE = "body_girth"
AI_VIEWS = ((("front.png", "vorn.png"), False), (("left.png", "links.png"), True), (("right.png", "rechts.png"), True))   # photo_ai.py names (older runs: German)


def torso_lengths(joints, names, ids) -> dict:
    """{player: median shoulder-to-hip length in metres} from the scene's joints (F, P, J, 3)."""
    j = {n: i for i, n in enumerate(names)}
    sh = (joints[:, :, j["lShoulder"]] + joints[:, :, j["rShoulder"]]) / 2
    hip = (joints[:, :, j["lHip"]] + joints[:, :, j["rHip"]]) / 2
    length = np.linalg.norm(sh - hip, axis=-1)
    return {pid: float(np.nanmedian(length[:, p])) for p, pid in enumerate(ids) if np.isfinite(length[:, p]).any()}


def box_overlap(a, b) -> float:
    """Intersection of two boxes (x0, y0, x1, y1) over the smaller one's area."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return float(w * h / max(small, 1e-9))


def frame_samples(f, masks, assign, kp, shoulders, eye, mpp, torso) -> dict:
    """{player: (kind, {measure: share of the torso})} of one frame. shoulders: {player: (2, 3) world}; mpp: {player: metres per px}."""
    boxes = {p: fm.kp_box(k) for p, k in kp.items()}
    out = {}
    for p, mi in assign.items():
        if mi is None or p not in shoulders or p not in torso or not np.isfinite(mpp.get(p, np.nan)):
            continue
        mask = masks[mi]
        if mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any():
            continue
        if boxes[p] is None or any(q != p and b is not None and box_overlap(boxes[p], b) > OVERLAP for q, b in boxes.items()):
            continue
        c = gm.yaw_cos(shoulders[p], eye)
        if not np.isfinite(c):
            continue
        kind = "front" if c > gm.FRONT else "side" if np.sqrt(max(0.0, 1 - c * c)) > gm.SIDE else None
        if kind is None:
            continue
        widths = gm.mask_widths(mask, kp[p], side=kind == "side")
        if widths:
            out[p] = (kind, {m: w * mpp[p] / torso[p] for m, w in widths.items()})
    return out


def video_masks(clip, detections, lens_index, box, frames, ids, cache_path, model_loader=None, clip_layout=fv.PANORAMA):
    """{frame: (masks, assign, kp)} for the scene frames, masks cached under a fingerprint (as fidelity_video.video_side)."""
    fp = fv.fingerprint(clip, detections, (lens_index, *box), frames)
    cached = None
    if Path(cache_path).exists():
        z = np.load(cache_path, allow_pickle=False)
        cached = z if str(z["fingerprint"]) == fp else None
    players = np.load(f"{detections}.players_own.npz", allow_pickle=False)
    cap, model, shape = video_io.open_video(clip), None, (box[3], box[2])
    out, arrays = {}, {}
    for f in frames:
        kp = fv.keypoints_at(players, ids, f, lens_index, box)
        if cached is not None:
            masks = fv._unpack(cached[f"m{f}"], shape)
        else:
            model = model or (model_loader or fv._segmenter)()
            masks = fv.detect_masks(model, fv.read_region(cap, fv.used_frame(f, clip_layout), lens_index, box, clip_layout.lenses))
        arrays[f"m{f}"] = fv._pack(masks, shape)
        out[f] = (masks, fm.assign_masks(masks, kp), kp)
    if cached is None:
        Path(cache_path).parent.mkdir(parents=True, exist_ok=True)   # a new scene has no fidelity/ folder yet
        atomic_write.save_npz(cache_path, fingerprint=np.array(fp), **arrays)
    return out


def ai_girth(ai_dir, players, model_loader=None) -> dict:
    """{player: decision} from the image-AI views of the players (front, then a side view)."""
    widths, model = {}, None
    for p in players:
        folder = Path(ai_dir) / p
        values = {}
        for names, side in AI_VIEWS:
            path = next((folder / n for n in names if (folder / n).exists()), None)
            if path is not None and not (side and "depth" in values):
                model = model or (model_loader or fv._segmenter)()
                masks = fv.detect_masks(model, cv2.imread(str(path)))
                if masks:
                    values.update(gm.ai_widths(masks[0], side=side))
        if values:
            widths[p] = values
    return gm.decide_ai(widths) if widths else {}


def base_preset(entity, meta, listing) -> str:
    team = entity.get("team")
    wanted = (meta.get("teams", {}).get(team, {}) or {}).get("figure") or (REFEREE_PRESET if team == "referee" else None)
    built = listing.get("built", {})
    return wanted if wanted and wanted in built else listing.get("default", "youth-14-male")


def apply(meta, decisions, listing) -> list:
    """Writes build.girth*, entities[].figure and the origins into meta; returns warnings."""
    warnings = []
    for e in meta["entities"]:
        d = decisions.get(e["id"])
        if d is None:
            continue
        build = e.setdefault("build", {})
        build["girth"], build["girthClass"] = d["girth"], d["girthClass"]
        if "frames" in d:
            build["girthFrames"] = d["frames"]
        e.pop("figure", None)
        if d["girthClass"] != "average":
            preset = f"{base_preset(e, meta, listing)}-{d['girthClass']}"
            if preset in listing.get("built", {}):
                e["figure"] = preset
            else:
                warnings.append(f"{e['id']}: {preset} is not built (python tools/template_build.py {preset})")
        reason = f" ({d['reason']})" if d.get("reason") else ""
        provenance.record(meta, e["id"], "girth", d["origin"], SOURCE + reason)
    return warnings


def save(folder, meta, figures, listing):
    """Writes meta.json; the players whose figure changed against `figures` (id -> figure before) wear another body model now, so their
    motion is corrected with it (tools/body_collision.py)."""
    atomic_write.write_json(Path(folder) / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    changed = {e["id"] for e in meta["entities"] if e.get("kind") == "player" and e.get("figure") != figures.get(e["id"])}
    if changed:
        def restore_figures():
            for entity in meta["entities"]:
                if entity["id"] not in changed:
                    continue
                previous = figures.get(entity["id"])
                if previous is None:
                    entity.pop("figure", None)
                else:
                    entity["figure"] = previous
            atomic_write.write_json(Path(folder) / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
        try:
            corrected = body_collision.correct_step(folder, changed, listing)
        except BaseException:      # Ctrl+C too: a figure that stays without its corrected motion would never be corrected again
            restore_figures()
            raise
        if corrected is None:
            restore_figures()
            return set()
    return changed


def measure(folder, cam, clip, detections, every=2, model_loader=None):
    """(samples {player: [(frame, values)]}, kinds {player: [(frame, kind)]}, player ids)."""
    meta, tracks = scene_reference.load_scene(folder)
    _, _, pos, present, joints = check_motion.load(folder)
    if joints is None:
        raise SystemExit(f"{folder}: the scene has no poses")
    values, names, slots, _ = joints
    ids = [meta["entities"][s]["id"] for s in slots]
    world = np.where(present[:, slots][:, :, None, None], values.astype(float), np.nan)
    world[..., :2] += pos[:, slots, None, :2]
    torso = torso_lengths(world, names, ids)
    jl, jr = names.index("lShoulder"), names.index("rShoulder")
    frames = list(range(0, meta["frames"], every))
    samples, kinds = {p: [] for p in ids}, {p: [] for p in ids}
    clip_layout = fv.layout(cam)
    for k, (lens_index, *box) in enumerate(scene_reference.regions(meta, tracks, cam, REGION_MARGIN)):
        cache = folder / "fidelity" / ("girth.npz" if k == 0 else f"girth-{veo_camera.LENSES[lens_index]}.npz")
        video = video_masks(clip, detections, lens_index, box, frames, ids, cache, model_loader, clip_layout)
        for f in frames:
            masks, assign, kp = video[f]
            shoulders = {p: world[f, i, [jl, jr]] for i, p in enumerate(ids) if np.isfinite(world[f, i, [jl, jr]]).all()}
            frame_cam = frame_camera.at(cam, fv.used_frame(f, clip_layout))
            mpp = {p: float(appearance.metres_per_pixel(frame_cam, lens_index, world[f, i, 0, :2][None])[0])
                   for i, p in enumerate(ids) if np.isfinite(world[f, i, 0, :2]).all()}
            for p, (kind, v) in frame_samples(f, masks, assign, kp, shoulders, frame_cam["position"], mpp, torso).items():
                samples[p].append((f, v))
                kinds[p].append((f, kind))
    return samples, kinds, ids


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("camera")
    ap.add_argument("clip")
    ap.add_argument("detections")
    ap.add_argument("--ai-dir")
    ap.add_argument("--every", type=int, default=2, help="measure every n-th scene frame")
    ap.add_argument("--dry-run", action="store_true", help="print the result, write nothing")
    a = ap.parse_args(argv)
    folder = Path(a.scene)
    cam = veo_camera.load(a.camera)
    samples, kinds, ids = measure(folder, cam, a.clip, a.detections, a.every)
    decisions = gm.decide(samples, kinds)
    if a.ai_dir:
        few = [p for p, d in decisions.items() if d["reason"] == "fewFrames"]
        for p, d in ai_girth(a.ai_dir, few).items():
            decisions[p] = {**d, "frames": decisions[p]["frames"]}
    meta = json.loads((folder / "meta.json").read_text())
    listing_path = FIGURES / "presets.json"
    listing = json.loads(listing_path.read_text()) if listing_path.exists() else {}
    figures = {e["id"]: e.get("figure") for e in meta["entities"]}
    warnings = apply(meta, decisions, listing)
    for p in ids:
        d = decisions[p]
        girth = "–" if d["girth"] is None else f"{d['girth']:.3f}"
        print(f"{p:16s} {girth:>6s} {d['girthClass']:8s} front {d['frames']['front']:3d} side {d['frames']['side']:3d} "
              f"{d['origin']}{' (' + d['reason'] + ')' if d['reason'] else ''}")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not a.dry_run:
        save(folder, meta, figures, listing)
    return 0


if __name__ == "__main__":
    sys.exit(main())
