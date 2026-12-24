#!/usr/bin/env python3
"""Proximity of a scene to the Veo camera: how large (in pixels) is the player at the ball in the panorama image?

All measurement accuracy depends on the resolution: the ball is only a few pixels in size, a player far away under 60 pixels tall. There ball and
pose are not reliable (the ball jitters by metres in depth, joints are too small). The viewer therefore loads a scene only if it is
near and the ball does not jump (meta.json: `quality.ok`); with `&far=1` it can still be opened.

Measured from the finished scene (paths and camera): per frame with a ball the nearest player (at most NEAR_BALL_M away); his head/foot height
(1.7 m and 0 m above his position) is projected into the panorama, the height in pixels averaged (median). From NEAR_PX the scene counts as near
(the throw scene is at about 85, the best near scene above 110; the ranking in tools/scene_finder.py measures the same from the boxes).
A broadcast clip has its own threshold, NEAR_PX_BROADCAST: the panorama's was not taken over (feature 032).

Usage:  .venv/bin/python tools/scene_quality.py SCENE_DIR CAMERA.json   (writes `quality` to meta.json)
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402

NEAR_PX = 80.0             # pixels: from this player height at the ball a scene counts as near
NEAR_PX_BROADCAST = 60.0   # pixels, broadcast clip (032): sharp 720p frames, measured anew; at 61-62 px the fitted skeletons lay on the
                           # players and every sampled player frame had a pose (Denmark-Norway); below this nothing was checked
NEAR_BALL_M = 3.0          # m: the player whose height is measured stands this close to the ball
PLAYER_M = 1.7             # m: assumed body height for the projection
BALL_JUMP_MS = 25.0        # m/s: the ball does not move faster than this in youth football; frames above it are jumps of the track (bullet)


def pixel_height(cam, xy: np.ndarray) -> float | None:
    """Height in pixels of a player standing at xy (metres), in the lens in which he lies in the image; None if he lies in neither."""
    best = None
    width, height = cam["lensSize"]
    for lens in frame_camera.lens_names(cam):
        foot = veo_camera.project(cam, lens, [[xy[0], xy[1], 0.0]])[0]
        head = veo_camera.project(cam, lens, [[xy[0], xy[1], PLAYER_M]])[0]
        if np.isnan(foot).any() or np.isnan(head).any():
            continue
        if 0 <= foot[0] < width and 0 <= foot[1] < height:
            h = float(np.linalg.norm(foot - head))
            best = h if best is None else max(best, h)
    return best


def lead_height(cam, xy: np.ndarray, kinds: list, ball: int) -> float | None:
    """Mean height (median, pixels) of the player at the ball over all frames in which the ball is present and a player stands at most NEAR_BALL_M away."""
    players = [i for i, k in enumerate(kinds) if k == "player"]
    if not players:
        return None
    heights = []
    for f in range(len(xy)):
        b = xy[f, ball]
        if np.isnan(b).any():
            continue
        d = np.linalg.norm(xy[f, players] - b, axis=1)
        d = np.where(np.isnan(d), np.inf, d)
        k = int(np.argmin(d))
        if d[k] > NEAR_BALL_M:
            continue
        h = pixel_height(frame_camera.of(cam, f), xy[f, players[k]])
        if h is not None:
            heights.append(h)
    return float(np.median(heights)) if heights else None


def ball_jumps(xy: np.ndarray, ball: int, fps: float) -> int:
    """Frames in which the ball (ground position) moves faster than BALL_JUMP_MS, without it missing in either of the two frames."""
    step = np.linalg.norm(np.diff(xy[:, ball], axis=0), axis=1) * fps
    return int(np.nansum(step > BALL_JUMP_MS))


def quality(meta: dict, xy: np.ndarray, cam) -> dict:
    """Quality figures of a scene: xy (frames, entities, 2) at the output pace; cam a camera (a broadcast camera follows the frames)."""
    near_px = NEAR_PX_BROADCAST if frame_camera.is_broadcast(cam) else NEAR_PX
    cam = frame_camera.by_output_frame(cam)
    kinds = [e["kind"] for e in meta["entities"]]
    ball = kinds.index("ball") if "ball" in kinds else None
    px = lead_height(cam, xy, kinds, ball) if ball is not None else None
    jumps = ball_jumps(xy, ball, float(meta["fps"])) if ball is not None else 0
    return {"leadHeightPx": None if px is None else round(px, 1), "minPx": near_px, "near": bool(px is not None and px >= near_px),
            "ballJumps": jumps, "ok": bool(px is not None and px >= near_px and jumps == 0)}


def main(scene_dir, camera_path) -> dict:
    import game_analysis
    scene = game_analysis.load(scene_dir)
    q = quality(scene.meta, scene.xy, veo_camera.load(camera_path))
    path = Path(scene_dir) / "meta.json"
    meta = json.loads(path.read_text())
    meta["quality"] = q
    atomic_write.write_json(path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"{scene_dir}: player at the ball {q['leadHeightPx']} px tall -> {'near' if q['near'] else 'FAR'}, ball jumps {q['ballJumps']} -> {'ok' if q['ok'] else 'viewer loads only with &far=1'}")
    return q


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
