"""Gait and contact sections of the motion report (helper module of tools/motion_report.py, 023 US1, contracts/cli.md).

`section(folder, start)` measures one motion (tools/gait_measure.py per player, tools/contact_measure.py per pair); `verdicts(rep)` checks
the scene against SC-002 to SC-006 of specs/023-gait-and-contact; `lines(rep, count)` prints both, with before -> after when the report
has a previous motion. Tests: tests/test_motion_report_gait.py.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import check_motion  # noqa: E402
import contact_measure  # noqa: E402
import gait_measure as gm  # noqa: E402

MAX_STEP = 0.02         # m per frame a contact correction may move a player (SC-005)
JITTER_SHARE = 0.5      # SC-006: jitter at most this share of the previous motion's
QUICK_DROP = 0.05       # SC-006: the 018 quick share may drop by at most this


def load_world(folder):
    """ids, joints on the pitch (T, P, 20, 3), grounded joints (T, P, 20, 3), ground positions (T, P, 2), joint index, fps; NaN where absent."""
    meta, _, pos, present, joints = check_motion.load(folder)
    if joints is None:
        return [], None, None, None, {}, float(meta["fps"])
    values, names, slots, _ = joints
    keep = present[:, slots]
    grounded = np.where(keep[:, :, None, None], values.astype(float), np.nan)
    ground = np.where(keep[..., None], pos[:, slots, :2].astype(float), np.nan)
    world = grounded.copy()
    world[..., :2] += ground[:, :, None, :]
    ids = [meta["entities"][s]["id"] for s in slots]
    return ids, world, grounded, ground, {n: i for i, n in enumerate(names)}, float(meta["fps"])


def section(folder, start=0.0):
    """{"gait": {"players", "scene"}, "contact": {...}} of the motion in `folder`."""
    folder = Path(folder)
    ids, world, grounded, ground, I, fps = load_world(folder)
    players = {}
    for p, pid in enumerate(ids):
        if np.isfinite(ground[:, p, 0]).sum() < 2 * fps:
            continue
        g = gm.player_gait(grounded[:, p], ground[:, p], fps, I)
        moving = g.pop("moving")
        if moving:
            players[pid] = g
    meta = json.loads((folder / "meta.json").read_text())
    found = contact_measure.events(world, ids, I, fps, start) if ids else []
    return {"gait": {"players": dict(sorted(players.items())), "scene": gm.scene_gait(players)},
            "contact": contact_measure.summary(found, meta.get("motion", {}).get("gait"))}


def verdicts(rep):
    """[(criterion, ok, value text)] for SC-002 to SC-006 of the report's gait and contact sections."""
    scene = rep["gait"]["scene"]
    players = rep["gait"]["players"]
    out = []
    b = scene["bounce"]
    ranges = [value for value in b["inRange"].values() if value is not None]
    phases = list(b["phase"].values())
    phase_ok = all(value is not None and gm.MIDDLE[0] <= value <= gm.MIDDLE[1] for value in phases)
    range_ok = bool(ranges) and all(value >= 0.8 for value in ranges)
    out.append(("SC-002", range_ok and phase_ok, f"bounce in range {b['inRange']}, phase {b['phase']}"))
    misses = [pid for pid, p in players.items() for band in gm.EXPECTED_PLANTED for side in "lr"
              if not gm.planted_ok(p["plantedShare"][band][side], band)]
    slip_misses = [pid for pid, p in players.items() if p["slip"] is None or p["slip"] >= 0.05]
    slip = scene["slip"]
    out.append(("SC-003", not misses and not slip_misses and slip is not None and slip < 0.05,
                f"planted share off for {len(set(misses))} players, slip off for {len(slip_misses)} players (scene median {slip} m/s)"))
    c = scene["cadence"]["within15"]
    out.append(("SC-004", c is not None and c >= 0.8, f"steps within 15 %: {c}"))
    k = rep["contact"]
    step = k.get("stepLargest")
    out.append(("SC-005", k["deepest"] <= contact_measure.MIN_DEPTH and (step is None or step <= MAX_STEP),
                f"deepest {k['deepest']} m in {k['pairs']} pairs, largest step {step}"))
    before = rep.get("previous", {}).get("gait", {}).get("scene")
    if before:
        ok = all(scene["jitter"][j] is not None and before["jitter"][j] is not None and scene["jitter"][j] <= JITTER_SHARE * before["jitter"][j]
                 for j in ("path", "knee", "hand"))
        quick, quick_before = rep.get("scene_mean", {}).get("keptQuick"), rep["previous"].get("scene_mean", {}).get("keptQuick")
        ok = ok and (quick is not None and quick_before is not None and quick >= quick_before - QUICK_DROP)
        out.append(("SC-006", ok, f"jitter path {before['jitter']['path']} -> {scene['jitter']['path']}, quick share {quick_before} -> {quick}"))
    else:
        out.append(("SC-006", False, "needs a previous motion (--previous)"))
    return out


def _f(x, unit=""):
    return "-" if x is None else f"{x:g}{unit}"


def _ba(before, now, unit=""):
    return f"{_f(before, unit)} -> {_f(now, unit)}" if before is not None else _f(now, unit)


def lines(rep, count=10):
    """Printed gait and contact lines (contracts/cli.md)."""
    prev = rep.get("previous", {})
    pg = prev.get("gait", {}).get("players", {})
    out = ["gait per player: planted share L/R walk/jog/sprint | slip m/s | bounce m walk/jog/sprint, phase walk/run, in range by band | cadence within 15 % | "
           "jitter cm/frame path/knee/hand"]
    for pid, p in rep["gait"]["players"].items():
        o = pg.get(pid)
        share = "/".join(f"{_f(p['plantedShare'][n]['l'])}/{_f(p['plantedShare'][n]['r'])}" for n, _, _ in gm.BANDS)
        bounce = "/".join(_f(p["bounce"][n]) for n, _, _ in gm.BANDS)
        phase = p["bounce"]["phase"]
        out.append(f"  {pid:16} {share:17} | {_ba(o and o['slip'], p['slip']):13} | {bounce:17} "
                   f"{_f(phase['walk'])}/{_f(phase['run'])} "
                   f"{'/'.join(_f(p['bounce']['inRange'][n]) for n, _, _ in gm.BANDS)} | {_ba(o and o['cadence']['within15'], p['cadence']['within15']):11} | "
                   + "/".join(_ba(o and o['jitter'][j], p['jitter'][j]) for j in ("path", "knee", "hand")))
    s, ps = rep["gait"]["scene"], prev.get("gait", {}).get("scene")
    out.append("scene medians: planted share " + ", ".join(
        f"{n} l {_ba(ps and ps['plantedShare'][n]['l'], s['plantedShare'][n]['l'])}/r {_ba(ps and ps['plantedShare'][n]['r'], s['plantedShare'][n]['r'])}"
        for n, _, _ in gm.BANDS)
               + f"; slip {_ba(ps and ps['slip'], s['slip'], ' m/s')}, contact point {_ba(ps and ps.get('contactSlip'), s['contactSlip'], ' m/s')}"
               + "; bounce in range "
               + "/".join(_ba(ps and ps['bounce']['inRange'][n], s['bounce']['inRange'][n]) for n, _, _ in gm.BANDS)
               + f", phase walk/run {_ba(ps and ps['bounce']['phase']['walk'], s['bounce']['phase']['walk'])}/"
               + f"{_ba(ps and ps['bounce']['phase']['run'], s['bounce']['phase']['run'])}; cadence {_ba(ps and ps['cadence']['within15'], s['cadence']['within15'])}"
               + "; jitter " + ", ".join(f"{j} {_ba(ps and ps['jitter'][j], s['jitter'][j], ' cm')}" for j in s["jitter"]))
    k, pk = rep["contact"], prev.get("contact")
    out.append(f"contact: {_ba(pk and pk['pairs'], k['pairs'])} pairs, deepest {_ba(pk and pk['deepest'], k['deepest'], ' m')}; "
               f"largest contact shift {_f(k['shiftLargest'], ' m')} (step {_f(k['stepLargest'], ' m/frame')})")
    for e in k["events"][:count]:
        out.append(f"  {e['pair'][0]:16} {e['pair'][1]:16} video {e['videoTime']:8.2f} s (frame {e['frame']:4})  "
                   f"{e['parts'][0]:11} in {e['parts'][1]:11} {e['depth'] * 100:5.1f} cm over {e['frames']} frames")
    for name, ok, text in verdicts(rep):
        out.append(f"{name}: {'ok  ' if ok else 'miss'} {text}")
    return out
