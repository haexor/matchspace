#!/usr/bin/env python3
"""Find the disputed spots of a scene and store them for the review tool ({det}.reference.json).

Reasons (specs/003-own-reference/research.md R1):
  - occlusion: boxes of two players in the same lens overlap by more than OCCLUDE of the smaller box;
  - track end or start in the middle of the pitch (more than INSIDE_M inside the lines, not at the scene edge);
  - split or link of the analysis (feature 002);
  - check number (every player with a number, at their best reading of the back) and number unsure;
  - Veo sees a different person (only with --veo).
Plus control spots without a reason, random with a fixed seed. Spots with shared players that are at most
MERGE_S apart become one, as long as it does not grow longer than LONGEST_S. Existing answers stay and are found again through their anchors.

Usage:
    .venv/bin/python tools/review_spots.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--control 5]
"""
import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import reference as ref  # noqa: E402

OCCLUDE = 0.3        # share of the smaller box from which an overlap counts as occlusion
GAP_S = 0.5          # s: shorter pauses in an occlusion belong to it
WINDOW_S = 1.5       # s: window before and after the spot
MERGE_S = 1.0        # s: spots with shared players that are at most this far apart are one
INSIDE_M = 1.0       # m: how far inside the lines a track end must lie
NEAR_M = 5.0         # m: players this close to a track end are participants
LONGEST_S = 6.0      # s: spots grow to at most this length when merged
MAX_PLAYERS = 3      # and to this many participants; more cannot be taken in at once, larger scrums become several questions
SPLIT_FROM = 3       # If more than this many players were involved at a track end, it becomes one question per player
CONTROL_AWAY_S = 2.0  # s: control spots this far away from spots of the same player
CROP_MIN = 400       # px: smallest width of the crop (players are only about 25 × 60 px)
CROP_PAD = 60        # px: margin around the boxes
CROP_ASPECT = 1.6    # width : height of the crop, always the same so the view stays large and calm
LENS_SIZE = (2048, 1024)
PRIORITY = {"split": 3.0, "link": 3.0, "veo": 3.0, "occlusion": 2.0, "end": 2.0, "start": 2.0,
            "number-unsure": 1.5, "number": 1.0, "control": 0.5}
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _overlap(a: Sequence[float], b: Sequence[float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return ix * iy / small if small > 0 else 0.0


def _runs(frames: Sequence[int], gap: int) -> list[tuple[int, int]]:
    out = []
    for f in sorted(frames):
        if out and f - out[-1][1] <= gap:
            out[-1][1] = f
        else:
            out.append([f, f])
    return [tuple(r) for r in out]


class _Scene:
    """Helper data: detections per player, players per frame."""

    def __init__(self, identity: Mapping, boxes: Mapping, ground: Mapping, n_frames: int, lens_size=LENS_SIZE):
        self.fps = identity["fps"]
        self.lens_size = tuple(lens_size)
        self.n = n_frames
        self.boxes, self.ground = boxes, ground
        self.dets = {name: [tuple(d) for d in p["detections"]] for name, p in identity["players"].items()}
        self.team = {name: p["team"] for name, p in identity["players"].items()}
        self.at: dict[int, list[tuple[str, tuple]]] = {}
        for name, dets in self.dets.items():
            for d in dets:
                self.at.setdefault(d[0], []).append((name, d))

    def near(self, frame: int, where, exclude: str) -> list[str]:
        """Who could have taken over at a track end: players whose own track begins or ends within the window (± WINDOW_S)
        closer than NEAR_M, the nearest first. Anyone who simply keeps running is not included; a
        swap with them would be an occlusion and thus a spot of its own."""
        found, w = {}, int(WINDOW_S * self.fps)
        for name, dets in self.dets.items():
            for d in (dets[0], dets[-1]):
                dist = float(np.hypot(*(np.asarray(self.ground[d]) - where)))
                if name != exclude and abs(d[0] - frame) <= w and dist < NEAR_M:
                    found[name] = min(dist, found.get(name, dist))
        return sorted(found, key=lambda n: (found[n], n))


def _crop(shown: Sequence[float], lens_size: Sequence[int]) -> list[int]:
    """Crop [x, y, width, height] around the boxes: fixed aspect ratio, with margin, inside the lens image."""
    x1, y1, x2, y2 = shown
    lw, lh = lens_size
    cw = max(CROP_MIN, x2 - x1 + 2 * CROP_PAD, (y2 - y1 + 2 * CROP_PAD) * CROP_ASPECT)
    cw = min(cw, lw, lh * CROP_ASPECT)
    ch = cw / CROP_ASPECT
    x = min(max((x1 + x2 - cw) / 2, 0), lw - cw)
    y = min(max((y1 + y2 - ch) / 2, 0), lh - ch)
    return [round(x), round(y), round(cw), round(ch)]


def _spot(sc: _Scene, kinds: Sequence[str], frame: int, lo: int, hi: int, players: set[str], number=None) -> ref.Spot | None:
    w = int(WINDOW_S * sc.fps)
    start, end = max(0, lo - w), min(sc.n - 1, hi + w)
    window = {name: [d for d in sc.dets[name] if start <= d[0] <= end] for name in sorted(players)}
    seen = [d[1] for dets in window.values() for d in dets]
    if not seen:
        return None
    lens = Counter(seen).most_common(1)[0][0]   # one lens is shown; the boxes of the others are missing there
    before, after, letters = [], [], {}
    for name, dets in window.items():
        b = [d for d in dets if d[0] < frame]
        a = [d for d in dets if d[0] >= frame]
        if not b and not a:
            continue
        letter = letters.setdefault(name, LETTERS[len(letters) % len(LETTERS)])
        boxes = {d[0]: list(sc.boxes[d]) for d in dets if d[1] == lens}
        if b:
            before.append(ref.Participant(name, letter, [*b[-1], *sc.boxes[b[-1]]], boxes))
        if a:
            after.append(ref.Participant(name, letter, [*a[0], *sc.boxes[a[0]]], boxes))
    shown = [b for p in before + after for b in p.boxes.values()]
    if not shown:
        return None
    x1, y1 = min(b[0] for b in shown), min(b[1] for b in shown)
    x2, y2 = max(b[2] for b in shown), max(b[3] for b in shown)
    crop = _crop((x1, y1, x2, y2), sc.lens_size)
    before_letters = {p.letter for p in before}
    proposal = {p.letter: (p.letter if p.letter in before_letters else None) for p in after}
    key = json.dumps([frame, sorted(p.anchor[:3] for p in before), sorted(p.anchor[:3] for p in after), sorted(kinds)])
    sid = hashlib.sha1(key.encode()).hexdigest()[:12]
    priority = max(PRIORITY[k] for k in kinds) + (0.5 if len({sc.team[p] for p in players}) > 1 else 0.0)
    return ref.Spot(sid, sorted(set(kinds)), frame, start, end, int(lens), crop, before, after, proposal, priority, number)


def find_spots(identity: Mapping, boxes: Mapping, ground: Mapping, pitch: tuple[float, float], n_frames: int,
               best_back: Mapping[str, int] | None = None, unsure: Mapping[str, int] | None = None,
               veo: Sequence[tuple[int, str]] = (), lens_size: Sequence[int] = LENS_SIZE) -> list[ref.Spot]:
    """Disputed spots, ordered by time. boxes, ground: (frame, lens, box) -> box in the frame / ground position;
    best_back: player with number -> frame of the best reading of the back; unsure: player -> frame; veo: (frame, player)."""
    sc = _Scene(identity, boxes, ground, n_frames, lens_size)
    fps, events = sc.fps, []                       # [lo, hi, reasons, players]
    pairs: dict[tuple[str, str], list[int]] = {}
    for f, here in sc.at.items():
        for i, (a, da) in enumerate(here):
            for b, db in here[i + 1:]:
                if da[1] == db[1] and a != b and _overlap(boxes[da], boxes[db]) > OCCLUDE:
                    pairs.setdefault(tuple(sorted((a, b))), []).append(f)
    for pair, frames in pairs.items():
        for lo, hi in _runs(frames, int(GAP_S * fps)):
            events.append([lo, hi, {"occlusion"}, set(pair)])
    half_l, half_w = pitch[0] / 2 - INSIDE_M, pitch[1] / 2 - INSIDE_M
    edge = int(0.5 * fps)
    for name, dets in sc.dets.items():
        for kind, d in (("start", dets[0]), ("end", dets[-1])):
            x, y = sc.ground[d]
            if abs(x) > half_l or abs(y) > half_w or d[0] < edge or d[0] > n_frames - 1 - edge:
                continue
            f = d[0] if kind == "start" else d[0] + 1
            others = sc.near(d[0], np.asarray((x, y)), name)
            groups = [others] if 1 + len(others) <= SPLIT_FROM else [[o] for o in others]   # scrum: pairs
            events += [[f, f, {kind}, {name, *g}] for g in groups]
    for e in identity.get("events", []):
        events.append([e["frame"], e["frame"], {e["kind"]}, {p for p in e.get("players", []) if p in sc.dets}])
    for f, name in veo:
        events.append([f, f, {"veo"}, {name}])
    merged: list[list] = []                        # [lo, hi, reasons, players, midpoint of the first event]
    for e in sorted(events, key=lambda e: (e[0] + e[1]) / 2):
        mid = (e[0] + e[1]) / 2
        for m in merged:
            if ((m[3] & e[3]) and e[0] <= m[1] + MERGE_S * fps and m[0] <= e[1] + MERGE_S * fps
                    and max(m[1], e[1]) - min(m[0], e[0]) <= LONGEST_S * fps and len(m[3] | e[3]) <= MAX_PLAYERS):
                m[0], m[1] = min(m[0], e[0]), max(m[1], e[1])
                m[2] |= e[2]
                m[3] |= e[3]
                break
        else:
            merged.append([e[0], e[1], set(e[2]), set(e[3]), mid])
    spots = [_spot(sc, sorted(m[2]), (m[0] + m[1] + 1) // 2, m[0], m[1], m[3]) for m in merged if m[3]]
    # Without participants before or after there is nothing to assign (a track ends, nobody takes over)
    spots = [s for s in spots if s is not None and s.before and s.after]
    players = identity["players"]
    for name, f in (best_back or {}).items():
        if players.get(name, {}).get("number") is not None:
            spots.append(_spot(sc, ["number"], f, f, f, {name}, players[name]["number"]))
    for name, f in (unsure or {}).items():
        spots.append(_spot(sc, ["number-unsure"], f, f, f, {name}))
    return sorted((s for s in spots if s is not None), key=lambda s: (s.frame, s.id))


def control_spots(identity: Mapping, boxes: Mapping, spots: Sequence[ref.Spot], n_frames: int, seed: int,
                  n: int = 5, lens_size: Sequence[int] = LENS_SIZE) -> list[ref.Spot]:
    """n random spots without a reason: a player who is visible 1.5 s before and after, not close to a
    spot with them. The same seed gives the same spots."""
    sc = _Scene(identity, boxes, {}, n_frames, lens_size)
    w, away = int(WINDOW_S * sc.fps), CONTROL_AWAY_S * sc.fps
    busy: dict[str, list[int]] = {}
    for s in spots:
        for p in s.before + s.after:
            busy.setdefault(p.player, []).append(s.frame)
    rng = random.Random(seed)
    names = sorted(sc.dets)
    out, used = [], set()
    for _ in range(2000):
        if len(out) >= n or not names:
            break
        name = rng.choice(names)
        frames = [d[0] for d in sc.dets[name]]
        f = rng.randrange(w, max(w + 1, n_frames - w))
        if (name, f // w) in used or any(abs(f - g) <= away for g in busy.get(name, [])):
            continue
        if not any(f - w <= g < f for g in frames) or not any(f <= g <= f + w for g in frames):
            continue
        spot = _spot(sc, ["control"], f, f, f, {name})
        if spot is not None and spot.before and spot.after:
            used.add((name, f // w))
            busy.setdefault(name, []).append(f)
            out.append(spot)
    return out


def update(path: Path, scene: str, identity: Mapping, spots: list[ref.Spot], seed: int,
           auto=None) -> tuple[int, list[ref.Answer]]:
    """Writes or extends the reference file; hand answers are found again, automatic ones (tools/
    auto_answer.py) are determined anew. auto: function (spots decided by hand) -> answers. Returns (open,
    orphaned)."""
    answers, orphaned = [], []
    if path.exists():
        old_spots, old_answers, seed = ref.from_json(json.loads(path.read_text()))
        answers, orphaned = ref.refind(old_spots, [a for a in old_answers if a.source != "auto"], spots)
    if auto is not None:
        answers += auto({a.spot for a in answers if not a.repeat})
    # answers whose spot was not found again stay in the file: they are the user's work, and the report counts them as orphaned
    data = ref.to_json(scene, identity.get("stamp", ""), spots, answers + orphaned, seed)
    tmp = Path(f"{path}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n")
    tmp.replace(path)
    decided = {a.spot for a in answers if not a.repeat}
    return sum(1 for s in spots if s.id not in decided), orphaned


def load_scene(det_path: str, camera_path: str, identity: Mapping):
    """Boxes and ground positions (middle of the box's bottom edge) of all detections in the assignment."""
    import veo_camera
    det = json.loads(Path(det_path).read_text())
    cam = veo_camera.load(camera_path)
    boxes, ground = {}, {}
    for p in identity["players"].values():
        for f, lens, box in p["detections"]:
            boxes[(f, lens, box)] = det["frames"][f][veo_camera.LENSES[lens]][box][:4]
    keys = list(boxes)
    for li, lens in enumerate(veo_camera.LENSES):
        mine = [k for k in keys if k[1] == li]
        if mine:
            b = np.array([boxes[k] for k in mine], float)
            g, _ = veo_camera.to_ground(cam, lens, np.column_stack([(b[:, 0] + b[:, 2]) / 2, b[:, 3]]))
            ground.update({k: tuple(v) for k, v in zip(mine, g)})
    return det, cam, boxes, ground


def number_frames(det_path: str, identity: Mapping) -> tuple[dict, dict]:
    """Frame of the best reading of the back per player with a number, and per player with an unsure number."""
    import jersey_reader
    cache = Path(f"{det_path}.numbers.npz")
    if not cache.exists():
        return {}, {}
    c = np.load(cache)
    owner = {tuple(d): name for name, p in identity["players"].items() for d in p["detections"]}
    best, unsure = {}, {}
    candidates = {}
    for name, ranked in identity.get("numbers", {}).items():
        number, confidence = ranked[0]
        if identity["players"].get(name, {}).get("number") is not None:
            candidates[name] = (number, best)
        elif 0.5 <= confidence < 0.9:
            candidates[name] = (number, unsure)
    score: dict[str, float] = {}
    for f, lens, box, probs, height in zip(c["frame"], c["lens"], c["box"], c["probs"], c["height"]):
        name = owner.get((int(f), int(lens), int(box)))
        if name in candidates:
            number, target = candidates[name]
            s = float(probs[number]) * jersey_reader.reading_weight(float(height))
            if s > score.get(name, 0.0):
                score[name], target[name] = s, int(f)
    return best, unsure


def main(argv: list[str] | None = None) -> None:
    import jersey_reader
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("detections")
    ap.add_argument("camera")
    ap.add_argument("--veo", nargs=3, metavar=("VEO_DIR", "VEO_ALIGN", "START_S"))
    ap.add_argument("--control", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args(argv)
    path = jersey_reader.check_private_dir(f"{args.detections}.reference.json")
    identity = json.loads(Path(f"{args.detections}.identity.json").read_text())
    det, cam, boxes, ground = load_scene(args.detections, args.camera, identity)
    best, unsure = number_frames(args.detections, identity)
    veo = veo_changes(identity, ground, det, *args.veo) if args.veo else []
    n = len(det["frames"])
    spots = find_spots(identity, boxes, ground, (cam["pitch"]["length"], cam["pitch"]["width"]), n, best, unsure, veo,
                       det.get("lensSize", LENS_SIZE))
    spots += control_spots(identity, boxes, spots, n, args.seed, args.control, det.get("lensSize", LENS_SIZE))
    spots.sort(key=lambda s: (s.frame, s.id))
    auto = auto_for(args.detections, identity, spots)
    open_, orphaned = update(path, Path(args.detections).name.split(".")[0], identity, spots, args.seed, auto)
    kinds = Counter(k for s in spots for k in s.kinds)
    print(f"{len(spots)} spots ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}); open {open_}"
          + (f"; orphaned answers {len(orphaned)}" if orphaned else ""))
    saved = ref.from_json(json.loads(path.read_text()))[1]
    print(f"answered automatically {sum(1 for a in saved if a.source == 'auto')}, "
          f"by hand {len({a.spot for a in saved if a.source == 'hand' and not a.repeat})}, open {open_}")
    print(f"-> {path}")


def auto_for(det_path: str, identity: Mapping, spots: Sequence[ref.Spot]):
    """Function for update(): answers the clear spots from the learned image features; None without a cache."""
    import appearance
    import auto_answer
    scene = appearance.read_cache(det_path)
    if scene is None:
        return None
    where = scene.index()
    groups = {n: {d[0]: np.array([0, 0, 0, d[1], 0, 0, 0, 0, d[2]], float) for d in p["detections"]}
              for n, p in identity["players"].items()}
    embedding = appearance.learn_fingerprint(scene, where, groups).embedding
    rows = {n: {d[0]: where[tuple(d)] for d in p["detections"] if tuple(d) in where} for n, p in identity["players"].items()}
    return lambda decided: auto_answer.answers(spots, rows, embedding, decided)


def veo_changes(identity: Mapping, ground: Mapping, det: Mapping, veo_dir: str, align: str, start: str) -> list[tuple[int, str]]:
    """Second opinion: frames at which, according to Veo, a player changes person for at least 1 s."""
    import jersey_eval
    import track_players
    at = jersey_eval.reference(veo_dir, align)
    truth = [at(float(start) + fr["t"]) for fr in det["frames"]]
    positions = {name: {d[0]: np.asarray(ground[tuple(d)]) for d in p["detections"]} for name, p in identity["players"].items()}
    matched = track_players.match_reference(positions, truth)
    fps = identity["fps"]
    out = []
    for name, frames in matched.items():
        runs: list[list] = []
        for f in sorted(frames):
            r = frames[f]
            if r is None:
                continue
            if runs and runs[-1][0] == r:
                runs[-1][2] = f
            else:
                runs.append([r, f, f])
        stable = [r for r in runs if r[2] - r[1] >= fps]
        out += [(b[1], name) for a, b in zip(stable, stable[1:]) if a[0] != b[0]]
    return out


if __name__ == "__main__":
    main()
