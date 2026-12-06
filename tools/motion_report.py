#!/usr/bin/env python3
"""How lively is the motion of a scene: how much of the movement the body model measured reaches the viewer, and where the feints are.

Per player and body part (tools/motion_signals.py) the shown motion (poses/ and tracks.bin of the scene) is compared with the raw
body-model reading (motion/raw.npz, written by the pose step): `kept` (share of the measured movement in the band of human movement that
the figure makes), `correlation` (does it make it at the same time), `jitter` (RMS above the band). Players with readings in less than
MIN_READ of their frames are listed as not measured (their jitter is still given). Feint candidates: the moments with the quickest
measured movement of trunk, pelvis, shoulders and weight, at least SPACING apart, with the time in the video.

Gait and contact (023, tools/gait_report.py): per moving player the planted share of the feet, their slip, the bounce per step and its
phase, the cadence agreement and the jitter of path and joints; per pair of players the contact events with their video time; verdicts
against SC-002 to SC-006 of specs/023-gait-and-contact.

Joint range and natural gait (027, tools/nature_report.py): player-frames beyond the human joint ranges per joint and direction, the gait
measures per speed band against published norms, verdicts against SC-001, SC-003, SC-004 and SC-005 of specs/027-natural-body.

Usage:
    .venv/bin/python tools/motion_report.py SCENE [--previous] [--json] [--candidates N] [--contacts N]

Writes SCENE/motion/report.json (deterministic: the same scene gives the same bytes). --previous also measures the previous motion
(motion.previous/ of tools/motion_update.py) and prints before -> after. Contracts: specs/018-natural-motion/contracts/cli.md,
specs/023-gait-and-contact/contracts/cli.md, specs/027-natural-body/contracts/naturalness-report.md. Tests: tests/test_motion_report.py,
tests/test_motion_report_gait.py, tests/test_nature_report.py.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import check_motion  # noqa: E402
import gait_report  # noqa: E402
import motion_raw  # noqa: E402
import motion_signals as ms  # noqa: E402
import nature_report  # noqa: E402
import pose_limits  # noqa: E402

MIN_READ = 0.4                      # share of a player's frames with a reading from which he counts as measured
SPACING = 0.4                       # s between two candidates of the same player
CANDIDATE_PARTS = ("trunkLean", "trunkTwist", "pelvisTilt", "shoulderTilt", "sideShift")
SCALE = {"deg": 10.0, "cm": 10.0}   # what counts as one unit of quickness (per 0.2 s) when parts are compared
MIN_SIZE = 0.5                      # candidates below half a unit are not listed
NO_RAW = "no raw readings; rebuild the motion with tools/motion_update.py"


def shown(folder):
    """Shown motion of a scene folder: meta, ids, directions (F, P, 20, 3), pelvis offsets (F, P, 3), places on the pitch (F, P, 2); NaN where the
    player is missing."""
    meta, _, pos, present, joints = check_motion.load(folder)
    if joints is None:
        return meta, [], None, None, None
    values, names, slots, _ = joints
    values = np.where(present[:, slots][:, :, None, None], values.astype(float), np.nan)[:, :, :20]
    F, P = values.shape[:2]
    d = pose_limits.directions_of(values.reshape(F * P, 20, 3)).reshape(F, P, 20, 3)
    offset = np.stack([ms.pelvis_offset(values[:, p]) for p in range(P)], axis=1)
    place = np.where(present[:, slots][..., None], pos[:, slots, :2], np.nan)
    return meta, [meta["entities"][s]["id"] for s in slots], d, offset, place


def r(x, digits=3):
    return None if x is None or not np.isfinite(x) else round(float(x), digits)


def measure(folder, raw: dict) -> dict:
    """Report of one motion (folder with meta.json, poses/, tracks.bin) against the raw readings."""
    meta, ids, d, offset, place = shown(folder)
    fps = float(meta["fps"])
    raw_ids = [str(i) for i in raw["ids"]]
    players, candidates = {}, []
    for p, pid in enumerate(ids):
        present = ~np.isnan(d[:, p, 1, 0])
        if not present.any():
            continue
        heading = ms.heading_left(d[:, p])   # the shown heading for both: the reading's own hips are noisier
        show = ms.series(d[:, p], offset[:, p], place[:, p], heading)
        k = raw_ids.index(pid) if pid in raw_ids else None
        read = ~np.isnan(raw["directions"][:, k, 1, 0]) if k is not None else np.zeros(len(present), bool)
        share = float((read & present).sum() / present.sum())
        if share < MIN_READ:
            players[pid] = {"measured": False, "reason": "no body readings" if share == 0 else f"body readings in {share:.0%} of the frames",
                            "parts": {part: {"jitter": r(ms.jitter(show[part], fps)), "unit": ms.UNITS[part]} for part in ms.PARTS}}
            continue
        ground = raw["ground"][:, k].astype(float) if "ground" in raw else None
        measured = ms.series(raw["directions"][:, k].astype(float), raw["pelvis_offset"][:, k].astype(float), ground, heading)
        parts = {}
        for part in ms.PARTS:
            c = ms.compare(measured[part], show[part], fps)
            parts[part] = {"kept": r(c["kept"]), "keptQuick": r(c["keptQuick"]), "correlation": r(c["correlation"]), "jitter": r(c["jitter"]),
                           "unit": ms.UNITS[part]}
        players[pid] = {"measured": True, "read": r(share), "parts": parts}
        candidates += find_candidates(pid, measured, fps, float(raw["start"]))
    candidates.sort(key=lambda c: (-c["score"], c["player"], c["frame"]))
    return {"players": dict(sorted(players.items())), "scene_mean": scene_mean(players), "candidates": candidates}


def find_candidates(pid, measured: dict, fps: float, start: float) -> list:
    """Quickest measured movements of one player: local maxima of the change over 0.2 s, at least SPACING apart."""
    scores = np.stack([ms.speed(measured[p], fps) / SCALE[ms.UNITS[p]] for p in CANDIDATE_PARTS])
    best = np.nan_to_num(scores, nan=0.0)
    top = best.max(axis=0)
    out, taken = [], np.zeros(len(top), bool)
    gap = int(round(SPACING * fps))
    for f in np.argsort(-top, kind="stable"):
        if top[f] < MIN_SIZE:
            break
        if taken[max(0, f - gap):f + gap + 1].any():
            continue
        taken[f] = True
        part = CANDIDATE_PARTS[int(best[:, f].argmax())]
        unit = ms.UNITS[part]
        out.append({"player": pid, "frame": int(f), "videoTime": round(start + f / fps, 2), "part": part,
                    "size": round(float(best[:, f].max() * SCALE[unit]), 1), "unit": f"{unit}/0.2 s", "score": round(float(top[f]), 3)})
    return out


def scene_mean(players: dict) -> dict:
    measured = [p for p in players.values() if p["measured"]]

    def mean_over(key, parts, pool):
        return {q: r(np.mean(v)) if (v := [p["parts"][q][key] for p in pool if p["parts"][q].get(key) is not None]) else None for q in parts}

    def player_mean(key):
        per_player = [np.mean(ks) for p in measured if (ks := [p["parts"][q][key] for q in ms.SCENE_PARTS if p["parts"][q][key] is not None])]
        return r(np.mean(per_player)) if per_player else None

    return {"kept": player_mean("kept"), "keptQuick": player_mean("keptQuick"), "keptParts": mean_over("kept", ms.PARTS, measured),
            "keptQuickParts": mean_over("keptQuick", ms.PARTS, measured), "jitter": mean_over("jitter", ms.PARTS, players.values()),
            "measuredPlayers": len(measured)}


def report(scene, previous=False, count=10) -> dict:
    scene = Path(scene)
    raw = motion_raw.load(scene)
    if raw is None:
        raise FileNotFoundError(NO_RAW)
    meta = json.loads((scene / "meta.json").read_text())
    out = {"scene": scene.name, "version": meta.get("motion", {}).get("version", "unknown"), "band": list(ms.BAND), **measure(scene, raw)}
    out["candidates"] = out["candidates"][:count]
    start = float(raw["start"])
    out.update(gait_report.section(scene, start))
    out.update(nature_report.section(scene))
    if previous and (scene / "motion.previous" / "meta.json").exists():
        before = measure(scene / "motion.previous", raw)
        out["previous"] = {"players": before["players"], "scene_mean": before["scene_mean"],
                           **gait_report.section(scene / "motion.previous", start), **nature_report.section(scene / "motion.previous")}
    return out


def fmt(x, unit=""):
    return "   -" if x is None else f"{x:4.2f}{unit}"


def table(rep: dict, contacts=10) -> str:
    lines = [f"{rep['scene']} (motion {rep['version']}); band {rep['band'][0]}-{rep['band'][1]} Hz; per part: kept / quick kept / correlation / jitter"]
    head = f"{'player':16}" + "".join(f"{p:>27}" for p in ms.PARTS)
    lines.append(head)
    before = rep.get("previous", {}).get("players", {})
    for pid, p in rep["players"].items():
        if not p["measured"]:
            lines.append(f"{pid:16}  not measured ({p['reason']})")
            continue
        cells = []
        for part in ms.PARTS:
            c = p["parts"][part]
            old = before.get(pid, {}).get("parts", {}).get(part, {}).get("kept")
            kept = f"{fmt(old)}>{fmt(c['kept'])}" if old is not None else fmt(c["kept"])
            cells.append(f"{kept} {fmt(c['keptQuick'])} {fmt(c['correlation'])} {fmt(c['jitter'])}".rjust(27))
        lines.append(f"{pid:16}" + "".join(cells))
    m = rep["scene_mean"]
    prev = rep.get("previous", {}).get("scene_mean")
    for key, label in (("kept", f"{ms.BAND[0]}-{ms.BAND[1]} Hz"), ("keptQuick", f"quick, {ms.QUICK[0]}-{ms.QUICK[1]} Hz")):
        lines.append(f"scene mean {key} (trunk, pelvis, shoulders; {label}; {m['measuredPlayers']} players): "
                     + (f"{fmt(prev[key])} -> " if prev else "") + fmt(m[key]))
        lines.append(f"  per part: " + ", ".join(f"{q} " + (f"{fmt(prev[key + 'Parts'][q])} -> " if prev else "") + fmt(v)
                                               for q, v in m[key + "Parts"].items()))
    lines.append("jitter per part (all players): " + ", ".join(
        f"{q} " + (f"{fmt(prev['jitter'][q])} -> " if prev else "") + f"{fmt(v)} {ms.UNITS[q]}" for q, v in m["jitter"].items()))
    lines.append(f"feint candidates ({len(rep['candidates'])}):")
    for c in rep["candidates"]:
        lines.append(f"  {c['player']:16} video {c['videoTime']:8.2f} s (frame {c['frame']:4})  {c['part']:13} {c['size']:5.1f} {c['unit']}")
    lines += gait_report.lines(rep, contacts)
    lines += nature_report.lines(rep, contacts)
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--previous", action="store_true", help="also measure motion.previous/ and print before -> after")
    ap.add_argument("--json", action="store_true", help="print the report as JSON instead of the table")
    ap.add_argument("--candidates", type=int, default=10, help="number of feint candidates (default 10)")
    ap.add_argument("--contacts", type=int, default=10, help="number of contact events printed (default 10)")
    a = ap.parse_args(argv)
    try:
        rep = report(a.scene, a.previous, a.candidates)
    except FileNotFoundError as err:
        print(f"{a.scene}: {err}", file=sys.stderr)
        return 1
    text = json.dumps(rep, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
    atomic_write.write_text(Path(a.scene) / "motion" / "report.json", text)
    print(text if a.json else table(rep, a.contacts), end="" if a.json else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
