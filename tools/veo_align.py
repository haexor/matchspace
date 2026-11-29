#!/usr/bin/env python3
"""Determines how Veo's position data lies on the real pitch.

Veo gives positions as a share (0..1) of a quadrilateral made of four clicked corners. Here
the mapping of these shares onto the real ground is determined (homography), plus the
time offset between position data and video. The basis are pairs of Veo position and
detected person: the foot point of the box is projected onto the ground via the camera model (tools/veo_camera.py).
Assignment is done separately by shirt colour, with the gate narrowing step by step.

Start: Veo's four corners from camera_alignment.json, projected onto the ground via our camera model.

Usage:
    .venv/bin/python tools/veo_align.py VEO_DIR CAMERA.json OUTPUT.json START_S:DETECTIONS.json [...]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import veo_camera  # noqa: E402
import veo_tracks  # noqa: E402

IDENTITY = np.eye(3)


def veo_corners(veo_dir, cam):
    """Veo's clicked corners on the real ground: share (x, y) -> metres."""
    stacked = json.loads((Path(veo_dir) / "camera_alignment.json").read_text())["selected_corners"]["corners_stacked"]
    size = cam["lensSize"]
    out = {}
    for name, frac in (("cl", (0, 0)), ("cr", (1, 0)), ("fl", (0, 1)), ("fr", (1, 1))):
        for li, lens in enumerate(veo_camera.LENSES):
            c = stacked[name][lens]
            if c["valid"]:
                pixel = [c["stacked"][0] * size[0], c["stacked"][1] * 2 * size[1] - li * size[1]]
                out[frac] = veo_camera.to_ground(cam, lens, [pixel])[0][0]
    return out


def collect(clips, tracks, H, cam, gate, offset=0.0):
    """Pairs (Veo share, ground point of the box) over all frames; plus the number of visible Veo positions."""
    L, W = cam["pitch"]["length"], cam["pitch"]["width"]
    frac, ground, total = [], [], 0
    for start, det in clips:
        for fr in det["frames"]:
            people = [(tid, p) for tid, p in veo_tracks.positions_at(tracks, start + fr["t"] + offset) if tracks[tid]["cls"] >= 0]
            metres = [(tid, veo_tracks.to_metres(H, p)[0]) for tid, p in people]
            where = dict(people)
            total += len(people)
            best = {}
            for lens in veo_camera.LENSES:
                b = np.array(fr[lens], float).reshape(-1, 6)
                if not len(b):
                    continue
                g, _ = veo_camera.to_ground(cam, lens, np.column_stack([(b[:, 0] + b[:, 2]) / 2, b[:, 3]]))
                g[(np.abs(g[:, 0]) > L / 2 + 5) | (np.abs(g[:, 1]) > W / 2 + 5)] = np.nan
                for tid, j, dist in veo_tracks.assign_ground(metres, tracks, g, b[:, 5], gate):
                    if tid not in best or dist < best[tid][0]:
                        best[tid] = (dist, g[j])
            for tid, (_, point) in best.items():
                frac.append(where[tid])
                ground.append(point)
    return np.array(frac).reshape(-1, 2), np.array(ground).reshape(-1, 2), total


def main(veo_dir, camera_path, out_path, *clip_args):
    cam = veo_camera.load(camera_path)
    export = veo_tracks.load_export(veo_dir)
    tracks = veo_tracks.build_tracks(export, IDENTITY)  # positions remain Veo shares here
    clips = []
    for arg in clip_args:
        start, path = arg.split(":", 1)
        clips.append((float(start), json.loads(Path(path).read_text())))

    corners = veo_corners(veo_dir, cam)
    L, W = cam["pitch"]["length"], cam["pitch"]["width"]
    print("Veo's clicked corners lie on the real pitch at (real corner, distance):")
    for (fx, fy), point in corners.items():
        real = np.array([(fx - 0.5) * L, (fy - 0.5) * W])
        print(f"  {'near' if fy == 0 else 'far'} {'left' if fx == 0 else 'right'}: {point[0]:+.1f} / {point[1]:+.1f} m  "
              f"(real {real[0]:+.1f} / {real[1]:+.1f}, {np.linalg.norm(point - real):.1f} m off)")
    H = cv2.getPerspectiveTransform(np.array(list(corners), np.float32), np.array(list(corners.values()), np.float32)).astype(float)

    def fit(H, frac, ground):
        res = least_squares(lambda h: (veo_tracks.to_metres(np.append(h, 1).reshape(3, 3), frac) - ground).ravel(),
                            (H / H[2, 2]).ravel()[:8], loss="soft_l1", f_scale=0.5, x_scale="jac")
        return np.append(res.x, 1).reshape(3, 3)

    for gate in (3.0, 2.0, 1.5, 1.5):
        frac, ground, _ = collect(clips, tracks, H, cam, gate)
        H = fit(H, frac, ground)

    # time offset: the offset at which most positions have a detection within 1 m
    rates = {}
    for offset in np.arange(-1.2, 1.21, 0.2):
        frac, _, total = collect(clips, tracks, H, cam, 1.0, offset)
        rates[round(float(offset), 1)] = len(frac) / max(1, total)
    offset = max(rates, key=rates.get)
    print("Share of assigned positions per time offset (s):", {k: round(v, 3) for k, v in rates.items()})
    for gate in (1.5, 1.5):
        frac, ground, _ = collect(clips, tracks, H, cam, gate, offset)
        H = fit(H, frac, ground)

    frac, ground, total = collect(clips, tracks, H, cam, 3.0, offset)
    err = np.linalg.norm(veo_tracks.to_metres(H, frac) - ground, axis=1)
    frame = veo_tracks.to_metres(H, [[0, 0], [1, 0], [0, 1], [1, 1], [0.5, 0.5]])
    result = {"H": H.tolist(), "timeOffsetS": offset, "pairs": len(err), "positions": total,
              "medianErrorM": float(np.median(err)), "p90ErrorM": float(np.percentile(err, 90)),
              "veoFrame": {"corners": frame[:4].tolist(), "centre": frame[4].tolist()},
              "note": "H maps Veo fractions (x, y) to metres; time in the video = Veo time - timeOffsetS"}
    atomic_write.write_json(out_path, result, indent=1)
    print(f"{len(err)} of {total} Veo positions have a detection within 3 m ({len(err) / total:.0%}); "
          f"distance median {np.median(err):.2f} m, 90 % below {np.percentile(err, 90):.2f} m; time offset {offset:+.1f} s")
    print(f"Veo's field on the real pitch: {np.linalg.norm(frame[1] - frame[0]):.1f} m (near) and {np.linalg.norm(frame[3] - frame[2]):.1f} m (far) long, "
          f"{np.linalg.norm(frame[2] - frame[0]):.1f} m (left) and {np.linalg.norm(frame[3] - frame[1]):.1f} m (right) wide; Veo assumes 105 × 65.4 m")
    print(f"-> {out_path}")


if __name__ == "__main__":
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
