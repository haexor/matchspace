#!/usr/bin/env python3
"""Prepare the players' video texture: remove the print blob, clean the boots, enlarge the atlas.

The video texture (tools/veo_looks.py) has only 64 × 64 texels per player for the whole torso; the print on the back is about 20 pixels wide
in the video and becomes a smeared blob with smear streaks there. The viewer prints the shirt number itself, sharp, onto the shirt (web/app/lib/scene/avatar.js,
where the number is known). The smeared blob gets in the way behind it. Here:
 1. The blob of the shirt number (and whatever print is smeared beneath it) is covered with the surrounding shirt colour, but only for players with a
    known number: With an unknown number the blob at least shows that something is printed there. Small lettering (club, sponsor) cannot be read from
    so few pixels and is not invented; its smear streak disappears with it.
 2. The foot tile is repainted in the boot colour (tools/boot_look.py): no mosaic of boot, sock and grass.
 3. The atlas is enlarged, body part by body part and wrapping horizontally (no edge at the seam): fewer stair steps, not more information.

Usage (after tools/veo_looks.py):
    .venv/bin/python tools/looks_clean.py SCENE_DIR [--factor 4]
Rewrites looks.png at a higher resolution and adjusts meta.looks (tile, rectangles; entry "cleaned"). Aborts if it has already run.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import boot_look  # noqa: E402

TORSO = "torso"
ROWS = (0.2, 0.9)             # fraction of the tile height in which print is searched for
COLS = (0.30, 0.70)           # fraction of the tile width around the back (the seam lies in the middle after rolling)
MIN_DELTA = 35.0              # brightness difference to the shirt from which a texel counts as print
SMEAR = 0.6                   # smear streak and halo: already from this fraction of MIN_DELTA
MIN_PIXELS = 12               # smallest blob that counts as a number


def luminance(img):
    return img[..., 0] * 0.114 + img[..., 1] * 0.587 + img[..., 2] * 0.299   # BGR


def print_mask(torso):
    """Print on the back in the torso tile (h, w, 3 BGR): mask (h, w) in texels of the rolled tile (seam in the middle) or None if no
    blob of at least MIN_PIXELS texels is visible. Light print on a dark shirt or vice versa."""
    h, w = torso.shape[:2]
    lum = luminance(np.roll(torso.astype(float), w // 2, axis=1))
    r0, r1, c0, c1 = int(ROWS[0] * h), int(ROWS[1] * h), int(COLS[0] * w), int(COLS[1] * w)
    shirt = float(np.median(lum[r0:r1]))
    diff = lum[r0:r1, c0:c1] - shirt
    sign = 1.0 if diff.max() >= -diff.min() else -1.0
    strong = (sign * diff) >= max(MIN_DELTA, 0.45 * float((sign * diff).max()))
    if int(strong.sum()) < MIN_PIXELS:
        return None
    mask = np.zeros((h, w), bool)
    mask[r0:r1, c0:c1] = (sign * diff) >= SMEAR * MIN_DELTA
    return mask


def erase(torso_hi, mask, factor, grow=2):
    """Cover the mask (texels of the small rolled tile) including its halo in the enlarged, rolled tile (h, w, 3 float) with the surrounding shirt colour."""
    big = cv2.resize(mask.astype(np.uint8), (torso_hi.shape[1], torso_hi.shape[0]), interpolation=cv2.INTER_NEAREST)
    area = cv2.dilate(big, np.ones((2 * grow * factor + 1,) * 2, np.uint8)) > 0
    ring = (cv2.dilate(big, np.ones((4 * grow * factor + 1,) * 2, np.uint8)) > 0) & ~area
    if not ring.any():
        return torso_hi
    shirt = np.median(torso_hi[ring], axis=0)
    soft = cv2.GaussianBlur(area.astype(np.float32), (0, 0), factor)[..., None]
    return torso_hi * (1 - soft) + shirt * soft


def clean_back(torso_hi, torso_lo, factor):
    """Remove the back print from the enlarged torso tile. Returns (tile, True) or (unchanged, False) if no blob was visible."""
    mask = print_mask(torso_lo)
    if mask is None:
        return torso_hi, False
    w = torso_hi.shape[1]
    out = erase(np.roll(torso_hi.astype(float), w // 2, axis=1), mask, factor)
    return np.clip(np.roll(out, -(w // 2), axis=1), 0, 255).astype(np.uint8), True


def upscale_atlas(atlas, tile, columns, segments, factor):
    """Atlas (H, W, 3) with tiles tile × tile: enlarge each body part on its own, wrapping horizontally (the parts are cylinders: seam without an edge)."""
    rows = atlas.shape[0] // tile
    out = np.zeros((rows * tile * factor, columns * tile * factor, 3), atlas.dtype)
    pad = 2
    for k in range(rows * columns):
        ty, tx = divmod(k, columns)
        for s in segments:
            x, y, w, h = s["rect"]
            part = atlas[ty * tile + y: ty * tile + y + h, tx * tile + x: tx * tile + x + w]
            wrapped = np.concatenate([part[:, -pad:], part, part[:, :pad]], axis=1)
            big = cv2.resize(wrapped, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)[:, pad * factor:(pad + w) * factor]
            out[(ty * tile + y) * factor:(ty * tile + y + h) * factor, (tx * tile + x) * factor:(tx * tile + x + w) * factor] = big
    return out


def clean_boots(atlas, tile, columns, segments, count):
    """Repaint the foot tiles of all players and teams in a clean boot colour (tools/boot_look.py); returns: number of changed tiles."""
    rect = {s["name"]: s["rect"] for s in segments}
    changed = 0
    for k in range(count):
        r, c = divmod(k, columns)

        def part(name):
            x, y, w, h = rect[name]
            return (slice(r * tile + y, r * tile + y + h), slice(c * tile + x, c * tile + x + w))
        sock = np.median(atlas[part("calf_l")].reshape(-1, 3), axis=0)
        colour = boot_look.shared_colour(atlas[part("foot_l")], atlas[part("foot_r")], sock)
        for name in ("foot_l", "foot_r"):
            area = atlas[part(name)]
            new = boot_look.clean_foot(area, sock, colour)
            if not np.array_equal(new, area):
                atlas[part(name)] = new
                changed += 1
    return changed


def main(scene_dir, factor, keep_print=False):
    scene_dir = Path(scene_dir)
    meta = json.loads((scene_dir / "meta.json").read_text())
    looks = meta.get("looks")
    if not looks:
        raise SystemExit("no video texture in the scene (run tools/veo_looks.py first)")
    if looks.get("cleaned"):
        raise SystemExit("already prepared; rebuild the scene (tools/veo_scene.py), then run this tool")
    tile, columns, segments = looks["tile"], looks["columns"], looks["segments"]
    atlas = cv2.imread(str(scene_dir / looks["file"]))
    count = max([*looks["players"].values(), *looks.get("teams", {}).values()], default=-1) + 1
    boots = clean_boots(atlas, tile, columns, segments, count)
    big = upscale_atlas(atlas, tile, columns, segments, factor)
    tx, ty, tw, th = next(s for s in segments if s["name"] == TORSO)["rect"]
    entities = {e["id"]: e for e in meta["entities"]}
    erased = []
    for pid, k in looks["players"].items():
        if keep_print or entities.get(pid, {}).get("number") is None:
            continue
        r, c = divmod(k, columns)
        lo = atlas[r * tile + ty: r * tile + ty + th, c * tile + tx: c * tile + tx + tw]
        y0, x0 = (r * tile + ty) * factor, (c * tile + tx) * factor
        new, found = clean_back(big[y0: y0 + th * factor, x0: x0 + tw * factor], lo, factor)
        if found:
            big[y0: y0 + th * factor, x0: x0 + tw * factor] = new
            erased.append(pid)
    cv2.imwrite(str(scene_dir / looks["file"]), big)
    looks["tile"] = tile * factor
    for s in segments:
        s["rect"] = [v * factor for v in s["rect"]]
    looks["cleaned"] = {"factor": factor, "numberBlobErased": erased, "boots": boots, "printKept": keep_print}
    atomic_write.write_json(scene_dir / "meta.json", meta, ensure_ascii=False, indent=1)
    print(f"Atlas {atlas.shape[1]}x{atlas.shape[0]} -> {big.shape[1]}x{big.shape[0]}; boot tiles repainted: {boots}; number blob removed: {', '.join(erased) or 'none'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--factor", type=int, default=4)
    ap.add_argument("--keep-print", action="store_true",
                    help="do not cover the back print (number, lettering): for sharp view textures (veo_looks.py --views), in which it is legible; "
                         "the viewer then prints no number of its own (meta.looks.cleaned.printKept)")
    a = ap.parse_args()
    main(a.scene, a.factor, a.keep_print)
