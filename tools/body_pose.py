"""Pose from the body model (tools/veo_body.py) into our 20-joint skeleton and into world directions (helper module).

veo_body.py delivers 70 points (MHR70) per person and frame in the coordinates of the model's own camera: a pinhole camera over the
whole lens image (focal length `focal`, principal point in the image centre), x to the right, y downwards, z along its optical axis. Here:
 1. Selection and averaging of the points onto our 20 joints (to_skeleton),
 2. Rotation into the world: first from the model's camera into the axes the model sees the crop with (model_axes: its own viewing
    direction through the centre of the box, up to 25 degrees off the optical axis at the image edge), then from the crop into the world
    (camera_axes): the axes of the crop are the true viewing directions through the centre and the neighbouring pixels; so the rotation
    is also correct with the lens distortion at the image edge. Without the first step a player off the image centre leans by that
    angle (sideways and forwards) and faces the wrong way,
 3. Bone directions (pose_limits.directions_of) for the existing chain of smoothing, limits and ground. The bone lengths and the position
    on the pitch do not come from the model but from the measured body height and the path: the model only delivers how the body stands.
"""
import numpy as np

import frame_camera
from scene_util import segments, unit

# MHR70 indices (sam_3d_body/metadata/mhr70.py)
NOSE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_HIP, R_HIP = 0, 3, 4, 5, 6, 7, 8, 9, 10
L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = 11, 12, 13, 14
L_BIG_TOE, L_SMALL_TOE, L_HEEL, R_BIG_TOE, R_SMALL_TOE, R_HEEL = 15, 16, 17, 18, 19, 20
R_WRIST, L_WRIST, NECK = 41, 62, 69
PIXEL_STEP = 8.0     # pixels: distance of the neighbouring pixels from which the axes of the crop follow


def to_skeleton(kp: np.ndarray, names: list) -> np.ndarray:
    """(n, 70, 3) -> (n, 20, 3) in the order of names (synth_poses.NAMES). Pelvis = middle of the hips, head = middle of the ears,
    toe = middle of big and small toe."""
    kp = np.asarray(kp, float)
    pick = {
        "pelvis": (kp[:, L_HIP] + kp[:, R_HIP]) / 2, "neck": kp[:, NECK], "head": (kp[:, L_EAR] + kp[:, R_EAR]) / 2, "nose": kp[:, NOSE],
        "lShoulder": kp[:, L_SHOULDER], "rShoulder": kp[:, R_SHOULDER], "lElbow": kp[:, L_ELBOW], "rElbow": kp[:, R_ELBOW],
        "lWrist": kp[:, L_WRIST], "rWrist": kp[:, R_WRIST], "lHip": kp[:, L_HIP], "rHip": kp[:, R_HIP],
        "lKnee": kp[:, L_KNEE], "rKnee": kp[:, R_KNEE], "lAnkle": kp[:, L_ANKLE], "rAnkle": kp[:, R_ANKLE],
        "lHeel": kp[:, L_HEEL], "rHeel": kp[:, R_HEEL],
        "lToe": (kp[:, L_BIG_TOE] + kp[:, L_SMALL_TOE]) / 2, "rToe": (kp[:, R_BIG_TOE] + kp[:, R_SMALL_TOE]) / 2,
    }
    return np.stack([pick[n] for n in names], axis=1)


def camera_axes(centre_ray, right_ray, down_ray) -> np.ndarray:
    """Matrix (3, 3) whose columns are the axes x (right), y (down), z (view) of the crop in world coordinates. From the viewing directions through
    the centre of the crop and through one pixel to the right and one pixel below."""
    z = unit(np.asarray(centre_ray, float))
    x = unit(right_ray - (right_ray @ z) * z)
    y = down_ray - (down_ray @ z) * z
    y = unit(y - (y @ x) * x)
    return np.stack([x, y, z], axis=1)


def principal_point(kp3d, kp2d, cam_t, focal) -> np.ndarray:
    """Principal point (2,) of the model's camera of one reading: where its 3D points (shifted by cam_t) project with the focal length
    onto its 2D points (the model projects them exactly so; the image centre of the lens image)."""
    p = np.asarray(kp3d, float) + np.asarray(cam_t, float)
    return np.median(np.asarray(kp2d, float) - focal * p[:, :2] / p[:, 2:3], axis=0)


def model_axes(body: dict, r: int, centre) -> np.ndarray:
    """Axes (3, 3) of the crop around `centre` (pixels) in the model's camera of row r (columns x, y, z as camera_axes). Identity for
    readings without the model's camera (kp2d, cam_t, focal): those are taken as given in the axes of the crop."""
    if not all(k in body for k in ("kp2d", "cam_t", "focal")):
        return np.eye(3)
    f = float(body["focal"][r])
    pp = principal_point(body["kp3d"][r], body["kp2d"][r], body["cam_t"][r], f)
    ray = [np.array([*(np.asarray(p, float) - pp) / f, 1.0]) for p in (centre, centre + [PIXEL_STEP, 0], centre + [0, PIXEL_STEP])]
    return camera_axes(*ray)


def world_joints(body: dict, entity_id: str, total: int, cam, rays, names: list, lens_names=("left", "right")) -> np.ndarray:
    """Joints (total, 20, 3) relative to the pelvis in world axes (x, y pitch, z up); NaN where no person was read.
    body: content of veo_body.py with additionally ids (player per row by index); rays(cam, lens, pixel) -> directions (veo_camera.rays);
    cam: the camera, or a function frame -> camera for a moving one (tools/frame_camera.py of)."""
    out = np.full((total, len(names), 3), np.nan)
    ids = list(body["ids"])
    rows = np.flatnonzero(np.array([ids[p] for p in body["player"]]) == entity_id) if len(body["player"]) else []
    for r in rows:
        f = int(body["frame"][r])
        if not 0 <= f < total:
            continue
        lens = lens_names[int(body["lens"][r])]
        x0, y0, x1, y1 = body["box"][r]
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
        d = rays(frame_camera.of(cam, f), lens, [c, c + [PIXEL_STEP, 0], c + [0, PIXEL_STEP]])
        R = camera_axes(d[0], d[1], d[2]) @ model_axes(body, r, c).T
        joints = to_skeleton(body["kp3d"][r][None], names)[0]
        out[f] = (joints - joints[names.index("pelvis")]) @ R.T
    return out


MAX_SHIFT = 1.0      # m: the correction of the position may go at most this far (beyond that the model is more likely wrong than the path)
SMOOTH_FRAMES = 5.0  # frames: smoothing of the correction (Gaussian); the pixel noise jumps, the path error in a duel stays for seconds


HIP_HEIGHT = 0.85    # m: hip height at which the path is placed into the image (only for the assignment; a few centimetres do not matter there)
COLOUR_REJECT = 0.12   # chromaticity distance (shares of red and green): this much closer to the shirt of another team than to that of the path, and the reading does not belong to it
MIN_APART = 0.15     # share of the box height: the read hips of two people in the same frame must not be this close (the same person found twice)
ASSIGN_GATE = 0.35   # share of the box height: a read hip may be this far from the expected hip of a path


def assign_rows(body: dict, tracks: dict, project, gate=ASSIGN_GATE, hip_height=HIP_HEIGHT, colours=None, reference=None, colour_weight=1.0) -> tuple:
    """Assign each read person to exactly one path, each path to at most one person (a player exists only once).
    The model reads each box on its own; if the player sought stands almost entirely behind another, it finds the other. Here everything is decided together per frame and
    lens: cost = distance of the read hip to the expected hip of the path (path placed into the image at hip height) in
    box heights; the method (Hungarian) chooses the assignment with the smallest sum, pairs beyond gate are dropped. This way a swapped person is assigned to the
    right path, and one found twice stays with the path that fits better; the other path counts as occluded in this frame.
    If two read hips are closer than MIN_APART box heights, it is the same person: the one that fits its path better stays; the other path
    counts as occluded (even if both paths are close together and each on its own would fit the hip).
    With colours ((n, 2) chromaticity of the trunk per reading, tools/body_colour.py) and reference ({team: chromaticity of the shirt}, team = part of the identifier before the hyphen) the shirt colour counts too: the cost
    rises by colour_weight times the colour distance to the path. In a duel the model often reads the front person twice; by the hip alone it would
    sometimes fall to the wrong path, the colour assigns it to the right shirt.
    tracks: {identifier: (total, 2) ground point}; project(lens, (n, 3) world points, frame) -> (n, 2) pixels of the lens in that frame.
    Returns: (body with a new player per row (index in ids = identifiers of the paths) without the unassigned ones, number of reassigned rows, number of discarded rows)."""
    from scipy.optimize import linear_sum_assignment
    n = len(body["player"])
    if not n:
        return body, 0, 0
    origin = list(body["ids"])        # identifiers at reading time; players are named only after paths, the identifier may have changed since
    ids = list(tracks)
    index = {i: k for k, i in enumerate(ids)}
    hip = (body["kp2d"][:, L_HIP] + body["kp2d"][:, R_HIP]) / 2
    box = body["box"]
    height = np.maximum(box[:, 3] - box[:, 1], 1.0)
    keep, player, best = np.zeros(n, bool), body["player"].copy(), np.full(n, np.inf)
    key = body["frame"] * 2 + body["lens"]
    for k in np.unique(key):
        rows = np.flatnonzero(key == k)
        f, lens = int(body["frame"][rows[0]]), int(body["lens"][rows[0]])
        names = [i for i in ids if not np.isnan(tracks[i][f, 0])]
        if not names:
            continue
        expected = np.asarray(project(lens, np.array([[*tracks[i][f], hip_height] for i in names]), f), float)
        cost = np.linalg.norm(hip[rows][:, None, :] - expected[None, :, :], axis=2) / height[rows][:, None]
        for a, r in enumerate(rows):   # at equal distance the path whose box it was wins
            if origin[body["player"][r]] in names:
                cost[a, names.index(origin[body["player"][r]])] -= 0.02
        hip_cost = cost.copy()
        cdiff = np.zeros_like(cost)
        if colours is not None and reference:
            dist = {t: np.linalg.norm(colours[rows] - c, axis=1) for t, c in reference.items()}
            for b, name in enumerate(names):
                team = name.split("-")[0]
                others = [d for t, d in dist.items() if t != team]
                if team in dist and others:       # how much closer the reading is to the shirt of another team than to its own
                    cdiff[:, b] = np.nan_to_num(np.maximum(dist[team] - np.min(others, axis=0), 0.0), nan=0.0)
        cost = np.where(np.isnan(hip_cost), 1e6, hip_cost + colour_weight * cdiff)
        for a, b in zip(*linear_sum_assignment(np.minimum(cost, 1e3))):
            if hip_cost[a, b] <= gate and cdiff[a, b] <= COLOUR_REJECT:   # wrong shirt colour: not this path
                keep[rows[a]] = True
                player[rows[a]] = index[names[b]]
                best[rows[a]] = cost[a, b]
        for i in rows:   # same person twice: the one that fits worse is dropped
            for j in rows:
                if i < j and keep[i] and keep[j] and np.linalg.norm(hip[i] - hip[j]) < MIN_APART * min(height[i], height[j]):
                    keep[i if best[i] > best[j] else j] = False
    moved = sum(1 for r in np.flatnonzero(keep) if ids[player[r]] != origin[body["player"][r]])
    out = {key_: (v[keep] if isinstance(v, np.ndarray) and len(v) == n else v) for key_, v in body.items()}
    out["player"] = player[keep]
    out["ids"] = np.array(ids)
    return out, moved, int(n - keep.sum())


def fill_gaps(directions: np.ndarray, present: np.ndarray, max_gap: int) -> tuple:
    """Bone directions (T, 20, 3) with NaN in the frames without a read pose: gaps of up to max_gap frames between two read frames
    (an occluded player who does not vanish into thin air) are bridged between the neighbours (directions blended and normalised) as long as
    the player is there (present). Nothing is invented before or after. Returns: (directions, mask of the bridged frames)."""
    out = directions.copy()
    seen = ~np.isnan(directions[:, 1, 0])
    filled = np.zeros(len(directions), bool)
    idx = np.flatnonzero(seen)
    for a, b in zip(idx[:-1], idx[1:]):
        if b - a < 2 or b - a - 1 > max_gap:
            continue
        for t in range(a + 1, b):
            if not present[t]:
                continue
            w = (t - a) / (b - a)
            mix = (1 - w) * directions[a] + w * directions[b]
            norm = np.linalg.norm(mix, axis=-1, keepdims=True)
            out[t] = np.where(norm > 1e-6, mix / np.maximum(norm, 1e-12), directions[a])
            filled[t] = True
    return out, filled


GROUND_Z = 0.12      # m: foot points below this height stand on the grass; only they fix the depth (their height is known)
FOOT_POINTS = (("lAnkle", (L_ANKLE,)), ("rAnkle", (R_ANKLE,)), ("lHeel", (L_HEEL,)), ("rHeel", (R_HEEL,)),
               ("lToe", (L_BIG_TOE, L_SMALL_TOE)), ("rToe", (R_BIG_TOE, R_SMALL_TOE)))


def position_from_feet(body: dict, entity_id: str, total: int, cam, rays, joints: np.ndarray, names: list, lens_names=("left", "right")) -> np.ndarray:
    """Ground point of the player (total, 2) from their feet in the image: for each foot point (ankle, heel, toe) that stands on the grass according to the pose
    (height below GROUND_Z), the viewing ray through the model's image point hits the plane at this height; minus the offset of the point to the ground point
    (joints (total, 20, 3): joints relative to the ground point, height absolute) this gives the ground point, averaged over the foot points. The height of a foot on the
    ground is known to a centimetre; for the pelvis (height only known to within centimetres) the same calculation would shift the depth by decimetres,
    because the camera looks flat onto the pitch. NaN where no person was read or no foot was on the ground."""
    out = np.full((total, 2), np.nan)
    ids = list(body["ids"])
    rows = np.flatnonzero(np.array([ids[p] for p in body["player"]]) == entity_id) if len(body["player"]) else []
    index = {n: i for i, n in enumerate(names)}
    for r in rows:
        f = int(body["frame"][r])
        if not 0 <= f < total or np.isnan(joints[f, 0, 0]):
            continue
        name, view = lens_names[int(body["lens"][r])], frame_camera.of(cam, f)
        eye = np.asarray(view["lenses"][name]["centre"], float)
        votes = []
        for joint, picks in FOOT_POINTS:
            rel = joints[f, index[joint]]
            if rel[2] > GROUND_Z:
                continue
            d = rays(view, name, [body["kp2d"][r][list(picks)].mean(axis=0)])[0]
            if d[2] >= -1e-6:
                continue
            t = (rel[2] - eye[2]) / d[2]
            votes.append(eye[:2] + t * d[:2] - rel[:2])
        if votes:
            out[f] = np.mean(votes, axis=0)
    return out


PATH_JERK = 1000.0   # m/s^3: how quickly a sideways push may change (motion model of the quick part, tools/motion_smoothing.py)
PATH_SIGMA = 0.07    # m: noise of the ground point from the model's feet at full quality (about 5 cm RMS above 6 Hz in the close scene)
PATH_COVER = 0.3     # share of the box covered by another player from which the read feet do not move the path quickly (in a duel the feet
                     # of both mix, and two quick shifts against each other end in the minimum distance of tools/body_contact.py)


def quick_sideways(pos: np.ndarray, seen: np.ndarray, quality: np.ndarray, left: np.ndarray, fps: float, sigma=SMOOTH_FRAMES) -> np.ndarray:
    """The quick part of the sideways difference between the read ground points `seen` and the path `pos` (both (T, 2)): a weight shift or
    sidestep in a feint. Across the heading (`left`, (T, 2) unit vectors) the difference is smoothed by the quality of each reading
    (tools/motion_smoothing.py), minus its slow part (that one refine_position already takes); along the heading nothing is added (the
    run stays calm). Returns the shift (T, 2); zero where nothing was read."""
    import motion_smoothing
    from scipy.ndimage import gaussian_filter1d
    out = np.zeros_like(pos)
    across = ((seen - pos) * left).sum(axis=1)
    q = np.where(np.isnan(across), 0.0, np.nan_to_num(quality))
    for a, b in segments(~np.isnan(pos[:, 0]), 3):
        if (q[a:b] > 0).sum() < 3:
            continue
        smooth = motion_smoothing.rts_smooth(np.where(q[a:b] > 0, across[a:b], np.nan), q[a:b], fps, PATH_JERK, PATH_SIGMA)
        ok = ~np.isnan(smooth)
        filled = np.where(ok, smooth, 0.0)
        quick = np.where(ok, filled - gaussian_filter1d(filled, sigma, mode="nearest"), 0.0)
        out[a:b] = quick[:, None] * left[a:b]
    return out


def refine_position(pos: np.ndarray, seen: np.ndarray, use: np.ndarray, max_shift=MAX_SHIFT, sigma=SMOOTH_FRAMES) -> np.ndarray:
    """Correct the path pos (total, 2) by the smoothed difference to the pelvis points seen in the image, seen, in the frames use.
    Only the slow part of the difference is used (pixel noise in depth would otherwise be jitter); it is limited to max_shift.
    Gaps in the difference are bridged from the neighbours."""
    from scipy.ndimage import gaussian_filter1d
    diff = seen - pos
    ok = use & ~np.isnan(diff[:, 0]) & ~np.isnan(pos[:, 0])
    out = pos.copy()
    if ok.sum() < 3:
        return out
    idx = np.arange(len(pos))
    filled = np.column_stack([np.interp(idx, idx[ok], diff[ok, k]) for k in range(2)])
    smooth = gaussian_filter1d(filled, sigma, axis=0, mode="nearest")
    norm = np.linalg.norm(smooth, axis=1, keepdims=True)
    smooth = smooth * np.minimum(1.0, max_shift / np.maximum(norm, 1e-9))
    span = np.zeros(len(pos), bool)
    span[idx[ok].min(): idx[ok].max() + 1] = True        # only between the first and last frame seen, do not invent anything before or after
    use_frames = use & span & ~np.isnan(pos[:, 0])
    out[use_frames] += smooth[use_frames]
    return out
