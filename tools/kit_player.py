#!/usr/bin/env python3
"""What a player wears in addition to the team shirt, read from his texture: base layer with long sleeves, gloves, boot colour.

Shirt, shorts and socks are the same for each team (tools/kit_sheet.py, one sheet per team). What differs per player is in the tile of his texture
(looks.png, tools/looks_from_photo.py): the forearm shows skin or fabric (long base layer), the hand end skin or fabric (glove), the foot the boot colour.
None of this is entered or guessed: what the texture does not show stays empty (null).

The tile of the image AI views (tools/photo_ai.py) shows what the model derives from the team specification (all players the same sleeves, boots freely invented). That is why
this tool reads the tiles of the VIDEO texture (scene before the photos were transferred, SCENEVIDEO): there forearm, hand and foot carry the colours that the video shows; only the skin colour
(nose, cheek) comes from the scene with the photos.

Usage:
    .venv/bin/python tools/kit_player.py SCENE_DIR [--source SCENEVIDEO]
Writes looks.kit.players.PLAYER = { baseLayer, gloves, boots } (colours as "#rrggbb" or null) to SCENE_DIR/meta.json.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

import atomic_write

SKIN_CHROMA = 16.0       # chroma (a, b in Lab) up to this distance from the skin colour counts as skin
SLEEVE_ROWS = (0.1, 0.6)  # forearm: share of the tile height in which the sleeve (base layer) lies
HAND_ROWS = (0.8, 0.97)   # hand end of the forearm (t ≥ 1.16 from 0 to 1.45)
GLOVE_DIFF = 40.0         # Lab distance to the sleeve from which the hand end is a different fabric (glove despite base layer)
DARK_SLEEVE = 75.0        # lightness (Lab L, 0 to 255) below which a forearm that is not skin-coloured counts as a dark base layer (colour becomes neutral dark: the video frame mixes grass and skin into the tile)
LIGHT = (205.0, 16.0)     # lightness and chroma from which a texel counts as the white border of the boot tile (not boot)


def lab_of(rgb):
    return cv2.cvtColor(np.uint8([[np.clip(rgb, 0, 255)]]), cv2.COLOR_RGB2LAB)[0, 0].astype(np.float32)


def is_skin(rgb, skin_rgb):
    a, b = lab_of(rgb), lab_of(skin_rgb)
    return float(np.linalg.norm(a[1:] - b[1:])) < SKIN_CHROMA and abs(float(a[0] - b[0])) < 70.0


def median_rgb(tile_bgr, rows=(0.0, 1.0)):
    h = tile_bgr.shape[0]
    part = tile_bgr[int(rows[0] * h):max(int(rows[1] * h), int(rows[0] * h) + 1)].reshape(-1, 3)
    return np.median(part[:, ::-1], axis=0)


def hex_of(rgb):
    return "#%02x%02x%02x" % tuple(int(round(float(v))) for v in np.clip(rgb, 0, 255))


def boot_colour(tile_bgr):
    """Main colour of the foot: median of the texels without the light, colourless border (background of the boot tile)."""
    px = tile_bgr.reshape(-1, 3)[:, ::-1].astype(np.uint8)
    lab = cv2.cvtColor(px.reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    keep = ~((lab[:, 0] > LIGHT[0]) & (np.linalg.norm(lab[:, 1:] - 128.0, axis=1) < LIGHT[1]))
    use = px[keep] if keep.sum() > 20 else px
    return np.median(use.astype(np.float32), axis=0)


def neutral_dark(rgb):
    """Neutral dark with the lightness of `rgb`: in the video frame grass green or skin tone mixes into the black of the base layer (tile of a few pixels)."""
    lightness = float(lab_of(rgb)[0])
    return hex_of(cv2.cvtColor(np.uint8([[[lightness, 128, 128]]]), cv2.COLOR_LAB2RGB)[0, 0])


def variant_of(arm_tiles, foot_tiles, skin_rgb, detect_gloves=False):
    """{baseLayer, gloves, boots} from the forearm and foot tiles (BGR, left and right) and the skin colour (RGB); colours as "#rrggbb" or None.
    baseLayer: the forearm is not skin-coloured and dark (long dark base layer). boots: main colour of the foot.
    gloves only with detect_gloves: the hand end is not skin-coloured (without base layer) or a different fabric than the sleeve (with base layer). The hand is only a few
    pixels in size in the video tile and blends with grass and sleeve: gloves cannot be recognised reliably there, hence off by default (null).
    Without a skin colour none of this can be decided: then null (except boots)."""
    arm = np.mean([median_rgb(t, SLEEVE_ROWS) for t in arm_tiles], axis=0)
    hand = np.mean([median_rgb(t, HAND_ROWS) for t in arm_tiles], axis=0)
    boots = np.mean([boot_colour(t) for t in foot_tiles], axis=0)
    out = {"baseLayer": None, "gloves": None, "boots": hex_of(boots)}
    if skin_rgb is None:
        return out
    sleeve = not is_skin(arm, skin_rgb) and float(lab_of(arm)[0]) < DARK_SLEEVE
    if sleeve:
        out["baseLayer"] = neutral_dark(arm)
    if detect_gloves:
        if sleeve and float(np.linalg.norm(lab_of(hand) - lab_of(arm))) > GLOVE_DIFF and not is_skin(hand, skin_rgb):
            out["gloves"] = hex_of(hand)
        elif not sleeve and not is_skin(hand, skin_rgb):
            out["gloves"] = hex_of(hand)
    return out


def main(scene_dir, source_dir=None):
    scene_dir = Path(scene_dir)
    source_dir = Path(source_dir) if source_dir else scene_dir
    meta_path = scene_dir / "meta.json"
    meta = json.loads(meta_path.read_text())
    looks = meta["looks"]
    src = json.loads((source_dir / "meta.json").read_text())["looks"]
    atlas = cv2.imread(str(source_dir / "looks.png"))
    tile, cols = src["tile"], src["columns"]
    seg = {s["name"]: s["rect"] for s in src["segments"]}
    skins = looks.get("skin", {})
    players = looks.setdefault("kit", {}).setdefault("players", {})
    for pid, k in src["players"].items():
        if pid not in looks["players"]:
            continue
        ty, tx = (k // cols) * tile, (k % cols) * tile

        def cut(name):
            x, y, w, h = seg[name]
            return atlas[ty + y:ty + y + h, tx + x:tx + x + w]
        skin = np.array(skins[pid], np.float32) if pid in skins else None
        players.setdefault(pid, {}).update(variant_of([cut("lowerarm_l"), cut("lowerarm_r")], [cut("foot_l"), cut("foot_r")], skin))
        print(f"{pid}: {({k_: v for k_, v in players[pid].items() if k_ in ('baseLayer', 'gloves', 'boots')})}")
    atomic_write.write_json(meta_path, meta, trailing_newline=True, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--source", help="scene with the video texture (default: SCENE_DIR itself)")
    a = ap.parse_args()
    main(a.scene, a.source)
