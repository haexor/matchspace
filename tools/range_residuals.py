"""Where a built scene's joints leave the range table (feature 028, research R1).

`residuals(players)` counts, per joint, direction and side, the player-frames whose excess is beyond the table's tolerance, the deepest
excess, and, for the foot's turn and the knee's overstretch, the knee bend those frames have. It is the before/after measure of every
028 story beside the motion check's "Joint range" rule (which reports shares, not the knee bend behind them).

Run: .venv/bin/python tools/range_residuals.py SCENE_FOLDER [SCENE_FOLDER ...]
Tests: tests/test_range_residuals.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import check_motion  # noqa: E402
import joint_angles  # noqa: E402
import joint_ranges  # noqa: E402

KNEE_KEYS = ("ankle.footTurnIn", "ankle.footTurnOut", "knee.extension")   # whose knee bend is reported
LOW_BEND = 30.0   # degrees: the share of frames with less knee bend than this is reported


def residuals(players, table=None) -> dict:
    """players: iterable of (T, 20, 3) joints of one player each, only frames where the player is present.

    Returns {"frames": player-frames, "keys": {key: {"frames", "deepest", "kneeMedian", "kneeBelow30"}}} sorted by frames, most first;
    the knee fields only for KNEE_KEYS (None otherwise)."""
    table = joint_ranges.load() if table is None else table
    tolerance = table["tolerance"]
    total = 0
    found: dict = {}
    for joints in players:
        joints = np.asarray(joints, float)
        if not len(joints):
            continue
        total += len(joints)
        angles = joint_angles.angles(joints)
        for key, over in joint_ranges.excess(angles, table).items():
            over = np.nan_to_num(np.asarray(over, float))
            bad = over > tolerance
            if not bad.any():
                continue
            entry = found.setdefault(key, {"frames": 0, "deepest": 0.0, "bends": []})
            entry["frames"] += int(bad.sum())
            entry["deepest"] = max(entry["deepest"], float(over[bad].max()))
            if key.rsplit(".", 1)[0] in KNEE_KEYS:
                side = key.rsplit(".", 1)[1]
                entry["bends"].extend(np.asarray(angles[f"knee.flexion.{side}"], float)[bad].tolist())
    keys = {}
    for key, entry in sorted(found.items(), key=lambda kv: -kv[1]["frames"]):
        bends = np.array(entry.pop("bends"))
        has = key.rsplit(".", 1)[0] in KNEE_KEYS and len(bends)
        keys[key] = {"frames": entry["frames"], "deepest": round(entry["deepest"], 1),
                     "kneeMedian": round(float(np.nanmedian(bends)), 1) if has else None,
                     "kneeBelow30": round(float(np.mean(bends < LOW_BEND)), 3) if has else None}
    return {"frames": total, "keys": keys}


def scene_players(folder):
    """The players' joints of a built scene, each (T, 20, 3) over the frames it is present."""
    _, _, _, present, joints = check_motion.load(folder)
    if joints is None:
        return []
    raw, _, slots, _ = joints
    return [raw[present[:, slot], s].astype(float) for s, slot in enumerate(slots) if present[:, slot].any()]


def text(name, result, count=8) -> str:
    lines = [f"{name}: {result['frames']} player-frames"]
    for key, e in list(result["keys"].items())[:count]:
        knee = f", knee bend median {e['kneeMedian']:.0f}°, below 30°: {e['kneeBelow30']:.0%}" if e["kneeMedian"] is not None else ""
        share = e["frames"] / max(result["frames"], 1)
        lines.append(f"  {key}: {e['frames']} frames ({share:.2%}), deepest {e['deepest']:.0f}°{knee}")
    return "\n".join(lines)


def main(argv=None) -> int:
    for folder in (sys.argv[1:] if argv is None else argv):
        print(text(Path(folder).name, residuals(scene_players(folder))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
