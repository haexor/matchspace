#!/usr/bin/env python3
"""Ball track with height: connects the physics (tools/ball_physics.py) to camera and contacts (tools/ball_events.py).

Between two contacts, one piece of track each is fitted to the viewing rays through the ball pixels: flight with height or rolling on the ground.
Gaps within a piece (ball not visible) are filled by the fitted path and marked as inferred; before and after
a piece the path extends to the contact. Where there is too little track for a fit or neither rolling nor flight is plausible, the position stays empty (identifier "unknown"):
the ground position would be heavily distorted for a ball in the air.

Usage:  .venv/bin/python tools/ball_motion.py KAMERA.json DETEKTIONEN.json   (reads DETEKTIONEN.json.ball.npz, writes .ball3d.npz)
"""
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import ball_events  # noqa: E402
import ball_physics  # noqa: E402
import veo_camera  # noqa: E402

LENSES = ("left", "right")
GROUND, FLIGHT = 1, 2      # kind per frame; 0 = unknown
EXTEND = 6                 # frames by which a fitted path is continued beyond the last observation (backswing up to the contact)
JUMP_M = 1.5              # m: largest gap between two pieces at the contact
MARGIN = 1                 # frames around a contact that do not go into the fit (the foot hides the ball)
REACH_TOL = 0.10           # m: an observation may be this close to the viewing ray for the flight to still cover it (release, landing)
MERGE_RMS = 0.02           # m: if a single flight explains the track on both sides of a "contact" this accurately, it was not one


@dataclass
class Motion:
    xyz: np.ndarray        # (n, 3) position in metres, height = centre of the ball above the grass
    kind: np.ndarray       # (n,) 0 unknown, 1 ground, 2 flight
    inferred: np.ndarray   # (n,) True where the ball was not seen and was inferred from the path
    z_sigma: np.ndarray    # (n,) uncertainty of the height in m (0 on the ground)
    segments: list
    contacts: list = field(default_factory=list)   # contacts that remained


def observations(cam, pix: np.ndarray) -> tuple:
    """Per frame with a find: origin, direction and range of the viewing ray (NaN without a find)."""
    n = len(pix)
    origin, direction, rng = np.full((n, 3), np.nan), np.full((n, 3), np.nan), np.full(n, np.nan)
    for li in (0, 1):
        idx = np.flatnonzero(pix[:, 0] == li)
        if not len(idx):
            continue
        d = veo_camera.rays(cam, LENSES[li], pix[idx, 1:3])
        _, dist = veo_camera.to_ground(cam, LENSES[li], pix[idx, 1:3], ball_physics.RADIUS)
        origin[idx], direction[idx], rng[idx] = cam["lenses"][LENSES[li]]["centre"], d, dist
    return origin, direction, rng


def angular_track(cam, pix: np.ndarray) -> np.ndarray:
    """Ball track in angles around the camera, converted to metres by multiplying with the range (assumed on the ground): (n, 2), NaN without a find.
    Unlike the ground position, a flight stays smooth in it (the distortion from the height changes only slowly), and
    the seam of the two lens images makes no jump. Contacts are searched for in it."""
    _, direction, rng = observations(cam, pix)
    az = np.arctan2(direction[:, 0], direction[:, 1])
    el = np.arcsin(np.clip(direction[:, 2], -1, 1))
    return np.column_stack([az * rng, el * rng])


def drop_discontinuous(pieces: list, fps: float, jump: float = JUMP_M) -> int:
    """Adjacent pieces (a contact in between) must match at the transition: the ball is in one place at the contact. If
    they do not match by more than `jump` metres, the more uncertain piece is dropped (rolling before flight, otherwise the larger residual error).
    Returns: number of removed pieces."""
    removed = 0
    i = 0
    while i < len(pieces) - 1:
        a, b = pieces[i], pieces[i + 1]
        if b["frames"][0] - a["frames"][-1] <= 2 * MARGIN + 2:
            gap = np.linalg.norm(a["seg"].fit.at(a["frames"][-1] / fps) - b["seg"].fit.at(b["frames"][0] / fps))
            if gap > jump:
                if a["seg"].kind == b["seg"].kind:
                    worse = a if a["seg"].rms >= b["seg"].rms else b
                else:
                    worse = a if a["seg"].kind == "ground" else b   # a flight explains itself, rolling on the ground yields
                pieces.remove(worse)
                removed += 1
                i = max(0, i - 1)
                continue
        i += 1
    return removed


def prune_flight_contacts(origin, direction, rng, found: np.ndarray, contacts: list, fps: float) -> list:
    """Removes contacts that are not contacts: the search for contacts (tools/ball_events.py) works on the track in the frame, and a
    flight changes its apparent velocity there (height, distance) without anyone touching it. A real contact
    bends the path: a single projectile parabola over the track before and after then does not fit. If it does fit to within MERGE_RMS
    (and is plausible as a flight), the ball flies through and the contact is dropped. One after the other, the sure ones last."""
    n = len(found)
    kept = sorted(contacts, key=lambda c: c.frame)
    for c in sorted(contacts, key=lambda c: c.confidence):
        i = kept.index(c)
        a = kept[i - 1].frame if i else -1
        b = kept[i + 1].frame if i + 1 < len(kept) else n
        idx = np.flatnonzero(found[a + 1:b]) + a + 1
        if len(idx) < ball_physics.MIN_OBS:
            continue
        kind, fit = ball_physics.choose(origin[idx], direction[idx], idx / fps, rng[idx])
        if kind == "flight" and fit.rms <= MERGE_RMS:
            kept.remove(c)
    return kept


def reach(fit, origin, direction, found: np.ndarray, frm: int, limit: int, fps: float, tol: float = REACH_TOL) -> int:
    """How far a fitted flight still matches the track, starting from frame `frm` towards `limit` (exclusive): the last frame
    whose find lies at most `tol` metres from the flight on the viewing ray, without a worse find in between.
    There the throw begins, where the ball leaves the hand (before that the ball is in the hand and follows no parabola)."""
    step = 1 if limit > frm else -1
    last = frm
    for f in range(frm + step, limit, step):
        if not found[f]:
            continue
        miss = float(np.linalg.norm(np.cross(fit.at(f / fps) - origin[f], direction[f])))
        if miss > tol:
            break
        last = f
    return last


def fill_raw(xyz, kind, inferred, z_sigma, origin, direction, rng, found: np.ndarray, fps: float) -> int:
    """Take detections that lie in no fitted piece (too few observations in the piece, crowding) as a ground position if they
    fit the last known place (at most RAW_MAX_SPEED and RAW_MAX_S away). Otherwise the ball stayed unknown there and the output bridged
    straight to the next known place, even where the ball did not move on in the video at all. Writes into xyz/kind/inferred; returns: number of frames taken."""
    taken, last, last_f = 0, None, None
    run = []   # frames taken since the last fitted one
    for f in range(len(found)):
        if kind[f] != 0:
            # The taken points must also lead into the piece that follows. A ball in the air seen as lying on the ground lands far behind:
            # such a run fits the place it came from but jumps into the flight. It stays unknown and is bridged later.
            if run and (f - run[-1]) / fps <= RAW_MAX_S and np.linalg.norm(xyz[f, :2] - xyz[run[-1], :2]) / ((f - run[-1]) / fps) > RAW_MAX_SPEED:
                xyz[run], kind[run] = np.nan, 0
                taken -= len(run)
            run = []
            last, last_f = xyz[f].copy(), f
            continue
        if not found[f]:
            continue
        point = origin[f] + direction[f] * rng[f]
        point[2] = ball_physics.RADIUS
        if last is not None and (f - last_f) / fps <= RAW_MAX_S and np.linalg.norm(point[:2] - last[:2]) / max((f - last_f) / fps, 1e-3) <= RAW_MAX_SPEED:
            xyz[f], kind[f], inferred[f], z_sigma[f] = point, GROUND, False, 0.0
            last, last_f = point, f
            run.append(f)
            taken += 1
    return taken


def build(cam, pix: np.ndarray, contacts: list, fps: float) -> Motion:
    n = len(pix)
    origin, direction, rng = observations(cam, pix)
    found = ~np.isnan(pix[:, 0]) & ~np.isnan(rng)
    xyz = np.full((n, 3), np.nan)
    kind = np.zeros(n, np.uint8)
    inferred = np.zeros(n, bool)
    z_sigma = np.zeros(n)
    contacts = [replace(c) for c in prune_flight_contacts(origin, direction, rng, found, contacts, fps)]   # copies: a contact may be moved below
    cuts = [0] + sorted(c.frame for c in contacts) + [n]
    pieces = []
    for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        before = cuts[i - 1] if i > 1 else -1      # contact before the previous one: a flight may reach back this far
        lo, hi = (a + MARGIN if a else 0), (b - MARGIN if b < n else n)
        idx = np.flatnonzero(found[lo:hi]) + lo
        if len(idx) < ball_physics.MIN_OBS:
            continue
        t = idx / fps
        for seg in ball_physics.segment_track(origin[idx], direction[idx], t, rng[idx], idx):
            if seg.fit is None or seg.kind == "unknown":
                continue
            first = max(a if seg.start == idx[0] else seg.start, seg.start - EXTEND)   # up to the contact, but not far into nothing
            last = min(b if seg.stop == idx[-1] + 1 else seg.stop, seg.stop + EXTEND)
            if seg.kind == "flight":
                first = min(first, reach(seg.fit, origin, direction, found, seg.start, before, fps))
                last = max(last, reach(seg.fit, origin, direction, found, seg.stop - 1, b, fps) + 1)
                if first < lo and a:     # the contact before was the release, the flight begins earlier: move the contact there
                    moved = [c for c in contacts if c.frame == a]
                    for c in moved:
                        c.frame, c.time = int(first), first / fps
            pieces.append({"seg": seg, "frames": np.arange(first, min(last, n))})
    drop_discontinuous(pieces, fps)
    segments = []
    pieces_end = len(pieces)
    for pc in pieces:
        seg, frames = pc["seg"], pc["frames"]
        at = seg.fit.at(frames / fps)
        xyz[frames] = at
        kind[frames] = FLIGHT if seg.kind == "flight" else GROUND
        z_sigma[frames] = seg.fit.z_sigma if seg.kind == "flight" else 0.0
        inferred[frames] = ~found[frames]
        segments.append((int(frames[0]), int(frames[-1]) + 1, seg.kind, round(seg.rms, 3), round(seg.z_sigma, 2), round(float(at[:, 2].max()), 2)))
    fill_raw(xyz, kind, inferred, z_sigma, origin, direction, rng, found, fps)
    return Motion(xyz, kind, inferred, z_sigma, segments, contacts)


@dataclass
class OutputTrack:
    xy: np.ndarray         # (total, 2) position; NaN where the path says nothing
    z: np.ndarray          # (total,) height of the underside of the ball above the grass in metres (0 on the ground)
    inferred: np.ndarray   # (total,) inferred instead of seen
    flight: np.ndarray     # (total,) flight
    contacts: np.ndarray   # output frames of the contacts


def sample(values: np.ndarray, total: int, ratio: float) -> np.ndarray:
    """Values (n, ...) onto total frames at the rate of the output: averaged where both neighbours are valid, otherwise the nearest; NaN where the nearest source frame is empty."""
    src = np.arange(total) * ratio
    a = np.minimum(src.astype(int), len(values) - 1)
    b = np.minimum(a + 1, len(values) - 1)
    shape = (-1,) + (1,) * (values.ndim - 1)
    w = (src - a).reshape(shape)
    ok = ~np.isnan(values).reshape(len(values), -1).any(axis=1)
    va, vb = ok[a].reshape(shape), ok[b].reshape(shape)
    near = np.where(src - a < 0.5, a, b)   # if the nearest source frame is empty, the output frame stays empty: do not invent a position
    return np.where(ok[near].reshape(shape), np.where(va & vb, values[a] + (values[b] - values[a]) * w, values[near]), np.nan)


def output_track(path, total: int, ratio: float) -> OutputTrack:
    """Reads `.ball3d.npz` (tools/ball_motion.py) at the rate of the output."""
    z = np.load(path)
    xyz = sample(z["xyz"], total, ratio)
    near = np.minimum(np.round(np.arange(total) * ratio).astype(int), len(z["kind"]) - 1)
    contacts = np.unique(np.round(z["contacts"][:, 0] / ratio).astype(int)) if len(z["contacts"]) else np.zeros(0, int)
    return OutputTrack(xyz[:, :2], np.maximum(np.nan_to_num(xyz[:, 2], nan=ball_physics.RADIUS) - ball_physics.RADIUS, 0.0), z["inferred"][near].astype(bool),
                       z["kind"][near] == FLIGHT, contacts[(contacts >= 0) & (contacts < total)])


RAW_MAX_SPEED = 15.0       # m/s: a detection not fitted may have moved this fast from the last known place and still count as a ground place
RAW_MAX_S = 0.6            # s: the last known place may be this long ago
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


def main(camera_path, det_path) -> None:
    cam = veo_camera.load(camera_path)
    z = np.load(f"{det_path}.ball.npz")
    pix, fps = z["pixel"], float(z["fps"])
    contacts = ball_events.find_contacts(angular_track(cam, pix), fps)
    m = build(cam, pix, contacts, fps)
    np.savez_compressed(f"{det_path}.ball3d.npz", xyz=m.xyz, kind=m.kind, inferred=m.inferred, z_sigma=m.z_sigma, fps=fps,
                        contacts=np.array([[c.frame, c.speed_in, c.speed_out, c.jump, c.confidence] for c in m.contacts]))
    print(f"{len(m.contacts)} contacts (of {len(contacts)} candidates); pieces (from, to, kind, residual error m, height uncertainty m, greatest height m):")
    for s in m.segments:
        if s[2] == "flight":
            print("  ", s)
    print(f"Flight in {(m.kind == FLIGHT).sum()} frames, ground in {(m.kind == GROUND).sum()}, inferred {m.inferred.sum()}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
