"""Rechenbausteine für den Detektorvergleich (tools/detector_bench.py): Schwelle, Kacheln, Boxen und Ballspuren zweier Modelle verbinden.

Ohne Modelle und ohne Grafikkarte nutzbar, damit sie sich ohne die schweren Bibliotheken prüfen lassen.
"""
import numpy as np

from veo_ball import MAX_SPEED   # m/s: schneller fliegt der Ball nicht; dieselbe Grenze wie bei der Ballsuche

LENSES = ("left", "right")
SAME_BOX_IOU = 0.55       # so stark müssen sich zwei Boxen überdecken, um dieselbe Person zu sein
SINGLE_CONF = 0.5         # Box, die nur ein Modell sieht, zählt erst ab dieser Sicherheit
REACH_SLACK_M = 0.7       # m: Spielraum auf die Strecke, die der Ball schaffen kann (Messrauschen)


def filter_by_confidence(det, threshold):
    """Kopie der Personenerkennung (Format von tools/veo_detect.py) ohne Boxen unter der Schwelle (fünfter Wert)."""
    frames = [{**fr, **{k: [b for b in fr[k] if b[4] >= threshold] for k in LENSES}} for fr in det["frames"]]
    return {**det, "frames": frames}


def box_iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def greedy_nms(boxes, iou=0.5):
    """Boxen (x1, y1, x2, y2, Sicherheit); behält je Gruppe überlappender Boxen die sicherste."""
    kept = []
    for b in sorted(boxes, key=lambda x: -x[4]):
        if all(box_iou(b, k) < iou for k in kept):
            kept.append(b)
    return kept


def tile_origins(length, size, overlap):
    """Anfänge der Kacheln entlang einer Achse; die letzte Kachel schließt bündig mit dem Rand ab."""
    if size <= 0 or not 0 <= overlap < 1:
        raise ValueError("Kachelgröße muss positiv und die Überlappung in [0, 1) liegen")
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
            out.append([round((p + q) / 2, 1) for p, q in zip(box[:4], b[best][:4])] + [(box[4] + b[best][4]) / 2] + list(box[5:]))   # Sicherheit ungerundet
        elif box[4] >= single_conf:
            out.append(box)
    out += [other for j, other in enumerate(b) if j not in used and other[4] >= single_conf]
    return out


def fuse_detections(a, b, min_iou=SAME_BOX_IOU, single_conf=SINGLE_CONF):
    """Verschmilzt die Personenerkennungen zweier Modelle für dieselben Bilder: Boxen, die beide sehen, werden gemittelt
    (Zusatzwerte wie die Trikotfarbe stammen von a); Boxen, die nur eines sieht, bleiben ab single_conf."""
    if len(a["frames"]) != len(b["frames"]):
        raise ValueError("beide Erkennungen müssen dieselben Bilder abdecken")
    if any(fa.get("frame") != fb.get("frame") for fa, fb in zip(a["frames"], b["frames"])):
        raise ValueError("die Bildnummern beider Erkennungen stimmen nicht überein")
    frames = [{**fa, **{k: _fuse_lens(fa[k], fb[k], min_iou, single_conf) for k in LENSES}} for fa, fb in zip(a["frames"], b["frames"])]
    return {**a, "frames": frames}


def _reachable(pos, frame, point, fps):
    """Schafft der Ball den Weg vom letzten bekannten Punkt davor und zum nächsten danach zu `point`?"""
    known = np.flatnonzero(~np.isnan(pos[:, 0]))
    before, after = known[known < frame], known[known > frame]
    for other, gap in ((before[-1:], lambda g: frame - g), (after[:1], lambda g: g - frame)):
        for g in other:
            if np.linalg.norm(point - pos[g]) > MAX_SPEED * gap(g) / fps + REACH_SLACK_M:
                return False
    return True


def merge_ball_tracks(primary, secondary, fps):
    """Füllt Lücken der Ballspur `primary` (n, 2) mit Punkten von `secondary`, soweit der Ball sie von seinen bekannten
    Nachbarpunkten aus erreichen kann. Rückgabe: (Spur, Anzahl ergänzter Bilder)."""
    if primary.shape != secondary.shape:
        raise ValueError("beide Ballspuren müssen gleich viele Bilder haben")
    merged = primary.copy()
    gaps = np.flatnonzero(np.isnan(primary[:, 0]) & ~np.isnan(secondary[:, 0]))
    added = 0
    for f in gaps:
        if _reachable(merged, f, secondary[f], fps):
            merged[f] = secondary[f]
            added += 1
    return merged, added
