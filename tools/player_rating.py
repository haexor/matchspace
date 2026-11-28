#!/usr/bin/env python3
"""Match values and match rating per player from the measured paths of a scene (or of a whole match).

From the paths (tracks.bin, positions only) and the ball contacts (meta.json `ballContacts`) the following is measured per player: distance covered, top speed, sprints, ball contacts.
From this two things arise, both only from measured values, nothing is estimated or entered:
- Values for the player profile (web/profile.js), as far as they can be measured: pace (from the top speed), acceleration (from the greatest acceleration), stamina
  (from the distance covered per minute compared with the others). Everything else (dribbling, duels, shooting, passing) stays at the default until it can be measured.
- A match rating from 1 to 10: how much a player has achieved in this match compared with the others (mean of the distances from the average of all
  players in each measured quantity, 6 = average). It needs enough players (MIN_PEERS) and enough time seen (MIN_SECONDS); otherwise it stays empty.

A short scene (seconds) says little about stamina and rating: the values are meant for whole matches and are not output when there is too little time.

Usage:
    .venv/bin/python tools/player_rating.py SZENENORDNER [--schreiben]
--schreiben stores `profile` (ratings, match) per player in meta.json; the viewer (web/spielen.html) reads the values from there.
"""
import argparse
import json
from pathlib import Path

import numpy as np

SMOOTH_S = 0.5            # s: window over which the speed is smoothed (track noise)
SPRINT_MS = 5.5           # m/s: from here a run counts as a sprint ...
SPRINT_MIN_S = 1.0        # ... if it lasts at least this long
ACCEL_WINDOW_S = 1.0      # s: window over which the acceleration is measured
MIN_SECONDS = 30.0        # s of time seen from which stamina and rating say something
MIN_PEERS = 4             # players with enough data from which a comparison is possible
PACE_RANGE = (4.6, 8.8)   # m/s: top speed corresponding to value 0 and 99 (same as physicsOf in web/profile.js)
ACCEL_RANGE = (2.0, 5.5)  # m/s²: greatest acceleration corresponding to value 0 and 99
STAMINA_AROUND = 70       # stamina value for the mean distance covered per minute; each standard deviation more: +15
WEIGHTS = {"distancePerMin": 1.0, "topSpeed": 1.0, "sprintsPerMin": 0.7, "touchesPerMin": 0.8}   # weights of the quantities in the rating


def smooth(v, n):
    """Moving average over n frames (NaN-safe: only valid values)."""
    if n <= 1:
        return v
    ok = ~np.isnan(v)
    k = np.ones(n)
    # numpy's "same" returns max(len(v), n) values. Crop the full
    # convolution explicitly so short tracks still produce one value per frame.
    start = (n - 1) // 2
    stop = start + len(v)
    num = np.convolve(np.where(ok, v, 0.0), k, "full")[start:stop]
    den = np.convolve(ok.astype(float), k, "full")[start:stop]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = num / den
    out[den == 0] = np.nan
    return out


def speeds(xy, fps):
    """Speed (m/s) per frame from a track (frames, 2); NaN where the track is missing."""
    step = np.linalg.norm(np.diff(xy, axis=0), axis=1) * fps
    return smooth(np.concatenate([step, [np.nan]]), max(1, round(SMOOTH_S * fps)))


def sprint_count(v, fps):
    """Number of sprints: contiguous runs above SPRINT_MS of at least SPRINT_MIN_S."""
    fast = np.nan_to_num(v, nan=0.0) > SPRINT_MS
    count, run = 0, 0
    for f in list(fast) + [False]:
        if f:
            run += 1
        else:
            if run >= SPRINT_MIN_S * fps:
                count += 1
            run = 0
    return count


def stats_of(xy, fps, touches=0):
    """Measured values of a player from his track (frames, 2). seconds = time seen; quantities per minute only with enough time, otherwise None."""
    seen = ~np.isnan(xy[:, 0])
    seconds = float(seen.sum()) / fps
    v = speeds(xy, fps)
    if seconds < 1.0 or np.isnan(v).all():
        return {"seconds": seconds, "distance": 0.0, "topSpeed": None, "maxAccel": None, "sprints": 0, "touches": touches}
    both = seen[:-1] & seen[1:]
    distance = float(np.nansum(np.where(both, np.linalg.norm(np.diff(xy, axis=0), axis=1), 0.0)))
    # top speed: 98th percentile of the smoothed speed (a single jump of the track does not count)
    top = float(np.nanpercentile(v, 98))
    window = max(2, round(ACCEL_WINDOW_S * fps))
    accel = (v[window:] - v[:-window]) * fps / window if len(v) > window else np.array([np.nan])
    max_accel = float(np.nanpercentile(accel, 98)) if not np.isnan(accel).all() else None
    return {"seconds": seconds, "distance": distance, "topSpeed": top, "maxAccel": max_accel, "sprints": sprint_count(v, fps), "touches": touches}


def per_minute(s):
    """Quantities per minute or None if too little time was seen."""
    if s["seconds"] < MIN_SECONDS:
        return None
    m = s["seconds"] / 60.0
    return {"distancePerMin": s["distance"] / m, "topSpeed": s["topSpeed"], "sprintsPerMin": s["sprints"] / m, "touchesPerMin": s["touches"] / m}


def scale(x, lo, hi):
    return int(round(99 * min(1.0, max(0.0, (x - lo) / (hi - lo)))))


def ratings_of(stats, peers):
    """Profile values (0 to 99) from the measured values of a player; only what can be measured. peers: list of the quantities per minute of the comparison players (free of None)."""
    out = {}
    if stats["topSpeed"] is not None and stats["seconds"] >= MIN_SECONDS:
        out["pace"] = scale(stats["topSpeed"], *PACE_RANGE)
    if stats["maxAccel"] is not None and stats["seconds"] >= MIN_SECONDS:
        out["acceleration"] = scale(stats["maxAccel"], *ACCEL_RANGE)
    pm = per_minute(stats)
    if pm and len(peers) >= MIN_PEERS:
        dist = np.array([p["distancePerMin"] for p in peers])
        sd = float(dist.std())
        if sd > 1e-6:
            out["stamina"] = int(round(min(99, max(1, STAMINA_AROUND + 15 * (pm["distancePerMin"] - dist.mean()) / sd))))
    return out


def match_rating(stats, peers):
    """Match rating 1 to 10 relative to the others: weighted mean of the distances from the average (in standard deviations), 6 = average. None without enough data."""
    pm = per_minute(stats)
    if pm is None or len(peers) < MIN_PEERS:
        return None
    total, weight = 0.0, 0.0
    for key, w in WEIGHTS.items():
        values = np.array([p[key] for p in peers if p.get(key) is not None], float)
        if len(values) < MIN_PEERS or pm[key] is None:
            continue
        sd = float(values.std())
        if sd < 1e-9:
            continue
        total += w * (pm[key] - values.mean()) / sd
        weight += w
    if weight == 0:
        return None
    return round(float(min(10.0, max(1.0, 6.0 + 1.2 * total / weight))), 1)


def analyse(scene_dir):
    """Measured values, profile values and rating for each player of the scene: {id: {stats, ratings, match}}."""
    d = Path(scene_dir)
    meta = json.loads((d / "meta.json").read_text())
    t = meta["tracks"]
    raw = np.fromfile(d / t["file"], dtype="<i2").reshape(meta["frames"], len(meta["entities"]), 3)
    xy = raw[:, :, :2].astype(float) * t["scale"]
    xy[raw[:, :, 0] == t["missing"]] = np.nan
    touches = {}
    for c in meta.get("ballContacts", []):
        if c.get("player"):
            touches[c["player"]] = touches.get(c["player"], 0) + 1
    ids = [(i, e["id"]) for i, e in enumerate(meta["entities"]) if e["kind"] == "player" and e.get("team") != "referee"]
    stats = {pid: stats_of(xy[:, i], meta["fps"], touches.get(pid, 0)) for i, pid in ids}
    minute = {pid: per_minute(s) for pid, s in stats.items()}
    result = {}
    for pid, s in stats.items():
        others = [m for q, m in minute.items() if m and q != pid]
        result[pid] = {"stats": s, "ratings": ratings_of(s, others), "match": match_rating(s, others)}
    return meta, result


def main(a):
    meta, result = analyse(a.szene)
    for pid, r in result.items():
        s = r["stats"]
        top = f"{s['topSpeed'] * 3.6:.1f} km/h" if s["topSpeed"] else "–"
        print(f"{pid:16s} {s['seconds']:6.1f} s  {s['distance']:7.1f} m  Top speed {top:>10s}  Sprints {s['sprints']:2d}  Contacts {s['touches']:2d}  Values {r['ratings']}  Rating {r['match']}")
    if a.schreiben:
        for e in meta["entities"]:
            if e["id"] in result:
                r = result[e["id"]]
                e["profile"] = {"ratings": r["ratings"], "match": {"rating": r["match"], "seconds": round(r["stats"]["seconds"], 1), "distance": round(r["stats"]["distance"], 1),
                                                                  "topSpeed": None if r["stats"]["topSpeed"] is None else round(r["stats"]["topSpeed"], 2),
                                                                  "sprints": r["stats"]["sprints"], "touches": r["stats"]["touches"]}}
        (Path(a.szene) / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        print("-> meta.json (profile per player)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("szene")
    ap.add_argument("--schreiben", action="store_true")
    main(ap.parse_args())
