"""Reference for ball contacts of a scene: contacts confirmed by a human, against which the automatic detection is measured.

The reference is tied to the video time (frame in the scene video), not to tracks of the analysis: a new analysis changes nothing about it, a
re-finding as with the person reference (tools/reference.py) is not necessary. The player is only noted via the box in the frame, never
via a name. The file contains no images and, like all video data, stays local.

Format (JSON):
  {"version": 1, "scene": "4928_45s", "fps": 29.97,
   "contacts": [{"frame": 790, "kind": "pass", "part": "right-foot", "box": [lens, x1, y1, x2, y2]}],
   "unseen": [[from_frame, to_frame]],         # ball not visible (does not count against the detection)
   "flights": [{"from": 93, "to": 117, "apex": 3.2}]}   # only where confirmed; height in metres
kind: touch (touch while dribbling), pass, shot, header, loss, win; part: right-foot, left-foot, head, body, other.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402

VERSION = 1
KINDS = ("touch", "pass", "shot", "header", "loss", "win")
PARTS = ("right-foot", "left-foot", "head", "body", "other")


def new(scene: str, fps: float) -> dict:
    return {"version": VERSION, "scene": scene, "fps": fps, "contacts": [], "unseen": [], "flights": []}


def add_contact(ref: dict, frame: int, kind: str, part: str | None = None, box: list | None = None) -> dict:
    """Add a contact or, for the same frame, replace it (the user corrects)."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind: {kind}")
    if part is not None and part not in PARTS:
        raise ValueError(f"unknown body part: {part}")
    ref["contacts"] = [c for c in ref["contacts"] if c["frame"] != frame]
    ref["contacts"].append({"frame": int(frame), "kind": kind, "part": part, "box": box})
    ref["contacts"].sort(key=lambda c: c["frame"])
    return ref


def remove_contact(ref: dict, frame: int) -> dict:
    ref["contacts"] = [c for c in ref["contacts"] if c["frame"] != frame]
    return ref


def validate(ref: dict) -> list:
    """Problems of the file as a list of texts (empty = fine). No names and images: only known keys."""
    bad = []
    if ref.get("version") != VERSION:
        bad.append(f"version {ref.get('version')} unknown")
    allowed = {"version", "scene", "fps", "contacts", "unseen", "flights"}
    bad += [f"unexpected key: {k}" for k in ref if k not in allowed]
    for c in ref.get("contacts", []):
        extra = set(c) - {"frame", "kind", "part", "box"}
        if extra:
            bad.append(f"contact {c.get('frame')}: unexpected keys {sorted(extra)}")
        if c.get("kind") not in KINDS:
            bad.append(f"contact {c.get('frame')}: kind {c.get('kind')}")
        if c.get("part") is not None and c["part"] not in PARTS:
            bad.append(f"contact {c.get('frame')}: body part {c.get('part')}")
    return bad


def save(ref: dict, path) -> None:
    problems = validate(ref)
    if problems:
        raise ValueError("; ".join(problems))
    atomic_write.write_json(path, ref, trailing_newline=True, indent=1, ensure_ascii=False)


def load(path) -> dict:
    ref = json.loads(Path(path).read_text())
    problems = validate(ref)
    if problems:
        raise ValueError("; ".join(problems))
    return ref
