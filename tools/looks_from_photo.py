#!/usr/bin/env python3
"""Texture from sharp photos instead of the video frames: lay back, front and side views of a player (image AI, tools/photo_ai.py) onto the avatar.

Each photo shows the player straight from behind or from the front, sharp and without perspective. The avatar mesh in the rest pose (tools/avatar_mesh.py)
is laid into the photo via keypoints in the photo (models/yolo11x-pose.pt: shoulders, hips, knees, ankles; plus the crown height of the person mask):
vertically piece by piece linear, the width per level from the distance of the left/right joints. Each texel of torso, head, thighs and calves reads
its colour at the place where it lies in the photo (only inside the person mask), unchanged: no averaging, no colour matching to the video, no
blending with the video texture. Each texel takes the photo that sees it most frontally; only in a narrow seam (SEAM) of two almost equally frontal photos is it
blended. Only texels that no photo sees (for example the chest if there is only a back photo) stay from the video texture.
Arms: The avatar stands in a T pose, the arms in the photo hang down; each arm bone is rotated and scaled in the image plane from the T position to the direction of the pose points (shoulder, elbow, wrist).

Usage:
    .venv/bin/python tools/looks_from_photo.py SZENENORDNER NETZ.pkl --ausgabe ORDNER (--spieler own-5 [--hinten FOTO.png] [--vorn FOTO.png] [--links FOTO.png] [--rechts FOTO.png] | --ki KI_ORDNER) [--debug PREFIX]
SZENENORDNER: scene with an already computed and cleaned texture (looks.png at 4× size, tools/looks_clean.py --aufdruck-behalten).
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import avatar_mesh  # noqa: E402
import veo_looks as vl  # noqa: E402

POSE_MODEL = Path(__file__).resolve().parent.parent / "models" / "yolo11x-pose.pt"
SIGN = {"hinten": -1.0, "vorn": 1.0}     # u = u_c + SIGN · x · sx: player-left (avatar +x) lies on the left in the image from behind, on the right from the front
ARMS = {"upperarm_l": ("upperarm_l", "lowerarm_l", 5, 7), "lowerarm_l": ("lowerarm_l", "hand_l", 7, 9),
        "upperarm_r": ("upperarm_r", "lowerarm_r", 6, 8), "lowerarm_r": ("lowerarm_r", "hand_r", 8, 10)}   # segment: (joint start, joint end on the avatar, pose point start, end)
BG_DELTA = 7.0            # Lab distance to a background pixel of the same row below which a pixel in the mask counts as background
GRASS_DELTA = 22.0         # Lab distance to the grass below which a pixel counts as grass
SEAM = 0.08                # seam between two photos: this much frontality (cos) of leeway in which they are blended
FACE = {"hinten": np.array([0.0, 0.0, -1.0]), "vorn": np.array([0.0, 0.0, 1.0]),
        "links": np.array([1.0, 0.0, 0.0]), "rechts": np.array([-1.0, 0.0, 0.0])}   # direction from the player to the camera (avatar: +z front, +x left)
SIDES = ("links", "rechts")
ARM_BAND = 0.17            # this wide (m, with margin) the hanging arm including the sleeve edge lies in the photo (the photo sees no torso there)
FRONTAL_BIAS = 0.25        # front/back photos depict more accurately than the side photos: they keep priority far towards the side (otherwise patches at the seam)
HEAD_SIDE_NZ = 0.2         # head: side photos only for the lateral strip (ears, temples); in the face they put eyes and nose offset next to it (two noses, four eyes)
TORSO_MIN_FACING = 0.3      # torso from the front/back photo only where the surface faces the photo (cos)
TORSO_FILL = "inpaint"       # torso gaps (covered by the arm): "inpaint" (smooth gradient from the edge) or "median"
INPAINT_FLAG = cv2.INPAINT_TELEA
FLECK_AREA = 150           # texels: smaller dark flecks in the ear region are filled
FLECK_LUMA = 60            # brightness (0 to 255) below which a texel counts as dark (hair, stroke at the ear)
EAR_ZONE = ((0.066, 1.55, 1.745), (0.052, 1.55, 1.715))      # m: ear region on the head as cut-outs (distance from the median plane from, height from to; rest pose); eyes and brows lie within 0.05 and above 1.715 m respectively
EAR_MESH_X, EAR_MESH_Y = 0.075, (1.64, 1.73)      # m: ear mesh (distance from the median plane from, height from to; rest pose)
FACE_Z, FACE_TOP, FACE_X = (0.0, 0.03), (1.75, 1.79), (0.082, 0.1)      # m: face surface on the head (front: z from, up to height, distance from the median plane up to); transitions soft
BACK_LIFT = 0.085          # m: centre of the back patch above the midpoint between shoulder and hip
BACK_HALF, BACK_CELL, BACK_COLUMNS = 0.15, 256, 8      # back patch: half side length (m), cell size (pixels) and cells per row in backs.png (dimensions like plate in web/avatar.js)
GARMENT_WAIST, GARMENT_SEAM, GARMENT_SEAM_MARGIN = 0.954, 0.12, 12.0      # shirt/shorts seam: height of the hip (m, rest pose: pelvis bone + 5 mm), width of the band around it (m), distance in Lab by which the other fabric colour must be closer
GARMENT_SKIN_CHROMA, GARMENT_DARK_L, GARMENT_DARK_REL, GARMENT_MAX_Y = 16.0, 45.0, 0.7, 1.49      # fabric: colour distance (a, b in Lab) to the skin below which a texel counts as skin; brightness (0 to 255) below which fabric counts as dark, and share of the fabric brightness below which a texel counts as an error; height (m) from which the neckline begins
GAP_SPREAD = 17            # texels: this far the skin colour extends beyond the edge of the mesh surface (head/neck, neck/torso)
NECKLINE, NECKLINE_EDGE = (0.018, 0.55, 0.3), 0.008      # neckline of the shirt as in the viewer (fields in web/avatar.js): height above the neck bone, rise per m sideways, rise per m backwards (up to 6 cm); soft edge in m
NECK_RADII, NECK_EDGE = (0.09, 0.09), (1.0, 1.25)      # m: neck tube: semi-axes (x, z) around the neck bone; skin up to the edge (fraction, soft from to)
NECK_LOW = (1.655, 1.685)      # m: below this the head (jaw, nape) is skin all round; up to 1.685 m soft transition to the hair
LIPS_Y, LIPS_RADIUS, LIP_TINT = 1.618, (0.024, 0.0075), (0.82, 0.74, 1.0)      # m: mouth (height, semi-axes x/y) and colour factor (BGR) of the lips relative to the skin
CHEEK_X, CHEEK_Y, CHEEK_Z = (0.035, 0.065), (1.62, 1.69), 0.03      # m: cheek in front of the ear (distance from the median plane, height, z from; front of the head only), skin colour for the mesh ear
EAR_Y, EAR_Z = 1.686, -0.016      # m: centre of the mesh ears in the rest pose (ear mesh y 1.658 to 1.715, z -0.031 to -0.001)
EYE_ABOVE_HEAD = 0.099      # m: eye height of the avatar above the head joint (eye mesh 1.684 to 1.714 m with head joint at 1.600 m)
HEAD_NECK_T = 0.1          # head axis: up to here it is the neck base
CROWN_T = 0.92             # head axis: from here it is the crown
NECK_T = 1.22              # torso axis: from here the torso is only neck (skin)
FILL_MIN_COVERAGE = 0.6    # from this share of the texels of a part coming from photos, the rest are filled from the neighbours (otherwise the video remains)
GARMENT_SEGMENTS = ("torso", "thigh_l", "thigh_r", "calf_l", "calf_r")
PARTS = ("torso", "head", "thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r") + tuple(ARMS)


class UnusablePhoto(RuntimeError):
    """A photo in which no person or no sure pose was found: its player keeps the texture from the video."""


def person_mask(photo_path):
    """Mask of the person in the photo (models/yolo11x-seg.pt), bool (H, W). The photo shows one person, whom the model sometimes splits into parts (torso, legs): union."""
    result = vl.segmenter().predict(photo_path, imgsz=640, classes=[0], conf=0.3, retina_masks=True, verbose=False)[0]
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


def remove_ear_flecks(tile, zone):
    """Fill small (connected area under FLECK_AREA texels) and thin (under about 5 texels wide) dark flecks in the ear region `zone` (bool like tile) from their surroundings. There lie strands of hair, ear rims and
    earring of the side photo, which stand as black spikes on the cheek in front of the ear; large dark areas (hair) remain."""
    dark = (cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY) < FLECK_LUMA).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    small = np.isin(labels, [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] < FLECK_AREA])
    wide = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))      # thin strokes attached to the hair belong to one large connected area: they drop out too
    thin = (dark > 0) & ~(cv2.dilate(wide, np.ones((5, 5), np.uint8)) > 0)
    fleck = (small | thin) & zone
    if not fleck.any():
        return tile
    fleck = cv2.dilate(fleck.astype(np.uint8), np.ones((3, 3), np.uint8))
    return cv2.inpaint(tile, fleck, 3, cv2.INPAINT_TELEA)


def paint_ear(tile, ear, cheek):
    """Texels of the mesh ear (`ear`, bool like tile) in the skin colour of the cheek (median of the texels `cheek` that the front photo sees). The ear from the photo is too small and covered by hair;
    it would stand as a dark, ribbed-striped shape (hair colour) on the mesh ear and show a second ear next to the ear of the mesh."""
    if not ear.any() or cheek.sum() < 8:
        return tile
    out = tile.copy()
    out[cv2.dilate(ear.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = np.median(tile[cheek], axis=0)
    return out


def spread_into_gaps(weight, ok, size=GAP_SPREAD):
    """Extend the weight (h, w) into the texels next to the mesh (`ok` False), up to `size` texels far: At the edge of the mesh surface (bilinear filter, triangle seams) the viewer reads texels next to it;
    otherwise they carry the colours of the fill (dark stripes, in the viewer a jagged line at the transition from head to neck)."""
    grown = cv2.dilate(weight.astype(np.float32), np.ones((size, size), np.uint8))
    return np.where(ok, weight, grown)


def back_patch(fm, image, yc, half=BACK_HALF, size=BACK_CELL):
    """Back patch of the back photo as its own image: square of side length 2·half (m) around height yc, with the same mapping as the tile, only at the full resolution of the photo instead of
    256 texels around the whole body (the shirt number is blurry in the tile). The axes belong to the viewer (plateUv in web/avatar.js): u grows against x, the top row is at the top."""
    cols, rows = np.meshgrid(np.arange(size), np.arange(size))
    x = (0.5 - (cols.ravel() + 0.5) / size) * 2.0 * half
    y = yc + (0.5 - (rows.ravel() + 0.5) / size) * 2.0 * half
    P = np.stack([x, y, np.zeros_like(x)], axis=1)
    u, v = project(fm, P)
    return np.clip(vl.sample(image, np.c_[u, v] + 0.5), 0, 255).astype(np.uint8).reshape(size, size, 3)


def garment_cleanup(tile, wear, ok, P, skin_lab, skin_bgr):
    """Remove holes, spikes and flecks in shirt, shorts and socks: The mesh knows per texel what is worn there (`wear`: shirt, shorts, socks; metres, positive = covered, like
    `fields` in web/avatar.js). Texels of a garment that are skin-coloured or (for light fabric) black get the fabric colour (median of the remaining texels of the piece); texels without
    clothing (legs between shorts and socks, knee) get the player's skin colour throughout. The photo does not hit hem and hip exactly, and what the arm or another player covers stood as skin
    or black in the fabric (spikes at the hem, stripes at the hip, tears at the knee). Real patterns (stripes, number, collar) are neither skin-coloured nor black and remain."""
    h, w = tile.shape[:2]
    lab = cv2.cvtColor(tile, cv2.COLOR_BGR2LAB).astype(np.float32).reshape(-1, 3)
    chroma = np.linalg.norm(lab[:, 1:] - skin_lab[1:], axis=1)
    skin_like_t = (chroma < GARMENT_SKIN_CHROMA) & (np.abs(lab[:, 0] - skin_lab[0]) < 90)
    dark_t = lab[:, 0] < GARMENT_DARK_L
    shirt = np.nan_to_num(wear[:, 0]) > 0.003
    shorts = (np.nan_to_num(wear[:, 1]) > 0.003) & ~shirt
    sock = (np.nan_to_num(wear[:, 2]) > 0.003) & ~shirt & ~shorts
    cloth = shirt | shorts | sock
    below_neck = np.nan_to_num(P[:, 1]) < GARMENT_MAX_Y        # neckline and collar (also black edge) stay as they are
    flat = tile.reshape(-1, 3).astype(np.float32).copy()
    changed = np.zeros(len(flat), bool)
    refs = {}
    for name_, group in (("shirt", shirt), ("shorts", shorts), ("sock", sock)):
        members = group & ok & below_neck
        good = members & ~skin_like_t & ~dark_t
        if good.sum() < 20:
            continue
        ref = np.median(flat[good], axis=0)
        refs[name_] = (members, ref, lab[good].mean(axis=0) if False else np.median(lab[good], axis=0))
        ref_l = float(cv2.cvtColor(np.uint8([[ref]]), cv2.COLOR_BGR2LAB)[0, 0, 0])
        too_dark = lab[:, 0] < GARMENT_DARK_REL * ref_l if ref_l > GARMENT_DARK_L + 30 else np.zeros(len(flat), bool)      # much darker than the fabric (black, shadow of the arm); dark fabric: no error
        bad = members & (skin_like_t | too_dark)
        flat[bad] = ref
        changed |= bad
    # Seam between shirt and shorts: At the hem the shorts colour stands in the shirt and the shirt colour in the shorts (the photo does not hit the height exactly): there the colour of the piece the texel belongs to applies
    if "shirt" in refs and "shorts" in refs:
        waist_band = np.abs(np.nan_to_num(P[:, 1]) - GARMENT_WAIST) < GARMENT_SEAM
        lab_shirt, lab_shorts = refs["shirt"][2], refs["shorts"][2]
        d_shirt, d_shorts = np.linalg.norm(lab - lab_shirt, axis=1), np.linalg.norm(lab - lab_shorts, axis=1)
        for key, other_closer in (("shirt", d_shorts + GARMENT_SEAM_MARGIN < d_shirt), ("shorts", d_shirt + GARMENT_SEAM_MARGIN < d_shorts)):
            fix = refs[key][0] & waist_band & other_closer & ~changed
            flat[fix] = refs[key][1]
            changed |= fix
    bare = ok & ~cloth & below_neck & (np.nan_to_num(wear[:, 3]) <= 0.003)
    if bare.sum() >= 20:
        flat[bare] = skin_bgr      # entirely: the photo gives only shadow, dirt and remnants of shorts and socks at the knee
        changed |= bare
    if not changed.any():
        return tile
    weight = cv2.GaussianBlur(changed.reshape(h, w).astype(np.float32), (0, 0), 1.2)[..., None]
    return np.clip(tile.astype(np.float32) * (1.0 - weight) + flat.reshape(h, w, 3) * weight, 0, 255).astype(np.uint8)


def smooth(x, lo, hi):
    """0 below lo, 1 above hi, smooth in between (smoothstep)."""
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def model_face(tile, shape, P, ok, skin_bgr):
    """The face comes from the model, not from the photo: The front of the head (forehead to chin, cheeks, nose, mouth) gets the player's skin colour, the lips a tone above it.
    The viewer draws eyes, brows, nose and mouth with the parts of the model (one face, always two eyes). The photo supplies only skin tone, hair and ears; soft blur at the edge
    against seams (cheek/ear, forehead/hair)."""
    h, w = shape
    x, y, z = np.abs(np.nan_to_num(P[:, 0])), np.nan_to_num(P[:, 1]), np.nan_to_num(P[:, 2])
    weight = smooth(z, FACE_Z[0], FACE_Z[1]) * (1.0 - smooth(y, FACE_TOP[0], FACE_TOP[1])) * (1.0 - smooth(x, FACE_X[0], FACE_X[1])) * ok
    weight = np.maximum(weight, (1.0 - smooth(y, NECK_LOW[0], NECK_LOW[1])) * ok)      # jaw and nape below the hairline: skin all round
    weight = spread_into_gaps(weight.reshape(h, w), ok.reshape(h, w))
    weight = cv2.GaussianBlur(weight, (0, 0), 1.5)[..., None]
    out = tile.astype(np.float32) * (1.0 - weight) + np.asarray(skin_bgr, np.float32) * weight
    lips = (1.0 - smooth(np.hypot(x / LIPS_RADIUS[0], (y - LIPS_Y) / LIPS_RADIUS[1]), 0.6, 1.0)) * smooth(z, 0.06, 0.08) * ok
    lips = cv2.GaussianBlur(lips.reshape(h, w).astype(np.float32), (0, 0), 1.0)[..., None]
    out = out * (1.0 - lips) + out * np.asarray(LIP_TINT, np.float32) * lips
    return np.clip(out, 0, 255).astype(np.uint8)


def model_neck(tile, P, skin_bgr, ok, neck):
    """Neck on the torso in the player's skin colour instead of read from the photo: The photo gave blotchy, pink skin at nape and shoulder and a different tone from the face (the neck
    looked stuck on). Skin is whatever lies above the neckline of the shirt (the same cut-out as in the viewer, `fields` in web/avatar.js: V-shaped, higher at the back; `neck` is the
    neck bone) and inside the ellipse NECK_RADII around the neck axis. The collar runs as a ring at the neckline; skin and print blend softly into each other."""
    h, w = tile.shape[:2]
    x, y, z = np.nan_to_num(P[:, 0]), np.nan_to_num(P[:, 1]), np.nan_to_num(P[:, 2])
    neckline = neck[1] + NECKLINE[0] + NECKLINE[1] * np.abs(x - neck[0]) + NECKLINE[2] * np.clip(neck[2] - z, 0.0, 0.06) - y      # > 0: covered by the shirt
    r = np.hypot((x - neck[0]) / NECK_RADII[0], (z - neck[2]) / NECK_RADII[1])
    weight = (1.0 - smooth(neckline, -NECKLINE_EDGE, NECKLINE_EDGE)) * (1.0 - smooth(r, NECK_EDGE[0], NECK_EDGE[1])) * ok
    weight = spread_into_gaps(weight.reshape(h, w), ok.reshape(h, w))
    weight = cv2.GaussianBlur(weight, (0, 0), 1.0)[..., None]
    return np.clip(tile.astype(np.float32) * (1.0 - weight) + np.asarray(skin_bgr, np.float32) * weight, 0, 255).astype(np.uint8)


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
    expected = -1.0 if view == "links" else 1.0
    direction = expected
    if conf[0] >= 0.3 and abs(kp[0][0] - hip_u) > 0.01 * mask.shape[1]:
        direction = 1.0 if kp[0][0] > hip_u else -1.0
    actual = "links" if direction < 0 else "rechts"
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


def fill_holes_median(tile, hole, ok, window=2, reach=14):
    """Fill gaps (hole, covered by the arm or seen by no photo) with the median of the valid photo texels immediately next to them (same rows ± window, up to `reach` texels
    left and right of the gap, the tile wraps around): for shirt and neck the calm real colour, without pulling in sleeve edges, collar or shirt number from the rest of the row."""
    out = tile.copy()
    h, w = hole.shape
    good = ok & ~hole
    for r in range(h):
        if not hole[r].any():
            continue
        cols = np.nonzero(hole[r])[0]
        runs = np.split(cols, np.nonzero(np.diff(cols) > 1)[0] + 1)
        for run in runs:
            span = np.arange(run[0] - reach, run[-1] + reach + 1) % w
            rows = np.arange(max(0, r - window), min(h, r + window + 1))
            sel = good[np.ix_(rows, span)]
            vals = tile[np.ix_(rows, span)][sel]
            if len(vals) >= 8:
                out[r, run] = np.median(vals, axis=0)
    return out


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
    for view in ("vorn", "links", "rechts"):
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


def migrate_layout(atlas, looks, f):
    """Bring the head region of the tiles to the target region (vl.SEGMENTS) if the scene still has the old, smaller one: The head region is copied upscaled for all players
    to the new place (the face occupies twice as many pixels in the larger tile), the scene gets the new region in the meta.
    -> (atlas, meta). If the scene already has the new layout, both come back unchanged."""
    want = next(tuple(v * f for v in rect) for name, rect, _, _ in vl.SEGMENTS if name == "head")
    segs = [dict(s) for s in looks["segments"]]
    head = next(s for s in segs if s["name"] == "head")
    if tuple(head["rect"]) == want:
        return atlas, looks
    ox, oy, ow, oh = head["rect"]
    nx, ny, nw, nh = want
    tile, cols = looks["tile"], looks["columns"]
    out = atlas.copy()
    for k in range(atlas.shape[0] // tile * cols):
        ty, tx = (k // cols) * tile, (k % cols) * tile
        if ty + tile > atlas.shape[0]:
            break
        old = atlas[ty + oy:ty + oy + oh, tx + ox:tx + ox + ow]
        out[ty + ny:ty + ny + nh, tx + nx:tx + nx + nw] = cv2.resize(old, (nw, nh), interpolation=cv2.INTER_CUBIC)
    head["rect"] = list(want)
    return out, {**looks, "segments": segs}


def main(scene_dir, player, photos, mesh_path, out_dir, debug=None):
    scene_dir, out_dir = Path(scene_dir), Path(out_dir)
    meta = json.loads((scene_dir / "meta.json").read_text())
    looks = meta["looks"]
    atlas = cv2.imread(str(scene_dir / "looks.png"))
    cols, tile = looks["columns"], looks["tile"]
    k = looks["players"][player]
    f = tile // vl.TILE
    atlas, looks = migrate_layout(atlas, looks, f)       # scenes with the old head region (small tile) get the large one
    meta["looks"] = looks
    segments = [(s["name"], tuple(s["rect"]), tuple(s["t"]), None) for s in looks["segments"]]
    mesh = avatar_mesh.AvatarMesh(mesh_path, segments, tile)
    J = mesh.joints()
    ty, tx = (k // cols) * tile, (k % cols) * tile
    fits = {v: fit(mesh, str(p), v) for v, p in photos.items()}
    images = {v: cv2.imread(str(p)).astype(np.float32) for v, p in photos.items()}
    skin = skin_reference(fits, images)
    skin_lab = None if skin is None else np.asarray(skin, np.float32)
    skin_bgr = None if skin is None else cv2.cvtColor(np.uint8([[np.clip(skin, 0, 255)]]), cv2.COLOR_LAB2BGR)[0, 0].astype(np.float32)      # skin tone of the player (nose, cheek in the photo)
    out = atlas.copy()
    q = np.linspace(0, 100, 101)
    stats = {}
    for si, (name, (x, y, w, h), trange, _) in enumerate(segments):
        if name not in PARTS:
            continue
        rows, cols_ = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        t_axis = (trange[0] + (rows + 0.5) / h * (trange[1] - trange[0])).ravel()
        index = ((y + rows) * tile + x + cols_).ravel()
        P, N = mesh.rest_points(index)
        ok = ~np.isnan(P[:, 0])
        base = atlas[ty + y:ty + y + h, tx + x:tx + x + w].reshape(-1, 3).astype(np.float32)
        cands = []                      # per photo: (rank of the texel (frontality, front/back photo preferred), colour, valid)
        arm_view = next((v for v in ("vorn", "hinten") if v in fits and not fits[v].get("side")), None)   # arms from ONE photo: otherwise spikes at the seam (sleeve length differs)
        for view, fm in fits.items():
            if name in ARMS and view != arm_view:
                continue
            facing = np.where(ok, np.nan_to_num(N) @ FACE[fm["view"]], -9.0)       # camera front: +z, back: −z, left: +x, right: −x
            if name in ARMS:
                got = project_arm(fm, name, np.nan_to_num(P), J)
                if got is None:
                    continue
                u, v = got
            else:
                u, v = project(fm, np.nan_to_num(P))
            H, W = fm["mask"].shape
            inside = ok & (u >= 1) & (u < W - 2) & (v >= 1) & (v < H - 2)
            # Thin parts (arms, legs, feet) and side views: The person mask fills gaps (between arm and body, between the legs), where grass or shirt stands.
            # Texels at the edge therefore read the nearest point inside the person without grass colour (snap_inside).
            snap_mode = name in ARMS or bool(fm.get("side")) or name.startswith(("thigh", "calf", "foot"))
            su, sv = u, v
            valid = inside.copy()
            if snap_mode:
                key = "snap13" if name in ARMS else "snap5"
                if key not in fm:
                    k_ = 13 if name in ARMS else 5
                    fm[key] = snap_inside((cv2.erode(fm["mask"].astype(np.uint8), np.ones((k_, k_), np.uint8)) > 0) & ~cv2.dilate(background(fm, images[view]).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool))
                sy_, sx_, _ = fm[key]
                iu, iv = u[inside].astype(int), v[inside].astype(int)
                su, sv = u.copy(), v.copy()
                su[inside], sv[inside] = sx_[iv, iu], sy_[iv, iu]
            else:
                on_person = np.zeros(len(index), bool)
                on_person[inside] = cv2.erode(fm["mask"].astype(np.uint8), np.ones((5, 5), np.uint8))[v[inside].astype(int), u[inside].astype(int)] > 0
                on_person &= ~cv2.dilate(background(fm, images[view]).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)[v.astype(int).clip(0, H - 1), u.astype(int).clip(0, W - 1)]
                valid &= on_person
                if name == "torso":
                    # Neck rows: the neck is narrower than the shoulder width to which the mapping still scales there; the texels land next to the neck (grass).
                    # They read the nearest body point without grass colour.
                    neck = inside & (np.nan_to_num(P[:, 1]) > J["neck_01"][1] - 0.04)
                    if neck.any():
                        if "snap5" not in fm:
                            fm["snap5"] = snap_inside((cv2.erode(fm["mask"].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~cv2.dilate(background(fm, images[view]).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool))
                        sy_, sx_, _ = fm["snap5"]
                        iu, iv = u[neck].astype(int), v[neck].astype(int)
                        if su is u:
                            su, sv = u.copy(), v.copy()
                        su[neck], sv[neck] = sx_[iv, iu], sy_[iv, iu]
                        valid |= neck
            skin_rows = None      # neck = skin: these texels read the nearest pixel with skin hue (not collar, hair or grass)
            if skin is not None and name == "torso":
                skin_rows = inside & (t_axis > NECK_T)
            elif skin is not None and name == "head":
                skin_rows = inside & (t_axis < 0.22)
            if skin_rows is not None and skin_rows.any():
                if "snap_skin" not in fm:
                    inner = (cv2.erode(fm["mask"].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~cv2.dilate(background(fm, images[view]).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
                    like = skin_like(images[view], inner, skin)
                    fm["snap_skin"] = snap_inside(like) if like.any() else None
                if fm["snap_skin"] is not None:
                    sy_, sx_, _ = fm["snap_skin"]
                    iu, iv = u[skin_rows].astype(int), v[skin_rows].astype(int)
                    if su is u:
                        su, sv = u.copy(), v.copy()
                    su[skin_rows], sv[skin_rows] = sx_[iv, iu], sy_[iv, iu]
                    valid |= skin_rows
            if name == "head" and fm.get("side"):
                valid &= np.abs(np.nan_to_num(N[:, 2])) < HEAD_SIDE_NZ
            if name == "head" and not fm.get("side"):      # mesh ear: only from the side photos (front/back photo stretch the hair behind it as dark ribs across the back of the ear)
                valid &= ~(ok & (np.abs(np.nan_to_num(P[:, 0])) > EAR_MESH_X) & (np.nan_to_num(P[:, 1]) > EAR_MESH_Y[0]) & (np.nan_to_num(P[:, 1]) < EAR_MESH_Y[1]))
            neck_ok = np.zeros(len(index), bool) if skin_rows is None else (skin_rows & valid)      # neck tube: its sides too read the skin from the front/back photo (otherwise gaps, filled from the shirt: jagged ring)
            if name == "torso" and fm.get("side"):      # neck and collar only from the front/back photo: the side photos do not depict the neck accurately enough (jagged ring at the seam)
                valid &= np.nan_to_num(P[:, 1]) <= J["neck_01"][1] - 0.01
            if name == "torso":      # the hanging arm (and the hand) covers the side of the torso: this photo sees no torso there
                covered = np.zeros(len(index), bool)
                covered[inside] = fm["arm_mask"][v[inside].astype(int), u[inside].astype(int)]
                valid &= ~covered
            if name == "torso" and not fm.get("side"):      # torso edge in the front/back photo: the mapping narrowly misses there (arm, grass), the texels would be light/distorted
                valid &= (facing >= TORSO_MIN_FACING) | neck_ok
            if name not in ARMS:     # only texels that the photo sees (not from behind: otherwise the shirt number would land on the chest); arms are a tube in one colour, they read their photo completely
                valid &= (facing >= 0.0) | neck_ok
            colour = np.zeros((len(index), 3), np.float32)
            colour[valid] = vl.sample(images[view], np.c_[su[valid], sv[valid]] + 0.5)
            rank = facing + (0.0 if fm.get("side") else FRONTAL_BIAS)
            cands.append((np.where(valid, rank, -9.0), colour, valid))
        if not cands:
            continue
        # Each texel reads its photo unchanged: the most frontal one. Only in a narrow seam (two photos almost equally frontal) is it blended; no video texture, no colour matching.
        F = np.stack([c[0] for c in cands])
        best = F.max(axis=0)
        wgt = np.clip((F - (best - SEAM)) / SEAM, 0, 1) ** 2 * (F > -9.0)
        total = wgt.sum(axis=0)
        acc = sum(wgt[i][:, None] * cands[i][1] for i in range(len(cands)))
        has = total > 0
        coverage = float(has[ok].mean()) if ok.any() else 0.0
        stats[name] = coverage
        # Texels that no photo sees: with good coverage (all views present) filled from the neighbouring texels of the photos; only with hardly any photos (for example only a back photo) does the video texture remain
        new = np.where(has[:, None], acc / np.maximum(total, 1e-9)[:, None], base)
        tile_new = np.clip(new, 0, 255).astype(np.uint8).reshape(h, w, 3)
        if name == "torso" and TORSO_FILL == "median":
            tile_new = fill_holes_median(tile_new, (ok & ~has).reshape(h, w), ok.reshape(h, w))
        if name == "head":      # crown (the last rows): in the photo close to the edge of the person mask, where sky shows between the hairs; continue the hair row below it
            tile_new[int(CROWN_T * h):] = tile_new[int(CROWN_T * h) - 1]
            tile_new[:int(HEAD_NECK_T * h)] = tile_new[int(HEAD_NECK_T * h)]      # neck base at the head: continue the row above it (there the shirt showed through as a jagged ring)
            px, py = np.abs(np.nan_to_num(P[:, 0])), np.nan_to_num(P[:, 1])
            ear_zone = (ok & np.any([(px > x0) & (py > y0) & (py < y1) for x0, y0, y1 in EAR_ZONE], axis=0)).reshape(h, w)
            tile_new = remove_ear_flecks(tile_new, ear_zone)
        if coverage >= FILL_MIN_COVERAGE:
            hole = (ok & ~has).reshape(h, w).astype(np.uint8)
            if hole.any():
                pad = 6
                wrapped = np.concatenate([tile_new[:, -pad:], tile_new, tile_new[:, :pad]], axis=1)
                hole_w = np.concatenate([hole[:, -pad:], hole, hole[:, :pad]], axis=1)
                tile_new = cv2.inpaint(wrapped, hole_w, 9 if name == "torso" else 4, INPAINT_FLAG)[:, pad:-pad]
        # Texels without mesh (seam of the tile, not drawn but read when filtering): fill from the neighbours (the seam runs around the tile)
        gap = (~ok).reshape(h, w).astype(np.uint8)
        if gap.any():
            pad = 6
            wrapped = np.concatenate([tile_new[:, -pad:], tile_new, tile_new[:, :pad]], axis=1)
            gap_w = np.concatenate([gap[:, -pad:], gap, gap[:, :pad]], axis=1)
            tile_new = cv2.inpaint(wrapped, gap_w, 3, cv2.INPAINT_TELEA)[:, pad:-pad]
        if name == "head":      # face and mesh ear last (the gap fill before would have filled them with the hair colour of the neighbours)
            px, py = np.abs(np.nan_to_num(P[:, 0])), np.nan_to_num(P[:, 1])
            ear_mesh = ok & (px > EAR_MESH_X) & (py > EAR_MESH_Y[0]) & (py < EAR_MESH_Y[1])
            cheek = ok & (px > CHEEK_X[0]) & (px < CHEEK_X[1]) & (py > CHEEK_Y[0]) & (py < CHEEK_Y[1]) & (np.nan_to_num(P[:, 2]) > CHEEK_Z) & has
            face_colour = skin_bgr if skin_bgr is not None else (np.median(tile_new[cheek.reshape(h, w)], axis=0) if cheek.sum() >= 8 else None)
            if face_colour is not None:
                tile_new = model_face(tile_new, (h, w), P, ok, face_colour)
            tile_new = paint_ear(tile_new, ear_mesh.reshape(h, w), cheek.reshape(h, w))
            ear_zone = (ok & np.any([(px > x0) & (py > y0) & (py < y1) for x0, y0, y1 in EAR_ZONE], axis=0)).reshape(h, w)
            tile_new = remove_ear_flecks(tile_new, ear_zone)      # remnants (single dark points at the ear rim) after painting
        if name in GARMENT_SEGMENTS and skin_bgr is not None and mesh.wear is not None:
            wear = mesh.texel_wear(index)
            tile_new = garment_cleanup(tile_new, wear, ok, P, skin_lab, skin_bgr)
        if name == "torso" and skin_bgr is not None:      # neck last, for the same reason
            tile_new = model_neck(tile_new, P, skin_bgr, ok, J["neck_01"])
        out[ty + y:ty + y + h, tx + x:tx + x + w] = tile_new
    print("Share of texels from photos per part:", {a: round(c, 2) for a, c in stats.items()})
    out_dir.mkdir(parents=True, exist_ok=True)
    for item in scene_dir.iterdir():
        if item.name != "looks.png" and not (out_dir / item.name).exists():
            (shutil.copytree if item.is_dir() else shutil.copy2)(item, out_dir / item.name)
    cv2.imwrite(str(out_dir / "looks.png"), out)
    back = fits.get("hinten")
    if back is not None and not back.get("side"):
        yc = float((J["upperarm_l"][1] + J["upperarm_r"][1]) / 2 + J["pelvis"][1]) / 2 + BACK_LIFT      # (shoulder height + hip) / 2 plus lift (the number sits higher than the middle of the back)
        backs_path = scene_dir / "backs.png"
        sheet = cv2.imread(str(backs_path), cv2.IMREAD_UNCHANGED) if backs_path.exists() else None
        rows_needed = (len(looks["players"]) + BACK_COLUMNS - 1) // BACK_COLUMNS
        if sheet is None or sheet.shape[0] < rows_needed * BACK_CELL:
            sheet = np.zeros((rows_needed * BACK_CELL, BACK_COLUMNS * BACK_CELL, 4), np.uint8)
        patch = back_patch(back, images["hinten"], yc)
        by, bx = (k // BACK_COLUMNS) * BACK_CELL, (k % BACK_COLUMNS) * BACK_CELL
        sheet[by:by + BACK_CELL, bx:bx + BACK_CELL, :3] = patch
        sheet[by:by + BACK_CELL, bx:bx + BACK_CELL, 3] = 255
        cv2.imwrite(str(out_dir / "backs.png"), sheet)
        bp = meta["looks"].setdefault("backPatch", {"file": "backs.png", "cell": BACK_CELL, "columns": BACK_COLUMNS, "half": BACK_HALF, "players": {}})
        bp["y"] = round(yc, 4)
        bp["players"][player] = k
    if skin_bgr is not None:
        meta["looks"].setdefault("skin", {})[player] = [int(v) for v in np.clip(skin_bgr[::-1], 0, 255)]      # skin colour (RGB): tools/kit_player.py uses it to tell skin from base layer and glove
    meta["looks"]["faceFromModel"] = True      # the viewer draws the face (eyes, brows, nose, mouth) with the model; the photo supplies skin tone, hair, ears
    meta["looks"].setdefault("fromPhoto", {})[player] = {v: Path(p).name for v, p in photos.items()}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    print(f"-> {out_dir}")
    if debug:
        for view, fm in fits.items():
            img = images[view].astype(np.uint8).copy()
            for si, (name, (x, y, w, h), _, _) in enumerate(segments):
                if name not in PARTS:
                    continue
                rows, cols_ = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
                P, N = mesh.rest_points(((y + rows) * tile + x + cols_).ravel())
                ok = ~np.isnan(P[:, 0]) & (np.nan_to_num(N) @ FACE[fm["view"]] > 0.5)
                if name in ARMS and fm.get("side"):
                    continue
                got = project_arm(fm, name, np.nan_to_num(P), J) if name in ARMS else project(fm, np.nan_to_num(P))
                if got is None:
                    continue
                u, v = got
                for uu, vv in zip(u[ok][::5], v[ok][::5]):
                    cv2.circle(img, (int(uu), int(vv)), 2, (0, 255, 255) if name == "torso" else (0, 128, 255) if name in ARMS else (255, 0, 255), -1)
            cv2.imwrite(f"{debug}_{view}_overlay.png", cv2.resize(img, None, fx=0.5, fy=0.5))
        cv2.imwrite(f"{debug}_atlas.png", np.hstack([atlas[ty:ty + tile, tx:tx + tile], out[ty:ty + tile, tx:tx + tile]]))


def all_players(scene_dir, ki_dir, mesh_path, out_dir):
    """Lay all players for whom tools/photo_ai.py has produced views (KI_ORDNER/index.json) one after another into the same output scene."""
    index = json.loads((Path(ki_dir) / "index.json").read_text())
    known = json.loads((Path(scene_dir) / "meta.json").read_text())["looks"]["players"]
    src = scene_dir
    skipped = []
    for player, views in index.items():
        photos = {v: Path(ki_dir) / player / f"{v}.png" for v in ("hinten", "vorn", "links", "rechts") if views.get(v, {}).get("ok")}
        if not photos or player not in known:
            continue
        print(f"== {player}: {', '.join(photos)}", flush=True)
        try:
            main(src, player, photos, mesh_path, out_dir)
            src = out_dir
        except UnusablePhoto as err:   # one unusable photo must not stop the others
            print(f"   skipped: {err}")
            skipped.append(player)
    if skipped:
        print(f"{len(skipped)} players keep the video texture (photo unusable): {', '.join(skipped)}")
    return skipped


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("szenenordner")
    ap.add_argument("netz")
    ap.add_argument("--spieler")
    ap.add_argument("--ki", help="folder from tools/photo_ai.py: take over all players in it (instead of --spieler/--hinten/--vorn)")
    ap.add_argument("--hinten")
    ap.add_argument("--vorn")
    ap.add_argument("--links")
    ap.add_argument("--rechts")
    ap.add_argument("--ausgabe", required=True)
    ap.add_argument("--debug")
    a = ap.parse_args()
    if a.ki:
        all_players(a.szenenordner, a.ki, a.netz, a.ausgabe)
        sys.exit(0)
    photos = {v: p for v, p in (("hinten", a.hinten), ("vorn", a.vorn), ("links", a.links), ("rechts", a.rechts)) if p}
    if not (a.spieler and photos):
        sys.exit("give --spieler and at least --hinten or --vorn (or --ki ORDNER).")
    main(a.szenenordner, a.spieler, photos, a.netz, a.ausgabe, a.debug)
