#!/usr/bin/env python3
"""Calibrates the two image halves of the Veo panorama against the pitch lines and measures the pitch.

Camera model: Veo's own lens data from camera_alignment.json (focal length, image centre,
distortion following OpenCV's rational model, alignment of the two lenses to each other).
The image halves of the panorama are the sensor image at a different scale, and below a
row (about 608 of 1024) the image is compressed vertically by roughly a factor of two:
straight lines have a kink there. This mapping sensor -> image half (offset, scale,
kink row, compression per lens) is determined here, along with the position and viewing
direction of the camera and the length and width of the pitch. Veo's own pitch placement is not used: Veo
bases it on four clicked corners and assumes a length of 105 m.

Method: a background image without players is computed from many frames (median).
Each line of the standard pitch is followed in the image along its predicted position and
stays firmly assigned to its standard line. For the outer lines the first line from
the inside counts, because a bright kerb often lies behind it. The scale comes from the standardised dimensions:
goal 7.32 × 2.44 m, centre circle 9.15 m, penalty area 16.5 × 40.32 m, goal area 5.5 × 18.32 m.

Start: about 19 points read off by hand per half (corners, halfway line, centre circle,
penalty area, goal area, goalpost bottom and top). The camera position starts from a coarse grid
of possible positions behind the touchline; Veo's camera position and Veo's corners are not used.

Usage:
    .venv/bin/python tools/veo_camera.py VIDEO LANDMARKS.json CAMERA_ALIGNMENT.json OUTPUT.json [CHECK_IMAGE.jpg]

VIDEO may also be a finished background image. Other tools use load(), project(),
rays() and to_ground(). World coordinates: metres, origin at the centre spot, x along the pitch, y across (away from
the camera), z up.
"""
import json
import sys
from itertools import product
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

import atomic_write
import video_io

LENSES = ("left", "right")
LENS_SIZE = (2048, 1024)   # width, height in pixels of one lens image (the size of a camera file is cam["lensSize"]; this is the default)
BOX, BOX_W, SIX, SIX_W, RADIUS, SPOT = 16.5, 40.32, 5.5, 18.32, 9.15, 11.0
GOAL_W, GOAL_H = 7.32, 2.44
MAP_START = (0.0, 1.895, 0.0, 1.476, 608.7, 2.011)  # offset u, scale u, offset v, scale v, kink row, compression
                                                    # (measured on the match of 2026-11-01, image half 2048 × 1024)
BOUNDARY = ("touch-", "touch+", "goalL", "goalR")
STEP = 0.5     # grid across the line when tracing (pixels)
PEAK = 10.0    # minimum contrast of a line against both sides
CLIP = 25.0    # more contrast does not count: weak lines are worth as much as strong ones
JUMP = 100.0   # cost per grid step of sideways offset between neighbouring points
START_HEIGHT = (4.0, 6.0, 9.0, 13.0)        # m: grid for the start without Veo (camera height,
START_BACK = (3.0, 8.0, 14.0, 20.0)         #    distance behind the touchline,
START_ALONG = (-15.0, 0.0, 15.0)            #    position along the touchline)
MIN_LANDMARKS = 6                           # hand-picked points needed per lens to calibrate at all (about 19 are asked for)
START_LENGTH, START_WIDTH = 92.0, 55.0      # m: assumed pitch at the start, fitted along with the rest


# ---------------------------------------------------------------- Camera model

def _factor(r2, k):
    return (1 + k[0] * r2 + k[1] * r2**2 + k[2] * r2**3) / (1 + k[3] * r2 + k[4] * r2**2 + k[5] * r2**3)


def _prepare(cam):
    """Computes per lens the rotation world -> lens and the lens centre."""
    cam["position"] = np.asarray(cam["position"], float)
    to_camera = Rotation.from_rotvec(cam["rotation"]).as_matrix()
    for p in cam["lenses"].values():
        for key in ("R", "t", "K", "dist", "map"):
            p[key] = np.asarray(p[key], float)
        p["W"] = p["R"].T @ to_camera
        p["centre"] = cam["position"] + to_camera.T @ p["t"]
    return cam


def project(cam, lens, points):
    """World points (n, 3) -> pixels in the image half (n, 2); NaN behind the lens."""
    p = cam["lenses"][lens]
    pl = (np.asarray(points, float).reshape(-1, 3) - p["centre"]) @ p["W"].T
    z = np.where(pl[:, 2] > 0.05, pl[:, 2], np.nan)
    a, b = pl[:, 0] / z, pl[:, 1] / z
    fac = _factor(a * a + b * b, p["dist"])
    fx, fy, cx, cy = p["K"]
    au, bu, av, bv, v0, kappa = p["map"]
    u = (fx * a * fac + cx - au) / bu
    v = (fy * b * fac + cy - av) / bv
    return np.column_stack([u, np.where(v > v0, v0 + (v - v0) / kappa, v)])


def rays(cam, lens, pixels):
    """Pixels (n, 2) -> viewing directions in world coordinates (n, 3), length 1."""
    p = cam["lenses"][lens]
    px = np.asarray(pixels, float).reshape(-1, 2)
    fx, fy, cx, cy = p["K"]
    au, bu, av, bv, v0, kappa = p["map"]
    v = np.where(px[:, 1] > v0, v0 + (px[:, 1] - v0) * kappa, px[:, 1])
    xd, yd = (au + bu * px[:, 0] - cx) / fx, (av + bv * v - cy) / fy
    rd = np.hypot(xd, yd)
    k = p["dist"]
    r = rd.copy()
    for _ in range(20):  # Newton: solve r · factor(r²) = rd for r
        r2 = r * r
        num, den = 1 + k[0] * r2 + k[1] * r2**2 + k[2] * r2**3, 1 + k[3] * r2 + k[4] * r2**2 + k[5] * r2**3
        dnum, dden = 2 * k[0] * r + 4 * k[1] * r**3 + 6 * k[2] * r**5, 2 * k[3] * r + 4 * k[4] * r**3 + 6 * k[5] * r**5
        r = np.clip(r - (r * num / den - rd) / (num / den + r * (dnum * den - num * dden) / den**2), 0, 6)
    s = r / np.maximum(rd, 1e-12)
    d = np.column_stack([xd * s, yd * s, np.ones(len(px))])
    return (d / np.linalg.norm(d, axis=1, keepdims=True)) @ p["W"]


def to_ground(cam, lens, pixels, height=0.0):
    """Pixels (n, 2) -> point on the plane z = height (n, 2) and distance from the camera; NaN above the horizon."""
    d = rays(cam, lens, pixels)
    pos = cam["lenses"][lens]["centre"]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (height - pos[2]) / d[:, 2]
    t = np.where((d[:, 2] < -1e-6) & (t > 0), t, np.nan)
    return pos[:2] + d[:, :2] * t[:, None], t


def load(path):
    return _prepare(json.loads(Path(path).read_text()))


def read_veo(path):
    """Lens data of the camera from camera_alignment.json (focal length, distortion, position of the lenses relative to each other).
    Veo's estimate of the camera position is read along but no longer used."""
    al = json.loads(Path(path).read_text())["alignment"]

    def numbers(text):
        return np.array([float(v) for v in text.split(",")])
    lenses = {}
    for name in LENSES:
        m = numbers(al[f"lens_{name}2camera"]).reshape(4, 4)
        k = numbers(al[f"intrinsic_{name}"]).reshape(3, 3)
        d = numbers(al[f"distortion_{name}"])     # order as in OpenCV: k1, k2, p1, p2, k3, k4, k5, k6, ...
        if np.abs(d[[2, 3]]).max() > 0 or np.abs(d[8:]).max() > 0:
            raise SystemExit("The distortion contains terms this model does not know (p1, p2, s1..s4, tau).")
        lenses[name] = {"R": m[:3, :3], "t": m[:3, 3], "K": np.array([k[0, 0], k[1, 1], k[0, 2], k[1, 2]]), "dist": d[[0, 1, 4, 5, 6, 7]]}
    c = numbers(al["camera2world"]).reshape(4, 4)
    swap = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)   # Veo: y down, z pointing away from the camera position
    return lenses, Rotation.from_matrix((swap @ c[:3, :3]).T).as_rotvec(), swap @ c[:3, 3], float(al.get("field_length", 105.0))


# ---------------------------------------------------------------- Standard pitch and lines in the image

def model_lines(length, width, step=0.05):
    """Lines of the standard pitch and the crossbars as point sequences (n, 3), point spacing step in metres."""
    hl, hw = length / 2, width / 2

    def seg(a, b):
        a, b = np.array(a, float), np.array(b, float)
        n = int(np.linalg.norm(b - a) / step) + 2
        p = a + np.linspace(0, 1, n)[:, None] * (b - a)
        return p if p.shape[1] == 3 else np.column_stack([p, np.zeros(n)])

    def arc(cx, a0, a1):
        ang = np.linspace(a0, a1, int(abs(a1 - a0) * RADIUS / step) + 2)
        return np.column_stack([cx + RADIUS * np.cos(ang), RADIUS * np.sin(ang), np.zeros(len(ang))])

    lines = {"touch-": seg((-hl, -hw), (hl, -hw)), "touch+": seg((-hl, hw), (hl, hw)), "half": seg((0, -hw), (0, hw)),
             "circle": arc(0, 0, 2 * np.pi)}
    half = np.arccos((BOX - SPOT) / RADIUS)
    for s, tag in ((-1, "L"), (1, "R")):
        g = s * hl
        lines["goal" + tag] = seg((g, -hw), (g, hw))
        for name, depth, wide in (("box", BOX, BOX_W), ("six", SIX, SIX_W)):
            lines[name + tag + "a"] = seg((g, -wide / 2), (g - s * depth, -wide / 2))
            lines[name + tag + "b"] = seg((g - s * depth, -wide / 2), (g - s * depth, wide / 2))
            lines[name + tag + "c"] = seg((g - s * depth, wide / 2), (g, wide / 2))
        turn = np.pi if s == 1 else 0.0
        lines["arc" + tag] = arc(g - s * SPOT, turn - half, turn + half)
        lines["bar" + tag] = seg((g, -GOAL_W / 2, GOAL_H), (g, GOAL_W / 2, GOAL_H))
    return lines


def background(video, samples=41):
    cap = video_io.open_video(video)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    stack = []
    for k in range(samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((k + 0.5) * total / samples))
        ok, image = cap.read()
        if ok:
            stack.append(image)
    if not stack:
        raise SystemExit(f"No frame of {video} could be read, so there is no background image to find the pitch lines in. "
                         "Check that the video is complete, or pass a finished background image (PNG/JPG) instead.")
    return np.median(np.stack(stack), axis=0).astype(np.uint8)


def brightness(image):
    """Brightness for the line search: white has a lot of blue and red, grass and yellow lines do not."""
    return gaussian_filter(np.minimum(image[..., 0], image[..., 2]).astype(np.float32), 0.7)


def trace(bright, uv, inside, reach, boundary):
    """Follows a bright line along the predicted curve uv (n, 2), at most reach pixels off to the side.

    inside: the same curve, shifted a little towards the pitch interior. For outer lines (boundary) only
    the first line from the inside counts. Returns: points on the line (m, 2)."""
    h, w = bright.shape
    ok = ~np.isnan(uv).any(axis=1) & ~np.isnan(inside).any(axis=1) & (uv[:, 0] > 8) & (uv[:, 0] < w - 9) & (uv[:, 1] > 8) & (uv[:, 1] < h - 9)
    out = []
    edges = np.flatnonzero(np.diff(np.concatenate([[0], ok.astype(int), [0]])))
    for a, b in zip(edges[::2], edges[1::2]):
        run = uv[a:b]
        if len(run) < 3:
            continue
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))])
        if s[-1] < 8:
            continue
        t = np.arange(0, s[-1], 1.0)
        p = np.column_stack([np.interp(t, s, run[:, 0]), np.interp(t, s, run[:, 1])])
        tan = np.gradient(p, axis=0)
        tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
        nrm = np.column_stack([-tan[:, 1], tan[:, 0]])
        inward = np.column_stack([np.interp(t, s, inside[a:b, 0]), np.interp(t, s, inside[a:b, 1])]) - p
        if np.median((inward * nrm).sum(axis=1)) < 0:
            nrm = -nrm                                   # positive offsets point towards the pitch interior
        pad = int(4 / STEP)
        off = np.arange(-reach - 4, reach + 4 + STEP / 2, STEP)
        q = p[:, None, :] + off[None, :, None] * nrm[:, None, :]
        v = map_coordinates(bright, [q[..., 1], q[..., 0]], order=1, mode="nearest")
        k = v.shape[1] - 2 * pad
        # contrast against both sides, for thin (2 px) and wide (4 px) lines
        score = np.maximum.reduce([v[:, pad:pad + k] - np.maximum(v[:, pad - d:pad - d + k], v[:, pad + d:pad + d + k]) for d in (int(2 / STEP), int(4 / STEP))])
        off = off[pad:pad + k]
        if boundary:
            peak = (score > PEAK) & (score >= np.roll(score, 1, axis=1)) & (score >= np.roll(score, -1, axis=1))
            first = np.where(peak.any(axis=1), k - 1 - peak[:, ::-1].argmax(axis=1), -1)     # innermost line = largest offset
            beyond = np.arange(k)[None, :] < (first[:, None] - int(1.5 / STEP))
            score = np.where(beyond & (first[:, None] >= 0), 0.0, score)
        # smooth path with the most contrast (Viterbi)
        n = len(p)
        cost = -np.clip(score, 0, CLIP)
        total = cost[0].copy()
        back = np.zeros((n, k), np.int8)
        for i in range(1, n):
            cand = np.stack([np.concatenate([[np.inf], total[:-1]]) + JUMP, total, np.concatenate([total[1:], [np.inf]]) + JUMP])
            pick = cand.argmin(axis=0)
            back[i] = pick - 1
            total = cand[pick, np.arange(k)] + cost[i]
        j = int(total.argmin())
        path = np.zeros(n, int)
        for i in range(n - 1, -1, -1):
            path[i] = j
            j += back[i, j]
        rows = np.arange(n)
        num = den = 0.0
        for d in (-2, -1, 0, 1, 2):                      # position finer than the grid: centroid of the contrast
            c = np.clip(score[rows, np.clip(path + d, 0, k - 1)], 0, None)
            num, den = num + c * d * STEP, den + c
        fine = off[path] + num / np.maximum(den, 1e-6)
        good = (score[rows, path] > PEAK) & (path > 1) & (path < k - 2)
        out.append((p + fine[:, None] * nrm)[good][::2])
    return np.concatenate(out) if out else np.zeros((0, 2))


def read_landmarks(path):
    """The hand-picked points per lens as arrays (n, 7); stops with an explanation if they cannot start a calibration."""
    raw = json.loads(Path(path).read_text())
    out = {}
    for lens in LENSES:
        try:
            pts = np.array(raw[lens], float)
        except (KeyError, TypeError, ValueError):
            raise SystemExit(f"{path} has no usable list of hand-picked points for the {lens} lens. Read off about 19 points per lens "
                             "in the background image (see the head of this file).") from None
        if pts.ndim != 2 or pts.shape[1] != 7 or len(pts) < MIN_LANDMARKS:
            raise SystemExit(f"The {lens} lens needs at least {MIN_LANDMARKS} hand-picked points of 7 numbers each, {path} has "
                             f"{pts.shape if pts.ndim == 2 else len(pts)}. Read off more points in the background image (about 19 per lens).")
        if not np.isfinite(pts).all():
            raise SystemExit(f"The hand-picked points of the {lens} lens in {path} contain a missing or infinite number. Correct them and run again.")
        out[lens] = pts
    return out


def line_deviations(residuals):
    """All absolute line deviations (pixels) as one array; stops with an explanation if no pitch line was found at all."""
    found = [np.abs(r) for r in residuals.values() if len(r)]
    if not found:
        raise SystemExit("No pitch line was found in the image, so the camera cannot be refined. The hand-picked points are probably too far off "
                         "or the background image shows no lines: look at the background image and provide better hand-picked points.")
    return np.concatenate(found)


# ---------------------------------------------------------------- Fitting

class Fit:
    """Unknowns x: rotation vector world -> camera (3), position (3), length, width, per lens the mapping sensor -> image half (6)."""

    def __init__(self, image, landmarks, veo_lenses):
        h = image.shape[0] // 2
        self.size = [image.shape[1], h]
        self.bright = {lens: brightness(image[i * h:(i + 1) * h]) for i, lens in enumerate(LENSES)}
        self.landmarks = landmarks
        self.veo = veo_lenses
        self.traced = {lens: {} for lens in LENSES}

    def camera(self, x):
        return _prepare({"position": x[3:6], "rotation": x[0:3], "pitch": {"length": x[6], "width": x[7]},
                         "lenses": {lens: {**self.veo[lens], "map": x[8 + 6 * i:14 + 6 * i]} for i, lens in enumerate(LENSES)}})

    def landmark_residuals(self, x):
        cam = self.camera(x)
        out = []
        for lens in LENSES:
            lm = self.landmarks[lens]
            world = np.column_stack([lm[:, 0] * x[6] / 2 + lm[:, 1], lm[:, 2] * x[7] / 2 + lm[:, 3], lm[:, 4]])
            out.append(np.nan_to_num(project(cam, lens, world) - lm[:, 5:7], nan=500.0).ravel())
        return np.concatenate(out)

    def retrace(self, x, reach):
        cam = self.camera(x)
        for lens in LENSES:
            self.traced[lens] = {}
            for name, pts in model_lines(x[6], x[7]).items():
                inner = pts.copy()
                inner[:, :2] *= 1 - 0.5 / np.maximum(np.linalg.norm(pts[:, :2], axis=1, keepdims=True), 1.0)
                found = trace(self.bright[lens], project(cam, lens, pts), project(cam, lens, inner), reach, name in BOUNDARY)
                if len(found) >= 8:
                    self.traced[lens][name] = found

    def line_residuals(self, x):
        """Signed distance of each traced image point to the projection of its standard line (pixels)."""
        cam = self.camera(x)
        lines = model_lines(x[6], x[7], step=0.04)
        out = {}
        for lens in LENSES:
            for name, pts in self.traced[lens].items():
                uv = project(cam, lens, lines[name])
                uv = uv[~np.isnan(uv).any(axis=1)]
                if len(uv) < 3:
                    out[lens, name] = np.full(len(pts), 30.0)
                    continue
                j = np.clip(cKDTree(uv).query(pts)[1], 1, len(uv) - 2)
                tan = uv[j + 1] - uv[j - 1]
                tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
                d = pts - uv[j]
                out[lens, name] = np.clip(d[:, 0] * tan[:, 1] - d[:, 1] * tan[:, 0], -30, 30)
        return out

    def solve(self, x, free, lines=True, hand_weight=0.5):
        def embed(v):
            full = x.copy()
            full[free] = v
            return full

        def residuals(v):
            full = embed(v)
            if not lines:
                return self.landmark_residuals(full)
            r = self.line_residuals(full)
            return np.concatenate([self.landmark_residuals(full) * hand_weight] + [r[k] for k in sorted(r)])
        try:
            fitted = least_squares(residuals, x[free], loss="soft_l1", f_scale=2 if lines else 6, x_scale="jac", max_nfev=300).x
        except ValueError as e:
            raise SystemExit(f"The camera fit failed ({e}). The hand-picked points or the start position probably do not match the image: "
                             "compare them with the background image and provide corrected hand-picked points.") from e
        return embed(fitted)


def look_at(eye, target):
    """Rotation vector world -> camera for a camera at eye looking at target, without roll (x right, y down, z forward)."""
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0.0, 0.0, 1.0])
    x /= np.linalg.norm(x)
    return Rotation.from_matrix(np.array([x, np.cross(z, x), z])).as_rotvec()


def free_parameters(*names):
    m = np.zeros(20, bool)
    m[0:8] = True                     # camera position and pitch dimensions
    for i in range(2):
        m[[8 + 6 * i, 10 + 6 * i]] = "offset" in names
        m[[9 + 6 * i, 11 + 6 * i]] = "scale" in names
        m[[12 + 6 * i, 13 + 6 * i]] = "kink" in names
    return m


def main(video, landmarks_path, veo_path, out_path, check=None):
    image = cv2.imread(video) if Path(video).suffix.lower() in (".png", ".jpg", ".jpeg") else background(video)
    if image is None:
        raise SystemExit(f"The background image {video} cannot be read. Check the path and that it is a valid image.")
    size = [image.shape[1], image.shape[0] // 2]
    if landmarks_path == "-":
        raise SystemExit("Hand-picked points missing: the start from Veo's clicked corners is gone (operation without Veo). Please read off about 19 "
                         "points per lens in the background image (see the head of this file and data/work/…/landmarks.json).")
    landmarks = read_landmarks(landmarks_path)
    veo_lenses = read_veo(veo_path)[0]   # only the lens data of the camera
    fit = Fit(image, landmarks, veo_lenses)
    start = np.array(MAP_START) * [1, LENS_SIZE[0] / size[0], 1, LENS_SIZE[1] / size[1], size[1] / LENS_SIZE[1], 1]   # different resolution of the image halves
    hand_weight = 0.5

    def hand(x):
        return np.linalg.norm(fit.landmark_residuals(x).reshape(-1, 2), axis=1)

    # 1. Start from the hand-picked points only, without Veo's camera position: coarse grid of possible positions behind the
    #    touchline, looking at the pitch centre; each position is fitted to the hand-picked points only, the best one wins.
    best = None
    for height, back, along in product(START_HEIGHT, START_BACK, START_ALONG):
        eye = np.array([along, -START_WIDTH / 2 - back, height])
        x0 = np.array([*look_at(eye, np.array([along / 2, 0.0, 0.0])), *eye, START_LENGTH, START_WIDTH, *start, *start])
        x = fit.solve(x0, free_parameters(), lines=False)
        err = float(np.median(hand(x)))
        if best is None or err < best[0]:
            best = (err, x)
    x = fit.solve(best[1], free_parameters("offset"), lines=False)
    print(f"Start: hand-point error median {np.median(hand(x)):.1f} px, largest {hand(x).max():.1f} px; "
          f"pitch {x[6]:.1f} × {x[7]:.1f} m, camera {x[3]:.1f}/{x[4]:.1f}/{x[5]:.1f}", flush=True)

    # 2. Refine on the traced lines; the search width shrinks with each pass.
    for reach in (12, 8, 5, 4, 4):
        fit.retrace(x, reach)
        x = fit.solve(x, free_parameters("offset", "scale", "kink"), hand_weight=hand_weight)
        r = line_deviations(fit.line_residuals(x))
        print(f"Search width {reach:2d} px: {len(r)} line points, deviation median {np.median(r):.2f} px, 90 % below {np.percentile(r, 90):.2f} px; "
              f"pitch {x[6]:.2f} × {x[7]:.2f} m, camera {x[3]:.2f}/{x[4]:.2f}/{x[5]:.2f}", flush=True)
    fit.retrace(x, 4)
    residuals = fit.line_residuals(x)
    r = line_deviations(residuals)
    print(f"Hand-picked points afterwards: error median {np.median(hand(x)):.1f} px, largest {hand(x).max():.1f} px", flush=True)
    expected = [name for name in model_lines(x[6], x[7]) if not name.startswith("bar")]
    missing = sorted(name for name in expected if not any(name in fit.traced[lens] for lens in LENSES))
    if missing or np.percentile(r, 90) > 2.0:
        print(f"WARNING: check the result. Lines not found: {', '.join(missing) or 'none'}; 90 % of the line points lie closer than {np.percentile(r, 90):.1f} px "
              "to their standard line (good is about 1 px). Look at the check image and, if necessary, provide hand-picked points.", flush=True)

    cam = fit.camera(x)
    result = {"pitch": {"length": float(x[6]), "width": float(x[7])}, "position": x[3:6].tolist(), "rotation": x[0:3].tolist(), "lensSize": fit.size,
              "model": "World -> camera: rotation (rotation vector), position. Camera -> lens: R, t. Pinhole camera K = fx, fy, cx, cy in the sensor image with "
                       "distortion dist = k1..k6: factor (1 + k1 r² + k2 r⁴ + k3 r⁶) / (1 + k4 r² + k5 r⁴ + k6 r⁶). "
                       "Sensor -> image half: u = (us - map0) / map1, v = (vs - map2) / map3; below row map4, v is compressed by map5.",
              "lenses": {lens: {k: np.asarray(cam["lenses"][lens][k], float).tolist() for k in ("R", "t", "K", "dist", "map")} for lens in LENSES},
              "fit": {"start": "hand-picked points, grid without Veo", "linesFound": len(expected) - len(missing), "linesExpected": len(expected), "lineMedianPx": float(np.median(r)), "lineP90Px": float(np.percentile(r, 90)),
                      "landmarkMedianPx": float(np.median(hand(x))), "landmarkMaxPx": float(hand(x).max())}}
    lines = model_lines(x[6], x[7], step=0.04)
    for lens in LENSES:
        cm = []
        for name, pts in fit.traced[lens].items():
            if name.startswith("bar"):
                continue
            ground, _ = to_ground(cam, lens, pts)
            keep = ~np.isnan(ground).any(axis=1)
            cm.append(cKDTree(lines[name][:, :2]).query(ground[keep])[0] * 100)
        cm = np.concatenate(cm) if cm else np.zeros(0)
        if not len(cm):
            raise SystemExit(f"No pitch line of the {lens} lens could be placed on the ground, so its accuracy cannot be checked. "
                             "Look at the background image and provide better hand-picked points for that lens.")
        result["fit"][lens] = {"linePoints": int(len(cm)), "medianCm": float(np.median(cm)), "p90Cm": float(np.percentile(cm, 90))}
        print(f"{lens}: {len(cm)} line points, on the ground a median of {np.median(cm):.0f} cm from their standard line, 90 % below {np.percentile(cm, 90):.0f} cm")
    atomic_write.write_json(out_path, result, indent=1)
    print(f"Pitch {x[6]:.2f} × {x[7]:.2f} m -> {out_path}")

    if check:
        h = fit.size[1]
        for i, lens in enumerate(LENSES):
            for c in model_lines(x[6], x[7], step=0.25).values():
                uv = project(cam, lens, c)
                for a, b in zip(uv[:-1], uv[1:]):
                    if not np.isnan(a).any() and not np.isnan(b).any() and all(0 <= p[0] < fit.size[0] and 0 <= p[1] < h for p in (a, b)):
                        cv2.line(image, (int(round(a[0])), int(round(a[1])) + i * h), (int(round(b[0])), int(round(b[1])) + i * h), (255, 0, 255), 1, cv2.LINE_AA)
        cv2.imwrite(check, image)
        print(check)


if __name__ == "__main__":
    if len(sys.argv) not in (5, 6):
        sys.exit(__doc__)
    main(*sys.argv[1:])
