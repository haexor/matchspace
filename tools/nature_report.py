"""Joint range and natural gait sections of the motion report (helper module of tools/motion_report.py, feature 027,
specs/027-natural-body/contracts/naturalness-report.md).

`section(folder)` measures one motion: joints against the range table (tools/joint_ranges.py) and gait against the published norms per
speed band (tools/gait_nature.py). `verdicts(nature)` checks SC-001, SC-003, SC-004 and SC-005 of specs/027-natural-body. `lines(rep)`
prints both, with before -> after when the report has a previous motion. Tests: tests/test_nature_report.py.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gait_nature as gn  # noqa: E402
import gait_report  # noqa: E402
import joint_angles  # noqa: E402
import joint_ranges  # noqa: E402
import track_file  # noqa: E402
import visible_faults  # noqa: E402

WORST = 10              # worst player-frames kept in the report
SC001_SHARE, SC001_LARGEST = 0.005, 5.0
SC003_INSIDE, SC004_CROUCH, SC005_INSIDE = 0.9, 0.05, 0.9


def _r(x, digits=4):
    return None if x is None or not np.isfinite(x) else round(float(x), digits)


def joint_section(ids, grounded, present, fps, table):
    """Joint range numbers of a motion: grounded joints (T, P, 20, 3), present (T, P)."""
    joints = np.where(present[..., None, None], grounded, np.nan)
    bad, largest, labels, over = joint_ranges.rule(joints, table, joint_angles.angles(joints))
    bad &= present
    total = int(present.sum())
    worst = []
    order = np.argsort(-np.where(bad, largest, -np.inf), axis=None, kind="stable")[:WORST]
    for flat in order:
        f, p = np.unravel_index(flat, bad.shape)
        if bad[f, p]:
            worst.append({"player": ids[p], "frame": int(f), "time": round(f / fps, 2), "key": str(labels[f, p]),
                          "excess": round(float(largest[f, p]), 1)})
    return {"frames": int(bad.sum()), "share": float(bad.sum() / max(total, 1)), "largest": float(largest[bad].max()) if bad.any() else 0.0,
            "keys": joint_ranges.summary(over, table, present), "worst": worst}


def ball_path(folder):
    """Ball positions (T, 2) of the scene in `folder`, or None without a ball."""
    meta = json.loads((Path(folder) / "meta.json").read_text())
    balls = [i for i, e in enumerate(meta["entities"]) if e["kind"] == "ball"]
    return track_file.read_tracks(Path(folder), meta)[:, balls[0], :2].astype(float) if balls else None


def section(folder) -> dict:
    """{"nature": {...}} of the motion in `folder`."""
    ids, world, grounded, ground, I, fps = gait_report.load_world(Path(folder))
    table = joint_ranges.load()
    if not ids:
        return {"nature": {"version": table["version"], "jointRange": None, "gait": None, "players": {}, "crouch": None, "verdicts": []}}
    present = ~np.isnan(ground[..., 0]) & ~np.isnan(grounded[:, :, 0, 0])
    nature = gn.scene_nature(world, ground, present, fps, I, ball=ball_path(folder))
    arm = [s["armSwing"] for s in nature["steps"] if np.isfinite(s["armSwing"])]
    out = {"version": table["version"], "jointRange": joint_section(ids, grounded, present, fps, table), "gait": nature["bands"],
           "players": {ids[p]: bands for p, bands in nature["playerBands"].items()},
           "crouch": nature["crouch"], "movingFrames": nature["movingFrames"],
           "armSwing": {"strides": len(arm), "opposite": float(np.mean([gn.inside("armSwing", "walk", a) for a in arm])) if arm else None},
           "faults": visible_faults.scene_shares(folder, ids, grounded, ground, present, fps, I)}
    out["verdicts"] = [list(v) for v in verdicts(out)]
    return {"nature": out}


def verdicts(nature):
    """[(criterion, ok, value text)] for SC-001, SC-003, SC-004 and SC-005 of specs/027-natural-body."""
    out = []
    j = nature["jointRange"]
    out.append(("SC-001", j["share"] <= SC001_SHARE and j["largest"] <= SC001_LARGEST,
                f"{j['share']:.2%} of player-frames beyond a range (at most {SC001_SHARE:.1%}), largest {j['largest']:.1f}° (at most {SC001_LARGEST:g}°)"))
    fixed_by_video = {"stepRate", "stepLength"}
    judged_measures = [m for m in gn.MEASURES if m != "armSwing" and m not in fixed_by_video]
    misses = [f"{m} {band} {e[m]['inside']}" for band, e in nature["gait"].items() for m in judged_measures
              if e[m] is not None and e[m]["inside"] < SC003_INSIDE]
    judged = sum(1 for e in nature["gait"].values() for m in judged_measures if e[m] is not None)
    out.append(("SC-003", judged > 0 and not misses, f"{judged - len(misses)} of {judged} measures with 90 % of steps inside"
                + (f"; below: {', '.join(misses)}" if misses else "")))
    c = nature["crouch"]
    out.append(("SC-004", c is not None and c <= SC004_CROUCH, f"crouched in {'-' if c is None else f'{c:.1%}'} of moving frames"))
    a = nature["armSwing"]["opposite"]
    out.append(("SC-005", a is not None and a >= SC005_INSIDE,
                f"arms opposite to the legs in {'-' if a is None else f'{a:.0%}'} of {nature['armSwing']['strides']} strides"))
    return out


def _f(x, unit=""):
    return "-" if x is None else f"{x:g}{unit}"


def _ba(before, now, unit=""):
    return f"{_f(before, unit)} -> {_f(now, unit)}" if before is not None else _f(now, unit)


def _ba_share(before, now):
    return f"{before:.2%} -> {now:.2%}" if before is not None else f"{now:.2%}"


def _ba_fixed(before, now, digits=1, unit=""):
    fmt = f"{{:.{digits}f}}{unit}"
    return f"{fmt.format(before)} -> {fmt.format(now)}" if before is not None else fmt.format(now)


def _cell(entry):
    return "n/a" if entry is None else f"{entry['median']:g} [{entry['range'][0]:g}..{entry['range'][1]:g}] {entry['inside']:.0%}"


def lines(rep, count=10):
    """Printed joint range and natural gait lines (contracts/naturalness-report.md)."""
    n = rep.get("nature")
    if not n or n["jointRange"] is None:
        return ["joint range: no poses"]
    p = rep.get("previous", {}).get("nature") or {}
    pj = p.get("jointRange") or {}
    j = n["jointRange"]
    out = [f"joint range (table v{n['version']}): {_ba(pj.get('frames'), j['frames'])} player-frames beyond a range "
           f"({_ba_share(pj.get('share'), j['share'])}), largest {_ba_fixed(pj.get('largest'), j['largest'], unit='°')}"]
    keys = sorted(set(j["keys"]) | set(pj.get("keys", {})), key=lambda k: -j["keys"].get(k, {"count": 0})["count"])
    for key in keys:
        now, before = j["keys"].get(key), pj.get("keys", {}).get(key)
        share = lambda value: "-" if value is None else f"{value:.2%}"
        now_share = now["share"] if now else 0.0
        before_share = before["share"] if before else None
        out.append(f"  {key:34s} {_ba(before and before['count'], now and now['count'] or 0):>12} frames, "
                   f"share {share(before_share) + ' -> ' if before else ''}{share(now_share)}, "
                   f"largest {_ba(before and before['largest'], now and now['largest'], '°')}")
    for w in j["worst"][:count]:
        out.append(f"    {w['player']:16} {w['time']:7.2f} s (frame {w['frame']:4})  {w['key']:30s} {w['excess']:5.1f}°")
    out.append("natural gait per band: median [published range] share of steps inside")
    pg = p.get("gait") or {}
    for band, entry in n["gait"].items():
        before = pg.get(band)
        if (not entry["steps"] and not entry["crouch"]["moving"]
                and not (before and (before["steps"] or before["crouch"]["moving"]))):
            continue
        out.append(f"  {band:6} {_ba(before and before['steps'], entry['steps'])} steps, crouch "
                   f"{_ba(before and before['crouch']['share'], entry['crouch']['share'])}")
        for m in gn.MEASURES:
            out.append(f"    {m:11} {(_cell(before[m]) + ' -> ') if before else ''}{_cell(entry[m])}")
    if n.get("faults"):
        pf = p.get("faults") or {}
        out.append("visible faults (share of player-frames): " + ", ".join(
            f"{rule.lower()} {(f'{pf[rule]:.1%} -> ') if rule in pf and pf[rule] is not None else ''}"
            f"{'n/a' if share is None else f'{share:.1%}'}" for rule, share in n["faults"].items()))
    for name, ok, text in n["verdicts"]:
        out.append(f"natural body {name}: {'ok  ' if ok else 'miss'} {text}")
    return out


def build_counts(result) -> dict:
    """Counts for the build output and meta.motion.nature from a tools/check_motion.check result (information only)."""
    here = result["present"]
    found, values, labels = result["found"], result["values"], result["labels"]
    if "Joint range" not in found:
        return {}
    bad = found["Joint range"] & here
    largest = np.where(bad, values["Joint range"], -np.inf)
    worst = np.unravel_index(int(np.argmax(largest)), largest.shape) if bad.any() else None
    return {"version": result["jointRange"]["table"]["version"], "frames": int(bad.sum()), "share": _r(bad.sum() / max(int(here.sum()), 1)),
            "largest": _r(float(largest[worst]), 1) if worst else 0.0, "key": str(labels["Joint range"][worst]) if worst else None,
            "crouch": result["nature"]["crouch"], "gaitFrames": int((found["Gait range"] & here).sum()),
            "faults": visible_faults.counts(result)}


def build_line(counts) -> str:
    crouch = "-" if counts["crouch"] is None else f"{counts['crouch']:.1%}"
    worst = f" ({counts['key']})" if counts["key"] else ""
    return (f"Joint range: {counts['frames']} player-frames beyond ({counts['share']:.2%}), largest {counts['largest']}°{worst}; "
            f"crouched in {crouch} of moving frames"
            + "".join(f"; {rule.lower()} {'n/a' if share is None else f'{share:.1%}'}"
                     for rule, share in (counts.get("faults") or {}).items()))
