"""Export a local five-second play and its two synchronized motion variants for Blender."""
import argparse
import base64
import hashlib
import json
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np

import check_motion
import kit_player
import replay_motion as rm
import veo_camera
import video_io
import viewer_shot
from avatar_mesh import skin_surface
from synth_poses import NAMES

FPS = video_io.SCENE_FPS
SIZE = (1280, 720)


def source_frames(first: int, count: int, total: int, filled: list, rate: float) -> np.ndarray:
    end = first + count
    if first < 0 or count <= 0 or end > total or not np.isfinite(rate) or rate <= 0:
        raise ValueError("Invalid source interval or rate")
    if any(a < end and b >= first for a, b in filled):
        raise ValueError("Clip includes inferred ball positions")
    return np.rint(np.arange(first, end) * rate / FPS).astype(int)


def fingerprint(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(folder: Path, video: Path, camera: Path) -> dict:
    """{file name: hash} of every input of an export."""
    meta = json.loads((folder / "meta.json").read_text())
    files = [folder / x for x in ("meta.json", "tracks.bin", meta["looks"]["file"], meta["pitch"]["texture"]["file"])]
    files += sorted((folder / "poses").glob("*.bin")) + [video, camera]
    files += [folder / wall["file"] for wall in meta["pitch"]["backdrop"]["walls"]]
    if len({p.name for p in files}) != len(files):
        raise ValueError("Duplicate input file names")
    return {p.name: fingerprint(p) for p in files}


def reference_map(cam: dict, target: np.ndarray, angle: float) -> np.ndarray:
    """Rectify the two calibrated lenses to a fixed pinhole camera centred on the play."""
    width, height = SIZE
    eye = cam["position"]
    forward = target - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    y, x = np.indices((height, width))
    focal = width / (2 * np.tan(np.radians(angle / 2)))
    rays = (forward + (x[..., None] + .5 - width / 2) / focal * right
            - (y[..., None] + .5 - height / 2) / focal * up)
    # Meet on the pitch near the seam. The two optical centres differ slightly.
    points = eye + rays * (-eye[2] / np.minimum(-.04, rays[..., 2:]))
    w, h = cam["lensSize"]
    maps = []
    margins = []
    for i, lens in enumerate(veo_camera.LENSES):
        uv = veo_camera.project(cam, lens, points).reshape(height, width, 2)
        u, v = uv.transpose(2, 0, 1)
        margins.append(np.minimum.reduce((u, v, w - 1 - u, h - 1 - v)))
        uv[..., 1] += i * h
        maps.append(uv)
    choose = np.nan_to_num(margins[0], nan=-1) > np.nan_to_num(margins[1], nan=-1)
    return np.where(choose[..., None], *maps).astype(np.float32)


def reference(video: Path, out: Path, cam: dict, info: dict, meta: dict) -> None:
    cap = video_io.open_video(video)
    tmp = out / "source.part.mp4"
    try:
        frames = source_frames(info["first"], info["count"], meta["frames"], meta.get("filled", {}).get("ball", []),
                               cap.get(cv2.CAP_PROP_FPS))
        if frames[-1] >= cap.get(cv2.CAP_PROP_FRAME_COUNT):
            raise ValueError("Recording too short")
        mapping = reference_map(cam, np.array(info["target"]), info["angle"])
        command = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                   "-s", "%dx%d" % SIZE, "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                   "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            pos = -1
            for src in frames:
                while pos < src:
                    ok, image = cap.read()
                    if not ok or image.shape[:2] != (2 * cam["lensSize"][1], cam["lensSize"][0]):
                        raise ValueError(f"Missing or malformed source frame {pos + 1}")
                    pos += 1
                encoder.stdin.write(cv2.remap(image, mapping, None, cv2.INTER_LINEAR).tobytes())
        if encoder.returncode:
            raise RuntimeError("Reference encoding failed")
        tmp.replace(out / "source.mp4")
    finally:
        cap.release()
        tmp.unlink(missing_ok=True)


def validate(vertices, faces):
    if (not len(faces) or faces.min() < 0 or faces.max() >= len(vertices)
            or not np.isfinite(vertices).all() or not .4 < np.ptp(vertices, axis=0).max() < 3):
        raise ValueError("Invalid figure indices, coordinates or scale")


def kit(atlas, looks, pid):
    row, col = divmod(looks["players"][pid], looks["columns"])
    tiles = {}
    for entry in looks["segments"]:
        x, y, w, h = entry["rect"]
        x += col * looks["tile"]
        y += row * looks["tile"]
        tiles[entry["name"]] = atlas[y:y+h, x:x+w]
    arms = [tiles["lowerarm_" + s] for s in "lr"]
    variant = kit_player.variant_of(arms, [tiles["foot_" + s] for s in "lr"], None)
    arm = np.mean([kit_player.median_rgb(t, kit_player.SLEEVE_ROWS) for t in arms], axis=0)
    if kit_player.lab_of(arm)[0] < kit_player.DARK_SLEEVE:
        variant["baseLayer"] = kit_player.neutral_dark(arm)
    for name, part, rows in (("shirt", "torso", (.25, .7)), ("shorts", "thigh_l", (.45, .75)),
                             ("socks", "calf_l", (.3, .7)), ("hair", "head", (.7, .95))):
        variant[name] = kit_player.hex_of(kit_player.median_rgb(tiles[part], rows))
    return variant


# Read the template's shared skin, including the actual shirt/shorts fit after assembly.
BAKE = """({index, poses, names, textures}) => {
  const avatar = window.__bake.avatars.get(index), root = avatar.root, meshes = new Map()
  root.traverseVisible(o => { if (o.isSkinnedMesh && !meshes.has(o.name)) meshes.set(o.name, o) })
  const body = meshes.get('Body'), joints = Object.fromEntries(names.map((s,i) => [s,i]))
  function pack(arr) {
    const bytes = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength)
    let s = ''
    for (let i=0; i<bytes.length; i+=8192) s+=String.fromCharCode(...bytes.subarray(i,i+8192))
    return btoa(s)
  }
  const surfaces = []
  for (const [name, o] of meshes) {
    if (o.skeleton.bones.some((bone,i) => bone !== body.skeleton.bones[i])) throw Error(name+' skin differs')
    const g=o.geometry, corners=g.index?g.index.array:Array.from({length:g.attributes.position.count},(_,i)=>i)
    const data={name, faces:pack(new Uint32Array(corners))}
    for (const key of ['position','normal','skinIndex','skinWeight','uv']) {
      const a=g.attributes[key]
      if (!a) continue
      const arr=new Float32Array(a.count*a.itemSize)
      for(let j=0;j<arr.length;j++) arr[j]=a.getComponent(Math.floor(j/a.itemSize),j%a.itemSize)
      data[key]=pack(arr)
    }
    const image=o.material.map?.image
    if(image && !textures.includes(name) && !name.startsWith('Garment_')) {
      const c=document.createElement('canvas')
      c.width=image.width; c.height=image.height
      c.getContext('2d').drawImage(image,0,0)
      data.image=c.toDataURL().split(',')[1]
    }
    surfaces.push(data)
  }
  const transforms=poses.map(row=>{
    avatar.setPose(row.map(([x,y,z])=>root.position.clone().set(x,z,-y)),joints)
    root.updateMatrixWorld(true)
    body.skeleton.update()
    return {mw:body.matrixWorld.toArray(),bind:body.bindMatrix.toArray(),
            bindInv:body.bindMatrixInverse.toArray(),bones:pack(body.skeleton.boneMatrices)}
  })
  return {surfaces,transforms}
}"""


def unpack(value, width, dtype="<f4"):
    return np.frombuffer(base64.b64decode(value), dtype=dtype).reshape(-1, width)


def geometry(out, index, surfaces):
    arrays = {key: [] for key in ("position", "normal", "skinIndex", "skinWeight", "uv", "faces", "material")}
    offset, labels = 0, []
    for item in surfaces:
        name = item["name"]
        if not name.isidentifier():
            raise ValueError("Invalid surface name")
        if "image" in item:
            (out / (name + ".png")).write_bytes(base64.b64decode(item["image"]))
        faces = unpack(item["faces"], 3, "<u4")
        rest = unpack(item["position"], 3)
        if faces.max() >= len(rest):
            raise ValueError("Bad surface indices")
        arrays["faces"].append(faces + offset)
        arrays["material"].append(np.full(len(faces), len(labels), np.int32))
        labels.append(name)
        for key, width in (("position", 3), ("normal", 3), ("skinIndex", 4), ("skinWeight", 4)):
            arrays[key].append(unpack(item[key], width))
        uv = unpack(item["uv"], 2).copy() if "uv" in item else np.zeros((len(rest), 2))
        uv[:, 1] = 1 - uv[:, 1]
        if name.startswith("Garment_shirt"):
            uv[:, 0] = .5 - rest[:, 0] / .25
            uv[:, 1] = .5 + (rest[:, 1] - 1.046) / .245
            uv[arrays["normal"][-1][:, 2] > -.25] = -1
        if name == "Garment_boots":
            boots = np.arange(offset, offset + len(rest))
        arrays["uv"].append(uv)
        offset += len(rest)
    if not {"Body", "Garment_boots", "Garment_shorts", "Garment_socks"}.issubset(labels) or not any(
            x.startswith("Garment_shirt") for x in labels):
        raise ValueError(f"Incomplete template {labels}")
    data = {k: np.concatenate(v) for k, v in arrays.items()}
    if not all(np.isfinite(v).all() for v in data.values()):
        raise ValueError("Non-finite mesh attributes")
    validate(data["position"], data["faces"])
    if (np.any(data["skinIndex"] < 0) or not np.all(data["skinIndex"] % 1 == 0)
            or not np.allclose(data["skinWeight"].sum(axis=1), 1., atol=.001)):
        raise ValueError("Invalid skin weights or bone indices")
    data["skinIndex"] = data["skinIndex"].astype(int)
    np.savez(out / f"mesh-{index}.npz", **data, labels=labels, boots=boots)
    return data, boots, labels


def deform(out, index, poses, transforms, corrected, info, data, boots):
    count = info["count"]
    rest, faces = data["position"], data["faces"]
    subject = corrected is not None
    if len(poses) != count + (len(corrected) if subject else 0):
        raise ValueError("Incomplete pose sequence")
    original = np.lib.format.open_memmap(out / f"original-{index}.npy", "w+", "f4", (count, *rest.shape))
    if subject:
        result = np.lib.format.open_memmap(out / f"corrected-{index}.npy", "w+", "f4", original.shape)
    for i, (frame, pose) in enumerate(zip(transforms, poses, strict=True)):
        frame["bones"] = unpack(frame["bones"], 16)
        pts, _ = skin_surface(rest, data["normal"], data["skinIndex"], data["skinWeight"], frame,
                              np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]))
        validate(pts, faces)
        # Match the lower sole to the exported support height, retaining airborne frames.
        pts[:, 2] += max(0., pose[rm.FEET, 2].min()) - pts[boots, 2].min()
        if i < count:
            original[i] = pts
        else:
            result[corrected[i-count]] = pts
    if subject:
        same = np.setdiff1d(np.arange(count), corrected)
        result[same] = original[same]
        measure_boot(original, result, boots, info, poses[:count])


def measure_boot(original, result, boots, info, joints):
    report = info["measurements"]
    pivots = []
    for pairs in report["supports"].values():
        for frame, joint in pairs:
            t = frame - info["first"]
            dist = np.linalg.norm(original[t, boots] - joints[t, joint], axis=1)
            pivots.append((t, boots[dist.argmin()]))
    for key, xyz in (("Before", original), ("After", result)):
        report["soleDrift" + key] = sum(float(np.linalg.norm(xyz[t+1, k, :2] - xyz[t, k, :2])) for t, k in pivots)
        report["soleMin" + key] = float(xyz[:, boots, 2].min())
        for event in info["contacts"]:
            if event["player"] == info["player"]:
                t = event["frame"] - info["first"]
                gap = np.linalg.norm(xyz[t, boots] - info["ball"][t], axis=1).min() - .11
                event["bootGap" + key] = float(gap)
                if not np.array_equal(original[t], result[t]):
                    raise ValueError("Protected contact changed")
    if (report["soleDriftAfter"] > report["soleDriftBefore"] + 1e-6
            or report["soleMinAfter"] < min(report["soleMinBefore"], 0) - 1e-6):
        raise ValueError("Retargeting increased sole drift or penetration")


def digits(out, figures):
    for figure in figures:
        if figure["number"]:
            text = str(figure["number"])
            font = cv2.FONT_HERSHEY_DUPLEX
            (w, h), _ = cv2.getTextSize(text, font, 5, 10)
            mask = np.zeros((256, 256), np.uint8)
            cv2.putText(mask, text, ((256-w)//2, (256+h)//2), font, 5, 255, 10, cv2.LINE_AA)
            if not cv2.imwrite(str(out / f'number-{figure["index"]}.png'), cv2.resize(mask, (256, 158))):
                raise OSError("Number texture write failed")


def bake(web, out, meta, info, motions):
    from playwright.sync_api import sync_playwright
    server = viewer_shot.serve(web, web / ".output/public")
    try:
        with sync_playwright() as pw:
            args, env = viewer_shot.browser_options(os.environ)
            browser = pw.chromium.launch(args=args, env=env)
            page = browser.new_page(viewport=dict(width=320, height=180))
            page.route("**/meta.json*", lambda route: route.fulfill(json=meta))
            page.goto(viewer_shot.viewer_url(server.server_port, info["scene"], info["first"]/FPS, None,
                                            None, False, False, extra="bake=1&quality=low&labels=0&cloth=0&fx=0"))
            page.wait_for_function("ids=>ids.every(i=>window.__bake?.avatars.has(i))",
                                   arg=list(motions), timeout=150000)
            textures = []
            for index, (poses, changed) in motions.items():
                print("Baking", index, flush=True)
                payload = page.evaluate(BAKE, dict(index=index, poses=poses.tolist(), names=NAMES, textures=textures))
                data, boots, labels = geometry(out, index, payload["surfaces"])
                textures.extend(labels)
                deform(out, index, poses, payload["transforms"], changed, info, data, boots)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


def prepare(folder, out, info, meta, pos, present, pose_data, subject, ball, span):
    values, names, slots, _ = pose_data
    if names != NAMES:
        raise ValueError("Unexpected joint order")
    atlas = cv2.imread(str(folder / meta["looks"]["file"]))
    if atlas is None:
        raise ValueError("Missing appearance atlas")
    variants = meta["looks"].setdefault("kit", {}).setdefault("players", {})
    sphere = pos[span, ball].copy()
    sphere[:, 2] += .11
    if not np.isfinite(sphere).all() or sphere[:, 2].min() < .109:
        raise ValueError("Invalid ball height")
    info.update(ball=sphere.tolist(), pitch=meta["pitch"], figures=[], subject=subject,
                path=pos[span, subject, :2].tolist())
    motions = {}
    for i in [subject] + [k for k in slots if k != subject]:
        distance = np.linalg.norm(pos[span, i, :2] - pos[span, subject, :2], axis=1)
        if not (distance <= 7).any():
            continue
        if not present[span, i].all():
            raise ValueError("Incomplete nearby figure")
        entity = meta["entities"][i]
        pid = entity["id"]
        outfit = variants[pid] = kit(atlas, meta["looks"], pid)
        info["figures"].append(dict(index=i, kit=outfit, number=entity.get("number")))
        world = values[:, slots.index(i)].astype(float)
        world[:, :, :2] += pos[:, i, None, :2]
        clip = world[span]
        changed = None
        if i == subject:
            contacts = [e["frame"] for e in meta.get("ballContacts", []) if e["player"] == pid]
            after, report = rm.correct(world, pos[:, i, :2], FPS, span, contacts)
            if (report["driftAfter"] > report["driftBefore"] or report["minFloorAfter"] < report["minFloorBefore"]
                    or set(report["violationsAfter"]) - set(report["violationsBefore"])):
                raise ValueError("Motion quality regressed")
            info["measurements"] = report
            changed = np.flatnonzero((clip != after[span]).any(axis=(1, 2)))
            info["changed"] = changed.tolist()
            np.savez(out / "motion.npz", original=clip, corrected=after[span])
            clip = np.concatenate([clip, after[span][changed]])
        motions[i] = clip, changed
    digits(out, info["figures"])
    return motions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("web", "video", "camera", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--player", required=True)
    parser.add_argument("--first", type=int, required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    folder = args.web / "data" / args.scene
    out = args.out.resolve()
    if not out.is_relative_to(Path("data/work").resolve()) or out.is_relative_to(folder.resolve()):
        parser.error("Use a private data/work/ directory outside the input scene")
    out.mkdir(parents=True, exist_ok=True)
    before = snapshot(folder, args.video, args.camera)   # before anything is read, so that a later change is seen at the end
    cam = veo_camera.load(args.camera)
    meta, _, pos, present, pose_data = check_motion.load(folder)
    if pose_data is None or meta["fps"] != FPS:
        raise ValueError("A posed 25 fps scene is required")
    slots = pose_data[2]
    ids = [e["id"] for e in meta["entities"]]
    subject = ids.index(args.player)
    ball = next(i for i, e in enumerate(meta["entities"]) if e["kind"] == "ball")
    first, end = args.first, args.first + args.count
    source_frames(first, args.count, meta["frames"], meta.get("filled", {}).get(ids[ball], []), FPS)
    span = slice(first, end)
    if subject not in slots or not present[span, [subject, ball]].all():
        raise ValueError("Missing subject or ball")
    info = dict(scene=args.scene, player=args.player, first=first, count=args.count, fps=FPS,
                motion=meta.get("motion", {}).get("version"),
                camera=cam["position"].tolist(), target=[*pos[span, subject, :2].mean(axis=0), .85], angle=52,
                contacts=[e for e in meta.get("ballContacts", []) if first <= e["frame"] < end])
    info["assets"] = os.path.relpath(folder, out)
    info["fingerprints"] = before
    motions = prepare(folder, out, info, meta, pos, present, pose_data, subject, ball, span)
    # Do not let a failed retry expose a half-written mesh cache to Blender.
    manifest = out / "clip.json"
    manifest.unlink(missing_ok=True)
    bake(args.web, out, meta, info, motions)
    reference(args.video, out, cam, info, meta)
    if snapshot(folder, args.video, args.camera) != before:
        raise ValueError("Scene changed during export")
    manifest.write_text(json.dumps(info, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
