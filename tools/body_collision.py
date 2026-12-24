#!/usr/bin/env python3
"""Body parts of a player not through each other, on a built scene (feature 026; contract specs/026-body-collision/contracts/body-collision-cli.md).

    python tools/body_collision.py SCENE_DIR [--measure] [--players ID,ID,…] [--json FILE] [--dry-run] [--presets PRESETS.json] [--jobs N]

Each player gets the body model of the preset their figure wears (web/models/player/presets.json, or --presets). Without --measure, every
player's motion is corrected so that no two body parts that may not touch lie in each other (tools/collision_solver.py), the pose chunks are
written back and meta.json gets `bodyCollision`, the correction report: the measure before and after, how far and how smoothly the joints
moved, the slip of standing feet, bone lengths, joint-limit interventions, what could not be removed and the time. --measure only
measures (tools/self_collision.py). --dry-run corrects and reports but writes nothing. Players are corrected in parallel (--jobs, default
one process per core).

Called at the end of the scene build (tools/scene_output.py finish_scene) and by tools/body_girth.py for the players whose figure it changed.

Exit status: 0 corrected or measured (overlaps that could not be removed are reported, not an error); 1 the scene is not readable or no
player's preset has a body model (rebuild the templates with tools/template_build.py); 2 wrong arguments.
"""
import argparse
import json
import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import body_model  # noqa: E402
import collision_solver  # noqa: E402
import gait_measure  # noqa: E402
import self_collision  # noqa: E402
import track_file  # noqa: E402
import visible_faults  # noqa: E402
from synth_poses import I, NAMES, PARENT  # noqa: E402

THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")   # one thread per process: the processes share the cores


def print_measure(report):
    total = report["total"]
    share = total["overlapping"] / max(total["measured"], 1)
    print(f"{total['measured']} player frames measured; {total['overlapping']} ({share:.1%}) with two body parts more than "
          f"{report['tolerance'] * 100:.0f} cm in each other")
    for player in sorted(report["players"], key=lambda p: -sum(q["frames"] for q in p["pairs"])):
        if player["pairs"]:
            pairs = ", ".join(f"{q['pair']} {q['frames']} ({q['deepest'] * 100:.1f} cm)" for q in player["pairs"][:4])
            print(f"  {player['id']:16s} {player['preset']:22s} {pairs}")
    for s in report["skipped"]:
        print(f"  skipped {s['id']} (preset {s['preset']}): {s['reason']}")


def _correct_one(task):
    """The correction keeps forearms and hands out of the shirt and shorts (feature 027 FR-017, body_model.dressed); the measure
    (tools/self_collision.py) stays on the bare body."""
    model, joints, pos, fps, weights = task
    return collision_solver.correct(body_model.dressed(model, visible_faults.COVER, visible_faults.ARM_PARTS), joints, pos, fps, weights=weights)


def _run(tasks, jobs):
    """collision_solver.correct for each task, in `jobs` processes (fresh interpreters with one BLAS thread each)."""
    if jobs <= 1 or len(tasks) <= 1:
        return [_correct_one(t) for t in tasks]
    saved = {k: os.environ.get(k) for k in THREADS}
    os.environ.update({k: "1" for k in THREADS})
    try:
        with multiprocessing.get_context("spawn").Pool(min(jobs, len(tasks))) as pool:
            return pool.map(_correct_one, tasks)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _slip(joints, pos, fps):
    """Median slip of standing feet (m/s) over the players (tools/gait_measure.py)."""
    players = {p: gait_measure.player_gait(joints[:, p], pos[:, p], fps, I) for p in range(joints.shape[1])}
    return gait_measure.scene_gait(players)["slip"]


def _bones(joints):
    return np.stack([np.linalg.norm(joints[..., I[n], :] - joints[..., I[PARENT[n]], :], axis=-1) for n in NAMES if n != "pelvis"], axis=-1)


def changes(before, after, present):
    """How far the joints moved (mean and largest over the present joint-frames), how much the correction changed from one frame to
    the next (99th percentile and largest over the joint-frames present in both) and the largest change of a bone length (m)."""
    move = np.linalg.norm(np.nan_to_num(after - before), axis=-1)          # (T, P, 20)
    both = present[1:] & present[:-1]
    step = np.linalg.norm(np.nan_to_num(np.diff(after - before, axis=0)), axis=-1)[both]
    bone = np.abs(np.nan_to_num(_bones(after) - _bones(before)))[present]
    r = lambda x: round(float(x), 4)   # noqa: E731
    return ({"mean": r(move[present].mean()) if present.any() else 0.0, "max": r(move.max(initial=0.0))},
            {"p99": r(np.percentile(step, 99)) if step.size else 0.0, "max": r(step.max(initial=0.0))},
            r(bone.max(initial=0.0)))


def write_poses(scene_dir, meta, joints, changed):
    """Writes the corrected joints of the changed frames and players into the pose chunks, atomically, one chunk at a time. Every chunk
    keeps its length (a chunk may hold more frames than the scene, filled with the missing value) and every other value."""
    poses = meta["poses"]
    scale, size, players = poses["scale"], poses["chunkFrames"], joints.shape[1]
    values = np.clip(np.round(np.nan_to_num(joints) / scale), -32767, 32767).astype("<i2")
    for k in range(poses["chunks"]):
        a, b = k * size, min((k + 1) * size, len(joints))
        if a >= b or not changed[a:b].any():
            continue
        path = Path(scene_dir) / poses["path"].format(chunk=f"{k:03d}")
        raw = np.fromfile(path, "<i2").reshape(-1, players, len(NAMES), 3)
        raw[:b - a] = np.where(changed[a:b, :, None, None], values[a:b], raw[:b - a])
        atomic_write.write_bytes(path, raw.tobytes())


def stored_poses(meta, joints):
    """The present joints as `write_poses` stores them, including its millimetre rounding and int16 bounds."""
    scale = meta["poses"]["scale"]
    values = np.clip(np.round(np.nan_to_num(joints) / scale), -32767, 32767) * scale
    return np.where(np.isnan(joints), np.nan, values)


def correct_scene(scene_dir, presets, only=None, dry_run=False, jobs=None, weights=None):
    """Corrects the players of a built scene (all, or the ids in `only`) and returns the correction report; writes the pose chunks and
    meta.bodyCollision unless dry_run. weights: the solver's (collision_solver.WEIGHTS unless given). Raises ValueError if no player's
    preset has a body model."""
    start = time.perf_counter()
    if not json.loads((Path(scene_dir) / "meta.json").read_text()).get("poses"):
        raise CorrectionUnavailable("the scene has no poses")
    meta, players, joints, present = self_collision.load_poses(scene_dir)
    joints = np.where(present[:, :, None, None], joints, np.nan)
    tracks = track_file.read_tracks(scene_dir, meta, 0, meta["frames"])
    ids = [e["id"] for e in meta["entities"]]
    pos = np.stack([tracks[:, ids.index(e["id"]), :2] for e in players], axis=1) if players else np.zeros((len(joints), 0, 2))
    before = self_collision.measure_joints(meta, players, joints, present, presets)[0]
    chosen, tasks = [], []
    for p, entity in enumerate(players):
        model = body_model.load(presets, body_model.preset_of(meta, entity, presets))
        if model is None or (only and entity["id"] not in only):
            continue
        chosen.append(p)
        tasks.append((model, joints[:, p], pos[:, p], meta["fps"], weights or collision_solver.WEIGHTS))
    if players and not chosen:
        raise CorrectionUnavailable("no selected player's preset has a body model: rebuild the templates with tools/template_build.py")
    corrected = joints.copy()
    left, hits = [], [0, 0]
    for p, (out, info) in zip(chosen, _run(tasks, jobs or os.cpu_count() or 1)):
        corrected[:, p] = out
        hits[0] += info["limitsHit"][0]
        hits[1] += info["limitsHit"][1]
        left += [{"id": players[p]["id"], **entry} for entry in info["left"]]
    stored = stored_poses(meta, corrected)
    after = self_collision.measure_joints(meta, players, stored, present, presets)[0]
    joint_change, frame_change, bone = changes(joints[:, chosen], stored[:, chosen], present[:, chosen])
    chosen_ids = {players[p]["id"] for p in chosen}
    left = [{"id": player["id"], **pair} for player in after["players"] if player["id"] in chosen_ids for pair in player["pairs"]]
    report = {"before": before, "after": after, "jointChange": joint_change, "frameChange": frame_change,
              "footSlip": {"before": _slip(joints[:, chosen], pos[:, chosen], meta["fps"]),
                           "after": _slip(stored[:, chosen], pos[:, chosen], meta["fps"])},
              "boneLength": bone, "limitsHit": {"before": hits[0], "after": hits[1]}, "left": left,
              "players": [players[p]["id"] for p in chosen], "seconds": round(time.perf_counter() - start, 1)}
    if not dry_run:
        changed = np.zeros(present.shape, bool)
        changed[:, chosen] = np.any(np.nan_to_num(stored[:, chosen] - joints[:, chosen]) != 0, axis=(2, 3))
        if changed.any():
            write_poses(scene_dir, meta, stored, changed)
        meta = json.loads((Path(scene_dir) / "meta.json").read_text())
        entry = dict(report)
        entry["after"] = after
        if only and "bodyCollision" in meta:      # some players again (their figure changed): the scene's first report stays
            meta["bodyCollision"]["after"] = after
            meta["bodyCollision"]["again"] = entry
        else:
            meta["bodyCollision"] = entry
        atomic_write.write_json(Path(scene_dir) / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return report


def correct_step(scene_dir, only=None, presets=None):
    """The correction as a step of another tool (the scene build, tools/motion_update.py, tools/body_girth.py): prints the summary and
    returns the report, or None with a note when the presets listing is missing or has no body model for the scene's players (the
    scene then stays as it is)."""
    try:
        available = presets if presets is not None else self_collision.listing()
    except OSError as err:
        print(f"body collision not corrected: {err}", file=sys.stderr)
        return None
    try:
        report = correct_scene(scene_dir, available, only)
    except CorrectionUnavailable as err:
        print(f"body collision not corrected: {err}", file=sys.stderr)
        return None
    print_correction(report)
    return report


def print_correction(report):
    b, a = report["before"]["total"], report["after"]["total"]
    print(f"player frames with two body parts in each other: {b['overlapping']} of {b['measured']} before, {a['overlapping']} of {a['measured']} after")
    for label in ("before", "after"):
        for player in report[label]["players"]:
            if player["pairs"]:
                pairs = ", ".join(f"{q['pair']} {q['frames']} ({q['deepest'] * 100:.1f} cm)" for q in player["pairs"])
                print(f"  {label} {player['id']:16s} {player['preset']:22s} {pairs}")
        for skipped in report[label]["skipped"]:
            print(f"  {label} skipped {skipped['id']} (preset {skipped['preset']}): {skipped['reason']}")
    print(f"joint change: mean {report['jointChange']['mean'] * 100:.1f} cm, largest {report['jointChange']['max'] * 100:.1f} cm; "
          f"from frame to frame: 99 % within {report['frameChange']['p99'] * 100:.1f} cm, largest {report['frameChange']['max'] * 100:.1f} cm")
    slip = report["footSlip"]
    print(f"standing feet slip: {slip['before']} m/s before, {slip['after']} m/s after; bone lengths changed by at most "
          f"{report['boneLength'] * 1000:.1f} mm; joint limits stepped in {report['limitsHit']['before']} times before, "
          f"{report['limitsHit']['after']} after")
    for entry in report["left"]:
        print(f"  left: {entry['id']} {entry['pair']} {entry['frames']} frames ({entry['deepest'] * 100:.1f} cm)")
    print(f"{report['seconds']} s")


class CorrectionUnavailable(ValueError):
    """Nothing to correct with (no poses, or no body model for the players); the optional correction step is skipped before any
    writes."""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--measure", action="store_true", help="only measure, write nothing")
    ap.add_argument("--players", help="only these players (comma-separated ids)")
    ap.add_argument("--json", help="also write the measure or the correction report to this file")
    ap.add_argument("--dry-run", action="store_true", help="correct and report, but write nothing to the scene")
    ap.add_argument("--presets", help="presets listing with the body models (default web/models/player/presets.json)")
    ap.add_argument("--jobs", type=int, help="processes for the correction (default: one per core)")
    a = ap.parse_args(argv)
    if a.jobs is not None and a.jobs < 1:
        ap.error("--jobs must be at least 1")
    wanted = set(a.players.split(",")) if a.players else None
    try:
        if wanted:
            entities = json.loads((Path(a.scene) / "meta.json").read_text())["entities"]
            unknown = wanted - {e["id"] for e in entities if e["kind"] == "player"}
            if unknown:
                ap.error(f"--players: not in the scene: {', '.join(sorted(unknown))}")
        presets = self_collision.listing(a.presets)
        if a.measure:
            meta, players, joints, present = self_collision.load_poses(a.scene)
            if wanted:
                keep = [k for k, p in enumerate(players) if p["id"] in wanted]
                players, joints, present = [players[k] for k in keep], joints[:, keep], present[:, keep]
            report = self_collision.measure_joints(meta, players, joints, present, presets)[0]
            if players and not report["players"]:
                raise ValueError("no player's preset has a body model: rebuild the templates with tools/template_build.py")
            print_measure(report)
        else:
            report = correct_scene(a.scene, presets, wanted, a.dry_run, a.jobs)
            print_correction(report)
    except (OSError, ValueError, KeyError) as err:
        print(f"the scene or the presets listing is not usable: {err}", file=sys.stderr)
        return 1
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        atomic_write.write_text(a.json, json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
