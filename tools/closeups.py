#!/usr/bin/env python3
"""Close-up sightings of a broadcast video (feature 032): players seen large in close-ups and replays, with face, back, shirt number,
back name and shirt colour, as material for realistic faces and as identity for the players of a scene (tools/closeup_link.py).

  1. Persons: every EVERY-th frame of the shots of kind closeup or replay (tools/shot_list.py), pose model on the frame. A person
     counts from MIN_PERSON px box height; persons are linked across the sampled frames of a shot by box overlap.
  2. Back or front from the shoulders alone (in a close-up the hips are mostly below the picture): the left shoulder left of the right
     one in the image is the back.
  3. Back: the name line and the number are found as print that stands out from the shirt colour; TrOCR reads both. A number counts
     only when our digit network (tools/jersey_reader.py) reads the same: each alone reads blocky kit fonts confidently wrong. Readings
     are voted per person, weighted by their confidence. Names are the reliable key; numbers stay often empty (second opinion: image AI).
  4. Front: MediaPipe face landmarks on the head crop; frontal score from the nose between the outer eye corners.
  5. Shirt colour: median Lab below the shoulders; with --det the nearest colour cluster of the scene (tools/veo_colors.py --cluster)
     gives the team class.

Crops (best face, best back per person) go into the folder beside OUT.json and stay local: the repository is public, faces of real players
never go into git, docs or a pull request. Readings are a proposal: a number or name that is not clear stays empty (never guessed), and
the link to a scene player is confirmed by the owner.

Usage:
    .venv/bin/python tools/closeups.py VIDEO SHOTS.json OUT.json [--det SCENE.det.json] [--every 5] [--shots 6,33]
"""
import argparse
import difflib
import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import video_io  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
POSE_MODEL = REPO / "models" / "yolo11x-pose.pt"
OCR_MODEL = REPO / "models" / "trocr-base-printed"
KINDS = ("closeup", "replay")
EVERY = 5               # every how many frames of a close-up shot is looked at
MIN_PERSON = 160.0      # px box height from which a person counts as seen up close
MIN_SHOULDER = 40.0     # px shoulder distance from which a back is read
SHOULDER_CONF = 0.5     # keypoint confidence both shoulders need
SIDE_MARGIN = 0.1       # share of the shoulder distance: below this the person stands sideways (neither back nor front)
LINK_IOU = 0.3          # box overlap that continues a person from the last sampled frame
LINK_GAP = 2            # sampled frames a person may be missing and still continue
INK_DISTANCE = 45.0     # Lab distance from the shirt colour from which a pixel counts as print
MIN_FACE = 60.0         # px face width from which a face is kept
NAME_SIMILAR = 0.8      # names at least this similar are one name (a misread letter)
MIN_NAME = 3
SHARP = 100.0           # Laplacian variance from which a back counts as sharp when the best back crop is chosen
MIN_TEXT_PX = 8          # pixels: a print crop smaller than this in either direction is not read
MIN_VOTE = 0.5          # share of the weight the winning reading needs, otherwise the field stays empty
# TrOCR (printed) is fine-tuned on shop receipts: print it cannot read comes out as receipt words. They are never a back name.
RECEIPT_WORDS = {"ITEM", "ITEMS", "AMOUNT", "CASH", "CASHIER", "TOTAL", "SUBTOTAL", "WWW", "CHANGE", "QTY", "PRICE", "TAX", "GST", "DATE",
                 "TIME", "INVOICE", "RECEIPT", "DISCOUNT", "ROUNDING", "TEL", "FAX", "MASTER", "VISA", "CARD", "BALANCE", "THANK", "YOU"}
NOSE, L_EYE, R_EYE, L_EAR, R_EAR, L_SHOULDER, R_SHOULDER = 0, 1, 2, 3, 4, 5, 6
EYE_OUTER, NOSE_TIP = (33, 263), 1      # MediaPipe face mesh


# ---------------------------------------------------------------- geometry of a person

def view_side(kp):
    """'back', 'front' or None (sideways or shoulders not seen) from the shoulders: kp (17, 3) x, y, confidence."""
    ls, rs = kp[L_SHOULDER], kp[R_SHOULDER]
    if min(ls[2], rs[2]) < SHOULDER_CONF:
        return None
    width = np.hypot(*(rs[:2] - ls[:2]))
    if abs(rs[0] - ls[0]) < SIDE_MARGIN * max(width, 1e-6):
        return None
    return "back" if ls[0] < rs[0] else "front"


def back_box(kp, shape):
    """Box (x0, y0, x1, y1) of the upper back from the shoulders, clipped to the image; None when the shoulders are too close."""
    ls, rs = kp[L_SHOULDER, :2], kp[R_SHOULDER, :2]
    sw = float(np.hypot(*(rs - ls)))
    if sw < MIN_SHOULDER:
        return None
    cx, top = (ls[0] + rs[0]) / 2, (ls[1] + rs[1]) / 2 - 0.25 * sw
    h, w = shape[:2]
    box = (max(int(cx - 0.75 * sw), 0), max(int(top), 0), min(int(cx + 0.75 * sw), w), min(int(top + 1.4 * sw), h))
    return box if box[2] - box[0] > 10 and box[3] - box[1] > 10 else None


def head_box(kp, shape):
    """Square box around the head from nose, eyes, ears and shoulders, generous enough for hair and chin; None when no face point."""
    face = kp[[NOSE, L_EYE, R_EYE, L_EAR, R_EAR]]
    seen = face[face[:, 2] > 0.3, :2]
    if not len(seen):
        return None
    shoulders = kp[[L_SHOULDER, R_SHOULDER]]
    sw = float(np.hypot(*(shoulders[1, :2] - shoulders[0, :2]))) if shoulders[:, 2].min() > 0.3 else 0.0
    size = max(sw * 0.9, float(np.ptp(seen[:, 0])) * 2.6, 40.0)
    cx, cy = seen.mean(axis=0)
    half = 0.8 * size
    h, w = shape[:2]
    box = (max(int(cx - half), 0), max(int(cy - 1.05 * half), 0), min(int(cx + half), w), min(int(cy + 0.95 * half), h))
    return box if box[2] - box[0] > 20 and box[3] - box[1] > 20 else None


def shirt_lab(image, kp):
    """Median Lab (OpenCV 8-bit scale) of the shirt just below the shoulders; None when the shoulders are not seen."""
    ls, rs = kp[L_SHOULDER], kp[R_SHOULDER]
    if min(ls[2], rs[2]) < SHOULDER_CONF:
        return None
    sw = float(np.hypot(*(rs[:2] - ls[:2])))
    cx, cy = (ls[0] + rs[0]) / 2, (ls[1] + rs[1]) / 2
    crop = image[max(int(cy + 0.1 * sw), 0):max(int(cy + 0.7 * sw), 0), max(int(cx - 0.3 * sw), 0):max(int(cx + 0.3 * sw), 0)]
    if crop.size < 30:
        return None
    return np.median(cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(float), axis=0)


def sharpness(image):
    """Variance of the Laplacian at 200 px height: low for a back smeared by a fast replay."""
    h, w = image.shape[:2]
    grey = cv2.cvtColor(cv2.resize(image, (max(int(w * 200 / h), 1), 200), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(grey, cv2.CV_64F).var())


def iou(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(x1 - x0, 0) * max(y1 - y0, 0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


# ---------------------------------------------------------------- print on the back

def text_parts(back):
    """Name line and number in a back crop (BGR), as boxes (x0, y0, x1, y1) in the crop or None: print is what stands out from the
    shirt colour (median of the middle), grass is not print. The name is the widest piece in the upper half with its neighbours on the
    same line; the number the tall pieces in the lower part."""
    H, W = back.shape[:2]
    lab = cv2.cvtColor(back, cv2.COLOR_BGR2LAB).astype(float)
    shirt = np.median(lab[int(.1 * H):int(.9 * H), int(.25 * W):int(.75 * W)].reshape(-1, 3), axis=0)
    ink = (np.linalg.norm(lab - shirt, axis=2) > INK_DISTANCE).astype(np.uint8)
    hsv = cv2.cvtColor(back, cv2.COLOR_BGR2HSV)
    ink[(hsv[..., 0] > 35) & (hsv[..., 0] < 85) & (hsv[..., 1] > 60)] = 0
    _, _, stats, _ = cv2.connectedComponentsWithStats(ink)
    pieces = [s for s in stats[1:] if s[4] > 15 and s[0] > 0 and s[0] + s[2] < W and .12 * W < s[0] + s[2] / 2 < .88 * W]
    letters = [s for s in pieces if s[1] + s[3] < .55 * H and .03 * H < s[3] < .2 * H]
    name = None
    if letters:
        seed = max(letters, key=lambda s: s[2])
        line = [s for s in letters if abs((s[1] + s[3] / 2) - (seed[1] + seed[3] / 2)) < .6 * seed[3]]
        name = _hull(line)
    digits = [s for s in pieces if s[3] > .25 * H and s[1] > .3 * H]
    return name, (_hull(digits) if digits else None)


def _hull(stats):
    return (int(min(s[0] for s in stats)), int(min(s[1] for s in stats)),
            int(max(s[0] + s[2] for s in stats)), int(max(s[1] + s[3] for s in stats)))


def padded(image, box, pad):
    """Crop of box with pad × its height around it, the border filled with the colour at the edge."""
    x0, y0, x1, y1 = box
    p = int(pad * (y1 - y0)) + 1
    big = cv2.copyMakeBorder(image, p, p, p, p, cv2.BORDER_REPLICATE)
    return big[y0:y1 + 2 * p, x0:x1 + 2 * p]


def clean_number(text):
    """Shirt number 1–99 from a reading, or None."""
    digits = re.sub(r"\D", "", text or "")
    return int(digits) if digits and len(digits) <= 2 and 1 <= int(digits) <= 99 else None


def clean_name(text):
    """Back name in capitals (letters, hyphen, apostrophe, space), or None when it is too short to be a name."""
    name = re.sub(r"[^A-ZÀ-ÖØ-Þ' -]", "", (text or "").upper()).strip(" -'")
    if sum(c.isalpha() for c in name) < MIN_NAME or any(word in RECEIPT_WORDS for word in re.split(r"[ -]", name)):
        return None
    return name


def vote(readings, similar=None):
    """(value, confidence) from readings [(value, weight)]: the weight share of the best value, values that are similar (a function
    a, b -> bool) counted together under the heaviest spelling. (None, share) when the best value has less than MIN_VOTE of the weight."""
    readings = [(v, w) for v, w in readings if v is not None and w > 0]
    if not readings:
        return None, 0.0
    groups = []      # [spellings {value: weight}]
    for value, w in readings:
        for g in groups:
            if value in g or (similar and any(similar(value, other) for other in g)):
                g[value] = g.get(value, 0.0) + w
                break
        else:
            groups.append({value: w})
    total = sum(w for _, w in readings)
    best = max(groups, key=lambda g: sum(g.values()))
    share = sum(best.values()) / total
    return (max(best, key=best.get) if share >= MIN_VOTE else None), round(share, 3)


def agreed(first, second):
    """A number reading only when both readers say the same: each alone reads blocky kit fonts confidently wrong (a 3 as 1)."""
    return (first[0], min(first[1], second[1])) if first[0] is not None and first[0] == second[0] else (None, 0.0)


def similar_names(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio() >= NAME_SIMILAR


# ---------------------------------------------------------------- face

def frontal_score(points):
    """1 for a face seen straight from the front, towards 0 when turned: the nose tip between the outer eye corners (MediaPipe face
    mesh points, n × 2 pixels)."""
    a, b = points[EYE_OUTER[0]], points[EYE_OUTER[1]]
    span = np.linalg.norm(b - a)
    if span < 1e-6:
        return 0.0
    across = (b - a) / span
    offset = float(np.dot(points[NOSE_TIP] - (a + b) / 2, across))
    return float(np.clip(1 - abs(offset) / (0.5 * span), 0.0, 1.0))


# ---------------------------------------------------------------- readers (heavy models, loaded once)

class Readers:
    def __init__(self):
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        from ultralytics import YOLO
        import face_atlas
        import jersey_reader
        self.torch, self.jersey = torch, jersey_reader
        self.pose = YOLO(str(POSE_MODEL))
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.proc = TrOCRProcessor.from_pretrained(str(OCR_MODEL))
        self.ocr = VisionEncoderDecoderModel.from_pretrained(str(OCR_MODEL)).to(self.device).eval()
        self.digits = jersey_reader.load_net()
        self.landmarker = face_atlas.make_landmarker()
        self.face_atlas = face_atlas

    def persons(self, image):
        r = self.pose.predict(image, device=self.device, verbose=False)[0]
        return r.boxes.xyxy.cpu().numpy(), r.keypoints.data.cpu().numpy()

    def text(self, bgr):
        """TrOCR reading of one line: (text, confidence = product of the token probabilities); nothing for a crop under MIN_TEXT_PX."""
        if min(bgr.shape[:2]) < MIN_TEXT_PX:   # a strip a few pixels high: nothing to read (and the processor takes 3 rows for colour channels)
            return "", 0.0
        px = self.proc(images=cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), return_tensors="pt", input_data_format="channels_last").pixel_values.to(self.device)
        with self.torch.no_grad():
            out = self.ocr.generate(px, max_new_tokens=16, output_scores=True, return_dict_in_generate=True)
        conf = float(self.torch.stack([s.softmax(-1).max(-1).values[0] for s in out.scores]).prod()) if out.scores else 0.0
        return self.proc.batch_decode(out.sequences, skip_special_tokens=True)[0], conf

    def number(self, back, box):
        """Our digit network on the number, laid out as in its training backs (number 0.4 of the crop height, centre at 0.58)."""
        jr = self.jersey
        x0, y0, x1, y1 = box
        H = (y1 - y0) / 0.4
        W = H * jr.CROP_W / jr.CROP_H
        cx, top = (x0 + x1) / 2, (y0 + y1) / 2 - 0.58 * H
        quad = np.float32([[cx - W / 2, top], [cx + W / 2, top], [cx + W / 2, top + H], [cx - W / 2, top + H]])
        p = jr.predict_steady(*self.digits, jr.crop_back(back, quad)[None])[0]
        k = int(np.argmax(p))
        return (k if k != jr.NO_NUMBER else None), float(p[k])

    def face(self, image, box):
        """Face points (468 × 2, image pixels) in a head box, or None."""
        x0, y0, x1, y1 = box
        crop = cv2.resize(image[y0:y1, x0:x1], (self.face_atlas.CROP, self.face_atlas.CROP), interpolation=cv2.INTER_CUBIC)
        points = self.face_atlas.landmarks(self.landmarker, cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        if points is None:
            return None
        return np.float32([x0, y0]) + points[:468] * np.float32([(x1 - x0) / crop.shape[1], (y1 - y0) / crop.shape[0]])


# ---------------------------------------------------------------- one frame, one shot

def observe(readers, image, frame):
    """Persons of one frame seen up close: dicts with box, side, readings, face and the crops."""
    seen = []
    for box, kp in zip(*readers.persons(image)):
        if box[3] - box[1] < MIN_PERSON:
            continue
        side = view_side(kp)
        obs = {"frame": frame, "box": [round(float(v), 1) for v in box], "side": side, "lab": shirt_lab(image, kp),
               "numbers": [], "names": [], "face": None, "back": None}
        if side == "back" and (bb := back_box(kp, image.shape)) is not None:
            back = image[bb[1]:bb[3], bb[0]:bb[2]].copy()   # a view would keep the whole frame in memory until the video is done
            name_box, number_box = text_parts(back)
            if name_box is not None:
                text, conf = readers.text(padded(back, name_box, 0.3))
                obs["names"].append((clean_name(text), conf))
            if number_box is not None:
                text, conf = readers.text(padded(back, number_box, 0.15))
                obs["numbers"].append(agreed((clean_number(text), conf), readers.number(back, number_box)))
            sharp = sharpness(back)
            obs["back"] = {"box": list(bb), "score": float(bb[2] - bb[0]) * min(sharp / SHARP, 1.0) * (1.0 if number_box is not None else 0.5),
                           "sharpness": round(sharp, 1), "image": back}
        elif side == "front" and (hb := head_box(kp, image.shape)) is not None:
            points = readers.face(image, hb)
            if points is not None:
                width = float(np.ptp(points[:, 0]))
                if width >= MIN_FACE:
                    x0, y0 = points.min(axis=0)
                    x1, y1 = points.max(axis=0)
                    frontal = frontal_score(points)
                    obs["face"] = {"box": [round(float(v), 1) for v in (x0, y0, x1, y1)], "frontal": round(frontal, 3),
                                   "widthPx": round(width, 1), "score": frontal * min(width / 200, 1.0),
                                   "image": image[hb[1]:hb[3], hb[0]:hb[2]].copy()}
        seen.append(obs)
    return seen


def link(observations):
    """Persons across the sampled frames of one shot: lists of observations, continued by box overlap with the last box."""
    tracks = []      # [observations]
    for step, frame_obs in enumerate(observations):
        open_tracks = [t for t in tracks if step - t[-1]["step"] <= LINK_GAP]
        taken = set()
        for obs in sorted(frame_obs, key=lambda o: -(o["box"][3] - o["box"][1])):
            obs["step"] = step
            best, best_iou = None, LINK_IOU
            for i, t in enumerate(open_tracks):
                if i not in taken and (v := iou(t[-1]["box"], obs["box"])) >= best_iou:
                    best, best_iou = i, v
            if best is None:
                tracks.append([obs])
            else:
                taken.add(best)
                open_tracks[best].append(obs)
    return tracks


def summarise(track, shot_index, kind, number, crops, clusters):
    """One close-up sighting from the observations of a person in a shot; writes the best face and back crop."""
    item_id = f"{shot_index:03d}-{number:02d}"
    largest = max(track, key=lambda o: o["box"][3] - o["box"][1])
    num, num_conf = vote([r for o in track for r in o["numbers"]])
    name, name_conf = vote([r for o in track for r in o["names"]], similar_names)
    labs = [o["lab"] for o in track if o["lab"] is not None]
    lab = np.median(labs, axis=0) if labs else None
    item = {"id": item_id, "shot": shot_index, "kind": kind, "frames": [track[0]["frame"], track[-1]["frame"]], "box": largest["box"],
            "sightings": len(track), "face": None, "back": None, "number": num, "numberConf": num_conf, "name": name,
            "nameConf": name_conf, "shirtLab": None if lab is None else [round(float(v), 1) for v in lab], "team": None,
            "teamDistance": None, "crop": {}}
    if lab is not None and clusters:
        d = np.linalg.norm(np.asarray(clusters["centres"], float) - lab, axis=1)
        nearest = int(np.argmin(d))
        item["team"], item["teamDistance"] = int(clusters["classes"][str(nearest)]), round(float(d.min()), 1)   # JSON keys are text
    for part in ("face", "back"):
        found = [o for o in track if o[part] is not None]
        if not found:
            continue
        best = max(found, key=lambda o: o[part]["score"])
        info = {k: v for k, v in best[part].items() if k not in ("image", "score")}
        info["frame"] = best["frame"]
        if part == "face":
            info["landmarks"] = True
        path = crops / f"{item_id}-{part}.png"
        cv2.imwrite(str(path), best[part]["image"])
        info["crop"] = item["crop"][part] = str(path)
        item[part] = info
    return item


# ---------------------------------------------------------------- whole video

def chosen_shots(shots, only=None):
    return [(i, s) for i, s in enumerate(shots) if s["kind"] in KINDS and (only is None or i in only)]


def sightings(video, shots, readers, crops, every=EVERY, clusters=None, only=None):
    wanted = chosen_shots(shots, only)
    frames = {f: i for i, s in wanted for f in range(s["start"], s["end"], every)}
    observed = {i: [] for i, _ in wanted}
    cap = video_io.open_video(video)
    began, last = time.time(), max(frames, default=-1)
    for f in range(last + 1):
        ok = cap.grab()
        if not ok:
            break
        if f in frames:
            _, image = cap.retrieve()
            observed[frames[f]].append(observe(readers, image, f))
            if len(observed[frames[f]]) % 10 == 0:
                print(f"frame {f}/{last}, {time.time() - began:.0f} s", end="\r", flush=True)
    items = []
    for i, s in wanted:
        tracks = [t for t in link(observed[i]) if len(t) > 1 or t[0]["face"] is not None or t[0]["back"] is not None]   # no glimpses
        for k, track in enumerate(tracks):
            items.append(summarise(track, i, s["kind"], k, crops, clusters))
    return items


def carry_over(old, items, only=None):
    """(items, links, lost) of a new run over an earlier result `old`: with `only` (shot indices) the sightings of the other shots stay; a
    link the owner confirmed stays when each of its sightings is still the same one (frames and box), otherwise it is listed in lost."""
    before = {i["id"]: i for i in old.get("items", [])}
    if only is not None:
        items = [i for i in before.values() if i["shot"] not in only] + items
    now = {i["id"]: i for i in items}
    confirmed = [link for link in old.get("links", []) if link.get("confirmed")]

    def same(i):
        return i in now and i in before and (now[i]["frames"], now[i]["box"]) == (before[i]["frames"], before[i]["box"])

    links = [link for link in confirmed if all(same(i) for i in link["items"])]
    return items, links, [link for link in confirmed if link not in links]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("shots")
    ap.add_argument("out")
    ap.add_argument("--det", help="detections of a scene with colour clusters (tools/veo_colors.py --cluster): team class per sighting")
    ap.add_argument("--every", type=int, default=EVERY)
    ap.add_argument("--shots", dest="only", help="only these shot indices, comma separated")
    a = ap.parse_args(argv)
    shots = json.loads(Path(a.shots).read_text())["shots"]
    clusters = json.loads(Path(a.det).read_text()).get("colourClusters") if a.det else None
    only = {int(v) for v in a.only.split(",")} if a.only else None
    out = Path(a.out)
    crops = out.with_suffix("")
    crops = crops.parent / (crops.name + "-crops")
    crops.mkdir(parents=True, exist_ok=True)
    began = time.time()
    old = json.loads(out.read_text()) if out.exists() else {}
    items = sightings(a.video, shots, Readers(), crops, a.every, clusters, only)
    items, links, lost = carry_over(old, items, only)
    if lost:
        previous = out.with_suffix(".previous.json")
        atomic_write.write_json(previous, old, indent=1)
        print(f"\nconfirmed links whose sightings changed (kept in {previous}): {', '.join(link['player'] for link in lost)}")
    atomic_write.write_json(out, {"video": a.video, "every": a.every, "items": items, "links": links}, indent=1)
    read = sum(1 for i in items if i["number"] is not None or i["name"] is not None)
    faces = sum(1 for i in items if i["face"] is not None)
    print(f"\n{len(items)} close-up sightings in {len(chosen_shots(shots, only))} shots, {faces} with a face, {read} with a number or name "
          f"({time.time() - began:.0f} s) -> {out}, crops in {crops}")


if __name__ == "__main__":
    main()
