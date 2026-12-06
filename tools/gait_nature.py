"""How natural walking and running are, against published human gait norms (feature 027, specs/027-natural-body/research.md R5).

Per moving player and step (the touch-downs and stances of tools/gait_measure.py), in four speed bands (gait_measure.BANDS4):

- stanceKnee: knee bend of the standing leg at mid-stance (degrees);
- landing: the foot's pitch against the ground at touch-down, + toes up (the largest pitch from two frames before to one after the first
  stance frame: the stance is only seen once the foot is slow, a moment after the heel touched);
- pushOff: ankle plantarflexion at lift-off (the largest from two frames before the stance ends to half a stance after: the stance
  ends when the heel rises, the toe leaves the ground later; at most half the swing, so the next landing does not count);
- swingKnee: the largest knee bend in the swing that follows;
- armSwing: over the stride, the phase of the arms' swing against the legs' (180 = opposite, as in human gait); from the correlation of
  (left wrist - right wrist) and (left ankle - right ankle) along the body's forward. Arms that barely move (under ARM_STILL m) count
  as 0: in step, not swinging. Strides in which the arms do something else are left out (armAction): the ball within ACTION_BALL
  (reaching, shielding, a throw-in) or a hand above its shoulder (an appeal, a header, celebrating);
- armSize: the arms' swing, peak to peak (m), reported only;
- footAlign: at mid-stance, the foot's direction on the ground against the leg's: square to the knee's hinge axis (the hip line where the
  knee is nearly straight), + turned out (degrees); its range is the joint range table's foot turn at a straight knee (research R2);
- trunkLean: forward lean of pelvis -> neck along the direction of travel (degrees), median over the step;
- stepLength: distance of the two footprints over body height; height from the leg (hip to ankle = LEG_SHARE of the height);
- stepRate: steps per minute;
- crouch: per frame, both knees bent beyond the band's CROUCH limit while moving.

Each band and measure gives the median, the published range and the share of steps inside it; bands with fewer than MIN_STEPS steps give
None. The same input gives the same numbers. Tests: tests/test_gait_nature.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gait_measure as gm  # noqa: E402
import joint_angles  # noqa: E402

BANDS = [name for name, _, _ in gm.BANDS4]
MIN_STEPS = 4
ARM_STILL = 0.05        # m peak to peak of the wrists' difference: below this the arms do not swing
LEG_SWING = 0.10        # m peak to peak of the ankles' difference: below this the stride gives no arm phase
STRAIGHT_KNEE = 10.0    # degrees: below this knee bend the hinge axis is taken from the hip line
ACTION_BALL = 1.5       # m: this near the ball the limbs may do something else than walking (kick, control, shielding)
LEG_SHARE = 0.49        # hip to ankle over body height (anthropometry: Drillis & Contini 1966, via Winter 2009)
DEG = 180 / np.pi
# Published ranges per measure and band (lo, hi): research R5 with its sources and marks; armSwing in degrees of phase.
RANGES = {
    "stanceKnee": {"walk": (0, 25), "jog": (25, 50), "run": (25, 50), "sprint": (20, 45)},
    "landing": {"walk": (5, 30), "jog": (-10, 30), "run": (-10, 30), "sprint": (-20, 10)},
    "pushOff": {"walk": (10, 25), "jog": (6, 28), "run": (11, 32), "sprint": (11, 32)},
    "swingKnee": {"walk": (50, 70), "jog": (73, 114), "run": (87, 140), "sprint": (105, 130)},
    "armSwing": {band: (135, 180) for band in BANDS},
    "footAlign": {band: (-10, 25) for band in BANDS},
    "trunkLean": {"walk": (0, 10), "jog": (5, 20), "run": (5, 20), "sprint": (5, 25)},
    "stepRate": {"walk": (90, 130), "jog": (150, 180), "run": (160, 200), "sprint": (200, 290)},
    "stepLength": {"walk": (0.35, 0.50), "jog": (0.50, 0.70), "run": (0.65, 0.95), "sprint": (0.95, 1.25)},
}
MEASURES = tuple(RANGES)
CROUCH = {"walk": 30, "jog": 55, "run": 55, "sprint": 55}   # degrees: both knees beyond this while moving (research R5)


def _r(x, digits=3):
    return None if x is None or not np.isfinite(x) else round(float(x), digits)


def _window(values, a, b):
    """Largest finite value of values[a:b] (clipped to the array), NaN without one."""
    part = values[max(a, 0):min(b, len(values))]
    part = part[np.isfinite(part)]
    return float(part.max()) if part.size else np.nan


def _arm_phase(world, fwd, I, a, b):
    """Phase (degrees) of the arms against the legs over frames a:b, and the arms' swing (m); (NaN, NaN) where the legs do not swing."""
    span = slice(a, b)
    f = fwd[span]
    arms = ((world[span, I["lWrist"]] - world[span, I["rWrist"]]) * f).sum(axis=1)
    legs = ((world[span, I["lAnkle"]] - world[span, I["rAnkle"]]) * f).sum(axis=1)
    if b - a < 4 or not np.isfinite(arms).all() or not np.isfinite(legs).all() or np.ptp(legs) < LEG_SWING:
        return np.nan, np.nan
    size = float(np.ptp(arms))
    if size < ARM_STILL:
        return 0.0, size
    c = np.corrcoef(arms, legs)[0, 1]
    return float(np.degrees(np.arccos(np.clip(c, -1, 1)))), size


def foot_align(world, I, side):
    """Turn (T,) degrees of the foot on the ground against the leg's direction, + out: the leg's direction lies square to the knee's
    hinge axis (thigh x shank), or to the hip line where the knee bends less than STRAIGHT_KNEE."""
    hip, knee, ankle = (world[:, I[side + n]] for n in ("Hip", "Knee", "Ankle"))
    thigh, shank = knee - hip, ankle - knee
    with np.errstate(invalid="ignore", divide="ignore"):
        axis = np.cross(thigh, shank)
        bent = np.linalg.norm(axis, axis=1) / (np.linalg.norm(thigh, axis=1) * np.linalg.norm(shank, axis=1)) > np.sin(np.radians(STRAIGHT_KNEE))
        hips = world[:, I["lHip"]] - world[:, I["rHip"]]
        axis = np.where(bent[:, None], axis * np.sign((axis * hips).sum(axis=1, keepdims=True)), hips)[:, :2]   # points to the body's left
        leg = np.column_stack([axis[:, 1], -axis[:, 0]])                                                         # left turned to forward
        foot = (world[:, I[side + "Toe"]] - world[:, I[side + "Heel"]])[:, :2]
        turn = np.degrees(np.arctan2(leg[:, 0] * foot[:, 1] - leg[:, 1] * foot[:, 0], (leg * foot).sum(axis=1)))   # + to the left
    return turn if side == "l" else -turn


def arm_action(world, pos, I, ball=None):
    """Frames (T,) in which the arms may do something else than swing with the gait: the ball (T, 2) within ACTION_BALL, or a wrist
    above its shoulder."""
    with np.errstate(invalid="ignore"):
        busy = (world[:, I["lWrist"], 2] > world[:, I["lShoulder"], 2]) | (world[:, I["rWrist"], 2] > world[:, I["rShoulder"], 2])
        if ball is not None:
            busy |= np.linalg.norm(ball - pos, axis=1) < ACTION_BALL
    return busy


def player_nature(world, pos, fps, I, angles=None, ball=None):
    """Steps and crouch frames of one player: world joints (T, 20, 3) on the pitch, ground positions (T, 2); NaN where absent; ball (T, 2)
    ball positions or None.

    Returns {"steps": [{"band", "frames": (t0, t1), measure: value}], "crouch": bool (T,), "moving": {band: bool (T,)}}."""
    present = ~np.isnan(pos[:, 0]) & ~np.isnan(world[:, 0, 0])
    ang = angles if angles is not None else joint_angles.angles(world)
    pace, stand = gm.stances(world, pos, present, fps, I)
    bands = np.array([gm.band4_of(p) if np.isfinite(p) else None for p in pace], dtype=object)
    up, left, fwd, _, _ = joint_angles.frames(world)
    heel, toe = {s: world[:, I[s + "Heel"]] for s in "lr"}, {s: world[:, I[s + "Toe"]] for s in "lr"}
    with np.errstate(invalid="ignore", divide="ignore"):
        pitch = {s: np.degrees(np.arcsin(np.clip((toe[s] - heel[s])[:, 2] / np.linalg.norm(toe[s] - heel[s], axis=1), -1, 1))) for s in "lr"}
    plantar = {s: ang[f"ankle.plantarflexion.{s}"] - ang[f"ankle.dorsiflexion.{s}"] for s in "lr"}
    knee = {s: ang[f"knee.flexion.{s}"] for s in "lr"}
    leg = np.nanmedian(np.linalg.norm(world[:, I["lKnee"]] - world[:, I["lHip"]], axis=1)
                       + np.linalg.norm(world[:, I["lAnkle"]] - world[:, I["lKnee"]], axis=1)) if present.any() else np.nan
    height = leg / LEG_SHARE if np.isfinite(leg) and leg > 0 else np.nan
    heading = np.gradient(np.where(present[:, None], pos, np.nan), axis=0) if len(pos) > 1 else np.zeros_like(pos)
    trunk = world[:, I["neck"]] - world[:, I["pelvis"]]
    with np.errstate(invalid="ignore", divide="ignore"):
        hd = heading / np.linalg.norm(heading, axis=1, keepdims=True)
        lean = np.degrees(np.arctan2((trunk[:, :2] * hd).sum(axis=1), trunk[:, 2]))
    busy = arm_action(world, pos, I, ball)
    align = {s: foot_align(world, I, s) for s in "lr"}
    downs = gm.touchdowns(stand)
    by_side = {s: [d for d in downs if d[2] == s] for s in "lr"}
    steps = []
    for (t0, end0, side), (t1, _, side1) in zip(downs[:-1], downs[1:]):
        if t1 - t0 < 2 or not present[t0:t1].all() or not np.isfinite(pace[t0]) or pace[t0] < gm.MOVING:
            continue
        band = gm.band4_of(float(np.mean(pace[t0:t1])))
        if band is None:
            continue
        same = [d for d in by_side[side] if d[0] > t0]
        t2 = same[0][0] if same else None
        mid = t0 + (end0 - t0) // 2
        step = {"band": band, "frames": (int(t0), int(t1)),
                "stanceKnee": knee[side][mid],
                "landing": _window(pitch[side], t0 - 2, t0 + 2),
                "pushOff": _window(plantar[side], end0 - 2, end0 + min(max(2, (end0 - t0) // 2), max(1, ((t2 or len(pos)) - end0) // 2))),
                "swingKnee": _window(knee[side], end0, t2) if t2 is not None and present[end0:t2].all() else np.nan,
                "footAlign": float(align[side][mid]),
                "trunkLean": float(np.nanmedian(lean[t0:t1])) if np.isfinite(lean[t0:t1]).any() else np.nan,
                "stepLength": (float(np.linalg.norm(world[t1, I[side1 + "Ankle"], :2] - world[t0, I[side + "Ankle"], :2]) / height)
                               if np.isfinite(height) and height > 0 else np.nan),
                "stepRate": 60.0 * fps / (t1 - t0)}
        phase, size = _arm_phase(world, fwd, I, t0, t2) if t2 is not None and present[t0:t2].all() else (np.nan, np.nan)
        step["armAction"] = bool(t2 is not None and busy[t0:t2].any())
        step["armSwing"], step["armSize"] = (np.nan, np.nan) if step["armAction"] else (phase, size)
        steps.append(step)
    moving = {band: present & (bands == band) & (np.nan_to_num(pace) >= gm.MOVING) for band in BANDS}
    crouch = np.zeros(len(pos), bool)
    for band in BANDS:
        with np.errstate(invalid="ignore"):
            crouch |= moving[band] & (knee["l"] > CROUCH[band]) & (knee["r"] > CROUCH[band])
    return {"steps": steps, "crouch": crouch, "moving": moving}


def inside(measure, band, value):
    lo, hi = RANGES[measure][band]
    return bool(np.isfinite(value) and lo <= value <= hi)


def bands_summary(steps, crouch_frames, moving_frames) -> dict:
    """Per band: steps, and per measure n, median, range and share inside (None below MIN_STEPS); crouch frames and share."""
    out = {}
    for band in BANDS:
        mine = [s for s in steps if s["band"] == band]
        entry = {"steps": len(mine)}
        for m in MEASURES:
            values = np.array([s[m] for s in mine if np.isfinite(s[m])])
            if len(values) < MIN_STEPS:
                entry[m] = None
                continue
            entry[m] = {"n": int(len(values)), "median": _r(np.median(values), 2), "range": list(RANGES[m][band]),
                        "inside": float(np.mean([inside(m, band, v) for v in values]))}
        frames = int(moving_frames.get(band, 0))
        entry["crouch"] = {"frames": int(crouch_frames.get(band, 0)), "moving": frames,
                           "share": crouch_frames.get(band, 0) / frames if frames else None}
        out[band] = entry
    return out


def scene_nature(world, ground, present, fps, I, ball=None):
    """Gait naturalness of a scene: world joints (T, P, 20, 3), ground positions (T, P, 2), present (T, P); ball (T, 2) or None.

    Returns {"players": {p: player_nature}, "bands": bands_summary over all players, "crouch": overall share of moving frames}."""
    players = {}
    player_bands = {}
    crouch_frames, moving_frames = {b: 0 for b in BANDS}, {b: 0 for b in BANDS}
    steps = []
    for p in range(world.shape[1]):
        if present[:, p].sum() < 2 * fps:
            continue
        w = np.where(present[:, p, None, None], world[:, p], np.nan)
        g = np.where(present[:, p, None], ground[:, p], np.nan)
        res = player_nature(w, g, fps, I, ball=ball)
        if not res["steps"] and not any(m.any() for m in res["moving"].values()):
            continue
        players[p] = res
        player_moving = {b: int(m.sum()) for b, m in res["moving"].items()}
        player_crouch = {b: int((res["crouch"] & m).sum()) for b, m in res["moving"].items()}
        player_bands[p] = bands_summary(res["steps"], player_crouch, player_moving)
        steps += [{**s, "player": p} for s in res["steps"]]
        for band, m in res["moving"].items():
            moving_frames[band] += int(m.sum())
            crouch_frames[band] += int((res["crouch"] & m).sum())
    total = sum(moving_frames.values())
    return {"players": players, "playerBands": player_bands, "steps": steps,
            "bands": bands_summary(steps, crouch_frames, moving_frames),
            "crouch": sum(crouch_frames.values()) / total if total else None, "movingFrames": total}


def failing(bands) -> list:
    """(band, measure) whose share inside is below SC-003 / SC-005's 90 %."""
    fixed_by_video = {"stepRate", "stepLength"}
    return [(band, m) for band, entry in bands.items() for m in MEASURES
            if m not in fixed_by_video and entry[m] is not None and entry[m]["inside"] < 0.9]


def rules(nature, shape):
    """The motion check's rules "Crouch" and "Gait range" (contract naturalness-report): bool (T, P), value (T, P), label (T, P) each.

    Crouch: the crouched moving frames, counted when the scene's crouch share is above 5 % (SC-004). Gait range: the frames of steps outside
    the range of a measure and band that has more than 10 % of its steps outside (SC-003, SC-005); the value is the distance outside in
    widths of the range, the label names the first failing measure of the step."""
    crouch = np.zeros(shape, bool)
    gait = np.zeros(shape, bool)
    value = np.zeros(shape)
    label = np.full(shape, "", dtype=object)
    if nature["crouch"] is not None and nature["crouch"] > 0.05:
        for p, res in nature["players"].items():
            crouch[:, p] = res["crouch"]
    bad = set(failing(nature["bands"]))
    for s in nature["steps"]:
        for m in MEASURES:
            if (s["band"], m) in bad and np.isfinite(s[m]) and not inside(m, s["band"], s[m]):
                a, b = s["frames"]
                lo, hi = RANGES[m][s["band"]]
                p = s["player"]
                if not gait[a, p]:      # the first failing measure of the step names it
                    label[a:b, p] = f"{m} {s['band']} {s[m]:.2f} not in {lo}-{hi}"
                gait[a:b, p] = True
                value[a:b, p] = np.maximum(value[a:b, p], max(lo - s[m], s[m] - hi) / (hi - lo))   # in widths of the range
    return crouch, gait, value, label
