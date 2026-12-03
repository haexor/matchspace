"""Evaluation metrics (T022): how well a detector and pose model, on one board, find what the reference file says is there.

Input per unit is a UnitRun: the camera (intrinsics, calibrated pose, image size) and the analysed frames, already on the common timeline
(seconds; the clock offset from flash.py is applied by the caller). A frame is {"time", "persons": [{"box": [x, y, w, h], "conf", "kp": 17 x
[x, y, c]}], "ball": [{"x", "y", "r", "conf"}]} with confidences in 0 to 1.

The reference people and balls stand still, so each one is sampled on a fixed grid of times (SAMPLE_STEP_S); at a grid time every unit
uses its nearest frame within SYNC_S. A reference person is an opportunity for a unit when its foot point projects into the image, and a hit
when a detected person's foot point (bottom centre of the box, taken to the ground) is within TOLERANCE_M of it.
"""
from dataclasses import dataclass

import numpy as np

from live.calib import extrinsics
from live.fusion import triangulate

SAMPLE_STEP_S = 0.2
SYNC_S = 0.1
TOLERANCE_M = 1.5            # a detected person counts as the reference person within this distance on the ground
BALL_MIN_PX = 10.0           # a ball candidate counts within max(this, 3 radii) of the projected reference ball
KEYPOINT_CONF = 0.5
BANDS = ((0.0, 30.0), (30.0, 60.0), (60.0, 90.0), (90.0, float("inf")))      # distance unit to person in metres
SC005_PRESENCE, SC005_MEDIAN_M, SC005_P90_M = 0.9, 0.5, 1.0


@dataclass
class UnitRun:
    unit_id: str
    camera: triangulate.Camera
    size: tuple              # (width, height) of the analysed image
    frames: list             # sorted by time


def band_label(low, high):
    return f"{low:g}-{high:g}" if np.isfinite(high) else f"{low:g}+"


def _nearest(run, time_s, times):
    """The frame of run nearest to time_s within SYNC_S, or None."""
    if not times:
        return None
    i = int(np.searchsorted(times, time_s))
    best = min((j for j in (i - 1, i) if 0 <= j < len(times)), key=lambda j: abs(times[j] - time_s))
    return run.frames[best] if abs(times[best] - time_s) <= SYNC_S else None


def _in_view(run, point):
    pixel, depth = extrinsics.project(run.camera.pose, run.camera.camera_matrix, run.camera.dist_coeffs, point)
    ok = depth[0] > 0 and 0 <= pixel[0][0] < run.size[0] and 0 <= pixel[0][1] < run.size[1]
    return bool(ok), pixel[0]


def _foot_pixel(person):
    x, y, w, h = person["box"]
    return np.array([x + w / 2.0, y + h])


def _ground(run, pixel):
    return extrinsics.ground_position(run.camera.pose, run.camera.camera_matrix, run.camera.dist_coeffs, [pixel])[0]


def _match_person(run, frame, point):
    """The detected person whose ground point is nearest to point and within TOLERANCE_M, as (person, foot pixel), else None."""
    best = None
    for person in frame["persons"]:
        foot = _foot_pixel(person)
        ground = _ground(run, foot)
        distance = np.linalg.norm(ground[:2] - np.asarray(point)[:2]) if np.all(np.isfinite(ground)) else np.inf
        if distance <= TOLERANCE_M and (best is None or distance < best[0]):
            best = (distance, person, foot)
    return None if best is None else (best[1], best[2])


def _grid(point):
    count = int(np.floor((point.end - point.start) / SAMPLE_STEP_S + 1e-9)) + 1
    return [point.start + k * SAMPLE_STEP_S for k in range(count)]


def _stats(values):
    values = np.asarray(values, float)
    if not len(values):
        return {"median": None, "p90": None, "count": 0}
    return {"median": float(np.median(values)), "p90": float(np.percentile(values, 90)), "count": int(len(values))}


def _rate(hits, opportunities):
    return {"hits": hits, "opportunities": opportunities, "rate": hits / opportunities if opportunities else None}


def measure(runs, reference):
    """The metrics of one evaluation as a JSON-ready dict:
    detectionRate (per distance band), keypointRate, fusedRate (reference persons detected by at least two units out of those in view of two),
    error3d (horizontal error in metres of the triangulated foot point, where two units saw the person), error1u (single unit, ground point),
    ballRate, ballError3d."""
    times = {run.unit_id: [f["time"] for f in run.frames] for run in runs}
    band_counts = {band_label(*b): [0, 0] for b in BANDS}
    key_hits = key_total = 0
    fused_hits = fused_opps = 0
    errors_2u, errors_1u = [], []
    for person in reference.of_kind("person"):
        point = np.array(person.position)
        for t in _grid(person):
            seen = []                                         # (run, foot pixel) per unit that detected the person at t
            in_view = 0
            for run in runs:
                visible, _ = _in_view(run, point)
                frame = _nearest(run, t, times[run.unit_id]) if visible else None
                if frame is None:
                    continue
                in_view += 1
                distance = float(np.linalg.norm(run.camera.pose.position() - point))
                label = next(band_label(*b) for b in BANDS if b[0] <= distance < b[1])
                band_counts[label][1] += 1
                match = _match_person(run, frame, point)
                if match:
                    band_counts[label][0] += 1
                    seen.append((run, match[1]))
                    key_hits += sum(1 for k in match[0].get("kp", []) if k[2] >= KEYPOINT_CONF)
                    key_total += 17
            if in_view >= 2:
                fused_opps += 1
                fused_hits += len(seen) >= 2
            if len(seen) >= 2:
                result = triangulate.triangulate([(run.camera, pixel) for run, pixel in seen])
                if result is not None:
                    errors_2u.append(float(np.linalg.norm(result.point[:2] - point[:2])))
            elif len(seen) == 1:
                ground = _ground(*seen[0])
                if np.all(np.isfinite(ground)):
                    errors_1u.append(float(np.linalg.norm(ground[:2] - point[:2])))
    ball = _ball(runs, reference, times)
    return {
        "detectionRate": {label: _rate(*counts) for label, counts in band_counts.items()},
        "keypointRate": _rate(key_hits, key_total),
        "fusedRate": _rate(fused_hits, fused_opps),
        "error3d": _stats(errors_2u), "error1u": _stats(errors_1u), **ball}


def _ball(runs, reference, times):
    hits = opportunities = 0
    errors = []
    for item in reference.of_kind("ball"):
        point = np.array(item.position)
        for t in _grid(item):
            seen = []
            for run in runs:
                visible, pixel = _in_view(run, point)
                frame = _nearest(run, t, times[run.unit_id]) if visible else None
                if frame is None:
                    continue
                opportunities += 1
                near = [(np.linalg.norm(np.array([c["x"], c["y"]]) - pixel), c) for c in frame["ball"]]
                near = [(d, c) for d, c in near if d <= max(BALL_MIN_PX, 3 * c.get("r", 0))]
                if near:
                    hits += 1
                    seen.append((run.camera, np.array([min(near, key=lambda n: n[0])[1][k] for k in ("x", "y")])))
            if len(seen) >= 2:
                result = triangulate.triangulate(seen)
                if result is not None:
                    errors.append(float(np.linalg.norm(result.point - point)))
    return {"ballRate": _rate(hits, opportunities), "ballError3d": _stats(errors)}


def meets_sc005(metrics):
    """SC-005 in the evaluation: at least 90 % of the person samples seen by two units are detected by both, and the triangulated
    position error is at most 0.5 m (median) and 1.0 m (90th percentile). False when there is nothing to judge."""
    fused, error = metrics["fusedRate"]["rate"], metrics["error3d"]
    if fused is None or error["median"] is None:
        return False
    return fused >= SC005_PRESENCE and error["median"] <= SC005_MEDIAN_M and error["p90"] <= SC005_P90_M
