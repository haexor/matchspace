"""Local follow-up search for the ball in the gaps of the ball track.

The search over the whole lens image (tools/veo_ball.py) often misses the ball: half hidden at the foot, in front of players,
blurred in flight. In a small crop around the expected spot, however, the same detector often does find it
(sample of 80 gap frames: half, all visibly the real ball). Therefore, starting from every found frame, the search continues
frame by frame: expected spot from neighbours (midpoint between two finds or last velocity),
crop there, the nearest hit within a search radius counts. Round by round the finds grow into the gaps.

Own measurements only, no Veo data. What is found this way carries the identifier 3 in `source` (see veo_ball.py).
"""
import numpy as np

import veo_camera

CROP = 130              # pixels: half the edge length of the crop
CONF = 0.05             # lower threshold than the search over the whole frame: the location is already known here
BASE_RADIUS = 30.0      # pixels search radius directly at a find
GROW_RADIUS = 10.0      # pixels more per frame of distance from the nearest find
MAX_RADIUS = 120.0
SPAN = 60               # frames: how far the midpoint between two finds may reach
REACH = 8               # frames per round into the gap
ROUNDS = 8
AVOID_PX = 6.0          # pixels: this close to a fixed spot (marking, spare ball) a hit does not count
VEL_FRAMES = 3          # velocity from finds at most this far before


def anchors(known: np.ndarray, f: int) -> tuple:
    """Nearest find before and after frame f (or None)."""
    before = np.flatnonzero(known[:f])
    after = np.flatnonzero(known[f + 1:])
    return (int(before[-1]) if len(before) else None, int(after[0]) + f + 1 if len(after) else None)


def expected(pix: np.ndarray, known: np.ndarray, f: int):
    """Expected spot (lens, u, v) and search radius for gap frame f; None if there is nothing usable nearby."""
    a, b = anchors(known, f)
    near = [x for x in (a, b) if x is not None and abs(x - f) <= REACH]
    if not near:
        return None
    dist = min(abs(x - f) for x in near)
    radius = min(MAX_RADIUS, BASE_RADIUS + GROW_RADIUS * dist)
    if a is not None and b is not None and b - a <= SPAN and pix[a, 0] == pix[b, 0]:
        t = (f - a) / (b - a)
        return int(pix[a, 0]), *(pix[a, 1:] * (1 - t) + pix[b, 1:] * t), radius
    x = a if (a is not None and (b is None or f - a <= b - f)) else b
    lens, p = int(pix[x, 0]), pix[x, 1:].copy()
    step = 1 if x == a else -1   # velocity from the find before (or after), away from the edge of the gap
    y = next((x - step * k for k in range(1, VEL_FRAMES + 1) if 0 <= x - step * k < len(known) and known[x - step * k]), None)   # nearest find within VEL_FRAMES
    if y is not None and pix[y, 0] == lens:
        p = p + (pix[x, 1:] - pix[y, 1:]) * (f - x) / (x - y)
    return lens, float(p[0]), float(p[1]), radius


def crop_box(u: float, v: float, width: int, height: int) -> tuple:
    """Crop (x0, y0) with edge length 2*CROP, shifted into the lens image."""
    return int(np.clip(u - CROP, 0, max(0, width - 2 * CROP))), int(np.clip(v - CROP, 0, max(0, height - 2 * CROP)))


def pick(hits: list, u: float, v: float, radius: float, avoid=(), lens=0):
    """Hit (u, v, confidence) nearest to the expected spot within the radius; hits on fixed spots (avoid:
    (lens, u, v)) do not count."""
    best = None
    for hu, hv, conf in hits:
        if any(a[0] == lens and abs(a[1] - hu) <= AVOID_PX and abs(a[2] - hv) <= AVOID_PX for a in avoid):
            continue
        d = float(np.hypot(hu - u, hv - v))
        if d <= radius and (best is None or d < best[0]):
            best = (d, hu, hv, conf)
    return None if best is None else best[1:]


def search_round(pix, known, width, height):
    """For each gap frame near a find: (frame, lens, u, v, radius, x0, y0)."""
    todo = []
    for f in np.flatnonzero(~known):
        e = expected(pix, known, int(f))
        if e is None:
            continue
        lens, u, v, radius = e
        x0, y0 = crop_box(u, v, width, height)
        todo.append((int(f), lens, u, v, radius, x0, y0))
    return todo


def fill(cut_crops, detect_crops, pix: np.ndarray, width: int = veo_camera.LENS_SIZE[0], height: int = veo_camera.LENS_SIZE[1], rounds: int = ROUNDS,
         avoid=()) -> np.ndarray:
    """Fills gaps of pix (n, 3 = lens, u, v; NaN = no find) by local search.
    cut_crops(todo) -> crops (edge length 2*CROP) for the entries (frame, lens, ..., x0, y0) of todo;
    avoid: fixed spots (lens, u, v), or a function frame -> such spots for a moving camera;
    detect_crops(crops) -> per crop hits [(u, v, confidence)] in its coordinates.
    Returns: mask of the newly found frames; pix is filled in place."""
    known = ~np.isnan(pix[:, 0])
    added = np.zeros(len(pix), bool)
    for _ in range(rounds):
        todo = search_round(pix, known, width, height)
        if not todo:
            break
        found = 0
        for (f, lens, u, v, radius, x0, y0), hits in zip(todo, detect_crops(cut_crops(todo))):
            got = pick([(hu + x0, hv + y0, c) for hu, hv, c in hits], u, v, radius, avoid(f) if callable(avoid) else avoid, lens)
            if got is not None:
                pix[f] = (lens, got[0], got[1])
                known[f] = added[f] = True
                found += 1
        if not found:
            break
    return added
