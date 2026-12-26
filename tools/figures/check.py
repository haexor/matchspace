#!/usr/bin/env python3
"""One line per player: what a viewer would notice in the movement. The limits are the same for every scene.

    .venv/bin/python tools/figures/check.py SCENE.json

glide % of the running frames in which a foot slides on the grass, both % in which both do, hover longest stretch (frames) in which nothing touches the ground, image error
in units of observations.py, off % of the limbs that point elsewhere than read, speed m/s, jump longest way of the hip from one frame to the
next in m, upside % of the frames with the head below the hips. Also seen %, lean % of frames lying, height m. Writes check.json. The exit code is 0 also when a limit is passed: a person decides. Tests: tests/test_figures_check.py.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
import body_pose as bp  # noqa: E402
from figures import scene_file  # noqa: E402
from figures.motion_rules import FPS  # noqa: E402
from scene_util import segments  # noqa: E402

LIMITS = {"glide": 5, "both": 2, "hover": 12, "image": 3, "off": 8, "speed": 10, "jump": 0.45, "upside": 0}
RUN = 1.8                       # m/s: sliding shows when a player runs
MIN_RUN = 10                    # frames: with fewer the whole scene counts
UPSIDE = 0.2                    # m: a head this far below the hips, which no fall brings about
LOW, SLIDE = 0.03, 0.5          # m, m/s: a sole this low and this fast slides
OFF_ANGLE, LYING = 60, 60       # degrees
# SMPL-X joints and MHR70 points of the upper arms, thighs and shins
LIMBS = (((16, 18), (bp.L_SHOULDER, bp.L_ELBOW)), ((17, 19), (bp.R_SHOULDER, bp.R_ELBOW)), ((1, 4), (bp.L_HIP, bp.L_KNEE)), ((2, 5), (bp.R_HIP, bp.R_KNEE)),
         ((4, 7), (bp.L_KNEE, bp.L_ANKLE)), ((5, 8), (bp.R_KNEE, bp.R_ANKLE)))


def angle(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Degrees between vectors (n, 3)."""
    return np.degrees(np.arccos(np.clip((a * b).sum(axis=1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1), -1, 1)))


def percent(mask: np.ndarray) -> float:
    return float(mask.mean() * 100) if mask.size else 0.0


def measure(motion: dict, readings: np.ndarray) -> dict[str, float]:
    """The numbers of one player. motion: motion.npz, readings (frames, 70, 3): rel of obs.npz."""
    seen, soles, joints = motion["seen"], motion["sole"], motion["joints"]
    speed = np.linalg.norm(np.gradient(soles[..., :2], axis=0), axis=-1) * FPS
    step = np.gradient(motion["hip"][:, :2], axis=0)
    pace = np.linalg.norm(uniform_filter1d(step, 9, axis=0), axis=1) * FPS
    slides = (soles[..., 2] < LOW) & (speed > SLIDE)
    feet = np.stack([slides[:, :2].any(axis=1), slides[:, 2:].any(axis=1)], axis=1)
    running = pace > RUN
    counted = feet[running] if running.sum() > MIN_RUN else feet
    off = [angle(joints[seen, b] - joints[seen, a], readings[seen, d] - readings[seen, c]) > OFF_ANGLE for (a, b), (c, d) in LIMBS]
    trunk = joints[:, 12] - joints[:, 0]
    return {"seen": round(percent(seen)), "run": int(running.sum()), "glide": round(percent(counted.any(axis=1))), "both": round(percent(counted.all(axis=1))),
            "hover": max((end - start for start, end in segments(motion["low"] > LOW, 1)), default=0),
            "image": round(float(np.median(motion["error"][seen])), 1) if seen.any() else 0.0, "off": round(percent(np.array(off)), 1),
            "speed": round(float(np.percentile(pace, 99)), 1), "lean": round(percent(angle(trunk, np.tile([0, 0, 1.0], (len(trunk), 1))) > LYING)),
            "jump": round(float(np.linalg.norm(np.diff(motion["hip"][:, :2], axis=0), axis=1).max(initial=0)), 2),
            "upside": round(percent(joints[:, 15, 2] < joints[:, 0, 2] - UPSIDE), 1),
            "height": round(float((joints[:, 15, 2] - soles[..., 2].min(axis=1)).max()), 2)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    args = parser.parse_args(argv)
    config, report = scene_file.load(args.scene), {}
    for path in sorted(config.out.glob("*/motion.npz")):
        with np.load(path) as motion, np.load(path.with_name("obs.npz")) as obs:
            values = measure(dict(motion), obs["rel"])
        passed = [name for name, limit in LIMITS.items() if values[name] > limit]
        report[path.parent.name] = {**values, "over": passed}
        print(path.parent.name, " ".join(f"{name}={value}" for name, value in values.items()), "|", ", ".join(passed) or "ok")
    atomic_write.write_json(config.out / "check.json", report, trailing_newline=True, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
