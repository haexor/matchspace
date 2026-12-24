#!/usr/bin/env python3
"""Texture from sharp photos instead of the video frames: lay back, front and side views of a player (image AI, tools/photo_ai.py) onto the avatar.

Each photo shows the player straight from behind or from the front, sharp and without perspective. The avatar mesh in the rest pose (tools/avatar_mesh.py)
is laid into the photo via keypoints in the photo (models/yolo11x-pose.pt: shoulders, hips, knees, ankles; plus the crown height of the person mask):
vertically piece by piece linear, the width per level from the distance of the left/right joints. Each texel of torso, head, thighs and calves reads
its colour at the place where it lies in the photo (only inside the person mask), unchanged: no averaging, no colour matching to the video, no
blending with the video texture. Each texel takes the photo that sees it most frontally; only in a narrow seam (SEAM) of two almost equally frontal photos is it
blended. Only texels that no photo sees (for example the chest if there is only a back photo) stay from the video texture.
Arms: The avatar stands in a T pose, the arms in the photo hang down; each arm bone is rotated and scaled in the image plane from the T position to the direction of the pose points (shoulder, elbow, wrist).
The mapping of the avatar onto a photo is in tools/photo_mapping.py, what the model paints instead of the photo (face, neck, ear, garments) in tools/tile_repair.py;
this file composes the parts from the photos, writes the scene and holds the command line.

Usage:
    .venv/bin/python tools/looks_from_photo.py SCENE_DIR MESH.pkl --output OUTPUT_DIR (--player own-5 [--back PHOTO.png] [--front PHOTO.png] [--left PHOTO.png] [--right PHOTO.png] | --ai-dir AI_DIR) [--debug PREFIX]
SCENE_DIR: scene with an already computed and cleaned texture (looks.png at 4× size, tools/looks_clean.py --keep-print).
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import avatar_mesh  # noqa: E402
import looks_surface  # noqa: E402
import looks_texture  # noqa: E402
from photo_mapping import (ARMS, BACK_CELL, BACK_HALF, FACE, UnusablePhoto, back_patch, fit, inner_mask, project, project_arm, skin_like,  # noqa: E402
                           skin_reference, snap_inside)
from tile_repair import fill_holes_median, garment_cleanup, inpaint_wrapped, model_face, model_neck, paint_ear, remove_ear_specks  # noqa: E402

SEAM = 0.08                # seam between two photos: this much frontality (cos) of leeway in which they are blended
FRONTAL_BIAS = 0.25        # front/back photos depict more accurately than the side photos: they keep priority far towards the side (otherwise patches at the seam)
HEAD_SIDE_NZ = 0.2         # head: side photos only for the lateral strip (ears, temples); in the face they put eyes and nose offset next to it (two noses, four eyes)
TORSO_MIN_FACING = 0.3      # torso from the front/back photo only where the surface faces the photo (cos)
TORSO_FILL = "inpaint"       # torso gaps (covered by the arm): "inpaint" (smooth gradient from the edge) or "median"
INPAINT_FLAG = cv2.INPAINT_TELEA
EAR_ZONE = ((0.066, 1.55, 1.745), (0.052, 1.55, 1.715))      # m: ear region on the head as cut-outs (distance from the median plane from, height from to; rest pose); eyes and brows lie within 0.05 and above 1.715 m respectively
EAR_MESH_X, EAR_MESH_Y = 0.075, (1.64, 1.73)      # m: ear mesh (distance from the median plane from, height from to; rest pose)
BACK_LIFT = 0.085          # m: centre of the back patch above the midpoint between shoulder and hip
BACK_COLUMNS = 8      # cells per row in backs.png
CHEEK_X, CHEEK_Y, CHEEK_Z = (0.035, 0.065), (1.62, 1.69), 0.03      # m: cheek in front of the ear (distance from the median plane, height, z from; front of the head only), skin colour for the mesh ear
HEAD_NECK_T = 0.1          # head axis: up to here it is the neck base
CROWN_T = 0.92             # head axis: from here it is the crown
NECK_T = 1.22              # torso axis: from here the torso is only neck (skin)
FILL_MIN_COVERAGE = 0.6    # from this share of the texels of a part coming from photos, the rest are filled from the neighbours (otherwise the video remains)
GARMENT_SEGMENTS = ("torso", "thigh_l", "thigh_r", "calf_l", "calf_r")
PARTS = ("torso", "head", "thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r") + tuple(ARMS)


def ear_zone(px, py, ok, shape):
    """Texels of the ear region (EAR_ZONE) on the head: bool (h, w). `px` and `py` are the distance from the median plane and the height of the texel points (rest pose), `ok` marks the texels that have mesh."""
    return (ok & np.any([(px > x0) & (py > y0) & (py < y1) for x0, y0, y1 in EAR_ZONE], axis=0)).reshape(shape)


def migrate_layout(atlas, looks, f):
    """Bring the head region of the tiles to the target region (looks_surface.SEGMENTS) if the scene still has the old, smaller one: The head region is copied upscaled for all players
    to the new place (the face occupies twice as many pixels in the larger tile), the scene gets the new region in the meta.
    -> (atlas, meta). If the scene already has the new layout, both come back unchanged."""
    want = next(tuple(v * f for v in seg.rect) for seg in looks_surface.SEGMENTS if seg.name == "head")
    segs = [dict(s) for s in looks["segments"]]
    head = next(s for s in segs if s["name"] == "head")
    if tuple(head["rect"]) == want:
        return atlas, looks
    ox, oy, ow, oh = head["rect"]
    nx, ny, nw, nh = want
    tile, cols = looks["tile"], looks["columns"]
    out = atlas.copy()
    for k in range(atlas.shape[0] // tile * cols):
        ty, tx = (k // cols) * tile, (k % cols) * tile
        if ty + tile > atlas.shape[0]:
            break
        old = atlas[ty + oy:ty + oy + oh, tx + ox:tx + ox + ow]
        out[ty + ny:ty + ny + nh, tx + nx:tx + nx + nw] = cv2.resize(old, (nw, nh), interpolation=cv2.INTER_CUBIC)
    head["rect"] = list(want)
    return out, {**looks, "segments": segs}



def photo_candidate(name, fm, image, P, N, ok, index, t_axis, J, skin):
    """The texels of the part `name` as one photo reads them: (rank of the texel (frontality, front/back photo preferred), colour, valid) over all texels of the part; None if the photo
    gives no arm (pose points uncertain). `P`, `N` points and normals of the texels in the rest pose, `ok` the texels with mesh, `index` their tile numbers, `t_axis` their position along the axis."""
    facing = np.where(ok, np.nan_to_num(N) @ FACE[fm["view"]], -9.0)       # camera front: +z, back: −z, left: +x, right: −x
    if name in ARMS:
        got = project_arm(fm, name, np.nan_to_num(P), J)
        if got is None:
            return None
        u, v = got
    else:
        u, v = project(fm, np.nan_to_num(P))
    H, W = fm["mask"].shape
    inside = ok & (u >= 1) & (u < W - 2) & (v >= 1) & (v < H - 2)
    # Thin parts (arms, legs, feet) and side views: The person mask fills gaps (between arm and body, between the legs), where grass or shirt stands.
    # Texels at the edge therefore read the nearest point inside the person without grass colour (snap_inside).
    snap_mode = name in ARMS or bool(fm.get("side")) or name.startswith(("thigh", "calf", "foot"))
    su, sv = u, v
    valid = inside.copy()
    if snap_mode:
        key = "snap13" if name in ARMS else "snap5"
        if key not in fm:
            fm[key] = snap_inside(inner_mask(fm, image, 13 if name in ARMS else 5))
        sy_, sx_, _ = fm[key]
        iu, iv = u[inside].astype(int), v[inside].astype(int)
        su, sv = u.copy(), v.copy()
        su[inside], sv[inside] = sx_[iv, iu], sy_[iv, iu]
    else:
        on_person = np.zeros(len(index), bool)
        on_person[inside] = inner_mask(fm, image, 5, 3)[v[inside].astype(int), u[inside].astype(int)]
        valid &= on_person
        if name == "torso":
            # Neck rows: the neck is narrower than the shoulder width to which the mapping still scales there; the texels land next to the neck (grass).
            # They read the nearest body point without grass colour.
            neck = inside & (np.nan_to_num(P[:, 1]) > J["neck_01"][1] - 0.04)
            if neck.any():
                if "snap5" not in fm:
                    fm["snap5"] = snap_inside(inner_mask(fm, image))
                sy_, sx_, _ = fm["snap5"]
                iu, iv = u[neck].astype(int), v[neck].astype(int)
                if su is u:
                    su, sv = u.copy(), v.copy()
                su[neck], sv[neck] = sx_[iv, iu], sy_[iv, iu]
                valid |= neck
    skin_rows = None      # neck = skin: these texels read the nearest pixel with skin hue (not collar, hair or grass)
    if skin is not None and name == "torso":
        skin_rows = inside & (t_axis > NECK_T)
    elif skin is not None and name == "head":
        skin_rows = inside & (t_axis < 0.22)
    if skin_rows is not None and skin_rows.any():
        if "snap_skin" not in fm:
            like = skin_like(image, inner_mask(fm, image), skin)
            fm["snap_skin"] = snap_inside(like) if like.any() else None
        if fm["snap_skin"] is not None:
            sy_, sx_, _ = fm["snap_skin"]
            iu, iv = u[skin_rows].astype(int), v[skin_rows].astype(int)
            if su is u:
                su, sv = u.copy(), v.copy()
            su[skin_rows], sv[skin_rows] = sx_[iv, iu], sy_[iv, iu]
            valid |= skin_rows
    if name == "head" and fm.get("side"):
        valid &= np.abs(np.nan_to_num(N[:, 2])) < HEAD_SIDE_NZ
    if name == "head" and not fm.get("side"):      # mesh ear: only from the side photos (front/back photo stretch the hair behind it as dark ribs across the back of the ear)
        valid &= ~(ok & (np.abs(np.nan_to_num(P[:, 0])) > EAR_MESH_X) & (np.nan_to_num(P[:, 1]) > EAR_MESH_Y[0]) & (np.nan_to_num(P[:, 1]) < EAR_MESH_Y[1]))
    neck_ok = np.zeros(len(index), bool) if skin_rows is None else (skin_rows & valid)      # neck tube: its sides too read the skin from the front/back photo (otherwise gaps, filled from the shirt: jagged ring)
    if name == "torso" and fm.get("side"):      # neck and collar only from the front/back photo: the side photos do not depict the neck accurately enough (jagged ring at the seam)
        valid &= np.nan_to_num(P[:, 1]) <= J["neck_01"][1] - 0.01
    if name == "torso":      # the hanging arm (and the hand) covers the side of the torso: this photo sees no torso there
        covered = np.zeros(len(index), bool)
        covered[inside] = fm["arm_mask"][v[inside].astype(int), u[inside].astype(int)]
        valid &= ~covered
    if name == "torso" and not fm.get("side"):      # torso edge in the front/back photo: the mapping narrowly misses there (arm, grass), the texels would be light/distorted
        valid &= (facing >= TORSO_MIN_FACING) | neck_ok
    if name not in ARMS:     # only texels that the photo sees (not from behind: otherwise the shirt number would land on the chest); arms are a tube in one colour, they read their photo completely
        valid &= (facing >= 0.0) | neck_ok
    colour = np.zeros((len(index), 3), np.float32)
    colour[valid] = looks_texture.sample(image, np.c_[su[valid], sv[valid]] + 0.5)
    rank = facing + (0.0 if fm.get("side") else FRONTAL_BIAS)
    return np.where(valid, rank, -9.0), colour, valid


def compose_part(seg, mesh, cell, fits, images, skin, skin_lab, skin_bgr):
    """New tile of the body part `seg` (looks_surface.Segment) of one player from his photos: each texel reads the most frontal photo, gaps and the parts the model supplies are painted over.
    `cell` is the player's tile of the atlas (the video texture, for texels that no photo sees), `fits` and `images` the mapping and the pixels per view, `skin` the skin colour in Lab, `skin_lab`
    the same as float32 and `skin_bgr` in BGR (all None without a face in any photo). -> (tile (h, w, 3) uint8, share of the texels from photos); None if no photo sees the part."""
    name, (x, y, w, h), trange = seg.name, seg.rect, seg.t
    tile = cell.shape[0]
    J = mesh.joints()
    rows, cols_ = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    t_axis = (trange[0] + (rows + 0.5) / h * (trange[1] - trange[0])).ravel()
    index = ((y + rows) * tile + x + cols_).ravel()
    P, N = mesh.rest_points(index)
    ok = ~np.isnan(P[:, 0])
    base = cell[y:y + h, x:x + w].reshape(-1, 3).astype(np.float32)
    cands = []                      # per photo: (rank of the texel (frontality, front/back photo preferred), colour, valid)
    arm_view = next((v for v in ("front", "back") if v in fits and not fits[v].get("side")), None)   # arms from ONE photo: otherwise spikes at the seam (sleeve length differs)
    for view, fm in fits.items():
        if name in ARMS and view != arm_view:
            continue
        cand = photo_candidate(name, fm, images[view], P, N, ok, index, t_axis, J, skin)
        if cand is not None:
            cands.append(cand)
    if not cands:
        return None
    # Each texel reads its photo unchanged: the most frontal one. Only in a narrow seam (two photos almost equally frontal) is it blended; no video texture, no colour matching.
    F = np.stack([c[0] for c in cands])
    best = F.max(axis=0)
    wgt = np.clip((F - (best - SEAM)) / SEAM, 0, 1) ** 2 * (F > -9.0)
    total = wgt.sum(axis=0)
    acc = sum(wgt[i][:, None] * cands[i][1] for i in range(len(cands)))
    has = total > 0
    coverage = float(has[ok].mean()) if ok.any() else 0.0
    # Texels that no photo sees: with good coverage (all views present) filled from the neighbouring texels of the photos; only with hardly any photos (for example only a back photo) does the video texture remain
    new = np.where(has[:, None], acc / np.maximum(total, 1e-9)[:, None], base)
    tile_new = np.clip(new, 0, 255).astype(np.uint8).reshape(h, w, 3)
    if name == "torso" and TORSO_FILL == "median":
        tile_new = fill_holes_median(tile_new, (ok & ~has).reshape(h, w), ok.reshape(h, w))
    if name == "head":      # crown (the last rows): in the photo close to the edge of the person mask, where sky shows between the hairs; continue the hair row below it
        tile_new[int(CROWN_T * h):] = tile_new[int(CROWN_T * h) - 1]
        tile_new[:int(HEAD_NECK_T * h)] = tile_new[int(HEAD_NECK_T * h)]      # neck base at the head: continue the row above it (there the shirt showed through as a jagged ring)
        px, py = np.abs(np.nan_to_num(P[:, 0])), np.nan_to_num(P[:, 1])
        tile_new = remove_ear_specks(tile_new, ear_zone(px, py, ok, (h, w)))
    if coverage >= FILL_MIN_COVERAGE:
        hole = (ok & ~has).reshape(h, w).astype(np.uint8)
        if hole.any():
            tile_new = inpaint_wrapped(tile_new, hole, 9 if name == "torso" else 4, INPAINT_FLAG)
    # Texels without mesh (seam of the tile, not drawn but read when filtering): fill from the neighbours (the seam runs around the tile)
    gap = (~ok).reshape(h, w).astype(np.uint8)
    if gap.any():
        tile_new = inpaint_wrapped(tile_new, gap, 3)
    if name == "head":      # face and mesh ear last (the gap fill before would have filled them with the hair colour of the neighbours)
        px, py = np.abs(np.nan_to_num(P[:, 0])), np.nan_to_num(P[:, 1])
        ear_mesh = ok & (px > EAR_MESH_X) & (py > EAR_MESH_Y[0]) & (py < EAR_MESH_Y[1])
        cheek = ok & (px > CHEEK_X[0]) & (px < CHEEK_X[1]) & (py > CHEEK_Y[0]) & (py < CHEEK_Y[1]) & (np.nan_to_num(P[:, 2]) > CHEEK_Z) & has
        face_colour = skin_bgr if skin_bgr is not None else (np.median(tile_new[cheek.reshape(h, w)], axis=0) if cheek.sum() >= 8 else None)
        if face_colour is not None:
            tile_new = model_face(tile_new, (h, w), P, ok, face_colour)
        tile_new = paint_ear(tile_new, ear_mesh.reshape(h, w), cheek.reshape(h, w))
        tile_new = remove_ear_specks(tile_new, ear_zone(px, py, ok, (h, w)))      # remnants (single dark points at the ear rim) after painting
    if name in GARMENT_SEGMENTS and skin_bgr is not None and mesh.wear is not None:
        wear = mesh.texel_wear(index)
        tile_new = garment_cleanup(tile_new, wear, ok, P, skin_lab, skin_bgr)
    if name == "torso" and skin_bgr is not None:      # neck last, for the same reason
        tile_new = model_neck(tile_new, P, skin_bgr, ok, J["neck_01"])
    return tile_new, coverage


def write_scene(scene_dir, out_dir, meta, out, fits, images, J, k, player, photos, skin_bgr):
    """Write the scene with the new atlas `out`: the other files of the source scene are copied, the back patch of the back photo goes into backs.png, the meta gets skin colour, back patch and the photos used.
    `k` is the number of the player in the tile order, `photos` the photo files per view, `J` the joints of the rest pose."""
    looks = meta["looks"]
    out_dir.mkdir(parents=True, exist_ok=True)
    if scene_dir.resolve() != out_dir.resolve():      # the same folder: a further player of all_players
        for item in scene_dir.iterdir():
            if item.is_dir():
                shutil.copytree(item, out_dir / item.name, dirs_exist_ok=True)
            elif item.name != "looks.png":
                shutil.copy2(item, out_dir / item.name)
    cv2.imwrite(str(out_dir / "looks.png"), out)
    back = fits.get("back")
    if back is not None and not back.get("side"):
        yc = float((J["upperarm_l"][1] + J["upperarm_r"][1]) / 2 + J["pelvis"][1]) / 2 + BACK_LIFT      # (shoulder height + hip) / 2 plus lift (the number sits higher than the middle of the back)
        backs_path = scene_dir / "backs.png"
        sheet = cv2.imread(str(backs_path), cv2.IMREAD_UNCHANGED) if backs_path.exists() else None
        rows_needed = (len(looks["players"]) + BACK_COLUMNS - 1) // BACK_COLUMNS
        if sheet is None or sheet.shape[0] < rows_needed * BACK_CELL:
            sheet = np.zeros((rows_needed * BACK_CELL, BACK_COLUMNS * BACK_CELL, 4), np.uint8)
        patch = back_patch(back, images["back"], yc)
        by, bx = (k // BACK_COLUMNS) * BACK_CELL, (k % BACK_COLUMNS) * BACK_CELL
        sheet[by:by + BACK_CELL, bx:bx + BACK_CELL, :3] = patch
        sheet[by:by + BACK_CELL, bx:bx + BACK_CELL, 3] = 255
        cv2.imwrite(str(out_dir / "backs.png"), sheet)
        bp = meta["looks"].setdefault("backPatch", {"file": "backs.png", "cell": BACK_CELL, "columns": BACK_COLUMNS, "half": BACK_HALF, "players": {}})
        bp["y"] = round(yc, 4)
        bp["players"][player] = k
    if skin_bgr is not None:
        meta["looks"].setdefault("skin", {})[player] = [int(v) for v in np.clip(skin_bgr[::-1], 0, 255)]      # skin colour (RGB): tools/kit_player.py uses it to tell skin from base layer and glove
    meta["looks"]["faceFromModel"] = True      # the viewer draws the face (eyes, brows, nose, mouth) with the model; the photo supplies skin tone, hair, ears
    meta["looks"].setdefault("fromPhoto", {})[player] = {v: Path(p).name for v, p in photos.items()}
    atomic_write.write_json(out_dir / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)


def debug_overlay(debug, fits, images, segments, mesh, J, cell, out_cell):
    """Debug pictures: per view the photo with the mapped texels of torso (yellow), arms (orange) and the other parts (magenta) as dots (`{debug}_{view}_overlay.png`), and the tile of the player before and after
    next to each other (`{debug}_atlas.png`). `cell` and `out_cell` are the tile of the player in the source and in the new atlas."""
    tile = cell.shape[0]
    for view, fm in fits.items():
        img = images[view].astype(np.uint8).copy()
        for seg in segments:
            name, (x, y, w, h) = seg.name, seg.rect
            if name not in PARTS:
                continue
            rows, cols_ = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
            P, N = mesh.rest_points(((y + rows) * tile + x + cols_).ravel())
            ok = ~np.isnan(P[:, 0]) & (np.nan_to_num(N) @ FACE[fm["view"]] > 0.5)
            if name in ARMS and fm.get("side"):
                continue
            got = project_arm(fm, name, np.nan_to_num(P), J) if name in ARMS else project(fm, np.nan_to_num(P))
            if got is None:
                continue
            u, v = got
            for uu, vv in zip(u[ok][::5], v[ok][::5]):
                cv2.circle(img, (int(uu), int(vv)), 2, (0, 255, 255) if name == "torso" else (0, 128, 255) if name in ARMS else (255, 0, 255), -1)
        cv2.imwrite(f"{debug}_{view}_overlay.png", cv2.resize(img, None, fx=0.5, fy=0.5))
    cv2.imwrite(f"{debug}_atlas.png", np.hstack([cell, out_cell]))


def main(scene_dir, player, photos, mesh_path, out_dir, debug=None):
    scene_dir, out_dir = Path(scene_dir), Path(out_dir)
    meta = json.loads((scene_dir / "meta.json").read_text())
    looks = meta["looks"]
    atlas = cv2.imread(str(scene_dir / "looks.png"))
    cols, tile = looks["columns"], looks["tile"]
    k = looks["players"][player]
    f = tile // looks_surface.TILE
    atlas, looks = migrate_layout(atlas, looks, f)       # scenes with the old head region (small tile) get the large one
    meta["looks"] = looks
    segments = [looks_surface.Segment(s["name"], tuple(s["rect"]), tuple(s["t"])) for s in looks["segments"]]
    mesh = avatar_mesh.AvatarMesh(mesh_path, segments, tile)
    J = mesh.joints()
    ty, tx = (k // cols) * tile, (k % cols) * tile
    fits = {v: fit(mesh, str(p), v) for v, p in photos.items()}
    images = {v: cv2.imread(str(p)).astype(np.float32) for v, p in photos.items()}
    skin = skin_reference(fits, images)
    skin_lab = None if skin is None else np.asarray(skin, np.float32)
    skin_bgr = None if skin is None else cv2.cvtColor(np.uint8([[np.clip(skin, 0, 255)]]), cv2.COLOR_LAB2BGR)[0, 0].astype(np.float32)      # skin tone of the player (nose, cheek in the photo)
    cell = atlas[ty:ty + tile, tx:tx + tile]
    out = atlas.copy()
    stats = {}
    for seg in segments:
        if seg.name not in PARTS:
            continue
        done = compose_part(seg, mesh, cell, fits, images, skin, skin_lab, skin_bgr)
        if done is None:
            continue
        x, y, w, h = seg.rect
        out[ty + y:ty + y + h, tx + x:tx + x + w], stats[seg.name] = done      # new tile, share of the texels from photos
    print("Share of texels from photos per part:", {a: round(c, 2) for a, c in stats.items()})
    write_scene(scene_dir, out_dir, meta, out, fits, images, J, k, player, photos, skin_bgr)
    print(f"-> {out_dir}")
    if debug:
        debug_overlay(debug, fits, images, segments, mesh, J, cell, out[ty:ty + tile, tx:tx + tile])


def all_players(scene_dir, ai_dir, mesh_path, out_dir):
    """Lay all players for whom tools/photo_ai.py has produced views (AI_DIR/index.json) one after another into the same output scene."""
    index = json.loads((Path(ai_dir) / "index.json").read_text())
    known = json.loads((Path(scene_dir) / "meta.json").read_text())["looks"]["players"]
    src = scene_dir
    skipped = []
    for player, views in index.items():
        photos = {v: Path(ai_dir) / player / f"{v}.png" for v in ("back", "front", "left", "right") if views.get(v, {}).get("ok")}
        if not photos or player not in known:
            continue
        print(f"== {player}: {', '.join(photos)}", flush=True)
        try:
            main(src, player, photos, mesh_path, out_dir)
            src = out_dir
        except UnusablePhoto as err:   # one unusable photo must not stop the others
            print(f"   skipped: {err}")
            skipped.append(player)
    if skipped:
        print(f"{len(skipped)} players keep the video texture (photo unusable): {', '.join(skipped)}")
    return skipped


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("mesh")
    ap.add_argument("--player")
    ap.add_argument("--ai-dir", help="folder from tools/photo_ai.py: take over all players in it (instead of --player/--back/--front)")
    ap.add_argument("--back")
    ap.add_argument("--front")
    ap.add_argument("--left")
    ap.add_argument("--right")
    ap.add_argument("--output", required=True)
    ap.add_argument("--debug")
    a = ap.parse_args()
    if a.ai_dir:
        all_players(a.scene, a.ai_dir, a.mesh, a.output)
        sys.exit(0)
    photos = {v: p for v, p in (("back", a.back), ("front", a.front), ("left", a.left), ("right", a.right)) if p}
    if not (a.player and photos):
        sys.exit("give --player and at least --back or --front (or --ai-dir AI_DIR).")
    main(a.scene, a.player, photos, a.mesh, a.output, a.debug)
