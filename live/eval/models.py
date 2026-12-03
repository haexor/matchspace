"""Candidate detection and pose models for the board evaluation (T019, R3), each with its licence for the decision in T028.

The licence texts below are what the projects state today; the exact release has to be checked again before one is shipped (R3). `decoder`
says which output the detector code can read: `yolo-head` models run in live/unit/detector.py now, the others need an adapter that the
harness reports as missing instead of skipping silently.
"""
from dataclasses import dataclass
from pathlib import Path

ROLES = ("detector", "pose", "both")


@dataclass(frozen=True)
class Candidate:
    name: str
    role: str                     # detector (persons, ball), pose (persons with 17 keypoints), both
    family: str
    licence: str
    permissive: bool              # usable in a hosted product without source obligations
    decoder: str                  # yolo-head or an adapter name that does not exist yet
    note: str = ""

    @property
    def runnable(self):
        return self.decoder == "yolo-head"

    def path(self, folder="models"):
        return Path(folder) / f"{self.name}.onnx"


_YOLO_LICENCE = "AGPL-3.0 (Ultralytics; an enterprise licence exists)"


def _yolo(name, role, note=""):
    return Candidate(name, role, "YOLO11", _YOLO_LICENCE, False, "yolo-head", note)


CANDIDATES = (
    _yolo("yolo11n", "detector", "smallest, for the fastest boards"),
    _yolo("yolo11s", "detector"),
    _yolo("yolo11m", "detector", "the repository's detector benchmark default (tools/detector_bench.py)"),
    _yolo("yolo11l", "detector"),
    _yolo("yolo11x", "detector"),
    _yolo("yolo11m-pose", "pose"),
    _yolo("yolo11x-pose", "pose", "the model the offline pipeline uses for keypoints (tools/looks_from_photo.py)"),
    Candidate("rtdetrv2-r18", "detector", "RT-DETR", "Apache-2.0", True, "rtdetr",
              "set-based output without non-maximum suppression: needs a decoder before the harness can run it"),
    Candidate("rtmpose-m", "pose", "RTMPose", "Apache-2.0", True, "simcc",
              "top-down: runs on person crops and returns SimCC coordinates, so it needs a crop stage and a decoder"),
)


def get(name):
    for candidate in CANDIDATES:
        if candidate.name == name:
            return candidate
    raise KeyError(f"unknown model {name!r}; known: {', '.join(c.name for c in CANDIDATES)}")


def by_role(role):
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    return [c for c in CANDIDATES if c.role in (role, "both")]


def runnable():
    return [c for c in CANDIDATES if c.runnable]


def missing_adapters():
    """The candidates the harness cannot run yet, with the reason, so that the evaluation report lists them."""
    return {c.name: f"needs the {c.decoder} decoder" for c in CANDIDATES if not c.runnable}
