#!/usr/bin/env python3
"""Learned human movement (GVHMR) for what one camera cannot see, from the player's own view, its camera and the readings (observations.py).

    models/gvhmr/venv/bin/python tools/figures/learned_motion.py SCENE.json --players ID,... --home models/gvhmr

Runs in the environment of the model (docs/photoreal-models.md). PLAYER/learned.npz at the scene frames: root (frames, 3) and body (frames, 21, 3) rotation
vectors of SMPL-X in pitch axes, betas (10,) body shape. It holds no such arrays for a player who was hardly seen. A player whose file exists is skipped.
Tests of the parts without the model: tests/test_figures_learned_motion.py.
"""
import argparse
import os
import sys
import time
from functools import partial
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import body_pose as bp  # noqa: E402
from figures import scene_file  # noqa: E402
from scene_util import resample  # noqa: E402

MODEL_FPS = 30.0
MIN_READINGS = 25           # with fewer the model only guesses
CROP = 256                  # pixels
# MHR70 points in the order of COCO-17 (eyes are 1 and 2)
COCO = [bp.NOSE, 1, 2, bp.L_EAR, bp.R_EAR, bp.L_SHOULDER, bp.R_SHOULDER, bp.L_ELBOW, bp.R_ELBOW, bp.L_WRIST, bp.R_WRIST, bp.L_HIP, bp.R_HIP,
        bp.L_KNEE, bp.R_KNEE, bp.L_ANKLE, bp.R_ANKLE]
MARGIN = np.array([4, 8]), np.array([4, 6])     # pixels: room around the points, left/top and right/bottom
MEAN, SPREAD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)     # colours the picture part of the model was trained with


def model_input(points: np.ndarray, occluded: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points (frames, 17, 2) without gaps, how far to trust them (frames,), and a calm box (frames, 4) around the player. points: k2 of obs.npz."""
    frames, seen = np.arange(len(points)), ~np.isnan(points[:, 0, 0])
    flat = points[:, COCO].reshape(len(points), -1)
    coco = np.stack([np.interp(frames, frames[seen], column[seen]) for column in flat.T], axis=1).reshape(len(points), len(COCO), 2)
    trust = np.where(seen, np.clip(1.1 - np.nan_to_num(occluded, nan=1.0), 0.2, 0.95), 0.0)
    box = np.concatenate([coco.min(axis=1) - MARGIN[0], coco.max(axis=1) + MARGIN[1]], axis=1)
    return coco, trust, gaussian_filter1d(box, 2, axis=0)


def turn_at(matrices: np.ndarray, moments: np.ndarray):
    """Rotations (n, 3, 3) at fractional `moments` (scipy Rotation)."""
    from scipy.spatial.transform import Rotation, Slerp
    return Slerp(np.arange(len(matrices)), Rotation.from_matrix(matrices))(moments)


class Gvhmr:
    """The model, loaded once for all players. The working directory must be its source folder."""

    def __init__(self) -> None:
        import hydra
        import hmr4d.model.gvhmr.gvhmr_pl_demo  # noqa: F401  (registers the model)
        from hmr4d.configs import register_store_gvhmr
        with hydra.initialize_config_module(version_base="1.3", config_module="hmr4d.configs"):
            register_store_gvhmr()
            config = hydra.compose(config_name="demo", overrides=["video_name=figures", "static_cam=False"])
        self.model = hydra.utils.instantiate(config.model, _recursive_=False)
        self.model.load_pretrained_model(config.ckpt_path)
        self.model = self.model.eval().cuda()
        from hmr4d.utils.preproc import Extractor
        self.extractor = Extractor(tqdm_leave=False)            # reading it from the disk takes as long as a player

    def picture_features(self, folder: Path, obs: dict, squares):
        """What the picture part of the model says about each scene frame (frames, 1024). squares (frames, 3): centre and size of the crop."""
        import torch
        from hmr4d.network.hmr2.utils.preproc import crop_and_resize
        last, scale, crops = len(list((folder / "view").iterdir())) - 1, float(obs["view_scale"]), []
        for number, (x, y, size) in zip(obs["view_frame"], squares.numpy()):
            path = folder / "view" / f"{min(int(number), last):04d}.jpg"
            picture = cv2.imread(str(path))
            if picture is None:
                raise OSError(f"{path} is missing, run player_views.py again")
            crops.append(crop_and_resize(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB), np.array([x, y]) * scale, size * scale, CROP, enlarge_ratio=1.0)[0])
        pictures = ((torch.from_numpy(np.stack(crops)).float() / 255 - torch.tensor(MEAN)) / torch.tensor(SPREAD)).permute(0, 3, 1, 2)
        with torch.autocast("cuda", torch.bfloat16):            # twice as fast, and no joint turns by more than half a degree
            return self.extractor.extract_video_features(pictures, squares).float().cpu()

    def move(self, folder: Path, obs: dict, fps: float) -> dict[str, np.ndarray]:
        """The movement of the player whose view lies in `folder`, at the scene frames."""
        import torch
        from hmr4d.utils.geo.hmr_cam import get_bbx_xys_from_xyxy
        from hmr4d.utils.geo_transform import compute_cam_angvel
        from scipy.spatial.transform import Rotation
        coco, trust, box = model_input(obs["k2"], obs["occluded"])
        frames = len(coco)
        squares = get_bbx_xys_from_xyxy(torch.from_numpy(box).float(), base_enlarge=1.2)
        features = self.picture_features(folder, obs, squares).numpy()

        ratio = fps / MODEL_FPS                      # the model works at 30 frames per second
        moments = np.arange(0, (frames - 1) / ratio + 1e-6) * ratio
        count = len(moments)

        def tensor(values: np.ndarray):
            return torch.from_numpy(np.asarray(values)).float()

        turn, focal = turn_at(obs["W"], moments).as_matrix(), resample(obs["K"], count, ratio)
        intrinsics = np.zeros((count, 3, 3))
        intrinsics[:, 0, 0], intrinsics[:, 1, 1], intrinsics[:, 0, 2], intrinsics[:, 1, 2], intrinsics[:, 2, 2] = *focal.T, 1
        points = np.concatenate([resample(coco, count, ratio), np.repeat(resample(trust, count, ratio)[:, None, None], len(COCO), axis=1)], axis=2)
        found = self.model.predict({"length": torch.tensor(count), "bbx_xys": tensor(resample(squares.numpy(), count, ratio)), "kp2d": tensor(points),
                                    "K_fullimg": tensor(intrinsics), "cam_angvel": compute_cam_angvel(tensor(turn)),
                                    "f_imgseq": tensor(resample(features, count, ratio))}, static_cam=False)["smpl_params_incam"]
        found = {name: values.detach().cpu().float().numpy() for name, values in found.items()}

        back = np.minimum(np.arange(frames) / ratio, count - 1)
        in_pitch = np.einsum("nji,njk->nik", turn, Rotation.from_rotvec(found["global_orient"]).as_matrix())
        joints = Rotation.from_rotvec(found["body_pose"].reshape(-1, 3)).as_matrix().reshape(count, 21, 3, 3)
        return {"root": turn_at(in_pitch, back).as_rotvec(), "body": np.stack([turn_at(joints[:, k], back).as_rotvec() for k in range(21)], axis=1),
                "betas": found["betas"].mean(axis=0)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    parser.add_argument("--players", required=True, type=lambda text: text.split(","))
    parser.add_argument("--home", default="models/gvhmr", help="folder with src/ (the code of GVHMR and its weights)")
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    fps = scene_file.read_scene(config.scene).meta["fps"]
    folders = {player: config.player_dir(player).resolve() for player in args.players}
    source = str((Path(args.home) / "src").resolve())
    model = None

    def work(player: str) -> None:
        nonlocal model
        folder, start = folders[player], time.time()
        if (folder / "learned.npz").exists():
            return
        with np.load(folder / "obs.npz") as content:
            obs = dict(content)
        readings = int((~np.isnan(obs["k2"][:, 0, 0])).sum())
        result = {}
        if readings >= MIN_READINGS:
            if model is None:
                import torch
                torch.load = partial(torch.load, weights_only=True)      # never run code from a checkpoint
                sys.path.insert(0, source)
                os.chdir(source)                     # the model reads its files relative to its own folder
                model = Gvhmr()
            result = model.move(folder, obs, fps)
        atomic_write.save_npz(folder / "learned.npz", readings=readings, **result)
        print(player, f"{readings} readings,", "movement found" if result else "hardly seen", round(time.time() - start), "s", flush=True)
    return scene_file.for_each(folders, work)


if __name__ == "__main__":
    sys.exit(main())
