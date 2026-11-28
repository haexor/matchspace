"""Computation building blocks for the detector comparison (tools/detector_bench.py): threshold, tiles, merging the boxes and ball tracks of two models.

Usable without models and without a GPU, so they can be tested without the heavy libraries.
"""
import numpy as np

from veo_ball import MAX_SPEED   # m/s: the ball does not fly faster; same limit as in the ball search

LENSES = ("left", "right")
SAME_BOX_IOU = 0.55       # two boxes must overlap this much to be the same person
SINGLE_CONF = 0.5         # a box only one model sees counts from this confidence upwards
REACH_SLACK_M = 0.7       # m: allowance on the distance the ball can cover (measurement noise)


def filter_by_confidence(det, threshold):
    """Copy of the person detection (format of tools/veo_detect.py) without boxes below the threshold (fifth value)."""
    frames = [{**fr, **{k: [b for b in fr[k] if b[4] >= threshold] for k in LENSES}} for fr in det["frames"]]
    return {**det, "frames": frames}


def box_iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def greedy_nms(boxes, iou=0.5):
    """Boxes (x1, y1, x2, y2, confidence); keeps the most confident of each group of overlapping boxes."""
    kept = []
    for b in sorted(boxes, key=lambda x: -x[4]):
        if all(box_iou(b, k) < iou for k in kept):
            kept.append(b)
    return kept


def tile_origins(length, size, overlap):
    """Starts of the tiles along an axis; the last tile ends flush with the edge."""
    if size <= 0 or not 0 <= overlap < 1:
        raise ValueError("tile size must be positive and the overlap must lie in [0, 1)")
    if length <= size:
        return [0]
    step = max(1, int(size * (1 - overlap)))
    starts = list(range(0, length - size, step))
    return starts + [length - size]


def _fuse_lens(a, b, min_iou, single_conf):
    out, used = [], set()
    for box in a:
        best_iou, best = 0.0, -1
        for j, other in enumerate(b):
            if j not in used and (v := box_iou(box, other)) > best_iou:
                best_iou, best = v, j
        if best_iou >= min_iou:
            used.add(best)
            out.append([round((p + q) / 2, 1) for p, q in zip(box[:4], b[best][:4])] + [(box[4] + b[best][4]) / 2] + list(box[5:]))   # confidence unrounded
        elif box[4] >= single_conf:
            out.append(box)
    out += [other for j, other in enumerate(b) if j not in used and other[4] >= single_conf]
    return out


def fuse_detections(a, b, min_iou=SAME_BOX_IOU, single_conf=SINGLE_CONF):
    """Merges the person detections of two models for the same frames: boxes both see are averaged
    (extra values such as the shirt colour come from a); boxes only one sees are kept from single_conf upwards."""
    if len(a["frames"]) != len(b["frames"]):
        raise ValueError("both detections must cover the same frames")
    if any(fa.get("frame") != fb.get("frame") for fa, fb in zip(a["frames"], b["frames"])):
        raise ValueError("the frame numbers of the two detections do not match")
    frames = [{**fa, **{k: _fuse_lens(fa[k], fb[k], min_iou, single_conf) for k in LENSES}} for fa, fb in zip(a["frames"], b["frames"])]
    return {**a, "frames": frames}


def _reachable(pos, frame, point, fps):
    """Can the ball make the way from the last known point before to `point` and on to the next one after?"""
    known = np.flatnonzero(~np.isnan(pos[:, 0]))
    before, after = known[known < frame], known[known > frame]
    for other, gap in ((before[-1:], lambda g: frame - g), (after[:1], lambda g: g - frame)):
        for g in other:
            if np.linalg.norm(point - pos[g]) > MAX_SPEED * gap(g) / fps + REACH_SLACK_M:
                return False
    return True


def merge_ball_tracks(primary, secondary, fps):
    """Fills gaps of the ball track `primary` (n, 2) with points from `secondary`, as far as the ball can reach them from its known
    neighbouring points. Returns: (track, number of added frames)."""
    if primary.shape != secondary.shape:
        raise ValueError("both ball tracks must have the same number of frames")
    merged = primary.copy()
    gaps = np.flatnonzero(np.isnan(primary[:, 0]) & ~np.isnan(secondary[:, 0]))
    added = 0
    for f in gaps:
        if _reachable(merged, f, secondary[f], fps):
            merged[f] = secondary[f]
            added += 1
    return merged, added
