#!/usr/bin/env python3
"""Where each visible attribute of a figure comes from: measured in the video, taken from an image-AI view, or a default.

Every tool that writes an attribute of a figure records its origin with `record` into `meta.looks.origin`:

    {"version": 1, "players": {"own-6": {"skin": {"origin": "measured", "source": "video-calibration"}, ...}},
     "scene": {"light": {"origin": "default", "source": "unrecorded"}}}

The attribute list is fixed here and mirrored in web/app/lib/scene/provenance.ts (tests/test_provenance.py keeps the two equal). A visible
attribute without an entry counts as `default` with source `unrecorded`: never silently as measured. Data model: specs/019-photoreal-
recreation/data-model.md ("Attribute origin"). Tests: tests/test_provenance.py.

CLI (US5, later): `--derive` fills the block for scenes built before, `--summary` prints the shares.
"""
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
