"""Small labels and light reflections removed from the shorts of a kit sheet; crests and maker's logos stay (used by tools/kit_sheet.py)."""
import cv2
import numpy as np

SPECK_BRIGHT = 55            # a speck is this much brighter (brightness levels) than the fabric of the piece
SPECK_DARK = 80              # or this much darker (black label on white shorts)
SPECK_AREA = 0.008           # and at most this large (share of the piece area) and compact (filled share of the bounding rectangle, aspect ratio): label, dot, light reflection; not a stripe, cuff or collar
SPECK_FILL = 0.4
SPECK_ASPECT = 5
PRINT_CONTRAST = 40          # everything this far (colour distance) from the fabric and
PRINT_GAP = 7                # closer together than this (pixels) is one mark; a piece that is less than PRINT_SHARE
PRINT_SHARE = 0.6            # of its mark is part of a print (crest, maker's logo), not a speck: removing such pieces left torn logos
SPECK_ELONGATION = 2.5      # ratio of the principal axes: a diagonal stripe can look compact in the axis-aligned bounding box


def remove_specks(sheet, boxes):
    """Remove small light or dark labels from the shorts areas; prints on shirt and socks are kept, and so are prints of
    several pieces or colours on the shorts."""
    grey = cv2.cvtColor(sheet, cv2.COLOR_BGR2GRAY).astype(float)
    out = sheet.copy()
    # labels sit on the shorts; small contrasts on the shirt can be a crest or print.
    for name in ("shortsFront", "shortsBack"):
        x, y, w, h = boxes[name]
        part = grey[y:y + h, x:x + w]
        item = np.linalg.norm(sheet[y:y + h, x:x + w].astype(float) - np.median(sheet[5:25, 5:25].reshape(-1, 3), axis=0), axis=2) > 18
        if item.sum() < 100:
            continue
        median = np.median(part[item])
        bright = ((part > median + SPECK_BRIGHT) | (part < median - SPECK_DARK)) & item
        count, labels, stats, _ = cv2.connectedComponentsWithStats(bright.astype(np.uint8))
        crop = sheet[y:y + h, x:x + w].astype(float)
        mark = (np.linalg.norm(crop - np.median(crop[item], axis=0), axis=2) > PRINT_CONTRAST) & item
        marks = cv2.connectedComponents(cv2.dilate((mark | bright).astype(np.uint8), np.ones((PRINT_GAP, PRINT_GAP), np.uint8)))[1]
        mark_area = np.bincount(marks[mark | bright], minlength=marks.max() + 1)
        mask = np.zeros(part.shape, np.uint8)
        for k in range(1, count):
            area, left, top, bw, bh = (stats[k, cv2.CC_STAT_AREA], stats[k, cv2.CC_STAT_LEFT], stats[k, cv2.CC_STAT_TOP],
                                       stats[k, cv2.CC_STAT_WIDTH], stats[k, cv2.CC_STAT_HEIGHT])      # not x, y: that is the name of the corner of the shorts area, which is needed below for filling
            ys, xs = np.nonzero(labels[top:top + bh, left:left + bw] == k)
            if area < PRINT_SHARE * mark_area[marks[top + ys[0], left + xs[0]]]:
                continue
            points = np.column_stack((xs, ys)).astype(float)
            centered = points - points.mean(axis=0)
            axes = np.linalg.eigvalsh(centered.T @ centered / area)
            elongation = np.sqrt(axes[1] / axes[0]) if axes[0] > 1e-8 else float("inf")
            if (area <= SPECK_AREA * item.sum() and area >= SPECK_FILL * bw * bh
                    and max(bw, bh) <= SPECK_ASPECT * min(bw, bh) and elongation <= SPECK_ELONGATION):
                mask[labels == k] = 1
        if mask.any():
            out[y:y + h, x:x + w] = cv2.inpaint(out[y:y + h, x:x + w], cv2.dilate(mask, np.ones((5, 5), np.uint8)), 4, cv2.INPAINT_TELEA)
    return out
