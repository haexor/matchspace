#!/usr/bin/env python3
"""Detects people in a Veo panorama (two lens images stacked on top of each other).

Usage:
    .venv/bin/python tools/veo_detect.py VIDEO OUTPUT.json [FRAMES_PER_SECOND]

Output: for each processed frame the time in the clip and the boxes per lens
(x1, y1, x2, y2, confidence) in pixels of the respective lens image.
"""
import sys

import cv2
from ultralytics import YOLO

import atomic_write
import video_io


def main(video, out, rate="1"):
    model = YOLO("models/yolo11m.pt")
    cap = video_io.open_video(video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    step = max(1, round(fps / float(rate)))
    half = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) // 2
    frames, index = [], 0
    while True:
        ok, image = cap.read()
        if not ok:
            break
        if index % step == 0:
            lenses = [image[:half], image[half:]]
            results = model.predict(lenses, classes=[0], conf=0.2, imgsz=2048, verbose=False)
            frames.append({
                "frame": index,
                "t": index / fps,
                "left": [[round(v, 1) for v in box] for box in results[0].boxes.data[:, :5].tolist()],
                "right": [[round(v, 1) for v in box] for box in results[1].boxes.data[:, :5].tolist()],
            })
            if len(frames) % 20 == 0:
                print(f"{len(frames)} frames, t={index / fps:.0f}s", flush=True)
        index += 1
    atomic_write.write_json(out, {"video": video, "fps": fps, "lensSize": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), half], "frames": frames})
    print(f"{len(frames)} frames -> {out}")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
