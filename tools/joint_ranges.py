"""The human joint ranges of the whole body, and where poses leave them (feature 027, research R2, R4).

The table is one file shared with the viewer: web/app/lib/scene/joint-ranges.json (contract
specs/027-natural-body/contracts/joint-ranges.md). Its values are never copied into code.

- `load(path)`: the table.
- `limit(entry, angles, side)`: the limit (degrees) of one entry per frame; `by` entries interpolate linearly on another angle of the same
  side and hold their end values beyond the points.
- `excess(angles, table)`: per key of tools/joint_angles.py, the degrees beyond `max` (negative inside, NaN where undefined). Only entries
  with `scope` "scene" are measured: forearm, wrist and the elbow's overstretch exist only on the viewer's figure.
- `violations(excess, table)`: excess beyond the tolerance.
- `rule(joints)`: the motion check's rule "Joint range" on joints (T, P, 20, 3).
- `summary(...)`, `listing(...)`: counts per joint and direction.

Tests: tests/test_joint_ranges.py, tests/test_joint_ranges_table.py.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import joint_angles  # noqa: E402

TABLE = Path(__file__).resolve().parent.parent / "web" / "app" / "lib" / "scene" / "joint-ranges.json"
SIDED = ("ankle", "knee", "hip", "shoulder", "elbow", "forearm", "wrist")


def load(path=None) -> dict:
    return json.loads(Path(path or TABLE).read_text())


def keys(entry) -> list:
    """The angle keys of tools/joint_angles.py an entry covers."""
    base = f"{entry['joint']}.{entry['direction']}"
    return [f"{base}.{side}" for side in "lr"] if entry["joint"] in SIDED else [base]


def limit(entry, angles, side=None):
    """Limit (degrees) of an entry for every frame of `angles`."""
    by = entry.get("by")
    if not by:
        return float(entry["max"])
    key = by["angle"] + (f".{side}" if side else "")
    x, y = np.array(by["points"], float).T
    other = angles[key]
    return np.where(np.isnan(other), np.nan, np.interp(np.nan_to_num(other), x, y))


def excess(angles, table) -> dict:
    """{key: degrees beyond max (...)} for every scene entry; NaN where the angle or its limit is undefined."""
    out = {}
    for entry in table["joints"]:
        if entry["scope"] != "scene":
            continue
        for key in keys(entry):
            side = key[-1] if entry["joint"] in SIDED else None
            out[key] = angles[key] - limit(entry, angles, side)
    return out


def violations(over, table) -> dict:
    """{key: bool (...)}: beyond max by more than the tolerance."""
    with np.errstate(invalid="ignore"):
        return {key: np.nan_to_num(v, nan=-np.inf) > table["tolerance"] for key, v in over.items()}


def rule(joints, table=None, angles=None):
    """Rule "Joint range" on joints (T, P, 20, 3): (bad (T, P), largest excess (T, P), label of the worst key (T, P), excess per key).

    angles: those of tools/joint_angles.py for the same joints, if already computed."""
    table = table or load()
    over = excess(joint_angles.angles(joints) if angles is None else angles, table)
    names = sorted(over)
    stack = np.stack([np.nan_to_num(over[k], nan=-np.inf) for k in names])
    worst = stack.argmax(axis=0)
    largest = stack.max(axis=0)
    bad = largest > table["tolerance"]
    labels = np.where(bad, np.array(names, dtype=object)[worst], "")
    return bad, np.where(bad, largest, 0.0), labels, over


def summary(over, table, present=None) -> dict:
    """Per key with violations: count, share of the measured player-frames, median and largest excess."""
    out = {}
    bad = violations(over, table)
    for key in sorted(over):
        here = ~np.isnan(over[key]) if present is None else present & ~np.isnan(over[key])
        hit = bad[key] & here
        if hit.any():
            values = over[key][hit]
            out[key] = {"count": int(hit.sum()), "share": round(float(hit.sum() / max(here.sum(), 1)), 5),
                        "median": round(float(np.median(values)), 1), "largest": round(float(values.max()), 1)}
    return out


def listing(over, table, ids, first, fps, present, count=3) -> list:
    """Printed lines under the rule: per joint and direction, the count, median and largest excess, and the worst player-frames."""
    lines = []
    bad = violations(over, table)
    for key, s in summary(over, table, present).items():
        v = np.where(bad[key] & present, over[key], -np.inf)
        worst = []
        for flat in np.argsort(-v, axis=None, kind="stable")[:count]:
            f, k = np.unravel_index(flat, v.shape)
            if np.isfinite(v[f, k]):
                worst.append(f"{ids[k]} {(first + f) / fps:.1f}s ({v[f, k]:.0f}°)")
        lines.append(f"      {key:34s} {s['count']:6d} ({s['share']:6.2%}), excess median {s['median']:.0f}° largest {s['largest']:.0f}°"
                     + (("  worst: " + ", ".join(worst)) if worst else ""))
    return lines
