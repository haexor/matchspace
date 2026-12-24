"""Scene analysis without Veo: own tracks with team, shirt number or name, own ball.

Called by tools/veo_scene.py when "-" is passed instead of Veo data. The basis is the own player
tracking (tools/track_players.py), the self-read shirt numbers (tools/jersey_reader.py,
tools/jersey_identity.py), the linking of track pieces of the same person (tools/identity_link.py, with the
appearance from tools/appearance.py) and the own ball track (tools/veo_ball.py).
"""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import identity_link  # noqa: E402
import jersey_identity  # noqa: E402
import scene_util  # noqa: E402
import track_players  # noqa: E402

BALL_GAP = 2.0        # s: gaps of the own ball track up to this long are bridged in a straight line
BALL_REACH = 0.9      # m: this close to a toe the ball counts as at the foot
MAX_LATERAL = 0.12    # m: the ball is pulled at most this far sideways to the viewing direction towards a foot (its pixel is right there)
MAX_RADIAL = 0.6      # m: and along the viewing direction (the depth is imprecise there)
BALL_AT_FOOT = 0.13   # m: distance from ball centre to toe at a ball contact
TEAM_OF_COLOUR = {0: "own", 1: "opponent", 2: "referee"}   # shirt colours of the home match (tools/veo_colors.py): red = us
KEEPER_INSIDE = 1.5   # m: how far inside the lines such a track must lie on average (coaches, staff stand at the line)
KEEPER_MIN = 5.0      # s: how long a track of unknown colour must be on the pitch to count as goalkeeper
GOAL_DEPTH = 2.0        # m: a goalkeeper in his net is still on the pitch
TEAM_SHARE = 0.25     # share of a track's boxes in one team's colour from which it is that team's player, not a goalkeeper (clustered kits)
MIN_APPEARANCE = 0.5  # s: shorter appearances of a figure are dropped
OWN_SAME = 0.6        # m: two own tracks of the same team closer than this are the same person
OWN_GAP = 1.0         # s: gaps of an own track up to this long are bridged
OWN_ID = 1000         # tracks without a shirt number: numbers from here on (internal only, not on the shirt)


def own_ball(out: np.ndarray, max_gap: float) -> np.ndarray:
    """Ball track from the video at the output rate (NaN = not found). Gaps up to max_gap frames are
    bridged in a straight line (the ball rolls straight between two touches; attach_ball later pulls it
    to the foot), longer gaps and the start and end hold the nearest known position."""
    n_out = len(out)
    seen = np.flatnonzero(~np.isnan(out[:, 0]))
    if not len(seen):
        return out
    idx = np.arange(n_out)
    filled = np.column_stack([np.interp(idx, seen, out[seen, a]) for a in range(2)])
    for a, b in scene_util.segments(np.isnan(out[:, 0]), 1):
        inner = a > 0 and b < n_out
        if inner and b - a <= max_gap:
            continue
        # long gap: hold the last position in the first half, the next one in the second
        before = out[a - 1] if a > 0 else out[b] if b < n_out else filled[a]
        after = out[b] if b < n_out else before
        mid = (a + b) // 2
        filled[a:mid], filled[mid:b] = before, after
    return filled


def attach_ball(ball_xy: np.ndarray, feet: np.ndarray, fps: float, active: np.ndarray | None = None, eye: np.ndarray | None = None) -> np.ndarray:
    """Pulls the ball to the foot when it is within reach: the ball track is accurate to about half a metre along the viewing direction,
    so a dribbled ball often lay next to the player. feet: (T, F, 2) toes of all players (NaN = none).
    active: frames in which it is pulled (around detected contacts, tools/ball_events.py); None = everywhere.
    eye: camera (x, y). With it the pulling is limited: across the viewing direction the ball is accurate to a few centimetres (its pixel), only in depth
    imprecise; hence at most MAX_LATERAL sideways and MAX_RADIAL along the viewing direction. Without this limit the ball was pulled to the wrong foot in a scrum (a metre off)."""
    T = len(ball_xy)
    shift = np.zeros((T, 2))
    for t in range(T):
        if np.isnan(ball_xy[t, 0]) or (active is not None and not active[t]):
            continue
        d = np.linalg.norm(feet[t] - ball_xy[t], axis=1)
        if np.isnan(d).all():
            continue
        k = int(np.nanargmin(d))
        if d[k] >= BALL_REACH:
            continue
        toward = (ball_xy[t] - feet[t, k]) / max(d[k], 1e-6)
        target = feet[t, k] + toward * BALL_AT_FOOT
        w = np.clip((BALL_REACH - d[k]) / (BALL_REACH - BALL_AT_FOOT), 0, 1)
        shift[t] = (target - ball_xy[t]) * (w * w * (3 - 2 * w))
        if eye is not None:
            radial = ball_xy[t] - eye
            radial = radial / max(float(np.linalg.norm(radial)), 1e-6)
            along = float(shift[t] @ radial)
            side = shift[t] - along * radial
            n_side = float(np.linalg.norm(side))
            if n_side > MAX_LATERAL:
                side = side * (MAX_LATERAL / n_side)
            shift[t] = float(np.clip(along, -MAX_RADIAL, MAX_RADIAL)) * radial + side
    kernel = np.hanning(7)[1:-1]
    kernel /= kernel.sum()
    shift = np.column_stack([scene_util.convolve_same(shift[:, a], kernel) for a in range(2)])   # do not jump from frame to frame
    return ball_xy + shift


def majority_colour(frames: dict) -> int:
    """The colour class most of a track's boxes have, unknown (-1) included (rows of tools/track_players.detections). A track of mostly
    unknown colour whose boxes still show one known class at least TEAM_SHARE of the time wears that kit (striped shirts fall partly into
    a mixed cluster); a goalkeeper's boxes almost never show a team's shirt (measured on the three broadcast clips: at most 1 %)."""
    classes = Counter(int(r[2]) for r in frames.values() if r is not None)
    if not classes:
        return -1
    top = classes.most_common(1)[0][0]
    known = [(n, c) for c, n in classes.items() if c >= 0]
    if top < 0 and known and max(known)[0] >= TEAM_SHARE * sum(classes.values()):
        return max(known)[1]
    return top


def join_keeper(tracks: list[dict], fps: float, pitch=None) -> list[dict]:
    """Continues a goalkeeper's track across a gap (a dive ends it, tools/track_players.stitch joins no tracks of unknown colour).
    Only a track that is long enough for a goalkeeper on its own takes in others of unknown colour, and only those that begin after it
    ends (or end before it begins) within reach; the nearest in time first. With pitch (length, width), tracks that mostly stand beside the pitch (or far behind a goal line) are
    neither goalkeeper nor part of one. Returns the remaining tracks."""
    tracks = list(tracks)

    def on_pitch(t):
        if pitch is None:
            return True
        x, y = np.median([r[:2] for r in t["frames"].values()], axis=0)
        return abs(x) <= pitch[0] / 2 + GOAL_DEPTH and abs(y) <= pitch[1] / 2

    def gap(a, b):
        """Frames from the end of a to the start of b when the same person can have done it, else None."""
        fa, fb = max(a["frames"]), min(b["frames"])
        if not 0 < fb - fa <= track_players.STITCH_GAP * fps:
            return None
        dist = math.dist(a["frames"][fa][:2], b["frames"][fb][:2])
        return fb - fa if dist <= track_players.STITCH_SPEED * (fb - fa) / fps + 1.0 else None
    for keeper in [t for t in tracks if t["colour"] < 0 and on_pitch(t) and (max(t["frames"]) - min(t["frames"])) / fps >= KEEPER_MIN]:
        while any(t is keeper for t in tracks):
            near = [(g, k) for k, t in enumerate(tracks) if t is not keeper and t["colour"] < 0 and on_pitch(t)
                    for g in (gap(keeper, t), gap(t, keeper)) if g is not None]
            if not near:
                break
            keeper["frames"] = dict(sorted({**keeper["frames"], **tracks.pop(min(near)[1])["frames"]}.items()))
    return tracks


def own_identities(det, cam, n, video):
    """Own tracking instead of Veo (tools/track_players.py): tracks on the pitch with team and name.

    People who mostly stand outside the lines (substitutes, coaches, spectators) do not count, nor do
    tracks in bibs whose hue differs clearly from the shirt of their colour class (tools/track_players.split_bibs; not with clustered
    colours, det["colourClusters"], where a bib is a cluster of its own and a track's colour is that of most of its boxes).
    A track of unknown colour that stays on the pitch for a long time counts as goalkeeper; he belongs to the team
    whose outfield players stand on average closer to his goal. Returns: {(team, number): (colour, keeper,
    {frame: row})}."""
    L, W = cam["pitch"]["length"], cam["pitch"]["width"]
    fps = det["fps"]
    kept, centre = [], {}
    result = track_players.track(det, cam)
    if "colourClusters" in det:
        # clustered shirt colours (feature 032): a bib is a cluster of its own, and the hue check would take the shading of a kit for one;
        # a track of mostly unknown colour is a goalkeeper candidate even when a few of its boxes look like a team
        for tr in result:
            tr["colour"] = majority_colour(tr["frames"])
        result = join_keeper(result, fps, (L, W))
        team = [True] * len(result)
    else:
        team = track_players.split_bibs(result, track_players.track_hues(video, result, cam=cam), fps)   # bibs of the substitutes do not count
    for tr in (t for t, ok in zip(result, team) if ok):
        fs = sorted(tr["frames"])
        pts = np.array([tr["frames"][f][:2] for f in fs])
        mid = np.median(pts, axis=0)
        inside = KEEPER_INSIDE if tr["colour"] < 0 else 0.0   # without a shirt colour: not the people at the touchline
        if abs(mid[0]) > L / 2 - inside or abs(mid[1]) > W / 2 - inside:
            continue
        if tr["colour"] < 0 and (fs[-1] - fs[0]) / fps < KEEPER_MIN:
            continue
        kept.append((fs[0], tr, mid))
        if tr["colour"] in (0, 1):
            centre.setdefault(tr["colour"], []).append(pts[:, 0])
    mean_x = {c: float(np.mean(np.concatenate(v))) for c, v in centre.items()}
    out, count = {}, Counter()
    for _, tr, mid in sorted(kept, key=lambda k: k[0]):
        colour, keeper = tr["colour"], tr["colour"] < 0
        if keeper:   # goalkeeper: the team that stands on average closer to his goal
            goal = math.copysign(L / 2, mid[0])
            colour = min(mean_x, key=lambda c: abs(mean_x[c] - goal)) if mean_x else 0
        team = TEAM_OF_COLOUR.get(colour, "opponent")
        count[team] += 1
        out[(team, OWN_ID + count[team])] = (colour, keeper, tr["frames"])
    return out


def drop_same_place(obs: dict, where: list[dict]) -> int:
    """Two tracks of the same team at the same place are one person: in that frame the merely
    bridged track yields, if both are measured the shorter one. Changes obs and where; returns the number of removed
    player frames."""
    removed = 0
    length = {key: int((~np.isnan(rows[:, 0])).sum()) for key, rows in obs.items()}
    for fi in range(len(where)):
        keys = list(where[fi])
        for a in range(len(keys)):
            for b in range(a + 1, len(keys)):
                ka, kb = keys[a], keys[b]
                if ka[0] != kb[0] or ka not in where[fi] or kb not in where[fi]:
                    continue
                if np.linalg.norm(where[fi][ka] - where[fi][kb]) >= OWN_SAME:
                    continue
                measured_a, measured_b = not np.isnan(obs[ka][fi, 0]), not np.isnan(obs[kb][fi, 0])
                loser = kb if (measured_a, length[ka]) >= (measured_b, length[kb]) else ka
                del where[fi][loser]
                obs[loser][fi] = np.nan
                removed += 1
    return removed


def _piece_looks(video, det_path, tracks: dict, cam, groups: dict | None = None) -> dict[str, identity_link.Look]:
    """Appearance per track from the cache (tools/appearance.py); empty without an image model. With groups (name ->
    frame -> row, e.g. the chains of the first pass) the match feature is learned first (learn_fingerprint)."""
    import appearance   # only here: loads Torch
    scene = appearance.read_scene(video, det_path)
    if scene is None:
        return {}
    where = scene.index()
    if groups:
        scene = appearance.learn_fingerprint(scene, where, groups)
    return {name: identity_link.Look(*appearance.piece_features(scene, where, frames, cam)) for name, frames in tracks.items()}


def _key(r) -> tuple[int, int]:
    return int(r[3]), int(r[8])


def write_identity(path: str | Path, players: dict, events: list[dict], numbers: dict, fps: float) -> None:
    """Assignment of the analysis (specs/003-own-reference/data-model.md): per player their detections as
    [frame, lens, box], plus splits and links and the best numbers. No positions, no frames.
    players: name -> (team, keeper, number or None, {frame: row}); events: with "detections" as anchor."""
    owner, out = {}, {}
    for name, (team, keeper, number, frames) in players.items():
        dets = [[int(f), *_key(frames[f])] for f in sorted(frames)]
        for d in dets:
            owner[tuple(d)] = name
        out[name] = {"team": team, "keeper": bool(keeper), "number": number, "detections": dets}
    marked = [{**e, "players": [owner.get(tuple(d)) for d in e["detections"]]} for e in events]
    stamp = hashlib.sha1(json.dumps({n: v["detections"] for n, v in sorted(out.items())}).encode()).hexdigest()[:16]
    data = {"fps": fps, "players": out, "events": marked, "numbers": numbers, "stamp": stamp}
    tmp = Path(f"{path}.tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    tmp.replace(path)


def _first_last(frames: dict) -> tuple[list[int], list[int]]:
    a, b = min(frames), max(frames)
    return [int(a), *_key(frames[a])], [int(b), *_key(frames[b])]


def split_and_link(identities: dict, video: str, det_path: str, cam, fps: float, scene=None,
                   squad: dict[str, frozenset[int]] | None = None, report: list[str] | None = None,
                   events: list[dict] | None = None) -> dict:
    """One identity per player (tools/identity_link.py): split tracks at track switches (foreign shirt,
    different confident numbers at a contact), then link pieces of the same person. scene: read
    backs (jersey_reader.read_scene) or None; report: collects lines for checking (tools/identity_link.py);
    events: collects splits and links with their anchor detections (for {det}.identity.json).
    Returns in the form of own_identities, renumbered."""
    import jersey_reader   # only here: loads Torch
    pieces = [identity_link.Piece(f"{key[0]}-{key[1]}", key[0], keeper, frames)
              for key, (_, keeper, frames) in identities.items()]
    colour_of = {f"{key[0]}-{key[1]}": colour for key, (colour, _, _) in identities.items()}
    team_colour = {team: c for c, team in TEAM_OF_COLOUR.items()}
    pieces = identity_link.split_by_colour(pieces, team_colour, fps)
    by_colour = len(pieces) - len(identities)
    after_colour = {p.id for p in pieces}
    found = identity_link.contacts(pieces, fps)

    def readings(ps):
        return jersey_reader.readings_for_tracks(scene, {p.id: p.frames for p in ps}) if scene is not None else []
    count = len(pieces)
    pieces = identity_link.split_by_numbers(pieces, found, readings(pieces), fps, squad)
    by_number = len(pieces) - count
    votes = jersey_identity.vote(readings(pieces), {p.id: p.team for p in pieces}, fps, squad)
    tracks = {p.id: p.frames for p in pieces}
    looks = _piece_looks(video, det_path, tracks, cam)
    log: list[identity_link.Link] = []
    numbers = {n: v.number for n, v in votes.items()}
    chains = identity_link.link(pieces, looks, numbers, fps)
    if looks:   # second pass: learn the match feature from the chains of the first, then link once more
        groups = {c[0]: {f: r for name in c for f, r in tracks[name].items()} for c in chains}
        looks = _piece_looks(video, det_path, tracks, cam, groups)
        chains = identity_link.link(pieces, looks, numbers, fps, log)
    else:
        chains = identity_link.link(pieces, looks, numbers, fps, log)
    by_id = {p.id: p for p in pieces}
    if events is not None:
        groups: dict[tuple[str, str], list] = {}
        for piece in pieces:   # parts of the same track: split at a foreign shirt (first stage) or at numbers
            if piece.id in after_colour:
                groups.setdefault(("colour", piece.id.split("/")[0]), []).append(piece)
            else:
                groups.setdefault(("number", piece.id.rsplit("/", 1)[0]), []).append(piece)
        for (reason, _), parts in groups.items():
            parts.sort(key=lambda q: q.start)
            for a, b in zip(parts, parts[1:]):
                events.append({"kind": "split", "frame": int(b.start), "reason": reason,
                               "detections": [_first_last(a.frames)[1], _first_last(b.frames)[0]]})
        for k in log:
            events.append({"kind": "link", "frame": int(by_id[k.start].start), "reason": "path",
                           "detections": [_first_last(by_id[k.end].frames)[1], _first_last(by_id[k.start].frames)[0]]})
    if report is not None:
        report.extend(f"contact   {c.a:18s} with {c.b:18s} frame {c.frame:4d}, {c.distance:.2f} m" for c in found)
        report.extend(f"piece     {p.id:18s} {p.team:8s} frame {p.start:4d}-{p.end:4d}, number {numbers.get(p.id)}"
                      for p in sorted(pieces, key=lambda p: p.id) if "/" in p.id)
        report.extend(f"linked    {k.end:18s} -> {k.start:18s} cost {k.cost:5.2f}, runner-up {k.margin:4.1f} times as expensive"
                      for k in log)
        for end, best in identity_link.open_ends(chains, pieces, looks, numbers, fps):
            if best[0][0] <= identity_link.MAX_COST * identity_link.MIN_MARGIN:
                rival = f", runner-up {best[1][1]} {best[1][0]:.2f}" if len(best) > 1 else ""
                report.append(f"left separate {end:18s}: best start {best[0][1]} cost {best[0][0]:.2f}{rival}")
    out, count_of = {}, Counter()
    for chain in sorted(chains, key=lambda c: by_id[c[0]].start):
        first = by_id[chain[0]]
        frames = {}
        for name in chain:   # with a short handover the later piece counts in the shared frame
            frames.update(tracks[name])
        colour = colour_of[chain[0].split("/")[0]] if first.keeper else team_colour[first.team]
        count_of[first.team] += 1
        out[(first.team, OWN_ID + count_of[first.team])] = (colour, first.keeper, frames)
    print(f"Track switches split: {by_colour} at foreign shirts, {by_number} at different numbers "
          f"({len(found)} contacts); pieces linked: {len(log)}; {len(identities)} tracks -> {len(out)} players"
          f"{'' if looks else ' (without appearance)'}", flush=True)
    return out


def with_numbers(identities: dict, det: dict, video: str, det_path: str,
                 squad: dict[str, frozenset[int]] | None = None, model_path: str | Path | None = None,
                 cam=None) -> dict:
    """Shirt numbers from the video and one identity per player.

    1. Split tracks at track switches and link pieces of the same person (split_and_link); confident numbers
       per piece help with this.
    2. Per player, vote over the readings of all their pieces; players with a supported number are called
       (team, number), players with the same number become one.
    Without a number reader (models/jersey-digits.pt) splitting and linking uses only shirt colour, path and appearance."""
    import jersey_reader   # only here: loads Torch
    fps = det["fps"]
    model_path = Path(model_path or jersey_reader.MODEL)
    scene = None
    if model_path.exists():
        scene = jersey_reader.read_scene(video, det_path, model_path)
    else:
        print(f"Note: no number reader ({model_path.name}), all players without a shirt number. "
              "Train with tools/jersey_reader.py train", flush=True)

    events: list[dict] = []
    identities = split_and_link(identities, video, det_path, cam, fps, scene, squad, events=events)
    if scene is None:
        _record(det_path, identities, events, {}, fps)
        return identities
    keys = {f"{key[0]}-{key[1]}": key for key in identities}
    tracks = {name: identities[key][2] for name, key in keys.items()}
    teams = {name: key[0] for name, key in keys.items()}
    votes = jersey_identity.vote(jersey_reader.readings_for_tracks(scene, tracks), teams, fps, squad)
    positions = {name: {f: r[:2] for f, r in fr.items()} for name, fr in tracks.items()}
    numbers = jersey_identity.assign(votes, {name: set(fr) for name, fr in tracks.items()}, fps)
    players = jersey_identity.merge_by_number(numbers, votes, positions, teams, fps)
    out = {}
    for p in players:
        if p.number is None:
            out[keys[p.id]] = identities[keys[p.id]]
            continue
        frames, keeper = {}, False
        for name in p.tracks:
            _, is_keeper, fr = identities[keys[name]]
            frames.update(fr)
            keeper |= is_keeper
        out[(p.team, p.number)] = (identities[keys[p.id]][0], keeper, frames)
        ordered = sorted(p.tracks, key=lambda t: min(tracks[t]))
        for a, b in zip(ordered, ordered[1:]):   # pieces with the same number become one player
            events.append({"kind": "link", "frame": int(min(tracks[b])), "reason": "number",
                           "detections": [_first_last(tracks[a])[1], _first_last(tracks[b])[0]]})
    ranked = {}
    for p in players:
        v = votes.get(p.id)
        if v is not None and v.ranked:
            name = f"{p.team}-{p.number}" if p.number is not None else p.id
            ranked[name] = [[n, round(c, 4)] for n, c in v.ranked[:3]]
    _record(det_path, out, events, ranked, fps)
    numbered = Counter(p.team for p in players if p.number is not None)
    print(f"Shirt numbers from the video: {len(scene.frame)} backs read; players with a number {dict(numbered)}, "
          f"from {sum(len(p.tracks) for p in players if p.number is not None)} tracks; "
          f"without a number {sum(1 for p in players if p.number is None)} tracks", flush=True)
    return out


def _record(det_path, identities: dict, events: list[dict], ranked: dict, fps: float) -> None:
    players = {f"{key[0]}-{key[1]}": (key[0], keeper, key[1] if key[1] < OWN_ID else None, frames)
               for key, (_, keeper, frames) in identities.items()}
    write_identity(f"{det_path}.identity.json", players, events, ranked, fps)


def player_entity(key: tuple[str, int], keeper: bool, name_index: int) -> dict:
    """Player for the viewer (specs/001-shirt-numbers/contracts/viewer-entities.md): with a number only number,
    without a number the track name as label (T…, goalkeeper GK). Numbers 1–99 and internal names from OWN_ID do not
    overlap."""
    team, number = key
    entity = {"id": f"{team}-{number}", "kind": "player", "team": team}
    if number < OWN_ID:
        entity["number"] = number
    else:
        entity["label"] = "GK" if keeper else f"T{name_index}"
    if keeper:
        entity["role"] = "goalkeeper"
    return entity
