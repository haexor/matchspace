"""Person masks (YOLO segmentation) for the video texture (used by tools/veo_looks.py, tools/looks_eval.py, tools/looks_from_photo.py, tools/team_detect.py).

`segmenter` loads the model, `person_masks` gives the mask of the player among the people of a crop, `frame_masks` does that for the
players of a frame, `in_mask` looks pixels up in such a mask. Only the model call needs ultralytics, it is imported on first use.
"""
from pathlib import Path

import cv2
import numpy as np

MASK_PAD = 24   # pixels of surroundings around the player for the person mask (the neighbours must be in the crop so that the mask separates them)


def segmenter():
    """Segmentation model for person masks (models/yolo11x-seg.pt)."""
    from ultralytics import YOLO
    return YOLO(str(Path(__file__).parent.parent / "models" / "yolo11x-seg.pt"))


def person_masks(model, crops, uvs, scale=3):
    """Person mask per crop (BGR) with the visible spots of the player uvs (N, 2 in crop coordinates): bool image the size of the
    crop, widened by one pixel (thin arms would otherwise drop out at the edge), of the person containing the most spots; None if
    fewer than 30 % of the spots lie in one person. In a duel many spots of one player lie on the opponent."""
    out = [None] * len(crops)
    if not crops:
        return out
    big = [cv2.resize(c, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) for c in crops]
    results = model.predict(big, classes=[0], imgsz=640, conf=0.15, retina_masks=True, verbose=False)
    for i, (crop, uv, r) in enumerate(zip(crops, uvs, results)):
        if r.masks is None or not len(r.masks.data):
            continue
        masks = r.masks.data.cpu().numpy() > 0.5
        ui = np.clip((uv[:, 0] * scale).astype(int), 0, masks.shape[2] - 1)
        vi = np.clip((uv[:, 1] * scale).astype(int), 0, masks.shape[1] - 1)
        score = masks[:, vi, ui].mean(axis=1)
        best = int(score.argmax())
        if score[best] >= 0.3:
            small = cv2.resize(masks[best].astype(np.uint8), (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_AREA) > 0
            out[i] = cv2.dilate(small.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    return out


def in_mask(entry, uv):
    """Which pixels uv (N, 2) lie in the mask of a player (entry = (x0, y0, mask) from `person_masks`; None = no mask: all)."""
    if entry is None:
        return np.ones(len(uv), bool)
    x0, y0, mask = entry
    h, w = mask.shape
    return mask[np.clip(np.round(uv[:, 1] - y0 - 0.5).astype(int), 0, h - 1), np.clip(np.round(uv[:, 0] - x0 - 0.5).astype(int), 0, w - 1)]


def frame_masks(model, observed):
    """Person masks of the players of a frame (output of observe): list of (x0, y0, mask) or None per observation."""
    boxes = []
    for o in observed:
        x0, y0 = np.maximum(np.floor(o["uv"].min(axis=0) - MASK_PAD), 0).astype(int)
        x1, y1 = np.ceil(o["uv"].max(axis=0) + MASK_PAD + 1).astype(int)
        boxes.append((x0, y0, o["image"][y0:y1, x0:x1]))
    found = person_masks(model, [b[2] for b in boxes], [o["uv"] - b[:2] for o, b in zip(observed, boxes)])
    return [None if m is None else (b[0], b[1], m) for b, m in zip(boxes, found)]
