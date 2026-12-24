#!/usr/bin/env python3
"""Ball track with height: connects the physics (tools/ball_physics.py) to camera and contacts (tools/ball_events.py).

Between two contacts, one piece of track each is fitted to the viewing rays through the ball pixels: flight with height or rolling on the ground.
Gaps within a piece (ball not visible) are filled by the fitted path and marked as inferred; before and after
a piece the path extends to the contact. Where there is too little track for a fit or neither rolling nor flight is plausible, the position stays empty (identifier "unknown"):
the ground position would be heavily distorted for a ball in the air.
The result is read at the rate of the output, and the remaining gaps are closed, in tools/ball_output.py.

Usage:  .venv/bin/python tools/ball_motion.py CAMERA.json DETECTIONS.json   (reads DETECTIONS.json.ball.npz, writes .ball3d.npz)
"""
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import ball_events  # noqa: E402
import ball_goal  # noqa: E402
import ball_physics  # noqa: E402
import scene_quality  # noqa: E402
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402

GROUND, FLIGHT = 1, 2      # kind per frame; 0 = unknown
EXTEND = 6                 # frames by which a fitted path is continued beyond the last observation (backswing up to the contact)
JUMP_M = 1.5              # m: largest gap between two pieces at the contact (soften_joins brings the ground step across it below the viewer gate)
SOFTEN_FRAMES = 8          # frames over which the excess step of a join is taken out of the piece behind it
MARGIN = 1                 # frames around a contact that do not go into the fit (the foot hides the ball)
REACH_TOL = 0.10           # m: an observation may be this close to the viewing ray for the flight to still cover it (release, landing)
RAW_MAX_SPEED = 15.0       # m/s: a detection not fitted may have moved this fast from the last known place and still count as a ground place
RAW_MAX_S = 0.6            # s: the last known place may be this long ago
MERGE_RMS = 0.02           # m: if a single flight explains the track on both sides of a "contact" this accurately, it was not one


@dataclass
class Motion:
    xyz: np.ndarray        # (n, 3) position in metres, height = centre of the ball above the grass
    kind: np.ndarray       # (n,) 0 unknown, 1 ground, 2 flight
    inferred: np.ndarray   # (n,) True where the ball was not seen and was inferred from the path
    z_sigma: np.ndarray    # (n,) uncertainty of the height in m (0 on the ground)
    piece: np.ndarray      # (n,) number of the fitted piece a frame belongs to, from 1 (0: none); two flights that meet at a contact differ here
    segments: list
    contacts: list = field(default_factory=list)   # contacts that remained


def observations(cam, pix: np.ndarray) -> tuple:
    """Per video frame with a find: origin, direction and range of the viewing ray (NaN without a find). Row i of pix is video frame i
    of the clip; a broadcast camera has its own view in every frame (tools/frame_camera.py)."""
    n = len(pix)
    origin, direction, rng = np.full((n, 3), np.nan), np.full((n, 3), np.nan), np.full(n, np.nan)
    lenses = frame_camera.lens_names(cam)
    if frame_camera.is_broadcast(cam):
        groups = [(f, np.array([f])) for f in np.flatnonzero(~np.isnan(pix[:, 0]))]
    else:
        groups = [(0, np.flatnonzero(pix[:, 0] == li)) for li in range(len(lenses))]
    for f, idx in groups:
        if not len(idx):
            continue
        view = frame_camera.at(cam, f)
        lens = lenses[int(pix[idx[0], 0])]
        d = veo_camera.rays(view, lens, pix[idx, 1:3])
        _, dist = veo_camera.to_ground(view, lens, pix[idx, 1:3], ball_physics.RADIUS)
        origin[idx], direction[idx], rng[idx] = view["lenses"][lens]["centre"], d, dist
    if frame_camera.is_broadcast(cam):       # a high ball meets the grass far behind the pitch or never: its distance follows from the finds around it
        ground = origin + direction * rng[:, None]
        far = ~np.isnan(pix[:, 0]) & ~((np.abs(ground[:, 0]) <= ball_physics.AREA[0] - 8) & (np.abs(ground[:, 1]) <= ball_physics.AREA[1] - 8))
        near = ~np.isnan(rng) & ~far
        if near.any():
            rng[far] = np.interp(np.flatnonzero(far), np.flatnonzero(near), rng[near])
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


def soften_joins(xyz: np.ndarray, pieces: list, fps: float) -> int:
    """A join that drop_discontinuous accepts (up to JUMP_M) can still be a step that the viewer refuses (scene_quality.BALL_JUMP_MS = a ground step
    of more than 1.0 m per frame at 25 fps; the output at 25 fps steps at most fps / 25 times a step of the source, so the limit at the source rate is
    BALL_JUMP_MS / fps per frame, and a hole of k frames at the join may hold k times that). The excess of the ground step across the join is taken
    out of the following piece, fading out linearly over SOFTEN_FRAMES frames (slower where a faster fade would push a step of that piece over the limit), so the path stays continuous and keeps all its pieces.
    Writes into xyz (xy only); returns: number of joins softened."""
    softened = 0
    for a, b in zip(pieces[:-1], pieces[1:]):
        first = int(b["frames"][0])
        if first - a["frames"][-1] > 2 * MARGIN + 2:
            continue
        prev = first - 1 if first <= a["frames"][-1] else int(a["frames"][-1])
        step = xyz[first, :2] - xyz[prev, :2]
        excess = float(np.linalg.norm(step)) - scene_quality.BALL_JUMP_MS * (first - prev) / fps
        if not excess > 0:
            continue
        direction = step / np.linalg.norm(step)
        limit = scene_quality.BALL_JUMP_MS / fps
        frames = [int(f) for f in b["frames"]]
        offset = [excess]       # metres taken out of each frame of the piece, along the step; fades out linearly over SOFTEN_FRAMES frames
        for k in range(1, len(frames)):
            # the offset may fall no faster than the step from the previous frame to this one still stays within the limit (a piece that already
            # moves near the limit would otherwise be pushed over it by the fade); if the step is over the limit by itself the offset stays as it was
            s_k = xyz[frames[k], :2] - xyz[frames[k - 1], :2]
            along = float(s_k @ direction)
            room = along * along - float(s_k @ s_k) + limit * limit
            fall = max(0.0, -along + np.sqrt(room)) if room >= 0 else 0.0
            offset.append(max(excess * max(0.0, 1.0 - k / SOFTEN_FRAMES), offset[-1] - fall, 0.0))
            if offset[-1] <= 0.0:
                break
        for f, o in zip(frames, offset):
            xyz[f, :2] -= direction * o
        softened += 1
    return softened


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
    segments, piece = [], np.zeros(n, np.int32)
    for number, pc in enumerate(pieces, start=1):
        seg, frames = pc["seg"], pc["frames"]
        at = seg.fit.at(frames / fps)
        xyz[frames] = at
        piece[frames] = number
        kind[frames] = FLIGHT if seg.kind == "flight" else GROUND
        z_sigma[frames] = seg.fit.z_sigma if seg.kind == "flight" else 0.0
        inferred[frames] = ~found[frames]
        segments.append((int(frames[0]), int(frames[-1]) + 1, seg.kind, round(seg.rms, 3), round(seg.z_sigma, 2), round(float(at[:, 2].max()), 2)))
    soften_joins(xyz, pieces, fps)
    fill_raw(xyz, kind, inferred, z_sigma, origin, direction, rng, found, fps)
    half = cam["pitch"]["length"] / 2 if cam and cam.get("pitch") else None
    goals = ball_goal.place(xyz, kind, inferred, origin, direction, found, [c.frame for c in contacts], half, fps, GROUND, FLIGHT) if half else []
    for number, (shot, net, last, miss) in enumerate(goals, start=len(pieces) + 1):       # what looked like contacts in the air on the way into the net was the net
        contacts = [c for c in contacts if not shot < c.frame <= last]
        piece[shot + 1:last + 1] = number     # one flight, whatever pieces lay there before
        segments.append((shot, last + 1, "goal", miss, 0.0, round(float(xyz[shot:last + 1, 2].max()), 2)))
    return Motion(xyz, kind, inferred, z_sigma, piece, segments, contacts)


def main(camera_path, det_path) -> None:
    cam = veo_camera.load(camera_path)
    z = np.load(f"{det_path}.ball.npz")
    pix, fps = z["pixel"], float(z["fps"])
    contacts = ball_events.find_contacts(angular_track(cam, pix), fps)
    m = build(cam, pix, contacts, fps)
    atomic_write.save_npz(f"{det_path}.ball3d.npz", xyz=m.xyz, kind=m.kind, inferred=m.inferred, z_sigma=m.z_sigma, piece=m.piece, fps=fps,
                        contacts=np.array([[c.frame, c.speed_in, c.speed_out, c.jump, c.confidence] for c in m.contacts]))
    print(f"{len(m.contacts)} contacts (of {len(contacts)} candidates); pieces (from, to, kind, residual error m, height uncertainty m, greatest height m):")
    for s in m.segments:
        if s[2] != "ground":
            print("  ", s)
    print(f"Flight in {(m.kind == FLIGHT).sum()} frames, ground in {(m.kind == GROUND).sum()}, inferred {m.inferred.sum()}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
