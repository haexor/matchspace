"""What the page shows around the pitch on the side of the camera: the ground in front of the railing and the walls left and right of it.

The ground (tools/veo_ground.py) ends at the railing. Beyond it the panorama is seen at a steep angle, and whatever stands upright (spectators, bars)
would lie on the ground as long streaks. Paving and grass look the same all along the touchline, so every row is taken from the cleanest stretch near
the camera and repeated. The wall behind the camera was never filmed: the one of the far side is shown there once more.
Arrays are BGR as OpenCV reads them. Tests: tests/test_figures_surroundings.py.
"""
from dataclasses import dataclass

import cv2
import numpy as np

import veo_backdrop
import veo_camera

SCALE = 28                      # pixels per metre
DEPTH = 21.0                    # m of ground behind the railing
SEEN_DEPTH = 14.0               # m of it that are looked for in the video
SEEN_WIDTH = 24.0               # m to each side of the camera
STRETCH = 5.0                   # m: width of the stretch that is repeated
SPOTTED = 0.02                  # share of paving hidden by people from which another scene is asked
FEW = 0.01                      # another scene has to be cleaner by this
RAILING = 1.3                   # m behind the edge where bars of the railing are drawn over the ground
SKY = np.array([235.0, 225.0, 215.0])


def metres(length: float) -> int:
    return int(length * SCALE)


@dataclass
class Ground:
    """The ground behind the railing as the panorama shows it, seen from above. Rows go away from the pitch."""

    colour: np.ndarray           # (rows, columns, 3)
    seen: np.ndarray             # (rows, columns)
    left: float                  # m, x of the first column

    @property
    def usual(self) -> np.ndarray:
        """Median colour of each row (rows, 3), NaN where little of it is seen."""
        return np.array([np.median(row[seen], 0) if seen.mean() > 0.2 else np.full(3, np.nan) for row, seen in zip(self.colour, self.seen)])


def look_down(camera: dict, background: np.ndarray, edge: float) -> Ground:
    """edge: y where the ground of the scene ends."""
    x, y = np.meshgrid(np.arange(-SEEN_WIDTH, SEEN_WIDTH, 1 / SCALE), np.arange(edge, edge - SEEN_DEPTH, -1 / SCALE))
    colour, weight = veo_backdrop.from_lenses(camera, background, np.column_stack([x.ravel(), y.ravel(), np.zeros(x.size)]))
    return Ground(colour.reshape(*x.shape, 3), weight.reshape(x.shape) > 0, -SEEN_WIDTH)


def paving_ends(usual: np.ndarray) -> int:
    """First row from which on everything is grass."""
    green = (usual[:, 1] > usual[:, 2] * 1.2) & (usual[:, 1] > usual[:, 0] * 1.2)
    for row in range(metres(1.5), len(usual) - metres(2)):
        if green[row:row + metres(2)].mean() > 0.95:
            return row
    return len(usual)


def cleanest(ground: Ground, first: int, last: int) -> np.ndarray:
    """The stretch of the rows first to last that is seen completely and differs least from the usual colour of its rows."""
    colour, seen, width = ground.colour[first:last], ground.seen[first:last], metres(STRETCH)
    off = np.nan_to_num(np.abs(colour - ground.usual[first:last, None]).mean(2))       # a hardly seen row has no usual colour: it counts as unseen below

    def cost(start: int) -> float:
        part = slice(start, start + width)
        return 3 * (off[:, part] > 45).mean() + off[:, part].mean() / 60 + 6 * (1 - seen[:, part].mean()) + abs(ground.left + start / SCALE + STRETCH / 2) / 80
    start = min(range(0, colour.shape[1] - width, SCALE // 4), key=cost)
    part, hidden = colour[:, start:start + width].copy(), (~seen[:, start:start + width]).astype(np.uint8)
    return cv2.inpaint(part.clip(0, 255).astype(np.uint8), hidden, 5, cv2.INPAINT_TELEA).astype(np.float32) if hidden.any() else part


def paving(ground: Ground) -> tuple[np.ndarray, float]:
    """The cleanest stretch of paving, ready to be repeated, and how much of it is covered by spots as large as a person's streak."""
    end = paving_ends(ground.usual)
    part = cleanest(ground, 0, end)
    usual = np.median(part[metres(1.5):metres(3.5)].reshape(-1, 3), 0)
    off = np.abs(cv2.blur(part, (1, 5)).mean(1) - usual).mean(1)
    other = np.flatnonzero(off[metres(2):] > 22)
    clean = max(metres(3), (other[0] + metres(2) if len(other) else end) - 3)
    if clean < end:                                  # a fence or boards at the end: the paving before them goes on
        part = np.vstack([part[:clean], part[clean - 1 - np.arange(end - clean) % (clean // 2)]])
    rail = slice(4, metres(RAILING))
    part[rail] = np.median([np.roll(part[rail], shift, 1) for shift in range(-9, 10, 3)], 0)
    light = cv2.GaussianBlur(part, (0, 0), 0.15 * SCALE).mean(2)[rail.stop:]
    return part, float((np.abs(light - np.median(light, 1).mean()) > 28).mean()) if light.size else 0.0


def repeated(part: np.ndarray, width: int, overlap: int = SCALE) -> np.ndarray:
    """`part` side by side with soft seams until `width` is full."""
    height, own = part.shape[:2]
    total, weight = np.zeros((height, width + own, 3), np.float32), np.zeros((1, width + own, 1), np.float32)
    rise = np.minimum(1, np.minimum(np.arange(own) + 1, own - np.arange(own)) / overlap)[None, :, None].astype(np.float32)
    for x in range(0, width, own - overlap):
        total[:, x:x + own] += part * rise
        weight[:, x:x + own] += rise
    return (total / np.maximum(weight, 1e-6))[:, :width]


def grass(ground: Ground, start: int) -> np.ndarray:
    """An even piece of the grass behind the paving."""
    part = cleanest(ground, start, start + metres(3))
    usual = np.median(part.reshape(-1, 3), 0)
    part = part - np.median(part, 1, keepdims=True)
    part = part - cv2.GaussianBlur(part, (0, 0), SCALE) + usual
    part = np.where(np.abs(part - usual).max(2, keepdims=True) > 40, usual, part).astype(np.float32)
    return np.vstack([part, part[::-1]])


def near_ground(ground: Ground, width: float, others) -> np.ndarray:
    """Picture of the ground from the railing DEPTH metres back.

    others: grounds of other scenes of the same camera, asked for only when people hide the paving in this one."""
    usual, end = ground.usual, paving_ends(ground.usual)
    part, spots = paving(ground)
    if spots > SPOTTED:
        for other in others:
            theirs, theirs_spots = paving(other)
            if theirs_spots < spots - FEW and len(theirs) >= end:
                gain = np.nanmedian(usual[:end] / np.maximum(other.usual[:end], 1), 0)
                part, spots = (theirs[:end] * np.clip(gain, 0.6, 1.6)).clip(0, 255).astype(np.float32), theirs_spots
    columns, rows = metres(width), metres(DEPTH)
    picture = np.zeros((rows, columns, 3), np.float32)
    picture[:end] = repeated(part, columns)[:rows]
    if end < rows:
        start = min(end + metres(1.2), len(usual) - metres(3))
        strip = repeated(grass(ground, start), columns)
        picture[end:] = strip[np.arange(rows - end) % len(strip)]
        edge = slice(end - 3, end + 4)
        picture[edge] = cv2.GaussianBlur(picture, (1, 7), 2)[edge]
    return picture


def side_wall(camera: dict, background: np.ndarray, start: tuple, end: tuple, sky: np.ndarray, seen_at_end: bool) -> tuple[np.ndarray, float]:
    """A wall beside the camera and its height. The panorama shows only the part next to the pitch, which is mirrored for the rest.
    seen_at_end: the pitch is at the end of the wall, not at its start."""
    picture, height = veo_backdrop.wall_image(camera, background, start, end, sky)
    picture = picture if seen_at_end else picture[:, ::-1]
    width = picture.shape[1]
    complete = (picture[int(0.75 * len(picture)):, :, 3] > 200).mean(0) > 0.97
    first = min(int(np.argmax(complete)) + int(0.12 * width), width - 1)
    piece = picture[:, first:]
    row = piece
    while row.shape[1] < width:
        row = np.hstack([row[:, ::-1], piece]) if row is piece else np.hstack([piece, row])
    row = row[:, -width:]
    return np.ascontiguousarray(row if seen_at_end else row[:, ::-1]), height


def hide_goal(picture: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The page draws the goal itself. Where it stood in the picture of the wall, what is beside it goes on. mask: where the goal is."""
    if not mask.any():
        return picture
    rows, columns = np.nonzero(mask)
    width = picture.shape[1]
    left, right, top = max(0, columns.min() - 3), min(width, columns.max() + 4), max(0, rows.min() - 6)
    lower, own = picture[top:].astype(np.float32), right - left

    def cost(shift: int) -> float:
        piece = lower[:, left + shift - 8:right + shift + 8]
        edges = np.abs(piece[:, :8] - lower[:, left - 8:left]).mean() + np.abs(piece[:, -8:] - lower[:, right:right + 8]).mean()
        above = np.abs(piece[0, 8:-8] - lower[0, left:right]).mean()
        return edges + above + 400 * (piece[..., :3].min(2) > 150).mean() + 30 * (piece[..., 3] < 200).mean()     # nothing white, no holes
    shifts = [sign * step for sign in (-1, 1) for step in range(own + 8, own + 160, 2) if left + sign * step >= 8 and right + sign * step + 8 <= width]
    if not shifts or left < 8 or right + 8 > width:
        return picture
    shift = min(shifts, key=cost)
    piece = lower[:, left + shift:right + shift]
    side = np.minimum(1, np.minimum(np.arange(own) + 1, own - np.arange(own)) / 8)[None, :, None]
    mix = side * np.minimum(1, (np.arange(len(lower)) + 1) / 6)[:, None, None]
    result = picture.copy()
    result[top:, left:right] = (lower[:, left:right] * (1 - mix) + piece * mix).clip(0, 255)
    return result


def goal_mask(camera: dict, wall: dict, shape: tuple[int, int], side: int) -> np.ndarray:
    """Where the goal of this side (-1 left, 1 right) stands in the picture of a wall of the scene. The top of these pictures was cut off."""
    height, width = shape
    whole = round(height * veo_backdrop.HEIGHT / wall["height"])
    return veo_backdrop.goal_patch(camera, np.array(wall["from"]), np.array(wall["to"]), width, whole, side)[-height:] > 0


def sky_colour(camera: dict, background: np.ndarray) -> np.ndarray:
    height = camera["lensSize"][1]
    for lens in range(len(veo_camera.LENSES)):
        colour = veo_backdrop.sky_colour(background[lens * height:(lens + 1) * height])
        if colour is not None:
            return colour
    return SKY
