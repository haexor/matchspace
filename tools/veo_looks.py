#!/usr/bin/env python3
"""Real appearance of each player from the video: one texture for shirt, shorts, socks, boots, skin and hair.

Every point of the body surface has a fixed place in a tile (128 × 128 texels) per player. The
surface is split into body parts (torso, head, upper and lower arms, thighs and calves, feet); in
each part the position along the axis (t) and the angle around it (0 = front, +90° = left) count.

For every frame of the scene each spot is placed into the calibrated camera image with the computed pose.
It is visible if it faces the camera and no body (its own or another) lies in front of it
(depth buffer from all players). So that grass does not end up in the shirt, each body part is shifted per frame by the
offset to its detected keypoints, and pixels that look like the empty pitch
(including grass in the shadow of a player) do not count. Averaging runs over all frames in two passes (the second without outliers; with --ausrichtung each further pass shifts each
body part per frame onto the mean so far, with --guete the nearest, most frontal frames count more per spot);
as the player turns, the back fills in gradually too. What was never seen comes from the
mirrored side, then (torso, shorts, socks only) from the team mean at that spot, otherwise from the mean of the player's row (goalkeeper and referee on their own).
Players who were not visible in the video carry the mean tile of their team.

Limits: players are roughly 50 to 120 pixels tall in the video, the texture is correspondingly coarse; faces and
shirt numbers cannot be made out. Light and shadow of the match day are baked into the colours.

Usage (after tools/veo_scene.py, which writes DETEKTIONEN.json.players.npz):
    .venv/bin/python tools/veo_looks.py SZENENVIDEO DETEKTIONEN.json KAMERA.json HINTERGRUND.png SZENENORDNER [PRÜFBILD.jpg] [--guete P] [--ausrichtung N] [--maske] [--ansichten N]

Writes SZENENORDNER/looks.png and the "looks" entry in meta.json. web/avatar.js computes the same coordinates
for every point of the body model from the rest pose and reads the colour there.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import check_motion  # noqa: E402
import avatar_mesh  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402

LENSES = ("left", "right")
TILE, COLUMNS = 128, 8
REF_HEIGHT = 1.70
HEAD_SHARE = 0.176       # shoulder height to crown as a fraction of body height
# body part: tile region (x, y, width = angle, height = axis), range of t, cross-section (t, half width, half depth) in m at 1.70 m
SEGMENTS = [
    ("torso", (0, 0, 64, 64), (-0.45, 1.25),
     ((-0.45, 0.13, 0.09), (-0.2, 0.16, 0.10), (0.0, 0.165, 0.10), (0.3, 0.14, 0.095), (0.6, 0.14, 0.10), (0.9, 0.16, 0.105),
      (1.05, 0.17, 0.09), (1.2, 0.09, 0.06), (1.25, 0.06, 0.05))),
    ("head", (64, 64, 64, 64), (0.0, 1.0),
     ((0.0, 0.055, 0.055), (0.25, 0.055, 0.055), (0.4, 0.075, 0.08), (0.55, 0.085, 0.095), (0.7, 0.085, 0.1), (0.85, 0.075, 0.09),
      (0.95, 0.05, 0.06), (1.0, 0.02, 0.02))),
    ("upperarm_l", (96, 0, 16, 32), (-0.1, 1.0), ((-0.1, 0.05, 0.05), (1.0, 0.04, 0.04))),
    ("upperarm_r", (112, 0, 16, 32), (-0.1, 1.0), ((-0.1, 0.05, 0.05), (1.0, 0.04, 0.04))),
    ("thigh_l", (64, 32, 16, 32), (-0.15, 1.0), ((-0.15, 0.085, 0.085), (0.0, 0.08, 0.08), (1.0, 0.055, 0.055))),
    ("thigh_r", (80, 32, 16, 32), (-0.15, 1.0), ((-0.15, 0.085, 0.085), (0.0, 0.08, 0.08), (1.0, 0.055, 0.055))),
    ("calf_l", (96, 32, 16, 32), (0.0, 1.05), ((0.0, 0.05, 0.05), (0.3, 0.055, 0.055), (1.05, 0.035, 0.035))),
    ("calf_r", (112, 32, 16, 32), (0.0, 1.05), ((0.0, 0.05, 0.05), (0.3, 0.055, 0.055), (1.05, 0.035, 0.035))),
    ("lowerarm_l", (0, 64, 16, 32), (0.0, 1.45), ((0.0, 0.04, 0.04), (1.0, 0.03, 0.03), (1.45, 0.025, 0.02))),
    ("lowerarm_r", (16, 64, 16, 32), (0.0, 1.45), ((0.0, 0.04, 0.04), (1.0, 0.03, 0.03), (1.45, 0.025, 0.02))),
    ("foot_l", (32, 64, 16, 16), (-0.1, 1.1), ((-0.1, 0.04, 0.045), (1.1, 0.03, 0.04))),
    ("foot_r", (48, 64, 16, 16), (-0.1, 1.1), ((-0.1, 0.04, 0.045), (1.1, 0.03, 0.04))),
]
FOOT_LIFT = 0.035        # the foot axis lies this high above heel and toe (m)
COCO_JOINT = {0: "nose", 5: "lShoulder", 6: "rShoulder", 7: "lElbow", 8: "rElbow", 9: "lWrist", 10: "rWrist",
              11: "lHip", 12: "rHip", 13: "lKnee", 14: "rKnee", 15: "lAnkle", 16: "rAnkle"}
MIN_CONF = 0.5
MAX_SHIFT = 10.0         # pixels: a larger offset to the keypoints counts as a mismatch, the frame does not count
JOINT_SHIFT = 6.0        # pixels: how far a single keypoint may deviate from the mean offset
BG_MIN = 14.0            # colour distance to the empty pitch (best of 3 × 3 neighbours) below which a pixel counts as grass
SHADOW_TONE = 0.05       # distance in hue (shares of blue, green, red) below which a darker point counts as grass in shadow
PURE = 90.0              # colour distance to the empty pitch from which a pixel counts as pure (full weight)
OCCLUDE = 0.06           # m: how far behind the frontmost surface a spot may lie
OUTLIER = 45.0           # colour distance to the mean from pass 1 from which a value does not count in the second pass
ENOUGH = 0.5             # weight from which a spot counts as seen
MAX_ALIGN = 2.5          # pixels: how far a body part may be shifted in the process
MIN_ALIGN_TEXELS = 24    # fewer visible spots: no shifting
RIDGE = 0.02             # damping against large shifts (fraction of the trace of the normal equation)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def across(v, axis):
    """Component of v perpendicular to axis, length 1."""
    return unit(v - (v * axis).sum(-1, keepdims=True) * axis)


def grid():
    """Per body part the texel centres: angle, t, and their index in the tile."""
    out = []
    for name, (x, y, w, h), (t0, t1), profile in SEGMENTS:
        cols, rows = np.meshgrid(np.arange(w), np.arange(h))
        theta = (cols + 0.5) / w * 2 * np.pi - np.pi
        t = t0 + (rows + 0.5) / h * (t1 - t0)
        prof = np.array(profile)
        rx, rz = np.interp(t, prof[:, 0], prof[:, 1]), np.interp(t, prof[:, 0], prof[:, 2])
        out.append({"name": name, "theta": theta.ravel(), "t": t.ravel(), "rx": rx.ravel(), "rz": rz.ravel(),
                    "index": ((y + rows) * TILE + x + cols).ravel()})
    return out


def surface(J, n, height, cells, yaw=None):
    """World points and normals (P, N, 3) of all texels for joints J (P, 20, 3). `yaw` (P,): rotation of the torso about its long axis (rad),
    which turns the texels further relative to the orientation estimated from the keypoints (see fit_yaw)."""
    g = lambda name: J[:, n[name]]  # noqa: E731
    up_world = np.array([0.0, 0.0, 1.0])
    s = (height / REF_HEIGHT)[:, None]
    hip_mid, sh_mid = (g("lHip") + g("rHip")) / 2, (g("lShoulder") + g("rShoulder")) / 2
    left_h, left_s = unit(g("lHip") - g("rHip")), unit(g("lShoulder") - g("rShoulder"))
    spine = sh_mid - hip_mid
    up = unit(spine)
    chest_forward = unit(np.cross(left_s, up))
    points, normals = [], []
    for c in cells:
        name, th, t = c["name"], c["theta"][None, :], c["t"][None, :]
        rx, rz = c["rx"][None, :] * s, c["rz"][None, :] * s
        if name == "torso":
            k = np.clip(t, 0, 1)[..., None]
            left = unit(left_h[:, None] * (1 - k) + left_s[:, None] * k)
            F = unit(np.cross(left, up[:, None]))
            S = np.cross(up[:, None], F)
            centre = hip_mid[:, None] + t[..., None] * spine[:, None]
        elif name == "head":
            axis = unit(g("head") - g("neck"))
            F = across(g("nose") - g("head"), axis)[:, None]
            S = np.cross(axis, F[:, 0])[:, None]
            centre = sh_mid[:, None] + (t * HEAD_SHARE * height[:, None])[..., None] * axis[:, None]
        else:
            part, side = name.split("_")
            L = "l" if side == "l" else "r"
            a, b = {"upperarm": ("Shoulder", "Elbow"), "lowerarm": ("Elbow", "Wrist"), "thigh": ("Hip", "Knee"),
                    "calf": ("Knee", "Ankle"), "foot": ("Heel", "Toe")}[part]
            A, B = g(L + a), g(L + b)
            if part == "foot":
                A, B = A + FOOT_LIFT * s * up_world, B + FOOT_LIFT * s * up_world
            axis = unit(B - A)
            if part in ("upperarm", "lowerarm"):
                F = across(chest_forward, axis)
                S = np.cross(F, axis)
            else:
                S = across(left_h, axis)
                F = np.cross(axis, S)
            F, S = F[:, None], S[:, None]
            centre = A[:, None] + t[..., None] * (B - A)[:, None]
        if name == "torso" and yaw is not None:
            th = th + yaw[:, None]
        # th is the polar angle around the axis (not the ellipse parameter): that is how the viewer reads it (web/avatar-look.js, atan2 of the mesh points around the
        # axis). With the ellipse parameter a feature (e.g. the number) would sit in the viewer shifted and distorted by rz/rx.
        cos, sin = np.cos(th)[..., None], np.sin(th)[..., None]
        rho = 1.0 / np.sqrt((cos / rz[..., None]) ** 2 + (sin / rx[..., None]) ** 2)
        x, y = rho * cos, rho * sin
        points.append(centre + x * F + y * S)
        normals.append(unit(x / rz[..., None] ** 2 * F + y / rx[..., None] ** 2 * S))
    return np.concatenate(points, axis=1), np.concatenate(normals, axis=1)


# Per body part: the keypoints it is aligned to (start, end) and the t at which the end is reached
ANCHORS = {"torso": (("lHip", "rHip"), ("lShoulder", "rShoulder"), 1.0), "head": (("lShoulder", "rShoulder"), ("nose",), 0.6),
           "upperarm": (("Shoulder",), ("Elbow",), 1.0), "lowerarm": (("Elbow",), ("Wrist",), 1.0),
           "thigh": (("Hip",), ("Knee",), 1.0), "calf": (("Knee",), ("Ankle",), 1.0), "foot": (("Ankle",), ("Ankle",), 1.0)}
COCO_ORDER = list(COCO_JOINT)
JOINT_SLOT = {COCO_JOINT[c]: k for k, c in enumerate(COCO_ORDER)}


def anchor_weights(cells):
    """Matrix (texel, 13): share of each keypoint in the offset of a texel."""
    rows = []
    for c in cells:
        part, _, side = c["name"].partition("_")
        a, b, reach = ANCHORS[part]
        name = lambda j: j if not side else side + j  # noqa: E731
        m = np.zeros((len(c["t"]), len(COCO_ORDER)))
        w = np.clip(c["t"] / reach, 0, 1)
        for j in a:
            m[:, JOINT_SLOT[name(j)]] += (1 - w) / len(a)
        for j in b:
            m[:, JOINT_SLOT[name(j)]] += w / len(b)
        rows.append(m)
    return np.concatenate(rows)


def running(values, half=2):
    """Running median over time (axis 0), NaN does not count."""
    out = np.full_like(values, np.nan)
    for f in range(len(values)):
        win = values[max(0, f - half):f + half + 1]
        ok = ~np.isnan(win[..., 0])
        cnt = ok.sum(axis=0)
        med = np.nanmedian(np.where(ok[..., None], win, np.nan), axis=0) if ok.any() else out[f]
        out[f] = np.where((cnt >= 2)[..., None], med, values[f])
    return out


def shifts(cam, kp, lens, J, n):
    """Offset (T, 13, 2) per frame and keypoint between detection and computed skeleton, in the lens of the detection.
    Uncertain or deviating points take the median of the frame; NaN = frame unusable."""
    T = len(kp)
    out = np.full((T, len(COCO_ORDER), 2), np.nan)
    joints = [n[COCO_JOINT[c]] for c in COCO_ORDER]
    for li, lens_name in enumerate(LENSES):
        frames = np.flatnonzero(lens == li)
        if not len(frames):
            continue
        uv = veo_camera.project(cam, lens_name, J[frames][:, joints].reshape(-1, 3)).reshape(len(frames), len(joints), 2)
        diff = kp[frames][:, COCO_ORDER, :2] - uv
        good = (np.nan_to_num(kp[frames][:, COCO_ORDER, 2]) >= MIN_CONF) & ~np.isnan(diff[..., 0])
        for k, f in enumerate(frames):
            if good[k].sum() < 4:
                continue
            med = np.median(diff[k][good[k]], axis=0)
            if np.linalg.norm(med) > MAX_SHIFT:
                continue
            ok = good[k] & (np.linalg.norm(diff[k] - med, axis=1) < JOINT_SHIFT)
            out[f] = np.where(ok[:, None], diff[k], med)
    return running(out)


def grass(colour, background, uv):
    """Which pixels look like the empty pitch: almost identical (best of 3 × 3 neighbours) or same
    hue, only darker (shadow of a player on the grass). Plus the colour distance to the empty pitch."""
    chroma = colour / (colour.sum(axis=1, keepdims=True) + 1)
    near, tone, light = np.full(len(colour), np.inf), np.full(len(colour), np.inf), np.zeros(len(colour))
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            bg = sample(background, uv + (dx, dy))
            near = np.minimum(near, np.linalg.norm(colour - bg, axis=1))
            d = np.linalg.norm(chroma - bg / (bg.sum(axis=1, keepdims=True) + 1), axis=1)
            better = d < tone
            tone[better], light[better] = d[better], (colour.sum(axis=1) / (bg.sum(axis=1) + 1))[better]
    return (near < BG_MIN) | ((tone < SHADOW_TONE) & (light > 0.25) & (light < 1.15)), near


def sample(image, uv):
    """Bilinear colour (N, 3) at pixels uv (N, 2) of an image (H, W, 3)."""
    h, w = image.shape[:2]
    x, y = np.clip(uv[:, 0] - 0.5, 0, w - 1.001), np.clip(uv[:, 1] - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    at = lambda yy, xx: image[yy, xx].astype(np.float32)  # noqa: E731
    return at(y0, x0) * (1 - fx) * (1 - fy) + at(y0, x0 + 1) * fx * (1 - fy) + at(y0 + 1, x0) * (1 - fx) * fy + at(y0 + 1, x0 + 1) * fx * fy


MASK_PAD = 24   # pixels of surroundings around the player for the person mask (the neighbours must be in the crop so that the mask separates them)


def segmenter():
    """Segmentation model for person masks (models/yolo11x-seg.pt)."""
    from ultralytics import YOLO
    return YOLO(str(Path(__file__).parent.parent / "models" / "yolo11x-seg.pt"))


def person_masks(model, crops, uvs, scale=3):
    """Person mask per crop (BGR) with the visible spots of the player uvs (N, 2 in crop coordinates): bool image the size of the
    crop, widened by one pixel (thin arms would otherwise drop out at the edge), of the person containing the most spots; None if
    fewer than 30 % of the spots lie in one person. In a duel many spots of one player lie on the opponent."""
    out = [None] * len(crops)
    if not crops:
        return out
    big = [cv2.resize(c, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) for c in crops]
    results = model.predict(big, classes=[0], imgsz=640, conf=0.15, retina_masks=True, verbose=False)
    for i, (crop, uv, r) in enumerate(zip(crops, uvs, results)):
        if r.masks is None or not len(r.masks.data):
            continue
        masks = r.masks.data.cpu().numpy() > 0.5
        ui = np.clip((uv[:, 0] * scale).astype(int), 0, masks.shape[2] - 1)
        vi = np.clip((uv[:, 1] * scale).astype(int), 0, masks.shape[1] - 1)
        score = masks[:, vi, ui].mean(axis=1)
        best = int(score.argmax())
        if score[best] >= 0.3:
            small = cv2.resize(masks[best].astype(np.uint8), (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_AREA) > 0
            out[i] = cv2.dilate(small.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    return out


def in_mask(entry, uv):
    """Which pixels uv (N, 2) lie in the mask of a player (entry = (x0, y0, mask) from `person_masks`; None = no mask: all)."""
    if entry is None:
        return np.ones(len(uv), bool)
    x0, y0, mask = entry
    h, w = mask.shape
    return mask[np.clip(np.round(uv[:, 1] - y0 - 0.5).astype(int), 0, h - 1), np.clip(np.round(uv[:, 0] - x0 - 0.5).astype(int), 0, w - 1)]


VIEW_OUTLIER = {"torso": 400.0, "head": 110.0}   # colour distance to the ordinary mean from which a value does not count in the view texture. Torso practically off: a white print on a
                                                 # red shirt lies 150 to 300 from the blurred mean, a tighter filter (45, 110) left only the middle of the number (narrow
                                                 # and tall). Head tight: without a filter foreign colours from the duel stain it (team colour in the face).
VIEW_PARTS = ("torso", "head")   # body parts with a view texture; thin parts (arms, legs, feet) stay with the mean: a single frame is often a few pixels off there
VIEW_DEPTH = 3         # this many frames per body part and view may fill gaps of the best frame


def tile_geometry():
    """Per texel of the tile: index of the body part (-1 = unused) and angle fraction around its axis (0 to 1; 0.5 = front)."""
    part = np.full(TILE * TILE, -1)
    frac = np.zeros(TILE * TILE)
    for s, (_, (x, y, w, h), _, _) in enumerate(SEGMENTS):
        rows, cols = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        at = ((y + rows) * TILE + x + cols).ravel()
        part[at], frac[at] = s, ((cols + 0.5) / w).ravel()
    return part, frac


def view_texture(texel, colour, weight, quality, obs, nobs, sectors=4, depth=VIEW_DEPTH, outlier=None):
    """Texture of a player from contiguous frames per view instead of the mean of all frames.
    The averaged image is blurrier than any single one, because the same texel in different frames hits slightly different real spots
    (torso rotation, fabric, pose error); a single frame, by contrast, warps smoothly and stays sharp (digits and lettering can be read).
    Per body part and view (`sectors` equally sized angle ranges around the axis, softly blended) the frame with the best quality
    (near, frontal, many spots) supplies all its texels; if one is missing there, it comes from the next best (up to `depth` frames).
    Input per observation: texel in the tile (N,), colour (N, 3), weight (N,), quality (N,), frame index (N,) from 0 to nobs - 1.
    Returns: colours (TILE², 3) and weight of the seen spots (TILE²; spots without a value have weight 0 and colour 0)."""
    size = TILE * TILE
    wsum = np.bincount(texel, weight, minlength=size)
    ref = np.stack([np.bincount(texel, weight * colour[:, ch], minlength=size) for ch in range(3)], axis=1) / np.maximum(wsum, 1e-9)[:, None]
    part, frac = tile_geometry()
    in_view = np.isin(part, [i for i, sg in enumerate(SEGMENTS) if sg[0] in VIEW_PARTS])   # (texel,): view texture instead of mean
    # mean of the remaining parts: without outliers (as before, OUTLIER), the views with a loose filter instead
    limits = VIEW_OUTLIER if outlier is None else {name: outlier for name in VIEW_PARTS}
    limit = np.full(size, OUTLIER)
    for k, sg in enumerate(SEGMENTS):
        if sg[0] in VIEW_PARTS:
            limit[part == k] = limits[sg[0]]
    keep = np.linalg.norm(colour - ref[texel], axis=1) < limit[texel]
    mean_w = weight * keep
    mean_sum = np.stack([np.bincount(texel, mean_w * colour[:, ch], minlength=size) for ch in range(3)], axis=1)
    seen = np.bincount(texel, mean_w, minlength=size)
    mean = mean_sum / np.maximum(seen, 1e-9)[:, None]
    weight = mean_w
    centre = 0.5 + np.arange(sectors) / sectors
    dist = np.abs((frac[None, :] - centre[:, None] + 0.5) % 1.0 - 0.5)
    blend = np.where(dist < 1.0 / sectors, np.cos(np.pi * dist * sectors / 2) ** 2, 0.0)   # (view, texel); sum over the views = 1
    groups = len(SEGMENTS) * sectors
    score = np.zeros(groups * nobs)
    for k in range(sectors):
        score += np.bincount((part[texel] * sectors + k) * nobs + obs, blend[k, texel] * weight * quality, minlength=groups * nobs)
    score = score.reshape(groups, nobs)
    order = np.argsort(-score, axis=1)[:, :depth]
    field, have = np.zeros((sectors, size, 3)), np.zeros((sectors, size), bool)
    for r in range(order.shape[1]):
        for k in range(sectors):
            g = part[texel] * sectors + k
            take = (obs == order[g, r]) & (score[g, order[g, r]] > 0) & (blend[k, texel] > 0) & (weight > 0) & ~have[k, texel]
            field[k, texel[take]] = colour[take]
            have[k, texel[take]] = True
    mix = blend * have
    total = mix.sum(axis=0)
    out = np.einsum("kt,ktc->tc", mix, field) / np.maximum(total, 1e-9)[:, None]
    return np.where((in_view & (total > 0))[:, None], out, mean), seen


def frame_masks(model, observed):
    """Person masks of the players of a frame (output of observe): list of (x0, y0, mask) or None per observation."""
    boxes = []
    for o in observed:
        x0, y0 = np.maximum(np.floor(o["uv"].min(axis=0) - MASK_PAD), 0).astype(int)
        x1, y1 = np.ceil(o["uv"].max(axis=0) + MASK_PAD + 1).astype(int)
        boxes.append((x0, y0, o["image"][y0:y1, x0:x1]))
    found = person_masks(model, [b[2] for b in boxes], [o["uv"] - b[:2] for o, b in zip(observed, boxes)])
    return [None if m is None else (b[0], b[1], m) for b, m in zip(boxes, found)]


def gradient(image, uv):
    """Colour (N, 3) and its derivative in x and y (N, 3) at the pixels uv."""
    c = sample(image, uv)
    gx = sample(image, uv + (0.5, 0)) - sample(image, uv - (0.5, 0))
    gy = sample(image, uv + (0, 0.5)) - sample(image, uv - (0, 0.5))
    return c, gx, gy


def solve_shift(res, gx, gy, w, ridge):
    """Shift d (2,) in pixels that makes sum w * |res + d_x gx + d_y gy|² small (res = colour - reference); the damping pulls towards 0."""
    a = np.array([[np.sum(w[:, None] * gx * gx), np.sum(w[:, None] * gx * gy)], [np.sum(w[:, None] * gx * gy), np.sum(w[:, None] * gy * gy)]])
    b = -np.array([np.sum(w[:, None] * gx * res), np.sum(w[:, None] * gy * res)])
    lam = ridge * np.trace(a) + 1e-6
    return np.clip(np.linalg.solve(a + lam * np.eye(2), b), -MAX_ALIGN, MAX_ALIGN)


def align(image, uv, seg, weight, ref, ok, passes=2):
    """Shift (N, 2) of the visible spots of a player in a frame so that its image matches the mean so far `ref` (N, 3 per spot):
    first the whole body, then each body part on its own (damped more strongly). `ok`: spots whose reference is reliable; `seg`: body part per spot.
    The keypoints (shifts) are accurate only to about 1 to 2 pixels; the remaining blur in the mean comes from that."""
    shift = np.zeros((len(uv), 2))
    wt = weight * ok
    if ok.sum() < MIN_ALIGN_TEXELS:
        return shift
    body, part = np.zeros(2), np.zeros((len(SEGMENTS), 2))
    for _ in range(passes):
        c, gx, gy = gradient(image, uv + body)
        good = ok & (np.linalg.norm(c - ref, axis=1) < OUTLIER)
        if good.sum() >= MIN_ALIGN_TEXELS:
            body = np.clip(body + solve_shift(c[good] - ref[good], gx[good], gy[good], wt[good], RIDGE), -MAX_ALIGN, MAX_ALIGN)
        c, gx, gy = gradient(image, uv + body + part[seg])
        good = ok & (np.linalg.norm(c - ref, axis=1) < OUTLIER)
        for k in range(len(part)):
            m = good & (seg == k)
            if m.sum() >= MIN_ALIGN_TEXELS:
                part[k] = np.clip(part[k] + solve_shift(c[m] - ref[m], gx[m], gy[m], wt[m], RIDGE * 5), -MAX_ALIGN, MAX_ALIGN)
    return body + part[seg]


def load_scene(video, det_path, camera_path, background_path, scene_dir, mesh_path=None):
    """Everything a pass over the frames of the scene needs: camera, players with keypoints in the video (they
    get a texture) and all other figures (they only occlude), joints in world coordinates."""
    scene_dir = Path(scene_dir)
    cam = veo_camera.load(camera_path)
    det = json.loads(Path(det_path).read_text())
    meta, _, pos, present, (joints, names, slots, _) = check_motion.load(scene_dir)
    own_tracking = "eigenes Tracking" in meta.get("source", {}).get("notes", "")   # scene without Veo (tools/veo_scene.py with "-")
    views = np.load(f"{det_path}.players{'_own' if own_tracking else ''}.npz")
    n = {name: i for i, name in enumerate(names)}
    entities = meta["entities"]
    W, H = cam["lensSize"]
    cells = grid()
    players, others = [], []
    for slot, entity in enumerate(slots):
        e = entities[entity]
        here = present[:, entity]
        if not here.any():
            continue
        world = joints[:, slot].astype(float).copy()
        world[..., :2] += pos[:, entity, None, :2]
        world[~here] = np.nan
        legs = np.linalg.norm(world[:, n["lHip"]] - world[:, n["lKnee"]], axis=-1) + np.linalg.norm(world[:, n["lKnee"]] - world[:, n["lAnkle"]], axis=-1)
        height = float(np.nanmedian(legs)) / 0.5   # leg (hip to ankle) is roughly half the body height
        if f"{e['id']}.kp" not in views:
            others.append({"world": world, "height": height, "here": here})
            continue
        kp, lens, down = views[f"{e['id']}.kp"], views[f"{e['id']}.lens"], views[f"{e['id']}.down"]
        lens = np.where(np.isnan(lens), -1, lens).astype(int)
        shift = shifts(cam, kp, lens, world, n)
        usable = here & ~np.isnan(shift[:, 0, 0]) & ~down
        players.append({"id": e["id"], "entity": entity, "team": e["team"], "group": e["team"] + ("-gk" if e.get("role") == "goalkeeper" else ""),
                        "world": world, "height": height, "lens": lens, "shift": shift, "usable": usable})
    return {"video": video, "cam": cam, "det": det, "meta": meta, "present": present, "n": n, "W": W, "H": H,
            "total": meta["frames"], "ratio": det["fps"] / meta["fps"],
            "background": cv2.imread(str(background_path)).astype(np.float32),
            "cells": cells, "index": np.concatenate([c["index"] for c in cells]), "anchor": anchor_weights(cells),
            "segment": np.concatenate([np.full(len(c["t"]), s) for s, c in enumerate(cells)]),
            "players": players, "others": others,
            "mesh": avatar_mesh.AvatarMesh(mesh_path, SEGMENTS, TILE) if mesh_path else None}


def frames(sc):
    """The frames of the scene (number f of the motion data, video frame), once from start to end."""
    cap = video_io.open_video(sc["video"])
    frame_no, image = -1, None
    for f in range(sc["total"]):
        want = min(int(round(f * sc["ratio"])), len(sc["det"]["frames"]) - 1)
        while frame_no < want:
            ok, image = cap.read()
            frame_no += 1
            if not ok:
                break
        if image is None:
            break
        yield f, image
    cap.release()


YAW_SPAN = np.deg2rad(40.0)    # how far the torso may be rotated per frame relative to the estimate from the keypoints
YAW_STEP = np.deg2rad(8.0)
YAW_PRIOR = 4.0                # colour distance that a rotation by the whole span costs (damping for an unclear frame)
YAW_ERR_CAP = 80.0             # single deviations count at most this much (occlusion, grass at the edge)
YAW_MIN_TEXELS = 150


def best_yaw(sc, f, image, a, fit):
    """Rotation of the torso of player a in frame f (rad) at which the colours of the torso texels in the image best match the reference.
    `fit` = (colours (P, tile², 3), seen (P, tile²)). The pose from the keypoints is off by 20 to 30° for rotations,
    which is as much as the back print is wide. Computes the torso only: grid with YAW_STEP, then fine search."""
    p, n, cam, H = sc["players"][a], sc["n"], sc["cam"], sc["H"]
    li = int(p["lens"][f])
    if li < 0:   # no keypoint reference in this frame: pose stays
        return 0.0
    lens_name = LENSES[li]
    lens_image = image[li * H:(li + 1) * H]
    torso = sc["cells"][0]
    texel = torso["index"]
    ref, seen = fit[0][a][texel], fit[1][a][texel]
    if seen.sum() < YAW_MIN_TEXELS:
        return 0.0
    J, height = p["world"][f][None], np.array([p["height"]])
    centre = cam["lenses"][lens_name]["centre"]
    shift = sc["anchor"][:len(texel)] @ p["shift"][f]

    def cost(d):
        pts, nrm = surface(J, n, height, sc["cells"][:1], np.array([d]))
        view = centre - pts[0]
        dist = np.linalg.norm(view, axis=-1)
        facing = (nrm[0] * view).sum(-1) / dist
        uv = veo_camera.project(cam, lens_name, pts[0]) + shift
        ok = seen & (facing > 0.3) & (uv[:, 0] >= 1) & (uv[:, 0] < sc["W"] - 2) & (uv[:, 1] >= 1) & (uv[:, 1] < H - 2)
        if ok.sum() < YAW_MIN_TEXELS:
            return np.inf
        err = np.minimum(np.linalg.norm(sample(lens_image, uv[ok]) - ref[ok], axis=1), YAW_ERR_CAP)
        return float((err * facing[ok]).sum() / facing[ok].sum()) + YAW_PRIOR * (d / YAW_SPAN) ** 2

    grid_ = np.arange(-YAW_SPAN, YAW_SPAN + 1e-9, YAW_STEP)
    costs = [cost(d) for d in grid_]
    d = float(grid_[int(np.argmin(costs))])
    if not np.isfinite(min(costs)):
        return 0.0
    fine = [d - YAW_STEP / 2, d + YAW_STEP / 2]
    fc = [cost(x) for x in fine]
    return float(([d] + fine)[int(np.argmin([min(costs)] + fc))])


def fit_yaw(sc, rounds=2, began=None):
    """Rotation of the torso per frame and player: {(f, player): rad}. Round 0 averages the frames as usual; in each further round the
    rotation at which the torso best matches the mean so far is searched per frame, and the mean is rebuilt with it (it gets sharper in the process)."""
    players, index = sc["players"], sc["index"]
    P, size = len(players), len(players) * TILE * TILE
    table, ref = {}, None
    for r in range(rounds + 1):
        sums, wsum = np.zeros((size, 3)), np.zeros(size)
        new = {}
        for f, image in frames(sc):
            fit = None if r == 0 else (ref[0].reshape(P, TILE * TILE, 3), ref[1].reshape(P, TILE * TILE))
            for o in observe(sc, f, image, yaw=new, fit=fit):
                texel = o["player"] * TILE * TILE + index[o["cell"]]
                w = o["weight"] * (1.0 if r == 0 else (np.linalg.norm(o["colour"] - ref[0][texel], axis=1) < 80.0))
                for ch in range(3):
                    sums[:, ch] += np.bincount(texel, w * o["colour"][:, ch], minlength=size)
                wsum += np.bincount(texel, w, minlength=size)
        ref = (sums / np.maximum(wsum, 1e-9)[:, None], wsum >= ENOUGH)
        table = new
        if r:
            d = np.degrees(np.array(list(table.values())))
            print(f"  Rotation round {r}: mean {d.mean():+.1f}°, spread {d.std():.1f}°, in absolute value over 20°: {np.mean(np.abs(d) > 20):.0%}"
                  + (f" [{time.time() - began:.0f} s]" if began else ""), flush=True)
    return table


def observe(sc, f, image, only=None, yaw=None, fit=None):
    """What frame f reveals about the surface of the players: per player (only `only`, otherwise all with a usable orientation)
    the visible spots ("cell" = index in the order of grid()), their pixels uv, colours and weights.
    All figures in the frame may occlude, including those whose colours do not count in this frame.
    `yaw`: table {(f, player): rotation of the torso (rad)} from fit_yaw; with `fit` (reference colours, seen) it is determined for this frame first."""
    players, others, n, cells, index, anchor = sc["players"], sc["others"], sc["n"], sc["cells"], sc["index"], sc["anchor"]
    cam, W, H, background = sc["cam"], sc["W"], sc["H"], sc["background"]
    N = len(index)
    active = [k for k, p in enumerate(players) if p["usable"][f]]
    if not active:
        return []
    cover = [players[k] for k, p in enumerate(players) if p["world"][f, 0, 0] == p["world"][f, 0, 0] and not p["usable"][f]]
    cover += [o for o in others if o["here"][f]]
    bodies = [players[k] for k in active] + cover
    J = np.stack([b["world"][f] for b in bodies])
    heights = np.array([b["height"] for b in bodies])
    mesh = sc.get("mesh")
    turn = np.zeros(len(bodies))
    for k, a in enumerate(active):
        if fit is not None and (only is None or players[a]["id"] in only):
            yaw[(f, a)] = best_yaw(sc, f, image, a, fit)
        turn[k] = yaw.get((f, a), 0.0) if yaw is not None else 0.0
    pts, nrm = surface(J, n, heights, cells, turn if turn.any() else None)
    if mesh is not None:   # surface of the viewer mesh instead of the cylinders, where the viewer draws the figure (tools/avatar_mesh.py)
        for k, b in enumerate(bodies):
            got = mesh.points(f, b["id"], index) if "id" in b else None
            if got is not None:
                ok = ~np.isnan(got[0][:, 0])
                pts[k][ok], nrm[k][ok] = got[0][ok], got[1][ok]
    out = []
    for li, lens_name in enumerate(LENSES):
        lens_image = image[li * H:(li + 1) * H]
        lens_bg = background[li * H:(li + 1) * H]
        centre = cam["lenses"][lens_name]["centre"]
        view = centre - pts
        dist = np.linalg.norm(view, axis=-1)
        facing = (nrm * view).sum(-1) / dist
        uv = veo_camera.project(cam, lens_name, pts.reshape(-1, 3)).reshape(len(bodies), N, 2)
        uv_raw = uv.copy()   # without offset to the detected keypoints (for measurements)
        for k, b in enumerate(bodies):
            if "shift" in b and b["lens"][f] == li and not np.isnan(b["shift"][f, 0, 0]):
                uv[k] += anchor @ b["shift"][f]
        inside = (facing > 0.15) & (uv[..., 0] >= 1) & (uv[..., 0] < W - 2) & (uv[..., 1] >= 1) & (uv[..., 1] < H - 2)
        if not inside.any():
            continue
        # depth buffer from all visible surfaces (2 × 2 pixels per spot)
        depth = np.full((H, W), np.inf, np.float32)
        ui, vi, di = uv[..., 0][inside].astype(int), uv[..., 1][inside].astype(int), dist[inside]
        for du in (0, 1):
            for dv in (0, 1):
                np.minimum.at(depth, (np.minimum(vi + dv, H - 1), np.minimum(ui + du, W - 1)), di)
        for k, a in enumerate(active):
            if only is not None and players[a]["id"] not in only:
                continue
            m = inside[k]
            if not m.any():
                continue
            q = uv[k][m]
            front = dist[k][m] <= depth[q[:, 1].astype(int), q[:, 0].astype(int)] + OCCLUDE
            q = q[front]
            if not len(q):
                continue
            colour = sample(lens_image, q)
            empty, apart = grass(colour, lens_bg, q)
            # Weight: seen frontally, resolution (pixels per metre), no grass colour. Arms and legs are only a few
            # pixels wide, many pixels mix body and grass; the more clearly a point stands out from the empty pitch,
            # the purer it shows the body and the more it counts.
            scale = 1.0 / dist[k][m][front]
            w = (facing[k][m][front] - 0.1) * scale * 20.0 * ~empty * np.minimum(apart / PURE, 1.0) ** 2
            out.append({"player": a, "lens": li, "cell": np.flatnonzero(m)[front], "uv": q, "colour": colour, "weight": w,
                        "facing": facing[k][m][front], "dist": dist[k][m][front], "image": lens_image,
                        "uv_raw": uv_raw[k][m][front]})
    return out


def main(video, det_path, camera_path, background_path, scene_dir, check_path=None, quality_power=0.0, align_rounds=0, masks=False, views=0, turn=0, mesh_path=None, view_depth=VIEW_DEPTH):
    began = time.time()
    scene_dir = Path(scene_dir)
    sc = load_scene(video, det_path, camera_path, background_path, scene_dir, mesh_path)
    players, index = sc["players"], sc["index"]
    present = sc["present"]
    P = len(players)
    print(f"{P} players with keypoints in the video; frames with usable orientation: "
          f"{sum(int(p['usable'].sum()) for p in players)} of {sum(int(present[:, p['entity']].sum()) for p in players)}", flush=True)

    yaw = fit_yaw(sc, turn, began) if turn else None   # rotation of the torso per frame (None = pose from the keypoints)

    if views:   # view texture: one contiguous frame per body part and view (view_texture)
        model = segmenter() if masks else None
        store = [{k: [] for k in ("texel", "colour", "weight", "quality", "obs")} for _ in range(P)]
        for f, image in frames(sc):
            observed = observe(sc, f, image, yaw=yaw)
            entries = frame_masks(model, observed) if masks else [None] * len(observed)
            for o, entry in zip(observed, entries):
                st = store[o["player"]]
                n = len(st["obs"])
                st["texel"].append(index[o["cell"]].astype(np.int64))
                st["colour"].append(o["colour"].astype(np.float32))
                st["weight"].append((o["weight"] * in_mask(entry, o["uv"])).astype(np.float64))
                st["quality"].append((o["facing"] / o["dist"]).astype(np.float64))
                st["obs"].append(np.full(len(o["cell"]), n, np.int64))
        mean_rows, wplain_rows = [], []
        for a in range(P):
            st = store[a]
            if not st["obs"]:
                mean_rows.append(np.zeros((TILE * TILE, 3)))
                wplain_rows.append(np.zeros(TILE * TILE))
                continue
            cat = {k: np.concatenate(v) for k, v in st.items()}
            tex, seen = view_texture(cat["texel"], cat["colour"], cat["weight"], cat["quality"], cat["obs"], len(st["obs"]), sectors=views, depth=view_depth)
            mean_rows.append(tex)
            wplain_rows.append(seen)
        mean, wplain = np.concatenate(mean_rows), np.concatenate(wplain_rows)
        store = None
        print(f"  [{time.time() - began:.0f} s] views", flush=True)
    else:
        # Pass 1: simple weighted mean (and the best quality per spot). Then `align_rounds` passes in which each body part
        # is shifted per frame onto the mean so far, outliers drop out and near, frontal frames count more.
        size = P * TILE * TILE
        mean, wplain, best = None, None, np.zeros(size)
        model, mask_cache = (segmenter() if masks else None), {}
        for rnd in range(1 + max(align_rounds, 1)):
            sums, wq, wp = np.zeros((size, 3)), np.zeros(size), np.zeros(size)
            for f, image in frames(sc):
                observed = observe(sc, f, image, yaw=yaw)
                if masks and rnd == 0:   # compute person masks once per frame and player and keep them for the further passes
                    for o, entry in zip(observed, frame_masks(model, observed)):
                        mask_cache[(f, o["player"], o["lens"])] = entry
                for o in observed:
                    texel = o["player"] * TILE * TILE + index[o["cell"]]
                    colour, w = o["colour"], o["weight"]
                    if masks:
                        w = w * in_mask(mask_cache[(f, o["player"], o["lens"])], o["uv"])
                    q = o["facing"] / o["dist"]
                    if rnd == 0:
                        np.maximum.at(best, texel, q)
                    else:
                        if align_rounds:
                            shift = align(o["image"], o["uv"], sc["segment"][o["cell"]], w, mean[texel], wplain[texel] >= ENOUGH)
                            colour = sample(o["image"], o["uv"] + shift)
                        w = w * (np.linalg.norm(colour - mean[texel], axis=1) < OUTLIER)
                    wg = w * np.minimum(q / np.maximum(best[texel], 1e-9), 1.0) ** quality_power if rnd else w
                    for ch in range(3):
                        sums[:, ch] += np.bincount(texel, wg * colour[:, ch], minlength=size)
                    wq += np.bincount(texel, wg, minlength=size)
                    wp += np.bincount(texel, w, minlength=size)   # "seen" does not depend on the quality
            mean, wplain = sums / np.maximum(wq, 1e-9)[:, None], wp
            print(f"  [{time.time() - began:.0f} s] pass {rnd + 1}", flush=True)

    weight = wplain.reshape(P, TILE * TILE)
    colour = mean.reshape(P, TILE * TILE, 3)
    seen = weight >= ENOUGH
    used = np.zeros(TILE * TILE, bool)
    used[index] = True
    print("Seen share of the surface per player:", {p["id"]: round(float(seen[k][used].mean()), 2) for k, p in enumerate(players)}, flush=True)

    # Fill gaps: mirrored side, team mean for shirt/shorts/socks, otherwise mean of the player's row
    mirror = np.arange(TILE * TILE)
    for name, (x, y, w, h), _, _ in SEGMENTS:
        other = name[:-1] + ("r" if name.endswith("_l") else "l") if name[-2:] in ("_l", "_r") else name
        ox, oy = next(s[1][:2] for s in SEGMENTS if s[0] == other)
        rows, cols = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        mirror[((y + rows) * TILE + x + cols).ravel()] = ((oy + rows) * TILE + ox + (w - 1 - cols)).ravel()
    filled = colour.copy()
    have = seen.copy()
    take = ~have & seen[:, mirror]
    filled[take] = colour[:, mirror][take]
    have |= take
    groups = {}
    for k, p in enumerate(players):
        groups.setdefault(p["group"], []).append(k)
    kit = np.zeros(TILE * TILE, bool)
    for name, (x, y, w, h), _, _ in SEGMENTS:
        if name == "torso" or name.split("_")[0] in ("thigh", "calf"):
            kit[(np.arange(y, y + h)[:, None] * TILE + np.arange(x, x + w)[None, :]).ravel()] = True
    team_tiles, extra, extra_have = {}, [], []
    for group, members in groups.items():
        wsum = weight[members].sum(axis=0)
        gmean = (colour[members] * weight[members][..., None]).sum(axis=0) / np.maximum(wsum, 1e-9)[:, None]
        gseen = (seen[members].sum(axis=0) >= 1)
        for k in members:
            take = ~have[k] & gseen & kit   # only shirt, shorts, socks from the team mean; arms (base layer, gloves), head and feet differ per player
            filled[k][take] = gmean[take]
            have[k] |= take
        if not group.endswith("-gk") and len(members) >= 2:   # tile for players of the team who were not visible in the video
            team_tiles[group] = P + len(extra)
            extra.append(gmean)
            extra_have.append(gseen.copy())
    filled = np.concatenate([filled, np.array(extra).reshape(-1, TILE * TILE, 3)])
    have = np.concatenate([have, np.array(extra_have, bool).reshape(-1, TILE * TILE)])   # bool also without a team tile, else "~" below fails
    for k in range(len(filled)):
        for name, (x, y, w, h), _, _ in SEGMENTS:
            block = (np.arange(y, y + h)[:, None] * TILE + np.arange(x, x + w)[None, :])
            for row in block:
                ok = have[k][row]
                if ok.any() and not ok.all():
                    filled[k][row[~ok]] = filled[k][row[ok]].mean(axis=0)
                    have[k][row[~ok]] = True
            ok = have[k][block.ravel()]
            if not ok.all():
                fill = filled[k][block.ravel()[ok]].mean(axis=0) if ok.any() else np.array([128.0, 128.0, 128.0])
                filled[k][block.ravel()[~ok]] = fill

    rows_needed = -(-len(filled) // COLUMNS)
    atlas = np.zeros((rows_needed * TILE, COLUMNS * TILE, 3), np.uint8)
    for k in range(len(filled)):
        tile = np.clip(filled[k], 0, 255).reshape(TILE, TILE, 3).astype(np.uint8)
        atlas[(k // COLUMNS) * TILE:(k // COLUMNS + 1) * TILE, (k % COLUMNS) * TILE:(k % COLUMNS + 1) * TILE] = tile
    cv2.imwrite(str(scene_dir / "looks.png"), atlas)
    meta_path = scene_dir / "meta.json"
    full = json.loads(meta_path.read_text())
    full["looks"] = {
        "file": "looks.png", "tile": TILE, "columns": COLUMNS,
        "players": {p["id"]: k for k, p in enumerate(players)},
        "teams": team_tiles,
        "segments": [{"name": name, "rect": list(rect), "t": list(t)} for name, rect, t, _ in SEGMENTS],
        "headShare": HEAD_SHARE, "footLift": FOOT_LIFT,
        "seen": {p["id"]: round(float(seen[k][used].mean()), 2) for k, p in enumerate(players)},
        "source": "Farben je Spieler aus dem Video (tools/veo_looks.py): Körperoberfläche mit der gerechneten Haltung ins "
                  "Kamerabild gelegt, über alle Bilder gemittelt; nie gesehene Stellen von der Gegenseite, bei Trikot/Hose/Stutzen "
                  "aus der Mannschaft und sonst aus der eigenen Zeile.",
    }
    meta_path.write_text(json.dumps(full, indent=2, ensure_ascii=False) + "\n")
    print(f"-> {scene_dir / 'looks.png'} ({atlas.shape[1]} × {atlas.shape[0]}), {time.time() - began:.0f} s")
    if check_path:
        np.savez_compressed(f"{check_path}.npz", weight=weight, colour=colour, ids=[p["id"] for p in players])
        big = cv2.resize(atlas, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        for k, p in enumerate(players):
            cv2.putText(big, p["id"], ((k % COLUMNS) * TILE * 3 + 4, (k // COLUMNS) * TILE * 3 + 370), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.imwrite(str(check_path), big)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("video", "detektionen", "kamera", "hintergrund", "szenenordner"):
        ap.add_argument(name)
    ap.add_argument("pruefbild", nargs="?", help="write check image (jpg) and raw data (.npz)")
    ap.add_argument("--guete", type=float, default=0.0, metavar="P",
                    help="quality weight: per spot the nearest, most frontal frames count (quality / best quality of the spot) to the power P; 0 = simple mean (default). "
                         "Larger = sharper but grainier (measured: 6 brings edges and grain, 2 to 3 are milder)")
    ap.add_argument("--maske", action="store_true",
                    help="count only pixels that lie in the person mask of the player (models/yolo11x-seg.pt, computed once per frame and player): "
                         "in a duel many spots lie on the opponent and stain the texture (red patches on the green player)")
    ap.add_argument("--ansichten", type=int, default=0, metavar="N",
                    help="texture from contiguous frames per view instead of the mean of all frames: N angle ranges per body part (4 recommended), "
                         "each from the frame with the best quality (near, frontal). Sharper: digits and lettering become legible. 0 = mean (default)")
    ap.add_argument("--ausrichtung", type=int, default=0, metavar="N",
                    help="N passes in which each body part is shifted per frame onto the mean so far (each pass takes about one more run over the frames); 0 = keypoints only (default)")
    ap.add_argument("--drehung", type=int, default=0, metavar="N",
                    help="N rounds in which, per frame, the rotation of the torso about its axis (up to ±40°) at which it best matches the mean is searched; "
                         "the pose from the keypoints is off there by 15 to 30°. 0 = pose unchanged (default)")
    ap.add_argument("--netz", metavar="PKL", help="surface of the viewer mesh (tools/avatar_bake.py) instead of the simplified cylinders: the video frames are placed on the same "
                    "points at which the viewer reads the texture")
    ap.add_argument("--tiefe", type=int, default=VIEW_DEPTH, metavar="N",
                    help="with --ansichten: this many frames per body part and view fill gaps of the best frame (1 = only the best frame, gaps from the mean)")
    a = ap.parse_args()
    main(a.video, a.detektionen, a.kamera, a.hintergrund, a.szenenordner, a.pruefbild, quality_power=a.guete, align_rounds=a.ausrichtung, masks=a.maske, views=a.ansichten, turn=a.drehung, mesh_path=a.netz, view_depth=a.tiefe)
