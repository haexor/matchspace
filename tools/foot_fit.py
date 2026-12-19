"""Feet from the image: insert foot points (toe, heel) from tools/veo_feet.py into the pose (helper module).

So far heel and toe pointed along the running direction and often pointed across the real boot. RTMPose (Halpe26) reads both in the image. From this the
foot position in space is derived here: the foot has fixed lengths (ankle to heel, heel to toe). An image point only fixes the viewing ray; the depth follows from
the length: the point sought lies where the ray intersects the sphere around the ankle (heel) or around the heel (toe). Of two intersection points
the one closer to the previous position is used. If the ray misses the sphere, the point is set at the nearest point of the sphere. The sole does not go below the
grass (centre of heel and toe at least one sphere radius high); for this the foot rotates about the ankle, the lengths stay. Where there is no reliable image point, the previous position stays; transitions are smoothed.

In addition: the 17 COCO points of RTMPose and ViTPose are merged (merge_keypoints): for the legs RTMPose counts more.
"""
import numpy as np

import frame_camera

CONF = 0.3                        # below this a point counts as not seen
LEG_JOINTS = (13, 14, 15, 16)     # knee and ankle: RTMPose is more accurate there
LEG_WEIGHT = 2.0                  # weight of RTMPose against ViTPose for the legs
RTM = {"lBigToe": 20, "rBigToe": 21, "lSmallToe": 22, "rSmallToe": 23, "lHeel": 24, "rHeel": 25}
SMOOTH = 2                        # frames per side when smoothing the foot vectors
SOLE = {"Heel": 0.04, "Toe": 0.035}   # m: height of the centre above the sole (sphere radius in the skeleton); below it the boot is stuck in the grass


def merge_keypoints(vit: np.ndarray, rtm: np.ndarray) -> np.ndarray:
    """Merges two estimates of the 17 COCO points (n, 17, 3: x, y, confidence). Both confident: averaged by confidence, for the legs
    RTMPose counts double; only one confident: that one; neither confident: ViTPose unchanged."""
    out = np.array(vit, float)
    r = np.asarray(rtm, float)[:, :17]
    cv, cr = out[..., 2], r[..., 2]
    wv = cv.copy()
    wr = cr * np.where(np.isin(np.arange(17), LEG_JOINTS), LEG_WEIGHT, 1.0)
    both = (cv >= CONF) & (cr >= CONF)
    only_r = (cr >= CONF) & ~(cv >= CONF)
    total = np.where(both, wv + wr, 1.0)
    out[..., :2] = np.where(both[..., None], (out[..., :2] * wv[..., None] + r[..., :2] * wr[..., None]) / total[..., None], out[..., :2])
    out[..., :2] = np.where(only_r[..., None], r[..., :2], out[..., :2])
    out[..., 2] = np.where(both, np.maximum(cv, cr), np.where(only_r, cr, cv))
    return out


def foot_points(kp26: np.ndarray) -> np.ndarray:
    """(n, 26, 3) -> (n, 4, 3): left toe, right toe, left heel, right heel (x, y, confidence). The toe is the middle of big and small
    toe where both are confident, otherwise the confident one; not seen: confidence 0."""
    kp26 = np.asarray(kp26, float)
    out = np.zeros((len(kp26), 4, 3))
    for k, side in enumerate("lr"):
        big, small = kp26[:, RTM[side + "BigToe"]], kp26[:, RTM[side + "SmallToe"]]
        heel = kp26[:, RTM[side + "Heel"]]
        ok_b, ok_s = big[:, 2] >= CONF, small[:, 2] >= CONF
        both = ok_b & ok_s
        toe = np.where(both[:, None], (big + small) / 2, np.where(ok_b[:, None], big, small))
        toe[:, 2] = np.where(both, np.minimum(big[:, 2], small[:, 2]), np.where(ok_b, big[:, 2], np.where(ok_s, small[:, 2], 0.0)))
        out[:, k], out[:, 2 + k] = toe, heel
    return out


def sphere_point(origin, direction, centre, radius, prior):
    """Point on the sphere (centre, radius) that lies on the ray origin + t * direction; of two intersection points the one closer to prior.
    If the ray misses the sphere, the point of the sphere that lies closest to the ray."""
    d = direction / np.linalg.norm(direction)
    oc = origin - centre
    b = float(oc @ d)
    disc = b * b - (float(oc @ oc) - radius * radius)
    if disc < 0:
        closest = origin + (-b) * d
        v = closest - centre
        return centre + v / max(np.linalg.norm(v), 1e-9) * radius
    root = np.sqrt(disc)
    near, far = origin + (-b - root) * d, origin + (-b + root) * d
    return near if np.linalg.norm(near - prior) <= np.linalg.norm(far - prior) else far


def lift_to_sole(point, base, length, zmin):
    """Sets `point` (heel or toe) so that it lies at least zmin high, without changing the length of the bone to `base`: the bone rotates
    upwards about `base` (the direction in the horizontal stays). If the length does not reach zmin, only the height is limited."""
    if point[2] >= zmin:
        return point
    dz = zmin - base[2]
    flat = point[:2] - base[:2]
    norm = np.linalg.norm(flat)
    if abs(dz) >= length or norm < 1e-9:
        return np.array([point[0], point[1], zmin])
    return np.array([*(base[:2] + flat / norm * np.sqrt(length * length - dz * dz)), zmin])


def smooth_vectors(v: np.ndarray, valid: np.ndarray, half: int = SMOOTH) -> np.ndarray:
    """Moving average over valid neighbours (n, 3); invalid frames stay NaN."""
    out = np.full_like(v, np.nan)
    for i in np.flatnonzero(valid):
        lo, hi = max(0, i - half), min(len(v), i + half + 1)
        sel = valid[lo:hi]
        out[i] = v[lo:hi][sel].mean(axis=0)
    return out


def apply(joints: np.ndarray, pos: np.ndarray, foot2d: np.ndarray, lens: np.ndarray, cam, names: list, rays,
          return_seen: bool = False, lens_names=("left", "right")) -> tuple:
    """Foot position from the image points. joints (n, 20, 3): joints relative to the position pos (n, 2), height absolute; foot2d (n, 4, 3) as foot_points
    (pixels of the lens lens (n,), NaN without detection); names: joint names; rays(cam, lens name, pixel) -> directions (veo_camera.rays); cam: the camera, or a function frame -> camera for a
    moving one (tools/frame_camera.py of).
    Returns: (new joints, number of frames per foot that were set from the image); with `return_seen`, also the per-frame, per-side
    mask of feet set from the image."""
    out = joints.copy()
    I = {n: i for i, n in enumerate(names)}
    changed = 0
    seen = np.zeros((len(pos), 2), bool)
    for k, side in enumerate("lr"):
        ankle, heel, toe = I[side + "Ankle"], I[side + "Heel"], I[side + "Toe"]
        shift = np.column_stack([pos, np.zeros(len(pos))])
        A = joints[:, ankle] + shift
        r_h = np.linalg.norm(joints[:, heel] - joints[:, ankle], axis=1)
        r_t = np.linalg.norm(joints[:, toe] - joints[:, heel], axis=1)
        new_heel, new_toe = np.full((len(pos), 3), np.nan), np.full((len(pos), 3), np.nan)
        for i in range(len(pos)):
            if np.isnan(lens[i]) or np.isnan(A[i]).any():
                continue
            name, view = lens_names[int(lens[i])], frame_camera.of(cam, i)
            eye = np.asarray(view["lenses"][name]["centre"], float)
            h2, t2 = foot2d[i, 2 + k], foot2d[i, k]
            if h2[2] >= CONF and not np.isnan(h2[:2]).any():
                d = rays(view, name, [h2[:2]])[0]
                new_heel[i] = sphere_point(eye, d, A[i], r_h[i], joints[i, heel] + shift[i])
            if t2[2] >= CONF and not np.isnan(t2[:2]).any():
                base = new_heel[i] if not np.isnan(new_heel[i]).any() else joints[i, heel] + shift[i]
                d = rays(view, name, [t2[:2]])[0]
                new_toe[i] = sphere_point(eye, d, base, r_t[i], joints[i, toe] + shift[i])
        # Smooth the foot vectors (ankle -> heel, heel -> toe), then insert them; nothing below the grass
        vh, vt = new_heel - A, new_toe - np.where(np.isnan(new_heel), joints[:, heel] + shift, new_heel)
        vh_s, vt_s = smooth_vectors(vh, ~np.isnan(vh).any(axis=1)), smooth_vectors(vt, ~np.isnan(vt).any(axis=1))
        for i in range(len(pos)):
            if not np.isnan(vh_s[i]).any():
                out[i, heel] = A[i] + vh_s[i] - shift[i]
                seen[i, k] = True
            if not np.isnan(vt_s[i]).any():
                out[i, toe] = out[i, heel] + vt_s[i]
                seen[i, k] = True
            if not (np.isnan(vh_s[i]).any() and np.isnan(vt_s[i]).any()):
                changed += 1
        for i in range(len(pos)):
            if np.isnan(out[i, [ankle, heel, toe]]).any():
                continue
            out[i, heel] = lift_to_sole(out[i, heel], out[i, ankle], r_h[i], SOLE["Heel"])
            out[i, toe] = lift_to_sole(out[i, toe], out[i, heel], r_t[i], SOLE["Toe"])
    return (out, changed, seen) if return_seen else (out, changed)
