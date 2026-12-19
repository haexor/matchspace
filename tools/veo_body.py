#!/usr/bin/env python3
"""Reads the whole body of every player in the video: 3D joints, hands, feet, head direction (SAM 3D Body, MHR body).

The template from tools/pose_fit.py (run cycle plus 17 image points) does not yield a possible pose when players overlap or turn:
feet in the ground, swapped arms, wrong head direction. A body model that estimates a whole, anatomically possible pose
from an image crop delivers exactly these parts. It runs per person on a crop; the box comes from the player's path (not from the detection),
so that even two players in a duel can be separated where the detector delivers only one box.

Does not run in the project venv but in its own environment (see docs/body-model.md): the model needs its own dependencies, and the weights
(facebook/sam-3d-body-dinov3, SAM License) have to be unlocked at Hugging Face. Everything runs locally; no images leave the machine.

Usage (in the venv of the body model):
    python tools/veo_body.py SCENE_DIR CAMERA.json VIDEO DETECTIONS.json.body.npz [--code models/sam-3d-body] [--from N --to M] [--min-height 50]
SCENE_DIR is the finished scene (paths of the players); VIDEO the scene section in which frame n of the scene lies at n * 29.97 / 25.

Output (npz), one row per person and frame:
    ids (E,)     identifiers of the figures (meta.entities)  player (n,)  index into it      frame (n,)  scene frame      lens (n,)  0 left, 1 right
    box (n, 4)   pixels of the lens                     kp3d (n, 70, 3)  MHR70 in metres, axes of the model camera (pinhole over the lens image)
    kp2d (n, 70, 2)  pixels of the lens                 cam_t (n, 3)  shift of the model in its camera    focal (n,)  its focal length in pixels
"""
import argparse
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402
from scene_overlay import load_scene  # noqa: E402
import video_io  # noqa: E402

REPO = "facebook/sam-3d-body-dinov3"
HEAD = 1.6               # m: height for the box above the foot point
BOX_H, BOX_W = 1.05, 1.1  # factor on the player's image height: height and width of the box (wide enough for lunges)
MIN_HEIGHT = 50          # pixels: a smaller player is too coarse for the model


def player_boxes(cam, tracks, f, players):
    """Per player with a position in frame f: (index, lens, box in pixels of the lens). The box comes from the path."""
    out = []
    width, height = cam["lensSize"]
    for e in players:
        p = tracks[f, e]
        if np.isnan(p[0]):
            continue
        for li, name in enumerate(frame_camera.lens_names(cam)):
            foot, head = veo_camera.project(cam, name, [[p[0], p[1], 0.0], [p[0], p[1], HEAD]])
            if np.isnan(foot).any() or np.isnan(head).any() or not (0 <= foot[0] < width and 0 <= foot[1] < height):
                continue
            h = abs(foot[1] - head[1]) * BOX_H
            cx, cy = foot[0], (foot[1] + head[1]) / 2
            out.append((e, li, [cx - BOX_W * h / 2, cy - h / 2, cx + BOX_W * h / 2, cy + h / 2], h))
            break
    return out


def save(out_path, meta, rows):
    """Writes the readings so far; to a second file first, so a run that is stopped while writing leaves the last complete file."""
    tmp = f"{out_path}.tmp.npz"
    np.savez_compressed(tmp, ids=np.array([e["id"] for e in meta["entities"]]), **{k: np.array(v) for k, v in rows.items()})
    os.replace(tmp, out_path)


def main(scene, camera, video, out_path, code, first, last, min_height):
    sys.path.insert(0, str(code))
    from sam_3d_body import SAM3DBodyEstimator, load_sam_3d_body_hf
    meta, tracks = load_scene(scene)
    cam = veo_camera.load(camera)
    players = [i for i, e in enumerate(meta["entities"]) if e["kind"] == "player"]
    model, cfg = load_sam_3d_body_hf(REPO)
    est = SAM3DBodyEstimator(model, cfg)
    cap = video_io.open_video(video)
    ratio = video_io.frame_rate(video) / video_io.SCENE_FPS
    last = meta["frames"] if last is None else min(last, meta["frames"])
    rows = {k: [] for k in ("player", "frame", "lens", "box", "kp3d", "kp2d", "cam_t", "focal")}
    began = time.time()
    for f in range(first, last):
        video_frame = int(round(f * ratio))
        cap.set(cv2.CAP_PROP_POS_FRAMES, video_frame)
        ok, image = cap.read()
        if not ok:
            print(f"Video frame for scene frame {f} not readable: frames {f} to {last - 1} stay without a body reading.", flush=True)
            break
        todo = [b for b in player_boxes(frame_camera.at(cam, video_frame), tracks, f, players) if b[3] >= min_height]
        for li, (_, lens_image) in enumerate(frame_camera.views(cam, image)):
            mine = [b for b in todo if b[1] == li]
            if not mine:
                continue
            lens = cv2.cvtColor(lens_image, cv2.COLOR_BGR2RGB)
            res = est.process_one_image(lens, bboxes=np.array([b[2] for b in mine], np.float32))
            if len(res) != len(mine):   # else zip() below would give readings to the wrong players
                sys.exit(f"Frame {f}: {len(res)} bodies for {len(mine)} boxes")
            for (e, _, box, _), r in zip(mine, res):
                for key, value in (("player", e), ("frame", f), ("lens", li), ("box", box), ("kp3d", r["pred_keypoints_3d"]),
                                   ("kp2d", r["pred_keypoints_2d"]), ("cam_t", r["pred_cam_t"]), ("focal", float(r["focal_length"]))):
                    rows[key].append(value)
        if (f + 1) % 10 == 0 or f == last - 1:
            print(f"{f + 1}/{last} frames, {len(rows['player'])} people, {time.time() - began:.0f} s", flush=True)
            save(out_path, meta, rows)
    cap.release()
    save(out_path, meta, rows)   # also the frames read since the last tenth one when the video ended early
    print(f"-> {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("camera")
    ap.add_argument("video")
    ap.add_argument("output")
    ap.add_argument("--code", default="models/sam-3d-body")
    ap.add_argument("--from", dest="start", type=int, default=0)
    ap.add_argument("--to", dest="end", type=int, default=None)
    ap.add_argument("--min-height", type=int, default=MIN_HEIGHT)
    a = ap.parse_args()
    main(a.scene, a.camera, a.video, a.output, a.code, a.start, a.end, a.min_height)
