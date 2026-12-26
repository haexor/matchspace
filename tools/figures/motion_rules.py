"""What is known about how people move, as plain rules for the motion solver (solve_motion.py). Only numpy and scipy, so everything here is tested without a GPU:
tests/test_figures_motion_rules.py.
"""
import numpy as np
from scipy.ndimage import binary_closing, binary_opening, gaussian_filter1d, grey_opening, uniform_filter1d

import body_pose as bp
from scene_util import segments

FPS = 25
# One picture reads legs that are nearly straight as too bent (measured on 69 legs seen by two cameras at once, alike for the body model and for a separate
# joint finder). Degrees: the bend that was read, and how much of it is too much.
READ_BEND, TOO_MUCH = (0, 10, 30, 52, 74, 110), (0, 4, 12, 15, 4, 0)
LEGS = ((bp.L_HIP, bp.L_KNEE, bp.L_ANKLE, (bp.L_HEEL, bp.L_BIG_TOE, bp.L_SMALL_TOE)), (bp.R_HIP, bp.R_KNEE, bp.R_ANKLE, (bp.R_HEEL, bp.R_BIG_TOE, bp.R_SMALL_TOE)))
UNSEEN = 13                # frames: a player who is not read for this long is out of sight
HEEL, TOE = 0, 1           # order of the soles: left heel, left toe, right heel, right toe
FLIGHT = 9                 # frames: no flight lasts longer
JOG = 4.0                  # m/s: up to this pace a runner is in the air only for AIR frames
AIR = 2


def straighten(points: np.ndarray) -> np.ndarray:
    """Takes the excess bend out of the knees. points (frames, 70, 3) relative to the hip centre; the foot moves out along the line from the hip."""
    points = points.copy()
    for hip, knee, ankle, foot in LEGS:
        thigh, shin = points[:, knee] - points[:, hip], points[:, ankle] - points[:, knee]
        upper, lower = np.linalg.norm(thigh, axis=1), np.linalg.norm(shin, axis=1)
        line = points[:, ankle] - points[:, hip]
        reach = np.linalg.norm(line, axis=1)
        along = line / reach[:, None]
        bend = np.degrees(np.arccos(np.clip((thigh * shin).sum(axis=1) / upper / lower, -1, 1)))
        better = np.radians(bend - np.interp(bend, READ_BEND, TOO_MUCH))
        longer = np.sqrt(upper ** 2 + lower ** 2 + 2 * upper * lower * np.cos(better))
        aside = thigh - (thigh * along).sum(axis=1)[:, None] * along
        aside /= np.maximum(np.linalg.norm(aside, axis=1), 1e-6)[:, None]
        share = (upper ** 2 + longer ** 2 - lower ** 2) / (2 * longer)
        points[:, knee] = points[:, hip] + along * share[:, None] + aside * np.sqrt(np.maximum(upper ** 2 - share ** 2, 0))[:, None]
        for point in (ankle, *foot):
            points[:, point] += along * (longer - reach)[:, None]
    return points


def out_of_sight(seen: np.ndarray) -> np.ndarray:
    """Frames of a stretch in which the player is not read for half a second or more. Beyond both ends of the scene nobody is seen either."""
    wide = np.pad(~seen, UNSEEN + 2, constant_values=True)
    return binary_opening(wide, np.ones(UNSEEN))[UNSEEN + 2:-UNSEEN - 2]


def fill_gaps(values: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Values (frames, ...) with the unknown frames blended between the known ones."""
    frames = np.arange(len(values))
    flat = values.reshape(len(values), -1)
    return np.stack([np.interp(frames, frames[known], column[known]) for column in flat.T], axis=1).reshape(values.shape)


def shorter_flights(standing: np.ndarray, pace: np.ndarray) -> np.ndarray:
    """A jogger is in the air only for a moment: between two steps they push off longer with the toe and land earlier with the heel. standing (frames, 4) soles on the
    grass, pace (frames,) m/s."""
    standing = standing.copy()
    for start, end in segments(~standing.any(axis=1), 1):
        if start == 0 or end == len(standing):
            continue
        length, allowed = end - start, AIR if pace[start:end].mean() < JOG else AIR + 2
        if not allowed < length <= 14:
            continue
        push = (length - allowed + 1) // 2
        land = length - allowed - push
        leaving, landing = (0 if standing[frame, :2].any() else 2 for frame in (start - 1, end))
        standing[start:start + push, leaving + TOE] = True
        if land:
            standing[end - land:end + 1, landing + HEEL] = True
    return standing


def standing_soles(soles: np.ndarray, place: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Which soles stand (frames, 4) by the phase of the step: low, and falling back against the body. soles (frames, 4, 3), place (frames, 2) of the hip. Also returns
    the pace (frames,) in m/s."""
    velocity = uniform_filter1d(np.gradient(place, axis=0), 9, axis=0) * FPS
    pace = np.linalg.norm(velocity, axis=1)
    ahead = velocity / np.maximum(pace, 1e-6)[:, None]
    sole_velocity = uniform_filter1d(np.gradient(soles[..., :2], axis=0), 3, axis=0) * FPS
    forward, speed = (sole_velocity * ahead[:, None]).sum(axis=-1), np.linalg.norm(sole_velocity, axis=-1)
    slow = np.where((pace > 0.9)[:, None], forward < 0.82 * pace[:, None], speed < np.maximum(0.45, 0.75 * pace)[:, None])
    feet = []
    for side in (slice(0, 2), slice(2, 4)):
        foot = slow[:, side].any(axis=1) & (soles[:, side, 2].min(axis=1) < 0.05)
        feet.append(binary_opening(binary_closing(np.pad(foot, 4, mode="edge"), np.ones(3)), np.ones(4))[4:-4])      # no flicker, no step of three frames
    standing = np.repeat(np.stack(feet, axis=1), 2, axis=1) & (soles[..., 2] < 0.045)
    return shorter_flights(standing, pace), pace


def surplus_height(lowest: np.ndarray) -> np.ndarray:
    """No flight lasts a third of a second: height of the lowest point of the body (frames,) that stays longer is an error. Returns how far to lower the body."""
    lasting = grey_opening(np.pad(lowest, FLIGHT, mode="edge"), FLIGHT)[FLIGHT:-FLIGHT]
    return np.minimum(gaussian_filter1d(np.maximum(lasting, 0), 2), np.maximum(lowest, 0))


def jumps(trunk: np.ndarray, limit: float = 0.15, longest: int = 3) -> list[tuple[int, int]]:
    """Stretches [(from, to)] (to exclusive) of up to `longest` frames in which the trunk jumps away and back. trunk (frames, points, 3) relative to the place
    of the hip on the ground. In this order each stretch can be replaced by the blend of its two neighbours."""
    trunk, found = trunk.copy(), []
    for length in range(1, longest + 1):
        for start in range(1, len(trunk) - length):
            before, after, inside = trunk[start - 1], trunk[start + length], np.arange(start, start + length)
            weight = between(length)[:, None, None]
            middle = before * (1 - weight) + after * weight
            same = np.linalg.norm(before - after, axis=-1).max() < 1.5 * limit
            if same and np.linalg.norm(trunk[inside] - middle, axis=-1).max(axis=1).min() > limit:
                trunk[inside] = middle
                found.append((start, start + length))
    return found


def between(length: int) -> np.ndarray:
    """Weight of the later neighbour for each of `length` frames between two."""
    return np.arange(1, length + 1) / (length + 1)
