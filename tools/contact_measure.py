"""Contact between players in a stored motion (helper module of tools/motion_report.py, 023 US1, research R7).

For every pair of players closer than NEAR (pelvis to pelvis) in a frame, the deepest overlap of their body volumes (tools/body_volumes.py)
is measured. Frames of one pair with an overlap deeper than MIN_DEPTH, at most GAP frames apart, form one event: its deepest depth, the
parts, the frames and the video time. A player's radii follow their stature, taken from the median thigh length of the stored poses.

Tests: tests/test_contact_measure.py.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import body_volumes  # noqa: E402

NEAR = 1.5          # m between pelvises from which a pair is checked
MIN_DEPTH = 0.01    # m: overlap that counts (SC-005 tolerance)
GAP = 2             # frames: overlaps of one pair closer than this belong to one event
MIN_THIGH = 0.2     # m: a shorter median thigh is no reading of the stature; the radii of body_volumes.REFERENCE are taken


def _r(x, digits=3):
    return round(float(x), digits)


def player_radii(joints, I):
    """Radii of a player's volumes from the median thigh length of their poses (T, 20, 3)."""
    thigh = np.nanmedian(np.concatenate([np.linalg.norm(joints[:, I[s + "Knee"]] - joints[:, I[s + "Hip"]], axis=1) for s in "lr"]))
    if not np.isfinite(thigh) or thigh < MIN_THIGH:
        return body_volumes.radii({"lKnee": body_volumes.REFERENCE * body_volumes.SHARE["thigh"] * body_volumes.CHAIN_SHARE})
    return body_volumes.radii({"lKnee": float(thigh)})


def events(world, ids, I, fps, start=0.0, min_depth=MIN_DEPTH):
    """Contact events, deepest first. world: (T, P, 20, 3) joints on the pitch, NaN where a player is absent; ids: P player ids."""
    T, P = world.shape[:2]
    radii = [player_radii(world[:, p], I) if np.isfinite(world[:, p, 0, 0]).any() else None for p in range(P)]
    hits = {}
    pelvis = world[:, :, I["pelvis"], :2]
    for t in range(T):
        for a in range(P):
            if radii[a] is None or not np.isfinite(pelvis[t, a, 0]):
                continue
            for b in range(a + 1, P):
                if radii[b] is None or not np.isfinite(pelvis[t, b, 0]) or np.linalg.norm(pelvis[t, a] - pelvis[t, b]) > NEAR:
                    continue
                depth, part_a, part_b, _ = body_volumes.overlap(world[t, a], radii[a], world[t, b], radii[b])
                if depth > min_depth:
                    hits.setdefault((a, b), []).append((t, depth, part_a, part_b))
    out = []
    for (a, b), frames in hits.items():
        group = [frames[0]]
        for hit in frames[1:] + [None]:
            if hit is not None and hit[0] - group[-1][0] <= GAP:
                group.append(hit)
                continue
            t, depth, part_a, part_b = max(group, key=lambda h: (h[1], -h[0]))
            (first, first_part), (second, second_part) = sorted([(ids[a], part_a), (ids[b], part_b)])
            out.append({"pair": [first, second], "parts": [first_part, second_part], "depth": _r(depth), "frames": len(group), "frame": int(t),
                        "videoTime": _r(start + t / fps, 2)})
            if hit is not None:
                group = [hit]
    out.sort(key=lambda e: (-e["depth"], e["pair"], e["frame"]))
    return out


def summary(found, gait_meta=None):
    """The contact section of the report: events, pairs, deepest, and the pipeline's largest contact shift (meta.motion.gait) if known."""
    g = gait_meta or {}
    return {"events": found, "pairs": len({tuple(e["pair"]) for e in found}), "deepest": found[0]["depth"] if found else 0.0,
            "shiftLargest": g.get("contactLargestShift"), "stepLargest": g.get("contactLargestStep")}
