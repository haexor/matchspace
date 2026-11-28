"""Observing a scene frame by frame for the video texture (used by tools/veo_looks.py, tools/looks_eval.py, tools/photo_candidates.py, tools/team_text.py).

`load_scene` gathers camera, players with keypoints and the other figures; `frames` runs through the video once; `observe` places the
body surface of the players into the camera image of a frame (depth buffer from all figures) and returns colours and weights per
visible spot; `fit_yaw` and `best_yaw` search the rotation of the torso per frame, `shifts` the offset to the detected keypoints.
"""
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import check_motion  # noqa: E402
import avatar_mesh  # noqa: E402
import veo_camera  # noqa: E402
import video_io  # noqa: E402
from looks_surface import COCO_JOINT, COCO_ORDER, SEGMENTS, TILE, anchor_weights, grid, surface  # noqa: E402
from looks_texture import ENOUGH, grass, sample  # noqa: E402

MIN_CONF = 0.5
MAX_SHIFT = 10.0         # pixels: a larger offset to the keypoints counts as a mismatch, the frame does not count
JOINT_SHIFT = 6.0        # pixels: how far a single keypoint may deviate from the mean offset
PURE = 90.0              # colour distance to the empty pitch from which a pixel counts as pure (full weight)
OCCLUDE = 0.06           # m: how far behind the frontmost surface a spot may lie


def running(values, half=2):
    """Running median over time (axis 0), NaN does not count."""
    out = np.full_like(values, np.nan)
    for f in range(len(values)):
        win = values[max(0, f - half):f + half + 1]
        ok = ~np.isnan(win[..., 0])
        cnt = ok.sum(axis=0)
        med = np.nanmedian(np.where(ok[..., None], win, np.nan), axis=0) if ok.any() else out[f]
        out[f] = np.where((cnt >= 2)[..., None], med, values[f])
    return out


def shifts(cam, kp, lens, J, n):
    """Offset (T, 13, 2) per frame and keypoint between detection and computed skeleton, in the lens of the detection.
    Uncertain or deviating points take the median of the frame; NaN = frame unusable."""
    T = len(kp)
    out = np.full((T, len(COCO_ORDER), 2), np.nan)
    joints = [n[COCO_JOINT[c]] for c in COCO_ORDER]
    for li, lens_name in enumerate(veo_camera.LENSES):
        frames = np.flatnonzero(lens == li)
        if not len(frames):
            continue
        uv = veo_camera.project(cam, lens_name, J[frames][:, joints].reshape(-1, 3)).reshape(len(frames), len(joints), 2)
        diff = kp[frames][:, COCO_ORDER, :2] - uv
        good = (np.nan_to_num(kp[frames][:, COCO_ORDER, 2]) >= MIN_CONF) & ~np.isnan(diff[..., 0])
        for k, f in enumerate(frames):
            if good[k].sum() < 4:
                continue
            med = np.median(diff[k][good[k]], axis=0)
            if np.linalg.norm(med) > MAX_SHIFT:
                continue
            ok = good[k] & (np.linalg.norm(diff[k] - med, axis=1) < JOINT_SHIFT)
            out[f] = np.where(ok[:, None], diff[k], med)
    return running(out)


def load_scene(video, det_path, camera_path, background_path, scene_dir, mesh_path=None):
    """Everything a pass over the frames of the scene needs: camera, players with keypoints in the video (they
    get a texture) and all other figures (they only occlude), joints in world coordinates."""
    scene_dir = Path(scene_dir)
    cam = veo_camera.load(camera_path)
    det = json.loads(Path(det_path).read_text())
    meta, _, pos, present, (joints, names, slots, _) = check_motion.load(scene_dir)
    own_tracking = bool(meta.get("source", {}).get("ownTracking"))   # scene without Veo (tools/veo_scene.py with "-")
    views = np.load(f"{det_path}.players{'_own' if own_tracking else ''}.npz")
    n = {name: i for i, name in enumerate(names)}
    entities = meta["entities"]
    W, H = cam["lensSize"]
    cells = grid()
    players, others = [], []
    for slot, entity in enumerate(slots):
        e = entities[entity]
        here = present[:, entity]
        if not here.any():
            continue
        world = joints[:, slot].astype(float).copy()
        world[..., :2] += pos[:, entity, None, :2]
        world[~here] = np.nan
        legs = np.linalg.norm(world[:, n["lHip"]] - world[:, n["lKnee"]], axis=-1) + np.linalg.norm(world[:, n["lKnee"]] - world[:, n["lAnkle"]], axis=-1)
        height = float(np.nanmedian(legs)) / 0.5   # leg (hip to ankle) is roughly half the body height
        if f"{e['id']}.kp" not in views:
            others.append({"world": world, "height": height, "here": here})
            continue
        kp, lens, down = views[f"{e['id']}.kp"], views[f"{e['id']}.lens"], views[f"{e['id']}.down"]
        lens = np.where(np.isnan(lens), -1, lens).astype(int)
        shift = shifts(cam, kp, lens, world, n)
        usable = here & ~np.isnan(shift[:, 0, 0]) & ~down
        players.append({"id": e["id"], "entity": entity, "team": e["team"], "group": e["team"] + ("-gk" if e.get("role") == "goalkeeper" else ""),
                        "world": world, "height": height, "lens": lens, "shift": shift, "usable": usable})
    return {"video": video, "cam": cam, "det": det, "meta": meta, "present": present, "n": n, "W": W, "H": H,
            "total": meta["frames"], "ratio": det["fps"] / meta["fps"],
            "background": cv2.imread(str(background_path)).astype(np.float32),
            "cells": cells, "index": np.concatenate([c["index"] for c in cells]), "anchor": anchor_weights(cells),
            "segment": np.concatenate([np.full(len(c["t"]), s) for s, c in enumerate(cells)]),
            "players": players, "others": others,
            "mesh": avatar_mesh.AvatarMesh(mesh_path, SEGMENTS, TILE) if mesh_path else None}


def frames(sc):
    """The frames of the scene (number f of the motion data, video frame), once from start to end."""
    cap = video_io.open_video(sc["video"])
    frame_no, image = -1, None
    for f in range(sc["total"]):
        want = min(int(round(f * sc["ratio"])), len(sc["det"]["frames"]) - 1)
        while frame_no < want:
            ok, image = cap.read()
            frame_no += 1
            if not ok:
                break
        if image is None:
            break
        yield f, image
    cap.release()


YAW_SPAN = np.deg2rad(40.0)    # how far the torso may be rotated per frame relative to the estimate from the keypoints
YAW_STEP = np.deg2rad(8.0)
YAW_PRIOR = 4.0                # colour distance that a rotation by the whole span costs (damping for an unclear frame)
YAW_ERR_CAP = 80.0             # single deviations count at most this much (occlusion, grass at the edge)
YAW_MIN_TEXELS = 150


def best_yaw(sc, f, image, a, fit):
    """Rotation of the torso of player a in frame f (rad) at which the colours of the torso texels in the image best match the reference.
    `fit` = (colours (P, tile², 3), seen (P, tile²)). The pose from the keypoints is off by 20 to 30° for rotations,
    which is as much as the back print is wide. Computes the torso only: grid with YAW_STEP, then fine search."""
    p, n, cam, H = sc["players"][a], sc["n"], sc["cam"], sc["H"]
    li = int(p["lens"][f])
    if li < 0:   # no keypoint reference in this frame: pose stays
        return 0.0
    lens_name = veo_camera.LENSES[li]
    lens_image = image[li * H:(li + 1) * H]
    torso = sc["cells"][0]
    texel = torso["index"]
    ref, seen = fit[0][a][texel], fit[1][a][texel]
    if seen.sum() < YAW_MIN_TEXELS:
        return 0.0
    J, height = p["world"][f][None], np.array([p["height"]])
    centre = cam["lenses"][lens_name]["centre"]
    shift = sc["anchor"][:len(texel)] @ p["shift"][f]

    def cost(d):
        pts, nrm = surface(J, n, height, sc["cells"][:1], np.array([d]))
        view = centre - pts[0]
        dist = np.linalg.norm(view, axis=-1)
        facing = (nrm[0] * view).sum(-1) / dist
        uv = veo_camera.project(cam, lens_name, pts[0]) + shift
        ok = seen & (facing > 0.3) & (uv[:, 0] >= 1) & (uv[:, 0] < sc["W"] - 2) & (uv[:, 1] >= 1) & (uv[:, 1] < H - 2)
        if ok.sum() < YAW_MIN_TEXELS:
            return np.inf
        err = np.minimum(np.linalg.norm(sample(lens_image, uv[ok]) - ref[ok], axis=1), YAW_ERR_CAP)
        return float((err * facing[ok]).sum() / facing[ok].sum()) + YAW_PRIOR * (d / YAW_SPAN) ** 2

    grid_ = np.arange(-YAW_SPAN, YAW_SPAN + 1e-9, YAW_STEP)
    costs = [cost(d) for d in grid_]
    d = float(grid_[int(np.argmin(costs))])
    if not np.isfinite(min(costs)):
        return 0.0
    fine = [d - YAW_STEP / 2, d + YAW_STEP / 2]
    fc = [cost(x) for x in fine]
    return float(([d] + fine)[int(np.argmin([min(costs)] + fc))])


def fit_yaw(sc, rounds=2, began=None):
    """Rotation of the torso per frame and player: {(f, player): rad}. Round 0 averages the frames as usual; in each further round the
    rotation at which the torso best matches the mean so far is searched per frame, and the mean is rebuilt with it (it gets sharper in the process)."""
    players, index = sc["players"], sc["index"]
    P, size = len(players), len(players) * TILE * TILE
    table, ref = {}, None
    for r in range(rounds + 1):
        sums, wsum = np.zeros((size, 3)), np.zeros(size)
        new = {}
        for f, image in frames(sc):
            fit = None if r == 0 else (ref[0].reshape(P, TILE * TILE, 3), ref[1].reshape(P, TILE * TILE))
            for o in observe(sc, f, image, yaw=new, fit=fit):
                texel = o["player"] * TILE * TILE + index[o["cell"]]
                w = o["weight"] * (1.0 if r == 0 else (np.linalg.norm(o["colour"] - ref[0][texel], axis=1) < 80.0))
                for ch in range(3):
                    sums[:, ch] += np.bincount(texel, w * o["colour"][:, ch], minlength=size)
                wsum += np.bincount(texel, w, minlength=size)
        ref = (sums / np.maximum(wsum, 1e-9)[:, None], wsum >= ENOUGH)
        table = new
        if r:
            d = np.degrees(np.array(list(table.values())))
            print(f"  Rotation round {r}: mean {d.mean():+.1f}°, spread {d.std():.1f}°, in absolute value over 20°: {np.mean(np.abs(d) > 20):.0%}"
                  + (f" [{time.time() - began:.0f} s]" if began else ""), flush=True)
    return table


def observe(sc, f, image, only=None, yaw=None, fit=None):
    """What frame f reveals about the surface of the players: per player (only `only`, otherwise all with a usable orientation)
    the visible spots ("cell" = index in the order of grid()), their pixels uv, colours and weights.
    All figures in the frame may occlude, including those whose colours do not count in this frame.
    `yaw`: table {(f, player): rotation of the torso (rad)} from fit_yaw; with `fit` (reference colours, seen) it is determined for this frame first."""
    players, others, n, cells, index, anchor = sc["players"], sc["others"], sc["n"], sc["cells"], sc["index"], sc["anchor"]
    cam, W, H, background = sc["cam"], sc["W"], sc["H"], sc["background"]
    N = len(index)
    active = [k for k, p in enumerate(players) if p["usable"][f]]
    if not active:
        return []
    cover = [players[k] for k, p in enumerate(players) if p["world"][f, 0, 0] == p["world"][f, 0, 0] and not p["usable"][f]]
    cover += [o for o in others if o["here"][f]]
    bodies = [players[k] for k in active] + cover
    J = np.stack([b["world"][f] for b in bodies])
    heights = np.array([b["height"] for b in bodies])
    mesh = sc.get("mesh")
    turn = np.zeros(len(bodies))
    for k, a in enumerate(active):
        if fit is not None and (only is None or players[a]["id"] in only):
            yaw[(f, a)] = best_yaw(sc, f, image, a, fit)
        turn[k] = yaw.get((f, a), 0.0) if yaw is not None else 0.0
    pts, nrm = surface(J, n, heights, cells, turn if turn.any() else None)
    if mesh is not None:   # surface of the viewer mesh instead of the cylinders, where the viewer draws the figure (tools/avatar_mesh.py)
        for k, b in enumerate(bodies):
            got = mesh.points(f, b["id"], index) if "id" in b else None
            if got is not None:
                ok = ~np.isnan(got[0][:, 0])
                pts[k][ok], nrm[k][ok] = got[0][ok], got[1][ok]
    out = []
    for li, lens_name in enumerate(veo_camera.LENSES):
        lens_image = image[li * H:(li + 1) * H]
        lens_bg = background[li * H:(li + 1) * H]
        centre = cam["lenses"][lens_name]["centre"]
        view = centre - pts
        dist = np.linalg.norm(view, axis=-1)
        facing = (nrm * view).sum(-1) / dist
        uv = veo_camera.project(cam, lens_name, pts.reshape(-1, 3)).reshape(len(bodies), N, 2)
        uv_raw = uv.copy()   # without offset to the detected keypoints (for measurements)
        for k, b in enumerate(bodies):
            if "shift" in b and b["lens"][f] == li and not np.isnan(b["shift"][f, 0, 0]):
                uv[k] += anchor @ b["shift"][f]
        inside = (facing > 0.15) & (uv[..., 0] >= 1) & (uv[..., 0] < W - 2) & (uv[..., 1] >= 1) & (uv[..., 1] < H - 2)
        if not inside.any():
            continue
        # depth buffer from all visible surfaces (2 × 2 pixels per spot)
        depth = np.full((H, W), np.inf, np.float32)
        ui, vi, di = uv[..., 0][inside].astype(int), uv[..., 1][inside].astype(int), dist[inside]
        for du in (0, 1):
            for dv in (0, 1):
                np.minimum.at(depth, (np.minimum(vi + dv, H - 1), np.minimum(ui + du, W - 1)), di)
        for k, a in enumerate(active):
            if only is not None and players[a]["id"] not in only:
                continue
            m = inside[k]
            if not m.any():
                continue
            q = uv[k][m]
            front = dist[k][m] <= depth[q[:, 1].astype(int), q[:, 0].astype(int)] + OCCLUDE
            q = q[front]
            if not len(q):
                continue
            colour = sample(lens_image, q)
            empty, apart = grass(colour, lens_bg, q)
            # Weight: seen frontally, resolution (pixels per metre), no grass colour. Arms and legs are only a few
            # pixels wide, many pixels mix body and grass; the more clearly a point stands out from the empty pitch,
            # the purer it shows the body and the more it counts.
            scale = 1.0 / dist[k][m][front]
            w = (facing[k][m][front] - 0.1) * scale * 20.0 * ~empty * np.minimum(apart / PURE, 1.0) ** 2
            out.append({"player": a, "lens": li, "cell": np.flatnonzero(m)[front], "uv": q, "colour": colour, "weight": w,
                        "facing": facing[k][m][front], "dist": dist[k][m][front], "image": lens_image,
                        "uv_raw": uv_raw[k][m][front]})
    return out
