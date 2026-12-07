"""Gait numbers of a stored motion (helper module of tools/motion_report.py, 023 US1, research R7).

Per moving player, from `poses/` and `tracks.bin` (joints grounded: z is the height above the grass, x and y relative to the ground
position):

- plantedShare: share of the frames in a pace band in which each foot stands (the pipeline's own rule, foot_planting.stance). A jogging
  person has each foot down about 35-40 % of the time, a walking one about 60 %.
- slip: median speed over the grass of a standing ankle while the body moves faster than 1 m/s (m/s).
- contactSlip: median speed over the grass of a standing foot's lowest point (heel or toe) from one frame to the next, both frames
  standing, while it is within CONTACT of the grass and the body moves faster than 1 m/s (m/s): a foot that rolls over heel and toe
  stands still at its contact point, one that turns about the ankle slides it (027 US3, SC-011). A swinging toe near the grass just
  after push-off and before landing, and the foot's speed as it arrives, are no gliding and do not count.
- steps: from one foot's touch-down to the next touch-down of either foot. Per step: the pace band, the bounce (peak to peak of the pelvis
  above the lowest foot point) and the phase of its extreme within the touching foot's stance (runners' lowest point, walkers' highest;
  0.5 = mid-stance).
- cadence: a step agrees when the distance between its two footprints (the ankles' ground points at touch-down) divided by its duration is
  within 15 % of the pace: steps then carry the body. With gliding feet the footprints do not advance with the body.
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
# The four bands of the published gait norms (feature 027, specs/027-natural-body/research.md R5); BANDS stays for the 023 numbers.
BANDS4 = (("walk", 1.0, 2.0), ("jog", 2.0, 3.5), ("run", 3.5, 5.5), ("sprint", 5.5, np.inf))
EXPECTED_PLANTED = {"walk": 0.60, "jog": 0.38, "sprint": 0.27}     # share of the time a foot is down (general gait figures)
BOUNCE_RANGE = {"walk": (0.01, 0.04), "run": (0.04, 0.09)}           # m peak to peak (SC-002); "run" = faster than RUN_PACE
RUN_PACE = 3.0          # m/s: from here a step counts as running for the bounce and its phase
MOVING = 1.0            # m/s: below this nothing is measured as gait
MIN_STEPS = 4           # a band with fewer steps gives null
AGREE = 0.15            # cadence: share of the pace a step may be off
CONTACT = 0.03          # m: a heel or toe this close to the grass touches it (contactSlip)
MIDDLE = (1 / 3, 2 / 3)  # the middle third of the stance
JITTER_JOINTS = {"knee": ("lKnee", "rKnee"), "ankle": ("lAnkle", "rAnkle"), "elbow": ("lElbow", "rElbow"), "hand": ("lWrist", "rWrist")}


def _r(x, digits=3):
    return None if x is None or not np.isfinite(x) else round(float(x), digits)


def band_of(pace, bands=BANDS):
    for name, lo, hi in bands:
        if lo <= pace < hi:
            return name
    return None


def band4_of(pace):
    """Speed band of the published gait norms (BANDS4)."""
    return band_of(pace, BANDS4)


def stances(world, pos, present, fps, I):
    """Pace (T,) and standing feet {side: bool (T,)} of one player (world joints (T, 20, 3), ground positions (T, 2))."""
    pace = np.full(len(pos), np.nan)
    stand = {side: np.zeros(len(pos), bool) for side in "lr"}
    for a, b in segments(present, 8):
        pace[a:b] = foot_planting.body_pace(pos[a:b], fps)
        for side in "lr":
            stand[side][a:b] = foot_planting.stance(world[a:b], pos[a:b], fps, side)
    return pace, stand


def touchdowns(stand):
    """Stances of both feet as (first frame, end, side), in time order."""
    return sorted((a, b, side) for side in "lr" for a, b in segments(stand[side], 1))


def _jitter(points):
    """RMS (cm per frame) of the second difference of a (T, k) series over its present stretches; None without one."""
    values = []
    for a, b in segments(~np.isnan(points[:, 0]), 3):
        values.append(np.linalg.norm(np.diff(points[a:b], n=2, axis=0), axis=1))
    if not values:
        return None
    v = np.concatenate(values)
    return float(np.sqrt(np.mean(v ** 2)) * 100)


def player_gait(joints, pos, fps, I):
    """Gait numbers of one player. joints (T, 20, 3) grounded, pos (T, 2) ground position; NaN where absent. I: joint name -> index."""
    present = ~np.isnan(pos[:, 0]) & ~np.isnan(joints[:, 0, 0])
    world = joints.copy()
    world[:, :, :2] += pos[:, None, :]
    pace, stand = stances(world, pos, present, fps, I)
    bands = np.array([band_of(p) if np.isfinite(p) else None for p in pace], dtype=object)
    downs = touchdowns(stand)   # touch-downs: the first frame of each stance
    steps = []
    for (t0, end0, side), (t1, _, side1) in zip(downs[:-1], downs[1:]):
        if t1 - t0 < 2 or not present[t0:t1].all() or not np.isfinite(pace[t0]) or pace[t0] < MOVING:
            continue
        span = slice(t0, t1)
        feet = world[span][:, [I["lHeel"], I["rHeel"], I["lToe"], I["rToe"]], 2].min(axis=1)
        height = world[span, I["pelvis"], 2] - feet
        step_pace = float(np.mean(pace[span]))
        running = step_pace >= RUN_PACE
        stance_span = slice(t0, end0)
        stance_feet = world[stance_span][:, [I["lHeel"], I["rHeel"], I["lToe"], I["rToe"]], 2].min(axis=1)
        stance_height = world[stance_span, I["pelvis"], 2] - stance_feet
        stance = max(1, end0 - t0)
        extreme = int(np.argmin(stance_height) if running else np.argmax(stance_height))
        here = world[t0, I[side + "Ankle"], :2]
        there = world[t1, I[side1 + "Ankle"], :2]
        carried = float(np.linalg.norm(there - here) * fps / (t1 - t0))
        steps.append({"band": band_of(step_pace), "running": running, "walking": step_pace < 2.0,
                      "bounce": float(np.ptp(height)), "phase": (extreme + 0.5) / stance,
                      "agrees": abs(carried - step_pace) <= AGREE * step_pace})

    planted, bounce, in_range = {}, {}, {}
    for name, _, _ in BANDS:
        frames = (bands == name) & present
        planted[name] = {side: _r(stand[side][frames].mean()) for side in "lr"} if frames.any() else {"l": None, "r": None}
        band_steps = [s for s in steps if s["band"] == name]
        bounce[name] = _r(np.median([s["bounce"] for s in band_steps])) if len(band_steps) >= MIN_STEPS else None
        in_range[name] = _r(np.mean([BOUNCE_RANGE["run" if s["running"] else "walk"][0] <= s["bounce"] <=
                                    BOUNCE_RANGE["run" if s["running"] else "walk"][1] for s in band_steps])) if len(band_steps) >= MIN_STEPS else None
    moving = present & (np.nan_to_num(pace) >= MOVING)
    slips = []
    for side in "lr":
        ankle = world[:, I[side + "Ankle"], :2]
        speed = np.full(len(pos), np.nan)
        for a, b in segments(present, 3):
            speed[a:b] = foot_planting._speed(ankle[a:b], fps)
        slips.append(speed[stand[side] & moving])
    slip = np.concatenate(slips)
    touches = []
    for side in "lr":
        feet = world[:, [I[side + "Heel"], I[side + "Toe"]]]
        lowest = np.argmin(np.nan_to_num(feet[:-1, :, 2], nan=np.inf), axis=1)
        rows = np.arange(len(pos) - 1)
        # the lowest point's own way to the next frame, both frames standing: a foot arriving at swing speed is no gliding, and a
        # flat foot's lowest point may switch between heel and toe
        way = np.linalg.norm(feet[1:, :, :2] - feet[:-1, :, :2], axis=2)[rows, lowest] * fps
        held = stand[side][:-1] & stand[side][1:] & present[:-1] & present[1:] & moving[:-1]
        touches.append(way[held & (feet[:-1][rows, lowest, 2] <= CONTACT)])
    touch = np.concatenate(touches)
    phase = {}
    for kind, is_running in (("walk", False), ("run", True)):
        phases = [s["phase"] for s in steps if s["running"] == is_running]
        phase[kind] = _r(np.median(phases)) if phases else None

    def joint_jitter(names):
        values = [_jitter(np.where(present[:, None], world[:, I[j]], np.nan)) for j in names]
        values = [value for value in values if value is not None]
        return _r(np.mean(values), 2) if values else None
    return {
        "steps": len(steps),
        "moving": bool(moving.any()),
        "plantedShare": planted,
        "slip": _r(np.median(slip)) if slip.size else None,
        "contactSlip": _r(np.median(touch)) if touch.size else None,
        "bounce": {**bounce, "phase": phase, "inRange": in_range},
        "cadence": {"within15": _r(np.mean([s["agrees"] for s in steps])) if steps else None},
        "jitter": {"path": _r(_jitter(np.where(present[:, None], pos, np.nan)), 2),
                   **{k: joint_jitter(names) for k, names in JITTER_JOINTS.items()}},
    }


def scene_gait(players: dict) -> dict:
    """Scene medians of the per-player numbers (players with at least one value)."""
    def med(get):
        v = [x for p in players.values() if (x := get(p)) is not None]
        return _r(np.median(v)) if v else None

    return {
        "plantedShare": {name: {side: med(lambda p, n=name, s=side: p["plantedShare"][n][s]) for side in "lr"}
                         for name, _, _ in BANDS},
        "slip": med(lambda p: p["slip"]),
        "contactSlip": med(lambda p: p["contactSlip"]),
        "bounce": {**{key: med(lambda p, k=key: p["bounce"][k]) for key in ("walk", "jog", "sprint")},
                   "phase": {kind: med(lambda p, k=kind: p["bounce"]["phase"][k]) for kind in ("walk", "run")},
                   "inRange": {band: med(lambda p, k=band: p["bounce"]["inRange"][k]) for band, _, _ in BANDS}},
        "cadence": {"within15": med(lambda p: p["cadence"]["within15"])},
        "jitter": {key: med(lambda p, k=key: p["jitter"][k]) for key in ("path", *JITTER_JOINTS)},
    }


def planted_ok(share, band):
    """SC-003: within 10 percentage points of the pace's expected share."""
    return share is None or abs(share - EXPECTED_PLANTED[band]) <= 0.10
