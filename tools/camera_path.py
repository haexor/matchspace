#!/usr/bin/env python3
"""Camera path of a broadcast scene for the viewer (feature 032): per scene frame the broadcast camera's position, rotation and vertical field
of view in the viewer's coordinates, so the viewer can show the scene as the broadcast showed it (mode `broadcast`).

Writes SCENE_DIR/camera-path.bin (per scene frame 8 float32, little-endian: position x, y, z, quaternion x, y, z, w, vertical field of view in
degrees) and meta.cameraPath = {file, frames, fps, format}. Coordinates and quaternion as the fidelity hook takes them (tools/fidelity_camera.py):
Three x = pitch x, y up, z = -pitch y; the camera looks along its -z with y up. The principal point is the image centre (tools/broadcast_fit.py).

Usage:
    .venv/bin/python tools/camera_path.py CAMERA.json SCENE_DIR
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

import atomic_write
import fidelity_camera
import frame_camera

FORMAT = "pos3-quat4-fovy1-f32"
FILE = "camera-path.bin"


def view(cam_frame, position, height):
    """One frame (R world -> camera with rows right, down, forward; K) -> 8 values: Three position, quaternion, vertical field of view (degrees)."""
    r, d, f = np.asarray(cam_frame["R"], float)
    basis = np.column_stack([fidelity_camera.TO_THREE @ r, fidelity_camera.TO_THREE @ -d, fidelity_camera.TO_THREE @ -f])
    fovy = math.degrees(2 * math.atan(height / 2 / float(cam_frame["K"][1])))
    return [*(fidelity_camera.TO_THREE @ np.asarray(position, float)), *fidelity_camera.quaternion(basis), fovy]


def path(cam, frames, fps):
    """(frames, 8) float32: the view of the video frame nearest to each scene frame at `fps`."""
    ratio, last = float(cam["fps"]) / fps, len(cam["frames"]) - 1
    height = cam["lensSize"][1]
    return np.array([view(cam["frames"][min(int(round(t * ratio)), last)], cam["position"], height) for t in range(frames)], np.float32)


def main(camera_path, scene_dir):
    cam = json.loads(Path(camera_path).read_text())
    if not frame_camera.is_broadcast(cam):
        raise SystemExit("only a broadcast camera file has a path; a panorama scene keeps its free camera")
    scene = Path(scene_dir)
    meta = json.loads((scene / "meta.json").read_text())
    values = path(cam, int(meta["frames"]), float(meta["fps"]))
    atomic_write.write_bytes(scene / FILE, values.astype("<f4").tobytes())
    meta["cameraPath"] = {"file": FILE, "frames": int(meta["frames"]), "fps": meta["fps"], "format": FORMAT}
    atomic_write.write_json(scene / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"{len(values)} frames, field of view {values[:, 7].min():.1f}–{values[:, 7].max():.1f}° -> {scene / FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("camera")
    parser.add_argument("scene")
    args = parser.parse_args()
    main(args.camera, args.scene)
