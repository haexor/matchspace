#!/usr/bin/env python3
"""Appearance of the players from the video: image features and size per detection, only within a scene.

The image features come from a general image model (DINOv2-small, Apache-2.0) that lives locally under
models/hf; images do not leave the machine. Only feature vectors and sizes per detection are stored,
no images ({det}.appearance.npz, specs/002-player-identity/contracts/appearance-cache.md).
At around 55 pixels of player height the appearance is a weak feature (research.md R1): it only contributes
to connecting, never decides alone.

Usage (create the cache):
    .venv/bin/python tools/appearance.py SCENEVIDEO DETECTIONS.json
"""
import argparse
import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

import atomic_write
import frame_camera
import veo_camera
import video_io

REPO = Path(__file__).resolve().parent.parent

MODEL_ID = "facebook/dinov2-small"
WIDTH = 768                 # pooler output (384) and mean of the image patches (384)
CROP_W, CROP_H = 112, 224   # crop of the box, aspect ratio of a standing person
EVERY = 2                   # every how many frames
MIN_BOX_H = 20              # px: smaller boxes carry no appearance
MIN_CONF = 0.3              # minimum confidence of shoulders and ankles for the size
BATCH = 256
CACHE_FORMAT = 1.0
MIN_TRAIN = 40              # detections from which a group (track or chain) counts when learning the match feature
MIN_GROUPS = 4              # learning needs at least this many groups
SHRINK = 0.5                # share of the identity matrix in the within-group scatter (stabilises with little data)
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


@dataclass
class SceneLooks:
    """Features per detection: frame, lens, box number in the lens, feature vector (length 1), size in px."""
    frame: np.ndarray
    lens: np.ndarray
    box: np.ndarray
    embedding: np.ndarray
    height: np.ndarray

    def index(self) -> dict[tuple[int, int, int], int]:
        return {(int(f), int(li), int(j)): i for i, (f, li, j) in enumerate(zip(self.frame, self.lens, self.box))}


def _local_models() -> None:
    """Points the model cache to the project folder (before the first import of transformers); only local, not checked in."""
    os.environ.setdefault("HF_HOME", str(REPO / "models" / "hf"))


def _model_dir() -> Path:
    _local_models()
    return Path(os.environ["HF_HOME"]) / "hub" / ("models--" + MODEL_ID.replace("/", "--"))


def load_net():
    """DINOv2-small from the local folder; None without the model or on an error (then without appearance)."""
    _local_models()
    try:
        import torch
        from transformers import AutoModel
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        net = AutoModel.from_pretrained(MODEL_ID, local_files_only=True).to(device).eval()
        return net, device
    except Exception as error:   # model missing, graphics card busy …: carry on with path and number only
        print(f"Note: no image model for the appearance ({MODEL_ID} under {_model_dir()}): {error}. "
              "Splitting and connecting only with path and shirt number.", flush=True)
        return None


def describe(crops: np.ndarray, net, device) -> np.ndarray:
    """Crops (n, CROP_H, CROP_W, 3) RGB uint8 -> features (n, WIDTH), each row of length 1."""
    import torch
    out = [np.zeros((0, WIDTH), np.float32)]
    mean = torch.tensor(MEAN, device=device).view(1, 3, 1, 1)
    std = torch.tensor(STD, device=device).view(1, 3, 1, 1)
    with torch.no_grad():
        for a in range(0, len(crops), BATCH):
            x = torch.from_numpy(np.ascontiguousarray(crops[a:a + BATCH])).to(device).permute(0, 3, 1, 2).float() / 255
            y = net(pixel_values=(x - mean) / std)
            e = torch.cat([y.pooler_output, y.last_hidden_state[:, 1:].mean(1)], 1)
            out.append(torch.nn.functional.normalize(e, dim=1).cpu().numpy().astype(np.float32))
    return np.concatenate(out)


def body_height(kp: np.ndarray) -> float:
    """Shoulder to ankle in px (vertical), NaN if the points are unsure."""
    if (kp[[5, 6, 15, 16], 2] < MIN_CONF).any():
        return float("nan")
    return float(kp[[15, 16], 1].mean() - kp[[5, 6], 1].mean())


def _stamp(video, det_path) -> np.ndarray:
    model = _model_dir()
    return np.array([Path(video).stat().st_mtime, Path(det_path).stat().st_mtime,
                     model.stat().st_mtime if model.exists() else 0.0,
                     Path(f"{det_path}.keypoints.npz").stat().st_mtime, CACHE_FORMAT])


def _crop(lens_image: np.ndarray, box) -> np.ndarray | None:
    h, w = lens_image.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in box[:4])
    x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, w), min(y2, h)
    if y2 - y1 < MIN_BOX_H or x2 <= x1:
        return None
    crop = cv2.resize(lens_image[y1:y2, x1:x2], (CROP_W, CROP_H), interpolation=cv2.INTER_CUBIC)
    return crop[:, :, ::-1]   # BGR -> RGB


def read_cache(det_path: str | Path) -> SceneLooks | None:
    """Features from the cache {det}.appearance.npz, without checking or reading the video; otherwise None."""
    cache = Path(f"{det_path}.appearance.npz")
    if not cache.exists():
        return None
    with np.load(cache) as c:
        return SceneLooks(c["frame"], c["lens"], c["box"], c["embedding"], c["height"])


def read_scene(video: str | Path, det_path: str | Path) -> SceneLooks | None:
    """Features of all detections (every EVERY-th frame, both lenses); cache {det}.appearance.npz.

    Reads the video once. None without an image model."""
    cache = Path(f"{det_path}.appearance.npz")
    stamp = _stamp(video, det_path)
    if cache.exists():
        with np.load(cache) as c:
            if np.array_equal(c["stamp"], stamp):
                return SceneLooks(c["frame"], c["lens"], c["box"], c["embedding"], c["height"])
    model = load_net()
    if model is None:
        return None
    det = json.loads(Path(det_path).read_text())
    with np.load(f"{det_path}.keypoints.npz") as k:
        kp, index = k["kp"], k["index"]
    crops, meta = [], []
    cap = video_io.open_video(video)
    f = 0
    while f < len(det["frames"]):
        ok, image = cap.read()
        if not ok:
            break
        if f % EVERY == 0:
            for li, (name, lens_image) in enumerate(frame_camera.views(det, image)):
                a = index[f, li, 0]
                for j, box in enumerate(det["frames"][f][name]):
                    crop = _crop(lens_image, box)
                    if crop is not None:
                        crops.append(crop)
                        meta.append((f, li, j, body_height(kp[a + j])))
        f += 1
    cap.release()
    net, device = model
    embedding = describe(np.array(crops, np.uint8).reshape(-1, CROP_H, CROP_W, 3), net, device)
    m = np.array(meta, np.float64).reshape(-1, 4)
    out = SceneLooks(m[:, 0].astype(np.int32), m[:, 1].astype(np.int8), m[:, 2].astype(np.int32),
                     embedding.astype(np.float16), m[:, 3].astype(np.float32))
    atomic_write.save_npz(cache, frame=out.frame, lens=out.lens, box=out.box, embedding=out.embedding,
                          height=out.height, stamp=stamp)
    return out


def _discriminant(x: np.ndarray, groups: np.ndarray, shrink: float):
    """Linear discriminant analysis: a mapping that separates image features of different groups and pulls them
    together within a group (at most number of groups − 1 directions)."""
    mu = x.mean(0)
    within = np.zeros((x.shape[1],) * 2)
    means = []
    for g in np.unique(groups):
        xg = x[groups == g]
        means.append(xg.mean(0))
        within += (xg - means[-1]).T @ (xg - means[-1])
    within /= len(x)
    within = (1 - shrink) * within + shrink * np.trace(within) / len(within) * np.eye(len(within))
    values, vectors = np.linalg.eigh(within)
    whiten = vectors @ np.diag(values ** -0.5) @ vectors.T
    _, _, directions = np.linalg.svd((np.array(means) - mu) @ whiten, full_matrices=False)
    projection = whiten @ directions[:len(means) - 1].T
    return lambda e: (e - mu) @ projection


def learn_fingerprint(scene: SceneLooks, where: Mapping[tuple[int, int, int], int],
                      groups: Mapping[str, Mapping[int, np.ndarray]], min_count: int = MIN_TRAIN,
                      shrink: float = SHRINK) -> SceneLooks:
    """Match feature: learns from the long groups (name -> frame -> row as in piece_features) which image features
    separate different players in this match, and returns the features of all detections in this space.
    Two boxes in the same frame are certainly different persons, a long track is the same one; general image features
    hardly separate teammates in the same shirt (AUC 0.8), the learned ones clearly (0.95, research.md R11).
    With fewer than MIN_GROUPS long groups the features stay unchanged."""
    rows, labels = [], []
    for g, frames in enumerate(groups.values()):
        found = [i for f, r in frames.items() if (i := where.get((int(f), int(r[3]), int(r[8])))) is not None]
        if len(found) >= min_count:
            rows += found
            labels += [g] * len(found)
    if len(set(labels)) < MIN_GROUPS:
        return scene
    embedding = scene.embedding.astype(np.float32)
    projected = _discriminant(embedding[rows], np.array(labels), shrink)(embedding)
    projected /= np.maximum(np.linalg.norm(projected, axis=1, keepdims=True), 1e-9)
    return SceneLooks(scene.frame, scene.lens, scene.box, projected.astype(np.float32), scene.height)


def metres_per_pixel(cam, lens: int, ground: np.ndarray) -> np.ndarray:
    """Metres per pixel in the vertical at ground points (n, 2) of a lens; cam is the camera of the frame (tools/frame_camera.py at)."""
    name = frame_camera.lens_names(cam)[lens]
    foot = np.column_stack([ground, np.zeros(len(ground))])
    dv = np.abs(veo_camera.project(cam, name, foot + [0, 0, 1.0])[:, 1] - veo_camera.project(cam, name, foot)[:, 1])
    return 1.0 / np.where(dv > 0, dv, np.nan)


def piece_features(scene: SceneLooks, where: Mapping[tuple[int, int, int], int], frames: Mapping[int, np.ndarray],
                   cam, lo: int | None = None, hi: int | None = None) -> tuple[np.ndarray | None, int, float]:
    """Averaged features (length 1), number of detections and shoulder–ankle size in m (median) of a
    track piece; only frames lo <= f < hi. Rows as from track_players: position r[:2], lens r[3], box number r[8]."""
    rows, ground, lens, at = [], [], [], []
    for f, r in frames.items():
        if (lo is not None and f < lo) or (hi is not None and f >= hi):
            continue
        i = where.get((int(f), int(r[3]), int(r[8])))
        if i is not None:
            rows.append(i)
            ground.append(r[:2])
            lens.append(int(r[3]))
            at.append(int(f))
    if not rows:
        return None, 0, float("nan")
    rows, ground, lens, at = np.array(rows), np.array(ground, float), np.array(lens), np.array(at)
    mean = scene.embedding[rows].astype(np.float32).mean(0)
    mean /= max(float(np.linalg.norm(mean)), 1e-9)
    metres = np.full(len(rows), np.nan)
    for li in range(len(frame_camera.lens_names(cam or {}))):   # a broadcast scene is detected in every frame: track frame = video frame
        m = np.flatnonzero(lens == li)
        if len(m) and cam is not None:
            for view, part in frame_camera.groups(cam, at[m]):
                metres[m[part]] = scene.height[rows[m[part]]] * metres_per_pixel(view, li, ground[m[part]])
    height = float(np.nanmedian(metres)) if np.isfinite(metres).any() else float("nan")
    return mean, len(rows), height


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("detections")
    args = ap.parse_args(argv)
    scene = read_scene(args.video, args.detections)
    if scene is not None:
        print(f"{len(scene.frame)} detections described, size is sure for {np.isfinite(scene.height).mean():.0%} of them")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main()
