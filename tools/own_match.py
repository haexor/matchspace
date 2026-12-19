#!/usr/bin/env python3
"""Own match folder without Veo: from a small match description (match.json) and the camera.

Replaces the Veo base match as the foundation for scenes (specs/003-own-reference/contracts/match-description.md):
periods with kick-off in the video and clock, pitch dimensions, teams. No movement data and no person names.
Aerial image and backdrop are written afterwards by tools/veo_ground.py and tools/veo_backdrop.py into the same folder.
A broadcast camera file (feature 032) gives a pitch that was not measured but assumed (105 × 68 m): the folder keeps that mark, and gets no
aerial image or backdrop (the viewer draws its standard pitch).

Usage:
    .venv/bin/python tools/own_match.py MATCH.json CAMERA.json MATCH_DIR
"""
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import atomic_write

TEAMS = ("own", "opponent", "referee")
KEYS = {"name", "teams", "periods"}
TRACKS = {"file": "tracks.bin", "dtype": "int16le", "layout": "frame, entity, [x, y, z]", "scale": 0.01, "missing": -32768}


class DescriptionError(ValueError):
    """The match description is invalid."""


def load_description(path: str | Path) -> dict:
    """Reads and checks match.json: only name, teams (own, opponent, referee with name and #rrggbb), periods ascending."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise DescriptionError(f"Match description {path} is not readable: {error}") from error
    if not isinstance(data, dict) or set(data) != KEYS:
        raise DescriptionError(f"Match description needs exactly the fields {', '.join(sorted(KEYS))} (no persons)")
    if not isinstance(data["name"], str):
        raise DescriptionError("name must be a text")
    teams = data["teams"]
    if not isinstance(teams, dict) or set(teams) != set(TEAMS):
        raise DescriptionError(f"teams needs exactly {', '.join(TEAMS)}")
    for team, t in teams.items():
        if not isinstance(t, dict) or set(t) != {"name", "color"} or not re.fullmatch(r"#[0-9a-fA-F]{6}", str(t["color"])):
            raise DescriptionError(f"teams.{team}: name and color as #rrggbb")
    periods = data["periods"]
    if not isinstance(periods, list) or not periods:
        raise DescriptionError("periods: at least one period")
    for p in periods:
        if not isinstance(p, dict) or set(p) != {"id", "videoStartS", "clockStartS"}:
            raise DescriptionError("periods: each with id, videoStartS (kick-off in the video, s), clockStartS (match time at kick-off, s)")
    starts = [p["videoStartS"] for p in periods]
    if starts != sorted(starts) or len(set(starts)) != len(starts):
        raise DescriptionError("periods must be ascending by videoStartS")
    return data


def period_at(periods: Sequence[Mapping], start: float) -> tuple[Mapping, float]:
    """Period of a scene from video second start (last kick-off before it) and match time at its beginning."""
    before = [p for p in periods if p["videoStartS"] <= start]
    if not before:
        raise DescriptionError(f"Video second {start} lies before the first kick-off")
    p = max(before, key=lambda p: p["videoStartS"])
    return p, p.get("clockStartS", 0) + (start - p["videoStartS"])


def build_meta(desc: Mapping, pitch: Mapping) -> dict:
    """meta.json of an own match folder (format matchspace-track 1) without movement data. A pitch marked `assumed` keeps the mark."""
    return {
        "format": "matchspace-track", "version": 1, "fps": 25, "frames": 0,
        "pitch": {"length": float(pitch["length"]), "width": float(pitch["width"]), "markings": "standard",
                  **({"assumed": True} if pitch.get("assumed") else {})},
        "teams": {team: dict(desc["teams"][team]) for team in TEAMS},
        "periods": [{"id": p["id"], "startFrame": 0, "endFrame": 0, "videoStartS": p["videoStartS"], "clockStartS": p["clockStartS"]}
                    for p in desc["periods"]],
        "entities": [{"id": "ball", "kind": "ball"}],
        "tracks": dict(TRACKS),
        "source": {"name": desc["name"], "notes": "Own match folder without Veo (tools/own_match.py); only a base for scenes."},
    }


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        raise SystemExit(__doc__)
    desc = load_description(args[0])
    pitch = json.loads(Path(args[1]).read_text())["pitch"]
    out = Path(args[2])
    out.mkdir(parents=True, exist_ok=True)
    meta = build_meta(desc, pitch)
    old = out / "meta.json"
    if old.exists():   # keep aerial image and backdrop from an earlier run
        before = json.loads(old.read_text()).get("pitch", {})
        meta["pitch"].update({k: v for k, v in before.items() if k in ("texture", "backdrop")})
    atomic_write.write_json(old, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"Match folder {out}: {len(meta['periods'])} periods, pitch {meta['pitch']['length']:.1f} × {meta['pitch']['width']:.1f} m")


if __name__ == "__main__":
    main()
