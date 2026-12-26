#!/usr/bin/env python3
"""What the video says about each player's body at 25 frames per second: the readings of their own view that belong to them (read_bodies.py).

    .venv/bin/python tools/figures/observations.py SCENE.json [--players ID,...]

A reading counts for the player whose path it fits best among everybody. The readings at video rate are brought to the scene frames; longer gaps stay empty.
PLAYER/obs.npz: rel (frames, 70, 3) points relative to the hip centre in pitch axes, k2 (frames, 70, 2) points in the picture, occluded share covered by players in
front, height, syn (frames, 70, 3) the pose of the scene for stretches nobody saw, track (frames, 2), camera W, C, K, view_scale and view_frame to get from k2
back to the picture in view/. The picture of k2 and K is scaled so that a player is PERSON pixels high. Tests: tests/test_figures_observations.py.
"""
import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import body_pose as bp  # noqa: E402
import scene_util  # noqa: E402
from figures import player_views, scene_file  # noqa: E402
from synth_poses import I  # noqa: E402

POINTS = 70                # MHR70
PERSON = 110.0             # pixels: height of a player in the units of k2; the motion solver weighs its image errors in them
SCALE = PERSON / player_views.PLAYER_HEIGHT     # from pixels of the view to these units
MATCH = 0.55               # of a player's height: how far the hip may lie from the path
RIVAL = 0.05               # of a player's height: how much closer the hip may be to somebody else's path
MAX_GAP = 0.14             # s: readings farther apart are not connected
BEFORE, AFTER = 0.03, 0.05  # s: a scene frame this long before the first or after the last reading still takes it
HIP_HEIGHT, PERSON_HEIGHT, HALF_WIDTH = 0.85, 1.6, 0.2   # m, m, share of the height: box of a player around their path

# scene joint -> MHR70 point
SCENE_POINTS = {"nose": bp.NOSE, "neck": bp.NECK, "lShoulder": bp.L_SHOULDER, "rShoulder": bp.R_SHOULDER, "lElbow": bp.L_ELBOW, "rElbow": bp.R_ELBOW,
                "lWrist": bp.L_WRIST, "rWrist": bp.R_WRIST, "lHip": bp.L_HIP, "rHip": bp.R_HIP, "lKnee": bp.L_KNEE, "rKnee": bp.R_KNEE,
                "lAnkle": bp.L_ANKLE, "rAnkle": bp.R_ANKLE, "lHeel": bp.L_HEEL, "rHeel": bp.R_HEEL, "lToe": bp.L_BIG_TOE, "rToe": bp.R_BIG_TOE}
LEGS = ((bp.L_HIP, bp.L_KNEE, bp.L_ANKLE, bp.L_HEEL, bp.L_BIG_TOE), (bp.R_HIP, bp.R_KNEE, bp.R_ANKLE, bp.R_HEEL, bp.R_BIG_TOE))
HIPS, ANKLES = [bp.L_HIP, bp.R_HIP], [bp.L_ANKLE, bp.R_ANKLE]


@dataclass
class View:
    """The camera of a player's view (player_views.ViewCamera) at some moments, as read from view.npz."""

    W: np.ndarray
    C: np.ndarray
    K: np.ndarray

    def at(self, index: np.ndarray) -> "View":
        return View(self.W[index], self.C[index], self.K[index])

    def project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Pitch points (n, k, 3), k per moment -> pixels (n, k, 2) and depth (n, k)."""
        local = np.einsum("nki,nji->nkj", points - self.C[:, None], self.W)
        return local[..., :2] / local[..., 2:] * self.K[:, None, :2] + self.K[:, None, 2:], local[..., 2]


# ---------------------------------------------------------------- the pose of the scene, for stretches nobody saw

def stand_upright(points: np.ndarray, xy: np.ndarray, fps: float = 25.0) -> np.ndarray:
    """Someone who stands still where nobody sees them stands on straight legs. points (frames, 70, 3) relative to the hip centre, xy the path."""
    if np.isnan(xy).all():
        return points
    out = points.copy()
    frames = np.arange(len(xy))
    smooth = np.stack([np.convolve(np.pad(column, 12, mode="edge"), np.ones(25) / 25, "valid") for column in player_views.path_at(xy, frames, frames).T], axis=1)
    pace = np.linalg.norm(np.gradient(smooth, axis=0), axis=1) * fps
    weight = np.clip((0.9 - pace) / 0.5, 0, 1)[:, None]
    down = np.array([0, 0, -1.0])

    def length(a: int, b: int) -> np.ndarray:
        return np.linalg.norm(points[:, b] - points[:, a], axis=1)[:, None]

    for hip, knee, ankle, heel, toe in LEGS:
        forward = scene_util.unit((points[:, toe] - points[:, heel]) * [1, 1, 0])
        outward = scene_util.unit(points[:, hip] * [1, 1, 0])
        new_knee = points[:, hip] + down * length(hip, knee) * 0.997 + forward * 0.03 + outward * 0.02
        new_ankle = new_knee + down * length(knee, ankle) * 0.997 - forward * 0.03 + outward * 0.02
        new_heel = new_ankle - forward * 0.05 + down * 0.06
        new_toe = new_heel + forward * length(heel, toe)
        for point, target in ((knee, new_knee), (ankle, new_ankle), (heel, new_heel), (toe, new_toe)):
            out[:, point] = (1 - weight) * points[:, point] + weight * target
    return out


def head_height(points: np.ndarray) -> np.ndarray:
    """Nose above the ankles (frames,)."""
    return points[:, bp.NOSE, 2] - points[:, ANKLES, 2].mean(axis=1)


def without_falls(points: np.ndarray) -> np.ndarray:
    """Nobody falls where nobody sees it: the scene's pose is left out around every fall, the learned movement takes over there."""
    height = head_height(points)
    if np.isnan(height).all():
        return points
    low = np.nan_to_num(height, nan=9.0) < 0.8 * np.nanmedian(height)
    out = points.copy()
    out[np.convolve(np.pad(low, 8), np.ones(17), "valid") > 0] = np.nan
    return out


def scene_pose(scene: scene_file.Scene, player: str) -> np.ndarray:
    """The pose of the scene as MHR70 points (frames, 70, 3) around the hip centre; points the scene does not have are NaN."""
    joints = scene.joints[:, scene.players.index(player)]
    joints = joints - (joints[:, I["lHip"]] + joints[:, I["rHip"]])[:, None] / 2
    points = np.full((scene.frames, POINTS, 3), np.nan)
    for name, point in SCENE_POINTS.items():
        points[:, point] = joints[:, I[name]]
    return without_falls(stand_upright(points, scene.path(player)))


# ---------------------------------------------------------------- readings

def covered(box: np.ndarray, other: np.ndarray) -> float:
    """Share of `box` (x1, y1, x2, y2) that `other` covers."""
    width = max(0.0, min(box[2], other[2]) - max(box[0], other[0]))
    height = max(0.0, min(box[3], other[3]) - max(box[1], other[1]))
    return width * height / ((box[2] - box[0]) * (box[3] - box[1]))


def assign(view: View, hips: np.ndarray, paths: dict[str, np.ndarray], player: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Which readings belong to `player`. hips (n, 2): hip centre of each reading in the view; paths {player: (n, 2) place at that moment}.
    Returns (belongs, share covered by players in front, distance of the hip from the path in player heights)."""
    distance, boxes, depth = {}, {}, {}
    for name, xy in paths.items():
        column = [np.column_stack([xy, np.full(len(xy), z)]) for z in (HIP_HEIGHT, 0.0, PERSON_HEIGHT)]
        pixel, away = view.project(np.stack(column, axis=1))
        visible = away.min(axis=1) > 1
        hip, foot, head = pixel[:, 0], pixel[:, 1], pixel[:, 2]
        distance[name] = np.where(visible, np.linalg.norm(hip - hips, axis=1) / player_views.PLAYER_HEIGHT, np.inf)
        height = foot[:, 1] - head[:, 1]
        boxes[name] = np.column_stack([hip[:, 0] - HALF_WIDTH * height, head[:, 1], hip[:, 0] + HALF_WIDTH * height, foot[:, 1]])
        depth[name] = np.where(visible, away[:, 0], np.inf)
    own = distance[player]
    nearest = np.min(list(distance.values()), axis=0)
    belongs = (own < MATCH) & (own - nearest < RIVAL)
    occluded = np.zeros(len(hips))
    for name, box in boxes.items():
        if name != player:
            for i in np.flatnonzero(depth[name] < depth[player]):
                occluded[i] = max(occluded[i], covered(boxes[player][i], box[i]))
    return belongs, occluded, own


def at_moments(times: np.ndarray, moments: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """How to bring values at `times` to `moments`: index before, index after, weight of the later one, and where that is allowed."""
    after = np.clip(np.searchsorted(times, moments, side="right"), 1, len(times) - 1)
    a, b = times[after - 1], times[after]
    weight = np.clip((moments - a) / (b - a), 0, 1)
    close = np.diff(times) < MAX_GAP
    backed = np.r_[False, close] | np.r_[close, False]       # a reading all by itself is often wrong, even upside down
    at_reading = (np.minimum(weight, 1 - weight) < 1e-6) & np.where(weight < 0.5, backed[after - 1], backed[after])
    allowed = ((b - a < MAX_GAP) | at_reading) & (moments >= times[0] - BEFORE) & (moments <= times[-1] + AFTER)
    return after - 1, after, weight, allowed


def of_somebody_else(points: np.ndarray, step: float = 0.25, short: int = 6) -> list[int]:
    """Frames whose reading belongs to somebody else: a few frames next to a gap whose height jumps by more than a body can fall in that time."""
    height = head_height(points)
    read = np.flatnonzero(~np.isnan(height))
    if len(read) < 2:
        return []
    apart = np.diff(read)
    jump = np.abs(np.diff(height[read])) > step * apart
    out: list[int] = []
    for run in np.split(np.arange(len(read)), np.flatnonzero(jump | (apart > 2)) + 1):
        jumps = (run[0] > 0 and jump[run[0] - 1]) or (run[-1] < len(read) - 1 and jump[run[-1]])
        if len(run) <= short and jumps:
            out += read[run].tolist()
    return out


def observe(scene: scene_file.Scene, player: str, body: dict, view: dict) -> tuple[dict, str]:
    """The content of obs.npz for one player and a line that says how well it went. body, view: content of body.npz and view.npz."""
    frame, rate = body["frame"], float(view["fps"])
    times = frame / rate
    camera = View(view["vW"], view["vC"], view["vK"]).at(frame)
    paths = {name: player_views.path_at(scene.path(name), scene.times, times) for name in scene.present()}
    belongs, covered_share, off = assign(camera, body["kp2d"][:, HIPS].mean(axis=1), paths, player)

    middle = body["kp3d"][:, HIPS].mean(axis=1, keepdims=True)
    relative = np.einsum("nki,nij->nkj", body["kp3d"] - middle, camera.W)
    pixels = (body["kp2d"] - camera.K[:, None, 2:]) / camera.K[:, None, :2]
    rays = np.einsum("nki,nij->nkj", np.concatenate([pixels, np.ones((*pixels.shape[:2], 1))], axis=2), camera.W)

    rel, k2, occluded = np.full((scene.frames, POINTS, 3), np.nan), np.full((scene.frames, POINTS, 2), np.nan), np.full(scene.frames, np.nan)
    good = np.flatnonzero(belongs)
    if len(good) > 1:
        before, after, weight, allowed = at_moments(times[good], scene.times)

        def blend(values: np.ndarray) -> np.ndarray:
            w = weight.reshape(-1, *[1] * (values.ndim - 1))
            return (values[good][before] * (1 - w) + values[good][after] * w)[allowed]

        local = np.einsum("nki,nji->nkj", blend(rays), view["sW"][allowed])      # the rays seen by the camera at the scene frame
        focal = view["sK"][allowed]
        rel[allowed], occluded[allowed] = blend(relative), blend(covered_share)
        k2[allowed] = (local[..., :2] / local[..., 2:] * focal[:, None, :2] + focal[:, None, 2:]) * SCALE
    foreign = of_somebody_else(rel)
    for values in (rel, k2, occluded):
        values[foreign] = np.nan
    read = ~np.isnan(occluded)
    result = {"syn": scene_pose(scene, player), "rel": rel, "k2": k2, "occluded": occluded, "height": np.where(read, PERSON, np.nan), "W": view["sW"],
              "C": view["sC"], "K": view["sK"] * SCALE, "track": scene.path(player), "view_scale": 1 / SCALE,
              "view_frame": np.round(scene.times * rate).astype(int)}
    line = (f"{player}: read {read.sum()} of {scene.frames}, other person {(~belongs).sum()} of {len(frame)}, hip off the path {np.median(off):.2f} heights, "
            f"covered over 30 % {int(np.nansum(occluded > 0.3))}, foreign {foreign}")
    return result, line


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    scene = scene_file.read_scene(config.scene)

    def work(player: str) -> None:
        folder = config.player_dir(player)
        with np.load(folder / "body.npz") as body, np.load(folder / "view.npz") as view:
            result, line = observe(scene, player, dict(body), dict(view))
        atomic_write.save_npz(folder / "obs.npz", **result)
        print(line, flush=True)
    return scene_file.for_each(args.players or [p for p in scene.present() if (config.player_dir(p) / "body.npz").exists()], work)


if __name__ == "__main__":
    sys.exit(main())
