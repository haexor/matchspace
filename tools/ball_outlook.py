#!/usr/bin/env python3
"""Flight path of the ball beyond the end of the measurement, and throw-ins as events.

From the ball track (tools/ball_motion.py: flight pieces with height), a projectile parabola is fitted to each flight (gravity known, no air resistance)
and continued where a contact (foot, head, post) ended it. From that follows where the ball would have flown without this contact:
where it would have landed and, if the path crosses the goal line, whether between the posts and under the crossbar (goal), above it or wide.
This is the basis for the question "would the ball have gone on target without the deflection?" (goal 2).

The continuation is a calculation, not a measurement: it holds only as far as the parabola is right, and carries the uncertainty of the flight's height with it.
A flight that ends on the ground (landing) is not extended.

Throw-in: a flight that begins at the touchline at hand height, from a standing start in front of the hand (no rolling before), counts as a throw-in; the thrower is the nearest player.

Usage:  .venv/bin/python tools/ball_outlook.py DETECTIONS.json [CAMERA.json]   (reads .ball3d.npz, writes .outlook.json;
         with CAMERA.json the goal and touch lines of the pitch measured there apply instead of 90 × 55 m)
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import ball_events  # noqa: E402
import ball_physics  # noqa: E402
from scene_util import segments  # noqa: E402

PITCH = (90.0, 55.0)       # m: length, width, unless the scene says otherwise
GOAL_WIDTH = 7.32          # m (goals in youth football are often smaller; the dimensions are parameters)
GOAL_HEIGHT = 2.44
LANDED_M = 0.5             # m: if the flight ends lower, the ball has landed and is not extended
MAX_AHEAD_S = 4.0          # s: continued this far at most
STEP_S = 1 / 120
FIT_TAIL = 12              # frames at the end of the flight from which the parabola for the continuation is taken
THROW_LINE_M = 1.5         # m: a throw-in begins this close to the touchline
THROW_MIN_Z = 1.3          # m: minimum height of the ball at release
THROW_MAX_SPEED = 25.0     # m/s
MAX_SPEED = 35.0           # m/s: a ball in youth football does not fly faster; such a "flight" is an error of the height determination
MARGIN_M = 3.0             # m: a flight may begin or end this far outside the pitch and still be credible


def fit_parabola(t: np.ndarray, xyz: np.ndarray) -> tuple:
    """Position p0 at t[0] and velocity v of a projectile parabola (fixed gravity) through the positions (n, 3). Returns: p0, v, residual error in m."""
    x = t - t[0]
    y = xyz + 0.5 * ball_physics.G * (x ** 2)[:, None] * np.array([0.0, 0.0, 1.0])
    A = np.column_stack([np.ones_like(x), x])
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    resid = y - A @ coef
    return coef[0], coef[1], float(np.sqrt((resid ** 2).sum(axis=1).mean()))


def position(p0: np.ndarray, v: np.ndarray, x: float) -> np.ndarray:
    return p0 + v * x - 0.5 * ball_physics.G * x * x * np.array([0.0, 0.0, 1.0])


def goal_verdict(y: float, z: float) -> str:
    """Where the path crosses the goal line: goal, high (above), wide."""
    r = ball_physics.RADIUS
    if abs(y) > GOAL_WIDTH / 2 + r:
        return "wide"
    if z - r > GOAL_HEIGHT:
        return "high"
    return "goal"


def continue_flight(p0, v, t_end: float, half_length: float, half_width: float) -> dict:
    """Continuation from t_end (s after p0 time 0): landing, goal line, touchline. p0 belongs to time 0."""
    out = {"landing": None, "goal_line": None, "touch_line": False}
    steps = int(MAX_AHEAD_S / STEP_S)
    prev = position(p0, v, t_end)
    for i in range(1, steps + 1):
        x = t_end + i * STEP_S
        cur = position(p0, v, x)
        if out["goal_line"] is None and abs(cur[0]) >= half_length > abs(prev[0]):
            frac = (half_length - abs(prev[0])) / max(abs(cur[0]) - abs(prev[0]), 1e-9)
            at = prev + frac * (cur - prev)
            out["goal_line"] = {"side": int(np.sign(cur[0])), "y": round(float(at[1]), 2), "z": round(float(at[2]), 2),
                                "time_ahead": round(x - t_end - (1 - frac) * STEP_S, 2), "verdict": goal_verdict(float(at[1]), float(at[2]))}
        if not out["touch_line"] and abs(cur[1]) >= half_width > abs(prev[1]):
            out["touch_line"] = True
        if cur[2] <= ball_physics.RADIUS:
            out["landing"] = {"x": round(float(cur[0]), 2), "y": round(float(cur[1]), 2), "time_ahead": round(x - t_end, 2)}
            break
        prev = cur
    return out


def flights(kind: np.ndarray, piece: np.ndarray | None = None) -> list:
    """(from, to) of the flight pieces (to exclusive). piece: number of the fitted piece per frame (tools/ball_motion.py), it parts two flights that
    meet at a contact or a bounce without a frame between them."""
    out = []
    for a, b in segments(kind == 2, 1):
        cuts = [] if piece is None else (np.flatnonzero(np.diff(piece[a:b])) + a + 1).tolist()
        out += zip([a, *cuts], [*cuts, b])
    return out


def outlook(xyz: np.ndarray, kind: np.ndarray, fps: float, pitch=PITCH, piece: np.ndarray | None = None) -> list:
    """Per flight: start, end, greatest height, release speed; if it ends in flight (contact), its continuation up to the landing and the goal line."""
    half_length, half_width = pitch[0] / 2, pitch[1] / 2
    result = []
    for a, b in flights(kind, piece):
        t = np.arange(a, b) / fps
        pts = xyz[a:b]
        ok = ~np.isnan(pts[:, 0])
        if ok.sum() < 4:
            continue
        p0, v, err = fit_parabola(t[ok], pts[ok])
        last = pts[ok][-1]
        item = {"start": a, "end": b, "t_start": round(a / fps, 2), "t_end": round(b / fps, 2),
                "apex": round(float(pts[ok][:, 2].max()), 2), "start_pos": [round(float(c), 2) for c in pts[ok][0]],
                "end_pos": [round(float(c), 2) for c in last], "speed": round(float(np.linalg.norm(v)), 1), "fit_error": round(err, 3)}
        # Continuation from the end of the flight, not from the start: there the parabola sits on the most recent positions
        tail = slice(max(0, ok.sum() - FIT_TAIL), None)
        tt, tp = t[ok][tail], pts[ok][tail]
        q0, qv, _ = fit_parabola(tt, tp)
        item["ended_in_air"] = bool(last[2] > LANDED_M)
        outside = any(abs(p[0]) > half_length + MARGIN_M or abs(p[1]) > half_width + MARGIN_M for p in (pts[ok][0], last))
        item["reliable"] = bool(item["speed"] <= MAX_SPEED and not outside)   # otherwise no continuation: it would carry the error forward
        item["continuation"] = (continue_flight(q0, qv, float(tt[-1] - tt[0]), half_length, half_width)
                                if item["ended_in_air"] and item["reliable"] else None)
        result.append(item)
    return result


def speed_near(xyz: np.ndarray, frame: int, fps: float, after: bool, span: int = 6) -> float | None:
    """Speed of the ball in m/s shortly before or after a frame from the spatial track (with height), not from the track in the frame: the angular track
    greatly overestimates the speed in flight (a throw of 9 m/s appears there with over 20). None if fewer than three positions are there."""
    idx = np.arange(frame + 1, frame + 1 + span) if after else np.arange(frame - span, frame)
    idx = idx[(idx >= 0) & (idx < len(xyz))]
    idx = idx[~np.isnan(xyz[idx, 0])]
    if len(idx) < 3:
        return None
    t = idx / fps
    A = np.column_stack([np.ones_like(t), t - t.mean()])
    coef, *_ = np.linalg.lstsq(A, xyz[idx], rcond=None)
    return float(np.linalg.norm(coef[1]))


def throw_ins(result: list, kind: np.ndarray, pitch=PITCH) -> list:
    """Flights that begin at the touchline at hand height after standing still (neither rolling nor flying before)."""
    half_width = pitch[1] / 2
    out = []
    for item in result:
        x, y, z = item["start_pos"]
        before = kind[max(0, item["start"] - 3):item["start"]]
        moved = bool((before != 0).any())
        if item["reliable"] and abs(y) >= half_width - THROW_LINE_M and z >= THROW_MIN_Z and item["speed"] <= THROW_MAX_SPEED and not moved:
            out.append({"kind": "throw-in", "time": item["t_start"], "pos": [x, y], "height": z})
    return out


def main(det_path, pitch=PITCH) -> dict:
    z = np.load(f"{det_path}.ball3d.npz")
    xyz, kind, fps = z["xyz"], z["kind"], float(z["fps"])
    result = outlook(xyz, kind, fps, pitch, z["piece"] if "piece" in z else None)   # files of an older ball_motion have no pieces
    contacts = []
    for c in z["contacts"]:
        v_in, v_out = (speed_near(xyz, int(c[0]), fps, after) for after in (False, True))
        contacts.append({"time": round(float(c[0]) / fps, 2), "speed_in": None if v_in is None else round(v_in, 1),
                         "speed_out": None if v_out is None else round(v_out, 1),
                         "kind": "unknown" if v_out is None else ball_events.classify(v_out), "confidence": round(float(c[4]), 2)})
    data = {"fps": fps, "pitch": list(pitch), "goal": [GOAL_WIDTH, GOAL_HEIGHT], "flights": result, "events": throw_ins(result, kind, pitch),
            "contacts": contacts,
            "note": "Continuation = projectile parabola without air resistance from the last positions of the flight; not a measurement."}
    atomic_write.write_json(f"{det_path}.outlook.json", data, ensure_ascii=False, indent=1)
    for it in result:
        cont = it["continuation"]
        goal = cont["goal_line"] if cont else None
        print(f"Flight {it['t_start']:.1f}–{it['t_end']:.1f} s, height up to {it['apex']} m, {it['speed']} m/s" + ("" if it["reliable"] else " (implausible, no continuation)")
              + (f"; landed without contact at ({cont['landing']['x']}, {cont['landing']['y']})" if cont and cont["landing"] else "")
              + (f"; goal line: {goal['verdict']} (y {goal['y']}, z {goal['z']})" if goal else ""))
    for e in data["events"]:
        print(f"Throw-in at {e['time']:.1f} s, position {e['pos']}, height {e['height']} m")
    return data


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    if len(sys.argv) == 3:
        measured = json.loads(Path(sys.argv[2]).read_text())["pitch"]
        main(sys.argv[1], (float(measured["length"]), float(measured["width"])))
    else:
        main(sys.argv[1])
