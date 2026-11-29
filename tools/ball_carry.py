"""Ball in the hands: throw-in, goalkeeper catches, player carries the ball.

The ball path (tools/ball_motion.py) only knows rolling and flight. A ball held in both hands above the head (throw-in) lies on a viewing ray whose intersection with the
ground is far behind the player; the track then shows a ball that rolls along the ground or is missing. Here the opposite is checked: if the viewing ray passes through
a player's hands (distance at most HELD_TOL), the ball is in that player's hands. This only holds if the hands are higher than MIN_HAND_Z: a ball at the foot lies
on a ray that passes by the hands.

The position is the midpoint between both wrists (the ball lies between the hands), not the intersection with the ray: the pose of the hands is more accurate than the depth
of the ray. Gaps in the ray (ball not detected) within a run keep following the hands.
"""
import numpy as np

HELD_TOL = 0.45        # m: how close the viewing ray passes the hands (the model's wrist is off by up to ~0.3 m)
MIN_HAND_Z = 0.9       # m: hands at least this high (otherwise it is a ball at the foot)
MIN_FRAMES = 6         # frames (0.24 s) at least, otherwise chance
MAX_GAP = 8            # frames without ray or hit that do not end a run
EXTEND = 25            # frames (0.5 s): how far a run is extended into unknown ball frames before and after (pick-up, release)
WRONG_M = 2.0          # m: how far the ball track is from the hands: then it counts as wrong in extended frames (e.g. another ball beside it on the ground)
BALL_IN_HANDS_DZ = 0.05  # m: the ball lies slightly above the midpoint of the wrists


def ray_distance(origin: np.ndarray, direction: np.ndarray, point: np.ndarray) -> float:
    """Distance of a point from the viewing ray (forward only); inf if the point lies behind the origin."""
    v = np.asarray(point, float) - origin
    t = float(v @ direction)
    if t <= 0:
        return float("inf")
    return float(np.linalg.norm(v - t * direction))


def hand_distances(origin, direction, hands: np.ndarray) -> np.ndarray:
    """For one frame: per player the smallest distance of the viewing ray to a hand above MIN_HAND_Z (inf if there is none). hands: (P, 2, 3), NaN = not there."""
    out = np.full(len(hands), np.inf)
    for p in range(len(hands)):
        for w in range(2):
            h = hands[p, w]
            if not np.isnan(h).any() and h[2] >= MIN_HAND_Z:
                out[p] = min(out[p], ray_distance(origin, direction, h))
    return out


def runs(owner: np.ndarray, min_frames: int = MIN_FRAMES, max_gap: int = MAX_GAP) -> list:
    """Runs of the same owner (index >= 0; -1 = none, -2 = no ray): (from, to exclusive, player). Gaps of up to max_gap frames of the same person
    are bridged, runs with fewer than min_frames hits are discarded."""
    out, n = [], len(owner)
    f = 0
    while f < n:
        if owner[f] < 0:
            f += 1
            continue
        p, start, last, hits, g = owner[f], f, f, 0, f
        while g < n and g - last <= max_gap:
            if owner[g] == p:
                last, hits = g, hits + 1
            elif owner[g] >= 0:       # another player has the ball
                break
            g += 1
        if hits >= min_frames:
            out.append((start, last + 1, int(p)))
        f = last + 1
    return out


def extend(runs_: list, unknown: np.ndarray, reach: int = EXTEND) -> list:
    """Extend runs into unknown ball frames before and after (the ball is neither seen nor known there, but still in the hand)."""
    out = []
    for a, b, p in runs_:
        lo = a
        while lo > 0 and unknown[lo - 1] and a - lo < reach:
            lo -= 1
        hi = b
        while hi < len(unknown) and unknown[hi] and hi - b < reach:
            hi += 1
        out.append((lo, hi, p))
    return out


def ray_point(origin: np.ndarray, direction: np.ndarray, point: np.ndarray) -> np.ndarray:
    """Point on the viewing ray that is closest to `point`."""
    return origin + float((np.asarray(point, float) - origin) @ direction) * direction


def ball_in_hands(hands: np.ndarray) -> np.ndarray:
    """Position of the ball per frame: midpoint of the wrists, slightly above. hands: (T, 2, 3); NaN where a hand is missing."""
    mid = hands.mean(axis=1)
    mid[:, 2] += BALL_IN_HANDS_DZ
    return mid


def claim(runs_: list, cores: list, T: int) -> list:
    """Gives every frame to at most one holder. runs_ are the extended runs (from, to exclusive, player), cores the runs before extension; the same
    index belongs together. A frame inside a core belongs to its player (cores never overlap); any other frame claimed by several extended runs goes to
    the one whose core is nearest in time, a tie to the earlier core. Returns: runs (from, to exclusive, player), sorted, disjoint."""
    holder = np.full(T, -1)
    best = np.full(T, np.inf)
    for (lo, hi, p), (a, b, _) in zip(runs_, cores):
        for f in range(lo, hi):
            d = 0 if a <= f < b else (a - f if f < a else f - (b - 1))
            if d < best[f]:                       # cores come in time order: on a tie the earlier core keeps the frame
                holder[f], best[f] = p, d
    out, f = [], 0
    while f < T:
        if holder[f] < 0:
            f += 1
            continue
        g = f
        while g < T and holder[g] == holder[f]:
            g += 1
        out.append((f, g, int(holder[f])))
        f = g
    return out


def carry(origins, directions, observed: np.ndarray, hands: np.ndarray, unknown: np.ndarray, track_xy: np.ndarray | None = None) -> tuple:
    """All runs in which a player holds the ball. origins/directions (T, 3) viewing ray per output frame (NaN without a find), observed (T,) ball detected,
    hands (P, T, 2, 3) wrists, unknown (T,) ball not known in the path, track_xy (T, 2) position of the ball track (where it
    deviates from the hands by more than WRONG_M, it is extended as well: the track then shows another ball on the ground).
    Runs are searched for each player separately (another player whose hand happens to be close to the ray as well does not end it). At most one player holds
    the ball in a frame: where candidate runs overlap, the one with more hits keeps the frames (a tie: the nearer hand on average, then the lower index) and the other
    keeps what is left of it if that still has MIN_FRAMES hits; the extensions of two runs into unknown frames are shared by distance (claim).
    Returns: (runs [(from, to, player)] sorted and disjoint, xyz (T, 3) with the position in the runs, otherwise NaN)."""
    T, P = len(observed), len(hands)
    near = np.full((P, T), np.inf)
    for f in range(T):
        if observed[f] and not np.isnan(origins[f]).any():
            near[:, f] = hand_distances(origins[f], directions[f], hands[:, f])
    cand = []
    for p in range(P):
        owner = np.where(near[p] <= HELD_TOL, p, -2)
        for a, b, _ in runs(owner):
            held = near[p, a:b] <= HELD_TOL
            cand.append((a, b, p, int(held.sum()), float(near[p, a:b][held].mean())))
    taken, chosen = np.zeros(T, bool), []
    for a, b, p, hits, mean_dist in sorted(cand, key=lambda c: (-c[3], c[4], c[2])):
        f = a
        while f < b:                                       # what the winners left of this run, piece by piece
            if taken[f]:
                f += 1
                continue
            g = f
            while g < b and not taken[g]:
                g += 1
            mine = np.flatnonzero(near[p, f:g] <= HELD_TOL) + f
            if len(mine) >= MIN_FRAMES:
                chosen.append((int(mine[0]), int(mine[-1]) + 1, p))
                taken[mine[0]:mine[-1] + 1] = True
            f = g
    chosen.sort()
    extended = []
    for a, b, p in chosen:
        mine = ball_in_hands(hands[p])
        far = ~unknown & (np.linalg.norm(track_xy - mine[:, :2], axis=1) > WRONG_M) if track_xy is not None else np.zeros(T, bool)
        extended += extend([(a, b, p)], unknown | np.nan_to_num(far, nan=False))
    found = claim(extended, chosen, T)
    xyz = np.full((T, 3), np.nan)
    for a, b, p in found:
        mid = ball_in_hands(hands[p])
        shift = np.full((T, 3), np.nan)           # where the ball is in the frame, the ray is more accurate than the hand (the model's wrist is often off)
        for f in range(a, b):
            if near[p, f] <= HELD_TOL and not np.isnan(mid[f]).any():
                shift[f] = ray_point(origins[f], directions[f], mid[f]) - mid[f]
        seen = np.flatnonzero(~np.isnan(shift[a:b, 0])) + a
        for k in range(3):
            off = np.interp(np.arange(a, b), seen, shift[seen, k]) if len(seen) else np.zeros(b - a)
            xyz[a:b, k] = mid[a:b, k] + off
    return found, xyz
