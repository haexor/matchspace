"""A synthetic walker and runner along x for the gait tests of feature 027 (tests/test_gait_nature.py).

Each foot stands on its footprint for `stance` of every double step: it lands toes up (`landing` degrees) rolling onto the heel, stands
flat, and pushes off over the toe (`push` degrees, toes down) in the last quarter of the stance; in the swing the ankle follows an arc of
`lift` m to the next footprint. Knees from the distance of hip and ankle (thigh 0.43, shank 0.42, the knee in front), the pelvis at
`pelvis` m, the trunk leaning `lean` degrees forward, the arms swinging `arms` (+1 opposite to the legs, -1 with them, 0 still).
Returns world joints (T, 20, 3) and ground positions (T, 2) at FPS.
"""
import math

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
from synth_poses import I  # noqa: E402

FPS = 25
THIGH, SHANK = 0.43, 0.42
HEEL, TOE = np.array([-0.05, -0.06]), np.array([0.17, -0.06])    # heel and toe from the ankle (forward, up) on a flat foot


def _foot(ankle_x, ankle_z, pitch):
    """Heel and toe (x, z) of a foot whose ankle is at (ankle_x, ankle_z), pitched `pitch` degrees (+ toes up)."""
    c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    rot = np.array([[c, -s], [s, c]])
    base = np.array([ankle_x, ankle_z])
    return base + rot @ HEEL, base + rot @ TOE


def _knee(hip, ankle):
    """Knee (x, z) between hip and ankle with the knee in front of their line."""
    d = ankle - hip
    dist = min(np.linalg.norm(d), THIGH + SHANK - 1e-6)
    along = (THIGH ** 2 - SHANK ** 2 + dist ** 2) / (2 * dist)
    off = math.sqrt(max(THIGH ** 2 - along ** 2, 0))
    u = d / np.linalg.norm(d)
    normal = np.array([-u[1], u[0]])          # left of the downward line = forward
    if normal[0] < 0:
        normal = -normal
    return hip + u * along + normal * off


def _about(point, offset, pitch):
    """Ankle (x, z) of a foot pitched `pitch` degrees that touches the ground at `point` with its heel or toe (`offset` from the ankle)."""
    c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    return point - np.array([[c, -s], [s, c]]) @ offset


def walker(seconds=6.0, speed=1.4, step=14, stance=17, pelvis=0.92, lift=0.07, landing=15.0, push=50.0, lean=5.0, arms=1.0, swing=0.25):
    T = int(seconds * FPS)
    t = np.arange(T)
    pos = np.column_stack([speed * t / FPS, np.zeros(T)])
    world = np.zeros((T, 20, 3))
    cycle = 2 * step
    for side, offset, y in (("l", 0, 0.1), ("r", step, -0.1)):
        for f in t:
            k = (f - offset) // cycle
            into = (f - offset) - k * cycle
            mid = k * cycle + offset + stance // 2
            print_x = speed * mid / FPS
            if into < stance:
                share = into / stance
                if share < 0.15:                                   # landing: roll from the heel onto the flat foot
                    pitch = landing * (1 - share / 0.15)
                    ankle = _about(np.array([print_x + HEEL[0], 0.02]), HEEL, pitch)
                elif share > 0.75:                                 # push-off: the heel rises about the toe
                    pitch = -push * (share - 0.75) / 0.25
                    ankle = _about(np.array([print_x + TOE[0], 0.02]), TOE, pitch)
                else:
                    pitch = 0.0
                    ankle = np.array([print_x, 0.08])
            else:                                                  # swing: from the toe-off to the next heel strike
                share = (into - stance) / (cycle - stance)
                start = _about(np.array([print_x + TOE[0], 0.02]), TOE, -push * (stance - 1 - 0.75 * stance) / (0.25 * stance))
                end = _about(np.array([speed * (mid + cycle) / FPS + HEEL[0], 0.02]), HEEL, landing)
                ease = 0.5 - 0.5 * math.cos(math.pi * share)
                ankle = start + (end - start) * ease + np.array([0, lift * math.sin(math.pi * share)])
                pitch = -push + (push + landing) * share
            heel, toe = _foot(ankle[0], ankle[1], pitch)
            world[f, I[side + "Ankle"]] = (ankle[0], y, ankle[1])
            world[f, I[side + "Heel"]] = (heel[0], y, heel[1])
            world[f, I[side + "Toe"]] = (toe[0], y, toe[1])
    tilt = math.radians(lean)
    trunk = np.array([math.sin(tilt), 0, math.cos(tilt)])
    for f in t:
        p = np.array([pos[f, 0], 0, pelvis])
        world[f, I["pelvis"]] = p
        world[f, I["neck"]] = p + 0.52 * trunk
        world[f, I["head"]] = p + 0.69 * trunk
        world[f, I["nose"]] = world[f, I["head"]] + (0.1, 0, 0)
        for side, y in (("l", 0.1), ("r", -0.1)):
            hip = p + (0, y, 0)
            world[f, I[side + "Hip"]] = hip
            ankle = world[f, I[side + "Ankle"]]
            k = _knee(hip[[0, 2]], ankle[[0, 2]])
            world[f, I[side + "Knee"]] = (k[0], y, k[1])
        for side, y, other in (("l", 0.18, "l"), ("r", -0.18, "r")):
            shoulder = world[f, I["neck"]] + (0, y, -0.03)
            world[f, I[side + "Shoulder"]] = shoulder
            reach = world[f, I[other + "Ankle"], 0] - p[0]       # the leg's own swing: the arm of the same side goes the other way
            a = -arms * swing * reach / 0.4
            down = np.array([math.sin(a), 0, -math.cos(a)])
            world[f, I[side + "Elbow"]] = shoulder + 0.28 * down
            fore = np.array([math.sin(a + 0.35), 0, -math.cos(a + 0.35)])
            world[f, I[side + "Wrist"]] = world[f, I[side + "Elbow"]] + 0.25 * fore
    return world, pos


def runner(**kw):
    """A run at 4 m/s (band run): 166 steps a minute, a short stance, a high swing, the trunk leaning 10°."""
    args = dict(speed=4.0, step=9, stance=6, pelvis=0.86, lift=0.30, landing=10.0, push=50.0, lean=10.0, swing=0.35)
    args.update(kw)
    return walker(**args)
