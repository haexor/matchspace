#!/usr/bin/env python3
"""A fixed panorama camera as many ordinary ones: every player gets an undistorted camera that follows them, the scene gets one that follows the ball.

    .venv/bin/python tools/figures/player_views.py SCENE.json [--players ID,...]

The virtual cameras stand where the real one stands and only turn. A player always has about the same size in their view, so the focal length grows with the
distance. PLAYER/view/NNNN.jpg holds one picture per video frame. PLAYER/view.npz holds the camera of these pictures (v...) and of the scene frames (s...):
W rotation world -> camera (x right, y down, z forward), C place, K = fx, fy, cx, cy, lens (of the panorama), d distance to the player. tvcam.npz is the camera that
follows the ball at the scene frames, real.mp4 the video seen through it. Tests: tests/test_figures_player_views.py.
"""
import argparse
import sys
import traceback
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import scene_util  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402
from figures import scene_file  # noqa: E402

VIEW = (384, 512)             # pixels: width and height of a player's view
PLAYER_HEIGHT = 290           # pixels: height of a player of PLAYER_METRES in their view
PLAYER_METRES = 1.65
AIM = 0.8                     # m: height the player's camera looks at
FOLLOW = 8                    # scene frames: smoothing of the path the player's camera follows
TV_VIEW, TV_FOCAL = (1280, 720), 1150.0
TV_AIM, TV_FOLLOW = 1.0, 20
TV_MARGIN = 3.0               # m: the ball's camera does not look closer to the near touchline than this
LENS_MARGIN = 120             # pixels: closer to the edge of a lens image the other lens takes over when it sees more
LOWER_EDGE = 3                # a pixel up or down in the panorama is worth three sideways: the pitch is flat in it
HORIZON = 200                 # pixels: allowance at the upper edge, which only shows sky
GRID = 4                      # pixels: the map view -> panorama is smooth, so it is computed on this grid and interpolated


@dataclass
class ViewCamera:
    """A turning camera at n moments."""

    W: np.ndarray       # (n, 3, 3)
    C: np.ndarray       # (n, 3)
    K: np.ndarray       # (n, 4)
    lens: np.ndarray    # (n,) index of the panorama lens that shows the target best
    d: np.ndarray       # (n,) m to the target

    def fields(self, prefix: str = "") -> dict[str, np.ndarray]:
        return {prefix + name: value for name, value in vars(self).items()}


def look_at(eye: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Rotation world -> camera (x right, y down, z forward) of an upright camera at `eye` that looks at `target`."""
    forward = scene_util.unit(target - eye)
    right = scene_util.unit(np.cross(forward, [0, 0, 1.0]))
    return np.stack([right, np.cross(forward, right), forward])


def path_at(xy: np.ndarray, times: np.ndarray, moments: np.ndarray, sigma: float = 0.0) -> np.ndarray:
    """The path xy (at `times`, NaN where unseen) at `moments`, on request smoothed over `sigma` frames. Gaps are bridged straight, the ends are held."""
    seen = ~np.isnan(xy[:, 0])
    full = np.stack([np.interp(times, times[seen], column[seen]) for column in xy.T], axis=1)
    if sigma:
        full = gaussian_filter1d(full, sigma, axis=0, mode="nearest")
    return np.stack([np.interp(moments, times, column) for column in full.T], axis=1)


def lens_margin(cam: dict, lens: str, point: np.ndarray) -> float:
    """How far inside the lens image a point lies, in pixels; very negative when the lens does not see it."""
    u, v = veo_camera.project(cam, lens, point[None])[0]
    if np.isnan(u):
        return -1e9
    width, height = cam["lensSize"]
    return min(u, width - u, v * LOWER_EDGE + HORIZON, (height - v) * LOWER_EDGE)


def follow(cam: dict, targets: np.ndarray, focal: Callable[[float], float], size: tuple[int, int]) -> ViewCamera:
    """Camera in the middle of the two lenses that looks at the targets (n, 3). focal: distance in m -> focal length in pixels."""
    place = np.mean([cam["lenses"][name]["centre"] for name in veo_camera.LENSES], axis=0)
    lenses: list[int] = []
    for target in targets:
        margins = [lens_margin(cam, name, target) for name in veo_camera.LENSES]
        now = lenses[-1] if lenses else None
        if now is None or (margins[now] < LENS_MARGIN and margins[1 - now] > margins[now]):
            now = int(np.argmax(margins))
        lenses.append(now)
    distance = np.linalg.norm(targets - place, axis=1)
    f = np.array([focal(d) for d in distance])
    middle = np.broadcast_to(np.array(size) / 2, (len(targets), 2))
    return ViewCamera(np.stack([look_at(place, t) for t in targets]), np.repeat(place[None], len(targets), axis=0), np.column_stack([f, f, middle]),
                      np.array(lenses), distance)


def render(cam: dict, panorama: np.ndarray, view: ViewCamera, i: int, size: tuple[int, int]) -> np.ndarray:
    """The picture of `view` at moment i. panorama: both lens images one above the other. What the first lens does not show comes from the other one."""
    width, height = size
    lens_width, lens_height = cam["lensSize"]
    u, v = np.meshgrid(np.arange(width // GRID + 2) * float(GRID), np.arange(height // GRID + 2) * float(GRID))
    fx, fy, cx, cy = view.K[i]
    directions = np.stack([(u - cx) / fx, (v - cy) / fy, np.ones_like(u)], axis=-1).reshape(-1, 3) @ view.W[i]
    points = view.C[i] + directions * view.d[i]
    to_grid = np.array([[1 / GRID, 0, 0], [0, 1 / GRID, 0]], np.float32)
    out = missing = None
    for lens in (view.lens[i], 1 - view.lens[i]):
        source = np.nan_to_num(veo_camera.project(cam, veo_camera.LENSES[lens], points), nan=-1e4).clip(-1e4, 1e4).astype(np.float32).reshape(*u.shape, 2)
        source = cv2.warpAffine(source, to_grid, size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        outside = (source[..., 0] < 0) | (source[..., 0] > lens_width - 1) | (source[..., 1] < 0) | (source[..., 1] > lens_height - 1)
        image = cv2.remap(panorama[lens_height * lens:lens_height * (lens + 1)], source, None, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
        if out is None:
            out, missing = image, outside
        else:
            out = np.where((missing & ~outside)[..., None], image, out)
        if not missing.any():
            break
    return out


def player_cameras(cam: dict, scene: scene_file.Scene, player: str, video_times: np.ndarray) -> tuple[ViewCamera, ViewCamera]:
    """The player's camera at the video frames and at the scene frames."""
    def at(moments: np.ndarray) -> ViewCamera:
        path = path_at(scene.path(player), scene.times, moments, FOLLOW)
        return follow(cam, np.column_stack([path, np.full(len(path), AIM)]), lambda d: PLAYER_HEIGHT / PLAYER_METRES * d, VIEW)
    return at(video_times), at(scene.times)


def ball_camera(cam: dict, scene: scene_file.Scene) -> ViewCamera:
    """The camera that follows the ball at the scene frames."""
    ball = scene.path("ball").copy()
    ball[:, 1] = np.maximum(ball[:, 1], TV_MARGIN - scene.meta["pitch"]["width"] / 2)
    path = path_at(ball, scene.times, scene.times, TV_FOLLOW)
    return follow(cam, np.column_stack([path, np.full(len(path), TV_AIM)]), lambda d: TV_FOCAL, TV_VIEW)


def write_picture(path: Path, picture: np.ndarray) -> None:
    if not cv2.imwrite(str(path), picture, [cv2.IMWRITE_JPEG_QUALITY, 96]):
        raise OSError(f"cannot write {path}")


def pictures(cam: dict, capture: cv2.VideoCapture, length: int, cameras: dict[str, tuple[Path, ViewCamera]], tv: ViewCamera,
             wanted: np.ndarray) -> Iterator[np.ndarray]:
    """Goes through the video of `length` frames once: writes every player's picture of every frame and yields the ball camera's picture for each scene
    frame. cameras: {player: (folder, camera)}, a player whose picture fails is taken out; wanted: video frame of each scene frame."""
    for i in range(length):
        ok, panorama = capture.read()
        if not ok:
            raise OSError(f"the video ends after {i} of {length} frames")
        for player, (folder, view) in list(cameras.items()):
            try:
                write_picture(folder / f"{i:04d}.jpg", render(cam, panorama, view, i, VIEW))
            except Exception:      # whatever goes wrong with one player must not stop the others
                traceback.print_exc()
                del cameras[player]
        for k in np.flatnonzero(wanted == i):
            yield render(cam, panorama, tv, k, TV_VIEW)


def write_views(config: scene_file.SceneFile, players: list[str] | None = None) -> list[str]:
    """All files of this step. A player's view.npz comes last, so where it exists the pictures are complete. Returns the players who failed."""
    scene, cam = scene_file.read_scene(config.scene), veo_camera.load(config.camera)
    capture = video_io.open_video(config.video)
    rate, length = capture.get(cv2.CAP_PROP_FPS), int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    wanted = np.round(scene.times * rate).astype(int)
    if wanted[-1] > length:
        raise OSError(f"{config.video} has {length} frames, the scene needs {wanted[-1] + 1}")
    cameras, at_scene, players = {}, {}, players or scene.present()

    def prepare(player: str) -> None:
        view, at_scene[player] = player_cameras(cam, scene, player, np.arange(length) / rate)
        folder = config.player_dir(player) / "view"
        folder.mkdir(parents=True, exist_ok=True)
        cameras[player] = folder, view
        print(player, "distance m %.0f-%.0f" % (view.d.min(), view.d.max()), flush=True)
    scene_file.for_each(players, prepare)
    tv = ball_camera(cam, scene)
    atomic_write.save_npz(config.out / "tvcam.npz", **tv.fields())
    unfinished = config.out / "real.part.mp4"
    video_io.write_video(unfinished, pictures(cam, capture, length, cameras, tv, np.minimum(wanted, length - 1)), scene.meta["fps"], crf=16)
    unfinished.replace(config.out / "real.mp4")
    for player, (folder, view) in cameras.items():
        atomic_write.save_npz(folder.with_suffix(".npz"), **view.fields("v"), **at_scene[player].fields("s"), fps=rate)
    return [player for player in players if player not in cameras]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    cv2.setNumThreads(4)
    failed = write_views(scene_file.load(args.scene), args.players)
    if failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
