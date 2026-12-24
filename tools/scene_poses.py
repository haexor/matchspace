"""Pose per player (stages 4 and 5 of tools/veo_scene.py).

For each player the motion is searched that lies on the keypoints in the camera image and, in everything the image leaves open
(depth, occluded joints, gaps), follows a natural motion in step with the visible steps (tools/pose_fit.py).
Then limits of the body (tools/pose_limits.py), smoothing, ground: every figure has a complete,
possible skeleton in every frame. Standing feet stay in place.
"""
import math
import sys
from array import array
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import body_build  # noqa: E402
import body_colour  # noqa: E402
import body_pose  # noqa: E402
import foot_fit  # noqa: E402
import frame_camera  # noqa: E402
import foot_planting  # noqa: E402
import foot_pose  # noqa: E402
import gait_shape  # noqa: E402
import motion_raw  # noqa: E402
import motion_signals  # noqa: E402
import motion_smoothing  # noqa: E402
import overlap  # noqa: E402
import ground_motion  # noqa: E402
import pose_fit  # noqa: E402
import pose_limits  # noqa: E402
import range_projection  # noqa: E402
import track_limits  # noqa: E402
import veo_camera  # noqa: E402
from own_scene import MIN_APPEARANCE  # noqa: E402
from scene_positions import DEFAULT_HEIGHT, OUT_FPS, smooth_track  # noqa: E402
from scene_util import resample_keypoints, segments  # noqa: E402
from synth_poses import CHUNK_FRAMES, JOINTS, MISSING, NAMES, POSE_SCALE  # noqa: E402

WRISTS = [NAMES.index("lWrist"), NAMES.index("rWrist")]
SEEN_SHARE = 0.6      # share of detected joints from which a frame counts as "read from the video"


@dataclass
class PoseResult:
    """Result of the pose computation. buf: joints of all figures, int16 in pieces of CHUNK_FRAMES frames; toes: toe tips
    for the ball; views: 2D keypoints per player at the pace of the output; the remaining fields are counters for the report."""
    buf: array
    toes: list
    views: dict
    hands: dict = field(default_factory=dict)   # ID -> (total, 2, 3) wrists left, right (metres), NaN where the player is missing; for the ball in the hand
    estimated: int = 0
    present_total: int = 0
    summary: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    backward_frames: int = 0
    stats: Counter = field(default_factory=Counter)
    grounded: int = 0
    slip_before: float = 0.0
    slip_after: float = 0.0
    slip_frames: int = 0
    shaped: dict = field(default_factory=dict)   # frames per part shaped by tools/gait_shape.py (027 US3)
    feet_from_video: int = 0   # foot frames whose placement was set from the image
    body_frames: int = 0       # player frames whose pose comes from the body model (tools/veo_body.py)
    position_shift: float = 0.0   # sum of the mean shift of the path by the hip of the body model (m), over players
    position_players: int = 0
    body_bridged: int = 0      # player frames whose pose was bridged between two read frames (occluded)
    raw: dict = field(default_factory=dict)   # ID -> raw body-model reading before smoothing and limits (tools/motion_raw.py), for the liveliness measurement


GAP_SECONDS = 1.5   # s: gaps of the body-model pose (occluded player) up to this length are bridged between the neighbouring frames


def relative_to_stored(joint_pos, pos, scale):
    """Joints (T, 20, 3) relative to the ground position as tracks.bin stores it (rounded to `scale` m, tools/scene_output.py): the
    rounding goes into the joints, so a joint keeps its computed place on the pitch instead of shaking by up to half a unit from frame
    to frame (a standing foot seemed to slide by about 0.13 m/s at 1 cm, 027 US3)."""
    stored = np.round(pos / scale) * scale
    out = joint_pos.copy()
    out[:, :, :2] += (pos - stored)[:, None, :]
    return out


def load_body(run):
    """Result of the body model (DETECTIONS.json.body.npz from tools/veo_body.py) or None."""
    path = Path(str(run.det_path) + ".body.npz")
    if not path.exists():
        return None
    data = dict(np.load(path))
    if "ids" not in data or not len(data["player"]):
        return None
    return data


def fit_poses(run, observed, smooth, joints, floor, game) -> PoseResult:
    """Pose per figure: natural motion along its path, fitted to the keypoints in the camera image; then limits
    of the body, smoothing, ground. Corrects game.xy (the fit shifts the path slightly)."""
    n, cam, cam_pos, no_veo = run.n, run.cam, run.cam_pos, run.no_veo
    kp2d, boxed, body = joints.kp2d, joints.boxed, joints.body
    obs, base, xy, slots, ball, total, ratio = observed.obs, game.base, game.xy, game.slots, game.ball, game.total, game.ratio
    J = len(JOINTS)
    buf = array("h", [MISSING]) * (math.ceil(total / CHUNK_FRAMES) * CHUNK_FRAMES * len(slots) * J * 3)
    result = PoseResult(buf, [], {})
    ball_xy = xy[:, ball] if ball is not None else None
    median_height = float(np.median(list(body.values()))) if body else DEFAULT_HEIGHT
    body_data = load_body(run)
    nearest = np.minimum(np.round(np.arange(total) * ratio).astype(int), n - 1)
    out_frames = run.video_frames[nearest]   # video frame of each output frame
    # the camera of an output frame: one for the Veo panorama, its own per frame for a broadcast clip (tools/frame_camera.py)
    view = (lambda t: frame_camera.at(cam, out_frames[t])) if frame_camera.is_broadcast(cam) else cam
    if body_data is not None:   # each read person to exactly one path, each path to at most one person
        by_id = {e["id"]: xy[:, i] for i, e in enumerate(base["entities"]) if e["kind"] == "player"}
        project = lambda lens, pts, f: veo_camera.project(frame_camera.of(view, f), run.lenses[lens], pts)   # noqa: E731
        body_data["row"] = np.arange(len(body_data["player"]))
        first, _, _ = body_pose.assign_rows(body_data, by_id, project)   # by hip alone; from it the shirt colour per path
        colours = body_colour.torso_chroma(run.video, body_data, len(run.lenses))
        reference = body_colour.references(first, colours, by_id)
        body_data, moved, dropped = body_pose.assign_rows(body_data, by_id, project, colours=colours, reference=reference)
        print(f"Body model: {len(body_data['player'])} persons assigned to the paths, {moved} of them to a different path than the box; "
              f"{dropped} discarded (too far from every path, found twice or wrong shirt colour; shirt colour known for {len(reference)} teams)", flush=True)
    builds = body_build.measure(body_data) if body_data is not None else {}
    covered = motion_raw.coverage(body_data) if body_data is not None else None
    for slot, entity in enumerate(slots):
        pos = xy[:, entity].copy()
        for a, b in segments(~np.isnan(pos[:, 0]), 1):   # appearances under half a second: no figure (too short for a pose)
            if b - a < MIN_APPEARANCE * OUT_FPS:
                pos[a:b] = np.nan
        xy[:, entity] = pos
        present = ~np.isnan(pos[:, 0])
        if not present.any():
            continue
        e = base["entities"][entity]
        key = (e["team"], int(e["id"].rsplit("-", 1)[1])) if no_veo else (e["team"], e["number"]) if "label" not in e else None
        lengths = pose_limits.bone_lengths(body.get(key, median_height))
        if e["id"] in builds:   # shoulder, hip, leg lengths, trunk and arms of the player instead of the template
            e["build"] = {p: round(builds[e["id"]][p], 3) for p in body_build.PARTS}
            lengths = body_build.apply(lengths, builds[e["id"]])
        down, low, seen, h36 = np.zeros(total, bool), np.zeros(total, bool), np.zeros(total), None
        height_px = None   # body height in the image (pixels), from the fit's camera mapping
        foot_out = lens_feet = None   # foot points from the image at the pace of the output (tools/veo_feet.py), if available
        if key in smooth:
            low, down = smooth[key]["low"][nearest], smooth[key]["floor"][nearest]
            points = np.where(boxed[key][:, None, None], kp2d[key], np.nan)
            kp_out, lens_out = resample_keypoints(points, obs[key][:, 0], total, ratio)
            if joints.foot2d is not None and key in joints.foot2d and (~np.isnan(joints.foot2d[key][:, 0, 0])).any():
                foot_out, lens_feet = resample_keypoints(np.where(boxed[key][:, None, None], joints.foot2d[key], np.nan), obs[key][:, 0], total, ratio)
            target, weight = pose_fit.targets(kp_out)
            weight = weight * overlap.weight_factor(obs, key)[nearest][:, None]   # overlapped (duel): keypoints uncertain
            ref, A = pose_fit.linearize(cam, lens_out, pos, out_frames)
            weight[down | ~present | np.isnan(ref[:, 0])] = 0
            result.views[e["id"]] = {"kp": kp_out.astype(np.float32), "lens": lens_out.astype(np.float32), "down": down,
                                     "lying": smooth[key]["down"][nearest], "share": smooth[key]["share"][nearest].astype(np.float32)}
            motion, backwards = pose_fit.natural_motion(pos, ball_xy, OUT_FPS, lengths, target, weight, A)
            lean = np.where(down, math.pi, np.where(low, math.radians(70), pose_limits.MAX_LEAN))
            fitted = pose_fit.fit(target, weight, ref, A, pos, cam_pos, lengths, motion, lean)
            pos = pos + fitted["shift"]
            for a, b in segments(present, 9):   # the correction from the fit must not make the path restless or impossible
                pos[a:b] = track_limits.physical(smooth_track(pos[a:b], cam_pos, sideways=False), OUT_FPS)
            xy[:, entity] = pos
            h36, seen = fitted["h36m"], fitted["observed"]
            height_px = np.linalg.norm(A[:, :, 2], axis=1) * body.get(key, median_height)
            result.errors.append(fitted["error"])
            result.backward_frames += int((backwards & present).sum())
        else:
            motion, _ = pose_fit.natural_motion(pos, ball_xy, OUT_FPS, lengths, start_phase=slot * 1.7)
        d = motion.copy()
        if h36 is not None:
            for a, b in segments(present & ~np.isnan(h36[:, 0, 0]), 2):
                limited, changes = pose_limits.limit_joints(h36[a:b], lean[a:b, None])
                result.stats.update(changes)
                d[a:b] = pose_limits.directions_from_h36m(limited)
        if down.any():   # falling, lying, getting up: sequence of possible poses, driven by the measured body height
            way = np.gradient(np.where(present[:, None], pos, np.nan), axis=0)
            lying_now = smooth[key]["down"][nearest] & down
            d = ground_motion.sequence(d, smooth[key]["share"][nearest], lying_now, down & present, way, OUT_FPS)
            result.grounded += int((down & present).sum())
        sam = seen_sam = np.zeros(total, bool)
        trust = None   # quality of the body reading per frame (tools/motion_smoothing.py); None: fixed smoothing as before
        if body_data is not None:   # pose from the body model, where it has read the player (except on the ground: there the proven sequence)
            reading = motion_raw.readings(body_data, e["id"], total, view, veo_camera.rays, NAMES, covered, run.lenses)
            seen_by_model = reading["directions"]
            seen_sam = ~np.isnan(seen_by_model[:, 1, 0]) & present & ~down
            if seen_sam.any():
                result.raw[e["id"]] = {k: np.where(seen_sam.reshape((-1,) + (1,) * (v.ndim - 1)), v, np.nan) for k, v in reading.items()}
                trust = np.where(seen_sam, motion_smoothing.quality(reading["height_px"], reading["occluded"], 1.0), 0.0)
            seen_by_model, bridged = body_pose.fill_gaps(seen_by_model, present & ~down, int(GAP_SECONDS * OUT_FPS))   # occluded: bridge between the neighbours
            sam = seen_sam | bridged
            d[sam] = seen_by_model[sam]
            result.body_frames += int(seen_sam.sum())
            result.body_bridged += int(bridged.sum())
        d = pose_limits.smooth_directions(pose_limits.limit_turn(d, OUT_FPS), OUT_FPS, trust)
        allowed = lean if key in smooth else pose_limits.MAX_LEAN
        freedom = pose_limits.fade(trust > 0) if trust is not None else None   # pelvis tilt and shrug only where the body model read the player
        d = pose_limits.limit_directions(d, allowed, freedom)   # smoothing can violate limits again
        d, pos = pose_limits.balance_depth(d, lengths, pos, cam_pos, OUT_FPS, skip=down | sam)   # the model dictates the lean
        d = pose_limits.limit_directions(d, allowed, pose_limits.caps_only(freedom))
        if seen_sam.any():   # position: in a duel the shared box mixes both players and keeps them apart; the model's feet are read per person
            seen_at = body_pose.position_from_feet(body_data, e["id"], total, view, veo_camera.rays, pose_limits.build(d, lengths), NAMES,
                                                   run.lenses)
            before = pos.copy()
            pos = body_pose.refine_position(pos, seen_at, seen_sam)
            if trust is not None:   # weight shifts and sidesteps: the quick sideways part of the read ground point, by its quality
                left = motion_signals.heading_left(d)[:, :2]
                free = np.where(np.nan_to_num(reading["occluded"]) < body_pose.PATH_COVER, trust, 0.0)
                pos = pos + body_pose.quick_sideways(pos, np.where(seen_sam[:, None], seen_at, np.nan), free, left, OUT_FPS)
            if e["id"] in result.raw:   # ground point the model's feet give, for measuring weight shifts in the path
                result.raw[e["id"]]["ground"] = np.where(seen_sam[:, None], seen_at, np.nan)
            result.position_shift += float(np.nanmean(np.linalg.norm(pos - before, axis=1)[seen_sam]))
            result.position_players += 1
        for a, b in segments(present, 6):
            pos[a:b] = track_limits.physical(pos[a:b], OUT_FPS)
        xy[:, entity] = pos
        # Walking and running where the image does not show the limbs: knees, arms, lean and head from the band's ranges (027 US3)
        unshaped = d
        d, shaped = gait_shape.shape(d, pos, OUT_FPS, gait_shape.detail(total, height_px, seen, trust), down, ball_xy)
        hands_shaped = pose_limits.build(unshaped, lengths)[:, WRISTS] - pose_limits.build(d, lengths)[:, WRISTS]
        for k, v in shaped.items():
            result.shaped[k] = result.shaped.get(k, 0) + v
        joint_pos, before, after, count = foot_planting.plant_feet(pose_limits.build(d, lengths), pos, OUT_FPS, lengths, skip=down)
        # Pinning the feet can overstretch the hip: apply the limits one last time (the foot then yields)
        joint_pos = pose_limits.build(pose_limits.limit_directions(pose_limits.directions_of(joint_pos), allowed, pose_limits.caps_only(freedom)), lengths)
        seen_feet = {side: np.zeros(total, bool) for side in "lr"}
        if foot_out is not None and not sam.any():   # heel and toe from the image instead of from the running direction
            joint_pos, fed, observed_feet = foot_fit.apply(joint_pos, pos, foot_out, lens_feet, view, NAMES, veo_camera.rays,
                                                           return_seen=True, lens_names=run.lenses)
            for side in "lr":
                seen_feet[side] = observed_feet[:, "lr".index(side)]
            result.feet_from_video += fed
        # The foot from the step phase where neither the body model nor the image read it, then the ranges once more; their change is
        # smoothed over ±3 frames (feature 027, research R6 and R7)
        joint_pos = foot_pose.place(joint_pos, pos, lengths, OUT_FPS, trust, down, seen_feet)
        d_feet = pose_limits.directions_of(joint_pos)
        d_limited = range_projection.smooth_change(d_feet, pose_limits.limit_directions(d_feet, allowed, pose_limits.caps_only(freedom)))
        joint_pos = pose_limits.build(pose_limits.limit_directions(d_limited, allowed, pose_limits.caps_only(freedom)), lengths)
        for side in "lr":
            result.toes.append(joint_pos[:, NAMES.index(side + "Toe"), :2] + pos)
        # The ball in the hand (tools/ball_carry.py) is decided by the hands the image shows, not by the shaped arm swing
        wrists = joint_pos[:, WRISTS] + hands_shaped
        wrists[:, :, :2] += pos[:, None, :]
        wrists[~present] = np.nan
        result.hands[e["id"]] = wrists
        result.slip_before += before
        result.slip_after += after
        result.slip_frames += count
        joint_pos = relative_to_stored(joint_pos, pos, game.tscale)
        values = np.where(np.isnan(joint_pos), MISSING, np.clip(np.round(np.nan_to_num(joint_pos) / POSE_SCALE), -32767, 32767)).astype(np.int64)
        for of in np.flatnonzero(present):
            o = (of * len(slots) + slot) * J * 3
            buf[o:o + J * 3] = array("h", values[of].ravel().tolist())
        from_video = (seen >= SEEN_SHARE) | down
        result.estimated += int((from_video & present).sum())
        result.present_total += int(present.sum())
        if key in smooth:
            result.summary[e["id"]] = round(float((from_video & present).sum() / present.sum()), 2)
    return result
