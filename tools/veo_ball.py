#!/usr/bin/env python3
"""Finds the ball itself in the video, instead of taking over Veo's ball position.

Veo's ball track is rough and lags behind; in the viewer the ball therefore often lay next to the player who was dribbling it.
Here the ball is searched for in every frame of both lenses (YOLO, class "sports ball", including uncertain hits),
without Veo data: the later own camera system will deliver only video. In the panorama the ball is only 5 to 8 pixels
large, so there are false hits:

  - Things that keep appearing at the same pixel spread over more than 2 seconds (spare balls,
    cones) do not count. A match ball lying still for that long (set piece) would be lost this way.
  - Hits are linked into pieces that are a possible ball movement; from the pieces the
    temporal chain with the highest confidence is chosen in which the ball covers every stretch at no more than 35 m/s.
    There is only one ball.

Where the ball cannot be seen (hidden at the foot, blurred in flight), tools/veo_scene.py fills the gap.

The ground position comes from the centre of the ball in the frame, assumed at ball height above the grass. A
high ball therefore appears too far from the camera; flight heights are not yet determined.

Usage (writes DETECTIONS.json.ball.npz; tools/veo_scene.py reads it if present):
    .venv/bin/python tools/veo_ball.py SCENEVIDEO DETECTIONS.json CAMERA.json [BASE_MATCH START_S]
BASE_MATCH and START_S only for comparison with Veo's ball track.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import ball_gapfill  # noqa: E402
import ball_look  # noqa: E402
import track_file  # noqa: E402
import frame_camera  # noqa: E402
import overlay_mask  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402
from pitch_model import GOAL_W  # noqa: E402
from scene_util import segments  # noqa: E402

BALL_CLASS = 32
MIN_CONF = 0.08
RADIUS = 0.11            # m
STATIC_PX, STATIC_S, STATIC_HITS = 3.0, 2.0, 6   # this many hits over this long at the same pixel (even with pauses): not a match ball
STATIC_M = 0.4          # m: with a moving broadcast camera the same spot is judged on the pitch, not in the picture (032)
IMAGE_SIZE = {False: 2048, True: 1280}   # detector input: a Veo lens image is 2048 wide, a broadcast frame 1280
MAX_SPEED = 35.0         # m/s
LINK_GAP = 0.25          # s: a ball piece may stay this long without a hit
REST_PX, REST_HITS = 4.0, 4           # pixels around the centre; this many fixed hits a resting ball needs
REST_LINK_M = 1.2        # m: the moving track must end or begin this close to the resting spot
REST_GAP_S = 0.8         # s: longest pause between fixed hits that still counts as the same rest
SRC_NONE, SRC_CHAIN, SRC_REST, SRC_LOCAL, SRC_HIGH = 0, 1, 2, 3, 4   # origin per frame in the output (source)
PIECE_COST = 0.35        # base amount per piece: single hits below this confidence do not count on their own
OFF_PITCH_M = 0.5        # m beyond the lines: a piece lying still out there is a spare ball on its stand (032)
FIXED_RAD = 0.003        # rad: something off the pitch that stays in the same direction this closely is a jacket or a sign, not the ball
STILL_M = 1.0            # m: a piece whose hits all stay this close together has not moved
STILL_HITS = 3           # hits a piece needs before it can be judged still
GOAL_HALF_M, GOAL_DEPTH_M = GOAL_W / 2 + 0.5, 3.0  # m: inside the net a still ball after a goal is the match ball


def detect(video, cam=None):
    from ultralytics import YOLO
    model = YOLO("models/yolo11m.pt")
    cam = cam or {}
    cap = video_io.open_video(video)
    out = []
    while True:
        ok, image = cap.read()
        if not ok:
            break
        views = [v for _, v in frame_camera.views(cam, image)]
        res = model.predict(views, classes=[BALL_CLASS], conf=MIN_CONF, imgsz=IMAGE_SIZE[frame_camera.is_broadcast(cam)], verbose=False)
        out.append([[li, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[4]] for li, r in enumerate(res) for b in r.boxes.data.tolist()])
        if len(out) % 150 == 0:
            print(f"  {len(out)} frames", flush=True)
    return out


def annotate_white(video, cands, cam=None):
    """Attaches the white share (tools/ball_look.py) to every candidate [lens, u, v, confidence] and reads the video once for it;
    in a broadcast clip the yellow share follows it, because the ball may be yellow there.
    Raises OSError if the video ends before the last frame: a result with missing frames must never be taken for a complete one."""
    cam = cam or {}
    shares = [ball_look.white_share] + ([ball_look.yellow_share] if frame_camera.is_broadcast(cam) else [])
    if all(len(c) >= 4 + len(shares) for cs in cands for c in cs):
        return cands
    cap = video_io.open_video(video)
    out = []
    for cs in cands:
        ok, image = cap.read()
        if not ok:
            raise OSError(f"Video ends after {len(out)} of {len(cands)} frames: {video} is cut off or damaged; "
                          "the white share cannot be read for all candidates")
        views = [v for _, v in frame_camera.views(cam, image)]
        out.append([[li, u, v, conf, *(s(views[int(li)], u, v) for s in shares)] for li, u, v, conf, *_ in cs])
    return out


def read_cache(path):
    """The candidates of a cache file, or None if it is missing or not a complete result (cut off while writing, wrong shape)."""
    try:
        cands = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(cands, list) or not all(isinstance(cs, list) and all(isinstance(c, list) and len(c) >= 4 for c in cs) for cs in cands):
        return None
    return cands


def write_cache(path, cands):
    """Writes the cache in one step (tools/atomic_write.py): a run that stops in between leaves no half file behind."""
    atomic_write.write_json(path, cands)


def lens_cutter(video, cam=None):
    """cut_crops for ball_gapfill.fill: reads the video once and cuts the requested crops."""
    def cut(todo):
        wanted = {}
        for i, t in enumerate(todo):
            wanted.setdefault(t[0], []).append(i)
        out = [None] * len(todo)
        cap = video_io.open_video(video)
        half = frame_camera.lens_height(cam or {}, int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        for f in range(max(wanted) + 1):
            ok, image = cap.read()
            if not ok:
                break
            for i in wanted.get(f, ()):
                _, lens, _, _, _, x0, y0 = todo[i]
                top = lens * half
                out[i] = image[top + y0: top + y0 + 2 * ball_gapfill.CROP, x0: x0 + 2 * ball_gapfill.CROP]
        return out
    return cut


def crop_detector(colour="white"):
    """detect_crops for ball_gapfill.fill: ball candidates in crops, low threshold."""
    from ultralytics import YOLO
    model = YOLO("models/yolo11m.pt")

    def run(crops):
        hits = []
        for k in range(0, len(crops), 32):
            res = model.predict(crops[k:k + 32], classes=[BALL_CLASS], conf=ball_gapfill.CONF, imgsz=288, verbose=False)
            for img, r in zip(crops[k:k + 32], res):   # only what looks like a ball (white), not a marker or hand
                hits.append([(cu, cv, b[4]) for b in r.boxes.data.tolist() for cu, cv in [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)]
                             if ball_look.SHARES[colour](img, cu, cv) >= ball_look.MIN_WHITE])
        return hits
    return run


def split_static(cands, fps, ground_of=None):
    """Removes candidates that lie at almost the same pixel over STATIC_S. Returns: the rest, the removed candidates (per frame, same shape)
    and the number of fixed spots. The removed ones may be a resting match ball, which only counts if it connects to the moving track (rest_fill).
    ground_of(frame, candidate) -> pitch point: with a moving camera a ball the camera follows stays at one pixel, so the same spot is
    judged on the pitch (STATIC_M) instead."""
    span = int(STATIC_S * fps)

    def key(f, c):
        if ground_of is None:
            return (c[0], round(c[1] / STATIC_PX), round(c[2] / STATIC_PX))
        p = ground_of(f, c)
        return None if np.isnan(p[0]) else (0, round(p[0] / STATIC_M), round(p[1] / STATIC_M))
    keyed = {}
    for f, cs in enumerate(cands):
        for c in cs:
            k = key(f, c)
            if k is not None:
                keyed.setdefault(k, []).append(f)
    static = set()
    for spot, frames in keyed.items():
        frames = np.array(sorted(set(frames)))
        if len(frames) >= STATIC_HITS and frames[-1] - frames[0] >= span:   # again and again at the same pixel, even with pauses
            static.add(spot)

    def near_static(f, c):
        k = key(f, c)
        return k is not None and any((k[0], k[1] + dx, k[2] + dy) in static for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    kept = [[c for c in cs if not near_static(f, c)] for f, cs in enumerate(cands)]
    dropped = [[c for c in cs if near_static(f, c)] for f, cs in enumerate(cands)]
    return kept, dropped, len(static)


def static_groups(dropped):
    """Group fixed hits into spots: list [lens, u, v, [(frame, u, v), ...]]."""
    centres = []
    for f, cs in enumerate(dropped):
        for c in cs:
            li, u, v = c[:3]
            for g in centres:
                if g[0] == li and abs(g[1] - u) <= REST_PX and abs(g[2] - v) <= REST_PX:
                    g[3].append((f, u, v))
                    break
            else:
                centres.append([li, u, v, [(f, u, v)]])
    return centres


def fixed_directions(cands, view_of, lenses, length, width):
    """Things of the ball's colour behind the pitch (stewards, signs): directions, seen from a broadcast camera, in which candidates off the pitch
    turn up on STATIC_HITS frames and more. Returns: function frame -> [(lens, u, v)] of these things in the picture."""
    seen = {}
    for f, cs in enumerate(cands):
        for c in cs:
            view, lens = view_of(f), lenses[int(c[0])]
            p = veo_camera.to_ground(view, lens, [c[1:3]], RADIUS)[0][0]
            if not np.isnan(p[0]) and abs(p[0]) < length / 2 + 2 and abs(p[1]) < width / 2 + 2:
                continue
            d = veo_camera.rays(view, lens, [c[1:3]])[0]
            key = (int(c[0]), round(np.arctan2(d[1], d[0]) / FIXED_RAD), round(np.arcsin(d[2]) / FIXED_RAD))
            seen.setdefault(key, []).append((f, d))
    near = {k: [x for a in (-1, 0, 1) for b in (-1, 0, 1) for x in seen.get((k[0], k[1] + a, k[2] + b), ())] for k in seen}
    fixed = [(k[0], np.mean([d for _, d in seen[k]], axis=0)) for k, xs in near.items() if len({f for f, _ in xs}) >= STATIC_HITS]

    def at(f):
        view, out = view_of(f), []
        for li, d in fixed:
            lens = lenses[li]
            uv = np.asarray(veo_camera.project(view, lens, (np.asarray(view["lenses"][lens]["centre"]) + 60.0 * d)[None]), float).reshape(-1)[:2]
            if not np.isnan(uv).any():
                out.append((li, float(uv[0]), float(uv[1])))
        return out
    return at


def rest_fill(pos, pix, dropped, cam, fps):
    """Resting match ball: fixed hits count where the moving track ends or begins at them (gap whose edge
    lies at most REST_LINK_M away; at the start and end of the section one edge is enough). A spare ball somewhere
    at the edge connects nowhere and stays out. Fills pos and pix in place; returns: number of filled frames."""
    n = len(pos)
    seen = ~np.isnan(pos[:, 0])
    centres = static_groups(dropped)
    filled = 0
    for li, _, _, hits in centres:
        if len(hits) < REST_HITS:
            continue
        hits = np.array(hits, float)
        u, v = float(np.median(hits[:, 1])), float(np.median(hits[:, 2]))
        p, _ = veo_camera.to_ground(cam, veo_camera.LENSES[li], [[u, v]], RADIUS)
        if np.isnan(p[0, 0]):
            continue
        p = p[0]
        frames = hits[:, 0].astype(int)
        for a, b in list(segments(~seen, 1)):   # gaps [a, b) without a ball find
            inside = frames[(frames >= a) & (frames < b)]
            if len(inside) < REST_HITS:
                continue
            before = a > 0 and np.linalg.norm(pos[a - 1] - p) <= REST_LINK_M
            after = b < n and np.linalg.norm(pos[b] - p) <= REST_LINK_M
            if not (before or after):
                continue
            first, last = a, b   # ball lies at the same spot on both sides of the gap: it rested the whole time
            if before and not after:   # only as far as the fixed hits reach without a long pause
                last = _reach(inside, a, fps) + 1
                if b < n and np.linalg.norm(pos[b] - p) > MAX_SPEED * (b - last + 1) / fps + 0.7:
                    continue   # the track afterwards resumes where the ball could not have got to: spare ball, not a resting match ball
            elif after and not before:
                first = _reach(inside[::-1], b - 1, fps)
                if a > 0 and np.linalg.norm(pos[a - 1] - p) > MAX_SPEED * (first - a + 1) / fps + 0.7:
                    continue
            todo = [i for i in range(first, last) if not seen[i]]
            for i in todo:
                pos[i], pix[i] = p, (li, u, v)
                seen[i] = True
            filled += len(todo)
    return filled


def _reach(frames, edge, fps):
    """Frame up to which fixed hits reach from the edge of the gap without a pause longer than REST_GAP_S."""
    gap = max(1, int(REST_GAP_S * fps))
    last = edge
    for f in frames:
        if abs(f - last) > gap:
            break
        last = int(f)
    return last


def spare_ball(piece, length, width):
    """Whether a piece is a spare ball beside the pitch: at least STILL_HITS hits, all more than OFF_PITCH_M beyond
    the lines, none farther than STILL_M from their middle. A broadcast camera keeps such a ball in view for less than
    STATIC_S, so split_static does not catch it; a match ball in play does not lie still outside the lines, except in the net."""
    if len(piece) < STILL_HITS:
        return False
    pts = np.array([it[1] for it in piece], float)
    outside = (np.abs(pts[:, 0]) > length / 2 + OFF_PITCH_M) | (np.abs(pts[:, 1]) > width / 2 + OFF_PITCH_M)
    in_goal = (np.abs(pts[:, 1]) <= GOAL_HALF_M) & (np.abs(pts[:, 0]) <= length / 2 + GOAL_DEPTH_M)
    outside &= ~in_goal
    return bool(outside.all() and np.linalg.norm(pts - np.median(pts, axis=0), axis=1).max() <= STILL_M)


def tracklets(ground, fps):
    """Connects candidates over time into pieces that are a possible ball movement (at most MAX_SPEED,
    gaps up to LINK_GAP). Returns: list of pieces, each a list of (frame, position, confidence, lens, u, v)."""
    open_, done = [], []
    gap = max(1, int(LINK_GAP * fps))
    for f, g in enumerate(ground):
        still = []
        for tr in open_:
            if f - tr[-1][0] > gap:
                done.append(tr)
            else:
                still.append(tr)
        open_ = still
        taken = set()
        for c in sorted(g, key=lambda c: -c[1]):
            best, best_d = None, None
            for k, tr in enumerate(open_):
                if k in taken:
                    continue
                f0, p0 = tr[-1][0], tr[-1][1]
                guess = p0
                if len(tr) >= 2 and tr[-1][0] > tr[-2][0]:   # continue with the last velocity
                    guess = p0 + (p0 - tr[-2][1]) / (tr[-1][0] - tr[-2][0]) * (f - f0)
                d = np.linalg.norm(c[0] - guess)
                if d <= MAX_SPEED * (f - f0) / fps * 0.5 + 0.7 and (best_d is None or d < best_d):
                    best, best_d = k, d
            item = (f, c[0], c[1], c[2], c[3], c[4])
            if best is None:
                open_.append([item])
                taken.add(len(open_) - 1)
            else:
                open_[best].append(item)
                taken.add(best)
    return done + open_


def without_graphics(cands, graphics):
    """A broadcast clip: no ball on the score bug or the logo (graphics: mask of them, None for a clip without)."""
    if graphics is None:
        return cands
    return [[c for c in cs if not overlay_mask.inside(graphics, [c[1:3]])[0]] for cs in cands]


def main(video, det_path, camera_path, base_dir=None, start=None):
    cam = veo_camera.load(camera_path)
    det = json.loads(Path(det_path).read_text())
    fps = det["fps"]
    L, W = cam["pitch"]["length"], cam["pitch"]["width"]

    cache = Path(f"{det_path}.ballcands.json")   # raw hits: the search takes minutes, the selection seconds
    cands = read_cache(cache)
    if cands is None:
        print("Searching for the ball in every frame ...", flush=True)
        cands = detect(video, cam)
    broadcast = frame_camera.is_broadcast(cam)
    if not all(len(c) >= (6 if broadcast else 5) for cs in cands for c in cs):
        cands = annotate_white(video, cands, cam)
        write_cache(cache, cands)
    n = len(cands)
    cands = without_graphics(cands, overlay_mask.load(f"{det_path}.overlay.png"))   # before the colour vote
    colour = ball_look.ball_colour(cands) if broadcast else "white"
    if broadcast:
        print(f"Ball colour of this clip: {colour}")
    lenses = frame_camera.lens_names(cam)

    def ground_of(f, c):
        return veo_camera.to_ground(frame_camera.at(cam, f), lenses[int(c[0])], [[c[1], c[2]]], RADIUS)[0][0]
    cands = [[c for c in cs if c[5 if colour == "yellow" else 4] >= ball_look.MIN_WHITE] for cs in cands]   # false hits that do not look like a ball
    fixed = fixed_directions(cands, lambda f: frame_camera.at(cam, f), lenses, L, W) if broadcast else None
    cands, dropped, static = split_static(cands, fps, ground_of if broadcast else None)
    if broadcast:   # the resting-ball and fixed-spot logic below works in pixels of a still camera
        dropped = [[] for _ in dropped]
    # Candidates on the ground, on the pitch (up to 2 m beside it)
    ground = []
    for f, cs in enumerate(cands):
        g = []
        for li, u, v, conf, *_ in cs:
            p, _ = veo_camera.to_ground(frame_camera.at(cam, f), lenses[int(li)], [[u, v]], RADIUS)
            if not np.isnan(p[0, 0]) and abs(p[0, 0]) < L / 2 + 2 and abs(p[0, 1]) < W / 2 + 2:
                g.append((p[0], conf, li, u, v))
        ground.append(g)
    # Form pieces and choose the best temporal chain: each piece counts with the sum of its confidences
    # (minus a base amount, so that single uncertain hits alone are not enough); between two pieces
    # the ball must be able to cover the distance at no more than MAX_SPEED.
    pieces = sorted(tracklets(ground, fps), key=lambda tr: tr[0][0])
    if broadcast:   # still camera: split_static already removed these by their pixel
        pieces = [tr for tr in pieces if not spare_ball(tr, L, W)]
    score = [sum(it[2] for it in tr) - PIECE_COST for tr in pieces]
    best, prev = list(score), [-1] * len(pieces)
    for j, tr in enumerate(pieces):
        for i in range(j):
            a = pieces[i]
            dt = (tr[0][0] - a[-1][0]) / fps
            if dt <= 0 or np.linalg.norm(tr[0][1] - a[-1][1]) > MAX_SPEED * dt + 0.7:
                continue
            if best[i] + score[j] > best[j]:
                best[j], prev[j] = best[i] + score[j], i
    pos = np.full((n, 2), np.nan)
    pix = np.full((n, 3), np.nan)
    j = int(np.argmax(best)) if pieces else -1
    chosen = 0
    while j >= 0:
        for f, p, _, li, u, v in pieces[j]:
            pos[f], pix[f] = p, (li, u, v)
        chosen += 1
        j = prev[j]
    source = np.where(~np.isnan(pos[:, 0]), SRC_CHAIN, SRC_NONE).astype(np.uint8)
    rest = rest_fill(pos, pix, dropped, cam, fps)
    source[(source == SRC_NONE) & ~np.isnan(pos[:, 0])] = SRC_REST
    local = 0
    if video is not None:   # local follow-up search in the gaps (own measurements only)
        avoid = [(g[0], g[1], g[2]) for g in static_groups(dropped) if len(g[3]) >= REST_HITS]   # fixed spots: spare ball, marker
        added = ball_gapfill.fill(lens_cutter(video, cam), crop_detector(colour), pix, width=cam["lensSize"][0], height=cam["lensSize"][1], avoid=fixed or avoid)
        for f in np.flatnonzero(added):
            p, _ = veo_camera.to_ground(frame_camera.at(cam, f), lenses[int(pix[f, 0])], [[pix[f, 1], pix[f, 2]]], RADIUS)
            if not np.isnan(p[0, 0]) and abs(p[0, 0]) < L / 2 + 2 and abs(p[0, 1]) < W / 2 + 2:
                pos[f], source[f] = p[0], SRC_LOCAL
            elif broadcast and not np.isnan(p[0, 0]):
                source[f] = SRC_HIGH      # seen above the horizon of the pitch: no place on the grass, but its ray counts for the flight (tools/ball_motion.py)
            else:
                pix[f] = np.nan
        local = int((source == SRC_LOCAL).sum())
    seen = ~np.isnan(pos[:, 0])
    print(f"Ball found by ourselves in {seen.sum()} of {n} frames ({seen.mean():.0%}), from {chosen} pieces; "
          f"{static} fixed spots excluded, of which {rest} frames connected as a resting ball, {local} frames by local follow-up search")
    if base_dir is not None:   # for comparison only: distance to Veo's ball track
        compare_veo(pos, fps, base_dir, float(start))
    atomic_write.save_npz(f"{det_path}.ball.npz", pos=pos, pixel=pix, fps=fps, source=source)
    print(f"-> {det_path}.ball.npz")


def compare_veo(pos, fps, base_dir, start):
    base_dir = Path(base_dir)
    base = json.loads((base_dir / "meta.json").read_text())
    ball = next(i for i, e in enumerate(base["entities"]) if e["kind"] == "ball")
    period = next(p for p in base["periods"] if p["videoStartS"] <= start <= p["videoStartS"] + (p["endFrame"] - p["startFrame"]) / base["fps"])
    first = period["startFrame"] + round((start - period["videoStartS"]) * base["fps"])
    total = int(len(pos) / fps * base["fps"]) + 2
    veo = track_file.read_tracks(base_dir, base, first, total)[:, ball, :2]
    t = np.arange(len(veo)) / base["fps"]
    ok = ~np.isnan(veo[:, 0])
    ref = np.column_stack([np.interp(np.arange(len(pos)) / fps, t[ok], veo[ok, a]) for a in range(2)])
    d = np.linalg.norm(pos - ref, axis=1)
    print(f"Comparison with Veo's ball track: median distance {np.nanmedian(d):.2f} m, 90 % below {np.nanpercentile(d, 90):.2f} m, "
          f"more than 3 m in {int((d > 3).sum())} frames")


if __name__ == "__main__":
    if len(sys.argv) not in (4, 6):
        sys.exit(__doc__)
    main(*sys.argv[1:])
