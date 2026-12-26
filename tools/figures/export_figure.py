#!/usr/bin/env python3
"""Figure and movement of a player as files for the browser.

    .venv/bin/python tools/figures/export_figure.py SCENE.json --players ID,...

web/PLAYER.bin holds the splats in four levels of detail, web/PLAYER.bones where each bone is in each frame, web/PLAYER.json describes both
(specs/034-photoreal-pipeline/contracts/figure-files.md). Needs figure.npz (fit_figure.py), motion.npz, spacing.npz and colours.json. PLAYER.json notes what it was made
from: a player is written again as soon as one of these or the frame rate changes, or when a file is missing. Tests: tests/test_figures_export.py.
"""
import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import colours, scene_file  # noqa: E402

FORMAT = 1                                   # goes into the note of what a player was made from: a new number writes everybody again
CELLS = (0.0075, 0.016, 0.032)               # m: one splat per cell in the levels after the first
FAINTEST = 0.004                             # opacity below which a splat is left out
BONES_PER_SPLAT = 4
COVARIANCE_SCALE = 1e4                       # half floats hold cm^2, not m^2
TO_VIEWER = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.0]])      # pitch axes (z up) -> axes of the viewer (y up)
UPPER = [0, 0, 0, 1, 1, 2], [0, 1, 2, 1, 2, 2]                  # the six values of a symmetric 3 x 3 matrix


@dataclass
class Splats:
    points: np.ndarray           # (n, 3) m, straight arms
    colour: np.ndarray           # (n, 3) 0 to 1
    opacity: np.ndarray          # (n,)
    covariance: np.ndarray       # (n, 6) m^2
    weights: np.ndarray          # (n, 55)

    def take(self, index: np.ndarray) -> "Splats":
        return Splats(*(getattr(self, name)[index] for name in self.__dataclass_fields__))


def area(covariance: np.ndarray) -> np.ndarray:
    """Product of the two longest half axes (n,) of ellipsoids (n, 6)."""
    full = np.empty((len(covariance), 3, 3))
    full[:, UPPER[0], UPPER[1]] = full[:, UPPER[1], UPPER[0]] = covariance
    axes = np.linalg.eigvalsh(full).clip(1e-10)
    return np.sqrt(axes[:, 1] * axes[:, 2])


def merge(splats: Splats, cell: float) -> Splats:
    """One splat per cell and part of the body (its strongest bone), with the mean, spread and coverage of those it replaces."""
    key = np.column_stack([np.floor(splats.points / cell).astype(np.int64), splats.weights.argmax(axis=1)])
    _, group = np.unique(key, axis=0, return_inverse=True)
    group = group.ravel()
    size, count = area(splats.covariance), group.max() + 1
    share = splats.opacity * size
    total = np.bincount(group, share, count).clip(1e-14)

    def mean(values: np.ndarray) -> np.ndarray:
        return np.column_stack([np.bincount(group, column * share, count) for column in values.T]) / total[:, None]
    points = mean(splats.points)
    away = splats.points - points[group]
    covariance = mean(splats.covariance + away[:, UPPER[0]] * away[:, UPPER[1]])
    dense = np.bincount(group, -np.log1p(-splats.opacity.clip(0, 0.995)) * size, count)
    return Splats(points, mean(splats.colour), (1 - np.exp(-dense / area(covariance))).clip(0, 0.995), covariance, mean(splats.weights))


def packed(splats: Splats) -> bytes:
    """One level: all points (f4 x 3), colours with opacity (u1 x 4), covariances (f2 x 6), bones (u1 x 4) and their weights (u1 x 4), one array after the other."""

    def byte(values: np.ndarray) -> bytes:
        return np.round(values.clip(0, 1) * 255).astype(np.uint8).tobytes()
    bones = np.argsort(-splats.weights, axis=1, kind="stable")[:, :BONES_PER_SPLAT]
    weights = np.take_along_axis(splats.weights, bones, axis=1)
    return (splats.points.astype("<f4").tobytes() + byte(np.column_stack([splats.colour, splats.opacity])) + (splats.covariance * COVARIANCE_SCALE).astype("<f2").tobytes()
            + bones.astype(np.uint8).tobytes() + byte(weights / weights.sum(axis=1, keepdims=True)))


def bone_places(figure: dict, motion: dict) -> np.ndarray:
    """(frames, 55, 3, 4): maps a point of the body with straight arms into the scene, in the axes of the viewer."""
    frames, joints, parents = len(motion["root"]), figure["joints"], figure["parents"].astype(int)
    count = len(joints)
    vectors = np.zeros((frames, count, 3))
    vectors[:, 0], vectors[:, 1:22], vectors[:, 25:55] = motion["root"], motion["body"], figure["hands"]       # jaw and eyes (22 to 24) stay
    turn = Rotation.from_rotvec(vectors.reshape(-1, 3)).as_matrix().reshape(frames, count, 3, 3)
    place = np.tile(joints, (frames, 1, 1)).astype(float)
    for k in range(1, count):
        parent = parents[k]
        place[:, k] = place[:, parent] + np.einsum("fab,b->fa", turn[:, parent], joints[k] - joints[parent])
        turn[:, k] = turn[:, parent] @ turn[:, k]
    move = place - np.einsum("fjab,jb->fja", turn, joints)
    scale = float(motion["scale"])
    move = scale * move + (motion["hip"] - scale * motion["hip0"])[:, None]
    return np.einsum("ab,fjbc->fjac", TO_VIEWER, np.concatenate([scale * turn, move[..., None]], axis=3))


def made_from(folder: Path, fps: float, shift: np.ndarray, measured: dict, player: str) -> str:
    note = hashlib.sha256(json.dumps([FORMAT, fps, {**measured, "players": measured["players"].get(player)}], sort_keys=True).encode())
    note.update(np.asarray(shift, float).tobytes())
    for name in ("figure.npz", "motion.npz"):
        note.update((folder / name).read_bytes())
    return note.hexdigest()


def export(folder: Path, web: Path, player: str, fps: float, shift: np.ndarray, measured: dict) -> str:
    """Writes the three files. shift (frames, 2): spacing.npz. Returns what was done."""
    note, description = made_from(folder, fps, shift, measured, player), web / f"{player}.json"
    complete = all((web / f"{player}.{ending}").exists() for ending in ("json", "bin", "bones"))
    if complete and json.loads(description.read_text()).get("madeFrom") == note:
        return "unchanged"
    with np.load(folder / "figure.npz") as content:
        figure = dict(content)
    with np.load(folder / "motion.npz") as content:
        motion = dict(content)
    motion["hip"][:, :2] += shift
    colour = colours.recolour(figure["standing"], figure["colour"], measured, player)
    whole = Splats(figure["points"].astype(float), colour, figure["opacity"].astype(float), figure["covariance"].astype(float), figure["weights"].astype(float))
    levels, blob = [], b""
    for splats in (whole, *(merge(whole, cell) for cell in CELLS)):
        splats = splats.take(splats.opacity > FAINTEST)
        levels.append({"n": len(splats.points), "offset": len(blob)})
        blob += packed(splats)
    description.unlink(missing_ok=True)        # last file: it tells that the other two belong to it
    atomic_write.write_bytes(web / f"{player}.bin", blob)
    atomic_write.write_bytes(web / f"{player}.bones", bone_places(figure, motion).astype("<f4").tobytes())
    ground = motion["hip"][:, :2]
    atomic_write.write_json(description, {"levels": levels, "frames": len(ground), "fps": fps, "madeFrom": note,
                                          "hip": np.column_stack([ground[:, 0], -ground[:, 1]]).round(4).tolist()})
    return f"{[level['n'] for level in levels]} splats, {len(blob) / 1e6:.1f} MB"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    web, fps = config.out / "web", json.loads((config.scene / "meta.json").read_text())["fps"]
    web.mkdir(exist_ok=True)
    measured = json.loads((config.out / "colours.json").read_text())
    with np.load(config.out / "spacing.npz") as content:
        shifts = dict(content)

    def work(player: str) -> None:
        print(player, export(config.player_dir(player), web, player, fps, shifts.get(player, np.zeros((1, 2))), measured), flush=True)
    return scene_file.for_each(args.players, work)


if __name__ == "__main__":
    sys.exit(main())
