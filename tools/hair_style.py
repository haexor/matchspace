#!/usr/bin/env python3
"""Hair style and hair colour per player from the image-AI views (tools/photo_ai.py), for the template figure (tools/template_build.py).

    .venv/bin/python tools/hair_style.py SCENE_DIR --ai-dir AI_DIR [--debug DEBUG.jpg]

The back view shows the player straight from behind, the whole head at about 190 px. Person mask (models/yolo11x-seg.pt); in it the head
runs from the crown to the neck (the narrowest row of the upper body). Each pixel of the head region is hair, skin or shirt, whichever of three
colour samples is nearest (Lab, lightness counted half): hair from the crown, skin from the face of the front view (and from the back of the neck
when that looks like skin), shirt from below the collar. Hair length = lowest row of the hair that hangs together from the crown, relative to the
head height (crown to neck); thresholds give `short`, `medium` or `long` (the hair styles of tools/template_presets.json). Hair colour = median
of the hair pixels, unchanged from the view. A side view stands in when there is no back view.

Writes looks.hair.<player> = { style, length, colour [r, g, b], source: ai-back | ai-side | default, reason } into SCENE_DIR/meta.json for every
player of looks.players; `default` (short, no colour) with the reason when there is no usable view.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402

# Upper limits of the hair length (crown to lowest hair, in head heights crown to neck) per style; above the last: long
STYLES = (("short", 1.05), ("medium", 1.3))
NECK_SEARCH = (0.08, 0.2)     # the neck is searched in this share of the person height below the crown
LIGHTNESS_WEIGHT = 0.5        # hair has strong highlights and shadows; its hue separates it from skin better than its lightness
CROWN = 0.3                   # top share of the head: the hair sample (its middle, away from the edge)
EDGE = 0.04                   # the person mask reaches a little into the background; the samples keep this share of the head height off its edge
BAND = 0.3                    # half width of the column band (share of the head width) in which the hair length is read
ROW_HAIR = 0.5                # a row of the band counts as hair when this share of it is hair
GAP = 0.05                    # gaps in the hair (head heights) that are bridged when following it down from the crown
# A side view reads the hair at the back of the head shorter than the back view does (neck row and band differ): its length times this factor;
# median ratio back/side of the 17 players of the demo scene with both views (1.22 to 1.66)
SIDE_SCALE = 1.5
MIN_HEAD = 40                 # px: smaller heads are not measured
MIN_CONTRAST = 12             # weighted Lab distance hair sample to skin; below that the crown is skin (bald, shaved) or the hair unclear
MIN_CROWN_HAIR = 0.5          # share of hair in the crown; below that the hair is unclear (bald, cap, wrong mask)
# View file names: English, or the names of runs before tools/migrate_names.py
VIEWS = {"back": ("back", "hinten"), "front": ("front", "vorn"), "left": ("left", "links"), "right": ("right", "rechts")}


class UnclearHair(Exception):
    """The view does not show the hair clearly enough; the message is the reason written to the scene."""


def style_of(length):
    for style, limit in STYLES:
        if length < limit:
            return style
    return "long"


def head_rows(mask):
    """Crown row, neck row, centre column and head width of a person mask (bool image)."""
    ys = np.where(mask.any(axis=1))[0]
    if not len(ys):
        raise UnclearHair("no person in the view")
    top, bottom = int(ys[0]), int(ys[-1])
    height = bottom - top
    width = mask.sum(axis=1)
    a, b = top + int(NECK_SEARCH[0] * height), top + int(NECK_SEARCH[1] * height)
    if b <= a:
        raise UnclearHair(f"person only {height} px high")
    neck = a + int(np.argmin(width[a:b]))
    if neck - top < MIN_HEAD:
        raise UnclearHair(f"head only {neck - top} px high")
    xs = np.where(mask[top:neck].any(axis=0))[0]
    return top, neck, (xs[0] + xs[-1]) / 2, int(width[top:neck].max())


def lab(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float32)


def region(mask, rows, cols):
    """mask restricted to the rows (y0, y1) and columns (x0, x1)."""
    out = np.zeros_like(mask)
    out[max(rows[0], 0):rows[1], max(cols[0], 0):cols[1]] = True
    return out & mask


def face_skin(image, mask):
    """Skin colour (Lab) of the face in a front view: cheeks and nose between eyes and mouth."""
    top, neck, cx, width = head_rows(mask)
    h = neck - top
    face = region(mask, (int(top + 0.55 * h), int(top + 0.8 * h)), (int(cx - 0.2 * width), int(cx + 0.2 * width)))
    if not face.any():
        raise UnclearHair("no face in the front view")
    return np.median(lab(image)[face], axis=0)


def nearest(pixels, samples):
    """Index of the nearest sample (Lab, lightness weighted) per pixel."""
    w = np.array([LIGHTNESS_WEIGHT, 1.0, 1.0], np.float32)
    d = np.stack([np.linalg.norm((pixels - s) * w, axis=-1) for s in samples])
    return d.argmin(axis=0)


def measure(image, mask, skin, side=False):
    """Hair of a back (or side) view: {length, colour} and the debug pieces; skin = Lab skin colour of the player (front view). In a side
    view the length is read at the back of the head (the half with more hair), not over the face."""
    top, neck, cx, width = head_rows(mask)
    h = neck - top
    L = lab(image)
    inner = cv2.erode(mask.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(int(EDGE * h), 1)) > 0
    crown = region(inner, (int(top + 0.1 * h), int(top + CROWN * h)), (int(cx - 0.3 * width), int(cx + 0.3 * width)))
    if not crown.any():
        raise UnclearHair("no crown inside the person mask")
    hair_sample = np.median(L[crown], axis=0)
    if np.linalg.norm((hair_sample - skin) * [LIGHTNESS_WEIGHT, 1, 1]) < MIN_CONTRAST:
        raise UnclearHair("the crown has the colour of the skin")
    shirt = region(mask, (int(neck + 0.4 * h), int(neck + 0.7 * h)), (int(cx - 0.3 * width), int(cx + 0.3 * width)))
    shirt_sample = np.median(L[shirt], axis=0) if shirt.any() else None
    nape = region(mask, (int(neck - 0.1 * h), neck), (int(cx - 0.15 * width), int(cx + 0.15 * width)))
    samples = [hair_sample, skin] + ([shirt_sample] if shirt_sample is not None else [])
    if nape.any():                         # the back of the neck, when it is skin, is the better skin sample for this view (same light)
        neck_colour = np.median(L[nape], axis=0)
        if nearest(neck_colour[None], [hair_sample, skin])[0] == 1:
            samples.append(neck_colour)
    y0, y1 = top, min(int(neck + 0.6 * h), mask.shape[0])
    x0, x1 = max(int(cx - 0.6 * width), 0), min(int(cx + 0.6 * width), mask.shape[1])
    box = mask[y0:y1, x0:x1]
    hair = box & (nearest(L[y0:y1, x0:x1], samples) == 0)
    if hair[:int(CROWN * h)].sum() < MIN_CROWN_HAIR * box[:int(CROWN * h)].sum():
        raise UnclearHair("the crown is not hair-coloured")
    centre = cx - x0
    if side:
        rows = hair[int(0.4 * h):int(0.8 * h)]
        half = rows.shape[1] // 2
        back = 1 if rows[:, half:].mean() > rows[:, :half].mean() else -1
        centre += back * (0.5 - BAND) * width
    bottom = hair_bottom(hair, centre, width, h)
    colour = np.median(image[y0:y1, x0:x1][hair], axis=0)[::-1]
    return {"length": round(bottom / h * (SIDE_SCALE if side else 1.0), 3), "colour": [int(round(c)) for c in colour]}, (y0, y1, x0, x1, hair, bottom, neck - top)


def hair_bottom(hair, cx, width, h):
    """Lowest row (from the crown) of the hair that hangs together in the column band around the head centre."""
    band = hair[:, max(int(cx - BAND * width), 0):int(cx + BAND * width)]
    share = band.mean(axis=1)
    bottom, seen = 0, False
    for y, s in enumerate(share):
        if s > ROW_HAIR:
            bottom, seen = y, True
        elif seen and y - bottom > GAP * h:
            break
    return bottom


def view_file(ai_dir, player, view):
    for name in VIEWS[view]:
        path = Path(ai_dir) / player / f"{name}.png"
        if path.exists():
            return path
    return None


def default(reason):
    return {"style": "short", "length": None, "colour": None, "source": "default", "reason": reason}


def player_hair(model, ai_dir, player, debug=None):
    """looks.hair entry of one player."""
    front = view_file(ai_dir, player, "front")
    views = [(v, view_file(ai_dir, player, v)) for v in ("back", "left", "right")]
    views = [(v, p) for v, p in views if p]
    if not views:
        return default("no image-AI back or side view")
    if not front:
        return default("no image-AI front view (skin sample)")
    try:
        image = cv2.imread(str(front))
        if image is None:
            raise UnclearHair("unreadable image")
        skin = face_skin(image, person_mask(model, image))
    except UnclearHair as err:
        return default(f"front view: {err}")
    reasons = []
    for view, path in views:
        image = cv2.imread(str(path))
        if image is None:
            reasons.append(f"{view} view: unreadable image")
            continue
        try:
            found, pieces = measure(image, person_mask(model, image), skin, side=view != "back")
        except UnclearHair as err:
            reasons.append(f"{view} view: {err}")
            continue
        if debug is not None:
            debug.append((player, view, image, found, pieces))
        return {"style": style_of(found["length"]), **found, "source": "ai-back" if view == "back" else "ai-side", "reason": None}
    return default("; ".join(reasons))


def person_mask(model, image):
    """The largest person of an image-AI view (bool image)."""
    r = model.predict(image, classes=[0], imgsz=1024, conf=0.25, retina_masks=True, verbose=False)[0]
    if r.masks is None or not len(r.masks.data):
        raise UnclearHair("no person found")
    masks = r.masks.data.cpu().numpy() > 0.5
    return masks[masks.sum(axis=(1, 2)).argmax()]


def debug_sheet(debug, path, tile=160, columns=9):
    """Head crops with the hair tinted red, the lowest hair (cyan) and the neck (yellow)."""
    tiles = []
    for player, view, image, found, (y0, y1, x0, x1, hair, bottom, neck) in debug:
        vis = image[y0:y1, x0:x1].copy()
        vis[hair] = (0.5 * vis[hair] + [0, 0, 127]).astype(np.uint8)
        cv2.line(vis, (0, bottom), (vis.shape[1], bottom), (255, 255, 0), 2)
        cv2.line(vis, (0, neck), (vis.shape[1], neck), (0, 255, 255), 2)
        vis = cv2.resize(vis, (tile, int(tile * vis.shape[0] / vis.shape[1])))[:int(1.4 * tile)]
        vis = cv2.copyMakeBorder(vis, 0, int(1.4 * tile) - vis.shape[0], 0, 0, cv2.BORDER_CONSTANT)
        cv2.putText(vis, f"{player} {found['length']:.2f}", (2, vis.shape[0] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
        tiles.append(vis)
    if not tiles:
        return
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % columns)
    cv2.imwrite(str(path), np.vstack([np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--ai-dir", required=True, help="folder of tools/photo_ai.py (one folder of views per player)")
    ap.add_argument("--debug", help="image of all measured heads (hair red, lowest hair cyan, neck yellow)")
    a = ap.parse_args()
    meta_path = Path(a.scene) / "meta.json"
    meta = json.loads(meta_path.read_text())
    players = meta.get("looks", {}).get("players", {})
    if not players:
        raise SystemExit(f"{meta_path}: no looks.players")
    from person_masks import segmenter
    model = segmenter()
    debug = [] if a.debug else None
    hair = {}
    for player in players:
        hair[player] = player_hair(model, a.ai_dir, player, debug)
        h = hair[player]
        print(f"{player}: {h['style']} ({h['source']}" + (f", length {h['length']:.2f}, colour {h['colour']})" if h["length"] is not None else f": {h['reason']})"))
    meta["looks"]["hair"] = hair
    atomic_write.write_json(meta_path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    if debug:
        debug_sheet(debug, a.debug)


if __name__ == "__main__":
    main()
