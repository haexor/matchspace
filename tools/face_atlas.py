#!/usr/bin/env python3
"""Face of each player from the image-AI front view (tools/photo_ai.py) on the template figure (tools/template_build.py): stage 2 of the face.

    .venv/bin/python tools/face_atlas.py SCENE_DIR [--ai-dir AI_DIR] [--closeups CLOSEUPS.json] [--template ...glb] [--debug DIR]

Template: its head is rasterised from the front (orthographic, skin texture and a simple light), MediaPipe Face Landmarker
(models/face_landmarker.task) finds the 468 face points on it, and each point gets the texture coordinate of its pixel. Player: the head
of the front view is cut out (person mask, tools/hair_style.py), the same points are found there. The triangulation of the points carries
every pixel of the face area of the skin texture to its place in the front view, which is sampled there (bilinear; colours unchanged, no
averaging with the video). A mask limits it to the face: the face oval with a soft edge, fading out towards the hairline (the fringe of the
view must not be painted on the forehead). Skin colour of the face (median of the cheeks), so that the viewer tints the rest of the skin
to match the face.

Broadcast scenes (feature 032, variant B): with --closeups the face of a player's owner-confirmed close-up link (the most frontal, large
face of the linked sightings, tools/closeups.py) is the source instead of the image-AI view: the landmarker runs on the head crop, the
same warp carries it onto the texture, source "closeup-video".

Writes SCENE_DIR/faces/<player>.png (RGBA, the face area of the texture) and looks.face.<player> = { file, version (content hash of the
image, the viewer asks for file?v=version), rect [u0, v0, u1, v1] (texture coordinates of the image), skin [r, g, b], landmarks,
source: "ai-front", reason } into SCENE_DIR/meta.json; without a usable face: file null and the reason. The images show minors: they stay
with the scene data (git-ignored).
"""
import argparse
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "models" / "face_landmarker.task"
TEMPLATE = ROOT / "web" / "models" / "player" / "template-youth-14-male.glb"
RENDER = 768                # px of the front rendering of the template head
HEAD = 0.30                 # m below the crown that the rendering covers (and its width)
CROP = 512                  # px of the head crop of the front view given to the landmarker
LIGHT = np.array([0.3, 0.35, 1.0]) / np.linalg.norm([0.3, 0.35, 1.0])
# The face oval of MediaPipe's face mesh (indices of its 468 points), in order around the face
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
             172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
BROWS = [105, 334]          # upper edge of the eyebrows
CHEEKS = [50, 280]          # middle of the cheeks: skin colour of the face
TOP = 10                    # top of the forehead
FADE = (0.0, 0.22)          # share of the way from the brows up to the top of the forehead: the face is full below the first, gone above the second
                            # (the views often have the fringe down to the brows and its shadow above them; neither belongs on the forehead)
FEATHER = 0.08              # soft edge of the mask, share of the face width
MIN_FACE = 40               # px: smaller faces in the front view are not used


class NoFace(Exception):
    """The front view has no usable face; the message is the reason written to the scene."""


# ---------------------------------------------------------------- template: GLB, front rendering, landmarks in texture coordinates

def glb(path):
    """JSON and binary chunk of a GLB file."""
    raw = Path(path).read_bytes()
    length, _ = struct.unpack_from("<II", raw, 12)
    gltf = json.loads(raw[20:20 + length])
    off = 20 + length
    blen, _ = struct.unpack_from("<II", raw, off)
    return gltf, raw[off + 8:off + 8 + blen]


def accessor(gltf, binary, index):
    a = gltf["accessors"][index]
    view = gltf["bufferViews"][a["bufferView"]]
    dtype = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}[a["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = view.get("byteStride", 0)
    if stride and stride != width * np.dtype(dtype).itemsize:
        rows = np.frombuffer(binary, np.uint8, count=stride * a["count"], offset=start).reshape(a["count"], stride)
        return rows[:, :width * np.dtype(dtype).itemsize].copy().view(dtype).reshape(a["count"], width)
    return np.frombuffer(binary, dtype, count=a["count"] * width, offset=start).reshape(a["count"], width).copy()


def mesh(gltf, binary, name):
    """Positions, normals, texture coordinates, triangles and texture (RGB array) of a mesh node of the figure."""
    from PIL import Image
    node = next(n for n in gltf["nodes"] if n.get("name") == name and "mesh" in n)
    prim = gltf["meshes"][node["mesh"]]["primitives"][0]
    att = prim["attributes"]
    material = gltf["materials"][prim["material"]]
    texture = gltf["textures"][material["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    source = texture.get("source", texture.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
    view = gltf["bufferViews"][gltf["images"][source]["bufferView"]]
    image = np.asarray(Image.open(io.BytesIO(binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]])).convert("RGB"))
    return (accessor(gltf, binary, att["POSITION"]), accessor(gltf, binary, att["NORMAL"]), accessor(gltf, binary, att["TEXCOORD_0"]),
            accessor(gltf, binary, prim["indices"]).reshape(-1, 3), image)


def rasterise(parts, region, size):
    """Orthographic front view (+z towards the camera, y up) of mesh parts [(pos, nrm, uv, tri, texture, has_uv)] over region (x0, y0, x1, y1)
    in metres: colour image (lit texture) and texture coordinates per pixel (NaN where no part with texture coordinates is seen)."""
    x0, y0, x1, y1 = region
    scale = size / (x1 - x0)
    colour = np.zeros((size, size, 3), np.float32)
    uvs = np.full((size, size, 2), np.nan, np.float32)
    depth = np.full((size, size), -np.inf, np.float32)
    for pos, nrm, uv, tri, image, has_uv in parts:
        px = np.stack([(pos[:, 0] - x0) * scale, (y1 - pos[:, 1]) * scale], axis=1)
        h, w = image.shape[:2]
        for t in tri:
            a, b, c = px[t]
            if min(a[1], b[1], c[1]) >= size or max(a[1], b[1], c[1]) < 0 or min(a[0], b[0], c[0]) >= size or max(a[0], b[0], c[0]) < 0:
                continue
            det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(det) < 1e-9:
                continue
            xs = np.arange(max(int(min(a[0], b[0], c[0])), 0), min(int(max(a[0], b[0], c[0])) + 1, size))
            ys = np.arange(max(int(min(a[1], b[1], c[1])), 0), min(int(max(a[1], b[1], c[1])) + 1, size))
            if not len(xs) or not len(ys):
                continue
            gx, gy = np.meshgrid(xs + 0.5, ys + 0.5)
            l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / ((b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]))
            l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / ((b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]))
            l3 = 1 - l1 - l2
            inside = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
            if not inside.any():
                continue
            z = l1 * pos[t[0], 2] + l2 * pos[t[1], 2] + l3 * pos[t[2], 2]
            iy, ix = gy[inside].astype(int), gx[inside].astype(int)
            near = z[inside] > depth[iy, ix]
            if not near.any():
                continue
            iy, ix = iy[near], ix[near]
            w1, w2, w3 = l1[inside][near], l2[inside][near], l3[inside][near]
            depth[iy, ix] = z[inside][near]
            tuv = w1[:, None] * uv[t[0]] + w2[:, None] * uv[t[1]] + w3[:, None] * uv[t[2]]
            n = w1[:, None] * nrm[t[0]] + w2[:, None] * nrm[t[1]] + w3[:, None] * nrm[t[2]]
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            texel = image[np.clip((tuv[:, 1] * h).astype(int), 0, h - 1), np.clip((tuv[:, 0] * w).astype(int), 0, w - 1)]
            colour[iy, ix] = texel * (0.4 + 0.6 * np.clip(n @ LIGHT, 0, 1))[:, None]
            uvs[iy, ix] = tuv if has_uv else np.nan
    return np.clip(colour, 0, 255).astype(np.uint8), uvs


def template_face(path, landmarker):
    """Face points of the template in texture coordinates (468 × 2, NaN where a point lies on the eyeball) and the texture size."""
    gltf, binary = glb(path)
    body = mesh(gltf, binary, "Body")
    eyes = mesh(gltf, binary, "Eyes")
    pos = body[0]
    crown = pos[:, 1].max()
    head = pos[:, 1] > crown - HEAD
    region = (-HEAD / 2, crown - HEAD, HEAD / 2, crown)
    keep = head[body[3]].all(axis=1)
    parts = [(pos, body[1], body[2], body[3][keep], body[4], True), (*eyes, False)]
    image, uvs = rasterise(parts, region, RENDER)
    points = landmarks(landmarker, image)
    if points is None:
        raise RuntimeError("no face found on the front rendering of the template")
    iy = np.clip(points[:, 1].astype(int), 0, RENDER - 1)
    ix = np.clip(points[:, 0].astype(int), 0, RENDER - 1)
    return uvs[iy, ix][:468], body[4].shape[1::-1], image, points


# ---------------------------------------------------------------- player: head crop and landmarks of the front view

def make_landmarker(model=MODEL):
    from mediapipe.tasks.python import BaseOptions, vision
    return vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model)), num_faces=1))


def landmarks(landmarker, rgb):
    """Face points (n × 2, pixels) of an RGB image, or None."""
    import mediapipe as mp
    found = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not found.face_landmarks:
        return None
    h, w = rgb.shape[:2]
    return np.array([[q.x * w, q.y * h] for q in found.face_landmarks[0]], np.float32)


def head_crop(image, rows):
    """Square crop around the head of a front view (rows from tools/hair_style.head_rows): the crop (CROP px), and the mapping back as
    (offset, scale): original = offset + crop / scale."""
    top, neck, cx, _ = rows
    h = neck - top
    pad = int(h) + 1
    big = cv2.copyMakeBorder(image, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    half = 0.9 * h
    x0, y0 = int(cx - half) + pad, int(top + 0.55 * h - half) + pad
    side = int(2 * half)
    crop = cv2.resize(big[y0:y0 + side, x0:x0 + side], (CROP, CROP), interpolation=cv2.INTER_CUBIC)
    return crop, (np.array([x0 - pad, y0 - pad], np.float32), CROP / side)


def player_face(landmarker, segmenter, image):
    """Face points of a front view (468 × 2, pixels of the image)."""
    import hair_style
    try:
        rows = hair_style.head_rows(hair_style.person_mask(segmenter, image))
    except hair_style.UnclearHair as err:
        raise NoFace(str(err)) from err
    crop, (offset, scale) = head_crop(image, rows)
    points = landmarks(landmarker, cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
    if points is None:
        raise NoFace("no face found in the front view")
    points = offset + points[:468] / scale
    if np.ptp(points[:, 0]) < MIN_FACE:
        raise NoFace(f"face only {np.ptp(points[:, 0]):.0f} px wide")
    return points


# ---------------------------------------------------------------- warp and mask

def warp_face(source, src_points, dst_points, size):
    """Face area of the texture from a front view. src_points: face points in the view (pixels), dst_points: the same points in texture
    pixels (NaN rows are left out), size: (width, height) of the texture. Returns the RGBA crop (the source colours, sampled bilinearly,
    alpha = mask) and its rectangle (x0, y0, x1, y1) in texture pixels."""
    from scipy.spatial import Delaunay
    ok = ~np.isnan(dst_points).any(axis=1)
    dst, src = dst_points[ok], src_points[ok]
    oval = np.array([dst_points[i] for i in FACE_OVAL if ok[i]], np.float32)
    x0, y0 = np.floor(oval.min(axis=0)).astype(int) - 2
    x1, y1 = np.ceil(oval.max(axis=0)).astype(int) + 3
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size[0]), min(y1, size[1])
    gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    grid = np.stack([gx.ravel(), gy.ravel()], axis=1)
    tri = Delaunay(dst)
    simplex = tri.find_simplex(grid)
    inside = simplex >= 0
    transform = tri.transform[simplex[inside]]
    bary2 = np.einsum("nij,nj->ni", transform[:, :2], grid[inside] - transform[:, 2])
    bary = np.concatenate([bary2, 1 - bary2.sum(axis=1, keepdims=True)], axis=1)
    corners = tri.simplices[simplex[inside]]
    mapped = np.full((len(grid), 2), -1.0, np.float32)
    mapped[inside] = np.einsum("ni,nij->nj", bary, src[corners])
    h, w = y1 - y0, x1 - x0
    mx, my = mapped[:, 0].reshape(h, w), mapped[:, 1].reshape(h, w)
    rgb = cv2.remap(source, mx - 0.5, my - 0.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    # mask: face oval, soft edge, fading out above the brows towards the hairline (in the view's own heights)
    mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(mask, [np.round(oval - [x0, y0]).astype(np.int32)], 255)
    width = np.ptp(oval[:, 0])
    radius = max(1, int(FEATHER * width))
    mask = cv2.erode(mask, np.ones((3, 3), np.uint8), iterations=radius)
    mask = cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), radius / 1.5)
    brow = src_points[BROWS, 1].mean()
    top = src_points[TOP, 1]
    share = (brow - my) / max(brow - top, 1e-6)              # 0 at the brows, 1 at the top of the forehead (heights of the view)
    fade = np.clip((FADE[1] - share) / (FADE[1] - FADE[0]), 0, 1)
    alpha = mask * np.where(share > 0, fade, 1.0) * (mx >= 0)
    rgba = np.dstack([rgb, np.clip(alpha * 255, 0, 255).astype(np.uint8)])
    return rgba, (int(x0), int(y0), int(x1), int(y1))


def skin_colour(image, points):
    """Skin colour of the face of a front view (BGR image): median of the cheeks, RGB."""
    width = np.ptp(points[:, 0])
    r = max(2, int(0.06 * width))
    pixels = []
    for i in CHEEKS:
        x, y = np.round(points[i]).astype(int)
        pixels.append(image[max(y - r, 0):y + r, max(x - r, 0):x + r].reshape(-1, 3))
    return [int(v) for v in np.median(np.concatenate(pixels), axis=0)[::-1]]


# ---------------------------------------------------------------- command line

def write_face_image(scene, player, png):
    """Writes the encoded face image of a player to SCENE/faces/<player>.png (atomically) and returns (that path relative to the scene,
    content version). The image is rewritten at the same path and its rectangle may change: the version (first 12 hex digits of the
    SHA-256 of the PNG) tells the viewer's cache a changed image from an unchanged one."""
    name = f"faces/{player}.png"
    atomic_write.write_bytes(Path(scene) / name, png)
    return name, hashlib.sha256(png).hexdigest()[:12]


def closeup_faces(closeups, scene):
    """Close-up face crop per player of a scene (feature 032, variant B): from the owner-confirmed links of closeups.json
    (tools/closeups.py, tools/closeup_link.py) the face of the linked sightings that is most frontal and large. Returns {player: path}."""
    items = {i["id"]: i for i in closeups.get("items", [])}
    out = {}
    for link in closeups.get("links", []):
        if link.get("scene") != scene or not link.get("confirmed"):
            continue
        faces = [items[i]["face"] for i in link.get("items", []) if i in items and items[i].get("face")]
        if faces:
            best = max(faces, key=lambda f: f["frontal"] * min(f["widthPx"] / 200, 1.0))
            out[link["player"]] = best["crop"]
    return out


def crop_face(landmarker, image):
    """Face points (468 × 2, pixels of the image) of a head crop from a close-up: the landmarker sees the crop at CROP px; no person
    mask is needed, the crop holds only the head."""
    h, w = image.shape[:2]
    big = cv2.resize(image, (CROP, CROP), interpolation=cv2.INTER_CUBIC)
    points = landmarks(landmarker, cv2.cvtColor(big, cv2.COLOR_BGR2RGB))
    if points is None:
        raise NoFace("no face found in the close-up")
    points = points[:468] * np.float32([w / CROP, h / CROP])
    if np.ptp(points[:, 0]) < MIN_FACE:
        raise NoFace(f"face only {np.ptp(points[:, 0]):.0f} px wide")
    return points


def view_file(ai_dir, player):
    for name in ("front", "vorn"):
        path = Path(ai_dir) / player / f"{name}.png"
        if path.exists():
            return path
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--ai-dir", help="folder of tools/photo_ai.py (one folder of views per player)")
    ap.add_argument("--closeups", help="closeups.json of a broadcast video: the face of a confirmed close-up link is used as it is "
                                        "(source closeup-video, variant B), before an image-AI view")
    ap.add_argument("--template", default=str(TEMPLATE))
    ap.add_argument("--debug", help="folder for the template rendering with its points and each player's face texture")
    a = ap.parse_args()
    scene = Path(a.scene)
    meta = json.loads((scene / "meta.json").read_text())
    players = meta.get("looks", {}).get("players", {})
    if not players:
        raise SystemExit(f"{scene / 'meta.json'}: no looks.players")
    if not a.ai_dir and not a.closeups:
        raise SystemExit("give --ai-dir, --closeups or both")
    video_faces = closeup_faces(json.loads(Path(a.closeups).read_text()), scene.name) if a.closeups else {}
    landmarker = make_landmarker()
    dst_uv, size, render, render_points = template_face(a.template, landmarker)
    dst = dst_uv * np.array(size, np.float32)
    debug = Path(a.debug) if a.debug else None
    if debug:
        debug.mkdir(parents=True, exist_ok=True)
        vis = cv2.cvtColor(render, cv2.COLOR_RGB2BGR)
        for x, y in render_points.astype(int):
            cv2.circle(vis, (x, y), 1, (0, 255, 0), -1)
        cv2.imwrite(str(debug / "template.png"), vis)
    seg = None
    if a.ai_dir:
        from person_masks import segmenter
        seg = segmenter()
    out_dir = scene / "faces"
    out_dir.mkdir(exist_ok=True)
    faces = {}
    for player in players:
        source = "closeup-video" if player in video_faces else "ai-front"
        path = Path(video_faces[player]) if player in video_faces else view_file(a.ai_dir, player) if a.ai_dir else None
        if path is None:
            faces[player] = {"file": None, "reason": "no close-up face and no image-AI front view"}
            print(f"{player}: no front view")
            continue
        image = cv2.imread(str(path))
        if image is None:
            faces[player] = {"file": None, "reason": "unreadable front view"}
            print(f"{player}: unreadable front view")
            continue
        try:
            points = crop_face(landmarker, image) if source == "closeup-video" else player_face(landmarker, seg, image)
        except NoFace as err:
            faces[player] = {"file": None, "reason": str(err)}
            print(f"{player}: {err}")
            continue
        rgba, (x0, y0, x1, y1) = warp_face(image, points, dst, size)
        ok, png = cv2.imencode(".png", rgba)
        name, version = write_face_image(scene, player, png.tobytes())
        if debug:
            cv2.imwrite(str(debug / f"{player}.png"), rgba)
        faces[player] = {"file": name, "version": version, "rect": [x0 / size[0], y0 / size[1], x1 / size[0], y1 / size[1]], "skin": skin_colour(image, points),
                         "landmarks": int((~np.isnan(dst).any(axis=1)).sum()), "source": source, "reason": None}
        print(f"{player}: face {x1 - x0}×{y1 - y0} px of the texture, skin {faces[player]['skin']}")
    meta["looks"]["face"] = faces
    atomic_write.write_json(scene / "meta.json", meta, trailing_newline=True, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
