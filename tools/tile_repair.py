"""Painting what the model supplies instead of the photo, pure tile to tile (used by tools/looks_from_photo.py).

The avatar mesh already has two eyes, two ears, a nose and a mouth, and its seams, garments and neck are known per texel; the photo
only supplies skin tone, hair and fabric. These functions take a tile (BGR texels of one body part) and paint over what must not come
from the photo: dark specks at the ear, the mesh ear, the face, the neck, holes, spikes and specks in shirt, shorts and socks. They
depend on numpy and cv2 only.
"""
import cv2
import numpy as np

SPECK_AREA = 150           # texels: smaller dark specks in the ear region are filled
SPECK_LUMA = 60            # brightness (0 to 255) below which a texel counts as dark (hair, stroke at the ear)
FACE_Z, FACE_TOP, FACE_X = (0.0, 0.03), (1.75, 1.79), (0.082, 0.1)      # m: face surface on the head (front: z from, up to height, distance from the median plane up to); transitions soft
GARMENT_WAIST, GARMENT_SEAM, GARMENT_SEAM_MARGIN = 0.954, 0.12, 12.0      # shirt/shorts seam: height of the hip (m, rest pose: pelvis bone + 5 mm), width of the band around it (m), distance in Lab by which the other fabric colour must be closer
GARMENT_SKIN_CHROMA, GARMENT_DARK_L, GARMENT_DARK_REL, GARMENT_MAX_Y = 16.0, 45.0, 0.7, 1.49      # fabric: colour distance (a, b in Lab) to the skin below which a texel counts as skin; brightness (0 to 255) below which fabric counts as dark, and share of the fabric brightness below which a texel counts as an error; height (m) from which the neckline begins
GAP_SPREAD = 17            # texels: this far the skin colour extends beyond the edge of the mesh surface (head/neck, neck/torso)
NECKLINE, NECKLINE_EDGE = (0.018, 0.55, 0.3), 0.008      # neckline of the shirt as in the viewer (fields in web/app/lib/scene/avatar.js): height above the neck bone, rise per m sideways, rise per m backwards (up to 6 cm); soft edge in m
NECK_RADII, NECK_EDGE = (0.09, 0.09), (1.0, 1.25)      # m: neck tube: semi-axes (x, z) around the neck bone; skin up to the edge (fraction, soft from to)
NECK_LOW = (1.655, 1.685)      # m: below this the head (jaw, nape) is skin all round; up to 1.685 m soft transition to the hair
LIPS_Y, LIPS_RADIUS, LIP_TINT = 1.618, (0.024, 0.0075), (0.82, 0.74, 1.0)      # m: mouth (height, semi-axes x/y) and colour factor (BGR) of the lips relative to the skin


def inpaint_wrapped(tile, hole, radius, flag=cv2.INPAINT_TELEA, pad=6):
    """Fill the texels `hole` (uint8, 1 = fill) of the tile from their neighbours; the tile wraps around (its seam runs around the body), so `pad` columns of each edge are laid on the other side first."""
    wrapped = np.concatenate([tile[:, -pad:], tile, tile[:, :pad]], axis=1)
    hole_w = np.concatenate([hole[:, -pad:], hole, hole[:, :pad]], axis=1)
    return cv2.inpaint(wrapped, hole_w, radius, flag)[:, pad:-pad]


def remove_ear_specks(tile, zone):
    """Fill small (connected area under SPECK_AREA texels) and thin (under about 5 texels wide) dark specks in the ear region `zone` (bool like tile) from their surroundings. There lie strands of hair, ear rims and
    earring of the side photo, which stand as black spikes on the cheek in front of the ear; large dark areas (hair) remain."""
    dark = (cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY) < SPECK_LUMA).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    small = np.isin(labels, [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] < SPECK_AREA])
    wide = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))      # thin strokes attached to the hair belong to one large connected area: they drop out too
    thin = (dark > 0) & ~(cv2.dilate(wide, np.ones((5, 5), np.uint8)) > 0)
    speck = (small | thin) & zone
    if not speck.any():
        return tile
    speck = cv2.dilate(speck.astype(np.uint8), np.ones((3, 3), np.uint8))
    return cv2.inpaint(tile, speck, 3, cv2.INPAINT_TELEA)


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


def garment_cleanup(tile, wear, ok, P, skin_lab, skin_bgr):
    """Remove holes, spikes and specks in shirt, shorts and socks: The mesh knows per texel what is worn there (`wear`: shirt, shorts, socks; metres, positive = covered, like
    `fields` in web/app/lib/scene/avatar.js). Texels of a garment that are skin-coloured or (for light fabric) black get the fabric colour (median of the remaining texels of the piece); texels without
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
        refs[name_] = (members, ref, np.median(lab[good], axis=0))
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
    looked stuck on). Skin is whatever lies above the neckline of the shirt (the same cut-out as in the viewer, `fields` in web/app/lib/scene/avatar.js: V-shaped, higher at the back; `neck` is the
    neck bone) and inside the ellipse NECK_RADII around the neck axis. The collar runs as a ring at the neckline; skin and print blend softly into each other."""
    h, w = tile.shape[:2]
    x, y, z = np.nan_to_num(P[:, 0]), np.nan_to_num(P[:, 1]), np.nan_to_num(P[:, 2])
    neckline = neck[1] + NECKLINE[0] + NECKLINE[1] * np.abs(x - neck[0]) + NECKLINE[2] * np.clip(neck[2] - z, 0.0, 0.06) - y      # > 0: covered by the shirt
    r = np.hypot((x - neck[0]) / NECK_RADII[0], (z - neck[2]) / NECK_RADII[1])
    weight = (1.0 - smooth(neckline, -NECKLINE_EDGE, NECKLINE_EDGE)) * (1.0 - smooth(r, NECK_EDGE[0], NECK_EDGE[1])) * ok
    weight = spread_into_gaps(weight.reshape(h, w), ok.reshape(h, w))
    weight = cv2.GaussianBlur(weight, (0, 0), 1.0)[..., None]
    return np.clip(tile.astype(np.float32) * (1.0 - weight) + np.asarray(skin_bgr, np.float32) * weight, 0, 255).astype(np.uint8)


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
