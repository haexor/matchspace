"""Reference points for the evaluation (T021): positions on the pitch that are known without any detector.

A JSON file, positions in pitch coordinates (metres, origin at the centre spot, x along the pitch, y across, z up), times in seconds on the
evaluation timeline (0 = the start flash, see flash.py):

    {"pitch": {"length": 105, "width": 68},
     "points": [{"id": "corner-1", "kind": "marking", "position": [-52.5, -34, 0]},
                {"id": "player-a", "kind": "person", "position": [41.5, 0, 0], "from": 12.0, "to": 25.0},
                {"id": "ball-1", "kind": "ball", "position": [0, 0, 0.11], "from": 12.0, "to": 25.0}]}

`marking` points are fixed landmarks (corners, penalty spots), `person` a person standing still on a marked position, `ball` a ball lying
or held still at a known place. Persons and balls need `from` and `to`.
"""
import json
import math
from dataclasses import dataclass
from pathlib import Path

KINDS = ("marking", "person", "ball")
MARGIN = 10.0            # metres a point may lie outside the pitch (a person standing behind the line)


class ReferenceError(ValueError):
    pass


@dataclass(frozen=True)
class ReferencePoint:
    id: str
    kind: str
    position: tuple
    start: float | None = None
    end: float | None = None

    def active(self, time_s):
        return self.start is None or self.start <= time_s <= self.end


@dataclass(frozen=True)
class Reference:
    length: float
    width: float
    points: tuple

    def of_kind(self, kind):
        return [p for p in self.points if p.kind == kind]

    def at(self, kind, time_s):
        return [p for p in self.points if p.kind == kind and p.active(time_s)]


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ReferenceError(f"{what} must be a finite number")
    return float(value)


def parse(raw):
    if not isinstance(raw, dict):
        raise ReferenceError("a reference file is a JSON object")
    pitch = raw.get("pitch") or {}
    length, width = _number(pitch.get("length", 105.0), "pitch length"), _number(pitch.get("width", 68.0), "pitch width")
    if length <= 0 or width <= 0:
        raise ReferenceError("pitch length and width must be positive")
    points, seen = [], set()
    for entry in raw.get("points", []):
        if not isinstance(entry, dict):
            raise ReferenceError("a point is a JSON object")
        name = entry.get("id")
        if not isinstance(name, str) or not name:
            raise ReferenceError("every point needs an id")
        if name in seen:
            raise ReferenceError(f"duplicate point id {name!r}")
        seen.add(name)
        kind = entry.get("kind")
        if kind not in KINDS:
            raise ReferenceError(f"{name}: kind must be one of {', '.join(KINDS)}")
        position = entry.get("position")
        if not isinstance(position, list) or len(position) != 3:
            raise ReferenceError(f"{name}: position must be [x, y, z]")
        x, y, z = (_number(v, f"{name}: position") for v in position)
        if abs(x) > length / 2 + MARGIN or abs(y) > width / 2 + MARGIN or not -1.0 <= z <= 40.0:
            raise ReferenceError(f"{name}: position is far outside the pitch")
        start = end = None
        if kind != "marking":
            if "from" not in entry or "to" not in entry:
                raise ReferenceError(f"{name}: a {kind} needs from and to")
            start, end = _number(entry["from"], f"{name}: from"), _number(entry["to"], f"{name}: to")
            if end < start:
                raise ReferenceError(f"{name}: to is before from")
        points.append(ReferencePoint(name, kind, (x, y, z), start, end))
    return Reference(length, width, tuple(points))


def load(path):
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReferenceError(f"{path} is not valid JSON: {exc}") from exc
    return parse(raw)
