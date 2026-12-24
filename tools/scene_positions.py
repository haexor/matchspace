"""State of the match in the scene and positions of the players (base match and the "own position" stage of tools/veo_scene.py).

With Veo the base match supplies Veo positions (25 Hz), which are replaced here by the own measurement. Without Veo an
own match folder (tools/own_match.py) suffices: only match periods, clock, pitch, teams; movement data is not read.
Own position is the foot point on the ground. Veo fills the gaps, shifted by the last measured difference, so
that nothing jumps.
"""
import json
import sys
from array import array
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter

sys.path.insert(0, str(Path(__file__).parent))
import ball_output  # noqa: E402
import frame_camera  # noqa: E402
import track_file  # noqa: E402
import track_limits  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402
from own_match import period_at  # noqa: E402
from own_scene import BALL_GAP, own_ball, player_entity  # noqa: E402
from scene_util import resample, running_median, segments  # noqa: E402

OUT_FPS = video_io.SCENE_FPS
DEFAULT_HEIGHT = 1.70
DEPTH_CALM = 36000.0  # weight of calm along the viewing direction: fluctuations of the distance faster than about 0.3 Hz count as noise


@dataclass
class Game:
    """State of the match in the scene at the pace of the output. xy: position per output frame and figure (total, figures, 2); data: raw values of the
    base match (paths int16); slots: figures that are players; entity_of: ID -> figure; ball: figure of the ball or None."""
    base: dict
    base_dir: Path
    out_dir: Path
    period: dict
    clock_start: float
    total: int
    ratio: float
    tscale: float
    data: array
    xy: np.ndarray
    slots: list
    entity_of: dict
    ball: int | None
    ball_source: str
    ball_track: object = None   # tools/ball_output.OutputTrack: ball with height and contacts, if `.ball3d.npz` exists
    ball_inputs: tuple | None = None   # (position, height, detections) of the ball track before bridging: is bridged once more with the refined player positions


def feet_on_ground(cam, eye, kp, lens, height, frames=None):
    """Ground point under the pelvis from keypoints (n, 17, 3); NaN where hips or ankles are not reliably detected. frames: video frame
    per row, needed for a moving broadcast camera (tools/frame_camera.py).

    A foot in the air appears further away than it is. The distance to the camera therefore comes from the nearer
    of the two ankles (the standing one), the other counts at most 0.2 m."""
    out = np.full((len(kp), 2), np.nan)
    ankle_height, hip_height = 0.07 * height / 1.70, 0.51 * height
    frames = np.zeros(len(kp), int) if frames is None else np.asarray(frames)
    for li, name in enumerate(frame_camera.lens_names(cam)):
        idx = np.flatnonzero((lens == li) & (np.nan_to_num(kp[:, [11, 12, 15, 16], 2]) >= 0.5).all(axis=1))
        for view, part in frame_camera.groups(cam, frames[idx]) if len(idx) else ():
            m = idx[part]
            reach = np.stack([np.linalg.norm(veo_camera.to_ground(view, name, kp[m, a, :2], ankle_height)[0] - eye[:2], axis=1) for a in (15, 16)])
            near, far = np.nanmin(reach, axis=0), np.nanmax(reach, axis=0)
            distance = near + np.minimum((far - near) / 2, 0.2)
            hips = veo_camera.to_ground(view, name, (kp[m, 11, :2] + kp[m, 12, :2]) / 2, hip_height)[0] - eye[:2]
            out[m] = eye[:2] + hips / np.maximum(np.linalg.norm(hips, axis=1, keepdims=True), 1e-9) * distance[:, None]
    return out


def smooth_track(pos, eye, sideways=True):
    """Smooths a path (n, 2), much more strongly along the camera's viewing direction than across it.

    One pixel in the image is a few centimetres across the viewing direction, but about 0.3 m in depth: the distance
    to the camera is measured much less precisely than the lateral position. Along the viewing direction the calmest
    path that fits the measurements therefore applies (steady speed is preserved, accelerations are spread over a good
    second); otherwise the measurement noise would produce a back and forth that the figure would have to follow."""
    if len(pos) < 9:
        return pos
    rel = pos - eye[:2]
    reach, angle = np.linalg.norm(rel, axis=1), np.unwrap(np.arctan2(rel[:, 1], rel[:, 0]))
    reach = track_limits._solve(reach, np.full(len(pos) - 2, DEPTH_CALM), np.zeros(len(pos) - 1))
    if sideways:
        angle = savgol_filter(angle, min(15, len(pos) // 2 * 2 - 1), 2)
    return eye[:2] + reach[:, None] * np.column_stack([np.cos(angle), np.sin(angle)])


def load_game(run, observed, base_dir, out_dir) -> Game:
    """State of the match in the scene from the base match. With Veo: Veo positions. Without Veo: players are the own tracks, their position
    the own track (gaps joined straight); plus the ball. Of the base match then only pitch, backdrop, team names
    and clock remain."""
    n, fps, det_path = run.n, run.fps, run.det_path
    where, obs, keepers = observed.where, observed.obs, observed.keepers
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    base = json.loads((base_dir / "meta.json").read_text())
    # The vendor's clock runs ahead of the video by `timeOffsetS` (time in the video = vendor time - offset); the base match is in vendor time.
    vendor_start = run.start + (0.0 if run.no_veo else run.align["timeOffsetS"])
    period, clock_start = period_at(base["periods"], vendor_start)
    total = int(n / fps * OUT_FPS)
    ratio = fps / OUT_FPS
    tscale = base["tracks"]["scale"]
    if not run.no_veo:
        first = period["startFrame"] + round((vendor_start - period["videoStartS"]) * base["fps"])
        raw = track_file.read_raw(base_dir, base, first, total)
        data = array("h", raw.tobytes())   # the raw values stay for the output file (tools/scene_output.py)
        xy = track_file.to_metres(raw, base)[:, :, :2]
    if run.no_veo:
        entities = []
        names = Counter()
        for key in sorted(obs, key=lambda k: (k[0], k[1])):
            names[key[0]] += 1
            entities.append(player_entity(key, key in keepers, names[key[0]]))
        entities.append({"id": "ball", "kind": "ball"})
        base["entities"] = entities
        E = len(entities)
        data = array("h", [base["tracks"]["missing"]]) * (total * E * 3)
        xy = np.full((total, E, 2), np.nan)
        for i, key in enumerate(sorted(obs, key=lambda k: (k[0], k[1]))):
            spot = np.full((n, 2), np.nan)
            for fi, p in ((fi, where[fi][key]) for fi in range(n) if key in where[fi]):
                spot[fi] = p
            xy[:, i] = resample(spot, total, ratio)
    slots = [i for i, e in enumerate(base["entities"]) if e["kind"] == "player"]
    entity_of = {e["id"]: i for i, e in enumerate(base["entities"])}
    ball = next((i for i, e in enumerate(base["entities"]) if e["kind"] == "ball"), None)
    ball_source = "none" if run.no_veo else "Veo"   # without third-party data and without a ball file there is no ball path at all
    if ball is not None and Path(f"{det_path}.ball.npz").exists():   # own ball from the video (tools/veo_ball.py) instead of Veo's
        xy[:, ball] = own_ball(resample(np.load(f"{det_path}.ball.npz")["pos"], total, ratio), BALL_GAP * OUT_FPS)
        ball_source = "Video"
    track, ball_inputs = None, None
    if ball is not None and Path(f"{det_path}.ball3d.npz").exists():   # ball with height from the physics (tools/ball_motion.py, read by tools/ball_output.py)
        track = ball_output.output_track(f"{det_path}.ball3d.npz", total, ratio)
        raw = None
        if Path(f"{det_path}.ball.npz").exists():    # detections on the ground, the nearest per output frame (not averaged: gaps stay gaps)
            seen = np.load(f"{det_path}.ball.npz")["pos"]
            raw = seen[ball_output.nearest_frames(total, ratio, len(seen))]
        ball_inputs = (track.xy, track.z.copy(), raw)
        xy[:, ball], track.z = ball_output.bridge(track.xy, track.z, OUT_FPS, xy[:, slots], raw)   # only the path from the physics: the ground position of the raw track would be distorted in flight
    return Game(base, base_dir, out_dir, period, clock_start, total, ratio, tscale, data, xy, slots, entity_of, ball, ball_source, track, ball_inputs)


def rebridge_ball(game: Game) -> None:
    """Bridge the ball path once more, now with the refined player positions: the rules that end at a player (flight hits a player, ball ends at
    one who picks it up) need their position to within about a metre; the rough path from loading was often too far off for that."""
    if game.ball_inputs is None:
        return
    xy0, z0, raw = game.ball_inputs
    game.xy[:, game.ball], game.ball_track.z = ball_output.bridge(xy0, z0, OUT_FPS, game.xy[:, game.slots], raw)


def measure_positions(run, observed, joints, floor, game: Game) -> None:
    """Own position: foot point on the ground, refined from the keypoints, the pelvis when on the ground; Veo fills the gaps,
    shifted by the last measured difference. Writes to game.xy."""
    cam_pos, cam, obs = run.cam_pos, run.cam, observed.obs
    kp2d, boxed, body = joints.kp2d, joints.boxed, joints.body
    xy, total, ratio, entity_of, slots = game.xy, game.total, game.ratio, game.entity_of, game.slots
    veo_speed, own_speed, measured_share, refined = [], [], {}, 0
    for key, b in obs.items():
        entity = entity_of.get(f"{key[0]}-{key[1]}")
        if entity is None or np.isnan(b[:, 5]).all():
            continue
        point = b[:, 5:7].copy()
        # More accurate than the bottom edge of the box (which often includes a neighbour) are the keypoints: lateral position
        # from the hip centre, distance to the camera from the foot that stands on the grass.
        if key in kp2d:
            feet = feet_on_ground(cam, cam_pos, kp2d[key], b[:, 0], body.get(key, DEFAULT_HEIGHT), run.video_frames)
            better = boxed[key] & ~np.isnan(feet[:, 0]) & (np.linalg.norm(feet - point, axis=1) < 3.0)
            point[better] = feet[better]
            refined += int(better.sum())
        if key in floor:  # on the ground the pelvis counts, not the bottom edge of the box
            lying = ~np.isnan(floor[key][:, 0, 0])
            point[lying] = floor[key][lying, 0, :2]
        own = resample(point, total, ratio)
        veo = xy[:, entity].copy()
        offset = own - veo
        for a in range(2):
            m = running_median(offset[:, a], 9)
            offset[np.abs(offset[:, a] - m) > 1.5, :] = np.nan
        seen = ~np.isnan(offset[:, 0])
        if seen.sum() < 5:
            continue
        idx = np.arange(total)
        offset = np.column_stack([np.interp(idx, idx[seen], offset[seen, a]) for a in range(2)])
        pos = veo + offset
        there = ~np.isnan(pos[:, 0])
        for a, e in segments(there, 9):
            pos[a:e] = track_limits.physical(smooth_track(pos[a:e], cam_pos), OUT_FPS)
            if e - a > 15:
                step = int(OUT_FPS * 0.4)
                veo_speed.append(np.linalg.norm(veo[a + step:e] - veo[a:e - step], axis=1) / 0.4)
                own_speed.append(np.linalg.norm(pos[a + step:e] - pos[a:e - step], axis=1) / 0.4)
        xy[:, entity] = pos
        measured_share[key] = seen.mean()
    for i in slots:
        if not any(entity_of.get(f"{k[0]}-{k[1]}") == i for k in measured_share):
            xy[:, i] = track_limits.clean(xy[:, i], OUT_FPS)
    print(f"Position determined from the keypoints instead of the box in {refined} frames", flush=True)
    if own_speed:
        v, o = np.concatenate(veo_speed), np.concatenate(own_speed)
        print(f"Speed averaged over 0.4 s, {len(measured_share)} players: highest according to Veo {np.nanmax(v) * 3.6:.1f} km/h, "
              f"from own positions {np.nanmax(o) * 3.6:.1f} km/h; 99th percentile {np.nanpercentile(v, 99) * 3.6:.1f} and {np.nanpercentile(o, 99) * 3.6:.1f} km/h", flush=True)
    rebridge_ball(game)
    game.out_dir.mkdir(parents=True, exist_ok=True)
    run.clock("Positions")
