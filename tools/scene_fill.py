#!/usr/bin/env python3
"""Closes gaps in the paths of a finished scene: nothing may vanish and reappear.

Our own ball and player search loses figures from time to time (occluded, at the edge of the lens, track broken up). In the viewer that would be a disappearance with
a sudden reappearance. Here every scene (viewer format, `tracks.bin` + `poses/`) is closed after the fact, in this order:

 1. Join fragments of the same person (same team): two tracks that complement each other in time (one starts where the other breaks off,
    even in the middle of its gap) and lie close together at the transition are one person. Two tracks that overlap briefly and stand at the same place while doing so
    (detected twice, detection handed over) likewise; in the overlap one track is blended into the other (no jump). The track with fewer frames is absorbed into the other and removed from the scene (all of it is gone).
 2. Tracks that survive only a small part of the scene (below MIN_SHARE) are noise: removed from the scene, not filled. With a panning camera a short
    track is often a real player at the edge of the picture: there it stays when it lasts MIN_VISIT seconds and is no second box on a teammate. A team
    never has more than MAX_OUTFIELD outfield players: of too many, those who are never in the picture together and can reach each other are one person.
 3. Gaps inside a track: smooth connection (Hermite curve with the velocities at the edges; straight if the speed is implausible).
 4. Gaps at the start or end: the motion runs out at the velocity of the first or last detected frame (decay time TAU) and ends at a standstill.
    The ball decays faster (rolling); its height is connected between the edges or held at the edge.
 5. Pose of the filled frames: natural motion along the closed path (tools/pose_fit.py, as in tools/synth_poses.py), blended at the edges into the real
    poses (BLEND frames).

Every filled stretch is listed in meta.json under `filled` (id -> [[from, to], ...] in frames, inclusive): this is an assumption, not a measurement.

Usage:
    .venv/bin/python tools/scene_fill.py SCENE_DIR [--output FOLDER]
Without --output the scene is overwritten in place; the original files are kept once as `tracks.bin.pre-fill` and `poses.pre-fill/`.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
from out_of_picture import RETURN_SPEED, empty_picture, keep_out_of_picture  # noqa: E402
from scene_util import runs  # noqa: E402

MIN_SHARE = 0.2         # share of the frames a track must survive at least (otherwise noise)
MIN_VISIT = 1.0         # s: panning camera: a track at least this long is a player who is only briefly in the picture
MAX_OUTFIELD = 10       # outfield players of a team on the pitch
SPARSE_SHARE = 0.4      # a track whose rest is detected in fewer frames than this has lost its player
JOIN_REACH = 1.5        # m: the transition between two fragments must be this close, plus JOIN_SPEED times the gap time
JOIN_SPEED = 6.0        # m/s
JOIN_GAP = 3.0          # s: the gap between two fragments may be at most this long
DUPLICATE_DIST = 2.0    # m: two tracks lie this close on average in their overlap if it is the same person (detected twice, handover from one box to the next)
DUPLICATE_SHARE = 0.4   # share of the shorter track that the overlap may be at most
MAX_SPEED = 9.0         # m/s: nobody runs faster; Hermite connections above this are made straight
TAU_PLAYER = 1.5        # s: decay time of the velocity at the edge (players)
TAU_BALL = 0.5          # s: the same for the ball
VEL_FRAMES = 5          # frames used to estimate the edge velocity
BLEND = 6               # frames over which filled poses are matched to real ones


def edge_velocity(xy, first, step, fps):
    """Velocity (m/s) at the edge of a track: from VEL_FRAMES valid frames starting at `first` in direction `step` (+1 forwards, -1 backwards)."""
    idx = [first + step * k for k in range(VEL_FRAMES) if 0 <= first + step * k < len(xy) and not np.isnan(xy[first + step * k, 0])]
    if len(idx) < 2:
        return np.zeros(xy.shape[1])
    a, b = idx[0], idx[-1]
    return (xy[b] - xy[a]) * fps / (b - a)


def fill_xy(xy, fps, tau):
    """Close the gaps of a path (T, D) (NaN frames); returns (filled, mask of the filled frames). Without a valid frame: unchanged."""
    out = xy.copy()
    good = ~np.isnan(xy[:, 0])
    if not good.any():
        return out, np.zeros(len(xy), bool)
    T = len(xy)
    first, last = int(np.flatnonzero(good)[0]), int(np.flatnonzero(good)[-1])
    for a, b in runs(~good):
        n = b - a + 1
        if a == 0:                      # start: run out backwards
            v = edge_velocity(xy, first, +1, fps)
            t = (first - np.arange(a, b + 1)) / fps
            out[a:b + 1] = xy[first] - v * tau * (1 - np.exp(-t / tau))[:, None]
        elif b == T - 1:                # end: run out forwards
            v = edge_velocity(xy, last, -1, fps)
            t = (np.arange(a, b + 1) - last) / fps
            out[a:b + 1] = xy[last] + v * tau * (1 - np.exp(-t / tau))[:, None]
        else:                           # inside: Hermite between the edges
            p0, p1 = xy[a - 1], xy[b + 1]
            span = (n + 1) / fps
            v0, v1 = edge_velocity(xy, a - 1, -1, fps), edge_velocity(xy, b + 1, +1, fps)
            direct = np.linalg.norm(p1 - p0) / span
            if direct > MAX_SPEED or np.linalg.norm(v0) > MAX_SPEED or np.linalg.norm(v1) > MAX_SPEED:
                v0 = v1 = (p1 - p0) / span          # implausible edges: straight connection
            s = (np.arange(1, n + 1) / (n + 1))[:, None]
            h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
            out[a:b + 1] = h00 * p0 + h10 * span * v0 + h01 * p1 + h11 * span * v1
    return out, ~good


def merge_fragments(pos, teams, fps, reach=JOIN_REACH):
    """Join fragments of the same person. pos: (T, P, 2) with NaN. reach: distance allowed at a transition (m). Modifies pos; returns: list (target, source) of the joins and source -> target frames."""
    present = ~np.isnan(pos[:, :, 0])
    P = pos.shape[1]
    merges = []
    while True:
        best = None
        for i in range(P):
            for j in range(P):
                if i == j or teams[i] != teams[j] or not present[:, i].any() or not present[:, j].any():
                    continue
                if present[:, i].sum() < present[:, j].sum() or (present[:, i].sum() == present[:, j].sum() and i > j):
                    continue          # i is the target (the longer track), j the fragment
                both = present[:, i] & present[:, j]
                overlap = int(both.sum())
                fj = np.flatnonzero(present[:, j])
                if overlap > 0:
                    near = float(np.mean(np.linalg.norm(pos[both, i] - pos[both, j], axis=1)))
                    if near <= DUPLICATE_DIST and overlap <= DUPLICATE_SHARE * len(fj):
                        score = near
                    else:
                        continue
                else:
                    # j starts after the end of i or in a gap of i (or before it): check the transitions to the neighbouring frames of i
                    tested, score = 0, 0.0
                    for edge, step in ((fj[0], -1), (fj[-1], +1)):
                        k = edge + step
                        while 0 <= k < len(pos) and not present[k, i]:
                            k += step
                        if not (0 <= k < len(pos)) or abs(k - edge) / fps > JOIN_GAP:
                            continue          # on this side i has no neighbour close in time
                        gap = abs(k - edge) / fps
                        dist = float(np.linalg.norm(pos[edge, j] - pos[k, i]))
                        if dist > reach + JOIN_SPEED * gap:
                            tested = -1
                            break
                        tested += 1
                        score += dist
                    if tested <= 0:
                        continue
                if best is None or score < best[0]:
                    best = (score, i, j)
        if best is None:
            break
        _, i, j = best
        both = present[:, i] & present[:, j]
        blend = np.zeros(len(pos))
        for a, b in runs(both):          # overlap: blend from i to j, fully onto j on the side where j continues
            lead_in = a == 0 or not present[a - 1, j]            # j begins in this overlap: from i (0) to j (1)
            ramp = np.linspace(0, 1, b - a + 3)[1:-1] if lead_in else np.linspace(1, 0, b - a + 3)[1:-1]
            blend[a:b + 1] = ramp
        pos[both, i] = (1 - blend[both, None]) * pos[both, i] + blend[both, None] * pos[both, j]
        take = present[:, j] & ~present[:, i]
        frag = pos[:, j].copy()
        for a, b in runs(take):            # spread the offset at the transitions to i (up to JOIN_GAP seconds away) over the piece: no jolt when the track changes
            left, right = a - 1, b + 1
            while left >= 0 and not present[left, i] and not present[left, j]:
                left -= 1                      # skip the gap between the tracks (at most JOIN_GAP seconds)
            while right < len(pos) and not present[right, i] and not present[right, j]:
                right += 1
            left = left if left >= 0 and present[left, i] and (a - left) / fps <= JOIN_GAP else None
            right = right if right < len(pos) and present[right, i] and (right - b) / fps <= JOIN_GAP else None
            if left is None and right is None:
                continue
            d_left = pos[left, i] - frag[a] if left is not None else None
            d_right = pos[right, i] - frag[b] if right is not None else None
            n = b - a + 1
            for f in range(a, b + 1):
                t = (f - a) / max(n - 1, 1)
                if d_left is not None and d_right is not None:
                    frag[f] = frag[f] + (1 - t) * d_left + t * d_right
                elif d_left is not None:
                    frag[f] = frag[f] + d_left * np.exp(-(f - a) / (1.0 * 25))
                else:
                    frag[f] = frag[f] + d_right * np.exp(-(b - f) / (1.0 * 25))
        pos[take, i] = frag[take]
        pos[:, j] = np.nan
        present[:, i] |= take
        present[:, j] = False
        merges.append((i, j, take.copy(), both.copy(), blend))
    return merges


def hands_over(kept, successor, length):
    """Whether merge_fragments takes the overlap of a kept track and its successor (length detected frames) for one person."""
    both = ~np.isnan(kept[:, 0]) & ~np.isnan(successor[:, 0])
    if not both.any():
        return True
    return both.sum() <= DUPLICATE_SHARE * length and np.linalg.norm(kept[both] - successor[both], axis=1).mean() <= DUPLICATE_DIST


def cut_lost_ends(pos, teams, fps):
    """Cut the end of a track that has lost its player to another track. pos: (T, P, 2) with NaN, modified; returns [(track, first cut frame)].

    The track is cut after a detected stretch when it is detected in fewer than SPARSE_SHARE of the frames that follow, and a teammate's track starts there
    (within JOIN_GAP seconds and in reach). merge_fragments then joins the two."""
    present = ~np.isnan(pos[:, :, 0])
    cuts = []
    for i in range(pos.shape[1]):
        starts = {j: int(np.flatnonzero(present[:, j])[0]) for j in range(pos.shape[1]) if j != i and teams[j] == teams[i] and present[:, j].any()}
        for _, end in runs(present[:, i])[:-1]:
            if present[end + 1:, i].mean() >= SPARSE_SHARE:
                continue
            if any(abs(f - end) / fps <= JOIN_GAP and np.linalg.norm(pos[f, j] - pos[end, i]) <= JOIN_REACH + JOIN_SPEED * abs(f - end) / fps
                   and hands_over(pos[:end + 1, i], pos[:end + 1, j], int(present[:, j].sum())) for j, f in starts.items()):
                pos[end + 1:, i] = np.nan
                cuts.append((i, end + 1))
                break
    return cuts


def is_visit(pos, k, teams, fps):
    """True for a short track of a real player at the edge of a panning picture: long enough, and no second box on a teammate."""
    have = ~np.isnan(pos[:, k, 0])
    if have.sum() < MIN_VISIT * fps:
        return False
    mates = [j for j in range(pos.shape[1]) if j != k and teams[j] == teams[k]]
    if not mates:
        return True
    gap = np.linalg.norm(pos[have][:, mates] - pos[have][:, k, None], axis=2)
    nearest = np.where(np.isnan(gap), np.inf, gap).min(axis=1)
    return float(np.median(nearest)) > DUPLICATE_DIST


def join_returning(pos, teams, keepers, fps):
    """Join tracks of one team until at most MAX_OUTFIELD outfield players remain: someone who left the picture and came back. pos is modified.

    Joined are two tracks that never overlap; first the pair that needs the lowest speed in between. Returns [(target, source, taken frames)]."""
    joined = []
    for team in sorted(set(teams)):
        while True:
            present = ~np.isnan(pos[:, :, 0])
            members = [k for k in range(pos.shape[1]) if teams[k] == team and not keepers[k] and present[:, k].any()]
            if team == "referee" or len(members) <= MAX_OUTFIELD:
                break
            best = None
            for i in members:
                for j in members:
                    end, start = int(np.flatnonzero(present[:, i])[-1]), int(np.flatnonzero(present[:, j])[0])
                    if i == j or end >= start:
                        continue
                    speed = float(np.linalg.norm(pos[start, j] - pos[end, i])) * fps / (start - end)
                    if speed <= RETURN_SPEED and (best is None or speed < best[0]):
                        best = (speed, i, j)
            if best is None:
                break
            _, i, j = best
            if present[:, i].sum() < present[:, j].sum():
                i, j = j, i
            take = present[:, j].copy()
            pos[take, i] = pos[take, j]
            pos[:, j] = np.nan
            joined.append((i, j, take))
    return joined


def fill_scene(scene, out=None, backup=True, panning=False, picture=None):
    """Close a scene. picture: see keep_out_of_picture (panning camera only). panning: the camera shows only part of the pitch (rules for players who are briefly in the picture). scene: scene folder (viewer format); out: target folder (default: in place, with backup unless backup=False). Returns: report (dict)."""
    scene = Path(scene)
    out = Path(out) if out else scene
    meta = json.loads((scene / "meta.json").read_text())
    fps, frames, entities = meta["fps"], meta["frames"], meta["entities"]
    scale, miss = meta["tracks"]["scale"], meta["tracks"]["missing"]
    raw = np.fromfile(scene / meta["tracks"]["file"], "<i2").reshape(frames, len(entities), 3).copy()
    present = raw[:, :, 0] != miss
    xyz = np.where(present[..., None], raw.astype(float) * scale, np.nan)
    players = [i for i, e in enumerate(entities) if e["kind"] == "player"]
    ball = next((i for i, e in enumerate(entities) if e["kind"] == "ball"), None)
    report = {"merged": [], "dropped": [], "cut": [], "outside": [], "filled": {}}

    poses = meta.get("poses")
    pose_raw = None
    if poses:
        block = poses["chunkFrames"]
        slots = players
        parts = [np.fromfile(scene / poses["path"].format(chunk=f"{k:03d}"), "<i2").reshape(block, len(slots), len(poses["skeleton"]["joints"]), 3) for k in range(poses["chunks"])]
        pose_raw = np.concatenate(parts)[:frames].copy()
        pose_ok = (pose_raw != poses["missing"]).all(axis=(2, 3))            # (T, P): real pose present
    else:
        pose_ok = None

    assumed = {i: np.zeros(frames, bool) for i in range(len(entities))}      # frames an earlier run has filled: still assumptions
    for i, e in enumerate(entities):
        for a, b in meta.get("filled", {}).get(e["id"], []):
            assumed[i][a:b + 1] = True

    # 1. Join fragments
    pxy = xyz[:, players, :2].copy()
    teams = [entities[i]["team"] for i in players]
    merges = []
    if panning:
        for k, frame in cut_lost_ends(pxy, teams, fps):
            report["cut"].append((entities[players[k]]["id"], frame))
            if pose_raw is not None:
                pose_raw[frame:, k] = poses["missing"]
                pose_ok[frame:, k] = False
    merges += merge_fragments(pxy, teams, fps, DUPLICATE_DIST if panning else JOIN_REACH)     # duels end tracks early in the zoomed picture, the hand-over is less exact
    if panning:
        for k in range(len(players)):         # second boxes go before the players are counted
            have = ~np.isnan(pxy[:, k, 0])
            if have.any() and have.mean() < MIN_SHARE and not is_visit(pxy, k, teams, fps):
                report["dropped"].append((entities[players[k]]["id"], int(have.sum())))
                pxy[:, k] = np.nan
        nothing = np.zeros(frames, bool)
        keepers = [entities[i].get("role") == "goalkeeper" for i in players]
        merges += [(i, j, take, nothing, np.zeros(frames)) for i, j, take in join_returning(pxy, teams, keepers, fps)]
    for i, j, take, both, blend in merges:
        report["merged"].append((entities[players[i]]["id"], entities[players[j]]["id"], int(take.sum())))
        assumed[players[i]] |= assumed[players[j]] & take
        if pose_raw is not None:
            ok = both & pose_ok[:, i] & pose_ok[:, j]
            if ok.any():
                import pose_limits
                sc = poses["scale"]
                ji, jj = pose_raw[ok, i].astype(float) * sc, pose_raw[ok, j].astype(float) * sc
                w3 = blend[ok, None, None]
                di, dj = pose_limits.directions_of(ji), pose_limits.directions_of(jj)
                mix = pose_limits.unit(np.nan_to_num((1 - w3) * di + w3 * dj))
                mix[:, 0] = 0
                lengths_i = {name: float(np.nanmedian(np.linalg.norm(ji[:, pose_limits.I[name]] - ji[:, pose_limits.I[pose_limits.PARENT[name]]], axis=1))) for name in pose_limits.ORDER}
                pose_raw[ok, i] = np.clip(np.round(pose_limits.build(pose_limits.limit_directions(mix), lengths_i) / sc), -32767, 32767).astype(np.int16)
            import pose_limits
            sc = poses["scale"]
            own_ok = pose_ok[:, i] & ~take
            if own_ok.any() and take.any():       # rebuild the absorbed poses with this figure's bone lengths (the other track may have a slightly different size)
                ji = pose_raw[own_ok, i].astype(float) * sc
                lengths_i = {name: float(np.nanmedian(np.linalg.norm(ji[:, pose_limits.I[name]] - ji[:, pose_limits.I[pose_limits.PARENT[name]]], axis=1))) for name in pose_limits.ORDER}
                moved = pose_raw[take, j].astype(float) * sc
                moved_ok = pose_ok[take, j]
                rebuilt = pose_limits.build(pose_limits.directions_of(np.where(moved_ok[:, None, None], moved, np.nan)), lengths_i)
                pose_raw[take, i] = np.where(moved_ok[:, None, None], np.clip(np.round(np.nan_to_num(rebuilt) / sc), -32767, 32767), poses["missing"]).astype(np.int16)
            else:
                pose_raw[take, i] = pose_raw[take, j]
            pose_ok[take, i] = pose_ok[take, j]
            pose_raw[:, j] = poses["missing"]
            pose_ok[:, j] = False
    # 2. Remove noise
    for k, i in enumerate(players):
        have = ~np.isnan(pxy[:, k, 0])
        if have.any() and have.mean() < MIN_SHARE and not panning:
            report["dropped"].append((entities[i]["id"], int(have.sum())))
            pxy[:, k] = np.nan
            have[:] = False
        if not have.any() and pose_raw is not None:
            pose_raw[:, k] = poses["missing"]
            pose_ok[:, k] = False
    xyz[:, players, :2] = pxy
    for k, i in enumerate(players):
        xyz[np.isnan(pxy[:, k, 0]), i] = np.nan

    # 3./4. Gaps in the paths
    filled = {}
    for i in players:
        xy, mask = fill_xy(xyz[:, i, :2], fps, TAU_PLAYER)
        if mask.any() and (~mask).any():
            if picture is not None:
                report["outside"] += [(entities[i]["id"], a, b) for a, b in keep_out_of_picture(xy, mask, picture, fps)]
            xyz[:, i, :2] = xy
            xyz[mask, i, 2] = 0.0
            filled[i] = mask
    if ball is not None and (~np.isnan(xyz[:, ball, 0])).any():
        gaps = np.isnan(xyz[:, ball, 0])
        if gaps.any():
            z = xyz[:, ball, 2].copy()
            xy, mask = fill_xy(xyz[:, ball, :2], fps, TAU_BALL)
            zz, _ = fill_xy(np.where(np.isnan(z), np.nan, z)[:, None], fps, 1e-3)       # height: connected between the edges, held at the edge
            xyz[:, ball, :2] = xy
            xyz[mask, ball, 2] = np.maximum(zz[mask, 0], 0.0)
            filled[ball] = mask

    # 5. Poses for frames that have no real pose (gap in the path or in the poses)
    if pose_raw is not None:
        import foot_planting
        import pose_fit
        import pose_limits
        from synth_poses import NAMES
        scale_p = poses["scale"]
        ball_xy = xyz[:, ball, :2] if ball is not None else np.full((frames, 2), np.nan)
        for k, i in enumerate(players):
            have_track = ~np.isnan(xyz[:, i, 0])
            need = have_track & ~pose_ok[:, k]
            if not need.any():
                continue
            real = pose_ok[:, k] & have_track
            head = pose_raw[real, k, NAMES.index("head"), 2].astype(float) * scale_p if real.any() else np.array([1.45])
            height = float(np.clip(np.median(head) + 0.12, 1.4, 1.9))
            lengths = pose_limits.bone_lengths(height)
            body = dict(lengths)
            if real.sum() >= 5:                 # bone lengths of this figure from its real poses (median)
                rj = pose_raw[real, k].astype(float) * scale_p
                for name in pose_limits.ORDER:
                    body[name] = float(np.median(np.linalg.norm(rj[:, pose_limits.I[name]] - rj[:, pose_limits.I[pose_limits.PARENT[name]]], axis=1)))
            pos = xyz[:, i, :2]
            d, _ = pose_fit.natural_motion(pos, ball_xy, fps, lengths, start_phase=k * 1.7)
            d = pose_limits.limit_directions(pose_limits.limit_turn(d, fps))
            d, pos2 = pose_limits.balance_depth(d, lengths, pos.copy(), None, fps)
            d = pose_limits.limit_directions(d)
            joints, *_ = foot_planting.plant_feet(pose_limits.build(d, lengths), pos, fps, lengths)
            joints = pose_limits.build(pose_limits.limit_directions(pose_limits.directions_of(joints)), lengths)
            weight = np.zeros(frames)           # 1 = synthetic pose, 0 = real; blended into the real frames at the edges
            weight[need] = 1.0
            for a, b in runs(need):
                for s_ in range(1, BLEND + 1):
                    w = 1 - s_ / (BLEND + 1)
                    if a - s_ >= 0 and real[a - s_]:
                        weight[a - s_] = max(weight[a - s_], w)
                    if b + s_ < frames and real[b + s_]:
                        weight[b + s_] = max(weight[b + s_], w)
            use = weight > 0
            # blend in bone directions (not in joint positions: that would shorten bones) and rebuild with the bone lengths of the real poses
            real_joints = pose_raw[use, k].astype(float) * scale_p
            d_real = pose_limits.directions_of(np.where(pose_ok[use, k, None, None], real_joints, joints[use]))
            d_synth = pose_limits.directions_of(joints[use])
            mix = pose_limits.unit(np.nan_to_num((1 - weight[use, None, None]) * d_real + weight[use, None, None] * d_synth))
            mix[:, 0] = 0
            built = pose_limits.build(pose_limits.limit_directions(mix), body)
            pose_raw[use, k] = np.clip(np.round(built / scale_p), -32767, 32767).astype(np.int16)
            pose_ok[need, k] = True

    # write
    out.mkdir(parents=True, exist_ok=True)
    if out == scene and backup:
        backup_file = scene / (meta["tracks"]["file"] + ".pre-fill")
        if not backup_file.exists():
            shutil.copy(scene / meta["tracks"]["file"], backup_file)
            if poses and (scene / "poses").exists():
                shutil.copytree(scene / "poses", scene / "poses.pre-fill")
    elif out != scene:
        for item in scene.iterdir():
            if item.name not in ("meta.json", meta["tracks"]["file"], "poses") and not (out / item.name).exists():
                (shutil.copytree if item.is_dir() else shutil.copy)(item, out / item.name)
    values = np.where(np.isnan(xyz), miss, np.clip(np.round(np.nan_to_num(xyz) / scale), -32767, 32767)).astype("<i2")
    atomic_write.atomic_write(out / meta["tracks"]["file"], values.tofile)
    if pose_raw is not None:
        (out / "poses").mkdir(exist_ok=True)
        block = poses["chunkFrames"]
        padded = np.full((poses["chunks"] * block,) + pose_raw.shape[1:], poses["missing"], np.int16)
        padded[:frames] = pose_raw
        for k in range(poses["chunks"]):
            atomic_write.atomic_write(out / poses["path"].format(chunk=f"{k:03d}"), padded[k * block:(k + 1) * block].astype("<i2").tofile)
    placed = ~np.isnan(xyz[:, :, 0])
    for i, mask in assumed.items():
        mask |= filled.get(i, False)
    meta["filled"] = {entities[i]["id"]: [[a, b] for a, b in runs(mask & placed[:, i])] for i, mask in assumed.items() if (mask & placed[:, i]).any()}
    meta["filledNote"] = "Filled stretches are assumptions (interpolation of the path, natural motion), not a measurement (tools/scene_fill.py)."
    atomic_write.write_json(out / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)
    report["filled"] = {entities[i]["id"]: [[a, b] for a, b in runs(mask)] for i, mask in filled.items()}
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--output")
    ap.add_argument("--panning", action="store_true", help="the camera shows only part of the pitch")
    a = ap.parse_args()
    report = fill_scene(a.scene, a.output, panning=a.panning)
    for target, source, n in report["merged"]:
        print(f"joined: {target} <- {source} ({n} frames)")
    for who, frame in report["cut"]:
        print(f"cut (player continues in another track) from frame {frame}: {who}")
    for who, n in report["dropped"]:
        print(f"removed (too short, {n} frames): {who}")
    for who, spans in report["filled"].items():
        print(f"filled: {who}: {', '.join(f'{x}-{y}' for x, y in spans)}")


if __name__ == "__main__":
    main()
