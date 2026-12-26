#!/usr/bin/env python3
"""How the player stands in their front and back picture (SAM 3D Body), where the fit of the figure starts (fit_figure.py).

    models/sam-3d-body/.venv-sam/bin/python tools/figures/photo_pose.py SCENE.json --players ID,... [--code models/sam-3d-body]

Runs in the environment of the model (docs/photoreal-models.md). PLAYER/photo_pose.npz: per view front_ and back_ kp3d (70, 3) m, kp2d (70, 2) pixels of the picture,
cam_t (3,) and focal. A player whose file exists is skipped.
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import read_bodies, scene_file  # noqa: E402
from figures.cut_out import VIEWS  # noqa: E402

AROUND = 20        # pixels around the person
FIELDS = {**read_bodies.FIELDS, "focal": "focal_length"}


def person_box(alpha: np.ndarray) -> list[int]:
    """Left, top, right, bottom of the person in the alpha channel (0 to 255), with a margin."""
    rows, columns = np.nonzero(alpha > 128)
    return [columns.min() - AROUND, rows.min() - AROUND, columns.max() + AROUND, rows.max() + AROUND]


def read_pictures(estimator, photos: Path, folder: Path) -> dict[str, np.ndarray]:
    out = {}
    for view in VIEWS:
        picture = cv2.cvtColor(cv2.imread(str(photos / f"{view}.png")), cv2.COLOR_BGR2RGB)
        box = person_box(cv2.imread(str(folder / f"cut_{view}.png"), cv2.IMREAD_UNCHANGED)[..., 3])
        reading = estimator.process_one_image(picture, bboxes=np.array([box], np.float32))[0]
        out.update({f"{view}_{name}": np.asarray(reading[key], np.float32) for name, key in FIELDS.items()})
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    parser.add_argument("--code", default="models/sam-3d-body")
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    todo = [player for player in args.players if not (config.player_dir(player) / "photo_pose.npz").exists()]
    if not todo:
        return 0
    estimator = read_bodies.load_estimator(args.code)

    def work(player: str) -> None:
        atomic_write.save_npz(config.player_dir(player) / "photo_pose.npz", **read_pictures(estimator, config.photos / player, config.player_dir(player)))
        print(player, "read", flush=True)
    return scene_file.for_each(todo, work)


if __name__ == "__main__":
    sys.exit(main())
