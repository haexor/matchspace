"""The colours of the ball, read from the video where it lies or flies free of the players.

The recording resolves the ball with about ten pixels. That is enough for its light colour, its second colour and how much of it that is, not for the
pattern. Without enough free views the page shows an ordinary ball. Tests: tests/test_figures_page.py.
"""
import numpy as np

RADIUS = 0.11                   # m
FREE = 1.1                      # m to the next player: closer, boots and socks are in the picture
SMALLEST = 5.0                  # pixels of the radius
FEWEST = 8                      # frames
LIGHT = 140                     # darkest channel of the light part
SHARE = 0.15, 0.5               # limits for the share of the second colour


def ball_pixels(picture: np.ndarray, u: float, v: float, radius: float) -> np.ndarray | None:
    """The pixels (n, 3) RGB of the ball that is expected at u, v. None when it is not found there. picture: BGR."""
    if not (radius <= u <= picture.shape[1] - radius and radius <= v <= picture.shape[0] - radius):       # a high ball leaves the picture
        return None
    top, left = max(0, int(v - 2 * radius)), max(0, int(u - 2 * radius))
    part = picture[top:int(v + 2 * radius) + 1, left:int(u + 2 * radius) + 1, ::-1].astype(float)
    light = part.min(2) > LIGHT if part.size else np.zeros((0, 0), bool)
    if light.sum() < 0.6 * radius ** 2:
        return None
    rows, columns = np.nonzero(light)
    y, x = np.mgrid[:part.shape[0], :part.shape[1]]
    grass = (part[..., 1] > part[..., 0] * 1.05) & (part[..., 1] > part[..., 2] * 1.2)
    return part[(np.hypot(y - rows.mean(), x - columns.mean()) < 0.9 * radius) & ~grass]


def colours(pixels: list[np.ndarray]) -> dict | None:
    """light and second (RGB), share of the second; None when too few frames show the ball."""
    if len(pixels) < FEWEST:
        return None
    values = np.vstack(pixels)
    light, most, least = values.min(1) > LIGHT, values.max(1), values.min(1)
    colourful = ~light & ((most - least) / np.maximum(most, 1) > 0.55) & (most > 90)
    dark = ~light & (most < 70)
    if colourful.sum() > 0.7 * dark.sum():
        found = values[colourful]
        strongest = np.argsort(found.max(1) - found.min(1))[-max(5, int(0.3 * len(found))):]
        second = found[strongest]
    else:
        second = found = values[dark]
    if not len(found) or not light.any():
        return None
    share = float(np.clip(len(found) / (len(found) + light.sum()), *SHARE))
    return {"light": np.percentile(values[light], 60, axis=0).round().tolist(), "second": np.median(second, 0).round().tolist(), "share": round(share, 2)}


def read(frames, ball: np.ndarray, camera, players: np.ndarray) -> dict | None:
    """frames: pairs of number and picture. ball (frames, 3) height of its lowest point. camera: C, W, K per frame. players (players, frames, 2)."""
    found = []
    for number, picture in frames:
        x, y, z = camera["W"][number] @ (ball[number] + [0, 0, RADIUS] - camera["C"][number])
        fx, fy, cx, cy = camera["K"][number]
        near = np.hypot(*(players[:, number] - ball[number, :2]).T)
        if not z > 1 or fx * RADIUS / z < SMALLEST or (near < FREE).any():
            continue
        pixels = ball_pixels(picture, cx + fx * x / z, cy + fy * y / z, fx * RADIUS / z)
        if pixels is not None:
            found.append(pixels)
    return colours(found)
