"""Build of each player from the body model (helper module): shoulder and hip width, lengths of thigh, shank, trunk and arms.

A player's height comes from the measurement in the image (tools/scene_positions.py), the proportions so far from a single template
(pose_limits.SHARE). But every player is built differently and has a different width. tools/veo_body.py delivers 70 points per frame; their distances are independent of
the rotation of the body and are thus a measure of the build per frame. Here: distances relative to the body length (thigh + shank + trunk),
median over all frames of the player, then relative to the median of all players. The body model estimates the build from about 100 pixels and tends
towards the average; common distortions (such as adult proportions) drop out by comparing the players with each other, and a few
frames pull the value towards the template.
"""
import numpy as np

from body_pose import (L_ELBOW, L_HIP, L_KNEE, L_ANKLE, L_SHOULDER, L_WRIST, NECK, R_ELBOW, R_HIP, R_KNEE, R_ANKLE, R_SHOULDER,
                       R_WRIST)

PARTS = ("shoulder", "hip", "thigh", "shank", "torso", "upperArm", "foreArm")
MIN_ROWS = 15        # frames from which a player contributes to the reference value (median of all players)
MIN_BOX = 60.0       # pixels of box height: below this the build is not recognisable in the image
SHRINK = 40.0        # frames: this many frames weigh as much as the template (n / (n + SHRINK) share of the measurement)
WIDTH_RANGE = (0.85, 1.2)    # factor on shoulder and hip width
LENGTH_RANGE = (0.93, 1.07)  # factor on bone lengths


def _ratios(kp: np.ndarray) -> np.ndarray:
    """(n, 70, 3) -> (n, 7): PARTS, each divided by the body length (thigh + shank + trunk)."""
    d = lambda a, b: np.linalg.norm(kp[:, a] - kp[:, b], axis=1)
    mean = lambda a, b: (a + b) / 2
    pelvis = (kp[:, L_HIP] + kp[:, R_HIP]) / 2
    thigh = mean(d(L_HIP, L_KNEE), d(R_HIP, R_KNEE))
    shank = mean(d(L_KNEE, L_ANKLE), d(R_KNEE, R_ANKLE))
    torso = np.linalg.norm(kp[:, NECK] - pelvis, axis=1)
    length = thigh + shank + torso
    parts = np.stack([d(L_SHOULDER, R_SHOULDER), d(L_HIP, R_HIP), thigh, shank, torso,
                      mean(d(L_SHOULDER, L_ELBOW), d(R_SHOULDER, R_ELBOW)), mean(d(L_ELBOW, L_WRIST), d(R_ELBOW, R_WRIST))], axis=1)
    return parts / np.maximum(length, 1e-6)[:, None]


def measure(body: dict, min_box=MIN_BOX) -> dict:
    """Build per player: {identifier: {"rows": n, PARTS...: factor against the average of all players (1 = average)}}.
    body: content of veo_body.py with ids. Players without usable frames are missing from the result."""
    if not len(body["player"]):
        return {}
    kp = np.asarray(body["kp3d"], float)
    ratio = _ratios(kp)
    box_h = body["box"][:, 3] - body["box"][:, 1]
    ok = (box_h >= min_box) & np.isfinite(ratio).all(axis=1) & (ratio > 0.02).all(axis=1) & (ratio < 1.2).all(axis=1)
    per, ids = {}, list(body["ids"])
    for p in np.unique(body["player"]):
        rows = ok & (body["player"] == p)
        if rows.any():
            per[ids[p]] = (np.median(ratio[rows], axis=0), int(rows.sum()))
    solid = [r for r, n in per.values() if n >= MIN_ROWS]
    if not solid:
        return {}
    population = np.median(solid, axis=0)
    out = {}
    for pid, (r, n) in per.items():
        weight = n / (n + SHRINK)
        dev = 1 + weight * (r / population - 1)
        build = {"rows": n}
        for i, name in enumerate(PARTS):
            lo, hi = WIDTH_RANGE if name in ("shoulder", "hip") else LENGTH_RANGE
            build[name] = float(np.clip(dev[i], lo, hi))
        out[pid] = build
    return out


def apply(lengths: dict, build: dict | None) -> dict:
    """Bone lengths (pose_limits.bone_lengths) with the player's build. The body height (thigh + shank + trunk) stays the measured one:
    whatever one part is longer is taken off the others. Unchanged without a build."""
    if not build:
        return lengths
    out = dict(lengths)
    chain = [("lKnee", "rKnee", "thigh"), ("lAnkle", "rAnkle", "shank"), ("neck", None, "torso")]
    before = sum(lengths[a] for a, _, _ in chain)
    after = sum(lengths[a] * build[part] for a, _, part in chain)
    keep = before / after if after > 0 else 1.0
    for a, b, part in chain:
        for name in (a, b):
            if name:
                out[name] = lengths[name] * build[part] * keep
    for sides, part in ((("lShoulder", "rShoulder"), "shoulder"), (("lHip", "rHip"), "hip"), (("lElbow", "rElbow"), "upperArm"), (("lWrist", "rWrist"), "foreArm")):
        for name in sides:
            out[name] = lengths[name] * build[part]
    return out
