#!/usr/bin/env python3
"""Reads shirt numbers from the video, with a small network of our own that runs locally.

  1. Crops: from the keypoints of each detection ({det}.keypoints.npz, tools/veo_keypoints.py) the back is
     cut out when the player shows their back to the camera (left shoulder in the image left of the
     right one), from just above the shoulder line down to the hip, rectified to 40×32 pixels in greyscale.
  2. Reading: a small convolutional network gives probabilities over 100 classes (0 = no number legible,
     1–99). It is trained only on artificial backs (tools/jersey_synth.py) and on front views from
     our own videos as "no number"; third-party data (Veo) does not flow in.
  3. The readings per detection end up in {det}.numbers.npz (no images). tools/jersey_identity.py votes on
     the number per track.

No image leaves the machine; check crops (--crops) only under data/work/.

Usage:
    .venv/bin/python tools/jersey_reader.py train [--output models/jersey-digits.pt] [--negatives DETECTIONS.json ...] [--seed 0]
        Retrain on confident readings of our own: --init MODEL --pseudo DETECTIONS.json ... --camera CAMERA.json
    .venv/bin/python tools/jersey_reader.py read SCENEVIDEO DETECTIONS.json CAMERA.json [--crops FOLDER]
"""
import argparse
import json
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import jersey_synth  # noqa: E402
from jersey_identity import CLASSES, MAX_NO_NUMBER, NO_NUMBER, Reading  # noqa: E402
import video_io  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
MODEL = REPO / "models" / "jersey-digits.pt"
CROP_H, CROP_W = jersey_synth.CROP_H, jersey_synth.CROP_W
L_SHOULDER, R_SHOULDER, L_HIP, R_HIP = 5, 6, 11, 12
MIN_CONF = 0.3        # minimum confidence of shoulders and hips
MIN_DX = 2.0          # px: how far left of the right shoulder the left one must lie (back to the camera)
MIN_HEIGHT = 18.0     # px shoulder to hip: below this nothing is read
FULL_HEIGHT = 28.0    # px: from here on a reading counts fully
MIN_WEIGHT = 0.3      # weight of a reading at MIN_HEIGHT
ABOVE, BELOW = 0.15, 0.05   # crop: this much torso height above the shoulder line and below the hip line
HALF_WIDTH = (0.7, 0.45)    # half width: the larger of 0.7 × shoulder distance and 0.45 × torso height
EVERY = 2             # every how many frames is read
CACHE_FORMAT = 2.0
PSEUDO_CONFIDENCE = 0.98   # self-training: only tracks whose number the reader has already determined this
PSEUDO_AGREEMENT = 0.8     # confidently and with this much agreement
TTA = ((0, 0, 1.0), (-1, 0, 1.0), (1, 0, 1.0), (0, 0, 0.93), (0, 0, 1.07))   # shift x, y in px and scale


# ---------- Crops ----------

def is_back_view(kp: np.ndarray) -> bool:
    """Does the player show their back to the camera? The nose does not help: the pose model reports it from behind too."""
    if min(kp[L_SHOULDER, 2], kp[R_SHOULDER, 2], kp[L_HIP, 2], kp[R_HIP, 2]) < MIN_CONF:
        return False
    return bool(kp[L_SHOULDER, 0] < kp[R_SHOULDER, 0] - MIN_DX)


def is_front_view(kp: np.ndarray) -> bool:
    if min(kp[L_SHOULDER, 2], kp[R_SHOULDER, 2], kp[L_HIP, 2], kp[R_HIP, 2]) < MIN_CONF:
        return False
    return bool(kp[L_SHOULDER, 0] > kp[R_SHOULDER, 0] + MIN_DX)


def _axis(kp: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    shoulders = (kp[L_SHOULDER, :2] + kp[R_SHOULDER, :2]) / 2
    hips = (kp[L_HIP, :2] + kp[R_HIP, :2]) / 2
    return shoulders.astype(np.float64), hips.astype(np.float64)


def back_height(kp: np.ndarray) -> float:
    shoulders, hips = _axis(kp)
    return float(np.linalg.norm(hips - shoulders))


def back_quad(kp: np.ndarray) -> np.ndarray:
    """Quadrilateral of the back in the frame (top left, top right, bottom right, bottom left), along the torso axis."""
    shoulders, hips = _axis(kp)
    down = hips - shoulders
    h = max(np.linalg.norm(down), 1e-6)
    down /= h
    across = np.array([-down[1], down[0]])
    if across[0] < 0:
        across = -across
    half = max(HALF_WIDTH[0] * abs(kp[L_SHOULDER, 0] - kp[R_SHOULDER, 0]), HALF_WIDTH[1] * h)
    top, bottom = shoulders - down * ABOVE * h, hips + down * BELOW * h
    return np.array([top - across * half, top + across * half, bottom + across * half, bottom - across * half])


def crop_back(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """Rectified greyscale crop CROP_H × CROP_W with stretched contrast."""
    dst = np.float32([[0, 0], [CROP_W, 0], [CROP_W, CROP_H], [0, CROP_H]])
    m = cv2.getPerspectiveTransform(quad.astype(np.float32), dst)
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return jersey_synth.normalise(cv2.warpPerspective(gray, m, (CROP_W, CROP_H), flags=cv2.INTER_LINEAR,
                                                      borderMode=cv2.BORDER_REPLICATE))


def back_crop(image: np.ndarray, kp: np.ndarray) -> np.ndarray | None:
    """Crop of the back, or None if it is too small."""
    if back_height(kp) < MIN_HEIGHT:
        return None
    return crop_back(image, back_quad(kp))


def reading_weight(height_px: float) -> float:
    share = np.clip((height_px - MIN_HEIGHT) / (FULL_HEIGHT - MIN_HEIGHT), 0.0, 1.0)
    return float(MIN_WEIGHT + (1.0 - MIN_WEIGHT) * share)


def check_private_dir(path: str | Path) -> Path:
    """Crops and reports may only live under data/work/ (not checked in, not in the viewer)."""
    p = Path(path)
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    if not p.is_relative_to((REPO / "data" / "work").resolve()):
        raise ValueError(f"{path} is not under data/work/; crops of players stay there")
    return p


# ---------- Network ----------

def build_net():
    import torch.nn as nn

    def block(a, b):
        return [nn.Conv2d(a, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU(inplace=True),
                nn.Conv2d(b, b, 3, padding=1), nn.BatchNorm2d(b), nn.ReLU(inplace=True), nn.MaxPool2d(2)]
    return nn.Sequential(*block(1, 32), *block(32, 64), *block(64, 128), nn.Flatten(), nn.Dropout(0.3),
                         nn.Linear(128 * (CROP_H // 8) * (CROP_W // 8), 128), nn.ReLU(inplace=True),
                         nn.Dropout(0.3), nn.Linear(128, CLASSES))


def _to_tensor(x: np.ndarray, device):
    import torch
    return torch.from_numpy(x.astype(np.float32) / 127.5 - 1.0).unsqueeze(1).to(device)


def load_net(model_path: str | Path = MODEL):
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    net = build_net().to(device)
    net.load_state_dict(torch.load(model_path, map_location=device, weights_only=True))
    net.eval()
    return net, device


def predict(net, device, crops: np.ndarray, chunk: int = 2048) -> np.ndarray:
    import torch
    out = []
    with torch.no_grad():
        for a in range(0, len(crops), chunk):
            out.append(torch.softmax(net(_to_tensor(crops[a:a + chunk], device)), 1).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, CLASSES), np.float32)


def predict_steady(net, device, crops: np.ndarray) -> np.ndarray:
    """Read each crop several times, slightly shifted and scaled, and average: imprecise keypoints
    shift the crop by a pixel or two; that should not flip the reading."""
    if not len(crops):
        return predict(net, device, crops)
    out = np.zeros((len(crops), CLASSES), np.float64)
    for dx, dy, scale in TTA:
        m = cv2.getRotationMatrix2D((CROP_W / 2, CROP_H / 2), 0, scale)
        m[:, 2] += (dx, dy)
        moved = np.stack([cv2.warpAffine(c, m, (CROP_W, CROP_H), borderMode=cv2.BORDER_REPLICATE) for c in crops])
        out += predict(net, device, moved)
    return (out / len(TTA)).astype(np.float32)


def _synth_part(args):
    seed, n = args
    return jersey_synth.batch(n, np.random.default_rng(seed))


def synth_set(n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    parts = [(seed * 100003 + k, 2000) for k in range(max(n // 2000, 1))]
    with Pool() as pool:
        res = pool.map(_synth_part, parts)
    return np.concatenate([r[0] for r in res]), np.concatenate([r[1] for r in res])


def front_crops(det_path: str | Path, limit: int = 20000) -> np.ndarray:
    """Front views from one of our own scenes as examples for "no number" (in memory only)."""
    det = json.loads(Path(det_path).read_text())
    kp_all = np.load(f"{det_path}.keypoints.npz")
    kp, index = kp_all["kp"], kp_all["index"]
    out = []
    cap = video_io.open_video(det["video"] if Path(det["video"]).exists() else Path(det_path).with_suffix("").with_suffix(".mp4"))
    half = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) // 2
    f = 0
    while len(out) < limit:
        ok, image = cap.read()
        if not ok or f >= len(index):
            break
        if f % EVERY == 0:
            for li in range(2):
                lens = image[li * half:(li + 1) * half]
                for k in range(*index[f, li]):
                    if is_front_view(kp[k]) and back_height(kp[k]) >= MIN_HEIGHT:
                        out.append(crop_back(lens, back_quad(kp[k])))
        f += 1
    cap.release()
    return np.array(out, np.uint8).reshape(-1, CROP_H, CROP_W)


def crops_at(video: str | Path, det_path: str | Path, wanted: set[tuple[int, int, int]]) -> dict:
    """Back crops of the wanted detections (frame, lens, box), in memory only."""
    kp_all = np.load(f"{det_path}.keypoints.npz")
    kp, index = kp_all["kp"], kp_all["index"]
    last = max((w[0] for w in wanted), default=-1)
    out = {}
    cap = video_io.open_video(video)
    half = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) // 2
    f = 0
    while f <= last:
        ok, image = cap.read()
        if not ok:
            break
        for li in range(2):
            a, b = index[f, li]
            for j in range(b - a):
                if (f, li, j) in wanted:
                    crop = back_crop(image[li * half:(li + 1) * half], kp[a + j])
                    if crop is not None:
                        out[(f, li, j)] = crop
        f += 1
    cap.release()
    return out


def pseudo_crops(det_path: str, camera_path: str, model_path: str | Path = MODEL) -> tuple[np.ndarray, np.ndarray]:
    """Self-training without third-party data: backs from tracks whose number the reader has already determined
    very confidently and with agreement, with that number as the class. Teaches the network the real shirt lettering."""
    import veo_camera
    from own_scene import own_identities
    import jersey_identity
    det = json.loads(Path(det_path).read_text())
    video = det["video"]
    ids = own_identities(det, veo_camera.load(camera_path), len(det["frames"]), video)
    tracks = {f"{k[0]}-{k[1]}": v[2] for k, v in ids.items()}
    teams = {name: name.rsplit("-", 1)[0] for name in tracks}
    scene = read_scene(video, det_path, model_path)
    votes = jersey_identity.vote(readings_for_tracks(scene, tracks), teams, det["fps"])
    label = {n: v.number for n, v in votes.items()
             if v.number is not None and v.confidence >= PSEUDO_CONFIDENCE and v.agreement >= PSEUDO_AGREEMENT}
    owner = {(f, int(r[3]), int(r[8])): label[n] for n in label for f, r in tracks[n].items()}
    wanted = {(int(f), int(li), int(j)) for f, li, j, p in zip(scene.frame, scene.lens, scene.box, scene.probs)
              if (int(f), int(li), int(j)) in owner and p[NO_NUMBER] < MAX_NO_NUMBER}
    crops = crops_at(video, det_path, wanted)
    keys = sorted(crops)
    print(f"Self-training from {det_path}: numbers {sorted(set(label.values()))}, {len(keys)} backs", flush=True)
    return (np.array([crops[k] for k in keys], np.uint8).reshape(-1, CROP_H, CROP_W),
            np.array([owner[k] for k in keys], np.int64))


def train(out: Path, negatives: list[str], seed: int, samples: int, epochs: int,
          pseudo: list[str] = (), camera: str | None = None, init: Path | None = None) -> float:
    import torch
    torch.manual_seed(seed)
    began = time.time()
    x, y = synth_set(samples, seed)
    real = [front_crops(p) for p in negatives]
    if real:
        neg = np.concatenate(real)
        x, y = np.concatenate([x, neg]), np.concatenate([y, np.full(len(neg), NO_NUMBER)])
        print(f"{len(neg)} front views from our own scenes as \"no number\"", flush=True)
    found = [pseudo_crops(p, camera, init or MODEL) for p in pseudo]
    if found:
        px, py = np.concatenate([f[0] for f in found]), np.concatenate([f[1] for f in found])
        repeat = max(int(0.1 * len(x) / max(len(px), 1)), 1)   # real backs about a tenth of the training
        x, y = np.concatenate([x] + [px] * repeat), np.concatenate([y] + [py] * repeat)
    xv, yv = synth_set(10000, seed + 1)
    print(f"{len(x)} training crops, {len(xv)} for checking ({time.time() - began:.0f} s)", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    net = build_net().to(device)
    if init:
        net.load_state_dict(torch.load(init, map_location=device, weights_only=True))
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-4)
    steps = epochs * (len(x) // 512)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3 if init else 3e-3, total_steps=steps)
    rng = np.random.default_rng(seed)
    yt = torch.from_numpy(y).to(device)
    xt = _to_tensor(x, device)
    for epoch in range(epochs):
        net.train()
        order = torch.from_numpy(rng.permutation(len(x))).to(device)
        for a in range(0, len(x) - 511, 512):
            idx = order[a:a + 512]
            loss = torch.nn.functional.cross_entropy(net(xt[idx]), yt[idx], label_smoothing=0.05)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
        net.eval()
        acc = float((predict(net, device, xv).argmax(1) == yv).mean())
        print(f"  Round {epoch + 1}/{epochs}: loss {loss.item():.3f}, hits on check set {acc:.1%}", flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write.atomic_write(out, lambda f: torch.save(net.state_dict(), f))
    print(f"-> {out} ({time.time() - began:.0f} s)")
    return acc


# ---------- Reading ----------

@dataclass
class SceneReadings:
    """Readings of all backs in a scene, per detection (frame, lens, box)."""
    frame: np.ndarray    # int32[R]
    lens: np.ndarray     # int8[R]
    box: np.ndarray      # int32[R]
    probs: np.ndarray    # float16[R, CLASSES]
    height: np.ndarray   # float32[R], shoulder to hip in px


def _stamp(video, det_path, model_path) -> np.ndarray:
    return np.array([Path(video).stat().st_mtime, Path(det_path).stat().st_mtime, Path(model_path).stat().st_mtime,
                     Path(f"{det_path}.keypoints.npz").stat().st_mtime, CACHE_FORMAT])


def read_scene(video: str | Path, det_path: str | Path, model_path: str | Path = MODEL,
               crops_dir: str | Path | None = None) -> SceneReadings:
    """Reads all backs of the scene (every EVERY-th frame); cache {det}.numbers.npz."""
    cache = Path(f"{det_path}.numbers.npz")
    stamp = _stamp(video, det_path, model_path)
    if cache.exists() and crops_dir is None:
        c = np.load(cache)
        if np.array_equal(c["stamp"], stamp):
            return SceneReadings(c["frame"], c["lens"], c["box"], c["probs"], c["height"])
    kp_all = np.load(f"{det_path}.keypoints.npz")
    kp, index = kp_all["kp"], kp_all["index"]
    crops, meta = [], []
    cap = video_io.open_video(video)
    half = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) // 2
    f = 0
    while f < len(index):
        ok, image = cap.read()
        if not ok:
            break
        if f % EVERY == 0:
            for li in range(2):
                a, b = index[f, li]
                lens = image[li * half:(li + 1) * half]
                for k in range(a, b):
                    if not is_back_view(kp[k]):
                        continue
                    crop = back_crop(lens, kp[k])
                    if crop is not None:
                        crops.append(crop)
                        meta.append((f, li, k - a, back_height(kp[k])))
        f += 1
    cap.release()
    net, device = load_net(model_path)
    probs = predict_steady(net, device, np.array(crops, np.uint8).reshape(-1, CROP_H, CROP_W))
    m = np.array(meta, np.float64).reshape(-1, 4)
    out = SceneReadings(m[:, 0].astype(np.int32), m[:, 1].astype(np.int8), m[:, 2].astype(np.int32),
                        probs.astype(np.float16), m[:, 3].astype(np.float32))
    atomic_write.save_npz(cache, frame=out.frame, lens=out.lens, box=out.box, probs=out.probs, height=out.height,
                          stamp=stamp)
    if crops_dir is not None:
        _write_crops(check_private_dir(crops_dir), crops, out)
    return out


def _write_crops(folder: Path, crops: list[np.ndarray], readings: SceneReadings) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for i, crop in enumerate(crops):
        best = int(np.argmax(readings.probs[i]))
        cv2.imwrite(str(folder / f"f{readings.frame[i]:04d}_l{readings.lens[i]}_b{readings.box[i]:02d}_n{best:02d}.png"), crop)


def readings_for_tracks(scene: SceneReadings, tracks: Mapping[str, Mapping[int, np.ndarray]]) -> list[Reading]:
    """Assign readings to the tracks: track row r with lens r[3] and box number r[8] (tools/track_players.detections)."""
    owner = {}
    for track, frames in tracks.items():
        for f, r in frames.items():
            owner[(int(f), int(r[3]), int(r[8]))] = track
    out = []
    for i in range(len(scene.frame)):
        track = owner.get((int(scene.frame[i]), int(scene.lens[i]), int(scene.box[i])))
        if track is not None:
            out.append(Reading(track, int(scene.frame[i]), scene.probs[i].astype(np.float64), reading_weight(float(scene.height[i]))))
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--output", type=Path, default=MODEL)
    t.add_argument("--negatives", nargs="*", default=[])
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--samples", type=int, default=400000)
    t.add_argument("--epochs", type=int, default=12)
    t.add_argument("--pseudo", nargs="*", default=[], help="scenes for self-training (DETECTIONS.json)")
    t.add_argument("--camera", help="camera of the scenes for self-training")
    t.add_argument("--init", type=Path, help="start from this model (retraining)")
    r = sub.add_parser("read")
    r.add_argument("video")
    r.add_argument("detections")
    r.add_argument("camera")
    r.add_argument("--crops")
    r.add_argument("--model", default=str(MODEL))
    args = ap.parse_args(argv)
    if args.cmd == "train":
        try:
            train(args.output, args.negatives, args.seed, args.samples, args.epochs, args.pseudo, args.camera, args.init)
        except jersey_synth.FontNotFound as err:
            sys.exit(f"No font for the training images: {err}")
        return
    if args.crops:
        check_private_dir(args.crops)
    import jersey_identity
    import track_players
    import veo_camera
    from own_scene import TEAM_OF_COLOUR
    began = time.time()
    scene = read_scene(args.video, args.detections, args.model, args.crops)
    det = json.loads(Path(args.detections).read_text())
    tracks = track_players.track(det, veo_camera.load(args.camera))
    named = {f"{TEAM_OF_COLOUR.get(tr['colour'], 'opponent')}-{k}": tr["frames"] for k, tr in enumerate(tracks)}
    teams = {name: name.split("-")[0] for name in named}
    votes = jersey_identity.vote(readings_for_tracks(scene, named), teams, det["fps"])
    print(f"{len(scene.frame)} backs read in {time.time() - began:.0f} s")
    for name, v in sorted(votes.items(), key=lambda kv: -kv[1].windows):
        if v.ranked:
            print(f"  {name:16s} {str(v.number or '?'):>3s}  best {v.ranked[0][0]:2d} ({v.ranked[0][1]:.2f}), "
                  f"windows {v.windows}, over {v.span_s:.1f} s, agreement {v.agreement:.0%}")


if __name__ == "__main__":
    main()
