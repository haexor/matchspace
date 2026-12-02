#!/usr/bin/env python3
"""Skin tone of every player from the video: the median over many frames, brought to the viewer's light (owner request 2026-12-02).

    python tools/skin_video.py SCENE [--samples data/work/samples] [--frames 10] [--quality high] [--factor R,G,B] [--dry-run]

The samples of tools/player_samples.py (OUT/SCENE/samples.json) hold per player and frame the median skin of a frontal face. Per player
the median over all frames is the video's skin (linear RGB); a player with fewer than MIN_SAMPLES frontal faces (far away, turned away)
keeps the skin the figure has and gets a reason. The forearms and knees are not used: in the demo scene most players wear long base
layers and socks over the knee, so the pixels there are mostly cloth (own-15: limbs L* 35, face L* 21).

The video shows the skin already lit; the viewer lights the figure once more. One factor per scene and colour channel turns the video's
colour into the colour of the figure: the scene is rendered once on `--frames` calibration frames (as tools/looks_calibrate.py, away from
the report moments) and the factor is the median over all players and frames of render ÷ tint on the forearms and knees, the light the
viewer puts on skin. skin = video ÷ factor. `--factor` skips the render with a known factor (e.g. the one stored in looks.skinLight).

Writes `looks.skinVideo.<p>` (sRGB 0..255; the viewer colours body and image-AI face with it), removes it for players without enough
samples, `looks.skinLight = { factor, frames, players: { p: { samples, source, reason } } }` and the skin origins (measured,
video-samples). A result outside the colours of skin (plausible) is not used. --dry-run prints and writes nothing.
Tests: tests/test_skin_video.py.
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
import looks_calibrate as lc  # noqa: E402
import provenance  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MIN_SAMPLES = 6          # frontal faces (one per frame) a player needs
MIN_FACTOR = 20          # render samples the light factor needs
MIN_FACTOR_PLAYERS = 3
SOURCE = "video-samples"
TINT_HUE = (35.0, 80.0)  # hue angle of a skin tone from the video: as tools/looks_calibrate.TINT_HUE, but dark skin under the video's
                         # yellow cast lies up to 80° (own-1006: 76°)


def plausible(rgb) -> bool:
    """Whether a tone can be skin (tools/looks_calibrate.plausible with the wider TINT_HUE)."""
    lab = cv2.cvtColor(np.float32([[np.clip(rgb, 0, 255)]]) / 255.0, cv2.COLOR_RGB2Lab)[0, 0]
    chroma, hue = float(np.hypot(lab[1], lab[2])), float(np.degrees(np.arctan2(lab[2], lab[1])))
    return bool(lab[0] > lc.SKIN_L and lc.TINT_CHROMA[0] < chroma < lc.TINT_CHROMA[1] and TINT_HUE[0] < hue < TINT_HUE[1])


def lab_to_linear(lab):
    """Linear RGB 0..1 of one Lab colour (as cv2 float Lab: L 0..100)."""
    rgb = cv2.cvtColor(np.float32([[lab]]), cv2.COLOR_Lab2RGB)[0, 0]
    return lc.srgb_to_linear(np.clip(rgb, 0, 1) * 255.0)


def video_skin(samples) -> tuple:
    """(median linear RGB or None, count) over a player's frontal faces."""
    values = [lab_to_linear(s["faceSkin"]) for s in samples if s.get("faceSkin")]
    if len(values) < MIN_SAMPLES:
        return None, len(values)
    return np.median(values, axis=0), len(values)


def light_factor(render_samples, looks) -> np.ndarray | None:
    """Median render ÷ tint per channel over all players and frames ({(player, 'skin'): [(render, video)]}); None with fewer than
    MIN_FACTOR samples or MIN_FACTOR_PLAYERS players."""
    ratios, players = [], set()
    for (pid, attr), pairs in render_samples.items():
        tint = lc.get_tint(looks, attr, pid) if attr == "skin" else None
        if tint is None:
            continue
        tint = np.maximum(lc.srgb_to_linear(tint), 1e-4)
        ratios += [np.asarray(r, float) / tint for r, _ in pairs]
        if pairs:
            players.add(pid)
    if len(ratios) < MIN_FACTOR or len(players) < MIN_FACTOR_PLAYERS:
        return None
    return np.median(ratios, axis=0)


def decide(samples_by_player, factor) -> dict:
    """{player: {skin (sRGB list) or None, samples, source, reason}}."""
    out = {}
    for pid, samples in sorted(samples_by_player.items()):
        seen, n = video_skin(samples)
        if seen is None:
            out[pid] = {"skin": None, "samples": n, "source": "default", "reason": f"too few frontal faces ({n}, {MIN_SAMPLES} needed)"}
            continue
        rgb = [int(round(float(v))) for v in lc.linear_to_srgb(seen / np.maximum(factor, 1e-4))]
        if not plausible(rgb):
            out[pid] = {"skin": None, "samples": n, "source": "default", "reason": f"not a skin colour ({rgb})"}
            continue
        out[pid] = {"skin": rgb, "samples": n, "source": "video", "reason": None}
    return out


def apply(meta, decisions, factor, frames) -> None:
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
    looks["skinLight"] = {"factor": [round(float(v), 4) for v in factor], "frames": list(frames),
                          "players": {p: {k: d[k] for k in ("samples", "source", "reason")} for p, d in decisions.items()}}


def main(argv=None) -> int:
    import fidelity_report as fr
    import fidelity_video as fv
    import scene_reference
    import veo_camera
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--samples", default="data/work/samples")
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--quality", choices=("high", "standard", "low"), default="high")
    ap.add_argument("--factor", help="R,G,B: known light factor, no render")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    folder = ROOT / "web" / "data" / a.scene
    samples = json.loads((ROOT / a.samples / a.scene / "samples.json").read_text())["players"]
    meta, tracks = scene_reference.load_scene(folder)
    frames = []
    if a.factor:
        factor = np.array([float(v) for v in a.factor.split(",")])
        frames = (meta["looks"].get("skinLight") or {}).get("frames", [])     # the render the factor came from, when stored
    else:
        newer = fr.stale_build(ROOT / "web")
        if newer:
            raise SystemExit(f"the viewer build is older than its sources ({newer[0]} …): run nix develop --command pnpm -C web generate")
        inputs = fr.resolve_inputs(folder)
        cam = veo_camera.load(ROOT / inputs["camera"])
        moments_path = folder / "fidelity" / "moments.json"
        moments = json.loads(moments_path.read_text())["frames"] if moments_path.exists() else fv.default_moments(meta["frames"])
        frames = lc.calibration_frames(meta["frames"], moments, a.frames)
        factor = light_factor(lc.measure_round(a.scene, folder, meta, tracks, cam, inputs, frames, ("skin",), a.quality), meta["looks"])
        if factor is None:
            raise SystemExit("too few skin pixels in the render for the light factor")
    print(f"light factor {np.round(factor, 3).tolist()}")
    decisions = decide({p: s for p, s in samples.items() if not p.startswith("referee")}, factor)
    for pid, d in decisions.items():
        old = lc.get_tint(meta["looks"], "skin", pid)
        print(f"{pid:16s} {d['samples']:4d} faces  {old} -> {d['skin'] or 'image-AI skin'}  {d['reason'] or ''}")
    if not a.dry_run:
        apply(meta, decisions, factor, frames)
        atomic_write.write_json(folder / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
