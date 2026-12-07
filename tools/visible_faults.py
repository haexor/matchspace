"""Faults the owner saw in the US1 clips that the earlier rules missed (feature 027 T025b, specs/027-natural-body/checks.md "Owner clips").

- Legs crossed: while moving at walking pace or faster, the left ankle lies more than CROSS to the right of the right ankle (the trunk's
  left axis, tools/joint_angles.frames); the legs pass through each other or step over. Value: how far, in cm.
- Arm in shirt: a forearm or hand lies in the visible trunk, which is the body model (tools/body_model.py) plus the garment over it
  (COVER, the distance and thickness of tools/template_garments.py). The 026 rule "Body part in body part" measures against the bare
  body with 1 cm tolerance, so an arm touching the belly passed although it disappears in the shirt. Value: depth into the shirt in cm.
- Gliding: the feet slide over the grass instead of carrying the body (tools/gait_measure.py, the measures of feature 023): a player's
  standing feet slip more than SLIP (median, the 023 target), or, in a pace band the player spends at least a second in, a foot stands
  more than 10 percentage points less or more of the time than the general gait figure (EXPECTED_PLANTED: walking 60 %, jogging 38 %,
  sprinting 27 %). The player's moving frames (slip) or the frames in that band count. Value: the slip in cm/s or the gap in percentage
  points, whichever is larger.
- Leg sideways: seen from above the legs swing sideways instead of forward (the owner on the US3 clips): while moving, a thigh stands
  more than SPREAD out to the side or in across the body, or a knee bent more than BENT bends in a plane turned more than PLANE from the
  trunk's forward plane. Value: the larger excess in degrees (thigh angle or plane turn).

`rules(...)` returns {rule: (found (T, P) bool, value (T, P), label (T, P) or None)} for tools/check_motion.py; `counts(...)` the shares
for the motion report. Tests: tests/test_visible_faults.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import body_model  # noqa: E402
import gait_measure as gm  # noqa: E402
import joint_angles  # noqa: E402
import json  # noqa: E402
import self_collision  # noqa: E402

RULES = ("Legs crossed", "Arm in shirt", "Gliding", "Leg sideways")
CROSS = 0.05                     # m: ankles crossed by more than this
SPREAD = 20.0                    # degrees a moving thigh stands out to the side or in across (running and walking: within about ±10°)
PLANE = 30.0                     # degrees a bent knee's plane turns away from the trunk's forward plane
BENT = 25.0                      # degrees of knee bend from which the plane is defined
SLIP = 0.05                      # m/s: median slip of standing feet (specs/023-gait-and-contact SC-003)
# The garment over each trunk part at template scale (m): its distance from the skin plus its thickness (tools/template_garments.py PAD and
# THICKNESS; tests/test_visible_faults.py reads them from there). The shirt covers chest and waist, the shorts the pelvis.
SHIRT = 0.02 + 0.003
SHORTS = 0.011 + 0.003
COVER = {"trunk.chest": SHIRT, "trunk.waist": SHIRT, "trunk.pelvis": SHORTS}
ARM_PARTS = ("foreArm.l", "foreArm.r", "hand.l", "hand.r")


def legs_crossed(joints, moving):
    """Crossed legs: joints (T, P, 20, 3) or (T, 20, 3), moving bool of the same leading shape. Returns (found, cm)."""
    from synth_poses import I
    _, left, _, _, _ = joint_angles.frames(joints)
    gap = ((joints[..., I["lAnkle"], :] - joints[..., I["rAnkle"], :]) * left).sum(axis=-1)
    with np.errstate(invalid="ignore"):
        cross = np.where(np.isfinite(gap), -gap, 0.0)
        return moving & (cross > CROSS), np.maximum(cross, 0.0) * 100


def leg_sideways(joints, moving):
    """Legs swinging sideways: joints (T, P, 20, 3) or (T, 20, 3), moving bool of the same leading shape. Returns (found, degrees,
    label)."""
    from synth_poses import I
    up, left, fwd, _, _ = joint_angles.frames(joints)
    worst = np.zeros(moving.shape)
    label = np.full(moving.shape, "", dtype=object)
    with np.errstate(invalid="ignore", divide="ignore"):
        for side, sign in (("l", 1.0), ("r", -1.0)):
            hip, knee, ankle = (joints[..., I[side + n], :] for n in ("Hip", "Knee", "Ankle"))
            t = knee - hip
            t = t / np.linalg.norm(t, axis=-1, keepdims=True)
            sk = ankle - knee
            sk = sk / np.linalg.norm(sk, axis=-1, keepdims=True)
            spread = np.degrees(np.arcsin(np.clip(np.abs((t * left).sum(-1)), 0, 1)))
            spread = np.nan_to_num(spread)
            hinge = np.cross(t, sk)
            hinge = hinge / np.linalg.norm(hinge, axis=-1, keepdims=True)
            bent = np.degrees(np.arccos(np.clip((t * sk).sum(-1), -1, 1)))
            plane_alignment = np.clip(np.abs((hinge * left).sum(-1)), 0, 1)
            turn = np.where(np.nan_to_num(bent) > BENT, np.degrees(np.arccos(plane_alignment)), 0.0)
            turn = np.nan_to_num(turn)
            for value, limit, what in ((spread, SPREAD, "thigh out"), (turn, PLANE, "knee plane")):
                excess = value - limit
                take = moving & (excess > 0) & (excess > worst)
                worst = np.where(take, excess, worst)
                label = np.where(take, f"{side} {what}", label)
    return moving & (worst > 0), worst, label


def arm_depths(model, joints, k):
    """Depth (m) of each forearm and hand in the visible trunk per frame: {"foreArm.r/trunk.waist": (T,)}; positive = inside the shirt."""
    placed = body_model.place(model, joints, k)
    names = placed.names
    pairs, keys, cover = [], [], []
    for a in ARM_PARTS:
        for b, c in COVER.items():
            if a in names and b in names:
                pairs.append((names.index(a), names.index(b)))
                keys.append(f"{a}/{b}")
                cover.append(c * k)
    if not pairs:
        return {}
    depth = body_model.depths(placed, pairs) + np.array(cover)[None, :]
    return {key: depth[:, i] for i, key in enumerate(keys)}


def arm_in_shirt(meta, players, joints, present, presets, fit_joints=None, tolerance=self_collision.TOLERANCE):
    """(found, depth cm, label) per frame and player; players without a body model stay unchecked (False, NaN)."""
    T, P = present.shape
    found, value = np.zeros((T, P), bool), np.full((T, P), np.nan)
    label = np.full((T, P), "", dtype=object)
    for p, entity in enumerate(players):
        model = body_model.load(presets, body_model.preset_of(meta, entity, presets))
        here = np.flatnonzero(present[:, p])
        if model is None or not len(here):
            continue
        j = joints[here, p]
        fit = fit_joints[p] if fit_joints is not None else j[0]
        depth = arm_depths(model, j, body_model.scale(model, fit[None]))
        if not depth:
            continue
        keys = list(depth)
        stack = np.stack([depth[key] for key in keys], axis=1)
        worst = stack.argmax(axis=1)
        deepest = stack.max(axis=1)
        value[here, p] = deepest * 100
        over = deepest > tolerance
        found[here[over], p] = True
        label[here[over], p] = [keys[w] for w in worst[over]]
    return found, value, label


def gliding(world, xy, here, fps, I):
    """(found, gap in percentage points, label "band side") per frame and player from gait_measure's planted shares."""
    T, P = here.shape
    found, value = np.zeros((T, P), bool), np.zeros((T, P))
    label = np.full((T, P), "", dtype=object)
    for p in range(P):
        if not here[:, p].any():
            continue
        pos = np.where(here[:, p, None], xy[:, p], np.nan)
        grounded = np.where(here[:, p, None, None], world[:, p], np.nan)
        gait = gm.player_gait(grounded, pos, fps, I)
        present = ~np.isnan(pos[:, 0])
        pace, _ = gm.stances(np.where(present[:, None, None], grounded + np.pad(pos, ((0, 0), (0, 1)))[:, None, :], np.nan),
                             pos, present, fps, I)
        bands = np.array([gm.band_of(v) if np.isfinite(v) else None for v in pace], dtype=object)
        if gait["slip"] is not None and gait["slip"] > SLIP:
            frames = here[:, p] & (np.nan_to_num(pace) >= gm.MOVING)
            found[frames, p] = True
            value[frames, p] = gait["slip"] * 100
            label[frames, p] = f"slip {gait['slip']:.2f} m/s (at most {SLIP:.2f})"
        for band, share in gait["plantedShare"].items():
            frames = (bands == band) & here[:, p]
            gaps = {s: abs(v - gm.EXPECTED_PLANTED[band]) for s, v in share.items() if v is not None}
            if frames.sum() < fps or not gaps:
                continue
            side, gap = max(gaps.items(), key=lambda kv: kv[1])
            if gap <= 0.10:
                continue
            frames &= value[:, p] < gap * 100
            found[frames, p] = True
            value[frames, p] = gap * 100
            label[frames, p] = f"{band} {side} {share[side]:.0%} (about {gm.EXPECTED_PLANTED[band]:.0%})"
    return found, value, label


def rules(meta, players, joints, xy, here, fps, I, presets, fit_joints=None):
    """{rule: (found, value, label)} of the faults; joints grounded (T, P, 20, 3), xy ground positions (T, P, 2)."""
    with np.errstate(invalid="ignore"):
        step = np.linalg.norm(np.gradient(np.where(here[..., None], xy, np.nan), axis=0), axis=2) * fps
    moving = here & (np.nan_to_num(step) >= gm.MOVING)
    out = {"Legs crossed": (*legs_crossed(np.where(here[..., None, None], joints, np.nan), moving), None)}
    if presets:
        out["Arm in shirt"] = arm_in_shirt(meta, players, joints, here, presets, fit_joints)
    out["Gliding"] = gliding(joints, xy, here, fps, I)
    out["Leg sideways"] = leg_sideways(np.where(here[..., None, None], joints, np.nan), moving)
    return out


def counts(result) -> dict:
    """Shares of the faults over the present player-frames of a tools/check_motion.check result (information for the report)."""
    here = result["present"]
    shares = {}
    for rule in RULES:
        if rule not in result["found"]:
            continue
        measured = here
        if rule == "Arm in shirt":
            measured = here & np.isfinite(result["values"][rule])
        denominator = int(measured.sum())
        shares[rule] = round(float((result["found"][rule] & measured).sum() / denominator), 4) if denominator else None
    return shares


def scene_shares(folder, ids, grounded, ground, present, fps, I) -> dict:
    """Shares of the faults over the present player-frames of the motion in `folder` (the motion report's section)."""
    meta = json.loads((Path(folder) / "meta.json").read_text())
    by_id = {e["id"]: e for e in meta["entities"]}
    try:
        presets = self_collision.listing()
        fit = self_collision.first_pose_joints(folder, meta)
        order = [e["id"] for e in meta["entities"] if e["kind"] == "player"]
        fit_joints = np.stack([fit[order.index(i)] for i in ids]) if all(i in order for i in ids) else None
    except FileNotFoundError:
        presets, fit_joints = None, None
    joints = np.where(present[..., None, None], grounded, 0.0)
    found = rules(meta, [by_id[i] for i in ids], joints, np.where(present[..., None], ground, 0.0), present, fps, I, presets, fit_joints)
    shares = {}
    for rule, (bad, value, _) in found.items():
        measured = present
        if rule == "Arm in shirt":
            measured = present & np.isfinite(value)
        denominator = int(measured.sum())
        shares[rule] = round(float((bad & measured).sum() / denominator), 4) if denominator else None
    return shares
