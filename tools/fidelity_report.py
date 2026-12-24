#!/usr/bin/env python3
"""How close is a reconstructed scene to its video? Renders the scene with the real viewer from the video lens and measures it against the
raw clip at chosen moments (feature 019, US1). The Veo's two lenses each show one half of the pitch: every lens that shows the scene gets a
comparison region of its own (scene_reference.regions), rendered and measured on its own; each player is taken from the region that
measures them (fidelity_moment.merge).

Usage (in the devShell, from the repository root):
    python tools/fidelity_report.py SCENE [--camera CAMERA.json --video CLIP.mp4 --detections DET.json]
            [--moments F,F,…] [--every N] [--quality high|standard|low] [--against previous|baseline]
            [--set-baseline [--force]] [--shift DX,DY] [--web WEB_DIR]

SCENE is the folder name under web/data/. Camera, clip and detections are needed on the first run and kept in
web/data/SCENE/fidelity/inputs.json. Writes fidelity/report.json (the previous one moves to history/), crops/ (video | render |
difference per measured player, region.jpg and region-<lens>.jpg side by side), moments.json, video.npz and video-<lens>.npz (cache of
the video side per region); --set-baseline also
baseline.json; --shift (trial: every player moved by DX, DY metres) writes only fidelity/trial/report.json. All of it shows minors and
stays in the git-ignored scene folder. Exit 0 also when measures got worse (the report never blocks a change); exit 1 for missing inputs,
a viewer that is not built, older than its sources or not ready, a moment outside the scene, or a render camera that does not match the video (pitch lines more
than 1.5 px apart). Contracts: specs/019-photoreal-recreation/contracts/cli.md, files.md. Tests: tests/test_fidelity_report.py, test_fidelity_regions.py.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import fidelity_camera as fc  # noqa: E402
import fidelity_crops  # noqa: E402
import fidelity_moment  # noqa: E402
import fidelity_scores as fs  # noqa: E402
import fidelity_video as fv  # noqa: E402
import provenance  # noqa: E402
import scene_reference  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VERSION = 1
LINE_LIMIT = 1.5           # px: the render camera must put the pitch lines at most this far from the video's
REGION_MARGIN = 90         # px around all players and the ball (as tools/scene_reference.py)
CIRCULARITY = ("Positions, poses and the ball were computed from this same video, and the masks are assigned with the same keypoints: "
               "position and ball errors measure the consistency of the chain with the video, not truth on the pitch; depth along the "
               "viewing ray is weakly constrained by one camera.")


class InputError(Exception):
    pass


def relative(path):
    """Repository-relative path (symbolic links are kept: a worktree links data/ to the main checkout)."""
    p = Path(os.path.abspath(path))
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(path)


def resolve_inputs(folder: Path, camera=None, video=None, detections=None) -> dict:
    """Inputs of the run: arguments override and update fidelity/inputs.json; missing ones come from it."""
    path = folder / "fidelity" / "inputs.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    stored = json.loads(path.read_text()) if path.exists() else {}
    given = {k: v for k, v in (("camera", camera), ("video", video), ("detections", detections)) if v}
    inputs = {"version": 1, **{k: stored.get(k) for k in ("camera", "video", "detections")}, **{k: relative(v) for k, v in given.items()}}
    missing = [k for k in ("camera", "video", "detections") if not inputs.get(k)]
    if missing:
        raise InputError(f"missing inputs: {', '.join(missing)} (give --camera, --video, --detections on the first run)")
    for k in ("camera", "video"):
        if not (ROOT / inputs[k]).exists():
            raise InputError(f"{k} not found: {inputs[k]}")
    if not (ROOT / f"{inputs['detections']}.players_own.npz").exists():
        raise InputError(f"detections not found: {inputs['detections']}.players_own.npz")
    if given or not path.exists():
        atomic_write.write_json(path, inputs, indent=1)
    return inputs


def choose_moments(folder: Path, frames: int, clip_frames: int, given=None, every=None) -> list:
    """--moments, else fidelity/moments.json, else MOMENTS evenly spread; --every N adds every N-th frame."""
    path = folder / "fidelity" / "moments.json"
    if given:
        base = [int(x) for x in given]
    elif path.exists():
        base = json.loads(path.read_text())["frames"]
    else:
        base = fv.default_moments(frames)
        atomic_write.write_json(path, {"version": 1, "frames": base, "note": "evenly spread"}, indent=1)
    extra = list(range(0, frames, every)) if every else []
    return fv.check_moments(base + extra, frames, clip_frames)


def sha(path_or_bytes):
    h = hashlib.sha256()
    if isinstance(path_or_bytes, (bytes, bytearray)):
        h.update(path_or_bytes)
    else:
        p = Path(path_or_bytes)
        for f in sorted(p.rglob("*")) if p.is_dir() else [p]:
            if f.is_file():
                h.update(f.read_bytes())
    return h.hexdigest()[:16]


def code_version():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


VIEWER_SOURCES = ("app", "i18n", "nuxt.config.ts", "package.json")


def stale_build(web_root: Path) -> list:
    """Viewer sources (web/app, web/i18n, …) changed after the build in web/.output/public: a report rendered with that build would
    measure the old viewer. Empty when the build is current or missing (a missing build fails when the page loads)."""
    built = web_root / ".output" / "public" / "index.html"
    if not built.exists():
        return []
    when = built.stat().st_mtime
    newer = []
    for name in VIEWER_SOURCES:
        path = web_root / name
        files = [path] if path.is_file() else (p for p in path.rglob("*") if p.is_file()) if path.exists() else []
        newer += [str(p.relative_to(web_root)) for p in files if ".test." not in p.name and p.stat().st_mtime > when]
    return sorted(newer)


def fingerprints(folder: Path, inputs: dict) -> dict:
    viewer = ROOT / "web" / ".output" / "public" / "index.html"      # always this checkout's build, --web only brings data and models
    scene = sha(b"".join(bytes.fromhex(sha(folder / n)) for n in ("meta.json", "tracks.bin", "poses") if (folder / n).exists()))
    return {"scene": scene, "camera": sha(ROOT / inputs["camera"]), "video": fv._file_print(ROOT / inputs["video"])[:16],
            "detections": sha(ROOT / f"{inputs['detections']}.players_own.npz"), "segmenter": fv._file_print(fv.MODEL)[:16],
            "viewer": sha(viewer) if viewer.exists() else "unknown",
            "code": code_version()}


def write_report(folder: Path, report: dict, trial: bool, set_baseline: bool, force: bool) -> Path:
    """report.json (previous one to history/), or trial/report.json; baseline.json with set_baseline."""
    fid = folder / "fidelity"
    if trial:
        out = fid / "trial" / "report.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_write.write_json(out, report, indent=1)
        return out
    out = fid / "report.json"
    if out.exists():
        stamp = json.loads(out.read_text()).get("run", {}).get("started", "previous").replace(":", "-")
        (fid / "history").mkdir(parents=True, exist_ok=True)
        shutil.move(str(out), str(fid / "history" / f"{stamp}.json"))
    atomic_write.write_json(out, report, indent=1)
    if set_baseline:
        atomic_write.write_json(fid / "baseline.json", report, indent=1)
    return out


def reference_report(folder: Path, against: str):
    """(report, file named as after this run) to compare with: the baseline, or the latest report (which this run moves to history/;
    a trial leaves it in place). (None, None) without one."""
    fid = folder / "fidelity"
    p = fid / ("baseline.json" if against == "baseline" else "report.json")
    if not p.exists():
        return None, None
    ref = json.loads(p.read_text())
    if against == "baseline":
        return ref, "baseline.json"
    return ref, "history/" + ref.get("run", {}).get("started", "previous").replace(":", "-") + ".json"


def print_summary(report: dict):
    s, tol = report["summary"], report["tolerances"]["mean"]
    change = (report.get("comparison") or {}).get("change", {})
    print(f"camera check: pitch lines {report['cameraCheck']['lineMedianPx']} px apart")
    for k, v in s.items():
        if isinstance(v, dict) and "mean" in v:
            d = change.get(k)
            print(f"  {k:18s} mean {v['mean']!s:>8}  n {v['n']:>4}  floor {report['noiseFloor'].get(k)!s:>7}  tolerance {tol.get(k)!s:>7}"
                  + (f"  change {d:+.4f}" if d is not None else ""))
    print(f"  pitch {s.get('pitch')}  score {s.get('score')}  counts {s.get('counts')}")
    c = report.get("comparison")
    if c:
        print("worse:", ", ".join(f"{w['measure']} {w['change']:+} (tolerance {w['tolerance']})" for w in c["worse"]) or "none")
        print("largest drop:", c["largestDrop"])


def run(a) -> int:
    started = time.time()
    against = getattr(a, "against", "previous")
    web = Path(a.web).resolve() if a.web else ROOT / "web"
    folder = web / "data" / a.scene
    if not (folder / "meta.json").exists():
        raise InputError(f"no scene {folder}")
    if against == "baseline" and not a.set_baseline and not (folder / "fidelity" / "baseline.json").exists():
        raise InputError(f"no fidelity baseline for {a.scene}; create it with --set-baseline before comparing")
    inputs = resolve_inputs(folder, a.camera, a.video, a.detections)
    newer = stale_build(ROOT / "web")
    if newer:
        raise InputError(f"the viewer build is older than its sources ({', '.join(newer[:3])}{' …' if len(newer) > 3 else ''}): "
                         "run nix develop --command pnpm -C web generate")
    meta, tracks = scene_reference.load_scene(folder)
    cam = veo_camera.load(ROOT / inputs["camera"])
    cap = video_io.open_video(ROOT / inputs["video"])
    clip_frames = int(cap.get(7))   # cv2.CAP_PROP_FRAME_COUNT
    moments = choose_moments(folder, meta["frames"], clip_frames, a.moments.split(",") if a.moments else None, a.every)
    if a.set_baseline and (folder / "fidelity" / "baseline.json").exists() and not a.force:
        raise InputError("a baseline exists; --set-baseline --force replaces it")
    ids = [e["id"] for e in meta["entities"]]
    players = [e["id"] for e in meta["entities"] if e["kind"] == "player"]
    det = ROOT / inputs["detections"]
    shift = [float(v) for v in a.shift.split(",")] if a.shift else None
    ball = np.load(f"{det}.ball.npz", allow_pickle=False)
    import fidelity_render
    regions, parts, line, renderer = [], {f: [] for f in moments}, [], None
    for k, (lens_index, x0, y0, w, h) in enumerate(scene_reference.regions(meta, tracks, cam, REGION_MARGIN)):
        lens, box = veo_camera.LENSES[lens_index], (x0, y0, w, h)
        name = "region" if k == 0 else f"region-{lens}"
        regions.append({"lens": lens, "box": list(box)})
        view = fc.region_view(cam, lens, box)
        cache = folder / "fidelity" / ("video.npz" if k == 0 else f"video-{lens}.npz")
        video = fv.video_side(ROOT / inputs["video"], det, lens_index, box, moments, players, cache)
        ctx = fidelity_moment.Context(cam=cam, lens=lens, lens_index=lens_index, box=box, meta=meta, tracks=tracks, entities=ids,
                                      players=players, ball=ball, region_name=name)
        session = fidelity_render.RenderSession(a.scene, view, fc.remap_tables(cam, lens, box, view), a.quality, web if a.web else None)
        try:
            if shift:
                session.shift(*shift)
            for f in moments:
                render = session.moment(f)
                line.append(fidelity_moment.camera_check(ctx, render["background"], video[f]["image"]))
                parts[f].append(fidelity_moment.measure(ctx, f, render, video[f]))
                if line[-1] is not None and line[-1] > LINE_LIMIT:
                    raise InputError(f"render camera does not match the video in the {lens} lens: pitch lines {line[-1]:.2f} px apart "
                                     f"(limit {LINE_LIMIT})")
            renderer = session.renderer
        finally:
            session.close()
    results = [fidelity_moment.merge(parts[f]) for f in moments]
    fid = folder / "fidelity" / ("trial" if shift else "")
    for r in results:
        fidelity_crops.write(fid, r)
    report = fidelity_moment.assemble(results, ctx)
    checked = [v for v in line if v is not None]
    report = {"version": VERSION, "scene": a.scene, "inputs": fingerprints(folder, inputs),
              "settings": {"moments": moments, "every": a.every, "smoothSigmaPx": 1.0, "renderScale": fc.SCALE, "quality": a.quality,
                           "shift": shift, "regions": regions,
                           "calibrationFrames": (meta.get("looks") or {}).get("calibration", {}).get("frames")},
              "cameraCheck": {"lineMedianPx": fs.rnd(float(np.median(checked))) if checked else None},
              **report, "circularity": CIRCULARITY}
    report["summary"]["origins"] = {k: fs.rnd(v) for k, v in provenance.shares(meta).items()}
    ref, ref_file = reference_report(folder, against)
    if ref is not None:
        report["comparison"] = fs.compare_reports(report, ref, against, "report.json" if shift and against == "previous" else ref_file)
    report["run"] = {"started": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "seconds": round(time.time() - started), "renderer": renderer}
    out = write_report(folder, report, bool(shift), a.set_baseline, a.force)
    print_summary(report)
    print(f"-> {relative(out)} in {report['run']['seconds']} s")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--camera")
    ap.add_argument("--video")
    ap.add_argument("--detections")
    ap.add_argument("--moments", help="comma-separated scene frames")
    ap.add_argument("--every", type=int)
    ap.add_argument("--quality", choices=("high", "standard", "low"), default="high")
    ap.add_argument("--against", choices=("previous", "baseline"), default="previous")
    ap.add_argument("--set-baseline", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--shift", help="DX,DY metres (trial)")
    ap.add_argument("--web", help="web folder serving /data/ and /models/ (default: web/ of this checkout)")
    a = ap.parse_args(argv)
    try:
        return run(a)
    except (InputError, ValueError) as e:
        print(f"fidelity_report: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
