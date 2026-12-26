#!/usr/bin/env python3
"""Body readings (SAM 3D Body) in the players' own views (player_views.py), with the known focal length of each picture.

    models/sam-3d-body/.venv-sam/bin/python tools/figures/read_bodies.py SCENE.json --players ID,... [--code models/sam-3d-body]

Runs in the environment of the model (docs/photoreal-models.md). PLAYER/body.npz per reading: frame (of the video), kp3d (70, 3) m and kp2d (70, 2) pixels of
the view in the order MHR70 (indices in tools/body_pose.py), cam_t. A player whose file exists is skipped.
Tests: tests/test_figures_read_bodies.py.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import scene_file  # noqa: E402

REPO = "facebook/sam-3d-body-dinov3"
BOX = (67, 91, 317, 416)      # pixels: where the player stands in their view (384 x 512)
TOGETHER = 16                 # pictures the model reads at once: three times as fast as one by one, with the same readings, in 5 GB
NEAR = 45.0                   # m: farther away every second video frame says as much as every one
FIELDS = {"kp3d": "pred_keypoints_3d", "kp2d": "pred_keypoints_2d", "cam_t": "pred_cam_t"}


def load_estimator(code: str):
    """The model, from the folder with its code. Its weights come from Hugging Face."""
    sys.path.insert(0, code)
    from sam_3d_body import SAM3DBodyEstimator, load_sam_3d_body_hf
    return SAM3DBodyEstimator(*load_sam_3d_body_hf(REPO))


def read_pictures(estimator, pictures: list[np.ndarray], focal: np.ndarray) -> dict[str, np.ndarray]:
    """One reading per picture (RGB, all of the same size). focal: fx, fy, cx, cy per picture. Does what estimator.process_one_image does, for several pictures at once."""
    import torch
    from sam_3d_body.data.utils.prepare_batch import prepare_batch
    from sam_3d_body.utils import recursive_to
    singles = [prepare_batch(picture, estimator.transform, np.array([BOX], np.float32)) for picture in pictures]
    batch = {key: torch.cat([single[key] for single in singles]) if torch.is_tensor(first) else [item for single in singles for item in single[key]]
             for key, first in singles[0].items()}
    batch["cam_int"] = torch.tensor([[[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]] for fx, fy, cx, cy in focal]).float()
    batch = recursive_to(batch, "cuda")
    with torch.no_grad():
        estimator.model._initialize_batch(batch)
        found = estimator.model.run_inference(pictures[0], batch, inference_type="body")["mhr"]
    return {name: found[key].float().cpu().numpy() for name, key in FIELDS.items()}


def read_player(estimator, folder: Path) -> dict[str, np.ndarray]:
    """All readings of the player whose view lies in `folder`."""
    with np.load(folder / "view.npz") as view:
        focal, distance = view["vK"], view["vd"]
    frames = np.arange(0, len(focal), 1 if distance.min() < NEAR else 2)
    found = []
    for start in range(0, len(frames), TOGETHER):
        together, pictures = frames[start:start + TOGETHER], []
        for frame in together:
            picture = cv2.imread(str(folder / "view" / f"{frame:04d}.jpg"))
            if picture is None:
                raise OSError(f"picture {frame} of {folder.name} is missing, run player_views.py again")
            pictures.append(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB))
        found.append(read_pictures(estimator, pictures, focal[together]))
    return {"frame": frames, **{name: np.concatenate([part[name] for part in found]) for name in FIELDS}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    parser.add_argument("--code", default="models/sam-3d-body")
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    todo = [player for player in args.players if not (config.player_dir(player) / "body.npz").exists()]
    if not todo:
        return 0
    estimator = load_estimator(args.code)

    def work(player: str) -> None:
        start = time.time()
        rows = read_player(estimator, config.player_dir(player))
        atomic_write.save_npz(config.player_dir(player) / "body.npz", **rows)
        print(player, len(rows["frame"]), "readings", round(time.time() - start), "s", flush=True)
    return scene_file.for_each(todo, work)


if __name__ == "__main__":
    sys.exit(main())
