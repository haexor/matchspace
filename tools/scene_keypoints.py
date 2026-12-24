"""Keypoints and ground phases (stages 3 and 4a/4b of tools/veo_scene.py).

  - Collect the 2D keypoints of each player's boxes (from tools/veo_keypoints.py); if they lie on a player in a
    foreign shirt, they are discarded. Body height from the keypoints.
  - The person detector often misses flat-lying players entirely: where a player has no box but his position is
    carried on, the enlarged crop is searched for a person in his own shirt (expensive, cached).
  - Ground phases (falling, lying, sitting up, getting up): the pose is read directly from the 2D keypoints as a side view,
    steadied over time, gaps are held.
"""
import math
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import frame_camera  # noqa: E402
import foot_fit  # noqa: E402
import pose_fit  # noqa: E402
import pose_limits  # noqa: E402
import veo_camera  # noqa: E402
import veo_keypoints  # noqa: E402
from scene_boxes import BOX_TO_BODY, box_metres, posture  # noqa: E402
from scene_util import hold, running_median, segments  # noqa: E402
from veo_keypoints import torso_colour  # noqa: E402
import video_io  # noqa: E402

CROP_HEIGHT = 384
DOWN_CONF = 0.3       # minimum confidence of a keypoint on the ground
HOLD = 60             # frames over which the last detected pose on the ground is held
MIN_DOWN = 8          # consecutive frames a player must lie for it to count as a fall
AROUND = 45           # frames before and after lying that still belong to the ground phase (falling, getting up)
CACHE_VERSION = 7.0


@dataclass
class Joints:
    """Keypoints per player. kp2d: array (frames, 17, 3) pixels and confidence (NaN without detection); boxed: frames with
    keypoints from a box of the detector; body: body height from the keypoints (m); vbox: box of the person found by the
    search without a box."""
    kp2d: dict
    boxed: dict
    body: dict
    vbox: dict
    foot2d: dict = None   # array (frames, 4, 3): toe left, right, heel left, right (tools/veo_feet.py); NaN without detection


def side_pose(kp, lens, cam, spot, lengths, left_far):
    """Pose of a player on the ground from 2D keypoints, read as a side view.

    Each point is projected onto the vertical plane through the player's location, across the
    viewing direction: this gives height and lateral position. Along the viewing direction only the width of
    pelvis and shoulders gets a depth (left side at the back if left_far), otherwise everything lies in the plane.
    A bone can only appear shorter in the view than it is: joints that violate this
    count as not detected.
    kp: (17, 3) COCO points (pixels, confidence); spot: location on the ground (2); lengths: bone lengths
    of the player (pose_limits.bone_lengths). Returns: (17, 3) H36M in the field or None."""
    conf = kp[:, 2]
    if np.isnan(conf).any() or (conf[[5, 6, 11, 12]] < DOWN_CONF).any():
        return None
    eye = cam["position"]
    view = np.array([spot[0] - eye[0], spot[1] - eye[1], 0.0])
    view /= np.linalg.norm(view)
    rays = veo_camera.rays(cam, lens, kp[:, :2])
    pts = eye + rays * (((np.array([spot[0], spot[1], 0.0]) - eye) @ view) / (rays @ view))[:, None]
    pts[conf < DOWN_CONF] = np.nan
    pelvis, thorax = (pts[11] + pts[12]) / 2, (pts[5] + pts[6]) / 2
    torso = np.linalg.norm(thorax - pelvis)
    if np.isnan(torso) or torso < 0.05 or torso > 1.25 * lengths["neck"]:
        return None
    axis = (thorax - pelvis) / torso  # from pelvis to head
    slack = 1.25
    for a, b, c, l1, l2 in ((11, 13, 15, "lKnee", "lAnkle"), (12, 14, 16, "rKnee", "rAnkle"), (5, 7, 9, "lElbow", "lWrist"), (6, 8, 10, "rElbow", "rWrist")):
        if np.linalg.norm(pts[b] - pts[a]) > slack * lengths[l1]:
            pts[b] = pts[c] = np.nan
        elif np.linalg.norm(pts[c] - pts[b]) > slack * lengths[l2]:
            pts[c] = np.nan
    if np.linalg.norm(pts[0] - thorax) > slack * (lengths["head"] + 0.12):
        pts[0] = np.nan

    def chain(a, b, c, l1, l2):  # missing joints: continue stretched
        pb = pts[b] if not np.isnan(pts[b, 0]) else pts[a] - axis * l1
        step = pb - pts[a]
        pc = pts[c] if not np.isnan(pts[c, 0]) else pb + step / max(np.linalg.norm(step), 1e-6) * l2
        return pb, pc

    def depth(a, b, half):  # whatever is missing of the half width in the image lies along the viewing direction
        return math.sqrt(max(half ** 2 - (np.linalg.norm(pts[a] - pts[b]) / 2) ** 2, 0.0)) * (1 if left_far else -1)
    nose = pts[0] if not np.isnan(pts[0, 0]) else thorax + axis * lengths["head"]
    out = np.zeros((17, 3))
    out[0], out[7], out[8] = pelvis, (pelvis + thorax) / 2, thorax
    out[9], out[10] = thorax + 0.55 * (nose - thorax), thorax + 1.3 * (nose - thorax)
    hips, chest = depth(11, 12, lengths["lHip"]), depth(5, 6, lengths["lShoulder"])
    for sign, hip, kn, an, sh, el, wr, h_hip, h_kn, h_an, h_sh, h_el, h_wr in ((1, 11, 13, 15, 5, 7, 9, 4, 5, 6, 11, 12, 13), (-1, 12, 14, 16, 6, 8, 10, 1, 2, 3, 14, 15, 16)):
        knee, ankle = chain(hip, kn, an, lengths["lKnee"], lengths["lAnkle"])
        elbow, wrist = chain(sh, el, wr, lengths["lElbow"], lengths["lWrist"])
        out[h_hip], out[h_kn], out[h_an] = (q + view * hips * sign for q in (pts[hip], knee, ankle))
        out[h_sh], out[h_el], out[h_wr] = (q + view * chest * sign for q in (pts[sh], elbow, wrist))
    return out


def read_keypoints(run, observed, smooth):
    """Keypoints for each box from tools/veo_keypoints.py (computed once per scene) and body height from them.
    If tools/veo_feet.py (RTMPose) is available, the leg points are merged with ViTPose and the foot points taken along.
    Returns (kp2d, body, foot2d)."""
    n, cam, cam_pos, obs = run.n, run.cam, run.cam_pos, observed.obs
    kp_path = Path(str(run.det_path) + ".keypoints.npz")
    if not kp_path.exists() or kp_path.stat().st_mtime < Path(run.det_path).stat().st_mtime:
        veo_keypoints.main(run.video, run.det_path, run.camera_path, out_path=str(kp_path))
    with np.load(kp_path) as archive:
        found = {name: archive[name] for name in archive.files}
    kit = observed.kit
    feet_path = Path(str(run.det_path) + ".feet.npz")
    feet = None
    if feet_path.exists() and feet_path.stat().st_mtime >= Path(run.det_path).stat().st_mtime:
        with np.load(feet_path) as archive:
            feet = archive["kp26"]
    kp2d = {key: np.full((n, 17, 3), np.nan) for key in smooth}
    foot2d = {key: np.full((n, 4, 3), np.nan) for key in smooth}
    foreign = 0
    for key in smooth:
        b = obs[key]
        for fi in np.flatnonzero(~np.isnan(b[:, 0])):
            row = found["index"][fi, int(b[fi, 0]), 0] + int(b[fi, 8])
            colour = int(found["colour"][row])
            if kit.get(key, -1) >= 0 and colour >= 0 and colour != kit[key]:
                foreign += 1
                continue
            kp2d[key][fi] = found["kp"][row]
            if feet is not None and (feet[row, :, 2] > 0).any():
                kp2d[key][fi] = foot_fit.merge_keypoints(found["kp"][row][None], feet[row][None])[0]
                foot2d[key][fi] = foot_fit.foot_points(feet[row][None])[0]
    # Body height from the keypoints: leg and trunk appear in the image at most as long as they are
    # (shorter when tilted into the depth). The measure is therefore a value somewhat above the middle of all frames, in metres at the player's location.
    body = {}
    for key, kp in kp2d.items():
        _, A = pose_fit.linearize(cam, obs[key][:, 0], obs[key][:, 5:7], run.video_frames)
        # image vector -> metres in the plane across the viewing direction (lateral, up); the lens images are tilted
        away = obs[key][:, 5:7] - cam_pos[:2]
        side = np.column_stack([away[:, 1], -away[:, 0]]) / np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 1e-9)
        M = np.stack([np.einsum("tij,tj->ti", A[:, :, :2], side), A[:, :, 2]], axis=2)
        ok = np.isfinite(M).all(axis=(1, 2))
        inverse = np.full((n, 2, 2), np.nan)
        inverse[ok] = np.linalg.inv(M[ok])

        def span(a, b):
            return np.linalg.norm(np.einsum("tij,tj->ti", inverse, a - b), axis=1)
        sure = (kp[:, 5:17, 2] >= 0.5).all(axis=1) & ok
        legs = (span(kp[:, 11, :2], kp[:, 13, :2]) + span(kp[:, 13, :2], kp[:, 15, :2]) + span(kp[:, 12, :2], kp[:, 14, :2]) + span(kp[:, 14, :2], kp[:, 16, :2])) / 2
        chain = (legs + span((kp[:, 5, :2] + kp[:, 6, :2]) / 2, (kp[:, 11, :2] + kp[:, 12, :2]) / 2))[sure]
        if len(chain) >= 40:
            body[key] = float(np.clip(np.percentile(chain, 60) / pose_limits.CHAIN_SHARE, 1.40, 1.95))
    print("Body height from the keypoints (m):", {f"{k[0]}-{k[1]}": round(v, 2) for k, v in sorted(body.items())}, flush=True)
    with_points = sum(int((~np.isnan(k[:, 0, 0])).sum()) for k in kp2d.values())
    print(f"Keypoints taken over for {with_points} boxes, {foreign} discarded (foreign shirt)", flush=True)
    if feet is not None:
        print(f"Foot points (RTMPose) taken over for {sum(int((~np.isnan(f[:, 0, 0])).sum()) for f in foot2d.values())} boxes", flush=True)
    return kp2d, body, foot2d


def search_without_box(run, observed, smooth):
    """Frames without a box in which the position is carried on: search the enlarged crop for a person in his own
    shirt (for players on the ground). This is expensive and is cached next to the detections.
    Returns (vkp, vbox): keypoints and box of the person found, per player."""
    n, size, obs, kit = run.n, run.size, observed.obs, observed.kit
    det_path, camera_path = run.det_path, run.camera_path
    stamp = [Path(x).stat().st_mtime for x in (det_path, camera_path) + (() if run.no_veo else (run.align_path,))] \
        + [float(observed.total_boxes), CACHE_VERSION, float(run.no_veo),
           float(zlib.crc32(repr(sorted(obs)).encode()))]   # player names: change with the shirt numbers read
    # per frame and lens: where each player is expected in the image (bottom edge of his box or Veo position)
    expected = [({}, {}) for _ in range(n)]
    for key, b in obs.items():
        for fi in np.flatnonzero(~np.isnan(b[:, 0])):
            wide = b[fi, 3] - b[fi, 1] > b[fi, 4] - b[fi, 2]
            expected[fi][int(b[fi, 0])][key] = ((b[fi, 1] + b[fi, 3]) / 2, (b[fi, 2] + b[fi, 4]) / 2 if wide else b[fi, 4])
    for key, v in smooth.items():
        for fi in np.flatnonzero(~np.isnan(v["virtual"][:, 0])):
            expected[fi][int(v["virtual"][fi, 0])][key] = tuple(v["virtual"][fi, 1:3])
    cache_path = Path(str(det_path) + (".virtual_own.npz" if run.no_veo else ".virtual.npz"))
    cached = np.load(cache_path) if cache_path.exists() else None
    if cached is not None and len(cached["stamp"]) == len(stamp) and np.allclose(cached["stamp"], stamp):
        split = lambda k: (k.split("|")[1], int(k.split("|")[2]))  # noqa: E731
        vkp = {split(k): cached[k] for k in cached.files if k.startswith("kp|")}
        vbox = {split(k): cached[k] for k in cached.files if k.startswith("vb|")}
        print(f"Search in frames without a box: result from {cache_path} reused", flush=True)
        return vkp, vbox
    from ultralytics import YOLO
    model = YOLO("models/yolo11x-pose.pt")
    vkp = {key: np.full((n, 17, 3), np.nan) for key in smooth}
    vbox = {key: np.full((n, 4), np.nan) for key in smooth}  # box of the person found
    cap = video_io.open_video(run.video)
    pending = []  # (key, frame, x0, y0, scale, crop, expectation)

    def flush():
        if not pending:
            return
        results = model.predict([p[5] for p in pending], imgsz=CROP_HEIGHT, conf=0.15, verbose=False)
        for (key, fi, x0, y0, s, img, expect), res in zip(pending, results):
            if res.keypoints is None or not len(res.boxes):
                continue
            # Only persons in the player's own shirt qualify, and only at the expected foot point, unless a
            # teammate is expected closer there. The reference point of wide boxes (lying) is the centre.
            all_kp = res.keypoints.data.cpu().numpy()
            mine = [c for c in range(len(all_kp)) if kit.get(key, -1) < 0 or torso_colour(img, all_kp[c], run.det.get("colourClusters")) == kit[key]]
            li, u, v, stand_px = expect
            box = res.boxes.xyxy.cpu().numpy() / s + [x0, y0, x0, y0]
            wide = (box[:, 2] - box[:, 0]) > (box[:, 3] - box[:, 1])
            anchor = np.column_stack([(box[:, 0] + box[:, 2]) / 2, np.where(wide, (box[:, 1] + box[:, 3]) / 2, box[:, 3])])
            dist = np.linalg.norm(anchor - [u, v], axis=1)
            rivals = np.array([q for other, q in expected[fi][int(li)].items() if other != key and kit.get(other) == kit.get(key)]).reshape(-1, 2)
            k = next((c for c in sorted(mine, key=lambda c: dist[c]) if dist[c] < 0.6 * stand_px
                      and (not len(rivals) or np.linalg.norm(rivals - anchor[c], axis=1).min() > dist[c])), None)
            if k is None:
                continue
            vbox[key][fi] = box[k]
            kp = all_kp[k]
            vkp[key][fi] = np.column_stack([kp[:, 0] / s + x0, kp[:, 1] / s + y0, kp[:, 2]])
        pending.clear()

    for fi in range(n):
        ok, image = cap.read()
        if not ok:
            break
        for key, s in smooth.items():
            li, u, v, stand_px = s["virtual"][fi]
            if s["have"][fi] or np.isnan(li):
                continue
            half, mid = 0.75 * stand_px, v - 0.3 * stand_px
            x0, x1 = int(max(0, u - half)), int(min(size[0], u + half))
            y0, y1 = int(max(0, mid - half)), int(min(size[1], mid + half))
            crop = image[int(li) * size[1] + y0:int(li) * size[1] + y1, x0:x1]
            if crop.shape[0] >= 12 and crop.shape[1] >= 12:
                scale = CROP_HEIGHT / crop.shape[0]
                pending.append((key, fi, x0, y0, scale, cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC), (li, u, v, stand_px)))
            if len(pending) >= 64:
                flush()
    flush()
    atomic_write.save_npz(cache_path, stamp=stamp, **{f"kp|{k[0]}|{k[1]}": v for k, v in vkp.items()}, **{f"vb|{k[0]}|{k[1]}": v for k, v in vbox.items()})
    return vkp, vbox


def gather_joints(run, observed, smooth) -> Joints:
    """Stage 3: keypoints from the boxes and, where there is no box, from the search in the crop."""
    kp2d, body, foot2d = read_keypoints(run, observed, smooth)
    vkp, vbox = search_without_box(run, observed, smooth)
    run.clock("Keypoints and search without a box")
    boxed = {key: ~np.isnan(k[:, 0, 0]) for key, k in kp2d.items()}  # frames with keypoints from a box of their own
    for key in smooth:
        there = ~np.isnan(vbox[key][:, 0])
        kp2d[key][there] = vkp[key][there]
    for key in smooth:   # foot points only where the keypoints also come from the own box
        foot2d[key][~boxed[key]] = np.nan
    return Joints(kp2d, boxed, body, vbox, foot2d)


def fill_gaps(run, observed, smooth, heights, joints: Joints) -> None:
    """Stage 4a: frames without a detector box: position from the box of the keypoint detection. Where that finds nothing either,
    the player counts as lying if he lay immediately before or after, was low on both sides and hardly moved in the gap
    (otherwise he is merely occluded). Changes smooth."""
    n, fps, cam, where, vbox, video_frames = run.n, run.fps, run.cam, observed.where, joints.vbox, run.video_frames
    for key, s in smooth.items():
        found = np.flatnonzero(~np.isnan(vbox[key][:, 0]))
        for li, lens in enumerate(run.lenses):
            idx = found[s["virtual"][found, 0] == li]
            if len(idx):
                box = vbox[key][idx]
                tall = np.empty(len(idx))
                for view, part in frame_camera.groups(cam, video_frames[idx]):
                    tall[part] = box_metres(view, lens, box[part])[:, 2]
                down, low = posture(tall, box[:, 2] - box[:, 0], box[:, 3] - box[:, 1], heights[key])
                s["down"][idx], s["low"][idx], s["lens"][idx] = down, low, li
                s["share"][idx] = tall * BOX_TO_BODY / heights[key]
        known = s["have"].copy()
        known[found] = True
        for a, b in segments(~known & ~np.isnan(s["virtual"][:, 0]), 1):
            near = s["down"][max(0, a - 20):a].any() or s["down"][b:b + 20].any()
            left = a == 0 or s["low"][max(0, a - 45):a].any()
            right = b == n or s["low"][b:b + 45].any()
            way = np.linalg.norm(where[b - 1][key] - where[a][key]) / max((b - a) / fps, 0.2)
            if near and left and right and way < 2.0:
                s["down"][a:b] = s["low"][a:b] = True
                s["lens"][a:b] = s["virtual"][a:b, 0]


def floor_poses(run, observed, smooth, heights, joints: Joints) -> dict:
    """Stage 4b: players on the ground. A ground phase is a contiguous piece in which the player is low and
    lies at least once: falling, lying, sitting up, getting up. In it the pose is read as a side view from the
    keypoints, steadied over time, gaps are held. Sets smooth[key]["floor"].
    Returns: player -> array (frames, 17, 3) H36M joints, NaN outside the ground phases or where nothing was detected."""
    n, where, obs = run.n, observed.where, observed.obs
    kp2d, vbox = joints.kp2d, joints.vbox
    floor = {}
    for key, s in smooth.items():
        s["floor"] = np.zeros(n, bool)
        for a, b in segments(s["low"], 1):
            # only real lying counts (at least MIN_DOWN consecutive frames), and the phase extends at most
            # AROUND frames before and after: that is how long falling and getting up take
            for c, e in segments(s["down"][a:b], MIN_DOWN):
                s["floor"][max(a, a + c - AROUND):min(b, a + e + AROUND)] = True
        if not s["floor"].any():
            continue
        widths = pose_limits.bone_lengths(heights[key])
        g = np.full((n, 17, 3), np.nan)
        for a, b in segments(s["floor"], 1):
            usable = [fi for fi in range(a, b) if key in where[fi] and not np.isnan(kp2d[key][fi, 0, 2])]
            # Which side of the body is at the back cannot be seen from one viewing angle. Assumption: the side
            # whose joints are detected worse over the ground phase.
            sides = np.array([kp2d[key][fi, :, 2] for fi in usable]).reshape(-1, 17)
            left_far = bool(len(sides) and sides[:, [5, 7, 9, 11, 13, 15]].mean() < sides[:, [6, 8, 10, 12, 14, 16]].mean())
            for fi in usable:
                lens, view = run.lenses[int(s["lens"][fi])], run.at(fi)
                pose = side_pose(kp2d[key][fi], lens, view, where[fi][key], widths, left_far)
                if pose is None:
                    continue
                # The pose must not reach higher than the box it comes from (otherwise the
                # keypoints belong to a standing neighbour).
                box = obs[key][fi, 1:5] if s["have"][fi] else vbox[key][fi]
                if pose[:, 2].max() <= box_metres(view, lens, box)[0, 2] * 1.35 + 0.15:
                    g[fi] = pose
        found = int((~np.isnan(g[:, 0, 0])).sum())
        for j in range(17):
            for a in range(3):
                g[:, j, a] = running_median(g[:, j, a], 5)
        g = hold(g, HOLD)
        g[~s["floor"]] = np.nan
        floor[key] = g
        print(f"{key[0]}-{key[1]}: ground phase over {int(s['floor'].sum())} frames ({int(s['down'].sum())} lying), joints detected in {found}", flush=True)
    return floor
