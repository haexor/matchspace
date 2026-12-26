#!/usr/bin/env python3
"""Cuts the player out of their front and back picture (photos/PLAYER/, who.py).

    models/lhmpp/venv/bin/python tools/figures/cut_out.py SCENE.json --players ID,...

Runs in the environment of LHM++, which brings rembg along (docs/photoreal-models.md). PLAYER/cut_front.png and cut_back.png have the size of the picture and an alpha
channel. Grass left between hand and shorts is taken out, and so is the green light of the grass on skin and cloth. pictures.json holds the checksums of the pictures: when
one was replaced, everything made from the old ones is deleted and made again, so that no figure mixes two pictures.
A figure depends on nothing but the two pictures: the light and the kit colours of a scene come in with the export. So when another scene has made something from the same
pictures, it is taken over from there. The files are hard links where the disk allows it, and need no space of their own then. Tests: tests/test_figures_cut_out.py.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import scene_file  # noqa: E402

VIEWS = ("front", "back")
MODEL = "u2net_human_seg"
DARKEST_GRASS = 45                   # green channel
LOW = 0.3                            # share of the picture above which there is no grass
# shares of the person from head to feet: where cloth is looked at, and where it stays when it is green
CLOTH = {"shirt": ((0.18, 0.45), (0.0, 0.56)), "shorts": ((0.47, 0.60), (0.44, 0.70)), "socks": ((0.75, 0.90), (0.70, 0.96))}
GREEN_CLOTH = 0.4                    # share of green pixels from which cloth is green
YELLOWISH = 1.25                     # so much more red than blue has grass, but not the usual green cloth
SPILL = 1.02                         # green is at most so much brighter than the brighter of red and blue
MADE_FROM_PICTURES = ("cut_front.png", "cut_back.png", "photo_pose.npz", "shape.npy", "network.pt", "figure.npz")
PREVIEWS = ("fit.png", "turn.png")                # written with figure.npz
MADE_FROM_SHAPE = ("motion_seen.npz", "fill.npz", "motion.npz", "figure.npz")


def share_of_person(alpha: np.ndarray) -> np.ndarray:
    """Per row (rows, 1) how far down the person it lies: 0 top of the head, 1 soles."""
    rows = np.flatnonzero((alpha > 0.5).any(axis=1))
    if not len(rows):
        raise ValueError("nobody found in the picture")
    return ((np.arange(len(alpha)) - rows[0]) / max(rows[-1] - rows[0], 1))[:, None]


def green_cloth(picture: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Per row (rows, 1) how many times more red than blue a pixel may have and still be cloth: 0 where the player wears no green."""
    down = share_of_person(alpha)
    red, green, blue = np.moveaxis(picture.astype(float), -1, 0)
    looks_green, out = (green > red * 1.25) & (green > blue * 1.1), np.zeros_like(down)
    for (first, last), (start, end) in CLOTH.values():
        there = (alpha > 0.5) & (down > first) & (down < last)
        if there.any() and looks_green[there].mean() > GREEN_CLOTH:
            cloth = there & looks_green
            own = np.median(red[cloth] / np.maximum(blue[cloth], 1))            # above YELLOWISH only for yellow-green cloth
            out[(down >= start) & (down < end)] = max(YELLOWISH, 1.15 * own)
    return out


def without_grass(picture: np.ndarray, colours: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """RGBA (h, w, 4) 0 to 255. picture: the RGB picture, colours: RGB of the person alone, alpha: (h, w) 0 to 1. Green cloth is no grass."""
    red, green, blue = np.moveaxis(picture.astype(float), -1, 0)
    limit, low = green_cloth(picture, alpha), np.arange(len(picture))[:, None] > len(picture) * LOW
    grass = low & (green > DARKEST_GRASS) & (green > red * 1.04) & (green > blue * 1.3) & ((limit == 0) | (red > blue * limit))          # the green of grass is yellowish
    out = np.dstack([colours.astype(float), np.where(grass, 0, alpha) * 255])
    lit = np.minimum(out[..., 1], np.maximum(out[..., 0], out[..., 2]) * SPILL)
    out[..., 1] = np.where((limit > 0) & (out[..., 0] < out[..., 2] * limit), out[..., 1], lit)
    return out.clip(0, 255).astype(np.uint8)


def checksums(photos: Path) -> dict[str, str]:
    return {view: hashlib.sha256((photos / f"{view}.png").read_bytes()).hexdigest() for view in VIEWS}


def cut_from(folder: Path) -> dict[str, str] | None:
    """The checksums of the pictures the files of this player were made from."""
    note = folder / "pictures.json"
    return json.loads(note.read_text()) if note.exists() else None


def forget_old_pictures(folder: Path) -> None:
    """Deletes what was made from the pictures the player had before. The note goes first: whoever reads it, another scene too, can rely on the files beside it."""
    for name in ("pictures.json", *MADE_FROM_PICTURES):
        (folder / name).unlink(missing_ok=True)
    (folder.parent / "colours.json").unlink(missing_ok=True)          # its light was measured on the pictures of the whole scene


def forget_old_shape(folder: Path) -> None:
    """Deletes the solved movement and the fitted figure: they belong to one body shape, and the player gets another."""
    for name in MADE_FROM_SHAPE:
        (folder / name).unlink(missing_ok=True)
    (folder.parent / "ball.npy").unlink(missing_ok=True)              # its throws begin and end at the players


def twin(folder: Path, current: dict[str, str], output: Path) -> Path | None:
    """The player with the same pictures in any scene below `output` with a finished figure, or else for whom most has been made. None when nobody has the same ones."""
    others = [note.parent for note in sorted(output.glob("*/*/pictures.json")) if note.parent.resolve() != folder.resolve() and cut_from(note.parent) == current]
    others = [other for other in others if all((other / f"cut_{view}.png").exists() for view in VIEWS)]
    return max(others, key=lambda other: ((other / "figure.npz").exists(), sum((other / name).exists() for name in MADE_FROM_PICTURES)), default=None)


def take_over(folder: Path, other: Path) -> list[str]:
    """Links what `other` has made from the pictures into `folder`, where nothing made from pictures is left, and returns the names. Every step replaces its files as a
    whole, so a link never changes the other scene. The previews are written in place and therefore copied."""
    names = [name for name in MADE_FROM_PICTURES if (other / name).exists()]
    if "shape.npy" in names:
        forget_old_shape(folder)
    for name in names:
        try:
            os.link(other / name, folder / name)
        except OSError:                           # another disk, or one without hard links
            shutil.copy2(other / name, folder / name)
    for name in PREVIEWS:
        if "figure.npz" in names and (other / name).exists():
            shutil.copy2(other / name, folder / name)
    return names


def cut(photos: Path, folder: Path, session) -> None:
    from rembg import remove
    for view in VIEWS:
        picture = cv2.imread(str(photos / f"{view}.png"))
        if picture is None:
            raise OSError(f"{photos / view}.png cannot be read")
        person = remove(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB), session=session, alpha_matting=True)
        result = without_grass(picture[..., ::-1], person[..., :3], person[..., 3] / 255)
        good, data = cv2.imencode(".png", cv2.cvtColor(result, cv2.COLOR_RGBA2BGRA))
        if not good:
            raise OSError(f"{view} cannot be written")
        atomic_write.write_bytes(folder / f"cut_{view}.png", data.tobytes())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    args = parser.parse_args(argv)
    config, session = scene_file.load(args.scene), None

    def work(player: str) -> None:
        nonlocal session
        photos, folder = config.photos / player, config.player_dir(player)
        current = checksums(photos)
        folder.mkdir(parents=True, exist_ok=True)
        if cut_from(folder) != current:
            forget_old_pictures(folder)
            other = twin(folder, current, scene_file.OUTPUT)
            if other:
                names = take_over(folder, other)
                atomic_write.write_json(folder / "pictures.json", current, trailing_newline=True, indent=1)
                print(f"{player}: same pictures as {other.parent.name}/{other.name}, taken over: {', '.join(names)}", flush=True)
                return
        elif all((folder / f"cut_{view}.png").exists() for view in VIEWS):
            return
        if session is None:
            from rembg import new_session
            session = new_session(MODEL)
        cut(photos, folder, session)
        atomic_write.write_json(folder / "pictures.json", current, trailing_newline=True, indent=1)
        print(player, "cut out", flush=True)
    return scene_file.for_each(args.players, work)


if __name__ == "__main__":
    sys.exit(main())
