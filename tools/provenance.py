#!/usr/bin/env python3
"""Where each visible attribute of a figure comes from: measured in the video, taken from an image-AI view, or a default.

Every tool that writes an attribute of a figure records its origin with `record` into `meta.looks.origin`:

    {"version": 1, "players": {"own-6": {"skin": {"origin": "measured", "source": "video-calibration"}, ...}},
     "scene": {"light": {"origin": "default", "source": "unrecorded"}}}

The attribute list is fixed here and mirrored in web/app/lib/scene/provenance.ts (tests/test_provenance.py keeps the two equal). A visible
attribute without an entry counts as `default` with source `unrecorded`: never silently as measured. Data model: specs/019-photoreal-
recreation/data-model.md ("Attribute origin"). Tests: tests/test_provenance.py.

CLI (US5):
    python tools/provenance.py web/data/SCENE --derive [--dry-run]     fills the block for a scene built before (rules in `derive`)
    python tools/provenance.py web/data/SCENE --summary                shares per origin and the attributes still unrecorded
`--derive` never overwrites an entry a tool recorded. Tests: tests/test_provenance_derive.py.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ATTRIBUTES = ("height", "proportions", "girth", "hairStyle", "hairColour", "skin", "shirt", "shorts", "socks", "sleeves", "baseLayer",
              "gloves", "boots", "number", "numberPrint", "lettering", "faceSkin", "faceShape", "hairline", "faceDetail")
SCENE_ATTRIBUTES = ("light", "pitch")
ORIGINS = ("measured", "image-ai", "default")
VERSION = 1
UNRECORDED = "unrecorded"


def _block(meta: dict) -> dict:
    block = meta.setdefault("looks", {}).setdefault("origin", {})
    block.setdefault("version", VERSION)
    block.setdefault("players", {})
    block.setdefault("scene", {})
    return block


def _entry(origin: str, source: str) -> dict:
    if origin not in ORIGINS:
        raise ValueError(f"origin {origin!r} is not one of {ORIGINS}")
    if not isinstance(source, str) or not source:
        raise ValueError("source must be a short non-empty token")
    return {"origin": origin, "source": source}


def record(meta: dict, player: str, attribute: str, origin: str, source: str) -> None:
    """Records the origin of a player's attribute (replaces an earlier entry)."""
    if attribute not in ATTRIBUTES:
        raise ValueError(f"unknown attribute {attribute!r}")
    _block(meta)["players"].setdefault(player, {})[attribute] = _entry(origin, source)


def record_scene(meta: dict, attribute: str, origin: str, source: str) -> None:
    """Records the origin of a scene attribute (light, pitch)."""
    if attribute not in SCENE_ATTRIBUTES:
        raise ValueError(f"unknown scene attribute {attribute!r}")
    _block(meta)["scene"][attribute] = _entry(origin, source)


def origin_of(meta: dict, player: str, attribute: str) -> dict:
    """The recorded entry, or default/unrecorded."""
    block = meta.get("looks", {}).get("origin", {})
    return block.get("players", {}).get(player, {}).get(attribute) or {"origin": "default", "source": UNRECORDED}


def shares(meta: dict) -> dict:
    """Shares of the three origins over all (player, attribute) pairs and the scene attributes; they add up to 1."""
    players = [e["id"] for e in meta.get("entities", []) if e.get("kind") == "player"]
    counts = {o: 0 for o in ORIGINS}
    for p in players:
        for a in ATTRIBUTES:
            counts[origin_of(meta, p, a)["origin"]] += 1
    scene = meta.get("looks", {}).get("origin", {}).get("scene", {})
    for a in SCENE_ATTRIBUTES:
        counts[(scene.get(a) or {"origin": "default"})["origin"]] += 1
    total = sum(counts.values())
    return {o: (counts[o] / total if total else 0.0) for o in ORIGINS}


def _source_origin(source):
    """Origin of a `source` token written by the looks tools: ai-* is image-AI, an empty one default, anything else measured."""
    if not source or source in ("default", "template", "none"):
        return None
    return "image-ai" if str(source).startswith("ai-") else "measured"


def derive(meta: dict) -> list:
    """Origins of a scene built before, from its existing fields (research R15). Returns [(player or "scene", attribute, origin, source)];
    entries already recorded are left out (a tool's record wins)."""
    looks = meta.get("looks", {})
    block = looks.get("origin", {})
    hair, face, skin = looks.get("hair", {}), looks.get("face", {}), looks.get("skin", {})
    photo, kit = looks.get("fromPhoto", {}), looks.get("kit", {})
    sheets, worn = kit.get("teams", {}), kit.get("players", {})
    out = []
    for e in (e for e in meta.get("entities", []) if e.get("kind") == "player"):
        p, build, rules = e["id"], e.get("build") or {}, {}
        rules["height"] = ("measured", "joints") if build.get("heightM") else ("default", "template")
        rules["proportions"] = ("measured", "joints") if any(k in build for k in ("shoulder", "hip", "torso")) else ("default", "template")
        rules["girth"] = ("measured", "body_girth") if build.get("girth") is not None else ("default", "template")
        h = hair.get(p) or {}
        hair_origin = _source_origin(h.get("source"))
        rules["hairStyle"] = (hair_origin, h["source"]) if hair_origin else ("default", "template")
        rules["hairColour"] = rules["hairStyle"]
        sampled = p in (looks.get("skinLight") or {}).get("players", {})   # tools/skin_video.py, else tools/looks_calibrate.py
        rules["skin"] = ("measured", "video-samples" if sampled else "video-calibration") if p in looks.get("skinVideo", {}) \
            else ("image-ai", "ai-views") if p in photo \
            else (("measured", "video-texture") if p in skin else ("default", "template"))
        if e.get("kit"):
            garments = ("measured", "video-mask")
        elif e.get("team") in sheets:
            garments = ("image-ai", "kit-sheet")
        else:
            garments = ("default", "template")
        for a in ("shirt", "shorts", "socks", "sleeves"):
            rules[a] = garments
        for a in ("baseLayer", "gloves", "boots"):
            value = (worn.get(p) or {}).get(a) if isinstance(worn.get(p), dict) else None
            rules[a] = ("measured", "video-texture") if value else ("default", "none-seen")
        rules["number"] = ("measured", "jersey-reader") if e.get("number") is not None and not e.get("label") else ("default", "unreadable")
        team_sheet = sheets.get(e.get("team")) or {}
        rules["numberPrint"] = ("measured", "team-stack") if team_sheet.get("number") and not e.get("kit") else ("default", "template")
        rules["lettering"] = ("image-ai", "kit-sheet") if team_sheet.get("file") and not e.get("kit") else ("default", "template")
        f = face.get(p) or {}
        face_origin = _source_origin(f.get("source"))
        rules["faceDetail"] = (face_origin, f["source"]) if face_origin else ("default", "template")
        rules["faceSkin"] = (face_origin, f["source"]) if face_origin and f.get("skin") else ("default", "template")
        for a in ("faceShape", "hairline"):
            rules[a] = ("default", "template")
        recorded = block.get("players", {}).get(p, {})
        out += [(p, a, o, src) for a, (o, src) in rules.items() if a not in recorded]
    scene = block.get("scene", {})
    if "pitch" not in scene:
        texture = meta.get("pitch", {}).get("texture")
        out.append(("scene", "pitch", *(("measured", "aerial-median") if texture else ("default", "template"))))
    if "light" not in scene:
        out.append(("scene", "light", *(("measured", "player-shadows") if (meta.get("light") or {}).get("source") == "measured"
                                        else ("default", "template"))))
    return out


def apply_derived(meta: dict, entries: list) -> None:
    for who, attribute, origin, source in entries:
        if who == "scene":
            record_scene(meta, attribute, origin, source)
        else:
            record(meta, who, attribute, origin, source)


def unrecorded(meta: dict) -> Counter:
    """{attribute: number of players} whose entry is missing (counted as default, source unrecorded)."""
    players = [e["id"] for e in meta.get("entities", []) if e.get("kind") == "player"]
    return Counter(a for p in players for a in ATTRIBUTES if origin_of(meta, p, a)["source"] == UNRECORDED)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Origins of the figures' attributes: derive them for an older scene or print the shares.")
    ap.add_argument("scene")
    ap.add_argument("--derive", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.derive == a.summary:
        ap.error("give exactly one of --derive and --summary")
    path = Path(a.scene) / "meta.json"
    meta = json.loads(path.read_text())
    if a.derive:
        entries = derive(meta)
        for (o, src), n in sorted(Counter((o, src) for _, _, o, src in entries).items()):
            print(f"{n:4d}  {o:9s} {src}")
        print(f"{len(entries)} entries {'would be ' if a.dry_run else ''}written")
        if not a.dry_run:
            import atomic_write
            apply_derived(meta, entries)
            atomic_write.write_json(path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
        return 0
    for o, v in shares(meta).items():
        print(f"{o:9s} {100 * v:5.1f} %")
    missing = unrecorded(meta)
    print("unrecorded (counted as default): " + (", ".join(f"{k} ×{n}" for k, n in sorted(missing.items())) if missing else "none"))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    sys.exit(main())
