"""Ball track at the output rate: reads `.ball3d.npz` (tools/ball_motion.py) and closes the gaps that remain (used by tools/scene_positions.py).

`output_track` puts the fitted track onto the frames of the output. `bridge` then closes the gaps in the ground track without shooting the ball around: straight
rolls and short arcs between known positions, a computed flight through a long gap (`air_bridge`, ends at a player the parabola hits), and detections that form a possible path
from the last known place (`rescue_raw`). Pure array logic on position and height, no camera.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import ball_physics  # noqa: E402
from ball_motion import FLIGHT, RAW_MAX_S, RAW_MAX_SPEED  # noqa: E402


@dataclass
class OutputTrack:
    xy: np.ndarray         # (total, 2) position; NaN where the path says nothing
    z: np.ndarray          # (total,) height of the underside of the ball above the grass in metres (0 on the ground)
    inferred: np.ndarray   # (total,) inferred instead of seen
    flight: np.ndarray     # (total,) flight
    contacts: np.ndarray   # output frames of the contacts


def nearest_frames(total: int, ratio: float, n: int) -> np.ndarray:
    """Index of the nearest of n source frames for each of `total` output frames; a tie goes to the later frame. One rule for positions, flags and raw detections, so they never come from different frames."""
    src = np.arange(total) * ratio
    a = np.minimum(src.astype(int), n - 1)
    return np.minimum(np.where(src - a < 0.5, a, a + 1), n - 1)


def sample(values: np.ndarray, total: int, ratio: float) -> np.ndarray:
    """Values (n, ...) onto total frames at the rate of the output: averaged where both neighbours are valid, otherwise the nearest; NaN where the nearest source frame is empty."""
    src = np.arange(total) * ratio
    a = np.minimum(src.astype(int), len(values) - 1)
    b = np.minimum(a + 1, len(values) - 1)
    shape = (-1,) + (1,) * (values.ndim - 1)
    w = (src - a).reshape(shape)
    ok = ~np.isnan(values).reshape(len(values), -1).any(axis=1)
    va, vb = ok[a].reshape(shape), ok[b].reshape(shape)
    near = nearest_frames(total, ratio, len(values))   # if the nearest source frame is empty, the output frame stays empty: do not invent a position
    return np.where(ok[near].reshape(shape), np.where(va & vb, values[a] + (values[b] - values[a]) * w, values[near]), np.nan)


def output_track(path, total: int, ratio: float) -> OutputTrack:
    """Reads `.ball3d.npz` (tools/ball_motion.py) at the rate of the output."""
    z = np.load(path)
    xyz = sample(z["xyz"], total, ratio)
    near = nearest_frames(total, ratio, len(z["kind"]))
    contacts = np.unique(np.round(z["contacts"][:, 0] / ratio).astype(int)) if len(z["contacts"]) else np.zeros(0, int)
    return OutputTrack(xyz[:, :2], np.maximum(np.nan_to_num(xyz[:, 2], nan=ball_physics.RADIUS) - ball_physics.RADIUS, 0.0), z["inferred"][near].astype(bool),
                       z["kind"][near] == FLIGHT, contacts[(contacts >= 0) & (contacts < total)])


GAP_MAX_SPEED = 22.0       # m/s: the ball cannot have crossed an unseen gap faster than this (pass by an U15 player)
GAP_MAX_S = 0.8            # s: gaps this long are bridged, longer ones are not: where the ball was not visible for longer, one does not know where it went (a high clearance over the pitch, a rebound), and a straight path would be invented
HOLD_S = 1.0               # s: at the start and end of the scene the ball holds the next known position for this long, after that it is unknown
ARC_MAX_S = 1.2            # s: up to this duration a fast gap between ground positions is bridged as a flight with an arc (apex g·T²/8)
ARC_MIN_SPEED = 7.0        # m/s: slower than this the ball rolls
AIR_MAX_S = 3.5            # s: a flight may be computed through a gap for this long (apex 15 m: upper limit for a kick in youth football)
AIR_MIN_Z = 0.25           # m: height from which a frame counts as flight
AIR_FIT_FRAMES = 8         # frames before and after the gap from which the parabola is taken
AIR_MIN_FIT = 4            # this many flight frames a side needs at least
AIR_RMS = 0.30            # m: residual error up to which a parabola explains both sides of a gap
AIR_LAND_ERR = 2.5         # m: how far the computation may deviate from the seen place at the other end of the gap
AIR_ROLL_SPEED = 5.0       # m/s: rolling after landing up to the next position (allowance on top of the permitted deviation)
CONTACT_XY = 0.8           # m: the ball must come this close (measured on the ground) to a player for the flight to be able to end there (ball ±0.5 m in depth, player ±0.3 m)
CONTACT_Z = 2.4            # m: up to this height above the ground a player can hit the ball with head, chest or foot (head 1.75 m plus jump); above it the ball flies over them


def _air_side(xy: np.ndarray, z: np.ndarray, start: int, step: int) -> list:
    """Frames in flight (height ≥ AIR_MIN_Z) without a break from `start` in direction `step`, at most AIR_FIT_FRAMES; ordered by time."""
    out, f = [], start
    while 0 <= f < len(xy) and len(out) < AIR_FIT_FRAMES and not np.isnan(xy[f, 0]) and z[f] >= AIR_MIN_Z:
        out.append(f)
        f += step
    return sorted(out)


def _air_fit(frames: list, xy: np.ndarray, z: np.ndarray, fps: float) -> tuple:
    """Projectile parabola (fixed gravity) through the positions: p0 (3,) at the time of the first frame, v (3,), residual error. Height = centre of the ball."""
    t = (np.array(frames) - frames[0]) / fps
    pts = np.column_stack([xy[frames], z[frames] + ball_physics.RADIUS])
    y = pts + 0.5 * ball_physics.G * (t ** 2)[:, None] * np.array([0.0, 0.0, 1.0])
    A = np.column_stack([np.ones_like(t), t])
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return coef[0], coef[1], float(np.sqrt(((y - A @ coef) ** 2).sum(axis=1).mean()))


def _air_at(p0, v, t) -> np.ndarray:
    return p0 + v * t - 0.5 * ball_physics.G * t * t * np.array([0.0, 0.0, 1.0])


def _first_contact(frames, p0, v, f0, fps, players, origin: int):
    """First frame in `frames` (in the running direction of the flight) in which the ball, following the parabola (p0, v at frame f0), comes close enough to a player
    (CONTACT_XY on the ground, height up to CONTACT_Z), otherwise None. Whoever was already that close at the seen frame `origin` (the kicker) only counts once the ball has moved
    away from them and comes back. After landing (height below the ground) the parabola ends."""
    R = ball_physics.RADIUS
    d0 = np.linalg.norm(players[origin] - xy_of(p0, v, f0, origin, fps), axis=1)
    armed = np.where(np.isnan(d0), False, d0 >= CONTACT_XY)
    for f in frames:
        pt = _air_at(p0, v, (f - f0) / fps)
        h = pt[2] - R
        if h < -0.05:
            return None
        d = np.linalg.norm(players[f] - pt[:2], axis=1)
        inside = np.where(np.isnan(d), False, d < CONTACT_XY)
        if (armed & inside).any() and h <= CONTACT_Z:
            return f
        armed |= np.where(np.isnan(d), False, d >= CONTACT_XY)
    return None


def xy_of(p0, v, f0, f, fps) -> np.ndarray:
    return _air_at(p0, v, (f - f0) / fps)[:2]


def _close_rest(xy: np.ndarray, z: np.ndarray, a: int, b: int, fps: float) -> None:
    """Rest of a gap [a, b) between the known positions a-1 and b: connect in a straight line if the speed is credible (the ball after a header), otherwise unknown."""
    if b <= a:
        return
    T = (b - (a - 1)) / fps
    v = float(np.linalg.norm(xy[b] - xy[a - 1])) / T
    if T > GAP_MAX_S or v > GAP_MAX_SPEED:
        xy[a:b], z[a:b] = np.nan, np.nan
        return
    s = (np.arange(a, b) - (a - 1)) / (b - (a - 1))
    xy[a:b] = xy[a - 1] + (xy[b] - xy[a - 1]) * s[:, None]
    z[a:b] = z[a - 1] + (z[b] - z[a - 1]) * s


def _air_contacts(xy, z, A, B, fps, players, before, after) -> bool:
    """If the parabola does not match the other end of the gap, the flight changed on the way: a player hit the ball (a high ball is controlled with the
    head and played on elsewhere). The gap is then filled by the flight up to the first player the parabola hits (from the start, from the
    seen part before) and, backwards, from the end up to the last player before; what lies in between is connected in a straight line or stays unknown.
    If the parabola hits no player, there is no evidence for its end: False."""
    if players is None:
        return False
    R = ball_physics.RADIUS
    forward = backward = None
    if len(before) >= AIR_MIN_FIT:
        p0, v, rms = _air_fit(before, xy, z, fps)
        c = _first_contact(range(A + 1, B), p0, v, before[0], fps, players, A) if rms <= AIR_RMS else None
        forward = (c, p0, v, before[0]) if c is not None else None
    if len(after) >= AIR_MIN_FIT:
        p0, v, rms = _air_fit(after, xy, z, fps)
        c = _first_contact(range(B - 1, A, -1), p0, v, after[0], fps, players, B) if rms <= AIR_RMS else None
        backward = (c, p0, v, after[0]) if c is not None else None
    if forward is None and backward is None:
        return False
    if forward is not None and backward is not None and forward[0] >= backward[0]:
        return False
    first_open, last_open = A + 1, B           # [first_open, last_open): what is still open
    if forward is not None:
        c, p0, v, f0 = forward
        n = np.arange(A + 1, c + 1)
        pts = _air_at(p0, v, ((n - f0) / fps)[:, None])
        xy[n], z[n] = pts[:, :2], np.maximum(pts[:, 2] - R, 0.0)
        first_open = c + 1
    if backward is not None:
        c, p0, v, f0 = backward
        n = np.arange(c, B)
        pts = _air_at(p0, v, ((n - f0) / fps)[:, None])
        xy[n], z[n] = pts[:, :2], np.maximum(pts[:, 2] - R, 0.0)
        last_open = c
    _close_rest(xy, z, first_open, last_open, fps)
    return True


def air_bridge(xy: np.ndarray, z: np.ndarray, A: int, B: int, fps: float, players=None) -> bool:
    """Compute a flight through the gap (A, B) if the seen part before and/or after determines it, and fill the gap with it (returns True).
    Both sides in flight: one parabola must explain both (residual error AIR_RMS). Only one side in flight (a shot whose start was seen, or whose landing was):
    the parabola must arrive on the ground where the other side lies, or come from there (AIR_LAND_ERR). Otherwise the gap stays empty: without evidence
    there is no path. With `players` (T, P, 2): if the parabola does not fit, the flight holds up to a player it hits (_air_contacts)."""
    T = (B - A) / fps
    if T > AIR_MAX_S:
        return False
    before, after = _air_side(xy, z, A, -1), _air_side(xy, z, B, +1)
    R = ball_physics.RADIUS
    g = ball_physics.G
    n = np.arange(A + 1, B)
    if len(before) >= AIR_MIN_FIT and len(after) >= AIR_MIN_FIT:
        frames = before + after
        p0, v, rms = _air_fit(frames, xy, z, fps)
        if rms > AIR_RMS:
            return _air_contacts(xy, z, A, B, fps, players, before, after)
        # A downward-opening parabola has its minimum at an interval edge.
        # If both edge positions are above the ground, it stays physically
        # possible in the whole gap; otherwise the trajectory would be below the grass.
        edge_t = np.array([A, B]) / fps - frames[0] / fps
        if np.min(_air_at(p0, v, edge_t[:, None])[:, 2]) < R:
            return _air_contacts(xy, z, A, B, fps, players, before, after)
        pts = _air_at(p0, v, ((n - frames[0]) / fps)[:, None])
        xy[A + 1:B], z[A + 1:B] = pts[:, :2], np.maximum(pts[:, 2] - R, 0.0)
        return True
    if len(before) >= AIR_MIN_FIT or len(after) >= AIR_MIN_FIT:
        forward = len(before) >= AIR_MIN_FIT
        frames = before if forward else after
        p0, v, rms = _air_fit(frames, xy, z, fps)
        if rms > AIR_RMS:
            return False
        # Time (from frames[0]) at which the centre is at ground height again: z0 + vz t - g t²/2 = R
        disc = v[2] ** 2 + 2 * g * (p0[2] - R)
        if disc < 0:
            return False
        roots = ((v[2] - np.sqrt(disc)) / g, (v[2] + np.sqrt(disc)) / g)      # earlier, later
        other = B if forward else A
        t_other = (other - frames[0]) / fps
        if forward:
            t_ground = roots[1]
            if not ((A - frames[0]) / fps < t_ground <= t_other):
                return False
            rest = t_other - t_ground
            ground_xy = p0[:2] + v[:2] * t_ground
            if z[other] >= AIR_MIN_Z or np.isnan(xy[other, 0]):
                ok = np.linalg.norm(_air_at(p0, v, t_other)[:2] - xy[other]) <= AIR_LAND_ERR and abs(_air_at(p0, v, t_other)[2] - R - z[other]) <= 0.8
                rest = 0.0
            else:
                ok = np.linalg.norm(ground_xy - xy[other]) <= AIR_LAND_ERR + AIR_ROLL_SPEED * rest
        else:
            t_ground = roots[0]
            if not (t_other <= t_ground < (B - frames[0]) / fps):
                return False
            rest = t_ground - t_other
            ground_xy = p0[:2] + v[:2] * t_ground
            if z[other] >= AIR_MIN_Z or np.isnan(xy[other, 0]):
                ok = np.linalg.norm(_air_at(p0, v, t_other)[:2] - xy[other]) <= AIR_LAND_ERR and abs(_air_at(p0, v, t_other)[2] - R - z[other]) <= 0.8
                rest = 0.0
            else:
                ok = np.linalg.norm(ground_xy - xy[other]) <= AIR_LAND_ERR + AIR_ROLL_SPEED * rest
        if not ok:
            return _air_contacts(xy, z, A, B, fps, players, before if forward else [], [] if forward else after)
        t = (n - frames[0]) / fps
        pts = _air_at(p0, v, t[:, None])
        out_xy, out_z = pts[:, :2], np.maximum(pts[:, 2] - R, 0.0)
        rolled = (t > t_ground) if forward else (t < t_ground)    # after landing (or before the kick) along the ground up to the other side
        if rolled.any():
            if rest > GAP_MAX_S:     # unseen for too long between landing and the next position: the flight counts, the rolling after it does not
                out_xy[rolled], out_z[rolled] = np.nan, np.nan
            else:
                span = max(abs(t_other - t_ground), 1e-9)
                w = (np.abs(t - t_ground) / span)[rolled]
                out_xy[rolled] = ground_xy + (xy[other] - ground_xy) * w[:, None]
                out_z[rolled] = 0.0
        xy[A + 1:B], z[A + 1:B] = out_xy, out_z
        return True
    return False


RAW_HOLD_XY = 1.5          # m: a player must be this close to the last detected ball (the player position here is still the rough path, not the one refined from the joints)
RAW_HOLD_REACH = 25        # frames (1 s): how far a player's next known position counts if his path has a gap there
RAW_HOLD_GAP = 5           # frames (0.2 s): longer open after a ball at a player stays unknown
RAW_CHAIN_MIN = 3          # this many matching detections a ground position needs after an open gap


def _player_near(players: np.ndarray, f: int, point: np.ndarray, reach: int = RAW_HOLD_REACH) -> float:
    """Smallest distance of a player to `point` at frame f; where a player's path has a gap there, his next known position within `reach` frames counts."""
    best = np.inf
    for p in range(players.shape[1]):
        col = players[max(0, f - reach):f + reach + 1, p]
        ok = np.flatnonzero(~np.isnan(col[:, 0]))
        if len(ok):
            k = ok[np.argmin(np.abs(ok - (f - max(0, f - reach))))]
            best = min(best, float(np.linalg.norm(col[k] - point)))
    return best


def rescue_raw(xy: np.ndarray, z: np.ndarray, raw: np.ndarray, fps: float, players=None) -> int:
    """Take detections in gaps that the rules left open as a ground position if they form a possible path from the last known place:
    after a computed flight the ball often lies clearly visible on the ground again, but the raw track did not know the landing place (the flight is only created
    here) and therefore did not connect the detections. A chain of at least RAW_CHAIN_MIN detections that, starting from the known place (on the ground),
    are each at most RAW_MAX_SPEED fast and RAW_MAX_S apart; single outliers drop out. The pieces in between and after are closed
    by the usual gap rules, except behind the last detection if a player stands at the ball there (RAW_HOLD_GAP): whoever picks up or carries the ball takes
    it out of the frame; a straight stretch to the next seen position would be invented, the ball stays unknown.
    raw (T, 2): ground position per output frame, NaN where nothing is detected. Returns: number of frames taken."""
    n = len(xy)
    taken = 0
    f = 1
    while f < n:
        if not np.isnan(xy[f, 0]) or np.isnan(xy[f - 1, 0]) or z[f - 1] > 0.5:     # only on the ground, directly behind a known position
            f += 1
            continue
        b = f
        while b < n and np.isnan(xy[b, 0]):
            b += 1
        last, chain = f - 1, []
        for g in range(f, b):
            if np.isnan(raw[g, 0]):
                continue
            dt = (g - last) / fps
            if dt <= RAW_MAX_S and np.linalg.norm(raw[g] - xy[last]) / dt <= RAW_MAX_SPEED:
                chain.append(g)
                last = g
                xy[g], z[g] = raw[g], 0.0      # provisional: the next one checks against this position
        if len(chain) < RAW_CHAIN_MIN:
            for g in chain:
                xy[g], z[g] = np.nan, np.nan
            f = b + 1
            continue
        taken += len(chain)
        for g0, g1 in zip([f - 1] + chain, chain + [b]):          # close the pieces between the positions (at the end of the track: nothing)
            if g1 >= n:
                continue
            if g1 == b and g0 == chain[-1] and players is not None and g1 - g0 > RAW_HOLD_GAP and \
                    _player_near(players, g0, xy[g0]) < RAW_HOLD_XY:
                continue                                          # the ball ended at a player and was not visible afterwards
            _close_rest(xy, z, g0 + 1, g1, fps)
        f = b + 1
    return taken


def bridge(xy: np.ndarray, z: np.ndarray, fps: float, players=None, raw=None) -> tuple:
    """Close gaps in the ball track (NaN) at the rate of the output, without shooting the ball around. Between two known positions
    the ball covers a straight stretch as long as the speed is credible (at most GAP_MAX_SPEED and GAP_MAX_S); a fast short path
    between ground positions is a flight with an arc. If the speed is impossible, the ball could not be followed: the gap stays empty (the ball is
    then unknown, not at an invented place). Start and end hold the next position only briefly (HOLD_S).
    players (T, P, 2): positions of the players at the same rate; with them a computed flight ends where it hits a player (header, control).
    raw (T, 2): ground position per detected frame; detections that, by the rules, form a possible path from the known place fill open gaps (rescue_raw).
    Returns: position (n, 2) and height (n,) above the ground, NaN in open gaps."""
    xy, z = xy.copy(), z.copy()
    known = ~np.isnan(xy[:, 0])
    n = len(xy)
    idx = np.flatnonzero(known)
    if not len(idx):
        return xy, z
    hold = int(HOLD_S * fps)
    runs, start = [], None
    for f in range(n + 1):
        gap = f < n and not known[f]
        if gap and start is None:
            start = f
        if not gap and start is not None:
            runs.append((start, f))
            start = None
    for a, b in runs:
        if a == 0 or b == n:                        # start or end: hold the next position only briefly, otherwise unknown
            src = b if a == 0 else a - 1
            held = slice(max(a, b - hold), b) if a == 0 else slice(a, min(b, a + hold))
            xy[a:b], z[a:b] = np.nan, np.nan
            xy[held], z[held] = xy[src], z[src]
            continue
        A, B = a - 1, b
        T = (B - A) / fps
        v = float(np.linalg.norm(xy[B] - xy[A])) / T
        if T > GAP_MAX_S and air_bridge(xy, z, A, B, fps, players):    # long gap: only a computed flight that the seen part determines
            continue
        if v > GAP_MAX_SPEED or T > GAP_MAX_S:
            xy[a:b], z[a:b] = np.nan, np.nan
            continue
        s = (np.arange(a, b) - A) / (B - A)
        xy[a:b] = xy[A] + (xy[B] - xy[A]) * s[:, None]
        z[a:b] = z[A] + (z[B] - z[A]) * s
        if T <= ARC_MAX_S and v >= ARC_MIN_SPEED and max(z[A], z[B]) < 0.3:
            z[a:b] += 4 * (ball_physics.G * T * T / 8) * s * (1 - s)
    if raw is not None:
        rescue_raw(xy, z, raw, fps, players)
    return xy, z

