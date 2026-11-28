#!/usr/bin/env python3
"""How sharp and how correct is the video texture? Measurement with held-out frames, and attempts to make it better.

The texture of a player (tools/veo_looks.py) is averaged from the frames of a scene. Whether a change really makes it better
is shown only by comparison with frames that did not go into the texture: The scene is split into blocks of seconds, every fifth block
is test material. The texture is built from the rest and then measured against the test frames: mean colour deviation between texture
and what the video shows at the same spot. An invented sharpness (smear streaks, false detail) raises the deviation there,
real detail lowers it. "Aligned" means: before the comparison each body part of the test frame is shifted by up to a few pixels onto the
texture (so only the content of the texture counts, not the pose error in the individual frame).

Usage (collect frames and geometry once, takes one pass like veo_looks.py):
    .venv/bin/python tools/looks_eval.py sammeln SZENENVIDEO DETEKTIONEN.json KAMERA.json HINTERGRUND.png SZENENORDNER AUSGABE.pkl SPIELER...
and measure (computes only from the collected file):
    .venv/bin/python tools/looks_eval.py messen AUSGABE.pkl [BILDORDNER] [--masken]
(--masken: additionally compute person masks with models/yolo11x-seg.pt and measure the variant "mit Personenmaske")
"""
import pickle
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import veo_looks as vl  # noqa: E402

CROP_PAD = 24                    # pixels of surroundings around the player in the collected crop (the neighbours must be in the image so that the mask separates them)
TEST_BLOCK, TEST_EVERY = 25, 5   # frames per block, every how-manieth block is test material


def is_test(f):
    return (f // TEST_BLOCK) % TEST_EVERY == TEST_EVERY - 1


def collect(video, det_path, camera_path, background_path, scene_dir, out_path, ids):
    """Per frame and chosen player: crop of the video frame, visible spots, their pixels in it and weights."""
    began = time.time()
    sc = vl.load_scene(video, det_path, camera_path, background_path, scene_dir)
    ids = set(ids)
    missing = ids - {p["id"] for p in sc["players"]}
    if missing:
        sys.exit(f"Not in the scene (or without keypoints in the video): {sorted(missing)}")
    names = {k: p["id"] for k, p in enumerate(sc["players"])}
    data = {i: [] for i in ids}
    H = sc["H"]
    for f, image in vl.frames(sc):
        for o in vl.observe(sc, f, image, only=ids):
            uv = o["uv"]
            pad = max(CROP_PAD, int(np.ceil(2 * vl.MAX_ALIGN)) + 2)  # surroundings for the mask; at least body plus part shift including gradient and bilinear access
            x0, y0 = int(max(np.floor(uv[:, 0].min() - pad), 0)), int(max(np.floor(uv[:, 1].min() - pad), 0))
            x1, y1 = int(np.ceil(uv[:, 0].max() + pad)), int(np.ceil(uv[:, 1].max() + pad))
            lens = image[o["lens"] * H:(o["lens"] + 1) * H]
            crop = lens[y0:min(y1, H), x0:x1].copy()
            data[names[o["player"]]].append({
                "f": f, "crop": crop, "uv": (uv - (x0, y0)).astype(np.float32), "uv_raw": (o["uv_raw"] - (x0, y0)).astype(np.float32), "cell": o["cell"].astype(np.uint16),
                "weight": o["weight"].astype(np.float32), "facing": o["facing"].astype(np.float16), "dist": o["dist"].astype(np.float16)})
        if f % 100 == 0:
            print(f"  frame {f} [{time.time() - began:.0f} s]", flush=True)
    pickle.dump({"index": sc["index"], "segment": sc["segment"], "segments": [c["name"] for c in sc["cells"]], "data": data},
                open(out_path, "wb"), protocol=4)
    print(f"-> {out_path} ({sum(len(v) for v in data.values())} crops), {time.time() - began:.0f} s")


def align(obs, ref, ref_ok, index, segment):
    """Shift (N, 2) of a crop onto the reference `ref` (per spot of the tile); computed as in veo_looks.align."""
    cell = obs["cell"].astype(int)
    texel = index[cell]
    return vl.align(obs["crop"], obs["uv"], segment[cell], obs["weight"], ref[texel], ref_ok[texel])


def add_masks(observations):
    """Person mask per crop (o["mask"], bool, size of the crop; None without a hit): veo_looks.person_masks on the collected crops."""
    model = vl.segmenter()
    found = 0
    for start in range(0, len(observations), 16):
        group = observations[start:start + 16]
        for o, m in zip(group, vl.person_masks(model, [o["crop"] for o in group], [o["uv"] for o in group])):
            o["mask"] = m
            found += m is not None
    return found


def quality(observations, ref=None):
    """Quality per observation and spot: seen frontally and near (pixels per metre), relative to the 95 % quantile of the player (at most 1)."""
    q = [o["facing"].astype(np.float32) / o["dist"].astype(np.float32) for o in observations]
    ref = ref or float(np.quantile(np.concatenate(q), 0.95))
    return [np.minimum(x / ref, 1.0) for x in q], ref


def build(observations, index, segment, aligned=None, rounds=2, power=0.0, use_mask=False):
    """Texture (tile² × 3, weight) from crops as in veo_looks.main: weighted mean, in the second pass without outliers.
    `aligned`: shifts per crop (list of (N, 2)), otherwise none."""
    size = vl.TILE * vl.TILE
    mean = None
    qs, _ = quality(observations)
    for rnd in range(rounds):
        sums, wq, wsum = np.zeros((size, 3)), np.zeros(size), np.zeros(size)
        for k, o in enumerate(observations):
            uv = o["uv"] + (aligned[k] if aligned is not None else 0)
            colour = vl.sample(o["crop"], uv)
            texel = index[o["cell"].astype(int)]
            w0 = o["weight"].astype(np.float64)
            if use_mask and o.get("mask") is not None:
                mh, mw = o["mask"].shape
                inside = o["mask"][np.clip(np.round(uv[:, 1] - 0.5).astype(int), 0, mh - 1), np.clip(np.round(uv[:, 0] - 0.5).astype(int), 0, mw - 1)]
                w0 = w0 * inside
            if rnd > 0:
                w0 = w0 * (np.linalg.norm(colour - mean[texel], axis=1) < vl.OUTLIER)
            w = w0 * qs[k].astype(np.float64) ** power   # quality: near, frontal frames count more ("power" = sharpness over noise)
            for ch in range(3):
                sums[:, ch] += np.bincount(texel, w * colour[:, ch], minlength=size)
            wq += np.bincount(texel, w, minlength=size)
            wsum += np.bincount(texel, w0, minlength=size)   # "seen" stays independent of the quality
        mean = sums / np.maximum(wq, 1e-9)[:, None]
    return mean, wsum


def build_best(observations, index, segment, k=6, aligned=None, use_mask=False):
    """Texture from the `k` best observations per spot instead of all: quality = frontal and near (pixels per metre). A mean over hundreds of frames in which
    the model sits slightly differently blurs; the few best frames hardly do. Outliers (foreign colours) drop out beforehand against the
    ordinary mean. Returns as build: (texture, weight of the seen spots)."""
    size = vl.TILE * vl.TILE
    ref, wt = build(observations, index, segment, aligned=aligned, use_mask=use_mask)
    qs, _ = quality(observations)
    texel_l, q_l, col_l, w_l = [], [], [], []
    for j, o in enumerate(observations):
        uv = o["uv"] + (aligned[j] if aligned is not None else 0)
        colour = vl.sample(o["crop"], uv)
        t = index[o["cell"].astype(int)]
        w = o["weight"].astype(np.float64) * (np.linalg.norm(colour - ref[t], axis=1) < vl.OUTLIER)
        if use_mask and o.get("mask") is not None:
            mh, mw = o["mask"].shape
            w = w * o["mask"][np.clip(np.round(uv[:, 1] - 0.5).astype(int), 0, mh - 1), np.clip(np.round(uv[:, 0] - 0.5).astype(int), 0, mw - 1)]
        keep = w > 0
        texel_l.append(t[keep]); q_l.append(qs[j][keep]); col_l.append(colour[keep]); w_l.append(w[keep])
    texel, q, colour, w = (np.concatenate(x) for x in (texel_l, q_l, col_l, w_l))
    order = np.lexsort((-q, texel))
    texel, colour, w = texel[order], colour[order], w[order]
    first = np.r_[True, texel[1:] != texel[:-1]]
    start = np.flatnonzero(first)
    rank = np.arange(len(texel)) - np.repeat(start, np.diff(np.r_[start, len(texel)]))
    top = rank < k
    sums, wsum = np.zeros((size, 3)), np.bincount(texel[top], w[top], minlength=size)
    for ch in range(3):
        sums[:, ch] = np.bincount(texel[top], w[top] * colour[top][:, ch], minlength=size)
    tex = np.where(wsum[:, None] > 0, sums / np.maximum(wsum, 1e-9)[:, None], ref)
    return tex, wt


def tile_geometry():
    """Per texel of the tile: index of the body part (-1 = unused) and angle fraction around its axis (0 to 1; 0.5 = front, as in veo_looks)."""
    part = np.full(vl.TILE * vl.TILE, -1)
    frac = np.zeros(vl.TILE * vl.TILE)
    for s, (_, (x, y, w, h), _, _) in enumerate(vl.SEGMENTS):
        rows, cols = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        at = ((y + rows) * vl.TILE + x + cols).ravel()
        part[at], frac[at] = s, ((cols + 0.5) / w).ravel()
    return part, frac


def build_views(observations, index, segment, sectors=4, depth=3, use_mask=False, outlier=vl.OUTLIER):
    """Texture from contiguous frames per view: The averaged image is blurrier than any single frame, because the same texel in different
    frames hits slightly different real spots (torso rotation, fabric, model error); a single frame, by contrast, warps smoothly and stays sharp.
    Per body part and view (`sectors` equally sized angle ranges, softly blended) the frame with the best quality (near, frontal,
    many spots) therefore supplies all its texels; if one is missing there, it comes from the next best (up to `depth` frames). Outliers against the ordinary mean drop out.
    Returns as build: (texture, weight of the seen spots)."""
    size = vl.TILE * vl.TILE
    ref, wt = build(observations, index, segment, use_mask=use_mask)
    qs, _ = quality(observations)
    part, frac = tile_geometry()
    centre = 0.5 + np.arange(sectors) / sectors
    dist = np.abs((frac[None, :] - centre[:, None] + 0.5) % 1.0 - 0.5)
    weight = np.where(dist < 1.0 / sectors, np.cos(np.pi * dist * sectors / 2) ** 2, 0.0)   # (view, texel): blending, sum over views = 1
    groups = len(vl.SEGMENTS) * sectors
    data, score = [], np.zeros((groups, len(observations)))
    for j, o in enumerate(observations):
        t = index[o["cell"].astype(int)]
        colour = vl.sample(o["crop"], o["uv"])
        v = o["weight"].astype(np.float64) * (np.linalg.norm(colour - ref[t], axis=1) < outlier)
        if use_mask and o.get("mask") is not None:
            mh, mw = o["mask"].shape
            v = v * o["mask"][np.clip(np.round(o["uv"][:, 1] - 0.5).astype(int), 0, mh - 1), np.clip(np.round(o["uv"][:, 0] - 0.5).astype(int), 0, mw - 1)]
        data.append((t, colour, v))
        for k in range(sectors):
            score[:, j] += np.bincount(part[t] * sectors + k, weight[k, t] * v * qs[j], minlength=groups)
    field = np.zeros((sectors, size, 3))
    have = np.zeros((sectors, size), bool)
    for g in range(groups):
        s, k = divmod(g, sectors)
        for j in np.argsort(-score[g])[:depth]:
            if score[g, j] <= 0:
                break
            t, colour, v = data[j]
            take = (part[t] == s) & (weight[k, t] > 0) & (v > 0) & ~have[k, t]
            field[k, t[take]] = colour[take]
            have[k, t[take]] = True
    mix = weight * have
    total = mix.sum(axis=0)
    tex = np.where(total[:, None] > 0, np.einsum("kt,ktc->tc", mix, field) / np.maximum(total, 1e-9)[:, None], ref)
    return tex, wt


def aligned_best(observations, index, segment, k):
    """Best `k` observations per spot after each crop has been aligned to the ordinary mean (three times, like refined)."""
    tex, wt = build(observations, index, segment)
    for _ in range(2):
        sh = [align(o, tex, wt >= vl.ENOUGH, index, segment) for o in observations]
        tex, wt = build(observations, index, segment, aligned=sh)
    sh = [align(o, tex, wt >= vl.ENOUGH, index, segment) for o in observations]
    return build_best(observations, index, segment, k, aligned=sh)


def refined(observations, index, segment, steps=3, power=0.0):
    """Texture with dense alignment: first the mean without shifting, then in `steps` rounds shift each crop onto the mean so far
    and average again."""
    tex, wt = build(observations, index, segment, power=power)
    for _ in range(steps):
        sh = [align(o, tex, wt >= vl.ENOUGH, index, segment) for o in observations]
        tex, wt = build(observations, index, segment, aligned=sh, power=power)
    return tex, wt


def error(tex, coverage, observations, index, segment, aligned, sharp_test=False):
    """Mean absolute colour deviation (over channels and spots, weighted) of the test frames from the texture, separated by body-part group."""
    groups = {"Rumpf": ("torso",), "Kopf": ("head",), "Arme": ("upperarm", "lowerarm"), "Beine": ("thigh", "calf")}
    names = np.array([s.split("_")[0] for s in SEG_NAMES])
    sums = {g: [0.0, 0.0] for g in groups}
    qs, _ = quality(observations)
    for k, o in enumerate(observations):
        cell = o["cell"].astype(int)
        texel = index[cell]
        uv = o["uv"] + (aligned[k] if aligned is not None else 0)
        colour = vl.sample(o["crop"], uv)
        w = o["weight"] * coverage[texel] * (o["facing"].astype(float) > 0.5)
        if sharp_test:
            w = w * qs[k].astype(float) ** 6   # only the sharpest test frames (near and frontal) count
        d = np.abs(colour - tex[texel]).mean(axis=1)
        d = np.minimum(d, vl.OUTLIER)
        for g, parts in groups.items():
            m = np.isin(names[segment[cell]], parts)
            sums[g][0] += float((w * d)[m].sum())
            sums[g][1] += float(w[m].sum())
    return {g: s[0] / s[1] if s[1] else None for g, s in sums.items()}


def sharpness(tex, wt, segment_name="torso"):
    """Mean steepness (colour levels per texel) in the torso of the tile, seen spots only: how much fine detail the texture has."""
    x, y, w, h = next(s[1] for s in vl.SEGMENTS if s[0] == segment_name)
    img = tex.reshape(vl.TILE, vl.TILE, 3)[y:y + h, x:x + w]
    ok = (wt.reshape(vl.TILE, vl.TILE)[y:y + h, x:x + w] >= vl.ENOUGH)
    gx, gy = np.abs(np.diff(img, axis=1))[:-1], np.abs(np.diff(img, axis=0))[:, :-1]
    m = ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:]
    return float(((gx + gy).mean(axis=-1))[m].mean()) if m.any() else float("nan")


SEG_NAMES = [s[0] for s in vl.SEGMENTS]


def measure(pkl_path, image_dir=None, masken=False):
    pack = pickle.load(open(pkl_path, "rb"))
    index, segment = pack["index"], pack["segment"]
    if masken:
        for pid, obs in pack["data"].items():
            print(f"Masks {pid}: {add_masks(obs)} of {len(obs)}", flush=True)
    variants = {"Mittel (bisher)": lambda tr: build(tr, index, segment),
                "mit Personenmaske": lambda tr: build(tr, index, segment, use_mask=True),
                "Güte hoch 2": lambda tr: build(tr, index, segment, power=2),
                "Güte hoch 4": lambda tr: build(tr, index, segment, power=4),
                "Güte hoch 8": lambda tr: build(tr, index, segment, power=8),
                "Ansichten: je 3 Bilder": lambda tr: build_views(tr, index, segment, 4, 3),
                "Ansichten: je 1 Bild": lambda tr: build_views(tr, index, segment, 4, 1),
                "beste 12 je Stelle": lambda tr: build_best(tr, index, segment, 12),
                "beste 6 je Stelle": lambda tr: build_best(tr, index, segment, 6),
                "beste 3 je Stelle": lambda tr: build_best(tr, index, segment, 3),
                "ausgerichtet + beste 6": lambda tr: aligned_best(tr, index, segment, 6),
                "ausgerichtet + Güte hoch 4": lambda tr: refined(tr, index, segment, 3, power=4)}
    rows = {v: [] for v in variants}
    for pid, obs in pack["data"].items():
        train = [o for o in obs if not is_test(o["f"])]
        test = [o for o in obs if is_test(o["f"])]
        if len(train) < 20 or len(test) < 5:
            print(pid, "too few frames")
            continue
        print(f"{pid}: {len(train)} frames to build from, {len(test)} to test with", flush=True)
        textures = {}
        for name, fn in variants.items():
            tex, wt = fn(train)
            textures[name] = (tex, wt)
        used = np.unique(index)
        variant_coverage = {name: wt >= vl.ENOUGH for name, (_, wt) in textures.items()}
        shared_coverage = np.logical_and.reduce(list(variant_coverage.values()))
        shared_ratio = float(shared_coverage[used].mean()) if len(used) else 0.0
        print(f"  shared coverage: {shared_ratio:.1%} of the {len(used)} texels used", flush=True)
        fmt = lambda d: " ".join(f"{g} {v:5.2f}" if v is not None else f"{g}   n/a" for g, v in d.items())  # noqa: E731
        for name, (tex, wt) in textures.items():
            began = time.time()
            sh = [align(o, tex, wt >= vl.ENOUGH, index, segment) for o in test]
            nominal = error(tex, shared_coverage, test, index, segment, sh)                      # all test frames
            lined = error(tex, shared_coverage, test, index, segment, sh, sharp_test=True)        # only the sharpest
            sharp = sharpness(tex, wt)
            rows[name].append((nominal, lined, sharp))
            coverage_ratio = float(variant_coverage[name][used].mean()) if len(used) else 0.0
            print(f"  {name:34s} coverage {coverage_ratio:5.1%} | sharpness {sharp:5.1f} | all test frames {fmt(nominal)}"
                  f" | sharp test frames {fmt(lined)}  [{time.time() - began:.0f} s]", flush=True)
        if image_dir:
            Path(image_dir).mkdir(parents=True, exist_ok=True)
            seg_rect = [s[1] for s in vl.SEGMENTS if s[0] in ("torso", "head")]
            strips = []
            for name, (tex, wt) in textures.items():
                img = np.clip(tex.reshape(vl.TILE, vl.TILE, 3), 0, 255).astype(np.uint8)
                strips.append(cv2.resize(img[0:64, 0:96], None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST))
            cv2.imwrite(str(Path(image_dir) / f"{pid}.png"), np.hstack(strips))
    print("\nMean over all players (deviation in colour levels, smaller is better):")
    for name, vals in rows.items():
        if not vals:
            continue
        nom = {g: [v[0][g] for v in vals if v[0][g] is not None] for g in vals[0][0]}
        lin = {g: [v[1][g] for v in vals if v[1][g] is not None] for g in vals[0][1]}
        nom = {g: float(np.mean(v)) if v else None for g, v in nom.items()}
        lin = {g: float(np.mean(v)) if v else None for g, v in lin.items()}
        fmt = lambda d: " ".join(f"{g} {v:5.2f}" if v is not None else f"{g}   n/a" for g, v in d.items())  # noqa: E731
        print(f"  {name:34s} sharpness {np.mean([v[2] for v in vals]):5.1f} | all test frames {fmt(nom)} | sharp test frames {fmt(lin)}")


if __name__ == "__main__":
    args = [a for a in sys.argv if a != "--masken"]
    if len(args) >= 9 and args[1] == "sammeln":
        collect(*args[2:8], args[8:])
    elif len(args) in (3, 4) and args[1] == "messen":
        measure(*args[2:], masken="--masken" in sys.argv)
    else:
        sys.exit(__doc__)
