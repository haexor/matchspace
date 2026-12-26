"""The ground picture of the page: the one of the scene without its flaws, as bright as in the video.

The picture (tools/veo_ground.py) is a median over the clip, sharpened. Seen from near it shows what nobody notices from the stand: dark seams beside
the lines, and spectators at the railing who lie on the grass beside the touchline as streaks. Its light is the light of the match on average, not of
this clip. Arrays are BGR as OpenCV reads them. Tests: tests/test_figures_ground.py.
"""
import cv2
import numpy as np

LINE = 110                      # darkest channel from which a pixel belongs to a line
LINE_SOFTENED = 0.84            # sharpening made the lines whiter than the video shows them
GREEN = 1.25                    # so much more green than red and blue has grass
VERGE_KEPT = 0.35               # m beside the touchline that are never touched
OUTLIER = 40                    # grey levels a pixel may differ from its neighbourhood
SMEAR = 2.5, 0.3                # m along and across the touchline from which the grass over a streak is taken
EDGE_ROWS = 8                   # rows at the lower edge that the sharpening spoiled
LIGHT_LIMITS = 0.5, 1.5
LIGHT_FRAMES = 12


def line_mask(picture: np.ndarray) -> np.ndarray:
    return ((picture.min(2) > LINE) & ~is_grass(picture)).astype(np.uint8)          # grass in bright sun is no line


def is_grass(picture: np.ndarray, more: float = GREEN) -> np.ndarray:
    blue, green, red = picture[..., 0], picture[..., 1], picture[..., 2]
    return (green > red * more) & (green > blue * more)


def without_seams(picture: np.ndarray) -> np.ndarray:
    """The dark seams beside the lines take the colour of the grass around them."""
    lines, height, width = line_mask(picture), *picture.shape[:2]
    beside = cv2.dilate(lines, np.ones((23, 23), np.uint8)) - cv2.dilate(lines, np.ones((3, 3), np.uint8)) > 0
    small = cv2.resize(picture, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA).clip(0, 255).astype(np.uint8)
    around = cv2.resize(cv2.medianBlur(small, 31), (width, height)).astype(np.float32)
    seam = beside & (picture.sum(2) < around.sum(2))
    result = np.where(seam[..., None], around, picture)
    result[-EDGE_ROWS:] = result[-2 * EDGE_ROWS:-EDGE_ROWS]
    return result


def clean_verge(picture: np.ndarray, margin: dict, length: float) -> np.ndarray:
    """What is no grass between the near touchline and the edge of the picture is replaced by the grass beside it."""
    scale = picture.shape[1] / (length + margin["left"] + margin["right"])
    first = int(picture.shape[0] - (margin["near"] - VERGE_KEPT) * scale)
    strip = picture[first:]
    grass = is_grass(strip)
    if not strip.size or not grass.any():
        return picture
    usual = np.median(strip[grass], 0)
    smooth = cv2.GaussianBlur(cv2.medianBlur(strip.clip(0, 255).astype(np.uint8), 5), (0, 0), 1)
    bad = ~grass | (np.abs(strip - smooth).max(2) > OUTLIER) | (strip[..., 1] < 0.45 * usual[1])
    beyond = np.ones(bad.shape[1], bool)                         # behind the goal lines the picture shows other things than grass
    beyond[int(margin["left"] * scale):int(bad.shape[1] - margin["right"] * scale)] = False
    bad[:, beyond] = False
    bad = cv2.dilate(bad.astype(np.uint8), np.ones((9, 25), np.uint8)) > 0
    bad[:, beyond] = False

    def spread(values: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur(values, (0, 0), sigmaX=scale * SMEAR[0], sigmaY=scale * SMEAR[1], borderType=cv2.BORDER_REPLICATE)
    good = (~bad).astype(np.float32)
    weight = spread(good)[..., None]
    fill = np.where(weight > 1e-3, spread(strip * good[..., None]) / np.maximum(weight, 1e-4), usual)
    mix = np.maximum(cv2.GaussianBlur(bad.astype(np.float32), (0, 0), 2), bad)[..., None]
    return np.concatenate([picture[:first], strip * (1 - mix) + fill * mix]).astype(np.float32)


def in_light(picture: np.ndarray, light: float) -> np.ndarray:
    """The grass `light` times as bright. The lines are white in every light and only get softer."""
    lines = cv2.GaussianBlur(cv2.dilate(line_mask(picture), np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 1)[..., None]
    return picture * (lines * LINE_SOFTENED + (1 - lines) * light)


def light_of_the_clip(picture: np.ndarray, pitch: dict, frames, camera) -> float:
    """How much brighter the grass is in the video than in the picture, at the same places.

    frames: pairs of frame number and picture of the camera `camera` (the fields of tvcam.npz)."""
    margin = pitch["texture"]["margin"]
    scale = picture.shape[1] / (pitch["length"] + margin["left"] + margin["right"])
    x, y = np.meshgrid(np.arange(-pitch["length"] / 2 + 1, pitch["length"] / 2 - 1, 0.25), np.arange(-pitch["width"] / 2 + 1, pitch["width"] / 2 - 1, 0.25))
    x, y = x.ravel(), y.ravel()
    column = ((x + pitch["length"] / 2 + margin["left"]) * scale).astype(int)
    row = ((pitch["width"] / 2 + margin["far"] - y) * scale).astype(int)
    ours = cv2.blur(picture, (7, 7))[row.clip(0, picture.shape[0] - 1), column.clip(0, picture.shape[1] - 1)]
    readings = []
    for number, frame in frames:
        seen = (np.column_stack([x, y, 0 * x]) - camera["C"][number]) @ camera["W"][number].T
        front = np.flatnonzero(seen[:, 2] > 1)
        fx, fy, cx, cy = camera["K"][number]
        u = (fx * seen[front, 0] / seen[front, 2] + cx).round().astype(int)
        v = (fy * seen[front, 1] / seen[front, 2] + cy).round().astype(int)
        inside = (u >= 0) & (v >= 0) & (u < frame.shape[1]) & (v < frame.shape[0])
        theirs, mine = frame[v[inside], u[inside]].astype(float), ours[front[inside]]
        both = is_grass(theirs, 1.15) & is_grass(mine, 1.15)
        if both.sum() > 200:
            readings.append(np.median(theirs[both][:, 1]) / np.median(mine[both][:, 1]))
    return float(np.clip(np.median(readings), *LIGHT_LIMITS)) if readings else 1.0
