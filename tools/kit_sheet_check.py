#!/usr/bin/env python3
"""Flatness check of a kit sheet before it is mapped (019 US2, FR-010, research R10): blotches and specks baked into the AI picture.

    python tools/kit_sheet.py --check SHEET.png        (or python tools/kit_sheet_check.py SHEET.png)

Per garment area of the sheet (the six rectangles of kit_sheet.boxes_of) inside its silhouette (outline left out):
- blotches: the spread (standard deviation) of the local mean lightness L* over the pixels of the dominant colour, after removing the
  pixel noise with a BLOTCH_WINDOW box: folds, shading and uneven light show up here, a flat evenly lit garment stays low;
- specks: small connected groups of pixels (SPECK_AREA) that differ from their surroundings (median of SPECK_WINDOW) by more than
  SPECK_DE and lie inside the plain fabric (RING px around them of the dominant colour), per 10 000 pixels of the garment; stripes,
  crests and lettering are larger or longer, and the edges of trims and cuffs are not surrounded by the fabric: neither counts.
Prints one line per garment and exits 1 when one fails (the sheet then needs a new one: kit_sheet.py --redo, a paid call that the owner
decides, plan with --dry-run). Only reads the sheet: AI pictures are used unchanged. Tests: tests/test_kit_sheet_check.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import fidelity_measure as fm  # noqa: E402

BACKGROUND_DE = 18       # colour distance (RGB) of a garment pixel from the sheet's background (kit_sheet.boxes_of)
OUTLINE = 4              # px of the outline left out (anti-aliasing, the light rim)
DOMINANT_DE = 12.0       # ΔE00 from the garment's median colour: pixels of its dominant colour
BLOTCH_WINDOW = 15       # px: local mean of L*
BLOTCH_L = 3.0           # largest spread of the local mean L* inside the dominant colour
SPECK_WINDOW = 9         # px: median of the surroundings
SPECK_DE = 15.0          # ΔE00 from the surroundings
SPECK_AREA = (2, 40)     # px: size of a speck
SPECKS = 2.0             # most specks per 10 000 garment pixels
RING = 3                 # px around a speck that must be of the dominant colour …
RING_DOMINANT = 0.9      # … in this share (a speck lies inside the plain fabric; the edges of trims, cuffs and stripes do not count)


def garment_mask(crop, background):
    mask = (np.linalg.norm(crop.astype(float) - background, axis=2) > BACKGROUND_DE).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if count < 2:
        return np.zeros(mask.shape, bool)
    largest = 1 + int(np.argmax(stats[1:, 4]))
    piece = (labels == largest).astype(np.uint8)
    return cv2.erode(piece, np.ones((2 * OUTLINE + 1, 2 * OUTLINE + 1), np.uint8)) > 0


def flatness(crop, mask) -> dict:
    """{blotch, specks, pixels} of one garment (BGR crop, bool mask of its inside)."""
    pixels = int(mask.sum())
    if pixels < 100:
        return {"blotch": None, "specks": None, "pixels": pixels}
    lab = cv2.cvtColor(crop.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    dominant = mask & (fm.ciede2000(lab, np.median(lab[mask], axis=0)) < DOMINANT_DE)
    weight = cv2.boxFilter(dominant.astype(np.float32), -1, (BLOTCH_WINDOW, BLOTCH_WINDOW), normalize=True)
    local = cv2.boxFilter(np.where(dominant, lab[..., 0], 0).astype(np.float32), -1, (BLOTCH_WINDOW, BLOTCH_WINDOW), normalize=True)
    inner = dominant & (weight > 0.5)       # windows mostly of the dominant colour: edges to stripes and logos do not count
    blotch = float(np.std((local / np.maximum(weight, 1e-6))[inner])) if inner.sum() > 50 else 0.0
    around = cv2.cvtColor(cv2.medianBlur(crop, SPECK_WINDOW).astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    odd = (mask & (fm.ciede2000(lab, around) > SPECK_DE)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(odd, connectivity=8)
    specks = 0
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if not SPECK_AREA[0] <= area <= SPECK_AREA[1]:
            continue
        y0, y1, x0, x1 = max(0, y - RING), y + h + RING, max(0, x - RING), x + w + RING
        comp = (labels[y0:y1, x0:x1] == i).astype(np.uint8)
        ring = (cv2.dilate(comp, np.ones((2 * RING + 1, 2 * RING + 1), np.uint8)) > 0) & (comp == 0)
        if dominant[y0:y1, x0:x1][ring].mean() >= RING_DOMINANT:     # inside the plain fabric, not on the edge of a trim or stripe
            specks += 1
    return {"blotch": round(blotch, 2), "specks": round(1e4 * specks / pixels, 2), "pixels": pixels}


def check(sheet) -> dict | None:
    """{garment: {blotch, specks, pixels, ok}} of a sheet (BGR), None when the six garments are not found."""
    import kit_sheet
    boxes = kit_sheet.boxes_of(sheet)
    if boxes is None:
        return None
    background = np.median(sheet[5:25, 5:25].reshape(-1, 3), axis=0)
    out = {}
    for name, (x, y, w, h) in boxes.items():
        crop = sheet[y:y + h, x:x + w]
        r = flatness(crop, garment_mask(crop, background))
        r["ok"] = r["blotch"] is not None and r["blotch"] <= BLOTCH_L and r["specks"] <= SPECKS
        out[name] = r
    return out


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--check":
        argv = argv[1:]
    if len(argv) != 1:
        print("usage: python tools/kit_sheet.py --check SHEET.png", file=sys.stderr)
        return 2
    sheet = cv2.imread(argv[0], cv2.IMREAD_COLOR)
    if sheet is None:
        print(f"{argv[0]}: not readable", file=sys.stderr)
        return 2
    result = check(sheet)
    if result is None:
        print(f"{argv[0]}: the six garments are not found (another layout): fails")
        return 1
    for name, r in result.items():
        print(f"{name:12s} blotch {r['blotch']} (≤ {BLOTCH_L})  specks {r['specks']} per 10k px (≤ {SPECKS})  {'ok' if r['ok'] else 'FAILS'}")
    return 0 if all(r["ok"] for r in result.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
