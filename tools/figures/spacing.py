#!/usr/bin/env python3
"""Takes the solved players of a scene out of each other, with the rules of tools/player_spacing.py.

    .venv/bin/python tools/figures/spacing.py SCENE.json

Reads motion.npz of every player (solve_motion.py). spacing.npz holds per player how far to move them on the ground (frames, 2), in m. Tests: tests/test_figures_check.py.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import player_spacing  # noqa: E402
from figures import scene_file  # noqa: E402
from synth_poses import NAMES  # noqa: E402

# joint of the scene -> joint of SMPL-X
JOINT = {"pelvis": 0, "neck": 12, "head": 15, "nose": 15, "lShoulder": 16, "rShoulder": 17, "lElbow": 18, "rElbow": 19, "lWrist": 20, "rWrist": 21, "lHip": 1, "rHip": 2,
         "lKnee": 4, "rKnee": 5, "lAnkle": 7, "rAnkle": 8, "lHeel": 7, "rHeel": 8, "lToe": 10, "rToe": 11}


def shifts(joints: np.ndarray, place: np.ndarray) -> tuple[np.ndarray, str]:
    """Shift (frames, players, 2) for SMPL-X joints (frames, players, 22, 3) on the pitch and the places (frames, players, 2), and what was done."""
    around = joints[:, :, [JOINT[name] for name in NAMES]].copy()
    around[..., :2] -= place[:, :, None]
    everywhere = np.ones(place.shape[:2], bool)

    def read(frames, player: int) -> np.ndarray:
        return around[frames, player]

    before = player_spacing.count(place, read, everywhere)
    shift, moved = player_spacing.separate(place, read, everywhere)
    after = player_spacing.count(place + shift, read, everywhere)
    return shift, (f"inside each other (pairs x frames, m): before {before}, after {after}, {len(moved)} contacts led around, "
                   f"largest shift {np.linalg.norm(shift, axis=2).max():.2f} m")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    args = parser.parse_args(argv)
    config = scene_file.load(args.scene)
    paths = sorted(config.out.glob("*/motion.npz"))
    if not paths:
        raise SystemExit("no motion.npz: solve the movement first")
    joints, place = [], []
    for path in paths:
        with np.load(path) as motion:
            joints.append(motion["joints"])
            place.append(motion["hip"][:, :2])
    shift, line = shifts(np.stack(joints, axis=1), np.stack(place, axis=1))
    atomic_write.save_npz(config.out / "spacing.npz", **{path.parent.name: shift[:, k] for k, path in enumerate(paths)})
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
