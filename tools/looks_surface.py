"""Tile layout and body surface geometry of the video texture (used by tools/veo_looks.py, tools/looks_texture.py, tools/looks_observe.py).

Every point of the body surface has a fixed place in a tile (128 × 128 texels) per player. `SEGMENTS` lists the body parts (torso,
head, upper and lower arms, thighs and calves, feet) with their tile region, the range of the position along the axis (t) and
the cross-section; `grid` gives the texel centres of each part, `surface` places them into the world for given joints,
`anchor_weights` says how much each keypoint moves a texel, `tile_geometry` tells for each texel its part and angle.
"""
from typing import NamedTuple, Optional

import numpy as np


class Segment(NamedTuple):
    """One body part of the tile: name, tile region (x, y, width = angle, height = axis), range of t, cross-section (t, half width, half depth) in m at 1.70 m."""
    name: str
    rect: tuple
    t: tuple
    profile: Optional[tuple] = None


TILE, COLUMNS = 128, 8
REF_HEIGHT = 1.70
HEAD_SHARE = 0.176       # shoulder height to crown as a fraction of body height
SEGMENTS = [
    Segment("torso", (0, 0, 64, 64), (-0.45, 1.25),
     ((-0.45, 0.13, 0.09), (-0.2, 0.16, 0.10), (0.0, 0.165, 0.10), (0.3, 0.14, 0.095), (0.6, 0.14, 0.10), (0.9, 0.16, 0.105),
      (1.05, 0.17, 0.09), (1.2, 0.09, 0.06), (1.25, 0.06, 0.05))),
    Segment("head", (64, 64, 64, 64), (0.0, 1.0),
     ((0.0, 0.055, 0.055), (0.25, 0.055, 0.055), (0.4, 0.075, 0.08), (0.55, 0.085, 0.095), (0.7, 0.085, 0.1), (0.85, 0.075, 0.09),
      (0.95, 0.05, 0.06), (1.0, 0.02, 0.02))),
    Segment("upperarm_l", (96, 0, 16, 32), (-0.1, 1.0), ((-0.1, 0.05, 0.05), (1.0, 0.04, 0.04))),
    Segment("upperarm_r", (112, 0, 16, 32), (-0.1, 1.0), ((-0.1, 0.05, 0.05), (1.0, 0.04, 0.04))),
    Segment("thigh_l", (64, 32, 16, 32), (-0.15, 1.0), ((-0.15, 0.085, 0.085), (0.0, 0.08, 0.08), (1.0, 0.055, 0.055))),
    Segment("thigh_r", (80, 32, 16, 32), (-0.15, 1.0), ((-0.15, 0.085, 0.085), (0.0, 0.08, 0.08), (1.0, 0.055, 0.055))),
    Segment("calf_l", (96, 32, 16, 32), (0.0, 1.05), ((0.0, 0.05, 0.05), (0.3, 0.055, 0.055), (1.05, 0.035, 0.035))),
    Segment("calf_r", (112, 32, 16, 32), (0.0, 1.05), ((0.0, 0.05, 0.05), (0.3, 0.055, 0.055), (1.05, 0.035, 0.035))),
    Segment("lowerarm_l", (0, 64, 16, 32), (0.0, 1.45), ((0.0, 0.04, 0.04), (1.0, 0.03, 0.03), (1.45, 0.025, 0.02))),
    Segment("lowerarm_r", (16, 64, 16, 32), (0.0, 1.45), ((0.0, 0.04, 0.04), (1.0, 0.03, 0.03), (1.45, 0.025, 0.02))),
    Segment("foot_l", (32, 64, 16, 16), (-0.1, 1.1), ((-0.1, 0.04, 0.045), (1.1, 0.03, 0.04))),
    Segment("foot_r", (48, 64, 16, 16), (-0.1, 1.1), ((-0.1, 0.04, 0.045), (1.1, 0.03, 0.04))),
]
FOOT_LIFT = 0.035        # the foot axis lies this high above heel and toe (m)
COCO_JOINT = {0: "nose", 5: "lShoulder", 6: "rShoulder", 7: "lElbow", 8: "rElbow", 9: "lWrist", 10: "rWrist",
              11: "lHip", 12: "rHip", 13: "lKnee", 14: "rKnee", 15: "lAnkle", 16: "rAnkle"}


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def across(v, axis):
    """Component of v perpendicular to axis, length 1."""
    return unit(v - (v * axis).sum(-1, keepdims=True) * axis)


def grid():
    """Per body part the texel centres: angle, t, and their index in the tile."""
    out = []
    for seg in SEGMENTS:
        x, y, w, h = seg.rect
        t0, t1 = seg.t
        cols, rows = np.meshgrid(np.arange(w), np.arange(h))
        theta = (cols + 0.5) / w * 2 * np.pi - np.pi
        t = t0 + (rows + 0.5) / h * (t1 - t0)
        prof = np.array(seg.profile)
        rx, rz = np.interp(t, prof[:, 0], prof[:, 1]), np.interp(t, prof[:, 0], prof[:, 2])
        out.append({"name": seg.name, "theta": theta.ravel(), "t": t.ravel(), "rx": rx.ravel(), "rz": rz.ravel(),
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
        # th is the polar angle around the axis (not the ellipse parameter): that is how the viewer reads it (web/app/lib/scene/avatar-look.js, atan2 of the mesh points around the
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


def tile_geometry():
    """Per texel of the tile: index of the body part (-1 = unused) and angle fraction around its axis (0 to 1; 0.5 = front)."""
    part = np.full(TILE * TILE, -1)
    frac = np.zeros(TILE * TILE)
    for s, seg in enumerate(SEGMENTS):
        x, y, w, h = seg.rect
        rows, cols = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        at = ((y + rows) * TILE + x + cols).ravel()
        part[at], frac[at] = s, ((cols + 0.5) / w).ravel()
    return part, frac
