#!/usr/bin/env python3
"""Real appearance of each player from the video: one texture for shirt, shorts, socks, boots, skin and hair.

Every point of the body surface has a fixed place in a tile (128 × 128 texels) per player. The
surface is split into body parts (torso, head, upper and lower arms, thighs and calves, feet); in
each part the position along the axis (t) and the angle around it (0 = front, +90° = left) count.

For every frame of the scene each spot is placed into the calibrated camera image with the computed pose.
It is visible if it faces the camera and no body (its own or another) lies in front of it
(depth buffer from all players). So that grass does not end up in the shirt, each body part is shifted per frame by the
offset to its detected keypoints, and pixels that look like the empty pitch
(including grass in the shadow of a player) do not count. Averaging runs over all frames in two passes (the second without outliers; with --alignment each further pass shifts each
body part per frame onto the mean so far, with --quality the nearest, most frontal frames count more per spot);
as the player turns, the back fills in gradually too. What was never seen comes from the
mirrored side, then (torso, shorts, socks only) from the team mean at that spot, otherwise from the mean of the player's row (goalkeeper and referee on their own).
Players who were not visible in the video carry the mean tile of their team.

Limits: players are roughly 50 to 120 pixels tall in the video, the texture is correspondingly coarse; faces and
shirt numbers cannot be made out. Light and shadow of the match day are baked into the colours.

Usage (after tools/veo_scene.py, which writes DETECTIONS.json.players.npz):
    .venv/bin/python tools/veo_looks.py SCENEVIDEO DETECTIONS.json CAMERA.json BACKGROUND.png SCENE_DIR [CHECK_IMAGE.jpg] [--quality P] [--alignment N] [--mask] [--views N]

Writes SCENE_DIR/looks.png and the "looks" entry in meta.json. web/app/lib/scene/avatar.js computes the same coordinates
for every point of the body model from the rest pose and reads the colour there.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
from looks_observe import fit_yaw, frames, load_scene, observe  # noqa: E402
from looks_surface import COLUMNS, FOOT_LIFT, HEAD_SHARE, SEGMENTS, TILE  # noqa: E402
from looks_texture import ENOUGH, OUTLIER, VIEW_DEPTH, align, sample, view_texture  # noqa: E402
from person_masks import frame_masks, in_mask, segmenter  # noqa: E402


def accumulate_views(sc, yaw, masks, views, view_depth, began):
    """View texture (view_texture): one contiguous frame per body part and view. Returns colour (players × tile², 3) and seen weight (players × tile²)."""
    players, index = sc["players"], sc["index"]
    P = len(players)
    model = segmenter() if masks else None
    store = [{k: [] for k in ("texel", "colour", "weight", "quality", "obs")} for _ in range(P)]
    for f, image in frames(sc):
        observed = observe(sc, f, image, yaw=yaw)
        entries = frame_masks(model, observed) if masks else [None] * len(observed)
        for o, entry in zip(observed, entries):
            st = store[o["player"]]
            n = len(st["obs"])
            st["texel"].append(index[o["cell"]].astype(np.int64))
            st["colour"].append(o["colour"].astype(np.float32))
            st["weight"].append((o["weight"] * in_mask(entry, o["uv"])).astype(np.float64))
            st["quality"].append((o["facing"] / o["dist"]).astype(np.float64))
            st["obs"].append(np.full(len(o["cell"]), n, np.int64))
    mean_rows, wplain_rows = [], []
    for a in range(P):
        st = store[a]
        if not st["obs"]:
            mean_rows.append(np.zeros((TILE * TILE, 3)))
            wplain_rows.append(np.zeros(TILE * TILE))
            continue
        cat = {k: np.concatenate(v) for k, v in st.items()}
        tex, seen = view_texture(cat["texel"], cat["colour"], cat["weight"], cat["quality"], cat["obs"], len(st["obs"]), sectors=views, depth=view_depth)
        mean_rows.append(tex)
        wplain_rows.append(seen)
    mean, wplain = np.concatenate(mean_rows), np.concatenate(wplain_rows)
    print(f"  [{time.time() - began:.0f} s] views", flush=True)
    return mean, wplain


def accumulate_mean(sc, yaw, masks, quality_power, align_rounds, began):
    """Weighted mean over all frames. Returns colour (players × tile², 3) and seen weight (players × tile²)."""
    players, index = sc["players"], sc["index"]
    P = len(players)
    # Pass 1: simple weighted mean (and the best quality per spot). Then `align_rounds` passes in which each body part
    # is shifted per frame onto the mean so far, outliers drop out and near, frontal frames count more.
    size = P * TILE * TILE
    mean, wplain, best = None, None, np.zeros(size)
    model, mask_cache = (segmenter() if masks else None), {}
    for rnd in range(1 + max(align_rounds, 1)):
        sums, wq, wp = np.zeros((size, 3)), np.zeros(size), np.zeros(size)
        for f, image in frames(sc):
            observed = observe(sc, f, image, yaw=yaw)
            if masks and rnd == 0:   # compute person masks once per frame and player and keep them for the further passes
                for o, entry in zip(observed, frame_masks(model, observed)):
                    mask_cache[(f, o["player"], o["lens"])] = entry
            for o in observed:
                texel = o["player"] * TILE * TILE + index[o["cell"]]
                colour, w = o["colour"], o["weight"]
                if masks:
                    w = w * in_mask(mask_cache[(f, o["player"], o["lens"])], o["uv"])
                q = o["facing"] / o["dist"]
                if rnd == 0:
                    np.maximum.at(best, texel, q)
                else:
                    if align_rounds:
                        shift = align(o["image"], o["uv"], sc["segment"][o["cell"]], w, mean[texel], wplain[texel] >= ENOUGH)
                        colour = sample(o["image"], o["uv"] + shift)
                    w = w * (np.linalg.norm(colour - mean[texel], axis=1) < OUTLIER)
                wg = w * np.minimum(q / np.maximum(best[texel], 1e-9), 1.0) ** quality_power if rnd else w
                for ch in range(3):
                    sums[:, ch] += np.bincount(texel, wg * colour[:, ch], minlength=size)
                wq += np.bincount(texel, wg, minlength=size)
                wp += np.bincount(texel, w, minlength=size)   # "seen" does not depend on the quality
        mean, wplain = sums / np.maximum(wq, 1e-9)[:, None], wp
        print(f"  [{time.time() - began:.0f} s] pass {rnd + 1}", flush=True)
    return mean, wplain


def fill_unseen(players, colour, weight, seen):
    """Fill gaps: mirrored side, team mean for shirt/shorts/socks, otherwise mean of the player's row.
    Returns the filled colours (players + team tiles, tile², 3) and the tile of the team mean per team."""
    P = len(players)
    mirror = np.arange(TILE * TILE)
    for seg in SEGMENTS:
        name = seg.name
        x, y, w, h = seg.rect
        other = name[:-1] + ("r" if name.endswith("_l") else "l") if name[-2:] in ("_l", "_r") else name
        ox, oy = next(s.rect[:2] for s in SEGMENTS if s.name == other)
        rows, cols = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        mirror[((y + rows) * TILE + x + cols).ravel()] = ((oy + rows) * TILE + ox + (w - 1 - cols)).ravel()
    filled = colour.copy()
    have = seen.copy()
    take = ~have & seen[:, mirror]
    filled[take] = colour[:, mirror][take]
    have |= take
    groups = {}
    for k, p in enumerate(players):
        groups.setdefault(p["group"], []).append(k)
    kit = np.zeros(TILE * TILE, bool)
    for seg in SEGMENTS:
        name = seg.name
        x, y, w, h = seg.rect
        if name == "torso" or name.split("_")[0] in ("thigh", "calf"):
            kit[(np.arange(y, y + h)[:, None] * TILE + np.arange(x, x + w)[None, :]).ravel()] = True
    team_tiles, extra, extra_have = {}, [], []
    for group, members in groups.items():
        wsum = weight[members].sum(axis=0)
        gmean = (colour[members] * weight[members][..., None]).sum(axis=0) / np.maximum(wsum, 1e-9)[:, None]
        gseen = (seen[members].sum(axis=0) >= 1)
        for k in members:
            take = ~have[k] & gseen & kit   # only shirt, shorts, socks from the team mean; arms (base layer, gloves), head and feet differ per player
            filled[k][take] = gmean[take]
            have[k] |= take
        if not group.endswith("-gk") and len(members) >= 2:   # tile for players of the team who were not visible in the video
            team_tiles[group] = P + len(extra)
            extra.append(gmean)
            extra_have.append(gseen.copy())
    filled = np.concatenate([filled, np.array(extra).reshape(-1, TILE * TILE, 3)])
    have = np.concatenate([have, np.array(extra_have, bool).reshape(-1, TILE * TILE)])   # bool also without a team tile, else "~" below fails
    for k in range(len(filled)):
        for seg in SEGMENTS:
            x, y, w, h = seg.rect
            block = (np.arange(y, y + h)[:, None] * TILE + np.arange(x, x + w)[None, :])
            for row in block:
                ok = have[k][row]
                if ok.any() and not ok.all():
                    filled[k][row[~ok]] = filled[k][row[ok]].mean(axis=0)
                    have[k][row[~ok]] = True
            ok = have[k][block.ravel()]
            if not ok.all():
                fill = filled[k][block.ravel()[ok]].mean(axis=0) if ok.any() else np.array([128.0, 128.0, 128.0])
                filled[k][block.ravel()[~ok]] = fill
    return filled, team_tiles


def write_looks(scene_dir, players, filled, team_tiles, seen, used, began):
    """Write the atlas looks.png and the "looks" entry of meta.json. Returns the atlas."""
    rows_needed = -(-len(filled) // COLUMNS)
    atlas = np.zeros((rows_needed * TILE, COLUMNS * TILE, 3), np.uint8)
    for k in range(len(filled)):
        tile = np.clip(filled[k], 0, 255).reshape(TILE, TILE, 3).astype(np.uint8)
        atlas[(k // COLUMNS) * TILE:(k // COLUMNS + 1) * TILE, (k % COLUMNS) * TILE:(k % COLUMNS + 1) * TILE] = tile
    cv2.imwrite(str(scene_dir / "looks.png"), atlas)
    meta_path = scene_dir / "meta.json"
    full = json.loads(meta_path.read_text())
    full["looks"] = {
        "file": "looks.png", "tile": TILE, "columns": COLUMNS,
        "players": {p["id"]: k for k, p in enumerate(players)},
        "teams": team_tiles,
        "segments": [{"name": seg.name, "rect": list(seg.rect), "t": list(seg.t)} for seg in SEGMENTS],
        "headShare": HEAD_SHARE, "footLift": FOOT_LIFT,
        "seen": {p["id"]: round(float(seen[k][used].mean()), 2) for k, p in enumerate(players)},
        "source": "Colours per player from the video (tools/veo_looks.py): body surface placed into the camera image with the "
                  "computed pose, averaged over all frames; spots never seen come from the opposite side, for shirt/shorts/socks "
                  "from the team and otherwise from the player's own row.",
    }
    atomic_write.write_json(meta_path, full, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"-> {scene_dir / 'looks.png'} ({atlas.shape[1]} × {atlas.shape[0]}), {time.time() - began:.0f} s")
    return atlas


def main(video, det_path, camera_path, background_path, scene_dir, check_path=None, quality_power=0.0, align_rounds=0, masks=False, views=0, turn=0, mesh_path=None, view_depth=VIEW_DEPTH):
    began = time.time()
    scene_dir = Path(scene_dir)
    sc = load_scene(video, det_path, camera_path, background_path, scene_dir, mesh_path)
    players, index = sc["players"], sc["index"]
    present = sc["present"]
    P = len(players)
    print(f"{P} players with keypoints in the video; frames with usable orientation: "
          f"{sum(int(p['usable'].sum()) for p in players)} of {sum(int(present[:, p['entity']].sum()) for p in players)}", flush=True)

    yaw = fit_yaw(sc, turn, began) if turn else None   # rotation of the torso per frame (None = pose from the keypoints)

    if views:
        mean, wplain = accumulate_views(sc, yaw, masks, views, view_depth, began)
    else:
        mean, wplain = accumulate_mean(sc, yaw, masks, quality_power, align_rounds, began)

    weight = wplain.reshape(P, TILE * TILE)
    colour = mean.reshape(P, TILE * TILE, 3)
    seen = weight >= ENOUGH
    used = np.zeros(TILE * TILE, bool)
    used[index] = True
    print("Seen share of the surface per player:", {p["id"]: round(float(seen[k][used].mean()), 2) for k, p in enumerate(players)}, flush=True)

    filled, team_tiles = fill_unseen(players, colour, weight, seen)
    atlas = write_looks(scene_dir, players, filled, team_tiles, seen, used, began)
    if check_path:
        atomic_write.save_npz(f"{check_path}.npz", weight=weight, colour=colour, ids=[p["id"] for p in players])
        big = cv2.resize(atlas, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        for k, p in enumerate(players):
            cv2.putText(big, p["id"], ((k % COLUMNS) * TILE * 3 + 4, (k // COLUMNS) * TILE * 3 + 370), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.imwrite(str(check_path), big)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("video", "detections", "camera", "background", "scene"):
        ap.add_argument(name)
    ap.add_argument("check_image", nargs="?", help="write check image (jpg) and raw data (.npz)")
    ap.add_argument("--quality", type=float, default=0.0, metavar="P",
                    help="quality weight: per spot the nearest, most frontal frames count (quality / best quality of the spot) to the power P; 0 = simple mean (default). "
                         "Larger = sharper but grainier (measured: 6 brings edges and grain, 2 to 3 are milder)")
    ap.add_argument("--mask", action="store_true",
                    help="count only pixels that lie in the person mask of the player (models/yolo11x-seg.pt, computed once per frame and player): "
                         "in a duel many spots lie on the opponent and stain the texture (red patches on the green player)")
    ap.add_argument("--views", type=int, default=0, metavar="N",
                    help="texture from contiguous frames per view instead of the mean of all frames: N angle ranges per body part (4 recommended), "
                         "each from the frame with the best quality (near, frontal). Sharper: digits and lettering become legible. 0 = mean (default)")
    ap.add_argument("--alignment", type=int, default=0, metavar="N",
                    help="N passes in which each body part is shifted per frame onto the mean so far (each pass takes about one more run over the frames); 0 = keypoints only (default)")
    ap.add_argument("--rotation", type=int, default=0, metavar="N",
                    help="N rounds in which, per frame, the rotation of the torso about its axis (up to ±40°) at which it best matches the mean is searched; "
                         "the pose from the keypoints is off there by 15 to 30°. 0 = pose unchanged (default)")
    ap.add_argument("--mesh", metavar="PKL", help="surface of the viewer mesh (tools/avatar_bake.py) instead of the simplified cylinders: the video frames are placed on the same "
                    "points at which the viewer reads the texture")
    ap.add_argument("--depth", type=int, default=VIEW_DEPTH, metavar="N",
                    help="with --views: this many frames per body part and view fill gaps of the best frame (1 = only the best frame, gaps from the mean)")
    a = ap.parse_args()
    main(a.video, a.detections, a.camera, a.background, a.scene, a.check_image, quality_power=a.quality, align_rounds=a.alignment, masks=a.mask, views=a.views, turn=a.rotation, mesh_path=a.mesh, view_depth=a.depth)
