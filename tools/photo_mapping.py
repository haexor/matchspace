"""Photo analysis and the mapping of the avatar onto a photo (used by tools/looks_from_photo.py).

A photo from the image AI (tools/photo_ai.py) shows the player straight from behind, from the front or from the side. `person_mask` and
`keypoints` find the person and the pose points (models/yolo11x-seg.pt, models/yolo11x-pose.pt), `fit` and `fit_side` turn them into a
mapping of the avatar in the rest pose (tools/avatar_mesh.py) onto the photo, `project` and `project_arm` apply it to points of the
avatar. `grass_mask`, `inner_mask`, `snap_inside` and `skin_like` tell where in the photo the person really is, `back_patch` cuts the
back out of the back photo as its own image. The mapping is a dict `fm` (levels `y`, `v`, `u`, `sx` or `z`, plus cached masks).
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import looks_texture  # noqa: E402
import person_masks  # noqa: E402

POSE_MODEL = Path(__file__).resolve().parent.parent / "models" / "yolo11x-pose.pt"
SIGN = {"back": -1.0, "front": 1.0}     # u = u_c + SIGN · x · sx: player-left (avatar +x) lies on the left in the image from behind, on the right from the front
ARMS = {"upperarm_l": ("upperarm_l", "lowerarm_l", 5, 7), "lowerarm_l": ("lowerarm_l", "hand_l", 7, 9),
        "upperarm_r": ("upperarm_r", "lowerarm_r", 6, 8), "lowerarm_r": ("lowerarm_r", "hand_r", 8, 10)}   # segment: (joint start, joint end on the avatar, pose point start, end)
BG_DELTA = 7.0            # Lab distance to a background pixel of the same row below which a pixel in the mask counts as background
GRASS_DELTA = 22.0         # Lab distance to the grass below which a pixel counts as grass
FACE = {"back": np.array([0.0, 0.0, -1.0]), "front": np.array([0.0, 0.0, 1.0]),
        "left": np.array([1.0, 0.0, 0.0]), "right": np.array([-1.0, 0.0, 0.0])}   # direction from the player to the camera (avatar: +z front, +x left)
SIDES = ("left", "right")
ARM_BAND = 0.17            # this wide (m, with margin) the hanging arm including the sleeve edge lies in the photo (the photo sees no torso there)
EAR_Y, EAR_Z = 1.686, -0.016      # m: centre of the mesh ears in the rest pose (ear mesh y 1.658 to 1.715, z -0.031 to -0.001)
EYE_ABOVE_HEAD = 0.099      # m: eye height of the avatar above the head joint (eye mesh 1.684 to 1.714 m with head joint at 1.600 m)
BACK_HALF, BACK_CELL = 0.15, 256      # back patch: half side length (m) and cell size (pixels; dimensions like plate in web/app/lib/scene/avatar.js)


class UnusablePhoto(RuntimeError):
    """A photo in which no person or no sure pose was found: its player keeps the texture from the video."""



def person_mask(photo_path):
    """Mask of the person in the photo (models/yolo11x-seg.pt), bool (H, W). The photo shows one person, whom the model sometimes splits into parts (torso, legs): union."""
    result = person_masks.segmenter().predict(photo_path, imgsz=640, classes=[0], conf=0.3, retina_masks=True, verbose=False)[0]
    if result.masks is None:
        raise UnusablePhoto(f"{photo_path}: no person found")
    masks = result.masks.data.cpu().numpy() > 0.5
    return masks.any(axis=0)


def keypoints(photo_path):
    from ultralytics import YOLO
    r = YOLO(str(POSE_MODEL)).predict(photo_path, verbose=False, conf=0.2)[0]
    if r.keypoints is None or r.keypoints.conf is None or len(r.keypoints.conf) == 0:
        raise UnusablePhoto(f"{photo_path}: no keypoints found")
    best = int(np.argmax([float(c.mean()) for c in r.keypoints.conf]))
    return r.keypoints.xy[best].cpu().numpy(), r.keypoints.conf[best].cpu().numpy()


def arm_band(kp, conf, scale, shape):
    """Mask of the hanging arms in the photo (lines shoulder–elbow–wrist, ARM_BAND metres wide): the photo sees no torso there."""
    band = np.zeros(shape, np.uint8)
    for a, b in ((5, 7), (7, 9), (6, 8), (8, 10)):
        if min(conf[a], conf[b]) >= 0.3:
            cv2.line(band, tuple(int(c) for c in kp[a]), tuple(int(c) for c in kp[b]), 1, max(3, int(ARM_BAND * scale)))
    # Shoulders: the sleeve joint belongs to the arm too (otherwise dark notches remain at the shoulder)
    for a in (5, 6):
        if conf[a] >= 0.3:
            cv2.circle(band, tuple(int(c) for c in kp[a]), max(3, int(0.35 * ARM_BAND * scale)), 1, -1)
    return band > 0


def eye_line(kp, conf, min_conf):
    """Height v of the eyes in the photo (mean of the confidently found eye points) and their image column u; None if no eye was found confidently."""
    use = [i for i in (1, 2) if conf[i] >= min_conf]
    if not use:
        return None
    return float(np.mean([kp[i][1] for i in use])), float(np.mean([kp[i][0] for i in use]))


def ear_point(kp, conf, min_conf):
    """Image point (v, u) of the ears in the side photo (mean of the confidently found ear points); None if none was found confidently."""
    use = [i for i in (3, 4) if conf[i] >= min_conf]
    if not use:
        return None
    return float(np.mean([kp[i][1] for i in use])), float(np.mean([kp[i][0] for i in use]))


def fit_side(mesh, photo_path, view):
    """Side view: like fit(), only the image width carries the depth (z of the avatar): u = u_level + direction · (z − z_level) · scale. The viewing direction of the figure (nose versus hip)
    determines which side the photo really shows (from the left the figure looks towards image left); if it shows the other, it counts as that one."""
    kp, conf = keypoints(photo_path)
    mask = person_mask(photo_path)
    J = mesh.joints()
    levels = []
    for joint, l, r in (("foot", 15, 16), ("calf", 13, 14), ("thigh", 11, 12), ("upperarm", 5, 6)):
        use = [i for i in (l, r) if conf[i] >= 0.3]
        if not use:
            raise UnusablePhoto(f"{photo_path}: joint {joint} not found confidently")
        levels.append({"y": J[joint + "_l"][1], "z": J[joint + "_l"][2], "v": float(np.mean([kp[i][1] for i in use])), "u": float(np.mean([kp[i][0] for i in use]))})
    ys, xs = np.nonzero(mask)
    v_top = float(ys.min())
    head = mesh.look[:, 3] == 1
    world = (np.concatenate([mesh.rest, np.ones((len(mesh.rest), 1))], axis=1) @ mesh.bind.T)[:, :3]
    sh, hip = levels[3], levels[2]
    scale = (hip["v"] - sh["v"]) / (sh["y"] - hip["y"])
    hip_u = np.mean([kp[i][0] for i in (11, 12) if conf[i] >= 0.3] or [hip["u"]])
    expected = -1.0 if view == "left" else 1.0
    direction = expected
    if conf[0] >= 0.3 and abs(kp[0][0] - hip_u) > 0.01 * mask.shape[1]:
        direction = 1.0 if kp[0][0] > hip_u else -1.0
    actual = "left" if direction < 0 else "right"
    top_rows = ys < v_top + 0.08 * (ys.max() - v_top)
    top = {"y": float(world[head, 1].max()), "z": J["Head"][2], "v": v_top, "u": float(np.median(xs[top_rows]))}
    levels.append(top)
    # Eye height: The photo shows the hair with its volume, the crown of the mask lies above the skull of the avatar. With only the crown as the upper level, the eyes, brows
    # and ears of the photo slip too low (second pair of eyes and second ears next to those of the mesh). The eyes of the photo are therefore placed at the eye height of the mesh.
    eyes = eye_line(kp, conf, 0.3)
    # Laterally the ear counts: In the photo it sits about 2.4 cm below the eye line, on the mesh only 1.3 cm. With the eye height alone the photo ear lies a good 1 cm below the mesh ear (two ears
    # on top of each other). The ear of the photo is therefore placed at the ear centre of the mesh (EAR_Y, EAR_Z); only without a confident ear does the eye height apply.
    ear = ear_point(kp, conf, 0.4)
    if ear is not None and top["v"] < ear[0] < sh["v"] and abs(ear[1] - top["u"]) < 0.08 * mask.shape[1]:
        levels.append({"y": EAR_Y, "z": EAR_Z, "v": ear[0], "u": ear[1]})
    elif eyes is not None and top["v"] < eyes[0] < sh["v"]:
        levels.append({"y": J["Head"][1] + EYE_ABOVE_HEAD, "z": J["Head"][2], "v": eyes[0], "u": top["u"]})
    levels.sort(key=lambda q: q["y"])
    return {"kp": kp, "conf": conf, "mask": mask, "side": True, "dir": direction, "scale": scale, "view": actual, "label": view, "arm_mask": arm_band(kp, conf, scale, mask.shape),
            "y": np.array([q["y"] for q in levels]), "v": np.array([q["v"] for q in levels]), "u": np.array([q["u"] for q in levels]), "z": np.array([q["z"] for q in levels])}


def fit(mesh, photo_path, view):
    """Mapping avatar (x, y in m) -> photo (u, v in pixels) as levels: per level height v, centre u_c and width scale sx (pixels per metre)."""
    if view in SIDES:
        return fit_side(mesh, photo_path, view)
    kp, conf = keypoints(photo_path)
    mask = person_mask(photo_path)
    J = mesh.joints()
    pairs = [("ankle", "foot", 15, 16), ("knee", "calf", 13, 14), ("hip", "thigh", 11, 12), ("shoulder", "upperarm", 5, 6)]
    levels = []
    for name, joint, l, r in pairs:
        if min(conf[l], conf[r]) < 0.5:
            raise UnusablePhoto(f"{photo_path}: joint {name} not found confidently")
        ya, xa = J[joint + "_l"][1], abs(J[joint + "_l"][0])
        left, right = kp[l], kp[r]
        # Player-left is the avatar +x; in the photo on the left from behind, on the right from the front
        half = abs(left[0] - right[0]) / 2
        levels.append({"y": ya, "v": (left[1] + right[1]) / 2, "u": (left[0] + right[0]) / 2, "sx": half / xa})
    ys, xs = np.nonzero(mask)
    v_top = float(ys.min())
    head = mesh.look[:, 3] == 1
    world = (np.concatenate([mesh.rest, np.ones((len(mesh.rest), 1))], axis=1) @ mesh.bind.T)[:, :3]
    y_top = float(world[head, 1].max())
    sh, hip = levels[3], levels[2]
    scale_y = (hip["v"] - sh["v"]) / (sh["y"] - hip["y"])        # pixels per metre vertically (shoulder to hip)
    top_rows = ys < v_top + 0.08 * (ys.max() - v_top)
    levels.append({"y": y_top, "v": v_top, "u": float(np.median(xs[top_rows])), "sx": scale_y})
    eyes = eye_line(kp, conf, 0.5)      # front only: from behind the eye points are guessed; one confident eye suffices
    if eyes is not None and v_top < eyes[0] < sh["v"]:
        levels.append({"y": J["Head"][1] + EYE_ABOVE_HEAD, "v": eyes[0], "u": eyes[1], "sx": scale_y})      # see fit_side: eyes of the photo onto the eye height of the mesh
    levels.sort(key=lambda q: q["y"])
    return {"kp": kp, "conf": conf, "levels": levels, "mask": mask, "arm_mask": arm_band(kp, conf, scale_y, mask.shape), "y": np.array([q["y"] for q in levels]), "v": np.array([q["v"] for q in levels]),
            "u": np.array([q["u"] for q in levels]), "sx": np.array([q["sx"] for q in levels]), "view": view}


def project(fm, P):
    """Photo coordinates (u, v) of the avatar points P (N, 3) in the rest pose."""
    y = P[:, 1]
    # above the shoulder up to the crown and below the ankle: hold the edge levels, continue linearly vertically
    v = np.interp(y, fm["y"], fm["v"])
    lo = y < fm["y"][0]
    if lo.any():
        v[lo] = fm["v"][0] + (y[lo] - fm["y"][0]) * (fm["v"][1] - fm["v"][0]) / (fm["y"][1] - fm["y"][0])
    u_c = np.interp(y, fm["y"], fm["u"])
    if fm.get("side"):
        return u_c + fm["dir"] * (P[:, 2] - np.interp(y, fm["y"], fm["z"])) * fm["scale"], v
    sx = np.interp(y, fm["y"], fm["sx"])
    return u_c + SIGN[fm["view"]] * P[:, 0] * sx, v


def project_arm(fm, name, P, J):
    """Photo coordinates for arm texels: The avatar stands in a T pose, in the photo the arm hangs down. Each arm bone (shoulder–elbow, elbow–wrist) is rotated in the image plane (rotation about the depth axis, the front stays in front)
    from the T position to the direction of the pose points and scaled to their length. None if the points in the photo are uncertain."""
    j0, j1, k0, k1 = ARMS[name]
    if min(fm["conf"][k0], fm["conf"][k1]) < 0.5:
        return None
    sign = SIGN[fm["view"]]
    a0, a1 = J[j0], J[j1]
    d0 = np.array([a1[0] - a0[0], a1[1] - a0[1]])
    p0, p1 = fm["kp"][k0], fm["kp"][k1]
    b = np.array([sign * (p1[0] - p0[0]), -(p1[1] - p0[1])])         # bone direction in the avatar frame (x left, y up)
    k = np.linalg.norm(b) / np.linalg.norm(d0)
    ang = np.arctan2(b[1], b[0]) - np.arctan2(d0[1], d0[0])
    c, s_ = np.cos(ang), np.sin(ang)
    # Map only the bone axis (foot point of each texel on the axis): in the photo an arm is a tube whose colour changes along the axis (skin, sleeve).
    # Laterally offset texels would hit the torso or the grass with small errors of the pose points and give spikes.
    d3 = np.asarray(a1, float) - np.asarray(a0, float)
    along = np.clip((P - np.asarray(a0, float)) @ d3 / (d3 @ d3), -0.15, 1.15)
    P = np.asarray(a0, float) + along[:, None] * d3
    r = P[:, :2] - a0[:2]
    rot = np.stack([c * r[:, 0] - s_ * r[:, 1], s_ * r[:, 0] + c * r[:, 1]], axis=1) * k
    return p0[0] + sign * rot[:, 0], p0[1] - rot[:, 1]


def grass_mask(image, mask):
    """Pixels that look like the grass in the photo (colour distance to the grass median outside the person in Lab): the person mask fills gaps between arm and body."""
    lab = cv2.cvtColor(image.astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    far = ~(cv2.dilate(mask.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0)
    far[:int(0.7 * far.shape[0])] = False          # grass lies at the bottom; above are sky and trees (otherwise a mean of everything that hits no grass)
    ref = np.median(lab[far], axis=0)
    bg = np.linalg.norm(lab - ref, axis=2) < GRASS_DELTA
    # Above the grass: sky, trees, fence. Row by row the background to the right and left of the person (band 25–150 px), pixels of the mask with almost the same colour are background
    # (gaps between arm and torso; otherwise the torso reads the white sky there).
    m8 = mask.astype(np.uint8)
    band = (cv2.dilate(m8, np.ones((151, 151), np.uint8)) > 0) & ~(cv2.dilate(m8, np.ones((25, 25), np.uint8)) > 0)
    rng = np.random.default_rng(0)
    h = mask.shape[0]
    for r in np.nonzero(mask.any(axis=1))[0]:
        cols = np.nonzero(mask[r])[0]
        lo, hi = max(0, r - 8), min(h, r + 9)
        sy, sx = np.nonzero(band[lo:hi])
        if len(sx) < 20:
            continue
        pick = rng.choice(len(sx), min(len(sx), 300), replace=False)
        samples = lab[lo + sy[pick], sx[pick]]
        d = np.linalg.norm(lab[r, cols][:, None, :] - samples[None], axis=2).min(axis=1)
        bg[r, cols] |= d < BG_DELTA
    return bg


def background(fm, image):
    """Compute grass_mask only once per photo."""
    if "bg" not in fm:
        fm["bg"] = grass_mask(image, fm["mask"])
    return fm["bg"]


def inner_mask(fm, image, erode_size=5, dilate_size=5):
    """Pixels well inside the person mask of the photo (eroded by `erode_size`) and not near the background (the grass mask, widened by `dilate_size`): bool (H, W)."""
    return (cv2.erode(fm["mask"].astype(np.uint8), np.ones((erode_size, erode_size), np.uint8)) > 0) & ~cv2.dilate(background(fm, image).astype(np.uint8), np.ones((dilate_size, dilate_size), np.uint8)).astype(bool)


def snap_inside(inner):
    """For each pixel the nearest point in the mask `inner` (bool): (rows, columns, distance). For the arm edges: texels at the side line read the sleeve interior instead of grass."""
    src = (~inner).astype(np.uint8)
    dist, labels = cv2.distanceTransformWithLabels(src, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(inner)
    order = np.zeros(labels.max() + 1, int)
    # Labelling of the zero pixels: each zero pixel carries its own number (counted row by row, from 1)
    order[labels[ys, xs]] = np.arange(len(ys))
    idx = order[labels]
    return ys[idx], xs[idx], dist


def skin_reference(fits, images):
    """Skin colour (Lab) of the player from the cheeks and nose of a photo with a face (front, otherwise a side); None if none shows a face.
    It serves only to find the neck in the photo (pixels with skin hue): no colour value is taken over."""
    for view in ("front", "left", "right"):
        fm = fits.get(view)
        if fm is None or min(fm["conf"][0], fm["conf"][1], fm["conf"][2]) < 0.5:
            continue
        kp = fm["kp"]
        eye = max(float(np.linalg.norm(kp[1] - kp[2])), 8.0)
        x, y = kp[0]
        r = int(0.5 * eye)
        img = images[view].astype(np.uint8)
        box = img[max(0, int(y) - r):int(y) + r + 1, max(0, int(x) - r):int(x) + r + 1]
        if box.size:
            return np.median(cv2.cvtColor(box, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32), axis=0)
    return None


def skin_like(image, inner, ref):
    """Pixels of `inner` with skin hue (chroma a, b in Lab close to the skin colour `ref`, brightness not too far off): shirt, hair and collar drop out."""
    lab = cv2.cvtColor(image.astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
    chroma = np.linalg.norm(lab[..., 1:] - ref[1:], axis=2)
    return inner & (chroma < 14.0) & (np.abs(lab[..., 0] - ref[0]) < 70.0)


def back_patch(fm, image, yc, half=BACK_HALF, size=BACK_CELL):
    """Back patch of the back photo as its own image: square of side length 2·half (m) around height yc, with the same mapping as the tile, only at the full resolution of the photo instead of
    256 texels around the whole body (the shirt number is blurry in the tile). The axes belong to the viewer (plateUv in web/app/lib/scene/avatar.js): u grows against x, the top row is at the top."""
    cols, rows = np.meshgrid(np.arange(size), np.arange(size))
    x = (0.5 - (cols.ravel() + 0.5) / size) * 2.0 * half
    y = yc + (0.5 - (rows.ravel() + 0.5) / size) * 2.0 * half
    P = np.stack([x, y, np.zeros_like(x)], axis=1)
    u, v = project(fm, P)
    return np.clip(looks_texture.sample(image, np.c_[u, v] + 0.5), 0, 255).astype(np.uint8).reshape(size, size, 3)
