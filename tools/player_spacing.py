#!/usr/bin/env python3
"""Two players are never inside each other: the last step of every finished scene and match (viewer format, tracks.bin + poses/).

Positions come from trackers that lose a player in a duel or give two players the same place. This step looks at the stored poses: where the solid
parts of two players (head, trunk with shoulders and hips, upper arms, thighs, shins) are inside each other, their paths are led around each other,
half each, softly over about a second, so nobody jumps. Bodies may touch. Forearms, hands and feet are left out on purpose: holding, clinching
and pulling a shirt must stay possible.

It runs at the end of tools/synth_poses.py (whole matches) and tools/veo_scene.py (scenes), and on its own for data that already exist:

    .venv/bin/python tools/player_spacing.py SCENE_DIR [--check]

--check only measures. meta.json gets `spacing` (what was found and moved). A second run changes nothing more than rounding.
A held ball moves along with its holder, another one with the nearest player. In a scene that already has events and quality, who touched the ball
and the ball jumps are determined again from the moved paths. Tests: tests/test_player_spacing.py.
"""
import argparse
import json
import multiprocessing
import os
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d, grey_dilation, maximum_filter1d

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import track_file  # noqa: E402
from segment_geometry import segment_distance  # noqa: E402
from synth_poses import I  # noqa: E402

# start joint, end joint, radius (m)
SOLID = (("head", "head", .10), ("pelvis", "neck", .12), ("lShoulder", "rShoulder", .075), ("lHip", "rHip", .10),
         ("lShoulder", "lElbow", .045), ("rShoulder", "rElbow", .045), ("lHip", "lKnee", .07), ("rHip", "rKnee", .07),
         ("lKnee", "lAnkle", .045), ("rKnee", "rAnkle", .045))
_A, _B, _R = (np.array(c) for c in zip(*[(I[a], I[b], r) for a, b, r in SOLID]))
_SUM = _R[:, None] + _R[None]
TOUCH = 0.01        # m: overlap that counts as touching (soft cloth and flesh)
STEPS = 10          # distances tried between 0 and the reach of the two poses
MARGIN = 25         # frames before and after a contact in which the players give way
SIGMA = 4.0         # frames (Gaussian) of the soft path
SPARE = 0.02        # m: added to the needed distance, used up by the last smoothing
HOLD = 13           # frames over which the needed distance is held: it changes with every step of the legs, the path must not
ROUNDS = 6          # several players at once: moving one can close another gap
ITERATIONS = 60
SLAB = 1500         # frames: a longer match is split at calm moments into parts of about this length
WORKERS = 6
BALL_NEAR = (0.6, 1.2)   # m: up to the first distance the ball moves along fully, beyond the second not at all
BALL_CHANGE = 0.1        # m: difference in distance over which the ball changes from one player to another
RAW_MAX = 32767     # largest stored int16 value (the smallest one marks a missing position)


def clearance(ja, jb, offset):
    """Smallest gap (m, negative: inside each other) between the solid parts of a and b; joints (n, 20, 3) relative to the player, offset (n, 2) a -> b."""
    shift = np.concatenate([offset, np.zeros((len(offset), 1))], axis=1)[:, None]
    b = jb + shift
    _, _, dist = segment_distance(ja[:, _A][:, :, None], ja[:, _B][:, :, None], b[:, _A][:, None], b[:, _B][:, None])
    return (dist - _SUM).min(axis=(1, 2))


def reach(joints):
    """How far (m, horizontally) the solid parts of poses (n, 20, 3) reach from the player's place: two players further apart than the sum of
    their reaches cannot touch, whether they stand or lie."""
    size = np.linalg.norm(joints[..., :2], axis=-1)
    return (np.maximum(size[:, _A], size[:, _B]) + _R).max(axis=1)


def reaches(joints, present):
    """reach() of every player in every frame (T, P); 0 where he is missing."""
    out = np.zeros(present.shape)
    for player in range(present.shape[1]):
        frames = np.flatnonzero(present[:, player])
        for part in np.array_split(frames, len(frames) // 4000 + 1) if len(frames) else []:
            out[part, player] = reach(joints(part, player))
    return out


def needed(ja, jb, way):
    """Distance (m) of the pelvises along the unit directions way (n, 2) from which on the solid parts no longer overlap."""
    n = len(way)
    tries = (reach(ja) + reach(jb))[:, None] * np.linspace(0, 1, STEPS + 1)
    inside = np.stack([clearance(ja, jb, way * tries[:, k, None]) < -TOUCH for k in range(STEPS + 1)], axis=1)
    last = np.where(inside.any(axis=1), STEPS - np.argmax(inside[:, ::-1], axis=1), -1)
    rows = np.arange(n)
    low, high = tries[rows, np.maximum(last, 0)], tries[rows, np.minimum(last + 1, STEPS)]
    low = np.where(last < 0, 0.0, low)
    high = np.where(last < 0, 0.0, high)
    for _ in range(4):
        mid = (low + high) / 2
        hit = clearance(ja, jb, way * mid[:, None]) < -TOUCH
        low, high = np.where(hit, mid, low), np.where(hit, high, mid)
    return high


def runs(mask, gap, away):
    """True stretches [(from, to)] (to exclusive); stretches closer than `gap` belong together unless a frame between them is missing (away: its count so far)."""
    hit = np.flatnonzero(mask)
    if not len(hit):
        return []
    cut = np.flatnonzero((np.diff(hit) > gap) | (np.diff(away[hit]) > 0))
    return list(zip(hit[np.r_[0, cut + 1]].tolist(), (hit[np.r_[cut, len(hit) - 1]] + 1).tolist()))


def _side(d, first, last):
    """The side (unit vector) on which b passes a: across the relative movement where they walk through each other, otherwise the way b stands."""
    travel = d[-1] - d[0]
    mean = d[first:last].mean(axis=0)
    a, b = d[0], d[-1]
    crossing = np.dot(a, b) < 0 and np.linalg.norm(travel) > 0.5
    if crossing:
        across = np.array([-travel[1], travel[0]]) / np.linalg.norm(travel)
        return across if np.dot(across, mean) >= 0 else -across
    way = mean if np.linalg.norm(mean) > 0.02 else a + b
    norm = np.linalg.norm(way)
    return way / norm if norm > 1e-6 else np.array([1.0, 0.0])


def soft_path(d, ja, jb, first, last):
    """Relative path (n, 2) a -> b that keeps the solid parts apart and stays close to d. first, last: the frames of the contact inside d."""
    side = _side(d, first, last)
    window = np.zeros(len(d))
    window[first:last] = 1.0
    window = gaussian_filter1d(window, SIGMA, mode="nearest")
    need_side = needed(ja, jb, np.broadcast_to(side, d.shape))
    along = d @ side
    start = np.maximum(need_side - np.maximum(along, 0.0), 0.0).max() if last > first else 0.0
    offset = window[:, None] * side * start
    # Pull the detour tight: smooth it, shorten it, and push it out of the other body again
    radius = None
    for k in range(ITERATIONS):
        offset = gaussian_filter1d(offset, SIGMA / 2, axis=0, mode="constant") * (0.9 if k < ITERATIONS // 2 else 1.0)
        q = d + offset
        dist = np.linalg.norm(q, axis=1)
        way = np.where(dist[:, None] > 0.03, q / np.maximum(dist[:, None], 1e-9), side)
        if k % 12 == 0 or k == ITERATIONS - 1:
            radius = needed(ja, jb, way)
            radius = gaussian_filter1d(maximum_filter1d(np.where(radius > 0, radius + SPARE, 0), HOLD, mode="nearest"), HOLD / 4, mode="nearest")
        offset = np.where((dist < radius)[:, None], way * radius[:, None], q) - d
    return d + gaussian_filter1d(offset, 2.0, axis=0, mode="nearest")


def ease(shift, present, frame, step, value):
    """Let a shift run out from `frame` on: where the other player appears or vanishes in the middle of a contact, this one must not jump."""
    if np.abs(value).max() < 1e-4:
        return
    for k in range(MARGIN):
        f = frame + step * k
        if not 0 <= f < len(shift) or not present[f]:
            return
        shift[f] += value * (0.5 + 0.5 * np.cos(np.pi * (k + 1) / (MARGIN + 1)))


def separate(xy, joints, present, extent=None):
    """Shift of every player (T, P, 2) that takes the players out of each other, and the pairs moved [(a, b, from, to)].

    xy: (T, P, 2) paths; joints: function (frames, player) -> (n, 20, 3) relative to the path; present: (T, P);
    extent: reaches() of the players where it is already known."""
    T, P = xy.shape[:2]
    stored = np.isfinite(xy[..., 0])   # a path without a pose (a partly posed match): there the shift runs out as well
    extent = reaches(joints, present) if extent is None else extent
    shift = np.zeros((T, P, 2))
    moved = []
    where = np.where(present[..., None], xy, np.nan)
    pairs = [(a, b) for a in range(P) for b in range(a + 1, P)]
    fresh = np.ones((T, P), bool)                        # frames in which a player has moved since the last look
    for turn in range(ROUNDS):
        active, touched = [], np.zeros((T, P), bool)
        for a, b in pairs:
            d = where[:, b] + shift[:, b] - where[:, a] - shift[:, a]
            near = np.flatnonzero((fresh[:, a] | fresh[:, b]) & (np.nan_to_num(np.linalg.norm(d, axis=1), nan=np.inf) < extent[:, a] + extent[:, b]))
            if not len(near):
                continue
            hit = np.zeros(T, bool)
            for part in np.array_split(near, len(near) // 4000 + 1):
                hit[part] = clearance(joints(part, a), joints(part, b), d[part]) < -2 * TOUCH
            away = np.r_[0, np.cumsum(~np.isfinite(d[:, 0]))]           # a contact ends where one of the two is missing
            for first, last in runs(hit, MARGIN, away):
                lo, hi = first, last
                while lo > 0 and first - lo < MARGIN and np.isfinite(d[lo - 1, 0]):
                    lo -= 1
                while hi < T and hi - last < MARGIN and np.isfinite(d[hi, 0]):
                    hi += 1
                frames = np.arange(lo, hi)
                change = soft_path(d[lo:hi], joints(frames, a), joints(frames, b), first - lo, last - lo) - d[lo:hi]
                for player, part in ((a, -change / 2), (b, change / 2)):
                    shift[lo:hi, player] += part
                    ease(shift[:, player], stored[:, player], lo - 1, -1, part[0])
                    ease(shift[:, player], stored[:, player], hi, 1, part[-1])
                d = where[:, b] + shift[:, b] - where[:, a] - shift[:, a]
                touched[max(0, lo - MARGIN):hi + MARGIN, [a, b]] = True
                active.append((a, b, int(first), int(last)))
        moved += active if turn == 0 else [m for m in active if m[:2] not in {x[:2] for x in moved}]
        if not active:
            break
        pairs = sorted({(min(a, c), max(a, c)) for m in active for a in m[:2] for c in range(P) if c != a})
        fresh = touched
    return shift, moved


def calm_cuts(xy, present, extent, length):
    """Frames at which a match can be split: about every `length` frames, where nobody has been within reach of anybody for a while."""
    T, P = xy.shape[:2]
    where = np.where(present[..., None], xy, np.nan)
    close = np.zeros(T, bool)
    for a in range(P - 1):
        gap = np.linalg.norm(where[:, a + 1:] - where[:, a, None], axis=2)
        close |= (np.nan_to_num(gap, nan=np.inf) < extent[:, a + 1:] + extent[:, a, None]).any(axis=1)
    free = np.flatnonzero(~maximum_filter1d(close, 4 * MARGIN + 1, mode="nearest"))
    cuts = [0]
    for f in free:
        if f - cuts[-1] >= length and T - f >= length // 2:
            cuts.append(int(f))
    return cuts + [T]


_JOB = {}


def _slab(span):
    a, b = span
    xy, joints, present, extent = _JOB["data"]
    shift, moved = separate(xy[a:b], lambda frames, player: joints(np.asarray(frames) + a, player), present[a:b], extent[a:b])
    return shift, [(p, q, f + a, t + a) for p, q, f, t in moved]


def separate_all(xy, joints, present, extent=None):
    """separate() for any length: a whole match is split at calm moments and worked on in parallel."""
    extent = reaches(joints, present) if extent is None else extent
    cuts = calm_cuts(xy, present, extent, SLAB) if len(xy) > 2 * SLAB else [0, len(xy)]
    if len(cuts) == 2 or "fork" not in multiprocessing.get_all_start_methods():
        return separate(xy, joints, present, extent)
    _JOB["data"] = (xy, joints, present, extent)
    try:
        with multiprocessing.get_context("fork").Pool(min(WORKERS, os.cpu_count() or 1)) as pool:
            parts = pool.map(_slab, list(zip(cuts[:-1], cuts[1:])), chunksize=1)
    finally:
        _JOB.clear()
    return np.concatenate([s for s, _ in parts]), [m for _, found in parts for m in found]


class Poses:
    """Joints of single players from the pose files, read where they are needed (a whole match has about 500 MB)."""

    def __init__(self, scene, meta, players):
        p = meta["poses"]
        self.size, self.scale, self.missing = p["chunkFrames"], p["scale"], p["missing"]
        shape = (-1, players, len(p["skeleton"]["joints"]), 3)
        self.files = [np.memmap(scene / p["path"].format(chunk=f"{k:03d}"), "<i2", "r").reshape(shape) for k in range(p["chunks"])]

    def raw(self, frames, player):
        out = np.empty((len(frames), self.files[0].shape[2], 3), "<i2")
        chunk = frames // self.size
        for c in np.unique(chunk):
            k = chunk == c
            out[k] = self.files[c][frames[k] % self.size, player]
        return out

    def __call__(self, frames, player):
        return self.raw(np.asarray(frames), player) * self.scale

    def present(self, total, players):
        out = np.zeros((total, players), bool)
        for c, f in enumerate(self.files):
            a = c * self.size
            n = min(len(f), total - a)
            if n > 0:
                out[a:a + n] = f[:n, :, 0, 0] != self.missing
        return out


def count(xy, joints, present, extent=None):
    """(player pairs x frames inside each other, deepest overlap in m)."""
    T, P = xy.shape[:2]
    extent = reaches(joints, present) if extent is None else extent
    where = np.where(present[..., None], xy, np.nan)
    total, deepest = 0, 0.0
    for a in range(P):
        for b in range(a + 1, P):
            d = where[:, b] - where[:, a]
            near = np.flatnonzero(np.nan_to_num(np.linalg.norm(d, axis=1), nan=np.inf) < extent[:, a] + extent[:, b])
            for part in np.array_split(near, len(near) // 4000 + 1) if len(near) else []:
                gap = clearance(joints(part, a), joints(part, b), d[part])
                total += int((gap < -2 * TOUCH).sum())
                deepest = max(deepest, float(-gap.min()))
    return total, deepest


def ball_shift(xy, ball, shift, holder):
    """How far (T, 2) the ball moves along with the players: a held ball (holder (T, P): 1 in the frames in which the player has it in his hands)
    with its holder, otherwise with the nearest player. Between two players at nearly the same distance it changes over gradually, so it does not jump."""
    far = np.nan_to_num(np.linalg.norm(xy - ball[:, None], axis=2), nan=np.inf)
    nearest = far.min(axis=1, keepdims=True)
    weight = np.exp(-np.where(np.isfinite(far), far - np.where(np.isfinite(nearest), nearest, 0), np.inf) / BALL_CHANGE)
    weight /= np.maximum(weight.sum(axis=1, keepdims=True), 1)
    weight *= np.clip((BALL_NEAR[1] - nearest) / (BALL_NEAR[1] - BALL_NEAR[0]), 0, 1)
    weight = gaussian_filter1d(weight, SIGMA, axis=0, mode="nearest")       # a ball that flies past is not pushed aside at once
    # the grip fades in before the run and out after it, but never into the run of another holder
    steps = np.abs(np.arange(-MARGIN, MARGIN + 1))
    grip = np.stack([grey_dilation(h, structure=-steps / (MARGIN + 1), mode="nearest") for h in holder.T], axis=1).clip(0, 1)
    grip = np.where(holder.any(axis=1, keepdims=True), holder, grip)
    grip /= np.maximum(grip.sum(axis=1, keepdims=True), 1)
    weight = grip + (1 - grip.sum(axis=1, keepdims=True)) * weight
    return (weight[..., None] * shift).sum(axis=1)


def refresh_derived(meta, before, after):
    """Bring what an already finished scene derived from its paths up to the moved ones (before, after: (T, E, 2)): who touched the ball, and whether
    it jumps. Only what the move changed is touched: the stored values were computed from unrounded paths and may differ from the stored ones. The height of the lead player in the image needs the camera and stays: a few decimetres hardly change it."""
    kinds = [e["kind"] for e in meta["entities"]]
    if "ball" not in kinds or not any(k in meta for k in ("events", "ballContacts", "quality")):
        return
    import scene_output        # imports this module
    import scene_quality
    ball = kinds.index("ball")
    for field, limit in (("events", scene_output.THROW_REACH), ("ballContacts", scene_output.CONTACT_REACH)):
        for item in meta.get(field, []):
            was, now = (scene_output.nearest_player(xy, meta["entities"], ball, item["frame"], limit) for xy in (before, after))
            if was != now:
                item["player"] = now
    if "quality" in meta:
        was, now = (scene_quality.ball_jumps(xy, ball, float(meta["fps"])) for xy in (before, after))
        if was != now:
            jumps = max(0, meta["quality"]["ballJumps"] + now - was)
            meta["quality"].update(ballJumps=jumps, ok=bool(meta["quality"]["near"] and jumps == 0))


def space_players(scene, check=False, held=None):
    """Take the players of a finished scene out of each other (in place). Returns the report, None without poses.

    held: runs [{fromFrame, toFrame, player}] in which a player has the ball in his hands; without it those of meta.json (`ballHeld`)."""
    scene = Path(scene)
    meta = json.loads((scene / "meta.json").read_text())
    if not meta.get("poses"):
        return None
    ids = [i for i, e in enumerate(meta["entities"]) if e["kind"] == "player"]
    names = [meta["entities"][i]["id"] for i in ids]
    raw = track_file.read_raw(scene, meta)
    paths = track_file.to_metres(raw, meta)
    joints = Poses(scene, meta, len(ids))
    xy = paths[:, ids, :2]
    present = joints.present(len(xy), len(ids)) & np.isfinite(xy[..., 0])
    extent = reaches(joints, present)
    before, deep = count(xy, joints, present, extent)
    report = {"insideBefore": before, "deepestBefore": round(deep, 3)}
    if check:
        return report
    shift, moved = separate_all(xy, joints, present, extent)
    if moved:
        scale = meta["tracks"]["scale"]
        changed = np.abs(shift).max(axis=2) > scale / 2
        new = np.where(np.isfinite(xy), np.clip(np.round((np.nan_to_num(xy) + shift) / scale), -RAW_MAX, RAW_MAX), meta["tracks"]["missing"])
        block = raw[:, ids, :2]
        raw = raw.copy()
        raw[:, ids, :2] = np.where(changed[..., None], new, block).astype("<i2")
        ball = next((i for i, e in enumerate(meta["entities"]) if e["kind"] == "ball"), None)
        if ball is not None:                            # the ball at the foot moves along
            holder = np.zeros(xy.shape[:2])
            for run in meta.get("ballHeld", []) if held is None else held:
                if run["player"] in names:
                    holder[run["fromFrame"]:run["toFrame"], names.index(run["player"])] = 1
            holder[~np.isfinite(xy[..., 0])] = 0                # a removed track holds nothing
            written = np.where(changed[..., None] & np.isfinite(xy), new * scale - xy, 0.0)
            along = ball_shift(xy, paths[:, ball, :2], written, holder)
            k = np.isfinite(paths[:, ball, 0]) & (np.abs(along).max(axis=1) > scale / 2)
            raw[k, ball, :2] = np.clip(np.round((paths[k, ball, :2] + along[k]) / scale), -RAW_MAX, RAW_MAX).astype("<i2")
        final = track_file.to_metres(raw, meta)[:, :, :2]
        after, deep = count(final[:, ids], joints, present, extent)
        size = np.linalg.norm(shift, axis=2)
        report.update(insideAfter=after, deepestAfter=round(deep, 3), contacts=len(moved), largestShift=round(float(size.max()), 3),
                      shiftedFrames=int(changed.any(axis=1).sum()), largestStep=round(float(np.linalg.norm(np.diff(shift, axis=0), axis=2).max(initial=0)), 3),
                      pairs=[[names[a], names[b], f, t] for a, b, f, t in moved[:200]])
        atomic_write.write_bytes(scene / meta["tracks"]["file"], raw.astype("<i2").tobytes())
        meta["spacing"] = report
        refresh_derived(meta, paths[:, :, :2], final)
        atomic_write.write_json(scene / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return report


def line(report):
    if report is None:
        return "Player spacing: no poses, nothing checked"
    text = f"Players inside each other (tools/player_spacing.py): {report['insideBefore']} pair frames, deepest {report['deepestBefore'] * 100:.0f} cm"
    if "insideAfter" in report:
        text += (f"; now {report['insideAfter']}, deepest {report['deepestAfter'] * 100:.0f} cm; {report['contacts']} contacts, "
                 f"moved by at most {report['largestShift'] * 100:.0f} cm")
    return text


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--check", action="store_true", help="only measure")
    options = parser.parse_args()
    print(line(space_players(options.scene, options.check)))
