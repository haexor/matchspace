"""Filled starts and ends of a track under a panning camera (tools/scene_fill.py): where the picture shows empty grass, the player
waits beside the picture instead."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from scene_util import runs  # noqa: E402

SEEN_EMPTY = 1.0        # s: a filled start or end that stands in the picture longer than this without a detection is moved beside it
BESIDE = 40             # px: the centre of a figure this far beside the picture is out of sight
BODY_CENTRE = 0.9       # m: height of the body centre
PUSH_ROUNDS = 12        # rounds of moving beside the picture and smoothing
PUSH_SMOOTH = 6         # frames to each side over which the moved path is averaged
RETURN_SPEED = 7.0      # m/s: a player who left the picture can be this far away when he returns


def empty_picture(cam, detections):
    """The picture(frame, point) of keep_out_of_picture for a broadcast camera and the detections of its clip: a point counts as in the picture where
    the camera shows it and nobody was detected there. Frames are frames of the scene."""
    import frame_camera
    import veo_camera
    import video_io
    lens, (width, height) = frame_camera.BROADCAST_LENS, cam["lensSize"]
    view, ratio = frame_camera.by_output_frame(cam), float(cam["fps"]) / video_io.SCENE_FPS
    boxes = [np.array([d[:4] for d in f.get(lens, [])], float).reshape(-1, 4) for f in detections["frames"]]

    def picture(frame, point):
        camera = view(int(frame))
        x, y = veo_camera.project(camera, lens, [[point[0], point[1], BODY_CENTRE]])[0]
        if not (-BESIDE < x < width + BESIDE and -BESIDE < y < height + BESIDE):
            return None
        b = boxes[min(int(round(frame * ratio)), len(boxes) - 1)]
        if ((b[:, 0] <= x) & (x <= b[:, 2]) & (b[:, 1] <= y) & (y <= b[:, 3])).any():
            return None
        return veo_camera.to_ground(camera, lens, [[-BESIDE - 1, y], [width + BESIDE + 1, y]], BODY_CENTRE)[0]
    return picture


def keep_out_of_picture(xy, filled, picture, fps):
    """Filled starts and ends where the panning camera shows empty grass: the player waits beside the picture instead. xy: (T, 2), modified.

    picture(frame, point) returns None when the point is not in the picture, otherwise the nearest points beside it (left, right) in metres, NaN where
    there is none. Each stretch goes to the one side that needs the lower speed; where that does not at least halve the
    frames on empty grass it stays as it is.
    Returns the changed stretches [(from, to)]."""
    changed = []
    total = len(xy)
    for a, b in runs(filled):
        if a > 0 and b < total - 1 or (a == 0 and b == total - 1):
            continue
        frames = np.arange(a, b + 1)
        before = sum(picture(f, xy[f]) is not None for f in frames)
        if before < SEEN_EMPTY * fps:
            continue
        edge = b + 1 if a == 0 else a - 1
        order = frames[::-1] if a == 0 else frames          # away from the last detected position
        best = None
        for side in (0, 1):
            path = np.vstack([xy[edge], xy[order]])
            for _ in range(PUSH_ROUNDS):
                moved = path.copy()
                for k, f in enumerate(order, 1):
                    beside = picture(f, path[k])
                    if beside is not None and not np.isnan(beside[side]).any():
                        moved[k] = beside[side]
                padded = np.pad(moved, ((PUSH_SMOOTH, PUSH_SMOOTH), (0, 0)), mode="edge")
                path = np.stack([np.convolve(c, np.ones(2 * PUSH_SMOOTH + 1) / (2 * PUSH_SMOOTH + 1), "valid") for c in padded.T], axis=1)
                path[0] = xy[edge]
                for k in range(1, len(path)):               # nobody runs faster than this, from the detected position outwards
                    step = path[k] - path[k - 1]
                    far = np.linalg.norm(step) * fps / RETURN_SPEED
                    if far > 1:
                        path[k] = path[k - 1] + step / far
            left = sum(picture(f, path[k]) is not None for k, f in enumerate(order, 1))
            if best is None or left < best[0]:
                best = (left, path)
        if best[0] <= before / 2:                           # otherwise he was lost in the middle of the picture: running out of it would be invented
            xy[order] = best[1][1:]
            changed.append((int(a), int(b)))
    return changed
