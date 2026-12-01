#!/usr/bin/env python3
"""Have the image AI generate the team kit (shirt, shorts, socks) as a clean image of the individual garments: one sheet per team.

Why: on the players' views (tools/photo_ai.py) shirt, shorts and socks are one body in one texture, their edges run into each other (jagged hems, spongy
areas). The kit is the same for each team; it differs only by size (body measurements, in the viewer), shirt number and back lettering (printed on in the viewer) and what a player
wears in addition (base layer, gloves, boots: tools/kit_player.py). The image AI gets the four views of ONE player of the team as reference and draws a sheet with
the pieces separately on a neutral background: shirt front and back (without number), shorts front and back, socks. The sheet is the texture of the garment shells (web/app/lib/scene/garments.js).

Usage (key OPENROUTER_API_KEY from the environment or .env in the project folder):
    python tools/kit_sheet.py TEAM AI_DIR TEAMS.json --reference PLAYER --output FOLDER [--model M] [--max-cost 0.5] [--redo] [--dry-run]
    python tools/kit_sheet.py TEAM AI_DIR TEAMS.json --reference PLAYER --output FOLDER --scene web/data/SCENE     # put an existing sheet into the scene
    ... --scene web/data/SCENE --figure adult-female     # also: the body preset of the template figure this team wears (tools/template_presets.json)
AI_DIR is the folder of photo_ai.py (PLAYER/back.png, front.png, left.png, right.png), TEAMS.json the same file as there (colours per team;
`sleeves: "long"` for a team whose shirt has long sleeves: the sheet then shows them, and the import records it for the viewer).
Writes FOLDER/TEAM_kit.png and records cost in FOLDER/costs.jsonl. An existing sheet stays valid, also when the prompt or the input
changed since (it then says so): only --redo makes a new one, a paid call. `python tools/kit_sheet.py --check SHEET.png` checks a sheet
for blotches and specks (tools/kit_sheet_check.py, exit 1 when a garment fails).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import image_api as api  # noqa: E402
import photo_ai as ai  # noqa: E402
import provenance  # noqa: E402

ASPECT = "1:1"
VIEWS = ("front", "back", "left", "right")
SLEEVES = ("short", "long")


def sleeves_of(team):
    """Sleeve length of a team's shirt from its facts (`sleeves` in TEAMS.json): short unless it says long."""
    value = (team or {}).get("sleeves")
    if value is None:
        return "short"
    if value not in SLEEVES:
        raise ValueError(f"sleeves must be one of {SLEEVES}, not {value!r}")
    return value


def prompt_for(team):
    """Prompt (English) for the kit sheet of a team from its facts (colours, back lettering). The shirt number is missing on purpose: the viewer prints it on per player."""
    text = "; ".join(team.get("backText") or [])
    back_print = (f'The back of the shirt carries only the text "{text}" in small letters across the upper back, nothing else.' if text
                  else "The back of the shirt is completely plain: no number, no name, no text, no logo, no print of any kind, even if the input images show a number.")
    front = team.get("front") or "plain: no number and no text; at most a tiny club crest on the left chest"
    # long sleeves spread out to the sides: hanging down they would reach the rows in which shirt_shape reads the torso
    shirt = ("the long-sleeved shirt twice, seen from the front on the left and from the back on the right, laid flat with the sleeves "
             "stretched out to the sides at a gentle downward slant, each sleeve complete down to its cuff" if sleeves_of(team) == "long"
             else "the short-sleeved shirt twice, seen from the front on the left and from the back on the right, laid flat with the sleeves spread out")
    return "\n".join([
        "The input images are photographs of one youth football player from the front, the back and both sides.",
        "Create ONE sharp, clean product sheet of only the team's playing kit: every garment drawn separately, laid out in a tidy grid with generous empty space between the items, "
        "on a plain light grey background, evenly lit from the front, like a catalogue flat-lay. No person, no mannequin, no body, no hands, no feet, no boots, no shadows on the floor, no labels or captions.",
        f"Layout, top to bottom: (1) {shirt}; "
        "(2) the shorts twice, front on the left and back on the right; (3) the pair of socks, each sock shown fully flat and complete from the top band to the toe. "
        "Do not draw any undershirt, gloves or boots.",
        f"Kit: {team['shirt']} shirt, {team['shorts']} shorts, {team['socks']} socks. The front of the shirt is {front}. {back_print}",
        "Copy exactly from the input images: the exact colours, the collar and its trim, sleeve cuffs and stripes, hem, the shorts' waistband and side stripes, the sock bands, "
        "every logo and crest. Do not invent patterns, text or logos that are not visible in the input. Render each item crisp with clean edges.",
        "Each garment is perfectly flat and evenly lit: no folds, no wrinkles, no shading or gradients across the fabric, no specks, no labels or tags.",
        "Output only the image.",
    ])


ROWS = (("shirtFront", "shirtBack"), ("shortsFront", "shortsBack"), ("sockL", "sockR"))      # rows of the sheet, each left and right


def boxes_of(sheet, threshold=18, min_area=800):
    """Rectangles (x, y, width, height in pixels) of the pieces on the sheet: the largest connected regions against the light background, ordered by row (shirt, shorts, socks) and left/right.
    None if exactly six are not found (then the AI has drawn a different sheet)."""
    background = np.median(sheet[5:25, 5:25].reshape(-1, 3), axis=0)
    mask = (np.linalg.norm(sheet.astype(float) - background, axis=2) > threshold).astype(np.uint8)      # without closing: the sleeves of the two shirts lie close together and would merge
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    items = sorted((tuple(int(v) for v in stats[i, :4]) for i in range(1, count) if stats[i, 4] > min_area), key=lambda r: r[1])
    if len(items) != 2 * len(ROWS):
        return None
    out = {}
    for row, (left, right) in zip(ROWS, (sorted(items[i:i + 2], key=lambda r: r[0]) for i in range(0, len(items), 2))):
        out[row[0]], out[row[1]] = list(left), list(right)
    return out


def _run_around(rows, centre):
    """The contiguous range of rows (pixels) in which `centre` lies, as (first, last): isolated outliers do not count."""
    have = set(int(r) for r in rows)
    c = int(round(centre))
    if c not in have:
        c = min(have, key=lambda r: abs(r - c))
    lo = hi = c
    while lo - 1 in have:
        lo -= 1
    while hi + 1 in have:
        hi += 1
    return lo, hi


NECK_ROWS = (0.06, 0.25)    # rows of the shirt rectangle (share of its height) searched for the lower edge of the front collar
COLLAR_BAND = 0.03          # height of the collar rib above that edge (share of the rectangle height)
NECK_HALF = 0.15            # half width of the neck opening (share of the rectangle width)


def front_neckline(shirt):
    """Depth of the front neckline in the middle of the front shirt (BGR crop of its rectangle), as a share of the height: the top of the collar
    rib. Through the neck opening the inside of the back collar is seen and belongs to the silhouette, so the silhouette's top in the middle is
    the back collar, not the front neckline; the front collar ends in the lowest strong change of brightness down the middle (its seam or
    shadow). None when there is no such edge."""
    h, w = shirt.shape[:2]
    column = cv2.GaussianBlur(shirt[:, w // 2 - 3:w // 2 + 4].astype(np.float32).mean(axis=(1, 2)).reshape(-1, 1), (1, 5), 0).ravel()
    a, b = int(NECK_ROWS[0] * h), int(NECK_ROWS[1] * h)
    step = np.abs(column[a + 2:b] - column[a:b - 2])
    if not len(step) or step.max() < 6:
        return None
    lowest = int(np.nonzero(step >= 0.4 * step.max())[0].max()) + a + 1
    return {"depth": round(max(lowest / h - COLLAR_BAND, 0.0), 4), "half": NECK_HALF}


TOP_COLUMNS = 33           # columns across the torso (body edges included) at which top_profile reads the top of the silhouette
TOP_WINDOW = 2             # half width (pixels) of the window per column; its lowest top counts (shoulder line without the light outline)
RIB_ROWS = 0.08            # the collar rib is at most this high (share of the rectangle height)
RIB_RUN_GAP = 2            # rows between two strong steps that still belong to one edge (the two flanks of a seam line)
RING_SPAN = (0.05, 0.3)    # half width of the front collar ring searched (share of the rectangle width)
RING_TOP = 0.4             # the centre of the ring lies at most this share of the way from the top of the shirt down to the ring's bottom
RIB_DISTINCT = 40          # colour distance from which rib and body count as different colours (the ring fit then checks the colour outside it)
FRINGE = 2                 # pixels of the outline of a piece that are mixed with the light background (anti-aliasing)


def top_profile(mask, body, count=TOP_COLUMNS):
    """Top of the silhouette (bool, height × width of the shirt rectangle) at `count` columns evenly spread from the left to the right body
    edge (`body` from shirt_shape), as a share of the height: the shoulder line the viewer maps the top of the 3D shoulders onto (a single
    height for the whole torso put the shoulders onto the background above the drawn shoulders). Columns without silhouette take their
    neighbour's value; None when the silhouette is empty."""
    h, w = mask.shape
    tops = []
    for k in range(count):
        c = int(round((body[0] + k / (count - 1) * (body[1] - body[0])) * w))
        found = [int(np.nonzero(mask[:, j])[0].min()) for j in range(max(0, c - TOP_WINDOW), min(w, c + TOP_WINDOW + 1)) if mask[:, j].any()]
        tops.append(max(found) if found else None)
    known = [i for i, t in enumerate(tops) if t is not None]
    if not known:
        return None
    return [round(float(tops[i] if tops[i] is not None else tops[min(known, key=lambda j: abs(j - i))]) / h, 4) for i in range(count)]


def _middle_steps(shirt):
    """Colour change per row down the middle of a shirt (BGR crop): |colour(r + 1) − colour(r − 1)|, index r."""
    h, w = shirt.shape[:2]
    column = shirt[:, w // 2 - 3:w // 2 + 4].astype(np.float32).mean(axis=1)
    column = cv2.GaussianBlur(column.reshape(-1, 1, 3), (1, 5), 0).reshape(-1, 3)
    step = np.zeros(h)
    step[1:-1] = np.linalg.norm(column[2:] - column[:-2], axis=1)
    return step


def _runs(rows):
    """Runs of rows (sorted ints) where gaps of up to RIB_RUN_GAP rows do not split a run: [(first, last), ...]."""
    out = []
    for r in rows:
        if out and r - out[-1][1] <= RIB_RUN_GAP + 1:
            out[-1][1] = r
        else:
            out.append([r, r])
    return [tuple(run) for run in out]


def _ring_half(shirt, top, bottom, rib):
    """Half width (pixels) of the front collar ring: of the lower half ellipses through the middle of its bottom edge (row `bottom`,
    column w/2), the one along which the colour changes most. Where rib and body differ in colour (a white rib on green), an ellipse
    whose outside is rib coloured lies on the inner edge of the ring and does not count."""
    h, w = shirt.shape[:2]
    img = cv2.GaussianBlur(shirt.astype(np.float32), (3, 3), 0)
    grad = np.sqrt((cv2.Sobel(img, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(img, cv2.CV_32F, 0, 1) ** 2).sum(axis=2))
    cx = w / 2
    sample = shirt.astype(np.float32)
    rib_colour = np.median(sample[rib[0]:rib[1] + 1, int(cx) - 8:int(cx) + 9].reshape(-1, 3), axis=0)
    below = int(round(bottom))
    body_colour = np.median(sample[min(h - 1, below + 6):min(h, below + 20), int(cx) - 8:int(cx) + 9].reshape(-1, 3), axis=0)
    distinct = np.linalg.norm(rib_colour - body_colour) > RIB_DISTINCT
    angles = np.radians(np.linspace(15, 165, 120))
    best = (-1.0, None)
    for cy in np.arange(top, top + RING_TOP * (bottom - top) + 1):
        b = bottom - cy
        for a in np.arange(RING_SPAN[0] * w, RING_SPAN[1] * w):
            px, py = cx + a * np.cos(angles), cy + b * np.sin(angles)
            ix, iy = np.clip(px.round().astype(int), 0, w - 1), np.clip(py.round().astype(int), 0, h - 1)
            score = float(grad[iy, ix].mean())
            if distinct:
                nx, ny = b * np.cos(angles), a * np.sin(angles)
                norm = np.hypot(nx, ny)
                ox = np.clip((px + 3 * nx / norm).round().astype(int), 0, w - 1)
                oy = np.clip((py + 3 * ny / norm).round().astype(int), 0, h - 1)
                outside = sample[oy, ox]
                ribbed = np.linalg.norm(outside - rib_colour, axis=1) < 0.7 * np.linalg.norm(outside - body_colour, axis=1)
                score *= 1.0 - float(ribbed.mean())
            if score > best[0]:
                best = (score, (float(cy), float(a)))
    return best[1]


def collar_of(front, back):
    """The collar on the sheet (BGR crops of the front and back shirt rectangles), as shares of the rectangle (rows of the height,
    half width of the width): {"front": [top, bottom] rows of the front rib down the middle between its edge lines, "back": the same for the
    back rib, "height": [front, back] height of each rib with its edges (the back from the top of the shirt to the lower edge of its rib),
    "ring": [centre row, half width, bottom row] of the lower
    half ellipse that is the outer edge of the front ring (bottom: the end of the seam under it)}. The viewer lays the rib as a band along
    the neck opening of the 3D shirt and keeps the torso mapping out of the drawn ring. None when the front has no clear collar edge (a
    plain sheet)."""
    h, w = front.shape[:2]
    background = np.median(front[:3, :3].reshape(-1, 3), axis=0)
    step = _middle_steps(front)
    a, b = int(NECK_ROWS[0] * h), int(NECK_ROWS[1] * h)
    if step[a:b].max() < 6:
        return None
    lowest = _runs(np.nonzero(step[a:b] >= 0.4 * step[a:b].max())[0] + a)[-1]        # the seam or shadow under the front rib
    window = (max(1, lowest[0] - int(RIB_ROWS * h)), lowest[0] - 1)
    if window[1] <= window[0] or step[window[0]:window[1]].max() < 6:
        return None
    above = _runs(np.nonzero(step[window[0]:window[1]] >= 0.5 * step[window[0]:window[1]].max())[0] + window[0])[-1]   # the edge nearest above the seam: the top of the rib
    rib = (above[1] + 1, lowest[0] - 1) if lowest[0] - above[1] > 3 else (above[0], lowest[1])     # between the edge lines (they would draw piping along the band)
    middle = np.nonzero(np.linalg.norm(front[:, w // 2].astype(float) - background, axis=1) > 18)[0]
    top = int(middle.min()) if len(middle) else 0
    ring = _ring_half(front, top, (lowest[0] + lowest[1]) / 2, rib)
    hb = back.shape[0]
    background_b = np.median(back[:3, :3].reshape(-1, 3), axis=0)
    middle_b = np.nonzero(np.linalg.norm(back[:, back.shape[1] // 2].astype(float) - background_b, axis=1) > 18)[0]
    if not len(middle_b) or ring is None:
        return None
    top_b = int(middle_b.min())
    step_b = _middle_steps(back)
    lo, hi = top_b + 3, min(hb - 1, top_b + int(RIB_ROWS * hb))
    inside = top_b + FRINGE + 1                                                       # below the light outline
    if hi > lo and step_b[lo:hi].max() >= 6:
        edge = _runs(np.nonzero(step_b[lo:hi] >= 0.4 * step_b[lo:hi].max())[0] + lo)[-1]
        rib_b, depth_b = ((inside, edge[0] - 1) if edge[0] - 1 > inside + 1 else (top_b, edge[1])), edge[1] - top_b
    else:
        rib_b, depth_b = (inside, inside + rib[1] - rib[0]), FRINGE + 1 + rib[1] - rib[0]
    share = lambda v, size: round(float(v) / size, 4)     # noqa: E731
    return {"front": [share(rib[0], h), share(rib[1], h)], "back": [share(rib_b[0], hb), share(rib_b[1], hb)],
            "height": [share(lowest[1] - above[0], h), share(depth_b, hb)], "ring": [share(ring[0], h), share(ring[1], w), share(lowest[1], h)]}


def _fill_holes(mask):
    """The silhouette with the background regions that do not touch its surroundings filled (a pattern with background-coloured stripes)."""
    h, w = mask.shape
    padded = np.ones((h + 2, w + 2), np.uint8)      # background is 1, the frame around the sheet too
    padded[1:-1, 1:-1] = ~mask
    cv2.floodFill(padded, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 2)      # the background around the shirt becomes 2; what stays 1 is enclosed
    return mask | (padded[1:-1, 1:-1] == 1)


def shirt_shape(mask):
    """Shape of the shirt on the sheet from its silhouette (bool, height × width of the shirt rectangle), everything as a share of the rectangle (x, y):
    body = [left edge, right edge, top edge of the torso] (median over the rows 55 to 75 % of the height, or the centre column),
    sleeveS = root of the left sleeve (centre of the sleeve at the torso edge), sleeveC = centre of its cuff (outermost 6 % along the principal axis of the sleeve area),
    sleeveW = width of the sleeve perpendicular to the axis (share of the rectangle height) at the root and at the cuff (the viewer uses it to keep the mapping inside the sleeve area). None if the shirt has no sleeve."""
    h, w = mask.shape
    # per row the run of the silhouette through the middle: the cuffs of long sleeves can reach down into these rows beside the torso
    # (enclosed holes, e.g. a background-coloured stripe of the pattern, do not split the torso: they are filled first)
    solid = _fill_holes(mask)
    runs = [_run_around(np.nonzero(solid[r])[0], w / 2) for r in range(int(0.55 * h), int(0.75 * h)) if solid[r].any()]
    left = float(np.median([lo for lo, _ in runs])) / w
    right = float(np.median([hi for _, hi in runs])) / w
    col = np.nonzero(mask[:, w // 2])[0]
    top = float(col.min()) / h if len(col) else 0.0
    xs, ys = np.nonzero(mask.T)
    outer = mask[:, :max(1, int(left * w) - 2)]
    if outer.sum() < 30:
        return None
    count, labels = cv2.connectedComponents(outer.astype(np.uint8))
    oy, ox = np.nonzero(outer)
    if count > 2:      # only the sleeve: the piece with the outermost point (the torso can reach further left at the bottom than its mean)
        keep = labels == labels[oy[ox.argmin()], ox.min()]
        oy, ox = np.nonzero(keep)
    edge = np.nonzero(mask[:, max(0, int(left * w) - 3)])[0]
    if not len(edge):
        return None
    seam = _run_around(edge, np.median(edge))
    pts = np.stack([ox, oy], axis=1).astype(float)
    start = np.array([left * w, (seam[0] + seam[1]) / 2])
    # Cuff: the sleeve lies at a slant on the sheet (in the order of 30° below the horizontal), its cuff is the shorter of the two edges at the outermost corner of the sleeve outline.
    # The sleeve axis is perpendicular to it (from the root to the foot of the perpendicular on the cuff edge); an axis to the outermost point or along the principal axis of the area would be too flat or too steep,
    # and the mapping would hit the cuff only as a sliver.
    shape = np.zeros((h, w), np.uint8)
    shape[oy, ox] = 255
    contours = cv2.findContours(shape, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    contour = max(contours, key=cv2.contourArea)
    poly = cv2.approxPolyDP(contour, 0.03 * cv2.arcLength(contour, True), True)[:, 0, :].astype(float)
    if len(poly) < 3:
        return None
    k = int(poly[:, 0].argmin())
    prev, nxt = poly[k - 1], poly[(k + 1) % len(poly)]
    other = prev if np.linalg.norm(prev - poly[k]) < np.linalg.norm(nxt - poly[k]) else nxt
    edge_vec = other - poly[k]
    edge_len = float(np.linalg.norm(edge_vec))
    if edge_len < 1:
        return None
    foot = float(np.clip((start - poly[k]) @ edge_vec / edge_len ** 2, 0.0, 1.0))
    end = poly[k] + foot * edge_vec
    length = float(np.linalg.norm(end - start))
    if length < 1:
        return None
    d = (end - start) / length
    t, across = (pts - start) @ d, (pts - start) @ np.array([-d[1], d[0]])

    def width(lo, hi):
        band = across[(t >= lo * length) & (t <= hi * length)]
        return float(band.max() - band.min() + 1) / h if len(band) else float(seam[1] - seam[0] + 1) / h
    return {"body": [round(left, 4), round(right, 4), round(top, 4)], "sleeveS": [round(left, 4), round((seam[0] + seam[1]) / 2 / h, 4)],
            "sleeveC": [round(float(end[0]) / w, 4), round(float(end[1]) / h, 4)],
            "sleeveW": [round(width(0.05, 0.2), 4), round(width(0.94, 1.02), 4)]}


SHORTS_ROWS = 8


def shorts_shape(mask):
    """Outline of the shorts on the sheet (bool, height × width of their rectangle): left and right edge (share of the width) at SHORTS_ROWS evenly distributed heights (centre of the respective row group).
    The waistband is narrower than the hem; without this the shell would sample the light background next to the shorts. None if a row is empty."""
    h, w = mask.shape
    rows = []
    for k in range(SHORTS_ROWS):
        band = mask[int(h * (k + 0.25) / SHORTS_ROWS):max(int(h * (k + 0.75) / SHORTS_ROWS), int(h * (k + 0.25) / SHORTS_ROWS) + 1)]
        cols = np.nonzero(band.any(axis=0))[0]
        if not len(cols):
            return None
        rows.append([round(float(cols.min()) / w, 4), round(float(cols.max() + 1) / w, 4)])
    return rows


SOCK_LEG = 0.62     # the leg of a flat sock reaches this far down its rectangle (share of the height), the foot below; the viewer reads the sock there


def sock_shape(mask):
    """Outline of the leg of a sock on the sheet (bool, height × width of its rectangle): left and right edge (share of the width) at
    SHORTS_ROWS heights down to SOCK_LEG, as shorts_shape. The foot reaches out sideways, so the leg is narrower than the rectangle, and
    a thin sock is narrower than the half of it the viewer read before (the background beside the leg showed on the inside of the sock).
    None if a row is empty."""
    return shorts_shape(mask[:max(SHORTS_ROWS, int(round(SOCK_LEG * mask.shape[0])))])


def extend_edges(sheet, threshold=18):
    """Sheet with edges continued outwards: the light background next to each piece gets its edge colours (texture filtering and mip levels
    read a little beyond the pieces, otherwise grey would show up in the fabric). The fill starts FRINGE pixels inside the outline: one
    pixel was too little, the light fringe left was smeared outwards as light specks and streaks along shoulders and hems."""
    background = np.median(sheet[5:25, 5:25].reshape(-1, 3), axis=0)
    item = (np.linalg.norm(sheet.astype(float) - background, axis=2) > threshold).astype(np.uint8)
    size = 2 * FRINGE + 1
    item = cv2.erode(cv2.morphologyEx(item, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)), np.ones((size, size), np.uint8))
    return cv2.inpaint(sheet, (1 - item).astype(np.uint8), 12, cv2.INPAINT_TELEA)


SPECK_BRIGHT = 55            # a speck is this much brighter (brightness levels) than the fabric of the piece
SPECK_DARK = 80              # or this much darker (black label on white shorts)
SPECK_AREA = 0.008           # and at most this large (share of the piece area) and compact (filled share of the bounding rectangle, aspect ratio): label, dot, light reflection; not a stripe, cuff or collar
SPECK_FILL = 0.4
SPECK_ASPECT = 5
SPECK_ELONGATION = 2.5      # ratio of the principal axes: a diagonal stripe can look compact in the axis-aligned bounding box


def remove_specks(sheet, boxes):
    """Remove small light or dark labels from the shorts areas; prints on shirt and socks are kept."""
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
        mask = np.zeros(part.shape, np.uint8)
        for k in range(1, count):
            area, left, top, bw, bh = (stats[k, cv2.CC_STAT_AREA], stats[k, cv2.CC_STAT_LEFT], stats[k, cv2.CC_STAT_TOP],
                                       stats[k, cv2.CC_STAT_WIDTH], stats[k, cv2.CC_STAT_HEIGHT])      # not x, y: that is the name of the corner of the shorts area, which is needed below for filling
            ys, xs = np.nonzero(labels[top:top + bh, left:left + bw] == k)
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


def to_scene(sheet_path, scene_dir, team, sleeves="short"):
    """Put the kit sheet into a scene (web/data/SCENE/kit/TEAM.png with continued edges) and enter rectangles in meta.json (looks.kit.teams): the viewer shows them by default.
    sleeves: sleeve length of the shirt ("short" or "long", sleeves_of); the viewer dresses the team in the shirt of that length.
    Deterministic and free: run again on a scene (--scene) to refresh the measured shape (shoulder line, collar, sock legs) and the filled
    sheet of a sheet imported before them; the viewer falls back to estimates without them."""
    sheet = cv2.imread(str(sheet_path))
    boxes = boxes_of(sheet)
    if boxes is None:
        sys.exit(f"{sheet_path}: exactly six garments not found; generate the sheet again (--redo)")
    scene_dir = Path(scene_dir)
    (scene_dir / "kit").mkdir(exist_ok=True)
    x, y, w, h = boxes["shirtFront"]
    background = np.median(sheet[5:25, 5:25].reshape(-1, 3), axis=0)
    shape = shirt_shape(np.linalg.norm(sheet[y:y + h, x:x + w].astype(float) - background, axis=2) > 18)
    if shape is None:
        sys.exit(f"{sheet_path}: shirt shape not readable (no sleeve found); generate the sheet again (--redo)")
    neck = front_neckline(sheet[y:y + h, x:x + w])
    if neck:
        shape["neck"] = neck
    bx, by, bw, bh = boxes["shirtBack"]
    masks = {side: np.linalg.norm(sheet[ry:ry + rh, rx:rx + rw].astype(float) - background, axis=2) > 18
             for side, (rx, ry, rw, rh) in (("front", (x, y, w, h)), ("back", (bx, by, bw, bh)))}
    tops = {side: top_profile(mask, shape["body"]) for side, mask in masks.items()}
    if all(tops.values()):
        shape["top"] = tops
    collar = collar_of(sheet[y:y + h, x:x + w], sheet[by:by + bh, bx:bx + bw])
    if collar:
        shape["collar"] = collar
    for key, measure in (("shortsFront", shorts_shape), ("shortsBack", shorts_shape), ("sockL", sock_shape), ("sockR", sock_shape)):
        bx, by, bw, bh = boxes[key]
        shape[key] = measure(np.linalg.norm(sheet[by:by + bh, bx:bx + bw].astype(float) - background, axis=2) > 18)
    cv2.imwrite(str(scene_dir / "kit" / f"{team}.png"), extend_edges(remove_specks(sheet, boxes)))
    meta_path = scene_dir / "meta.json"
    meta = json.loads(meta_path.read_text())
    teams = meta.setdefault("looks", {}).setdefault("kit", {}).setdefault("teams", {})
    kept = {k: v for k, v in teams.get(team, {}).items() if k == "number"}      # the measured number print (team_text.py --number) stays
    teams[team] = {"file": f"kit/{team}.png", "size": [sheet.shape[1], sheet.shape[0]], "boxes": boxes, "shape": shape, "sleeves": sleeves, **kept}
    for e in meta.get("entities", []):      # the team's kit comes from this AI picture; not for goalkeepers and kits of their own
        if e.get("kind") == "player" and e.get("team") == team and e.get("role") != "goalkeeper" and not e.get("kit"):
            for attribute in ("shirt", "shorts", "socks", "sleeves"):
                provenance.record(meta, e["id"], attribute, "image-ai", "kit-sheet")
    atomic_write.write_json(meta_path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"{team}: kit sheet in {scene_dir / 'kit'}, {len(boxes)} rectangles in meta.json")


def check_preset(preset):
    """Exits listing the presets when `preset` is unknown."""
    import template_preset
    known = template_preset.load()["presets"]
    if preset not in known:
        sys.exit(f"unknown preset {preset}; presets: {', '.join(known)}")


def set_figure(scene_dir, team, preset):
    """Enter the body preset of the template figure for a team (teams.TEAM.figure in meta.json); exits listing the presets when it is unknown."""
    check_preset(preset)
    meta_path = Path(scene_dir) / "meta.json"
    meta = json.loads(meta_path.read_text())
    if team not in meta.get("teams", {}):
        sys.exit(f"{meta_path}: no team {team}; teams: {', '.join(meta.get('teams', {}))}")
    meta["teams"][team]["figure"] = preset
    atomic_write.write_json(meta_path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"{team}: wears the template preset {preset}")
    listing = Path(__file__).resolve().parent.parent / "web" / "models" / "player" / "presets.json"
    try:
        built = json.loads(listing.read_text()).get("built", {})
    except (OSError, ValueError):
        built = {}
    if preset not in built:
        print(f"warning: {preset} is not built (tools/template_build.py {preset}); the viewer shows the default preset until it is", file=sys.stderr)


def main(a):
    out = Path(a.output) / f"{a.team}_kit.png"
    figure = getattr(a, "figure", None)      # callers that build the arguments themselves may leave it out
    if figure and not a.scene:
        sys.exit("--figure needs --scene")
    if a.scene:
        teams_file = getattr(a, "teams", None)      # the facts of the team: sleeve length (callers that build the arguments themselves may leave it out)
        sleeves = sleeves_of(json.loads(Path(teams_file).read_text()).get(a.team)) if teams_file else "short"
        if figure:
            check_preset(figure)
            if not out.exists():      # preset only: nothing to import
                set_figure(a.scene, a.team, figure)
                print(f"kit not imported: {out} does not exist")
                return None
            result = to_scene(out, a.scene, a.team, sleeves)      # a kit sheet that is refused leaves the scene unchanged, preset included
            set_figure(a.scene, a.team, figure)
            return result
        return to_scene(out, a.scene, a.team, sleeves)
    folder = Path(a.output)
    folder.mkdir(parents=True, exist_ok=True)
    team = json.loads(Path(a.teams).read_text())[a.team]
    refs = [Path(a.ai_dir) / s / f"{v}.png" for s in a.reference for v in VIEWS if (Path(a.ai_dir) / s / f"{v}.png").exists()]
    if not refs:
        sys.exit(f"No views of {a.reference} in {a.ai_dir}")
    prompt = prompt_for(team)
    digest = hashlib.sha256((prompt + a.model + "".join(hashlib.sha256(r.read_bytes()).hexdigest() for r in refs)).encode()).hexdigest()[:16]
    meta_path = folder / f"{a.team}_kit.json"
    if out.exists() and not a.redo:
        same = meta_path.exists() and json.loads(meta_path.read_text()).get("digest") == digest
        print(f"already present ({'same input' if same else 'made from an older prompt or input; --redo for a new one, paid'}): {out}, costs nothing")
        return
    if a.dry_run:
        print(prompt)
        print(f"\nInput: {len(refs)} views; model {a.model}")
        return
    known = {m["id"]: m for m in api.image_models()}
    if a.model not in known:
        sys.exit(f"Unknown to OpenRouter: {a.model}")
    price = float((known[a.model].get("pricing") or {}).get("image") or 0)
    if price > a.max_cost:   # refuse before the paid call, not after it
        sys.exit(f"{a.model} costs {price:.3f} USD per image according to the price list, above the limit of {a.max_cost:.2f} USD (--max-cost).")
    paid = api.paid_image(folder, a.team, known[a.model], prompt, api.data_url(refs[0], api.INPUT_HEIGHT), [api.data_url(r, api.INPUT_HEIGHT) for r in refs[1:]],
                          aspect=ASPECT, kind="kit", estimate=price)
    if paid.raw is None:
        sys.exit(f"{a.team}: no kit sheet ({paid.error}); booked {paid.cost:.4f} USD")
    cost = paid.cost
    if cost > a.max_cost:
        print(f"Warning: cost {cost:.3f} USD above the limit of {a.max_cost:.2f} USD")
    atomic_write.write_bytes(out, paid.raw)
    atomic_write.write_json(meta_path, {"digest": digest, "model": a.model, "cost": cost, "inputs": [str(r) for r in refs], "prompt": prompt}, indent=1, ensure_ascii=False)
    print(f"{a.team}: ${cost:.4f} -> {out}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        import kit_sheet_check
        sys.exit(kit_sheet_check.main(sys.argv[1:]))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("team")
    ap.add_argument("ai_dir")
    ap.add_argument("teams")
    ap.add_argument("--reference", nargs="+", required=True, help="players of this team whose views serve as input")
    ap.add_argument("--output", required=True)
    ap.add_argument("--model", default=ai.MODEL)
    ap.add_argument("--max-cost", type=float, default=0.5)
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--scene", help="scene folder (web/data/SCENE): put an existing sheet there and enter rectangles in meta.json, without calling the AI")
    ap.add_argument("--figure", help="with --scene: body preset of the template figure this team wears (age, sex; tools/template_presets.json)")
    main(ap.parse_args())
