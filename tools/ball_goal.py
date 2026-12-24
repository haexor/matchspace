"""A shot into the goal: one camera gives only the ray to the ball, the net gives the missing distance (used by tools/ball_motion.py).

A ball that hits the net hangs in it and drops down along it. While its ray runs through the net below the bar and between the posts, the ball is
where the ray meets the back net; the way there from the last known place on the grass is a projectile path. Without this the ball was laid on the
grass metres behind the goal and came back on its own.
"""
import numpy as np

import ball_physics
from pitch_model import GOAL_H, GOAL_W

NET_DEPTH = 1.8        # m behind the goal line: where the back net stops the ball
SLACK = 0.3            # m around the frame of the goal: the net gives way, the calibration is not exact
MIN_FINDS = 8          # finds in the net for a goal
PAUSE_S = 0.5          # s: longest pause between two finds of the same goal
FLIGHT_S = 1.0         # s: a shot into the goal takes at most this long
MAX_MISS = 0.6         # m: mean distance of the flight from the rays; more means it was not this shot


def net_points(origin, direction, half_length: float, side: int) -> tuple:
    """Per frame the point where the ray meets the back net, and whether it lies inside the goal with the ray meeting the grass only behind the goal line."""
    with np.errstate(invalid="ignore", divide="ignore"):
        point = origin + direction * ((side * (half_length + NET_DEPTH) - origin[:, 0]) / direction[:, 0])[:, None]
        grass = origin[:, 0] + direction[:, 0] * (ball_physics.RADIUS - origin[:, 2]) / direction[:, 2]
        up = direction[:, 2] >= 0
        inside = ((np.abs(point[:, 1]) <= GOAL_W / 2 + SLACK) & (point[:, 2] >= ball_physics.RADIUS) & (point[:, 2] <= GOAL_H + SLACK)
                  & (up | (side * grass > half_length)))
    return point, inside & ~np.isnan(point[:, 0])


def flight_to(start, end, seconds: float, t) -> np.ndarray:
    """Projectile path from start to end in the given time, at the times t after the start."""
    g = np.array([0.0, 0.0, -ball_physics.G])
    v = (end - start) / seconds - 0.5 * g * seconds
    t = np.asarray(t, float)[:, None]
    return start + v * t + 0.5 * g * t * t


def _runs(frames: np.ndarray, pause: int) -> list:
    return [r for r in np.split(frames, np.flatnonzero(np.diff(frames) > pause) + 1) if len(r) >= MIN_FINDS]


def place(xyz, kind, inferred, origin, direction, found, starts, half_length: float, fps: float, ground: int, flight: int) -> list:
    """Writes every shot into a goal into xyz/kind/inferred. starts: frames of contacts from which a shot may come.
    Returns: list of (frame of the shot, frame at the net, last frame in the net)."""
    goals = []
    for side in (-1, 1):
        point, inside = net_points(origin, direction, half_length, side)
        for run in _runs(np.flatnonzero(inside & found), int(PAUSE_S * fps)):
            best = None
            for s in [c for c in starts if 0 < run[0] - c <= FLIGHT_S * fps and found[c]]:
                begin = origin[s] + direction[s] * (ball_physics.RADIUS - origin[s, 2]) / direction[s, 2]
                if abs(begin[0]) > half_length:
                    continue
                for hit in run[(run - s <= FLIGHT_S * fps) & (run - s >= 3)]:
                    seen = np.flatnonzero(found[s:hit + 1]) + s
                    path = flight_to(begin, point[hit], (hit - s) / fps, (seen - s) / fps)
                    if path[:, 2].min() < ball_physics.RADIUS - ball_physics.BOUNCE_TOL or np.linalg.norm(point[hit] - begin) * fps / (hit - s) > ball_physics.MAX_SPEED:
                        continue
                    miss = float(np.linalg.norm(np.cross(path - origin[seen], direction[seen]), axis=1).mean())
                    if miss <= MAX_MISS and (best is None or (miss, -hit) < best[0]):
                        best = ((miss, -hit), s, int(hit), begin)
            if best is None:
                continue
            _, s, hit, begin = best
            last = int(run[-1])
            frames = np.arange(s, hit + 1)
            xyz[frames] = flight_to(begin, point[hit], (hit - s) / fps, (frames - s) / fps)
            down = np.arange(hit, last + 1)
            seen = run[run >= hit]
            xyz[down] = np.column_stack([np.interp(down, seen, point[seen, a]) for a in range(3)])
            kind[s + 1:last + 1], kind[s] = flight, ground
            inferred[s:last + 1] = ~found[s:last + 1]
            goals.append((int(s), hit, last, round(best[0][0], 2)))
    return goals
