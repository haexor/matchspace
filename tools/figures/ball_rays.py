"""What the ball detector found, as viewing rays from the lenses, and where the path of the scene agrees with it. Used by ball_path.py.

Every raw find is kept: the search in the scene follows the ball along the grass, so finds of a high ball were left out there. Tests: tests/test_figures_ball.py.
"""
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import veo_camera
from scene_util import runs

RADIUS = 0.11                        # m: of the ball
SAME_PLACE = 5                       # pixels: finds this close are the same mark
AGREES = np.radians(0.8)             # how far the path may lie from the find of the ball search
SHORT_GAP, SHORT_RUN = 5, 3          # frames of the video


def angle(points: np.ndarray, origins: np.ndarray, rays: np.ndarray) -> np.ndarray:
    """Angle (rad) between the direction origin -> point and the ray."""
    way = points - origins
    return np.arccos(np.clip((way * rays).sum(-1) / np.linalg.norm(way, axis=-1), -1, 1))


def at_times(path: np.ndarray, path_times: np.ndarray, times) -> np.ndarray:
    """Points of a path (n, k) at any times."""
    return np.column_stack([np.interp(times, path_times, column) for column in path.T])


def on_grass(origins: np.ndarray, rays: np.ndarray) -> np.ndarray:
    """Where the rays meet the height of a ball that lies on the grass."""
    return origins + rays * ((RADIUS - origins[..., 2]) / rays[..., 2])[..., None]


@dataclass(frozen=True)
class Finds:
    """Finds of the detector, one row each."""

    frame: np.ndarray       # of the video
    time: np.ndarray        # s
    lens: np.ndarray        # index in veo_camera.LENSES
    pixel: np.ndarray       # (n, 2)
    score: np.ndarray
    origin: np.ndarray      # (n, 3) place of the lens
    ray: np.ndarray         # (n, 3) unit vector

    def __len__(self) -> int:
        return len(self.frame)

    def take(self, index: np.ndarray) -> "Finds":
        return Finds(*(getattr(self, name)[index] for name in self.__dataclass_fields__))

    def frames_seen(self) -> int:
        return len(np.unique(self.frame))


def finds_of(camera: dict, rows: np.ndarray, fps: float) -> Finds:
    """rows (n, 5): frame, lens, x, y, score."""
    rows = np.asarray(rows, float).reshape(-1, 5)
    lens, ray, origin = rows[:, 1].astype(int), np.zeros((len(rows), 3)), np.zeros((len(rows), 3))
    for k, name in enumerate(veo_camera.LENSES):
        if (lens == k).any():
            ray[lens == k] = veo_camera.rays(camera, name, rows[lens == k, 2:4])
            origin[lens == k] = camera["lenses"][name]["centre"]
    return Finds(rows[:, 0].astype(int), rows[:, 0] / fps, lens, rows[:, 2:4], rows[:, 4], origin, ray)


def same_mark(finds: Finds, k: int) -> np.ndarray:
    """Which finds lie at the place of find k in the same lens."""
    return (finds.lens == finds.lens[k]) & (np.hypot(*(finds.pixel - finds.pixel[k]).T) < SAME_PLACE)


def standing_still(finds: Finds, frames: int) -> np.ndarray:
    """Finds at a place where something was found again and again: a mark on the pitch, or a ball that rests."""
    return np.array([len(np.unique(finds.frame[same_mark(finds, k)])) > max(8, 0.05 * frames) for k in range(len(finds))], bool)


@dataclass
class Sightings:
    """All finds of a clip."""

    fps: float
    frames: int             # of the video
    moving: Finds
    still: Finds
    chosen: Finds           # what the ball search of the scene chose, at most one per frame

    @property
    def times(self) -> np.ndarray:
        return np.arange(self.frames) / self.fps


def load(detections: Path, camera: dict) -> Sightings:
    """The files of tools/veo_ball.py beside the detections: NAME.ballcands.json per frame [[lens, x, y, score], ...] and NAME.ball.npz."""
    detections = Path(detections)
    fps = json.loads(detections.read_text())["fps"]
    candidates = json.loads(Path(f"{detections}.ballcands.json").read_text())
    finds = finds_of(camera, [(frame, *find[:4]) for frame, found in enumerate(candidates) for find in found], fps)
    still = standing_still(finds, len(candidates))
    with np.load(f"{detections}.ball.npz") as search:
        pixel = search["pixel"]
    known = np.flatnonzero(~np.isnan(pixel[:, 0]))
    chosen = finds_of(camera, np.column_stack([known, pixel[known, :3], np.ones(len(known))]), fps)
    return Sightings(fps, len(candidates), finds.take(~still), finds.take(still), chosen)


def agreement(sightings: Sightings, ball: np.ndarray, scene_times: np.ndarray) -> np.ndarray:
    """Frames of the video in which the path of the scene (frames, 3) passes through the find of the ball search. Single misses do not break a stretch, and single hits
    do not make one."""
    chosen, agrees = sightings.chosen, np.zeros(sightings.frames, bool)
    agrees[chosen.frame] = angle(at_times(ball, scene_times, chosen.time), chosen.origin, chosen.ray) < AGREES
    for first, last in runs(~agrees):
        if last - first < SHORT_GAP:
            agrees[first:last + 1] = True
    for first, last in runs(agrees):
        if last - first < SHORT_RUN:
            agrees[first:last + 1] = False
    return agrees


def explained(sightings: Sightings, ball: np.ndarray, scene_times: np.ndarray) -> float:
    """Share of the finds of the ball search that a path explains."""
    chosen = sightings.chosen
    if not len(chosen):
        return 1.0
    return float((angle(at_times(ball, scene_times, chosen.time), chosen.origin, chosen.ray) < AGREES).mean())
