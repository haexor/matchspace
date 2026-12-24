#!/usr/bin/env python3
"""Reads feet in the video: big and small toe and heel of both feet per person (RTMPose, Halpe26, 26 points).

ViTPose (tools/veo_keypoints.py) delivers only 17 COCO points and ends at the ankle. Where the toe points and where the sole lies was so far
estimated from the running direction and was often at right angles to the real boot. Here the foot points are read from the image. Halpe26 contains the 17 COCO points
(0 to 16), plus head 17, neck 18, pelvis 19, big toe left 20 and right 21, small toe left 22 and right 23, heel left 24 and right 25.

Model: RTMPose-x Halpe26 (Apache-2.0, OpenMMLab), runs via rtmlib and onnxruntime on the CPU; the weights are loaded on the first
call and are then kept in rtmlib's cache. No images or data leave the machine.

Usage:
    .venv/bin/python tools/veo_feet.py VIDEO DETECTIONS.json [--camera CAMERA.json] [--min-height 60] [--from N --to M] [--output FILE.npz]

Output (default: DETECTIONS.json.feet.npz), rows as in DETECTIONS.json.keypoints.npz (same order of the boxes):
    kp26   (N, 26, 3)  x, y in pixels of the lens, confidence; all 0 for skipped boxes
    index  (frames, 2, 2)
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402
from veo_keypoints import on_pitch  # noqa: E402
import video_io  # noqa: E402

MODEL_URL = ("https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
             "rtmpose-x_simcc-body7_pt-body7-halpe26_700e-384x288-7fb6e239_20230606.zip")
INPUT = (288, 384)       # width, height
MIN_HEIGHT = 60          # pixels of box height: below that the feet are only a few pixels in the image, the result is useless


def load_model(device="cpu"):
    from rtmlib.tools.pose_estimation import RTMPose
    return RTMPose(MODEL_URL, model_input_size=INPUT, to_openpose=False, backend="onnxruntime", device=device)


def main(video, det_path, camera_path=None, min_height=MIN_HEIGHT, first=0, last=None, out_path=None):
    det = json.loads(Path(det_path).read_text())
    frames = det["frames"]
    last = len(frames) if last is None else min(last, len(frames))
    out_path = out_path or str(det_path) + ".feet.npz"
    cam = veo_camera.load(camera_path) if camera_path else None
    model = load_model()
    cap = video_io.open_video(video)
    lenses = frame_camera.lens_names(det)
    index = np.zeros((len(frames), len(lenses), 2), np.int64)
    total = sum(len(fr[lens]) for fr in frames for lens in lenses)
    kp = np.zeros((total, 26, 3), np.float32)
    count = done = 0
    began = time.time()
    for fi, fr in enumerate(frames):
        ok, image = cap.read()
        if not ok:
            index[fi:] = count
            break
        frame_cam = frame_camera.at(cam, fr["frame"]) if cam is not None else None
        for li, (lens, lens_image) in enumerate(frame_camera.views(det, image)):
            boxes = np.array([r[:4] for r in fr[lens]], float).reshape(-1, 4)
            index[fi, li] = (count, count + len(boxes))
            if first <= fi < last and len(boxes):
                keep = on_pitch(frame_cam, lens, boxes, 2.0) & ((boxes[:, 3] - boxes[:, 1]) >= min_height)
                for b in np.flatnonzero(keep):
                    xy, score = model(lens_image, [boxes[b].tolist()])
                    kp[count + b, :, :2], kp[count + b, :, 2] = xy[0], score[0]
                    done += 1
            count += len(boxes)
        if fi % 10 == 0:
            print(f"{fi + 1}/{len(frames)} frames, {done} people, {time.time() - began:.0f} s", end="\r", flush=True)
    atomic_write.save_npz(out_path, kp26=kp[:count], index=index)
    print(f"\n{done} people processed in {last - first} frames ({time.time() - began:.0f} s) -> {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("detections")
    ap.add_argument("--camera")
    ap.add_argument("--min-height", type=int, default=MIN_HEIGHT)
    ap.add_argument("--from", dest="start", type=int, default=0)
    ap.add_argument("--to", dest="end", type=int, default=None)
    ap.add_argument("--output")
    a = ap.parse_args()
    main(a.video, a.detections, a.camera, a.min_height, a.start, a.end, a.output)
