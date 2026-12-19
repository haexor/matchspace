"""Boxes to players: chain them, assign shirt numbers or own tracks, remove outliers, smooth (stages 1 and 2
of tools/veo_scene.py).

The result is, per player, an array (frames × 9) with lens, box, foot point on the ground, body height and box index, plus the
smoothed series from which the later stages derive pose and position.
"""
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(Path(__file__).parent))
import frame_camera  # noqa: E402
import veo_camera  # noqa: E402
from own_scene import OWN_GAP, drop_same_place, own_identities, with_numbers  # noqa: E402
from scene_util import running_median  # noqa: E402

GATE = 1.5            # metres: single assignment of Veo position to foot point
WIDE_GATE = 4.0       # metres: how far a chained box may lie from the Veo position
LINK = 0.35           # chaining: largest distance to the predecessor, in box heights
MAX_MISS = 10         # frames a chain survives without a detection
VOTE_WINDOW = 45      # frames forwards and backwards whose single assignments vote on the number
MIN_VOTES = 3
MIN_SEGMENT = 24      # players with fewer assigned frames are not read from the video
BOX_TO_BODY = 0.93    # boxes enclose slightly more than the body (blur, hair, sole); deduction estimated, not measured
DOWN_HEIGHT = 0.4     # box lower than this share of body height: player is lying
DOWN_WIDE = (1.1, 0.6)   # or box wider than tall (ratio) and at the same time lower than this share
LOW_HEIGHT = 0.8      # below this the player counts as crouching, kneeling or sitting


@dataclass
class Observed:
    """Assignment of boxes to players. obs: (team, number) -> array (frames, 9): lens, x1, y1, x2, y2, ground x, ground y,
    height, box index (NaN without a box); where: per frame player -> ground position (Veo or own track); kit: colour class of the shirt
    per player; keepers: goalkeepers (only without Veo)."""
    obs: dict
    where: list
    kit: dict
    keepers: set
    total_boxes: int


def link_tracklets(frames, lens):
    """Chains the boxes of one lens from frame to frame. Returns: per frame the chain number of each box."""
    active, next_id, out = {}, 0, []  # number -> [frame, x, foot point y, height, vx, vy, colour]
    for fi, fr in enumerate(frames):
        b = np.array(fr[lens], float).reshape(-1, 6)
        cur = np.full(len(b), -1, int)
        c = np.column_stack([(b[:, 0] + b[:, 2]) / 2, b[:, 3]])
        h = b[:, 3] - b[:, 1]
        live = [(k, a) for k, a in active.items() if fi - a[0] <= MAX_MISS]
        active = dict(live)
        if len(b) and live:
            a = np.array([v for _, v in live])
            dt = fi - a[:, 0]
            pred = a[:, 1:3] + a[:, 4:6] * dt[:, None]
            cost = np.linalg.norm(pred[:, None] - c[None], axis=2) / a[:, 3:4]
            cost += 0.15 * (a[:, 6:7] != b[:, 5][None])
            cost[np.abs(np.log(h[None] / a[:, 3:4])) > 0.4] = 9
            r, cc = linear_sum_assignment(np.minimum(cost, 2 * LINK))
            for i, j in zip(r, cc):
                if cost[i, j] < LINK:
                    cur[j] = live[i][0]
        for j in range(len(b)):
            v = np.zeros(2)
            if cur[j] < 0:
                cur[j], next_id = next_id, next_id + 1
            else:
                old = active[cur[j]]
                v = 0.5 * old[4:6] + 0.5 * (c[j] - old[1:3]) / (fi - old[0])
            active[cur[j]] = np.array([fi, c[j, 0], c[j, 1], h[j], v[0], v[1], b[j, 5]])
        out.append(cur)
    return out


def box_metres(cam, lens, boxes):
    """Foot point on the ground (x, y) and height in metres per box (ray through the top edge, intersected above the foot point)."""
    b = np.asarray(boxes, float).reshape(-1, 4)
    centre = (b[:, 0] + b[:, 2]) / 2
    out = np.full((len(b), 3), np.nan)
    out[:, :2] = veo_camera.to_ground(cam, lens, np.column_stack([centre, b[:, 3]]))[0]
    ray = veo_camera.rays(cam, lens, np.column_stack([centre, b[:, 1]]))
    reach = np.linalg.norm(out[:, :2] - cam["position"][:2], axis=1)
    out[:, 2] = cam["position"][2] + ray[:, 2] * reach / np.maximum(np.linalg.norm(ray[:, :2], axis=1), 1e-9)
    return out


def posture(height_m, width_px, height_px, body_height):
    """From box dimensions: is the player lying, and is he at least low (crouching, kneeling, sitting)?"""
    share = height_m * BOX_TO_BODY / body_height
    with np.errstate(invalid="ignore", divide="ignore"):
        down = (share < DOWN_HEIGHT) | ((width_px / height_px > DOWN_WIDE[0]) & (share < DOWN_WIDE[1]))
        low = share < LOW_HEIGHT
    return down, low | down


def ground_points(run) -> list:
    """Per frame and lens: foot point on the ground (x, y) and body height above the foot point (m) per box, shape (boxes, 3);
    NaN far outside the pitch. Body height: ray through the top edge of the box, intersected above the foot point."""
    cam_pos = run.cam_pos
    L, W = run.length, run.width
    ground = []
    for fi, fr in enumerate(run.frames):
        per_lens, view = [], run.at(fi)
        for lens in run.lenses:
            b = np.array(fr[lens], float).reshape(-1, 6)
            g = np.full((len(b), 3), np.nan)
            if len(b):
                centre = (b[:, 0] + b[:, 2]) / 2
                g[:, :2], dist = veo_camera.to_ground(view, lens, np.column_stack([centre, b[:, 3]]))
                g[(np.abs(g[:, 0]) > L / 2 + 5) | (np.abs(g[:, 1]) > W / 2 + 5)] = np.nan
                ray = veo_camera.rays(view, lens, np.column_stack([centre, b[:, 1]]))
                reach = np.linalg.norm(g[:, :2] - cam_pos[:2], axis=1)
                g[:, 2] = cam_pos[2] + ray[:, 2] * reach / np.maximum(np.linalg.norm(ray[:, :2], axis=1), 1e-9)
            per_lens.append(g)
        ground.append(per_lens)
    return ground


def veo_observations(run, ground) -> Observed:
    """With Veo: chain boxes, collect single assignments on the ground as votes, take the majority per chain and time window."""
    import veo_tracks   # only here, in the mode with Veo
    frames, tracks, align, n = run.frames, run.tracks, run.align, run.n
    chain = [link_tracklets(frames, lens) for lens in run.lenses]
    votes, where, direct = [{} for _ in run.lenses], [], 0
    for fi, fr in enumerate(frames):
        people = veo_tracks.positions_at(tracks, run.start + fr["t"] + align["timeOffsetS"])
        where.append({(tracks[t]["team"], tracks[t]["jersey"]): p for t, p in people})
        for li, lens in enumerate(run.lenses):
            b = np.array(fr[lens], float).reshape(-1, 6)
            if len(b):
                g = ground[fi][li]
                for tid, j, _ in veo_tracks.assign_ground(people, tracks, g[:, :2], b[:, 5], GATE):
                    votes[li].setdefault(int(chain[li][fi][j]), {})[fi] = (tracks[tid]["team"], tracks[tid]["jersey"])
    best = [{} for _ in range(n)]
    for li, lens in enumerate(run.lenses):
        members = {}
        for fi, ids in enumerate(chain[li]):
            for j, t in enumerate(ids):
                members.setdefault(int(t), []).append((fi, j))
        for t, items in members.items():
            v = votes[li].get(t)
            if not v:
                continue
            vf = np.array(sorted(v))
            vk = [v[f] for f in vf]
            for fi, j in items:
                lo, hi = np.searchsorted(vf, [fi - VOTE_WINDOW, fi + VOTE_WINDOW + 1])
                if hi - lo < MIN_VOTES:
                    continue
                key, count = Counter(vk[lo:hi]).most_common(1)[0]
                g = ground[fi][li][j]
                if count < 0.6 * (hi - lo) or key[1] < 0 or key not in where[fi] or np.isnan(g[0]):
                    continue
                dist = float(np.linalg.norm(g[:2] - where[fi][key]))
                if dist > WIDE_GATE:
                    continue
                if key not in best[fi] or dist < best[fi][key][0]:
                    best[fi][key] = (dist, li, *frames[fi][lens][j][:4], *g, j, v.get(fi) == key)
    obs = {}
    for fi in range(n):
        for key, row in best[fi].items():
            obs.setdefault(key, np.full((n, 9), np.nan))[fi] = row[1:10]   # last column: index of the box in the frame
            direct += bool(row[10])
    total_boxes = sum(len(b) for b in best)
    if not total_boxes:   # wrong scene start, wrong alignment or another match: the statistics below would fail without saying why
        sys.exit("No box could be assigned to a Veo track with a shirt number; check the scene start and the Veo alignment (veo_align.json).")
    veo_error = np.array([row[0] for b in best for row in b.values()])
    print(f"{total_boxes} boxes with a shirt number, {total_boxes - direct} of them only via chaining; "
          f"distance Veo position to our foot point: median {np.median(veo_error):.2f} m, 90 % below {np.percentile(veo_error, 90):.2f} m", flush=True)
    kit = {(tr["team"], tr["jersey"]): tr["cls"] for tr in run.tracks.values()}   # colour class of the shirt per player
    return Observed(obs, where, kit, set(), total_boxes)


def own_observations(run, ground) -> Observed:
    """Without Veo: assignment box -> player directly from the own tracking; "where" is the own track, joined straight
    across gaps (there, enlarged crops are searched for players lying down)."""
    n, frames, cam, fps = run.n, run.frames, run.cam, run.fps
    identities = own_identities(run.det, cam, n, run.video)
    run.clock("Own tracks")
    identities = with_numbers(identities, run.det, run.video, run.det_path, run.squad, cam=cam)
    run.clock("Shirt numbers read")
    obs, own_kit, keepers = {}, {}, set()
    where = [{} for _ in range(n)]
    for key, (colour, keeper, items) in identities.items():
        rows = np.full((n, 9), np.nan)
        for fi, r in items.items():
            li, j = int(r[3]), int(r[8])
            g = ground[fi][li][j]
            if np.isnan(g[0]):
                continue
            rows[fi] = (li, *frames[fi][run.lenses[li]][j][:4], *g, j)
        seen = np.flatnonzero(~np.isnan(rows[:, 0]))
        if len(seen) < 2:
            continue
        obs[key] = rows
        own_kit[key] = colour if not keeper else -1
        if keeper:
            keepers.add(key)
        # join gaps up to OWN_GAP straight; across longer gaps the player is not there (he is then often in another track)
        bridged = np.zeros(n, bool)
        bridged[seen] = True
        for a, b in zip(seen[:-1], seen[1:]):
            if b - a <= OWN_GAP * fps:
                bridged[a:b] = True
        for fi in np.flatnonzero(bridged):
            where[fi][key] = np.array([np.interp(fi, seen, rows[seen, 5]), np.interp(fi, seen, rows[seen, 6])])
    removed = drop_same_place(obs, where)   # two tracks in the same place are one person
    total_boxes = int(sum((~np.isnan(b[:, 0])).sum() for b in obs.values()))
    print(f"Duplicate tracks in the same place: {removed} player frames removed", flush=True)
    print(f"Own tracking: {len(obs)} tracks on the pitch ({dict(Counter(k[0] for k in obs))}, {len(keepers)} of them goalkeeper), "
          f"{total_boxes} boxes assigned", flush=True)
    return Observed(obs, where, own_kit, keepers, total_boxes)


def observe(run) -> Observed:
    """Stage 1: chain boxes and assign them to players, with Veo via the shirt number, otherwise via the own tracking."""
    ground = ground_points(run)
    return own_observations(run, ground) if run.no_veo else veo_observations(run, ground)


def smooth_boxes(run, observed: Observed):
    """Stage 2: remove outliers (box jumps to a neighbour), smooth centre and height. Removes outliers in
    observed.obs. Returns (smooth, heights): smoothed series and body height per player."""
    n, cam, size, where, video_frames = run.n, run.cam, run.size, observed.where, run.video_frames
    smooth, heights = {}, {}
    for key, b in observed.obs.items():
        cx, cy, h = (b[:, 1] + b[:, 3]) / 2, (b[:, 2] + b[:, 4]) / 2, b[:, 4] - b[:, 2]
        for li in range(len(run.lenses)):  # a lens change shifts the pixel coordinates: judge each lens separately
            m = b[:, 0] == li
            if m.sum() < 5:
                b[m] = np.nan
                continue
            mx = running_median(np.where(m, cx, np.nan), 21)
            my = running_median(np.where(m, cy, np.nan), 21)
            mh = running_median(np.where(m, h, np.nan), 31)
            # The box height itself is not an outlier criterion: a player who falls becomes low within a few frames.
            bad = m & (np.hypot(cx - mx, cy - my) > 0.6 * mh)
            b[bad] = np.nan
        have = ~np.isnan(b[:, 0])
        if have.sum() < MIN_SEGMENT:
            b[:] = np.nan
            continue
        cx, cy, h, w = (b[:, 1] + b[:, 3]) / 2, (b[:, 2] + b[:, 4]) / 2, b[:, 4] - b[:, 2], b[:, 3] - b[:, 1]
        heights[key] = float(np.clip(np.nanpercentile(b[:, 7], 60) * BOX_TO_BODY, 1.45, 1.95))
        # height in pixels the player would have standing at this spot
        stand = np.full(n, np.nan)
        for li, lens in enumerate(run.lenses):
            m = np.flatnonzero(b[:, 0] == li)
            if not len(m):
                continue
            for view, rows in frame_camera.groups(cam, video_frames[m]):
                foot = np.column_stack([b[m[rows], 5:7], np.zeros(len(rows))])
                top = foot + [0, 0, heights[key] / BOX_TO_BODY]
                stand[m[rows]] = np.abs(veo_camera.project(view, lens, top)[:, 1] - veo_camera.project(view, lens, foot)[:, 1])
        # on the ground: box very low or wider than tall; steadied over a few frames
        down, low = posture(b[:, 7], w, h, heights[key])
        share = running_median(np.where(have, b[:, 7] * BOX_TO_BODY / heights[key], np.nan), 5)   # height of the body as a share of body height
        down = running_median(np.where(have, down.astype(float), np.nan), 7) > 0.5
        low = running_median(np.where(have, low.astype(float), np.nan), 7) > 0.5
        if key[0] != "referee":
            # frames without a box in which Veo continues the position: lens, expected foot point (u, v), standing height in pixels
            virtual = np.full((n, 4), np.nan)
            for fi in np.flatnonzero(~have):
                spot = where[fi].get(key)
                if spot is None:
                    continue
                margin = 5.0
                for li, lens in enumerate(run.lenses):
                    uv = veo_camera.project(run.at(fi), lens, [[spot[0], spot[1], 0], [spot[0], spot[1], heights[key] / BOX_TO_BODY]])
                    inside = min(uv[0, 0], size[0] - uv[0, 0], uv[0, 1], size[1] - uv[0, 1])
                    if not np.isnan(uv).any() and inside > margin:
                        virtual[fi], margin = (li, uv[0, 0], uv[0, 1], abs(uv[1, 1] - uv[0, 1])), inside
            smooth[key] = {"lens": b[:, 0].copy(), "cx": cx, "cy": cy, "h": running_median(h, 31), "w": running_median(w, 5),
                           "stand": stand, "have": have, "down": down & have, "low": (low | down) & have, "virtual": virtual, "share": share}
    print(f"{len(smooth)} players with a box series; assigned in {np.mean([s['have'].mean() for s in smooth.values()]):.0%} of the frames on average", flush=True)
    print("Body height from the box height (m):", {f"{k[0]}-{k[1]}": round(v, 2) for k, v in sorted(heights.items())}, flush=True)
    return smooth, heights
