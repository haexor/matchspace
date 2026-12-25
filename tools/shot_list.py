#!/usr/bin/env python3
"""Cuts and shots of an edited video, such as a broadcast highlight video (feature 032).

A hard cut is a frame whose colour histogram differs clearly from the frame before (correlation below HARD_CORR) or whose picture jumps
(mean absolute difference above HARD_MAD grey levels). A soft transition (dissolve) is a stretch in which neighbouring frames stay alike
but the picture SOFT_SPAN frames back is a different one; it is cut in its middle. Several cuts within TRANSITION frames are one
transition, kept as a shot of its own (kind "transition"): the broadcaster's wipes into and out of replays.

Kinds: "main" (the wide main camera: much pitch green, several small persons), "closeup" (large persons or little pitch), "replay" (a
main-like shot between two transitions), "transition", "other" (no pitch: crowd, bench, graphics).

Usage:
    .venv/bin/python tools/shot_list.py VIDEO OUTPUT.json [--sheet DIR] [--no-persons]

The person heights come from the person detector on three frames per shot; --no-persons leaves them out (kinds from the colour alone).
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

import atomic_write
import video_io

HARD_CORR = 0.90       # histogram correlation below this between neighbouring frames: hard cut
HARD_MAD = 45.0        # mean absolute grey difference above this between neighbouring frames: hard cut
SOFT_SPAN = 10         # frames: a dissolve is seen by comparing with the frame this far back
SOFT_CORR = 0.55       # correlation with the frame SOFT_SPAN back below this, while neighbours stay alike: dissolve
TRANSITION = 12        # frames: cuts closer together than this form one transition
MAIN_GREEN = 0.45      # share of pitch green in a main-camera frame
MAIN_PERSON_PX = 130   # median person height (pixels) above this: close-up
MAIN_PERSONS = 5       # fewer persons than this on a green picture: close-up
SMALL = (160, 90)


def frame_features(image):
    """Colour histogram (hue × saturation, normalised), small grey picture and share of pitch green of one frame."""
    small = cv2.resize(image, SMALL, interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [30, 16], [0, 180, 0, 256])
    cv2.normalize(hist, hist)
    green = float(((hsv[..., 0] > 30) & (hsv[..., 0] < 90) & (hsv[..., 1] > 60)).mean())
    return hist, cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32), green


def read_features(video):
    """Features of every frame of the video; frame rate and size."""
    cap = video_io.open_video(video)
    fps = video_io.frame_rate(video)
    size = [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))]
    hists, greys, greens = [], [], []
    while True:
        ok, image = cap.read()
        if not ok:
            break
        h, g, gr = frame_features(image)
        hists.append(h)
        greys.append(g)
        greens.append(gr)
    cap.release()
    return hists, greys, np.array(greens), fps, size


def find_cuts(hists, greys):
    """Frames that start a new shot, each with "hard" or "soft"."""
    n = len(hists)
    corr = np.ones(n)
    mad = np.zeros(n)
    for i in range(1, n):
        corr[i] = cv2.compareHist(hists[i - 1], hists[i], cv2.HISTCMP_CORREL)
        mad[i] = float(np.abs(greys[i] - greys[i - 1]).mean())
    hard = (corr < HARD_CORR) | (mad > HARD_MAD)
    cuts = {int(i): "hard" for i in np.flatnonzero(hard) if i > 0}
    i = SOFT_SPAN
    while i < n:
        far = cv2.compareHist(hists[i - SOFT_SPAN], hists[i], cv2.HISTCMP_CORREL)
        window = range(i - SOFT_SPAN + 1, i + 1)
        if far < SOFT_CORR and not any(j in cuts for j in window):
            middle = i - SOFT_SPAN // 2
            cuts[middle] = "soft"
            i += SOFT_SPAN
        else:
            i += 1
    return sorted(cuts.items())


def shots_from_cuts(cuts, n):
    """Shots covering frames 0..n without gap or overlap; cuts closer than TRANSITION frames become one transition shot."""
    starts = [(0, "start")] + [(f, kind) for f, kind in cuts if 0 < f < n]
    shots = []
    k = 0
    while k < len(starts):
        f, kind = starts[k]
        j = k
        while j + 1 < len(starts) and starts[j + 1][0] - starts[j][0] < TRANSITION:
            j += 1
        if j > k:   # a cluster of cuts: the frames from its first to its last cut are a transition
            shots.append({"start": f, "end": starts[j][0], "cut": kind, "transition": True})
            f, kind = starts[j]
        end = starts[j + 1][0] if j + 1 < len(starts) else n
        if end > f:
            shots.append({"start": f, "end": end, "cut": kind, "transition": False})
        k = j + 1
    return shots


def classify(shot, green, persons_px, persons_n, fps):
    """Kind of one shot from its median pitch green, median person height (None: nobody measured) and person count (None: not counted)."""
    if shot.get("transition") or shot["end"] - shot["start"] < round(0.6 * fps):
        return "transition"
    if green < 0.15:
        return "other"
    if persons_n is not None and (persons_n < MAIN_PERSONS or persons_px > MAIN_PERSON_PX):
        return "closeup"
    return "main" if green >= MAIN_GREEN else "closeup"


def mark_replays(shots):
    """A main-like shot with a transition directly before and after it is a replay (the broadcaster wipes into and out of replays)."""
    for k in range(1, len(shots) - 1):
        if shots[k]["kind"] == "main" and shots[k - 1]["kind"] == "transition" and shots[k + 1]["kind"] == "transition":
            shots[k]["kind"] = "replay"
    return shots


def person_sizes(video, shots):
    """Median person height and count on three frames per shot, stands at the top left out; count None: no frame was readable."""
    from ultralytics import YOLO
    model = YOLO("models/yolo11m.pt")
    cap = video_io.open_video(video)
    out = []
    for s in shots:
        heights, counts = [], []
        for f in np.linspace(s["start"], s["end"] - 1, 3).round().astype(int):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(f))
            ok, image = cap.read()
            if not ok:
                continue
            boxes = model.predict(image, classes=[0], conf=0.3, imgsz=1280, verbose=False)[0].boxes.xyxy.cpu().numpy()
            boxes = boxes[boxes[:, 1] > 0.08 * image.shape[0]]
            heights += list(boxes[:, 3] - boxes[:, 1])
            counts.append(len(boxes))
        out.append((float(np.median(heights)) if heights else None, int(np.median(counts)) if counts else None))
    cap.release()
    return out


def contact_sheets(video, shots, folder):
    """One sheet per shot (up to 8 frames, time stamped) for checking by eye; local only."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    cap = video_io.open_video(video)
    fps = video_io.frame_rate(video)
    for k, s in enumerate(shots):
        tiles = []
        for f in np.linspace(s["start"], s["end"] - 1, min(8, max(1, s["end"] - s["start"]))).round().astype(int):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(f))
            ok, image = cap.read()
            if not ok:
                continue
            tile = cv2.resize(image, (320, 180))
            cv2.putText(tile, f"{f / fps:.2f}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            tiles.append(tile)
        if not tiles:
            continue
        tiles += [np.zeros_like(tiles[0])] * (8 - len(tiles))
        sheet = np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])
        cv2.imwrite(str(folder / f"{k:03d}_{s['kind']}_{s['startS']:.2f}.jpg"), sheet)
    cap.release()


def main(video, out, sheet=None, persons=True):
    hists, greys, greens, fps, size = read_features(video)
    n = len(hists)
    shots = shots_from_cuts(find_cuts(hists, greys), n)
    sizes = person_sizes(video, shots) if persons else [(None, None)] * len(shots)
    for s, (px, count) in zip(shots, sizes):
        s["green"] = round(float(np.median(greens[s["start"]:s["end"]])), 3)
        s["personPx"] = None if px is None else round(px, 1)
        s["persons"] = count
        s["kind"] = classify(s, s["green"], px, count, fps)
        s["startS"], s["endS"] = round(s["start"] / fps, 3), round(s["end"] / fps, 3)
        s.pop("transition")
    shots = mark_replays(shots)
    atomic_write.write_json(out, {"video": str(video), "fps": fps, "frames": n, "size": size, "shots": shots})
    kinds = {k: sum(s["kind"] == k for s in shots) for k in ("main", "closeup", "replay", "transition", "other")}
    print(f"{len(shots)} shots in {n} frames: {kinds} -> {out}")
    if sheet:
        contact_sheets(video, shots, sheet)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("output")
    parser.add_argument("--sheet", help="folder for one contact sheet per shot")
    parser.add_argument("--no-persons", action="store_true", help="classify from colour alone (no person detector)")
    args = parser.parse_args()
    main(args.video, args.output, args.sheet, not args.no_persons)
