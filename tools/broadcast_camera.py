#!/usr/bin/env python3
"""Locates a panning, zooming broadcast camera in every frame of one main-camera shot from the pitch lines (feature 032).

Steps: graphics mask (tools/overlay_mask.py) and person boxes are left out of the white-line mask (tools/pitch_lines.py, only lines with
grass around them count). The frame with the most line pixels near the start is found from a grid of camera positions, view targets
and focal lengths (tools/broadcast_fit.py); from there every frame is followed with the position held. The shot's one position is the
median of what well-lined frames give alone; then all frames are fitted again with it, smoothed towards their neighbours, and finally
at the full image size and smoothed over time (the fit noise of single frames would shake the ground under the players). A frame with too few lines keeps the view its neighbours give and is marked inferred.

Usage:
    .venv/bin/python tools/broadcast_camera.py VIDEO SHOTS.json START END OUTPUT.json [--overlay CHECK.mp4] [--clip CLIP.mp4]

START and END are video frames (END exclusive) inside one main-camera shot of SHOTS.json (tools/shot_list.py). OUTPUT is a broadcast
camera file (tools/frame_camera.py). The pitch is taken as 105 × 68 m and marked assumed. Prints the line fit per frame (SC-001 of 032).
CLIP gets exactly the frames the camera was located in: the scene chain runs on it, its frame n has the camera of frames[n].
Exit code 2 when the range crosses a cut.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

import atomic_write
import broadcast_fit as bf
import overlay_mask
import pitch_lines
import pitch_model
import video_io

LENGTH, WIDTH = 105.0, 68.0
COARSE, WORK = 320, 640           # working widths: grid start, following
INIT_WINDOW = 25                  # frames at the start searched for the best-lined frame to begin with
POSITION_FRAMES = 15              # well-lined frames whose single-frame positions give the shot's position
PRIOR = 300.0                     # pull towards the neighbours' mean view (pixels per radian at the working size)
SMOOTH_PASSES = 2
STEADY_SIGMA = 2.0                # frames: smoothing of the final views over time (σ 3 lets the line distance reach 3.9 px)
MIN_LINE_PIXELS = 60              # fewer line pixels than this (at the working size): the frame keeps its neighbours' view
INFERRED_PX = 6.0                 # median line distance above this (full size): the frame counts as inferred


def read_range(video, start, end):
    cap = video_io.open_video(video)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    frames = []
    for _ in range(start, end):
        ok, image = cap.read()
        if not ok:
            break
        frames.append(image)
    cap.release()
    if len(frames) != end - start:
        raise SystemExit(f"only {len(frames)} of {end - start} frames could be read")
    return frames


def check_shot(shots_path, start, end):
    shots = json.loads(Path(shots_path).read_text())["shots"]
    for s in shots:
        if s["start"] <= start and end <= s["end"]:
            if s["kind"] != "main":
                print(f"warning: the range lies in a shot of kind {s['kind']}", file=sys.stderr)
            return s
    print(f"frames {start}..{end} cross a cut", file=sys.stderr)
    sys.exit(2)


def person_boxes(frames):
    """Person boxes per frame (x1, y1, x2, y2), widened a little: their white kit must not count as pitch lines."""
    from ultralytics import YOLO
    model = YOLO("models/yolo11m.pt")
    out = []
    for i in range(0, len(frames), 16):
        for r in model.predict(frames[i:i + 16], classes=[0], conf=0.25, imgsz=1280, verbose=False):
            b = r.boxes.xyxy.cpu().numpy()
            w, h = b[:, 2] - b[:, 0], b[:, 3] - b[:, 1]
            out.append(np.column_stack([b[:, 0] - 0.15 * w, b[:, 1] - 0.05 * h, b[:, 2] + 0.15 * w, b[:, 3] + 0.05 * h]))
    return out


def line_masks(frames, graphics, boxes):
    masks = []
    for image, bx in zip(frames, boxes):
        ignore = graphics.copy()
        for x1, y1, x2, y2 in bx.astype(int):
            ignore[max(y1, 0):max(y2, 0), max(x1, 0):max(x2, 0)] = True
        masks.append(pitch_lines.line_mask(image, ignore=ignore, on_grass=True))
    return masks


def evidence(mask, width):
    try:
        return pitch_lines.Evidence(mask, width)
    except pitch_lines.NoLines:
        return None


def start_view(masks, full):
    """(frame, position, view) of the best-lined frame near the start, found from the grid."""
    window = range(min(INIT_WINDOW, len(masks)))
    first = max(window, key=lambda i: masks[i].sum())
    coarse, work = evidence(masks[first], COARSE), evidence(masks[first], WORK)
    coarse_points, points = pitch_lines.model_points(LENGTH, WIDTH, 1.0), pitch_lines.model_points(LENGTH, WIDTH, 0.5)
    best = None
    for _, c, q in bf.grid_start(coarse, coarse_points, full):
        q2, c2 = bf.refine_one([coarse, work], points, c, q, full, free_position=True)
        s = bf.score(work, points, c2, q2, full)
        if best is None or s < best[0]:
            best = (s, c2, q2)
    print(f"start: frame {first}, line distance {best[0]:.2f} px at {WORK} px, position {np.round(best[1], 1)}, focal {np.exp(best[2][3]):.0f} px")
    return first, best[1], best[2]


def follow(evs, points, position, views, first, full):
    """Every frame fitted from its neighbour, outwards from frame first, with the position held."""
    order = list(range(first + 1, len(evs))) + list(range(first - 1, -1, -1))
    for i in order:
        prev = views[i - 1] if i > first else views[i + 1]
        views[i] = prev.copy() if evs[i] is None else bf.refine_one([evs[i]], points, position, prev, full)[0]
    return views


def smooth(evs, points, position, views, full, passes=SMOOTH_PASSES):
    for _ in range(passes):
        new = list(views)
        for i, ev in enumerate(evs):
            prior = bf.neighbour_prior(views, i)
            new[i] = prior.copy() if ev is None else bf.refine_one([ev], points, position, views[i], full, prior=prior, prior_weight=PRIOR)[0]
        views = new
    return views


def steady(views, sigma=STEADY_SIGMA):
    """The views smoothed over time (Gaussian, per parameter): a broadcast head pans smoothly, while each frame fitted alone carries
    about a pixel of line-fit noise, which moves the ground under the picture by centimetres from frame to frame and lets every
    player's feet slide. Measured on Denmark–Norway: ground jitter 6.6 -> 0.4 cm per frame, median line distance 1.41 -> 1.44 px."""
    from scipy.ndimage import gaussian_filter1d
    return list(gaussian_filter1d(np.asarray(views, float), sigma, axis=0, mode="nearest"))


def final(masks, points, position, views, full):
    """Fit at the full size, smoothed over time (steady), and the line distance per frame (median of the projected samples to the
    nearest line, full-size pixels)."""
    fit, inferred, evs = [], [], [evidence(mask, full) for mask in masks]
    for i, ev in enumerate(evs):
        if ev is not None and len(ev.line_pixels) >= MIN_LINE_PIXELS:
            views[i] = bf.refine_one([ev], points, position, views[i], full, prior=bf.neighbour_prior(views, i), prior_weight=PRIOR)[0]
    views = steady(views)
    for i, ev in enumerate(evs):
        weak = ev is None or len(ev.line_pixels) < MIN_LINE_PIXELS
        terms = None if ev is None else pitch_lines.chamfer_terms(*bf.project(points, position, views[i], ev.size), ev)
        px = float(np.median(terms[0])) if terms is not None else float("nan")
        fit.append(px)
        inferred.append(bool(weak or not np.isfinite(px) or px > INFERRED_PX))
    return views, fit, inferred


def draw(image, position, q, inferred, fit):
    out = image.copy()
    size = (image.shape[1], image.shape[0])
    colour = (0, 0, 255) if inferred else (0, 255, 255)
    for name, pts in pitch_model.model_lines(LENGTH, WIDTH, step=0.3).items():
        if name.startswith("bar"):
            continue
        pix, depth = bf.project(pts, position, q, size)
        ok = (depth > 0.5) & np.all(np.abs(pix) < 4 * max(size), axis=1)
        for a, b, good in zip(pix[:-1], pix[1:], ok[:-1] & ok[1:]):
            if good:
                cv2.line(out, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)), colour, 1, cv2.LINE_AA)
    cv2.putText(out, f"{fit:.1f} px" + (" inferred" if inferred else ""), (12, size[1] - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, 2)
    return out


def main(video, shots_path, start, end, out, overlay=None, clip=None):
    start, end = int(start), int(end)
    check_shot(shots_path, start, end)
    frames = read_range(video, start, end)
    full = frames[0].shape[1]
    graphics = overlay_mask.overlay_mask(frames[::max(1, len(frames) // 40)])
    masks = line_masks(frames, graphics, person_boxes(frames))
    evs = [evidence(m, WORK) for m in masks]
    evs = [None if ev is None or len(ev.line_pixels) < MIN_LINE_PIXELS else ev for ev in evs]
    points = pitch_lines.model_points(LENGTH, WIDTH, 0.5)
    first, position, q0 = start_view(masks, full)
    views = [None] * len(frames)
    views[first] = q0
    views = follow(evs, points, position, views, first, full)
    lined = sorted((i for i, ev in enumerate(evs) if ev is not None), key=lambda i: -len(evs[i].line_pixels))
    pick = sorted(lined[:POSITION_FRAMES * 3])[::3][:POSITION_FRAMES]
    position, found = bf.shot_position([evs[i] for i in pick], points, position, [views[i] for i in pick], full)
    print(f"position {np.round(position, 2)} (spread of the single frames {np.round(found.std(axis=0), 2)} m)")
    views = follow(evs, points, position, views, first, full)
    views = smooth(evs, points, position, views, full)
    views, fit, inferred = final(masks, pitch_lines.model_points(LENGTH, WIDTH, 0.25), position, views, full)
    size = [frames[0].shape[1], frames[0].shape[0]]
    zoom = np.abs(np.diff([v[3] for v in views]))
    cam = {"kind": "broadcast", "pitch": {"length": LENGTH, "width": WIDTH, "assumed": True}, "position": [float(v) for v in position],
           "lensSize": size, "firstFrame": start, "fps": video_io.frame_rate(video),
           "frames": [{"R": bf.rotation(v).tolist(), "K": [float(np.exp(v[3]))] * 2 + [size[0] / 2, size[1] / 2], "dist": [0.0] * 6,
                       "inferred": inf, "fitPx": None if not np.isfinite(px) else round(px, 2)} for v, inf, px in zip(views, inferred, fit)],
           "fit": {"medianPx": float(np.nanmedian(fit)), "maxPx": float(np.nanmax(fit)), "share3px": float(np.mean(np.array(fit) <= 3.0)),
                   "inferred": int(sum(inferred)), "zoomJumps8pct": int(np.sum(zoom > np.log(1.08)))}}
    atomic_write.write_json(out, cam)
    f = cam["fit"]
    print(f"{len(frames)} frames: median line distance {f['medianPx']:.2f} px, max {f['maxPx']:.2f} px, {100 * f['share3px']:.0f} % of frames <= 3 px, "
          f"{f['inferred']} inferred, {f['zoomJumps8pct']} zoom jumps > 8 % -> {out}")
    if clip:
        video_io.write_video(clip, frames, cam["fps"])
        print(f"scene clip -> {clip}")
    if overlay:
        writer = cv2.VideoWriter(str(overlay), cv2.VideoWriter_fourcc(*"mp4v"), cam["fps"], tuple(size))
        for image, v, inf, px in zip(frames, views, inferred, fit):
            writer.write(draw(image, position, v, inf, px))
        writer.release()
        print(f"line overlay -> {overlay}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("shots")
    parser.add_argument("start", type=int)
    parser.add_argument("end", type=int)
    parser.add_argument("output")
    parser.add_argument("--overlay", help="video with the located pitch lines drawn over the picture")
    parser.add_argument("--clip", help="the frames of the range as a video, for the scene chain")
    args = parser.parse_args()
    main(args.video, args.shots, args.start, args.end, args.output, args.overlay, args.clip)
