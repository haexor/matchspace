"""The best pictures of a player from behind, from the front and from both sides, for the image AI: turned as the body reading says, uncovered, large and sharp.

The source are the player's own undistorted views (player_views.py), not the bent panorama. Tests: tests/test_figures_best_views.py.
"""
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

import body_pose as bp
import scene_util

VIEWS = ("back", "front", "left", "right")
FACING = 0.75             # cosine between the wanted side of the body and the camera
COVERED = 0.03            # share of the player that somebody else may cover
TRIED = 12                # candidates per view whose sharpness is measured
MARGIN = 0.18             # of the player's height around them
CUT_OFF = 0.7             # factor on the score of a picture that does not hold the whole margin
SHARP_ROWS = (0.2, 0.65)  # share of the height whose sharpness counts: trunk and shorts, not the grass


@dataclass
class Crop:
    picture: np.ndarray
    frame: int
    facing: float
    height: int
    sharpness: float

    def note(self) -> dict:
        """The facts about the crop in index.json (tools/photo_ai.py reads which views exist)."""
        return {"frame": self.frame, "facing": round(self.facing, 2), "height_px": self.height, "sharpness": round(self.sharpness, 1)}


def facing(rel: np.ndarray, to_camera: np.ndarray) -> tuple[dict[str, float], float] | None:
    """({view: cosine to the camera}, how upright the trunk is), None when head and chest disagree. rel: MHR70 points (70, 3) around the hip."""
    level = np.array([1, 1, 0])
    left = scene_util.unit((rel[bp.L_SHOULDER] - rel[bp.R_SHOULDER] + rel[bp.L_HIP] - rel[bp.R_HIP]) * level)
    up = scene_util.unit(rel[[bp.L_SHOULDER, bp.R_SHOULDER]].mean(axis=0) - rel[[bp.L_HIP, bp.R_HIP]].mean(axis=0))
    chest = scene_util.unit(np.cross(left, up))
    if chest @ (rel[bp.NOSE] - rel[[bp.L_EAR, bp.R_EAR]].mean(axis=0)) < 0:
        return None
    camera = scene_util.unit(to_camera * level)
    front, side = float(chest @ camera), float(left @ camera)
    return {"back": -front, "front": front, "left": side, "right": -side}, float(up[2])


def candidates(obs: dict) -> dict[str, list[tuple[float, int, float]]]:
    """{view: [(score, scene frame, cosine), ...]}, best first."""
    out: dict[str, list] = {view: [] for view in VIEWS}
    for f, covered in enumerate(obs["occluded"]):
        if not covered <= COVERED or not np.isfinite(obs["k2"][f][:bp.R_HEEL + 1]).all():
            continue
        turned = facing(obs["rel"][f], obs["C"][f] - np.array([*obs["track"][f], 1.0]))
        if turned is None:
            continue
        for view, cosine in turned[0].items():
            if cosine > FACING:
                out[view].append((cosine * max(0.3, turned[1]) * (1 - 3 * covered), f, cosine))
    return {view: sorted(found, reverse=True) for view, found in out.items()}


def cut(picture: np.ndarray, points: np.ndarray) -> tuple[np.ndarray, int, bool]:
    """(the player with a margin, their height in pixels, whether the margin fits into the picture)."""
    (x0, y0), (x1, y1) = points.min(axis=0), points.max(axis=0)
    height = y1 - y0
    margin = MARGIN * height
    left, top, right, bottom = (int(round(v)) for v in (x0 - margin, y0 - margin, x1 + margin, y1 + 0.7 * margin))
    whole = left >= 0 and top >= 0 and right <= picture.shape[1] and bottom <= picture.shape[0]
    return picture[max(0, top):bottom, max(0, left):right], int(height), whole


def sharpness(crop: np.ndarray) -> float:
    rows = slice(*(int(share * len(crop)) for share in SHARP_ROWS))
    return float(cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)[rows], cv2.CV_64F).var())


def best(folder: Path) -> dict[str, Crop]:
    """{view: best crop} of the player whose view and observations lie in `folder`; a side nobody saw is left out."""
    with np.load(folder / "obs.npz") as file:
        obs = {name: file[name] for name in ("occluded", "k2", "rel", "C", "track", "view_scale", "view_frame")}
    out = {}
    for view, found in candidates(obs).items():
        top = -np.inf
        for score, f, cosine in found[:TRIED]:
            picture = cv2.imread(str(folder / "view" / f"{int(obs['view_frame'][f]):04d}.jpg"))
            if picture is None:
                continue
            crop, height, whole = cut(picture, obs["k2"][f] * float(obs["view_scale"]))
            sharp = sharpness(crop)
            value = score * (1 if whole else CUT_OFF) * np.log(sharp + 2)
            if value > top:
                top, out[view] = value, Crop(crop, f, cosine, height, sharp)
    return out


def overview(crops: dict[str, dict[str, Crop]], tile: tuple[int, int] = (150, 240), columns: int = 3) -> np.ndarray:
    """One picture with all crops, a player per row, to look at before pictures are ordered."""
    width, height = tile
    rows = []
    for player, views in crops.items():
        row = np.zeros((height, width * len(VIEWS), 3), np.uint8)
        for k, view in enumerate(VIEWS):
            if view in views:
                picture = views[view].picture
                scale = min(height / picture.shape[0], width / picture.shape[1])
                small = cv2.resize(picture, None, fx=scale, fy=scale)[:height, :width]
                row[:small.shape[0], k * width:k * width + small.shape[1]] = small
            cv2.putText(row, f"{player} {view}" if k == 0 else view, (k * width + 3, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
        rows.append(row)
    rows += [np.zeros_like(rows[0])] * (-len(rows) % columns)
    return np.vstack([np.hstack(rows[i:i + columns]) for i in range(0, len(rows), columns)])
