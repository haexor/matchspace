#!/usr/bin/env python3
"""Match analysis on the paths of a finished scene: offside (objective 1) and free shooting lane (objective 3).

Works only on what every scene (web/data/<scene>/) contains: paths (tracks.bin), teams and the ball contacts with player (meta.json:
`ballContacts`, from tools/ball_outlook.py). It is thus independent of camera and video and applies to any perspective from which paths come.

Attacking direction: per team +1 (goal at +length/2) or -1. It is in meta.json under periods[].attack but is not guessed:
without it no statement. (In whole matches it follows from the goalkeeper, see tools/own_scene.py; in short scenes the goalkeeper is often not in the picture.)

Offside (law 11, simplified): at a player's contact (pass or shot) a teammate is offside if he is in the opponent's half closer
to the goal line than the ball and the second-last opponent. Measured with the hip (track), not with the foremost body part: tolerance
ABS_TOL m; closer cases are marked `close`, not decided. A suspected offside counts as an offence only if the teammate then
touches the ball within INVOLVE_S. If fewer than two opponents are seen, there is no verdict (their second-last is unknown).

Free shooting lane: from the ball the angular range of the goal (width 7.32 m) that no opponent blocks is determined (body width BLOCK_M as a disc).
The result is the free share and the centre of the largest gap. An opponent who is not between ball and goal line blocks nothing.

Usage:  .venv/bin/python tools/game_analysis.py SZENE_ORDNER [--angriff own=+1,opponent=-1]   (writes analysis.json into the folder)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

GOAL_WIDTH = 7.32
BLOCK_M = 0.4          # m: half-width that an opponent (body plus ball) takes from the shooting lane
ABS_TOL = 0.5          # m: distances to the offside line below this count as close
INVOLVE_S = 4.0        # s: the teammate must be at the ball within this time afterwards for the suspected offside to count
LANE_RANGE_M = 30.0    # m: no shooting lane is assessed further from the goal than this
SHOT_KINDS = ("pass", "shot")
KEEPER_ZONE = (8.0, 6.0)   # m: depth and half-width in front of the goal in which an opponent counts as goalkeeper
THROW_FRAMES = 2           # frames: this close to a throw-in the contact is the throw-in itself (no offside from a throw-in, not a shot)


class Scene:
    def __init__(self, meta: dict, xy: np.ndarray):
        self.meta, self.xy = meta, xy
        self.ids = [e["id"] for e in meta["entities"]]
        self.team = [e.get("team") for e in meta["entities"]]
        self.kind = [e["kind"] for e in meta["entities"]]
        self.fps = float(meta["fps"])
        self.half_length = meta["pitch"]["length"] / 2


def load(scene_dir) -> Scene:
    d = Path(scene_dir)
    meta = json.loads((d / "meta.json").read_text())
    t = meta["tracks"]
    raw = np.fromfile(d / t["file"], dtype="<i2").reshape(meta["frames"], len(meta["entities"]), 3)
    xy = raw[:, :, :2].astype(float) * t["scale"]
    xy[raw[:, :, 0] == t["missing"]] = np.nan
    return Scene(meta, xy)


def players_of(scene: Scene, team: str | None = None, other: bool = False) -> list:
    """Indices of the players; with team only this team, with other=True only the other teams (players, not referees)."""
    return [i for i, k in enumerate(scene.kind)
            if k == "player" and scene.team[i] != "referee" and (team is None or ((scene.team[i] == team) != other))]


def offside_positions(scene: Scene, frame: int, passer: int, attack: int) -> dict | None:
    """Teammates of the passer `passer` in an offside position at the time of the contact. Returns: {line (line in the direction of the attack), defenders (seen), players: [...]}
    or None if fewer than two opponents are visible or the ball is missing."""
    ball = scene.kind.index("ball")
    b = scene.xy[frame, ball]
    if np.isnan(b).any():
        return None
    team = scene.team[passer]
    foes = [i for i in players_of(scene, team, other=True) if not np.isnan(scene.xy[frame, i]).any()]
    if len(foes) < 2:
        return None
    toward = lambda x: attack * x          # noqa: E731   position in the direction of the opponent's goal
    second_last = sorted(toward(scene.xy[frame, i, 0]) for i in foes)[-2]
    line = max(second_last, toward(b[0]))
    out = []
    for i in players_of(scene, team):
        if i == passer or np.isnan(scene.xy[frame, i]).any():
            continue
        u = toward(scene.xy[frame, i, 0])
        margin = u - line
        out.append({"id": scene.ids[i], "margin": round(float(margin), 2), "offside": bool(u > 0 and margin > 0), "close": bool(abs(margin) < ABS_TOL)})
    return {"line": round(float(line), 2), "defenders": len(foes), "players": out}


def free_lane(scene: Scene, frame: int, shooter: int, attack: int) -> dict | None:
    """Free share of the goal as seen from the ball. Returns: {distance, free (0..1), gapCentre (m across the goal), gapWidth (m)} or None (ball missing, too far)."""
    ball = scene.kind.index("ball")
    b = scene.xy[frame, ball]
    if np.isnan(b).any():
        return None
    goal_x = attack * scene.half_length
    dist = abs(goal_x - b[0])
    if dist > LANE_RANGE_M or dist < 0.5:
        return None
    half = GOAL_WIDTH / 2
    lo, hi = np.arctan2(-half - b[1], dist), np.arctan2(half - b[1], dist)       # angles to the goal line, centre of the gap in angles
    blocked = []
    for i in players_of(scene, scene.team[shooter], other=True):
        p = scene.xy[frame, i]
        if np.isnan(p).any():
            continue
        along = (p[0] - b[0]) * attack
        if along <= 0 or along > dist:      # not between ball and goal line
            continue
        d = float(np.hypot(along, p[1] - b[1]))
        centre = np.arctan2(p[1] - b[1], along)
        spread = np.arcsin(min(1.0, BLOCK_M / d))
        blocked.append((centre - spread, centre + spread))
    keeper = any(not np.isnan(scene.xy[frame, i]).any() and abs(scene.xy[frame, i, 0] - goal_x) <= KEEPER_ZONE[0] and abs(scene.xy[frame, i, 1]) <= KEEPER_ZONE[1]
                 for i in players_of(scene, scene.team[shooter], other=True))
    free, best = _gaps(lo, hi, blocked)
    total = hi - lo
    gap_lo, gap_hi = best
    return {"distance": round(float(dist), 1), "keeperSeen": keeper, "free": round(float(free / total), 2),
            "gapCentre": round(float(b[1] + np.tan((gap_lo + gap_hi) / 2) * dist), 2) if gap_hi > gap_lo else None,
            "gapWidth": round(float((np.tan(gap_hi) - np.tan(gap_lo)) * dist), 2) if gap_hi > gap_lo else 0.0}


def _gaps(lo: float, hi: float, blocked: list) -> tuple:
    """Free length in [lo, hi] after subtracting the blocked intervals, and the largest free gap (from, to)."""
    gaps, cur = [], lo
    for a, b in sorted(blocked):
        if a > cur:
            gaps.append((cur, min(a, hi)))
        cur = max(cur, b)
        if cur >= hi:
            break
    if cur < hi:
        gaps.append((cur, hi))
    gaps = [(a, b) for a, b in gaps if b > a]
    return sum(b - a for a, b in gaps), (max(gaps, key=lambda g: g[1] - g[0]) if gaps else (0.0, 0.0))


def analyse(scene: Scene, attack: dict) -> dict:
    """For each pass or shot with a known player: offside position of the teammates and free shooting lane. attack: team -> +1 or -1."""
    contacts = scene.meta.get("ballContacts", [])
    throws = [e["frame"] for e in scene.meta.get("events", []) if e["kind"] == "throw-in"]
    rows = []
    for n, c in enumerate(contacts):
        if c["kind"] not in SHOT_KINDS or c["player"] is None or any(abs(c["frame"] - f) <= THROW_FRAMES for f in throws):
            continue
        i = scene.ids.index(c["player"])
        a = attack.get(scene.team[i])
        if a is None:
            continue
        row = {"frame": c["frame"], "time": round(c["frame"] / scene.fps, 2), "kind": c["kind"], "player": c["player"], "offside": None, "shotLane": None}
        o = offside_positions(scene, c["frame"], i, a)
        if o is not None:
            later = [x for x in contacts[n + 1:] if x["player"] is not None and (x["frame"] - c["frame"]) / scene.fps <= INVOLVE_S]
            involved = {x["player"] for x in later if x["player"] in scene.ids
                        and scene.team[scene.ids.index(x["player"])] == scene.team[i]}
            for p in o["players"]:
                p["involved"] = p["id"] in involved
            o["verdict"] = ("offside" if any(p["offside"] and p["involved"] and not p["close"] for p in o["players"])
                            else "close" if any(p["offside"] and p["involved"] for p in o["players"]) else "onside")
            row["offside"] = o
        lane = free_lane(scene, c["frame"], i, a)
        if lane is not None:
            lane["unused"] = bool(c["kind"] != "shot" and lane["free"] >= 0.5 and lane["keeperSeen"])   # without a goalkeeper seen no statement
            row["shotLane"] = lane
        rows.append(row)
    return {"attack": attack, "rows": rows, "note": "Hüftposition statt vorderstem Körperteil; Urteile mit `close` sind knapp und nicht entschieden."}


def parse_attack(text: str) -> dict:
    return {k: int(v) for k, v in (p.split("=") for p in text.split(","))}


def main(argv) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--angriff", help="e.g. own=+1,opponent=-1 (otherwise from meta.json periods[].attack)")
    args = ap.parse_args(argv)
    scene = load(args.scene)
    attack = parse_attack(args.angriff) if args.angriff else (scene.meta["periods"][0].get("attack") or {})
    if not attack:
        sys.exit("Attacking direction unknown: give --angriff own=+1,opponent=-1 (+1 = goal at +x). Without it no statement.")
    result = analyse(scene, attack)
    (Path(args.scene) / "analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    for r in result["rows"]:
        o, lane = r["offside"], r["shotLane"]
        print(f"{r['time']:.1f} s {r['kind']} by {r['player']}: "
              + (f"Offside {o['verdict']} (line {o['line']} m, {o['defenders']} opponents seen)" if o else "Offside: no verdict")
              + (f"; shooting lane free {lane['free']:.0%}, gap {lane['gapWidth']} m at y={lane['gapCentre']}" + (" (unused)" if lane["unused"] else "")
                 + ("" if lane["keeperSeen"] else " [goalkeeper not seen: uncertain]") if lane else ""))
    print(f"{len(result['rows'])} passes/shots assessed -> {args.scene}/analysis.json")


if __name__ == "__main__":
    main(sys.argv[1:])
