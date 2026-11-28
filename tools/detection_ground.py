"""Boxes and ground positions of the detections that an identity assignment uses.

Shared by tools/review_spots.py (finds the disputed spots) and tools/jersey_eval.py (Veo as second opinion); it lives apart so that
the two do not import each other. The camera is loaded only when the function runs.
"""
import json
from collections.abc import Mapping
from pathlib import Path

import numpy as np


def load_scene(det_path: str, camera_path: str, identity: Mapping):
    """Boxes and ground positions (middle of the box's bottom edge) of all detections in the assignment."""
    import veo_camera
    det = json.loads(Path(det_path).read_text())
    cam = veo_camera.load(camera_path)
    boxes, ground = {}, {}
    for p in identity["players"].values():
        for f, lens, box in p["detections"]:
            boxes[(f, lens, box)] = det["frames"][f][veo_camera.LENSES[lens]][box][:4]
    keys = list(boxes)
    for li, lens in enumerate(veo_camera.LENSES):
        mine = [k for k in keys if k[1] == li]
        if mine:
            b = np.array([boxes[k] for k in mine], float)
            g, _ = veo_camera.to_ground(cam, lens, np.column_stack([(b[:, 0] + b[:, 2]) / 2, b[:, 3]]))
            ground.update({k: tuple(v) for k, v in zip(mine, g)})
    return det, cam, boxes, ground
