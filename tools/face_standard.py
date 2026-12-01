#!/usr/bin/env python3
"""Standard face per player, and whether the player's individual face may be shown (019 US4, FR-016, FR-016a, owner decision 3).

    python tools/face_standard.py web/data/SCENE [--models web/models/player] [--dry-run]

The template is built with a few standard faces (tools/template_presets.json `standardFaces`, morph targets of the head; the build
measures each face's head shape, width at the eyes / head height, into the models' presets.json `built.<default>.faces`). Each player gets the face
nearest to their measured head shape (`looks.faceVideo.<p>.shape`, else the median of their team, else of everybody); among faces
about equally near (SHAPE_TIE) the one least used in the team so far, so team-mates differ. Skin tone only tints the face in the
viewer: facial features are never chosen by it.

Gate (FR-016a): the individual face (the image-AI face of tools/face_atlas.py) is used only when the video holds enough image
information about the face: `looks.faceVideo.<p>` measured from at least MIN_FRAMES frontal frames. Otherwise the standard face is shown
(`use: true`) with the reason, and the origin `faceDetail` is `default, standard-face`. Writes `looks.faceStandard.<p> = { face, shape,
use, reason }`. Tests: tests/test_face_standard.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import provenance  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MIN_FRAMES = 6         # frontal frames of tools/face_video.py for an individual face
SHAPE_TIE = 0.02       # faces whose shape is this close to the nearest count as equally near
SOURCE = "standard-face"


def reference_shapes(shapes: dict, teams: dict) -> dict:
    """{player: shape used}: the measured one, else the team's median, else everybody's median (None when nobody was measured)."""
    measured = {p: s for p, s in shapes.items() if s is not None}
    everybody = float(np.median(list(measured.values()))) if measured else None
    out = {}
    for p, s in shapes.items():
        if s is not None:
            out[p] = s
            continue
        team = [v for q, v in measured.items() if teams.get(q) == teams.get(p)]
        out[p] = float(np.median(team)) if team else everybody
    return out


def pick(shapes: dict, teams: dict, faces: dict) -> dict:
    """{player: face name}: nearest face by head shape; equally near faces spread over each team (players in id order)."""
    names = sorted(faces)
    middle = float(np.median([faces[n] for n in names]))
    used, out = {}, {}
    for p in sorted(shapes):
        s = middle if shapes[p] is None else shapes[p]
        d = {n: abs(faces[n] - s) for n in names}
        best = min(d.values())
        near = [n for n in names if d[n] <= best + SHAPE_TIE]
        count = used.setdefault(teams.get(p), {})
        choice = min(near, key=lambda n: (count.get(n, 0), d[n], n))
        count[choice] = count.get(choice, 0) + 1
        out[p] = choice
    return out


def gate(meta: dict, player: str) -> tuple:
    """(use the standard face, reason) for one player."""
    looks = meta.get("looks", {})
    video = (looks.get("faceVideo") or {}).get(player) or {}
    individual = (looks.get("face") or {}).get(player) or {}
    enough = video.get("source") == "video" and (video.get("frames") or 0) >= MIN_FRAMES
    if not individual.get("file"):
        return True, "no individual face"
    if not enough:
        return True, f"too little image information ({video.get('frames') or 0} frontal frames, {MIN_FRAMES} needed)"
    return False, "individual face"


def run(meta: dict, faces: dict) -> dict:
    """Writes looks.faceStandard and the origins; returns it."""
    players = [e for e in meta.get("entities", []) if e.get("kind") == "player"]
    video = meta.get("looks", {}).get("faceVideo") or {}
    teams = {e["id"]: e.get("team") for e in players}
    shapes = reference_shapes({p: (video.get(p) or {}).get("shape") for p in teams}, teams)
    chosen = pick(shapes, teams, faces)
    out = {}
    for p in teams:
        use, reason = gate(meta, p)
        out[p] = {"face": chosen[p], "shape": None if shapes[p] is None else round(shapes[p], 4), "use": use, "reason": reason}
        if use:
            provenance.record(meta, p, "faceDetail", "default", SOURCE)
    meta.setdefault("looks", {})["faceStandard"] = out
    return out


def built_faces(models: Path) -> dict:
    listing = models / "presets.json"
    data = json.loads(listing.read_text()) if listing.exists() else {}
    faces = ((data.get("built") or {}).get(data.get("default")) or {}).get("faces")
    if not faces:
        raise SystemExit(f"{listing}: no standard faces built (python tools/template_build.py youth-14-male)")
    return {name: float(v["shape"]) for name, v in faces.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--models", default=str(ROOT / "web" / "models" / "player"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    path = Path(a.scene) / "meta.json"
    meta = json.loads(path.read_text())
    out = run(meta, built_faces(Path(a.models)))
    for p, v in out.items():
        print(f"{p:16s} {v['face']:14s} shape {v['shape']}  {'standard' if v['use'] else 'individual'}  ({v['reason']})")
    if not a.dry_run:
        atomic_write.write_json(path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
