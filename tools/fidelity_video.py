#!/usr/bin/env python3
"""Video side of the fidelity report: moments, the raw clip frames of the comparison region, person masks and their players.

Per moment the clip frame the scene uses (`round(f · 29.97 / 25)`) and its twin (the other neighbouring raw frame, 33 ms away, used for the
noise floor; research R5). Person masks come from YOLO (`models/yolo11x-seg.pt`) on the region crop, on the CPU so that every machine gets
the same numbers; a mask belongs to the player whose confident keypoints of the scene's detections it holds (fidelity_measure.assign_masks,
never the render). Masks and assignments are cached in `fidelity/video.npz` under a fingerprint of clip, detections, model, region and
moments. Tests: tests/test_fidelity_report.py.
"""
from collections import namedtuple
import hashlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import fidelity_measure as fm  # noqa: E402
import frame_camera  # noqa: E402
import video_io  # noqa: E402

MOMENTS = 10
YOLO_SIZE = 1280
YOLO_CONF = 0.25
MODEL = Path(__file__).resolve().parent.parent / "models" / "yolo11x-seg.pt"

Layout = namedtuple("Layout", "fps lenses frames", defaults=[None])   # how a clip holds the scene: rate, lens images per frame, length if known
PANORAMA = Layout(video_io.VIDEO_FPS, 2)


def layout(cam):
    """The clip layout of a camera: the Veo panorama (29.97 fps, two lenses stacked) or a broadcast clip (its own rate, one view)."""
    return Layout(float(cam["fps"]), 1, len(cam["frames"])) if frame_camera.is_broadcast(cam) else PANORAMA


def used_frame(frame, clip_layout):
    """The clip frame the scene uses for a scene frame. A clip with another frame rate can end a moment before the scene does: its last frame then."""
    used = video_frames(frame, clip_layout.fps)[0]
    return used if clip_layout.frames is None else min(used, clip_layout.frames - 1)


def default_moments(frames, count=MOMENTS):
    """`count` frames spread evenly over the scene."""
    return sorted({int(round((k + 0.5) * frames / count)) for k in range(count)})


def check_moments(moments, frames, clip_frames, video_fps=video_io.VIDEO_FPS):
    """Sorted unique moments; ValueError for a frame outside the scene or without its twin in the clip."""
    out = sorted({int(f) for f in moments})
    for f in out:
        if not 0 <= f < frames:
            raise ValueError(f"moment {f} is outside the scene (0..{frames - 1})")
        if max(video_frames(f, video_fps)) >= clip_frames:
            raise ValueError(f"moment {f}: its twin frame is not in the clip")
    return out


def video_frames(frame, video_fps=video_io.VIDEO_FPS, scene_fps=video_io.SCENE_FPS):
    """(clip frame the scene uses, twin frame) of a scene frame."""
    x = frame * video_fps / scene_fps
    used = int(round(x))
    lo, hi = int(np.floor(x)), int(np.ceil(x))
    twin = (hi if used == lo else lo) if hi != lo else used + 1
    return used, twin


def read_region(cap, video_frame, lens_index, box, lenses=2):
    """Region crop (BGR) of one raw clip frame; `lenses` lens images lie above each other (Veo 2, broadcast 1)."""
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(video_frame))
    ok, image = cap.read()
    if not ok:
        raise ValueError(f"clip frame {video_frame} is not readable")
    x0, y0, w, h = box
    return frame_camera.lens_images(image, lenses)[lens_index][y0:y0 + h, x0:x0 + w].copy()


def detect_masks(model, crop):
    """Person masks (bool, crop size) found by YOLO, largest first (a stable order)."""
    r = model.predict(crop, classes=[0], imgsz=YOLO_SIZE, conf=YOLO_CONF, retina_masks=True, device="cpu", verbose=False)[0]
    if r.masks is None:
        return []
    masks = [m > 0.5 for m in r.masks.data.cpu().numpy()]
    masks = [cv2.resize(m.astype(np.uint8), (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST) > 0 for m in masks]
    return sorted((m for m in masks if m.any()), key=lambda m: (-int(m.sum()), tuple(np.argwhere(m)[0])))


def keypoints_at(players, entity_ids, frame, lens_index, box):
    """{player: (17, 3) u, v, confidence in region coordinates} of the scene's detections at a scene frame in the region's lens."""
    out = {}
    for pid in entity_ids:
        kp_key, lens_key = f"{pid}.kp", f"{pid}.lens"
        if kp_key not in players or frame >= len(players[kp_key]):
            continue
        if lens_key in players and int(np.nan_to_num(players[lens_key][frame], nan=-1)) != lens_index:
            continue
        kp = np.array(players[kp_key][frame], float)
        if np.isnan(kp).all():
            continue
        kp[:, 0] -= box[0]
        kp[:, 1] -= box[1]
        out[pid] = np.nan_to_num(kp, nan=0.0)
    return out


def _file_print(path):
    p = Path(path)
    h = hashlib.sha256(str(p.stat().st_size).encode())
    with p.open("rb") as f:
        h.update(f.read(1 << 20))
        if p.stat().st_size > 2 << 20:
            f.seek(-(1 << 20), 2)
            h.update(f.read())
    return h.hexdigest()


def fingerprint(clip, detections, region, moments):
    """Fingerprint of everything the video side depends on."""
    parts = {"clip": _file_print(clip), "players": _file_print(f"{detections}.players_own.npz"), "model": _file_print(MODEL),
             "region": list(region), "moments": list(moments), "yolo": [YOLO_SIZE, YOLO_CONF]}
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _pack(masks, shape):
    return np.packbits(np.stack(masks).reshape(len(masks), -1), axis=1) if masks else np.zeros((0, (shape[0] * shape[1] + 7) // 8), np.uint8)


def _unpack(packed, shape):
    n = shape[0] * shape[1]
    return [m[:n].reshape(shape).astype(bool) for m in np.unpackbits(packed, axis=1)]


def video_side(clip, detections, lens_index, box, moments, entity_ids, cache_path, model_loader=None, clip_layout=PANORAMA):
    """{frame: {videoFrame, twinFrame, image, twin, masks, twinMasks, assign, twinAssign, kp}} for every moment."""
    region = (lens_index, *box)
    fp = fingerprint(clip, detections, region, moments)
    cached = None
    if Path(cache_path).exists():
        z = np.load(cache_path, allow_pickle=False)
        if str(z["fingerprint"]) == fp:
            cached = z
    players = np.load(f"{detections}.players_own.npz", allow_pickle=False)
    cap = video_io.open_video(clip)
    shape = (box[3], box[2])
    model = None
    out, arrays, assigns = {}, {}, {}
    for f in moments:
        used, twin = video_frames(f, clip_layout.fps)
        image = read_region(cap, used, lens_index, box, clip_layout.lenses)
        twin_image = read_region(cap, twin, lens_index, box, clip_layout.lenses)
        kp = keypoints_at(players, entity_ids, f, lens_index, box)
        if cached is not None:
            masks, twin_masks = _unpack(cached[f"m{f}"], shape), _unpack(cached[f"t{f}"], shape)
            a = json.loads(str(cached[f"a{f}"]))
        else:
            if model is None:
                model = (model_loader or _segmenter)()
            masks, twin_masks = detect_masks(model, image), detect_masks(model, twin_image)
            a = {"frame": fm.assign_masks(masks, kp), "twin": fm.assign_masks(twin_masks, kp)}
        arrays[f"m{f}"], arrays[f"t{f}"] = _pack(masks, shape), _pack(twin_masks, shape)
        assigns[f"a{f}"] = np.array(json.dumps(a, sort_keys=True))
        out[f] = {"videoFrame": used, "twinFrame": twin, "image": image, "twin": twin_image, "masks": masks, "twinMasks": twin_masks,
                  "assign": a["frame"], "twinAssign": a["twin"], "kp": kp}
    if cached is None:
        atomic_write.save_npz(cache_path, fingerprint=np.array(fp), **arrays, **assigns)
    return out


def _segmenter():
    from ultralytics import YOLO
    return YOLO(str(MODEL))
