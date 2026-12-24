#!/usr/bin/env python3
"""Adds a shirt colour class to every detected person.
This allows detections to be assigned to the right team and spectators to be filtered out.

Usage:
    .venv/bin/python tools/veo_colors.py VIDEO DETECTIONS.json
    .venv/bin/python tools/veo_colors.py VIDEO DETECTIONS.json --cluster K [--camera CAMERA.json] [--classes 3:0,1:1,4:2] [--sheet SHEET.jpg]

Writes a sixth value per box: 0 red, 1 green, 2 yellow, -1 other: the fixed hues of the home match.
With --cluster (feature 032, professional kits that differ per match): the shirt colours of the persons on the pitch are clustered in Lab
into K groups; by default the two largest are the teams 0 and 1 and every other group is -1 (goalkeepers and the referee stand out on their
own; the scene build makes a long-staying track of class -1 a goalkeeper). --classes names the class of each cluster (cluster:class, the
referee is class 2) after looking at the clusters on --sheet (a row of sample crops per cluster, local only). A box far from every cluster
centre is -1. The clusters are stored in DETECTIONS.json under "colourClusters" (Lab centres, sRGB hex, counts, classes).
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

import atomic_write
import frame_camera
import veo_camera
import video_io

RANGES = {0: [(0, 9), (171, 180)], 1: [(40, 88)], 2: [(18, 34)]}  # OpenCV hue 0..180
MIN_BOX_PX = 40        # boxes lower than this do not help to find the cluster centres (the colour of a few pixels)
PITCH_MARGIN = 3.0     # m beside the pitch that still count as on it (assistant referees at the touchline)
FAR_FROM_CENTRE = 28.0  # Lab distance (8-bit Lab scale) from the nearest centre beyond which a box is no one's shirt
SHEET_CROPS = 12


def torso(image, box):
    x1, y1, x2, y2 = box[:4]
    w, h = x2 - x1, y2 - y1
    return image[int(y1 + 0.18 * h):int(y1 + 0.5 * h) + 1, int(x1 + 0.25 * w):int(x2 - 0.25 * w) + 1]


def classify(image, box):
    crop = torso(image, box)
    if crop.size == 0:
        return -1
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    vivid = hsv[(hsv[:, 1] > 110) & (hsv[:, 2] > 70)]
    if len(vivid) < 0.2 * len(hsv):
        return -1
    share = {c: sum(((vivid[:, 0] >= lo) & (vivid[:, 0] <= hi)).sum() for lo, hi in rs) / len(hsv) for c, rs in RANGES.items()}
    best = max(share, key=share.get)
    return best if share[best] > 0.2 else -1


def shirt_lab(image, box):
    """Median Lab (OpenCV 8-bit scale) of the torso; None for an empty crop."""
    crop = torso(image, box)
    if crop.size == 0:
        return None
    return np.median(cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(float), axis=0)


def on_pitch(cam, frame, lens, box):
    if cam is None:
        return True
    foot = [[(box[0] + box[2]) / 2, box[3]]]
    p = veo_camera.to_ground(frame_camera.at(cam, frame), lens, foot)[0][0]
    L, W = cam["pitch"]["length"], cam["pitch"]["width"]
    return not np.isnan(p[0]) and abs(p[0]) <= L / 2 + PITCH_MARGIN and abs(p[1]) <= W / 2 + PITCH_MARGIN


def cluster(labs, k):
    """K-means in Lab (fixed seed: the same detections give the same clusters). Returns the centres (k, 3)."""
    cv2.setRNGSeed(32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.1)
    _, _, centres = cv2.kmeans(np.asarray(labs, np.float32), k, None, criteria, 8, cv2.KMEANS_PP_CENTERS)
    return centres.astype(float)


def nearest(centres, lab):
    d = np.linalg.norm(centres - lab, axis=1)
    i = int(np.argmin(d))
    return i, float(d[i])


def default_classes(counts):
    """The two largest clusters are the teams 0 and 1; every other cluster is -1."""
    order = np.argsort(counts)[::-1]
    return {int(c): (0 if r == 0 else 1 if r == 1 else -1) for r, c in enumerate(order)}


def lab_hex(lab):
    bgr = cv2.cvtColor(np.uint8([[np.clip(lab, 0, 255)]]), cv2.COLOR_LAB2BGR)[0, 0]
    return "#{:02x}{:02x}{:02x}".format(int(bgr[2]), int(bgr[1]), int(bgr[0]))


def main(video, det_path):
    det = json.load(open(det_path))
    cap = video_io.open_video(video)
    wanted = {fr["frame"]: fr for fr in det["frames"]}
    index, counts = 0, {}
    while wanted:
        ok, image = cap.read()
        if not ok:
            break
        fr = wanted.pop(index, None)
        if fr:
            for lens, part in frame_camera.views(det, image):
                for box in fr[lens]:
                    del box[5:]
                    box.append(classify(part, box))
                    counts[box[5]] = counts.get(box[5], 0) + 1
        index += 1
    atomic_write.write_json(det_path, det)
    print("Boxes per colour (0 red, 1 green, 2 yellow, -1 other):", dict(sorted(counts.items())))


def main_cluster(video, det_path, k, camera=None, classes=None, sheet=None):
    det = json.loads(Path(det_path).read_text())
    cam = veo_camera.load(camera) if camera else None
    cap = video_io.open_video(video)
    wanted = {fr["frame"]: fr for fr in det["frames"]}
    rows = []   # (frame entry, lens, box index, Lab, usable for the centres, crop)
    index = 0
    while wanted:
        ok, image = cap.read()
        if not ok:
            break
        fr = wanted.pop(index, None)
        if fr:
            for lens, part in frame_camera.views(det, image):
                for j, box in enumerate(fr[lens]):
                    lab = shirt_lab(part, box)
                    usable = lab is not None and box[3] - box[1] >= MIN_BOX_PX and on_pitch(cam, fr["frame"], lens, box)
                    crop = cv2.resize(part[int(box[1]):int(box[3]), int(box[0]):int(box[2])], (40, 80)) if sheet and usable else None
                    rows.append((fr, lens, j, lab, usable, crop))
        index += 1
    good = [r[3] for r in rows if r[4]]
    if len(good) < k:
        raise SystemExit(f"only {len(good)} usable boxes for {k} clusters")
    centres = cluster(good, k)
    member = [nearest(centres, r[3]) if r[3] is not None else (-1, np.inf) for r in rows]
    sizes = np.bincount([c for (c, _), r in zip(member, rows) if r[4] and c >= 0], minlength=k)
    mapping = default_classes(sizes)
    if classes:
        mapping = {c: -1 for c in range(k)}
        mapping.update({int(a): int(b) for a, b in (item.split(":") for item in classes.split(","))})
    out = {}
    for (fr, lens, j, lab, usable, _), (c, d) in zip(rows, member):
        box = fr[lens][j]
        del box[5:]
        box.append(mapping[c] if c >= 0 and d <= FAR_FROM_CENTRE else -1)
        out[box[5]] = out.get(box[5], 0) + 1
    det["colourClusters"] = {"centres": [[round(float(v), 1) for v in c] for c in centres], "hex": [lab_hex(c) for c in centres],
                             "counts": sizes.tolist(), "classes": {str(c): m for c, m in mapping.items()}}
    atomic_write.write_json(det_path, det)
    for c in np.argsort(sizes)[::-1]:
        print(f"cluster {c}: {sizes[c]} boxes, {lab_hex(centres[c])} -> class {mapping[int(c)]}")
    print("Boxes per class:", dict(sorted(out.items())))
    if sheet:
        write_sheet(sheet, rows, member, sizes)


def write_sheet(path, rows, member, sizes):
    """One row of sample crops per cluster (largest first), nearest to the centre first."""
    lines = []
    for c in np.argsort(sizes)[::-1]:
        mine = sorted(((d, r[5]) for r, (cc, d) in zip(rows, member) if cc == c and r[5] is not None), key=lambda m: m[0])
        picks = [crop for _, crop in mine[::max(1, len(mine) // SHEET_CROPS)][:SHEET_CROPS]]
        line = np.zeros((80, 40 * (SHEET_CROPS + 1), 3), np.uint8)
        cv2.putText(line, str(c), (5, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        for i, crop in enumerate(picks):
            line[:, 40 * (i + 1):40 * (i + 2)] = crop
        lines.append(line)
    cv2.imwrite(str(path), np.vstack(lines))
    print(f"cluster sheet -> {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("detections")
    parser.add_argument("--cluster", type=int, help="cluster the shirt colours into this many groups instead of the fixed hues")
    parser.add_argument("--camera", help="camera file: only persons on the pitch shape the clusters")
    parser.add_argument("--classes", help="class per cluster, e.g. 3:0,1:1,4:2 (0, 1 teams, 2 referee; unnamed clusters -1)")
    parser.add_argument("--sheet", help="image with sample crops per cluster (stays local)")
    args = parser.parse_args()
    if args.cluster:
        main_cluster(args.video, args.detections, args.cluster, args.camera, args.classes, args.sheet)
    else:
        main(args.video, args.detections)
