#!/usr/bin/env python3
"""Estimates 2D keypoints for every detected person of a scene (ViTPose, 17 COCO points).

The players are only about 55 pixels tall in the Veo panorama. ViTPose works per person on an
enlarged crop and delivers clearly more complete points there than a model that looks at
the whole image at once. The result depends only on the boxes from tools/veo_detect.py,
not on the assignment to players, and is therefore computed once per scene.

With --camera only people are processed whose foot point lies on the pitch or at most --margin
metres beside it (spectators and bench drop out, that is about half of all boxes). The
remaining boxes get empty points. Crops and evaluation of the heatmaps run on the
GPU and batched over several frames.

Usage:
    .venv/bin/python tools/veo_keypoints.py VIDEO DETECTIONS.json [--camera CAMERA.json] [--margin 2.0]
                                            [--model models/vitpose-plus-base] [--output FILE.npz]

Output (default: DETECTIONS.json.keypoints.npz):
    kp      (N, 17, 3)  x, y in pixels of the lens, confidence 0..1; all 0 for skipped boxes
    colour  (N,)        colour class of the torso as in tools/veo_colors.py, -1 none, -2 not determinable
    index   (frames, 2, 2)  per frame and lens: first and last+1 row in kp, order as the boxes
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402
import veo_colors  # noqa: E402
from veo_colors import RANGES  # noqa: E402
import video_io  # noqa: E402

MODEL_DIR = "models/vitpose-plus-base"   # usyd-community/vitpose-plus-base, Apache-2.0; about five times slower and hardly different: vitpose-plus-huge
TORSO_CONF = 0.3
BATCH = 96            # people per pass of the network
INPUT = (192, 256)    # width, height of the crop the network sees
PADDING = 1.25        # margin around the box


def torso_colour(image, kp, clusters=None):
    """Colour class of the shirt from the quadrilateral shoulders-hips; None if not determinable.

    image: image (BGR), kp: (17, 3) keypoints in coordinates of this image. clusters: the colour clusters of the detections
    (det["colourClusters"], tools/veo_colors.py --cluster, feature 032): then the class of the nearest cluster in Lab, as the boxes got
    it (-1 when far from every cluster); without them the fixed hues of the home match."""
    if (kp[[5, 6, 11, 12], 2] < TORSO_CONF).any():
        return None
    quad = kp[[5, 6, 12, 11], :2]
    x0, y0 = np.floor(quad.min(axis=0)).astype(int) - 1
    x1, y1 = np.ceil(quad.max(axis=0)).astype(int) + 2
    x0, y0 = max(x0, 0), max(y0, 0)
    patch = image[y0:y1, x0:x1]
    if patch.size == 0:
        return None
    mask = np.zeros(patch.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, cv2.convexHull((quad - [x0, y0]).astype(np.int32)), 1)
    if (mask > 0).sum() < 12:
        return None
    if clusters is not None:
        lab = np.median(cv2.cvtColor(patch, cv2.COLOR_BGR2LAB)[mask > 0].astype(float), axis=0)
        i, distance = veo_colors.nearest(np.asarray(clusters["centres"], float), lab)
        return int(clusters["classes"][str(i)]) if distance <= veo_colors.FAR_FROM_CENTRE else -1
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)[mask > 0]
    vivid = hsv[(hsv[:, 1] > 110) & (hsv[:, 2] > 70)]
    share = {c: sum(((vivid[:, 0] >= lo) & (vivid[:, 0] <= hi)).sum() for lo, hi in rs) / len(hsv) for c, rs in RANGES.items()}
    best = max(share, key=share.get)
    return best if share[best] > 0.2 else -1


class Estimator:
    """ViTPose on the boxes of a frame; boxes: (n, 4) x1, y1, x2, y2. Returns (n, 17, 3).

    Computes like the pre- and post-processing of transformers (unbiased crop after
    Huang et al., position in the heatmap after Zhang et al.), but on the GPU (on the CPU when none is free)."""

    def __init__(self, model_dir=None):
        import torch
        from transformers import VitPoseForPoseEstimation
        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"     # CPU: much slower, for when the GPU is taken
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = VitPoseForPoseEstimation.from_pretrained(model_dir or MODEL_DIR, torch_dtype=self.dtype).to(self.device).eval()
        self.mean = torch.tensor([0.485, 0.456, 0.406], device=self.device).view(1, 3, 1, 1) * 255
        self.std = torch.tensor([0.229, 0.224, 0.225], device=self.device).view(1, 3, 1, 1) * 255
        taps = torch.exp(-torch.arange(-5, 6, device=self.device, dtype=torch.float32) ** 2 / (2 * 0.8**2))
        self.taps = taps / taps.sum()

    def regions(self, boxes):
        """Centre and size of the crop per box: aspect ratio of the network, plus margin."""
        boxes = np.asarray(boxes, np.float32).reshape(-1, 4)
        centre = (boxes[:, :2] + boxes[:, 2:]) / 2
        w, h = boxes[:, 2] - boxes[:, 0], boxes[:, 3] - boxes[:, 1]
        aspect = INPUT[0] / INPUT[1]
        size = np.column_stack([np.maximum(w, h * aspect), np.maximum(h, w / aspect)]) * PADDING
        return centre, size

    def crops(self, image, centre, size):
        """image: (H, W, 3) uint8 BGR on the GPU -> normalised crops (n, 3, 256, 192)."""
        torch = self.torch
        h, w = image.shape[:2]
        c, s = torch.as_tensor(centre, device=self.device), torch.as_tensor(size, device=self.device)
        tx = torch.linspace(0, 1, INPUT[0], device=self.device)
        ty = torch.linspace(0, 1, INPUT[1], device=self.device)
        x = c[:, 0, None] - s[:, 0, None] / 2 + tx[None] * s[:, 0, None]
        y = c[:, 1, None] - s[:, 1, None] / 2 + ty[None] * s[:, 1, None]
        grid = torch.stack([(2 * x / (w - 1) - 1)[:, None, :].expand(-1, INPUT[1], -1), (2 * y / (h - 1) - 1)[:, :, None].expand(-1, -1, INPUT[0])], dim=-1)
        rgb = image.permute(2, 0, 1).flip(0).float()[None].expand(len(c), -1, -1, -1)
        out = torch.nn.functional.grid_sample(rgb, grid, mode="bilinear", padding_mode="zeros", align_corners=True)
        return ((out - self.mean) / self.std).to(self.dtype)

    def locate(self, heat, centre, size):
        """Heatmaps (n, 17, H, W) -> points in the image (n, 17, 3)."""
        torch = self.torch
        n, k, h, w = heat.shape
        heat = heat.float()
        score, idx = heat.flatten(2).max(dim=2)
        px, py = (idx % w), (idx // w)
        pad = torch.nn.functional.pad(heat.reshape(n * k, 1, h, w), (5, 5, 5, 5), mode="replicate")
        blur = torch.nn.functional.conv2d(torch.nn.functional.conv2d(pad, self.taps.view(1, 1, 1, -1)), self.taps.view(1, 1, -1, 1))
        logs = torch.nn.functional.pad(torch.log(blur.clamp(0.001, 50)), (1, 1, 1, 1), mode="replicate").reshape(n, k, -1)
        base = (px + 1) + (py + 1) * (w + 2)

        def at(dx, dy):
            return logs.gather(2, (base + dx + dy * (w + 2))[..., None])[..., 0]
        i, x1, x0, y1, y0 = at(0, 0), at(1, 0), at(-1, 0), at(0, 1), at(0, -1)
        dx, dy = 0.5 * (x1 - x0), 0.5 * (y1 - y0)
        dxx, dyy = x1 - 2 * i + x0, y1 - 2 * i + y0
        dxy = 0.5 * (at(1, 1) - x1 - y1 + 2 * i - x0 - y0 + at(-1, -1))
        hess = torch.stack([torch.stack([dxx, dxy], -1), torch.stack([dxy, dyy], -1)], -2) + torch.finfo(torch.float32).eps * torch.eye(2, device=self.device)
        step = torch.linalg.solve(hess, torch.stack([dx, dy], -1)[..., None])[..., 0]
        fine = torch.stack([px, py], -1).float() - torch.nan_to_num(step, nan=0.0, posinf=0.0, neginf=0.0).clamp(-2, 2)
        c, s = torch.as_tensor(centre, device=self.device)[:, None], torch.as_tensor(size, device=self.device)[:, None]
        xy = c - s / 2 + fine * s / torch.tensor([w - 1.0, h - 1.0], device=self.device)
        return torch.cat([xy, score[..., None]], dim=-1).cpu().numpy().astype(np.float32)

    def run(self, crops, centre, size):
        torch = self.torch
        with torch.no_grad():
            heat = self.model(pixel_values=crops, dataset_index=torch.zeros(len(crops), dtype=torch.long, device=self.device)).heatmaps  # 0 = COCO
            return self.locate(heat, centre, size)

    def __call__(self, image_bgr, boxes):
        boxes = np.asarray(boxes, float).reshape(-1, 4)
        if not len(boxes):
            return np.zeros((0, 17, 3), np.float32)
        centre, size = self.regions(boxes)
        out = []
        with self.torch.no_grad():
            image = self.torch.as_tensor(image_bgr, device=self.device)
            for a in range(0, len(boxes), BATCH):
                out.append(self.run(self.crops(image, centre[a:a + BATCH], size[a:a + BATCH]), centre[a:a + BATCH], size[a:a + BATCH]))
        return np.concatenate(out)


def on_pitch(cam, lens, boxes, margin):
    """Is the foot point of the box on the pitch or at most margin metres beside it?"""
    if cam is None or not len(boxes):
        return np.ones(len(boxes), bool)
    ground, _ = veo_camera.to_ground(cam, lens, np.column_stack([(boxes[:, 0] + boxes[:, 2]) / 2, boxes[:, 3]]))
    with np.errstate(invalid="ignore"):
        return (np.abs(ground[:, 0]) < cam["pitch"]["length"] / 2 + margin) & (np.abs(ground[:, 1]) < cam["pitch"]["width"] / 2 + margin)


def main(video, det_path, camera_path=None, margin=2.0, model_dir=None, out_path=None):
    import torch
    det = json.loads(Path(det_path).read_text())
    frames = det["frames"]
    out_path = out_path or str(det_path) + ".keypoints.npz"
    cam = veo_camera.load(camera_path) if camera_path else None
    estimate = Estimator(model_dir)
    cap = video_io.open_video(video)
    lenses = frame_camera.lens_names(det)
    index = np.zeros((len(frames), len(lenses), 2), np.int64)
    total = sum(len(fr[lens]) for fr in frames for lens in lenses)
    kp, colour = np.zeros((total, 17, 3), np.float32), np.full(total, -2, np.int8)
    pending, waiting, count, done, began = [], 0, 0, 0, time.time()   # pending: (rows in kp, crops, centre, size, image)

    def flush():
        nonlocal pending, waiting, done
        if not pending:
            return
        centre, size = np.concatenate([p[2] for p in pending]), np.concatenate([p[3] for p in pending])
        found = estimate.run(torch.cat([p[1] for p in pending]), centre, size)
        a = 0
        for rows, _, _, _, image in pending:
            kp[rows] = found[a:a + len(rows)]
            for row, q in zip(rows, found[a:a + len(rows)]):
                c = torso_colour(image, q, det.get("colourClusters"))
                colour[row] = -2 if c is None else c
            a += len(rows)
        done += len(found)
        pending, waiting = [], 0

    for fi, fr in enumerate(frames):
        ok, image = cap.read()
        if not ok:
            index[fi:] = count
            break
        frame_cam = frame_camera.at(cam, fr["frame"]) if cam is not None else None
        for li, (lens, lens_image) in enumerate(frame_camera.views(det, image)):
            boxes = np.array(fr[lens], float).reshape(-1, 6)[:, :4]
            index[fi, li] = (count, count + len(boxes))
            rows = count + np.flatnonzero(on_pitch(frame_cam, lens, boxes, margin))
            count += len(boxes)
            if len(rows):
                centre, size = estimate.regions(boxes[rows - index[fi, li, 0]])
                with torch.no_grad():
                    pending.append((rows, estimate.crops(torch.as_tensor(lens_image, device=estimate.device), centre, size), centre, size, lens_image))
                waiting += len(rows)
        if waiting >= BATCH:
            flush()
        if fi % 25 == 0:
            print(f"{fi + 1}/{len(frames)} frames, {done} people", end="\r", flush=True)
    flush()
    atomic_write.save_npz(out_path, kp=kp[:count], colour=colour[:count], index=index)
    seconds = time.time() - began
    print(f"\n{done} of {count} people processed in {len(frames)} frames ({seconds:.0f} s, {done / max(seconds, 1e-9):.0f} people/s) -> {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("detections")
    parser.add_argument("--camera", help="camera file from veo_camera.py: only process people on the pitch")
    parser.add_argument("--margin", type=float, default=2.0, help="this many metres beside the pitch still count")
    parser.add_argument("--model", help=f"folder with the ViTPose weights (default {MODEL_DIR})")
    parser.add_argument("--output")
    args = parser.parse_args()
    main(args.video, args.detections, args.camera, args.margin, args.model, args.output)
