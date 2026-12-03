"""Gait numbers of a stored motion (helper module of tools/motion_report.py, 023 US1, research R7).

Per moving player, from `poses/` and `tracks.bin` (joints grounded: z is the height above the grass, x and y relative to the ground
position):

- plantedShare: share of the frames in a pace band in which a foot stands, the mean of both feet. A foot stands when its sole (the lower of
  heel and toe) is on the grass and it is slow (the thresholds of the pipeline's rule, foot_planting.contacts, on the sole instead of the
  ankle: a forefoot landing and a rising heel are standing). A jogging person has each foot down about 35-40 % of the time, a walking one
  about 60 %.
- slip: median speed over the grass of a standing foot while the body moves faster than 1 m/s (m/s), between two frames in which it
  stands (as foot_planting.plant_feet measures it): the slower of heel and toe, since a foot that turns about its heel or toe does not
  slide.
- steps: from one foot's touch-down to the next touch-down of either foot. Per step: the pace band, the bounce (peak to peak of the pelvis
  height above the grass; a runner's flight is in the air) and the phase of its extreme within the touching foot's stance (runners' lowest point, walkers' highest;
  0.5 = mid-stance).
- cadence: a step agrees when the distance between its two footprints (the ankles' ground points at mid-stance) divided by the time
  between the two mid-stances is within 15 % of the pace: steps then carry the body. With gliding feet the footprints do not advance with
  the body. Mid-stance, not touch-down: at 25 frames per second a touch-down is found only to a frame or two, a tenth to a quarter of a
  step; the middle of a stance is found to half a frame.
- jitter: RMS of the second difference of the path and of knees, ankles, elbows and wrists over the pitch (cm per frame).

Tests: tests/test_gait_measure.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import foot_planting  # noqa: E402
from scene_util import segments  # noqa: E402

BANDS = (("walk", 1.0, 2.0), ("jog", 2.0, 4.0), ("sprint", 4.0, np.inf))
EXPECTED_PLANTED = {"walk": 0.60, "jog": 0.38, "sprint": 0.27}     # share of the time a foot is down (general gait figures)
BOUNCE_RANGE = {"walk": (0.01, 0.04), "run": (0.04, 0.09)}           # m peak to peak (SC-002); "run" = faster than RUN_PACE
RUN_PACE = 3.0          # m/s: from here a step counts as running for the bounce and its phase
MOVING = 1.0            # m/s: below this nothing is measured as gait
MIN_STEPS = 4           # a band with fewer steps gives null
AGREE = 0.15            # cadence: share of the pace a step may be off
MIDDLE = (1 / 3, 2 / 3)  # the middle third of the stance
SOLE_ON, SOLE_OFF = 0.03, 0.06   # m: sole height below which a foot touches down, above which it lifts off
JITTER_JOINTS = {"knee": ("lKnee", "rKnee"), "ankle": ("lAnkle", "rAnkle"), "elbow": ("lElbow", "rElbow"), "hand": ("lWrist", "rWrist")}


def _r(x, digits=3):
    return None if x is None or not np.isfinite(x) else round(float(x), digits)


def _at(points, t):
    """Point of a (T, k) series at fractional frame t (linear between frames)."""
    a = int(np.floor(t))
    b = min(a + 1, len(points) - 1)
    return points[a] + (points[b] - points[a]) * (t - a)


def band_of(pace):
    for name, lo, hi in BANDS:
        if lo <= pace < hi:
            return name
    return None


def _jitter(points):
    """RMS (cm per frame) of the second difference of a (T, k) series over its present stretches; None without one."""
    values = []
    for a, b in segments(~np.isnan(points[:, 0]), 3):
        values.append(np.linalg.norm(np.diff(points[a:b], n=2, axis=0), axis=1))
    if not values:
        return None
    v = np.concatenate(values)
    return float(np.sqrt(np.mean(v ** 2)) * 100)


def standing(heel, toe, body, fps):
    """Frames (n,) in which a foot stands: sole low and the slower of heel and toe clearly slower than the body (foot_planting.contacts
    on the sole). heel, toe: (n, 3) on the pitch, body: (n, 2). Also returns the foot's slip (n,): the slower of heel and toe from the
    previous frame (m/s), NaN in the first frame."""
    sole = np.minimum(heel[:, 2], toe[:, 2])
    foot = np.minimum(foot_planting._speed(heel[:, :2], fps), foot_planting._speed(toe[:, :2], fps))
    pace = foot_planting._speed(body, fps, 3)
    on = (sole < SOLE_ON) & (foot < foot_planting.SLOW_ON[0] * pace + foot_planting.SLOW_ON[1])
    keep = (sole < SOLE_OFF) & (foot < foot_planting.SLOW_OFF[0] * pace + foot_planting.SLOW_OFF[1])
    state, out = False, np.zeros(len(sole), bool)
    for t in range(len(sole)):
        state = bool(on[t] or (state and keep[t]))
        out[t] = state
    for a, b in segments(~out, 1):  # close dropouts of one or two frames in the middle of a stand
        if 0 < a and b < len(out) and b - a <= 2 and keep[a:b].all():
            out[a:b] = True
    slip = np.full(len(sole), np.nan)
    slip[1:] = np.minimum(np.linalg.norm(np.diff(heel[:, :2], axis=0), axis=1), np.linalg.norm(np.diff(toe[:, :2], axis=0), axis=1)) * fps
    return out, slip


def player_gait(joints, pos, fps, I):
    """Gait numbers of one player. joints (T, 20, 3) grounded, pos (T, 2) ground position; NaN where absent. I: joint name -> index."""
    present = ~np.isnan(pos[:, 0]) & ~np.isnan(joints[:, 0, 0])
    world = joints.copy()
    world[:, :, :2] += pos[:, None, :]
    pace = np.full(len(pos), np.nan)
    stand = {side: np.zeros(len(pos), bool) for side in "lr"}
    speed = {side: np.full(len(pos), np.nan) for side in "lr"}
    for a, b in segments(present, 8):
        pace[a:b] = foot_planting.body_pace(pos[a:b], fps)
        for side in "lr":
            stand[side][a:b], speed[side][a:b] = standing(world[a:b, I[side + "Heel"]], world[a:b, I[side + "Toe"]], pos[a:b], fps)
    bands = np.array([band_of(p) if np.isfinite(p) else None for p in pace], dtype=object)

    # touch-downs: the first frame of each stance
    downs = []
    for side in "lr":
        for a, b in segments(stand[side], 1):
            downs.append((a, b, side))
    downs.sort()
    steps = []
    for (t0, end0, side), (t1, end1, side1) in zip(downs[:-1], downs[1:]):
        if t1 - t0 < 2 or not present[t0:t1].all() or not np.isfinite(pace[t0]) or pace[t0] < MOVING:
            continue
        span = slice(t0, t1)
        height = world[span, I["pelvis"], 2]
        step_pace = float(np.mean(pace[span]))
        running = step_pace >= RUN_PACE
        stance = max(1, min(end0, t1) - t0)
        extreme = int(np.argmin(height[:stance]) if running else np.argmax(height[:stance]))
        m0, m1 = (t0 + end0 - 1) / 2, (t1 + end1 - 1) / 2
        here = _at(world[:, I[side + "Ankle"], :2], m0)
        there = _at(world[:, I[side1 + "Ankle"], :2], m1)
        carried = float(np.linalg.norm(there - here) * fps / (m1 - m0)) if m1 > m0 else np.inf
        between = float(np.mean(pace[int(m0):int(np.ceil(m1)) + 1])) if m1 > m0 else step_pace
        steps.append({"band": band_of(step_pace), "running": running, "walking": step_pace < 2.0,
                      "bounce": float(np.ptp(height)), "phase": (extreme + 0.5) / stance,
                      "agrees": abs(carried - between) <= AGREE * between})

    planted, bounce = {}, {}
    for name, _, _ in BANDS:
        frames = (bands == name) & present
        count = sum(1 for s in steps if s["band"] == name)
        planted[name] = _r(np.mean([stand["l"][frames].mean(), stand["r"][frames].mean()])) if count >= MIN_STEPS else None
        bounce[name] = _r(np.median([s["bounce"] for s in steps if s["band"] == name])) if count >= MIN_STEPS else None
    moving = present & (np.nan_to_num(pace) >= MOVING)
    after = {side: stand[side] & np.concatenate([[False], stand[side][:-1]]) & moving for side in "lr"}   # standing here and before
    slip = np.concatenate([speed[side][after[side]] for side in "lr"])
    judged = [s for s in steps if s["running"] or s["walking"]]
    in_range = [BOUNCE_RANGE["run" if s["running"] else "walk"][0] <= s["bounce"] <= BOUNCE_RANGE["run" if s["running"] else "walk"][1]
                for s in judged]
    return {
        "steps": len(steps),
        "plantedShare": planted,
        "slip": _r(np.median(slip)) if slip.size else None,
        "bounce": {**bounce, "phase": _r(np.median([s["phase"] for s in judged])) if judged else None,
                   "inRange": _r(np.mean(in_range)) if judged else None},
        "cadence": {"within15": _r(np.mean([s["agrees"] for s in steps])) if steps else None},
        "jitter": {"path": _r(_jitter(np.where(present[:, None], pos, np.nan)), 2),
                   **{k: _r(np.nanmean([_jitter(np.where(present[:, None], world[:, I[j]], np.nan)) or np.nan for j in names]), 2)
                      for k, names in JITTER_JOINTS.items()}},
    }


def scene_gait(players: dict) -> dict:
    """Scene medians of the per-player numbers (players with at least one value)."""
    def med(get):
        v = [x for p in players.values() if (x := get(p)) is not None]
        return _r(np.median(v)) if v else None

    return {
        "plantedShare": {name: med(lambda p, n=name: p["plantedShare"][n]) for name, _, _ in BANDS},
        "slip": med(lambda p: p["slip"]),
        "bounce": {key: med(lambda p, k=key: p["bounce"][k]) for key in ("walk", "jog", "sprint", "phase", "inRange")},
        "cadence": {"within15": med(lambda p: p["cadence"]["within15"])},
        "jitter": {key: med(lambda p, k=key: p["jitter"][k]) for key in ("path", *JITTER_JOINTS)},
    }


def planted_ok(share, band):
    """SC-003: within 10 percentage points of the pace's expected share."""
    return share is None or abs(share - EXPECTED_PLANTED[band]) <= 0.10
