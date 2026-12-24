#!/usr/bin/env python3
"""Crops for the image AI from a broadcast clip (feature 032): per scene player the best crop of each side (back, front, left, right),
and for a player whose close-up link the owner confirmed (tools/closeup_link.py) the close-up face and back as extra references.

The folder has the format of tools/photo_candidates.py (index.json, PLAYER/VIEW.png), which tools/photo_ai.py reads. photo_candidates.py
judges sides from the 3D poses and a fixed panorama camera; a broadcast camera moves every frame, so here the side comes from the 2D
keypoints of the scene's detections: shoulders far apart in the picture are front or back (which one from their order), shoulders on
top of each other a side (which one from where the nose points). A crop needs head and feet, at least MIN_HEIGHT pixels and at most
MAX_OVERLAP of its box covered by another person; of the SHARP_TOP largest crops of a side the sharpest is kept.

A confirmed link adds `face.png` and `back-closeup.png` (the close-up crops, sharp and large) and the number and back name read from
the close-ups to the index entry; tools/photo_ai.py uses them as references and facts. Crops and names stay local (data/work).

Usage:
    .venv/bin/python tools/broadcast_candidates.py CLIP DETECTIONS.json SCENE_DIR OUT [--closeups CLOSEUPS.json] [--players own-6 ...]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
from scene_overlay import load_scene  # noqa: E402
import video_io  # noqa: E402

VIEWS = ("back", "front", "left", "right")
NOSE, L_SHOULDER, R_SHOULDER, L_HIP, R_HIP, L_ANKLE, R_ANKLE = 0, 5, 6, 11, 12, 15, 16
CONF = 0.3                # keypoint confidence that counts
FRONT_BACK = 0.35         # shoulder offset across the picture, share of the torso length, from which the view is front or back
SIDE = 0.15               # ... up to which it is a side
MIN_HEIGHT = 50           # pixels head to feet
MAX_OVERLAP = 0.04        # share of the crop box another person's box may cover
PAD = 0.18                # margin around the player, share of the height
SHARP_TOP = 6             # this many largest crops per side are compared for sharpness
HEAD_TOP = 0.12           # share of the height the top of the head lies above the highest keypoint
NEAR_M = 1.0              # m: another player this close on the pitch hides part of him or holds him (a hug seen from behind)
WIDE = 1.7                # the player's own detected box this many times wider than his keypoints: a second person in it (a hug)


def facing(kp):
    """(view, score 0..1) of a player from his 17 keypoints (x, y, confidence), or None."""
    ls, rs, lh, rh = kp[L_SHOULDER], kp[R_SHOULDER], kp[L_HIP], kp[R_HIP]
    if min(ls[2], rs[2], lh[2], rh[2]) < CONF:
        return None
    torso = float(np.hypot(*((ls[:2] + rs[:2]) / 2 - (lh[:2] + rh[:2]) / 2)))
    if torso < 1:
        return None
    dx = float(ls[0] - rs[0])
    if abs(dx) >= FRONT_BACK * torso:   # facing the camera the left shoulder is on the right of the picture
        return ("front" if dx > 0 else "back"), min(1.0, abs(dx) / (2 * FRONT_BACK * torso))
    if abs(dx) <= SIDE * torso and kp[NOSE, 2] >= CONF:   # the nose points where he looks; looking right, his right side faces the camera
        mid = (ls[0] + rs[0]) / 2
        return ("right" if kp[NOSE, 0] > mid else "left"), 1.0 - abs(dx) / (SIDE * torso) * 0.5
    return None


def body_box(kp):
    """(x0, y0, x1, y1, height) from head to feet, or None without a face point or an ankle."""
    seen = kp[:, 2] >= CONF
    if not seen[:5].any() or not (seen[L_ANKLE] or seen[R_ANKLE]):
        return None
    pts = kp[seen, :2]
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    h = (y1 - y0) / (1 - HEAD_TOP)
    return np.array([x0, y1 - h, x1, y1]), float(h)


def overlap(box, others):
    """Largest share of box covered by one of the other boxes."""
    area = max((box[2] - box[0]) * (box[3] - box[1]), 1.0)
    best = 0.0
    for o in others:
        ix = max(0.0, min(box[2], o[2]) - max(box[0], o[0]))
        iy = max(0.0, min(box[3], o[3]) - max(box[1], o[1]))
        best = max(best, ix * iy / area)
    return best


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / union if union > 0 else 0.0


def others_of(box, people):
    """(the detected people of the frame except the one that is this player, his own box or None)."""
    if not people:
        return [], None
    own = max(range(len(people)), key=lambda i: iou(box, people[i]))
    if iou(box, people[own]) < 0.3:
        return list(people), None
    return [b for i, b in enumerate(people) if i != own], people[own]


def crowded(xy, i, f):
    """Whether another entity stands within NEAR_M of entity i in frame f (xy: frames × entities × 2, NaN where absent)."""
    if xy is None or f >= len(xy) or np.isnan(xy[f, i]).any():
        return False
    d = np.linalg.norm(xy[f] - xy[f, i], axis=1)
    d[i] = np.inf
    return bool(np.nanmin(d) < NEAR_M) if np.isfinite(d).any() else False


def candidates(players, ids, people, xy=None, column=None):
    """{player: {view: [(quality, frame, box, score, height)]}} sorted by quality; players: the arrays of players_own.npz, people:
    per frame the boxes (x0, y0, x1, y1) of every detected person, so that someone who is not a scene player still counts as cover;
    xy and column (player -> entity index): the scene's ground positions of the players (frames × entities × 2), optional."""
    out = {p: {v: [] for v in VIEWS} for p in ids}
    for p in ids:
        kp_all, down = players[f"{p}.kp"], players.get(f"{p}.down")
        for f in range(min(len(people), len(kp_all))):
            if (down is not None and down[f]) or np.isnan(kp_all[f]).all():
                continue
            if column is not None and crowded(xy, column[p], f):
                continue
            kp = np.nan_to_num(kp_all[f], nan=0.0)
            side, got = facing(kp), body_box(kp)
            if side is None or got is None or got[1] < MIN_HEIGHT:
                continue
            box, height = got
            if box[1] < 0:   # the head is cut off by the picture edge
                continue
            others, own = others_of(box, people[f])
            if own is not None and own[2] - own[0] > WIDE * max(box[2] - box[0], 1.0):
                continue
            cover = overlap(box, others)
            if cover > MAX_OVERLAP:
                continue
            view, score = side
            out[p][view].append((score ** 2 * height * (1 - cover), f, box, score, height))
    for p in out:
        for v in VIEWS:
            out[p][v].sort(key=lambda c: -c[0])
    return out


def crop(image, box, height):
    h, w = image.shape[:2]
    x0, y0 = int(max(box[0] - PAD * height, 0)), int(max(box[1] - PAD * height, 0))
    x1, y1 = int(min(box[2] + PAD * height, w)), int(min(box[3] + PAD * height, h))
    return image[y0:y1, x0:x1].copy(), [x0, y0, x1, y1]


def sharpness(img):
    body = img[int(img.shape[0] * 0.2):int(img.shape[0] * 0.65)]
    return float(cv2.Laplacian(cv2.cvtColor(body, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()) if body.size else 0.0


def closeup_refs(closeups, scene):
    """{player: {face, back, number, name}} from the confirmed links of a scene: the most frontal large face and the sharpest back."""
    items = {i["id"]: i for i in closeups.get("items", [])}
    out = {}
    for link in closeups.get("links", []):
        if link.get("scene") != scene or not link.get("confirmed"):
            continue
        linked = [items[i] for i in link.get("items", []) if i in items]
        faces = [i["face"] for i in linked if i.get("face")]
        backs = [i["back"] for i in linked if i.get("back") and i["back"].get("crop")]
        out[link["player"]] = {
            "face": max(faces, key=lambda f: f["frontal"] * min(f["widthPx"] / 200, 1.0))["crop"] if faces else None,
            "back": max(backs, key=lambda b: b.get("sharpness", 0.0))["crop"] if backs else None,
            "number": link.get("number"), "name": link.get("name")}
    return out


def read_frames(clip, wanted):
    """{frame: image} for the wanted clip frames, reading the clip once."""
    cap, out, f = video_io.open_video(clip), {}, 0
    last = max(wanted) if wanted else -1
    while f <= last:
        ok, image = cap.read()
        if not ok:
            raise OSError(f"{clip} ends after {f} frames, frame {last} is needed")
        if f in wanted:
            out[f] = image
        f += 1
    cap.release()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("clip"), ap.add_argument("detections"), ap.add_argument("scene"), ap.add_argument("output")
    ap.add_argument("--closeups")
    ap.add_argument("--players", nargs="*")
    a = ap.parse_args(argv)
    scene = Path(a.scene)
    meta = json.loads((scene / "meta.json").read_text())
    det = json.loads(Path(a.detections).read_text())
    ratio = det["fps"] / meta["fps"]
    players = dict(np.load(f"{a.detections}.players_own.npz"))
    teams = {e["id"]: e["team"] for e in meta["entities"] if e["kind"] == "player"}
    keepers = {e["id"] for e in meta["entities"] if e.get("role") == "goalkeeper"}
    ids = [p for p in teams if f"{p}.kp" in players and (not a.players or p in a.players)]
    refs = closeup_refs(json.loads(Path(a.closeups).read_text()), scene.name) if a.closeups else {}
    people = [[b[:4] for b in det["frames"][min(int(round(f * ratio)), len(det["frames"]) - 1)].get("main", [])]
              for f in range(meta["frames"])]
    _, tracks = load_scene(scene)
    players_only = [i for i, e in enumerate(meta["entities"]) if e["kind"] == "player"]
    xy = np.full(tracks[:, :, :2].shape, np.nan)
    xy[:, players_only] = tracks[:, players_only, :2]   # the ball does not count as a person nearby
    column = {e["id"]: i for i, e in enumerate(meta["entities"])}
    cands = candidates(players, ids, people, xy, column)
    wanted = {min(int(round(c[1] * ratio)), len(det["frames"]) - 1) for p in ids for v in VIEWS for c in cands[p][v][:SHARP_TOP]}
    images = read_frames(a.clip, wanted)
    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    index_path = out / "index.json"
    index = json.loads(index_path.read_text()) if a.players and index_path.exists() else {}
    for p in ids:
        entry = {"team": teams[p], "source": "broadcast", "views": {}}
        if p in keepers:   # a goalkeeper's kit differs from his team's: teams.json may describe it as TEAM-gk (tools/photo_ai.py kit_of)
            entry["kit"] = f"{teams[p]}-gk"
        folder = out / p
        for v in VIEWS:
            best = None
            for quality, f, box, score, height in cands[p][v][:SHARP_TOP]:
                img, rect = crop(images[min(int(round(f * ratio)), len(det["frames"]) - 1)], box, height)
                sharp = sharpness(img)
                if best is None or sharp * quality > best[0]:
                    best = (sharp * quality, f, img, rect, score, height, sharp)
            if best is None:
                continue
            _, f, img, rect, score, height, sharp = best
            folder.mkdir(exist_ok=True)
            cv2.imwrite(str(folder / f"{v}.png"), img)
            entry["views"][v] = {"frame": int(f), "lens": 0, "facing": round(score, 2), "height_px": round(height), "sharpness": round(sharp, 1), "box": rect}
        ref = refs.get(p)
        if ref:
            folder.mkdir(exist_ok=True)
            for kind, name in (("face", "face.png"), ("back", "back-closeup.png")):
                if ref[kind] and Path(ref[kind]).exists():
                    shutil.copyfile(ref[kind], folder / name)
                    entry.setdefault("closeup", {})[kind] = name
            entry["number"], entry["backName"] = ref["number"], ref["name"]
        index[p] = entry
        have = ", ".join(f"{v} F{e['frame']} ({e['height_px']} px)" for v, e in entry["views"].items()) or "no usable view"
        print(f"{p}: {have}" + (f"; close-up {', '.join(entry['closeup'])}" if entry.get("closeup") else ""))
    atomic_write.write_json(index_path, index, indent=1, ensure_ascii=False)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
