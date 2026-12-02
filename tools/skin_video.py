#!/usr/bin/env python3
"""Skin tone of every player from the video: face lightness against the turf, a natural skin hue (owner decision 2026-12-02).

    python tools/skin_video.py SCENE --level PITCH_LEVEL [--samples data/work/samples] [--dry-run]

The samples of tools/player_samples.py (OUT/SCENE/samples.json) hold per player and frame the median skin of a frontal face and per
frame the median turf. What the video can tell reliably is how light a player's skin is compared with the others: the same camera, the
same light. What it cannot tell is how light skin is in absolute terms (an underexposed video with a colour cast, faces 12–20 px wide
with hair and shade mixed in), and kit or line colours differ from pitch to pitch. So:

- exposure: per frame and lens the face's luminance ÷ the turf's luminance from that same frame and lens, the median over the player's frontal faces. The
  home pitch is artificial turf, whose colour stays for years, so this ratio means the same in every home game;
- level: the skin's luminance = `--level` × that ratio, its L* limited to SKIN_LIGHTNESS. Pass a level measured or judged for this
  pitch; without one the tool leaves image-AI skin unchanged. The level belongs to the pitch and the
  camera, not to a player: until the calibration cube (docs/calibration-cube/README.md) measures it, it is the owner's judgement of a few own
  players (LEVEL, LEVEL_SOURCE);
- hue: from SKIN_HUE, a* and b* of measured human skin by lightness, not from the video (its colour cast makes skin olive or green)
  and not from the image-AI face (its light-skin hue turns orange when darkened).

A player with fewer than MIN_SAMPLES frontal faces (far away, turned away) keeps the skin the figure has and gets a reason. The
forearms and knees are not used: base layers and socks over the knee make them mostly cloth.

Writes `looks.skinVideo.<p>` (sRGB 0..255; the viewer colours body and image-AI face with it), removes it for players without enough
faces, `looks.skinLight = { level, levelSource, turf, players: { p: { samples, ratio, lightness, source, reason } } }` and the skin
origins (measured, video-samples). --dry-run prints and writes nothing. Tests: tests/test_skin_video.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import provenance  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MIN_SAMPLES = 6                  # frontal faces (one per frame) a player needs
LEVEL = 0.175                    # skin luminance per unit of face ÷ turf luminance on the home pitch
LEVEL_SOURCE = "owner-judgement"   # until the calibration cube measures it
SKIN_LIGHTNESS = (25.0, 80.0)    # L* of human skin, from very dark to very light
SKIN_HUE = ((25.0, 8.0, 10.0), (35.0, 11.0, 14.0), (45.0, 13.0, 18.0), (55.0, 13.0, 19.0),
            (65.0, 12.0, 18.0), (75.0, 10.0, 16.0), (85.0, 8.0, 14.0))   # (L*, a*, b*): rounded means of measured skin
SOURCE = "video-samples"


def lab_to_rgb(lab):
    """sRGB 0..255 (ints) of one Lab colour (cv2 float Lab: L 0..100)."""
    rgb = cv2.cvtColor(np.float32([[lab]]), cv2.COLOR_Lab2RGB)[0, 0]
    return [int(round(float(v))) for v in np.clip(rgb, 0, 1) * 255.0]


def luminance(lightness) -> float:
    """CIE Y (0..1) of an L*."""
    f = (float(lightness) + 16.0) / 116.0
    return f ** 3 if f ** 3 > 0.008856 else float(lightness) / 903.3


def lightness(y) -> float:
    """CIE L* of a luminance Y (0..1)."""
    y = float(y)
    return 116.0 * y ** (1 / 3) - 16.0 if y > 0.008856 else 903.3 * y


def skin_colour(l_star) -> list:
    """sRGB of human skin at this L*: a* and b* interpolated in SKIN_HUE."""
    table = np.array(SKIN_HUE)
    a = float(np.interp(l_star, table[:, 0], table[:, 1]))
    b = float(np.interp(l_star, table[:, 0], table[:, 2]))
    return lab_to_rgb([l_star, a, b])


def face_ratio(samples, turf_by_frame) -> tuple:
    """(median face ÷ turf luminance over a player's frontal faces, count); (None, count) below MIN_SAMPLES."""
    ratios = [luminance(s["faceSkin"][0]) / luminance(turf_by_frame[(s["frame"], s["lens"])])
              for s in samples if s.get("faceSkin") and turf_by_frame.get((s["frame"], s["lens"]))]
    if len(ratios) < MIN_SAMPLES:
        return None, len(ratios)
    return float(np.median(ratios)), len(ratios)


def skin_lightness(ratio, level=LEVEL) -> float:
    return float(np.clip(lightness(level * ratio), *SKIN_LIGHTNESS))


def decide(players, turf_by_frame, level=LEVEL) -> dict:
    """{player: {skin (sRGB list) or None, samples, ratio, lightness, source, reason}}."""
    out = {}
    for pid, samples in sorted(players.items()):
        ratio, n = face_ratio(samples, turf_by_frame)
        if ratio is None:
            out[pid] = {"skin": None, "samples": n, "ratio": None, "lightness": None, "source": "default",
                        "reason": f"too few frontal faces ({n}, {MIN_SAMPLES} needed)"}
            continue
        target = skin_lightness(ratio, level)
        out[pid] = {"skin": skin_colour(target), "samples": n, "ratio": round(ratio, 3), "lightness": round(target, 1),
                    "source": "video", "reason": None}
    return out


def apply(meta, decisions, level, level_source, turf_l) -> None:
    looks = meta["looks"]
    skin = looks.setdefault("skinVideo", {})
    for pid, d in decisions.items():
        if d["skin"] is not None:
            skin[pid] = d["skin"]
            provenance.record(meta, pid, "skin", "measured", SOURCE)
        else:
            skin.pop(pid, None)
            recorded = looks.get("origin", {}).get("players", {}).get(pid, {})
            if (recorded.get("skin") or {}).get("source") in ("video-calibration", SOURCE):
                del recorded["skin"]        # the tone from the video is gone: the origin follows the skin the figure has (derive)
    looks["skinLight"] = {"level": level, "levelSource": level_source, "turf": {"lightness": round(turf_l, 2)},
                          "players": {p: {k: d[k] for k in ("samples", "ratio", "lightness", "source", "reason")}
                                      for p, d in decisions.items()}}


def main(argv=None) -> int:
    import scene_reference
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--samples", default="data/work/samples")
    ap.add_argument("--level", type=float, help="skin luminance level measured or judged for this pitch")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.level is None:
        print("no pitch-specific level supplied; keeping image-AI skin unchanged")
        return 0
    folder = ROOT / "web" / "data" / a.scene
    data = json.loads((ROOT / a.samples / a.scene / "samples.json").read_text())
    turf = {(t["frame"], t["lens"]): t["lab"][0] for t in data.get("turf", [])}
    if not turf:
        raise SystemExit("the samples have no turf: run tools/player_samples.py again")
    players = {p: s for p, s in data["players"].items() if not p.startswith("referee")}
    meta, _ = scene_reference.load_scene(folder)
    decisions = decide(players, turf, a.level)
    turf_l = float(np.median(list(turf.values())))
    print(f"turf L* {turf_l:.1f}, level {a.level}")
    for pid, d in decisions.items():
        print(f"{pid:16s} {d['samples']:4d} faces  " + (f"face/turf {d['ratio']:.2f}  L* {d['lightness']:5.1f}  {d['skin']}"
                                                         if d["skin"] else d["reason"]))
    if not a.dry_run:
        level_source = LEVEL_SOURCE if a.level == LEVEL else "command-line"
        apply(meta, decisions, a.level, level_source, turf_l)
        atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
