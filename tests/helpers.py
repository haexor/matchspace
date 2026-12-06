"""Makes the tools under tools/ importable for the tests (they are not a package), and test poses shared by several test files."""
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import numpy as np  # noqa: E402

from synth_poses import I  # noqa: E402


def standing(frames=3):
    """Upright figure, arms hang beside the trunk (pelvis 0.95 m, neck 1.52 m; z up, front is −y)."""
    p = np.zeros((frames, 20, 3))
    pts = {"pelvis": (0, 0, 0.95), "neck": (0, 0, 1.52), "head": (0, 0, 1.68), "nose": (0, -0.1, 1.70),
           "lShoulder": (0.18, 0, 1.46), "rShoulder": (-0.18, 0, 1.46), "lElbow": (0.24, 0, 1.2), "rElbow": (-0.24, 0, 1.2),
           "lWrist": (0.25, 0, 0.95), "rWrist": (-0.25, 0, 0.95), "lHip": (0.09, 0, 0.95), "rHip": (-0.09, 0, 0.95),
           "lKnee": (0.09, 0, 0.5), "rKnee": (-0.09, 0, 0.5), "lAnkle": (0.09, 0, 0.1), "rAnkle": (-0.09, 0, 0.1),
           "lHeel": (0.09, 0.05, 0.02), "rHeel": (-0.09, 0.05, 0.02), "lToe": (0.09, -0.15, 0.02), "rToe": (-0.09, -0.15, 0.02)}
    for name, xyz in pts.items():
        p[:, I[name]] = xyz
    return p


FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "joint-angles.json"


def fixture():
    """The shared joint-angle fixture (feature 027): poses built from known angles, read by Python and the viewer."""
    import json
    return json.loads(FIXTURE_PATH.read_text())


def fixture_angles(index):
    """Angles (tools/joint_angles.py) of one fixture pose."""
    import joint_angles
    return joint_angles.angles(np.array(fixture()["poses"][index]["joints"], float))
