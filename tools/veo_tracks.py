#!/usr/bin/env python3
"""Reads Veo's position data as tracks in metres (helper module, not a tool of its own).

Veo supplies positions as a share of a quadrilateral (0..1 in length and width) that comes from four
clicked corners. These corners lie up to several metres off the real ones, and
Veo assumes a length of 105 m. The shares are therefore converted to
metres here with a mapping of our own, which tools/veo_align.py determines from our detections.
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

COLOR_CLASS = {"red": 0, "green": 1}
REFEREE_CLASS = 2


def load_export(veo_dir):
    return json.loads((Path(veo_dir) / "export.json").read_text())


def to_metres(H, xy):
    """Veo shares (n, 2) -> metres on the real pitch (origin kick-off spot, y away from the camera)."""
    xy = np.asarray(xy, float).reshape(-1, 2)
    p = np.column_stack([xy, np.ones(len(xy))]) @ np.asarray(H, float).T
    return p[:, :2] / p[:, 2:3]


def build_tracks(export, H):
    """Veo tracks: {track number: {pts (t, x, y in metres), cls, team, jersey}}.

    cls is the colour class of the shirt per half; goalkeepers wear other colours (-1)."""
    periods = sorted(export["periods"], key=lambda p: p["timeframe"][0])
    match = export.get("match", {})
    own, opp = COLOR_CLASS.get(match.get("ownColor"), -1), COLOR_CLASS.get(match.get("opponentColor"), -1)
    tracks = {}
    for key, objs in export["tracking"].items():
        t = float(key)
        period = next((p for p in periods if p["timeframe"][0] <= t <= p["timeframe"][1]), None)
        if period is None:
            continue
        for o in objs:
            if o[1] not in (0, 1, 2, 3, 4):
                continue
            if o[1] == 4:
                cls, team = REFEREE_CLASS, "referee"
            else:
                is_own = (o[1] in (0, 1)) == (period["own_side"] == "left")
                team = "own" if is_own else "opponent"
                cls = -1 if o[1] in (0, 2) else (own if is_own else opp)
            tr = tracks.setdefault(o[0], {"pts": [], "cls": cls, "team": team, "numbers": Counter()})
            tr["pts"].append((t, o[2], o[3]))
            if int(o[4]) >= 0:
                tr["numbers"][int(o[4])] += 1
    for tr in tracks.values():
        numbers = tr.pop("numbers")
        # the number the track carries most often, as tools/convert_veo.py names the player: a track often starts without one
        tr["jersey"] = numbers.most_common(1)[0][0] if numbers else -1
        pts = np.array(sorted(tr["pts"]))
        tr["pts"] = np.column_stack([pts[:, 0], to_metres(H, pts[:, 1:])])
    return tracks


def assign_ground(people, tracks, ground, classes, gate):
    """Assigns Veo tracks and detected persons on the ground one-to-one in a frame, separately by shirt colour.

    people: list (track number, position); ground: foot points of the boxes in metres (NaN = invalid);
    classes: colour class per box. Returns: list (track number, box index, distance in metres)."""
    pairs = []
    if not people or not len(ground):
        return pairs
    valid = ~np.isnan(ground[:, 0])
    for cls in set(tracks[tid]["cls"] for tid, _ in people):
        rows = [i for i, (tid, _) in enumerate(people) if tracks[tid]["cls"] == cls]
        # tracks without a colour class (goalkeepers) may only take boxes without a team colour
        cols = [j for j in range(len(ground)) if valid[j] and classes[j] == cls]
        if not rows or not cols:
            continue
        cost = np.linalg.norm(np.array([people[i][1] for i in rows])[:, None] - ground[cols][None], axis=2)
        r, c = linear_sum_assignment(np.minimum(cost, gate * 2))
        pairs += [(people[rows[i]][0], cols[j], float(cost[i, j])) for i, j in zip(r, c) if cost[i, j] < gate]
    return pairs


def positions_at(tracks, t):
    """All tracks at video time t: list (track number, position), linear between measurement points."""
    out = []
    for tid, tr in tracks.items():
        pts = tr["pts"]
        i = np.searchsorted(pts[:, 0], t)
        if i == 0 or i == len(pts):
            continue
        a, b = pts[i - 1], pts[i]
        if b[0] - a[0] > 0.7:
            continue
        out.append((tid, a[1:] + (b[1:] - a[1:]) * (t - a[0]) / (b[0] - a[0])))
    return out
