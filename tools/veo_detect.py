#!/usr/bin/env python3
"""Detects people in a Veo panorama (two lens images stacked on top of each other) or, with a broadcast camera file, in the one view of a
broadcast frame (feature 032).

Usage:
    .venv/bin/python tools/veo_detect.py VIDEO OUTPUT.json [FRAMES_PER_SECOND] [--camera CAMERA.json]

Output: for each processed frame the time in the clip and the boxes per lens (x1, y1, x2, y2, confidence) in pixels of the respective
lens image. A broadcast clip gets "kind": "broadcast" and the one lens "main", and is detected in every frame whatever the rate: a scene frame
is then also the video frame of the clip, which the camera per frame (tools/frame_camera.py) is indexed by. Its graphics (score bug, logo;
tools/overlay_mask.py) are saved as OUTPUT.overlay.png, and boxes whose centre lies on them are dropped.
"""
import argparse
import json
from pathlib import Path

import cv2
from ultralytics import YOLO

import atomic_write
import frame_camera
import overlay_mask
import video_io

IMAGE_SIZE = {"panorama": 2048, "broadcast": 1280}   # detector input: a Veo lens image is 2048 wide, a broadcast frame 1280


def main(video, out, rate="1", camera=None):
    model = YOLO("models/yolo11m.pt")
    cam = json.loads(Path(camera).read_text()) if camera else {}
    kind = "broadcast" if frame_camera.is_broadcast(cam) else "panorama"
    cap = video_io.open_video(video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    step = 1 if kind == "broadcast" else max(1, round(fps / float(rate)))
    height = frame_camera.lens_height(cam, int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    frames, index = [], 0
    while True:
        ok, image = cap.read()
        if not ok:
            break
        if index % step == 0:
            views = frame_camera.views(cam, image)
            results = model.predict([v for _, v in views], classes=[0], conf=0.2, imgsz=IMAGE_SIZE[kind], verbose=False)
            entry = {"frame": index, "t": index / fps}
            for (lens, _), res in zip(views, results):
                entry[lens] = [[round(v, 1) for v in box] for box in res.boxes.data[:, :5].tolist()]
            frames.append(entry)
            if len(frames) % 20 == 0:
                print(f"{len(frames)} frames, t={index / fps:.0f}s", flush=True)
        index += 1
    result = {"video": video, "fps": fps, "lensSize": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), height], "frames": frames}
    if kind == "broadcast":
        result["kind"] = "broadcast"
        drop_graphics(result, video, out)
    atomic_write.write_json(out, result)
    print(f"{len(frames)} frames -> {out}")


def drop_graphics(det, video, out):
    """Drops the boxes of a broadcast clip whose centre lies on its graphics; the mask goes to OUTPUT.overlay.png for the ball search."""
    mask = overlay_mask.from_video(video)
    atomic_write.write_bytes(f"{out}.overlay.png", overlay_mask.png(mask))
    dropped = 0
    for fr in det["frames"]:
        boxes = fr[frame_camera.BROADCAST_LENS]
        centres = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in boxes]
        on = overlay_mask.inside(mask, centres) if boxes else []
        fr[frame_camera.BROADCAST_LENS] = [b for b, o in zip(boxes, on) if not o]
        dropped += int(sum(on))
    print(f"graphics: {mask.mean():.1%} of the picture, {dropped} boxes on it dropped -> {out}.overlay.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("output")
    parser.add_argument("rate", nargs="?", default="1", help="frames per second to process (default 1)")
    parser.add_argument("--camera", help="broadcast camera file (tools/broadcast_camera.py): the whole frame is one view")
    args = parser.parse_args()
    main(args.video, args.output, args.rate, args.camera)
