#!/usr/bin/env python3
"""Checks a match in the viewer format for movements a human cannot make.

Counted are frames per player in which a rule is violated:

    Speed          faster than 9 m/s (32 km/h)
    Acceleration   acceleration above 9 m/s², averaged over 0.2 s
    Jump           change of position above 0.5 m from one frame to the next
    Bone length    a bone deviates more than 3 % from its usual length
    Ground         a joint lies more than 4 cm below the grass
    Knee           knee pushed forward (hyperextended by more than 15°)
    Hip            thigh more than 130° forwards or 40° backwards, more than 60° abducted or 30° across the midline
    Balance        upright, but the body hangs on average more than 30 cm beside the feet for over 0.6 s
                   (corrected for the lean that acceleration and running a curve require)
    Neck           head bent more than 60° against the torso
    Trunk twist    shoulders twisted more than 60° against the pelvis
    Body turn      pelvis turns faster than 720°/s
    Bone spin      a bone turns faster than 2000°/s
    Body part in body part
                   two parts of the player that may not touch overlap by more than 1 cm (the body model of the player's preset,
                   tools/self_collision.py); the listing names the pair
    Floating       both feet more than 15 cm above the grass for longer than 0.6 s
    Joint range    a joint beyond its human range by more than the tolerance (web/app/lib/scene/joint-ranges.json, tools/joint_ranges.py);
                   the listing below names joint, direction and side
    Crouch         moving with both knees bent beyond the crouch limit of the speed band, counted when the scene is crouched in more
                   than 5 % of its moving frames (tools/gait_nature.py)
    Gait range     steps outside the published range of a gait measure, counted for a measure and band with more than 10 % of its
                   steps outside (tools/gait_nature.py)
    Legs crossed   moving, with the left ankle more than 5 cm right of the right ankle (tools/visible_faults.py)
    Arm in shirt   a forearm or hand more than 1 cm inside the shirt or shorts over the trunk (body model plus garment)
    Gliding        a foot stands more than 10 percentage points less or more of the time than people do at that pace
    Leg sideways   moving, a thigh more than 20° out to the side or in, or a bent knee bending in a plane turned more than 30° from the
                   trunk's forward plane (seen from above the legs swing sideways)

Usage:
    .venv/bin/python tools/check_motion.py MATCH_DIR [START_S END_S] [--listing N] [--presets PRESETS.json]

Prints per rule the number of player frames and the worst spots (player, second) so they can
be looked at in the viewer: ?match=...&t=SECOND&mode=follow&player=PLAYER
"""
import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gait_nature  # noqa: E402
import joint_angles  # noqa: E402
import joint_ranges  # noqa: E402
import self_collision  # noqa: E402
import scene_util  # noqa: E402
from scene_util import unit  # noqa: E402
import track_file  # noqa: E402
import visible_faults  # noqa: E402

DEG = np.pi / 180
MAX_SPEED, MAX_ACCEL, MAX_STEP = 9.0, 9.0, 0.5
RULES = ("Speed", "Acceleration", "Jump", "Bone length", "Ground", "Knee", "Hip", "Neck", "Trunk twist", "Body turn", "Bone spin", "Floating", "Balance", "Body part in body part",
         "Joint range", "Crouch", "Gait range", *visible_faults.RULES)
MASS = (("pelvis", "neck", 0.50), ("head", "head", 0.08), ("lShoulder", "lElbow", 0.027), ("rShoulder", "rElbow", 0.027), ("lElbow", "lWrist", 0.022),
        ("rElbow", "rWrist", 0.022), ("lHip", "lKnee", 0.10), ("rHip", "rKnee", 0.10), ("lKnee", "lAnkle", 0.047), ("rKnee", "rAnkle", 0.047),
        ("lAnkle", "lToe", 0.014), ("rAnkle", "rToe", 0.014))     # body parts: from, to, share of the mass


def angle(a, b):
    return np.arccos(np.clip((unit(a) * unit(b)).sum(axis=-1), -1, 1))


def runs(mask, least):
    """Marks only stretches that are at least least frames long."""
    out = np.zeros_like(mask)
    for a, b in scene_util.segments(mask, least):
        out[a:b] = True
    return out


def average(x, w):
    """Moving average over w frames along time, NaN does not count; NaN where fewer than 60 % are valid."""
    good = ~np.isnan(x)
    kernel = np.ones(w)
    total = np.apply_along_axis(lambda c: scene_util.convolve_same(c, kernel), 0, np.where(good, x, 0.0))
    count = np.apply_along_axis(lambda c: scene_util.convolve_same(c, kernel), 0, good.astype(float))
    return np.where(count >= 0.6 * w, total / np.maximum(count, 1), np.nan)


def _acceleration(world, fps):
    """Acceleration (m/s²) along time of world positions (T, P, 2).

    Every valid stretch of a path is smoothed with the triangular kernel of the two one-second box filters and
    differentiated twice. Its ends are continued with the slope of the last frames, so neither the clip edge nor a
    gap produces an impulse; stretches shorter than three frames stay unknown (NaN)."""
    w = max(int(round(1.0 * fps)) | 1, 3)
    kernel = np.convolve(np.ones(w) / w, np.ones(w) / w)
    radius = (len(kernel) - 1) // 2
    out = np.full(world.shape, np.nan)
    for p in range(world.shape[1]):
        path = world[:, p]
        for a, b in scene_util.segments(np.isfinite(path).all(axis=1), 3):
            seg = path[a:b]
            span = min(max(int(round(0.4 * fps)), 2), len(seg) - 1)
            left = seg[0] - (seg[span] - seg[0]) / span * np.arange(radius, 0, -1)[:, None]
            right = seg[-1] + (seg[-1] - seg[-1 - span]) / span * np.arange(1, radius + 1)[:, None]
            padded = np.concatenate([left, seg, right])
            smooth = np.stack([np.convolve(padded[:, k], kernel, "valid") for k in range(seg.shape[1])], axis=1)
            out[a:b, p] = np.gradient(np.gradient(smooth, axis=0, edge_order=2), axis=0, edge_order=2) * fps * fps
    return out


def balance(j, n, xy, fps):
    """Distance (m) between the point over which the body would be in balance and the centre of the standing feet.

    j: joints (T, P, 20, 3) relative to the ground point, n: name -> index, xy: ground points (T, P, 2).
    The balance point is the centre of mass, shifted by height times acceleration divided by gravitational acceleration
    (whoever accelerates or runs a curve has to lean into it). Returns: (distance, vector feet -> point)."""
    com = sum(share * (j[:, :, n[a]] + j[:, :, n[b]]) / 2 for a, b, share in MASS)
    world = com[..., :2] + xy
    # Acceleration from the path averaged over one second: shorter fluctuations are measurement noise at the accuracy
    # of the positions (about 0.3 m in the viewing direction) and not a sprint.
    acc = _acceleration(world, fps)
    zmp = world - com[..., 2:3] / 9.81 * acc
    feet, weight = np.zeros_like(world), np.zeros(world.shape[:2] + (1,))
    for s in "lr":
        down = (j[:, :, n[s + "Ankle"], 2] < 0.13)[..., None]
        feet += np.where(down, (j[:, :, n[s + "Heel"], :2] + j[:, :, n[s + "Toe"], :2]) / 2 + xy, 0)
        weight += down
    support = np.where(weight > 0, feet / np.maximum(weight, 1), np.nan)
    off = (zmp - support).reshape(len(world), -1)
    off = average(off, max(int(round(0.6 * fps)), 1)).reshape(world.shape)
    upright = j[:, :, n["pelvis"], 2] > 0.55 * np.nanmedian(j[:, :, n["pelvis"], 2], axis=0)
    off = np.where(upright[..., None], off, np.nan)
    return np.linalg.norm(off, axis=2), off


def load(folder, start=None, end=None):
    folder = Path(folder)
    meta = json.loads((folder / "meta.json").read_text())
    fps, frames, entities = meta["fps"], meta["frames"], meta["entities"]
    a = 0 if start is None else int(float(start) * fps)
    b = frames if end is None else min(frames, int(float(end) * fps))
    pos = track_file.read_tracks(folder, meta, a, max(b - a, 0))
    present = ~np.isnan(pos[:, :, 0])
    poses = meta.get("poses")
    joints = None
    if poses:
        names = [j["name"] for j in poses["skeleton"]["joints"]]
        slots = [i for i, e in enumerate(entities) if e["kind"] == "player"]
        block = poses["chunkFrames"]
        parts = []
        for k in range(a // block, (b - 1) // block + 1):
            raw = np.fromfile(folder / poses["path"].format(chunk=f"{k:03d}"), "<i2").reshape(-1, len(slots), len(names), 3)
            parts.append(raw[max(a - k * block, 0):b - k * block])
        raw = np.concatenate(parts)
        present[:, slots] &= (raw != poses["missing"]).all(axis=(2, 3))
        joints = (raw.astype(np.float32) * poses["scale"], names, slots, poses["skeleton"]["bones"])
    return meta, a, pos, present, joints


def body_rule(meta, players, joints, present, presets, fit_joints=None):
    """The body collision rule: violations, depths in cm, labels, skipped players and measured player-frame count."""
    if not presets:
        return None
    report, deepest, pairs = self_collision.measure_joints(meta, players, joints, present, presets, fit_joints=fit_joints)
    with np.errstate(invalid="ignore"):
        return (np.nan_to_num(deepest, nan=-1.0) > self_collision.TOLERANCE, deepest * 100, pairs,
                report["skipped"], report["total"]["measured"])


def presets_listing(path=None):
    try:
        return self_collision.listing(path)
    except FileNotFoundError:
        if path is not None:
            raise
        return None


def nature_rules(found, values, labels, extra, j, n, xy, here, fps, ball=None):
    """Rules "Joint range", "Crouch" and "Gait range" (feature 027, contracts/naturalness-report.md); fills extra["jointRange"] and
    extra["nature"] for the listing and the reports."""
    joints = np.where(here[..., None, None], j, np.nan)
    table = joint_ranges.load()
    ang = joint_angles.angles(joints)
    bad, largest, label, over = joint_ranges.rule(joints, table, ang)
    found["Joint range"], values["Joint range"], labels["Joint range"] = bad, largest, label
    world = joints.astype(float)
    world[..., :2] += np.where(here[..., None], xy, np.nan)[:, :, None, :]
    nature = gait_nature.scene_nature(world, np.where(here[..., None], xy, np.nan), here, fps, n, ball=ball)
    crouch, gait, value, gait_label = gait_nature.rules(nature, here.shape)
    with np.errstate(invalid="ignore"):
        found["Crouch"], values["Crouch"] = crouch, np.nan_to_num(np.fmin(ang["knee.flexion.l"], ang["knee.flexion.r"]))
    found["Gait range"], values["Gait range"], labels["Gait range"] = gait, value, gait_label
    extra["jointRange"] = {"over": over, "table": table}
    extra["nature"] = nature


def check(folder, start=None, end=None, presets=None):
    meta, first, pos, present, joints = load(folder, start, end)
    fps, entities = meta["fps"], meta["entities"]
    players = [i for i, e in enumerate(entities) if e["kind"] == "player"]
    found = {}     # rule -> (frames, players) bool
    labels, notes, denominators, extra = {}, [], {}, {}
    presets = presets_listing() if presets is None else presets

    xy = pos[:, players, :2]
    here = present[:, players]
    step = np.linalg.norm(np.diff(xy, axis=0, prepend=xy[:1]), axis=2)
    step[0] = 0
    with np.errstate(invalid="ignore"):
        found["Speed"] = step * fps > MAX_SPEED
        found["Jump"] = step > MAX_STEP
        w = max(int(round(0.2 * fps)), 1)
        vel = np.gradient(xy, axis=0) * fps
        acc = np.zeros(xy.shape[:2])
        acc[w:-w] = np.linalg.norm(vel[2 * w:] - vel[:-2 * w], axis=2) / (2 * w / fps)
        found["Acceleration"] = acc > MAX_ACCEL
    values = {"Speed": step * fps, "Jump": step, "Acceleration": acc}

    if joints is not None:
        j, names, slots, bones = joints
        n = {name: i for i, name in enumerate(names)}
        assert slots == players
        p = lambda name: j[:, :, n[name]]                                            # noqa: E731
        lengths = np.stack([np.linalg.norm(j[:, :, b["to"]] - j[:, :, b["from"]], axis=2) for b in bones], axis=2)
        with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            usual = np.nanmedian(np.where(here[..., None], lengths, np.nan), axis=0)
            dev = np.abs(lengths / np.maximum(usual, 1e-6) - 1).max(axis=2)
        found["Bone length"] = dev > 0.03
        low = -j[..., 2].min(axis=2)
        found["Ground"] = low > 0.04
        spine = unit(p("neck") - p("pelvis"))
        left = unit(p("lHip") - p("rHip"))
        knee, hip = np.zeros(here.shape), np.zeros(here.shape)
        for s in "lr":
            thigh, shank = p(s + "Knee") - p(s + "Hip"), p(s + "Ankle") - p(s + "Knee")
            bend = angle(thigh, shank)
            forward = (np.cross(thigh, shank) * left).sum(axis=2) < 0               # lower leg folds forward
            knee = np.maximum(knee, np.where(forward, bend, 0))
            fwd = np.cross(left, spine)
            away = left if s == "l" else -left
            spread = np.arcsin(np.clip((unit(thigh) * away).sum(axis=2), -1, 1))               # abduction (+) or across the midline (-)
            swing = np.arctan2((thigh * fwd).sum(axis=2), -(thigh * spine).sum(axis=2))        # forwards (+) or backwards (-)
            hip = np.maximum.reduce([hip, swing - 130 * DEG, -40 * DEG - swing, spread - 60 * DEG, -30 * DEG - spread])
        found["Knee"] = knee > 15 * DEG
        found["Hip"] = hip > 0
        neck = angle(p("head") - p("neck"), spine)
        found["Neck"] = neck > 60 * DEG
        shoulders = p("lShoulder") - p("rShoulder")
        flat = lambda v: v - (v * spine).sum(axis=2, keepdims=True) * spine          # noqa: E731
        twist = angle(flat(shoulders), flat(left))
        found["Trunk twist"] = twist > 60 * DEG
        turn = np.zeros(here.shape)
        turn[1:] = angle(left[1:], left[:-1]) * fps
        found["Body turn"] = turn > 720 * DEG
        spin = np.zeros(here.shape)
        for b in bones:
            d = unit(j[:, :, b["to"]] - j[:, :, b["from"]])
            spin[1:] = np.maximum(spin[1:], angle(d[1:], d[:-1]) * fps)
        found["Bone spin"] = spin > 2000 * DEG
        feet = np.minimum.reduce([j[:, :, n[k], 2] for k in ("lAnkle", "rAnkle", "lToe", "rToe", "lHeel", "rHeel")])
        air = feet > 0.15 + 0.07                                                     # the ankle lies about 7 cm above the sole
        found["Floating"] = np.stack([runs(air[:, k], int(0.6 * fps)) for k in range(air.shape[1])], axis=1)
        with np.errstate(invalid="ignore"):
            lean, _ = balance(j, n, np.where(here[..., None], xy, np.nan), fps)
            found["Balance"] = np.nan_to_num(lean) > 0.30
        fit_joints = self_collision.first_pose_joints(folder, meta) if presets is not None else None
        body = body_rule(meta, [entities[i] for i in players], j, here, presets, fit_joints)
        if body is not None:
            (found["Body part in body part"], values["Body part in body part"], labels["Body part in body part"], skipped,
             measured_body_frames) = body
            denominators["Body part in body part"] = measured_body_frames
            notes += [f"no body model for {s['id']} (preset {s['preset']})" for s in skipped]
        else:
            notes.append("Body part in body part not checked: no presets listing with body models (tools/template_build.py)")
        balls = [i for i, e in enumerate(entities) if e["kind"] == "ball"]
        nature_rules(found, values, labels, extra, j, n, xy, here, fps, pos[:, balls[0], :2] if balls else None)
        denominators["Crouch"] = extra["nature"]["movingFrames"]
        for rule, (bad, value, label) in visible_faults.rules(meta, [entities[i] for i in players], j, xy, here, fps, n, presets,
                                                               fit_joints).items():
            found[rule], values[rule] = bad, value
            if rule == "Arm in shirt":
                denominators[rule] = int((here & np.isfinite(value)).sum())
            if label is not None:
                labels[rule] = label
        values.update({"Bone length": dev, "Ground": low, "Knee": knee / DEG, "Hip": hip / DEG, "Neck": neck / DEG, "Trunk twist": twist / DEG,
                       "Body turn": turn / DEG, "Bone spin": spin / DEG, "Floating": feet, "Balance": np.nan_to_num(lean)})
    # transitions at the start and end of presence do not count
    edge = here & np.roll(here, 1, axis=0)
    edge[0] = False
    for k in found:
        found[k] = found[k] & (edge if k in ("Speed", "Jump", "Acceleration", "Body turn", "Bone spin") else here)
    return {"meta": meta, "first": first, "players": players, "present": here, "found": found, "values": values,
            "labels": labels, "notes": notes, "denominators": denominators, **extra}


def report(result, listing=6):
    meta, here, found, values = result["meta"], result["present"], result["found"], result["values"]
    fps = meta["fps"]
    ids = [meta["entities"][i]["id"] for i in result["players"]]
    total = int(here.sum())
    print(f"{here.shape[0]} frames, {int(here.any(axis=0).sum())} players, {total} player frames")
    any_bad = np.zeros_like(here)
    for rule in RULES:
        if rule not in found:
            continue
        bad = found[rule]
        any_bad |= bad
        denominator = result.get("denominators", {}).get(rule, total)
        share = "n/a" if denominator == 0 else f"{bad.sum() / denominator:6.2%}"
        line = f"  {rule:22s} {int(bad.sum()):7d} player frames ({share:>6}), {int(bad.any(axis=0).sum()):2d} players"
        if bad.any() and listing:
            v = np.where(bad, np.nan_to_num(values[rule]), -np.inf)
            worst = []
            for k in np.argsort(-v.max(axis=0))[:listing]:
                if np.isfinite(v[:, k].max()):
                    f = int(v[:, k].argmax())
                    label = result.get("labels", {}).get(rule)
                    extra = f", {label[f, k]}" if label is not None and label[f, k] else ""
                    worst.append(f"{ids[k]} {(result['first'] + f) / fps:.1f}s ({v[f, k]:.1f}{extra})")
            line += "  worst: " + ", ".join(worst)
        print(line)
        if rule == "Joint range" and bad.any() and "jointRange" in result:
            for sub in joint_ranges.listing(result["jointRange"]["over"], result["jointRange"]["table"], ids, result["first"], fps, here,
                                            listing):
                print(sub)
        if rule == "Gait range" and "nature" in result:
            for band, entry in result["nature"]["bands"].items():
                for measure in gait_nature.MEASURES:
                    summary = entry[measure]
                    if summary is not None:
                        outside = 1 - summary["inside"]
                        print(f"      {band:6s} {measure:12s} {outside:6.2%} of {summary['n']} steps outside")
    print(f"  at least one rule violated: {int(any_bad.sum())} player frames ({any_bad.sum() / max(total, 1):.2%})")
    for note in result.get("notes", []):
        print(f"  note: {note}")
    return any_bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("match_dir")
    ap.add_argument("window", nargs="*", metavar="START_S END_S")
    ap.add_argument("--listing", type=int, default=6)
    ap.add_argument("--presets", help="presets listing with the body models (default web/models/player/presets.json)")
    a = ap.parse_args()
    if len(a.window) not in (0, 2):
        ap.error("give START_S and END_S only together")
    try:
        listing = presets_listing(a.presets) if a.presets else None
    except (OSError, ValueError) as err:
        print(f"could not read presets listing: {err}", file=sys.stderr)
        sys.exit(1)
    try:
        result = check(a.match_dir, *a.window, presets=listing)
    except (OSError, ValueError) as err:
        print(f"could not read the scene: {err}", file=sys.stderr)
        sys.exit(1)
    report(result, a.listing)
