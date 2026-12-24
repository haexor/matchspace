"""Shirt colour of each body reading: which team does the person read belong to?

In duels the body model often reads the same person twice (the front one), and by the hip position alone it can fall to the wrong path: the red
and the green player stand almost on top of each other in the image. The colour of the trunk decides whose pose it is. What is measured is the mean of the pixels in the
trunk (shoulders to hips, shrunk towards the middle so that arms and background do not enter), as chromaticity (shares of red, green, blue): independent of brightness.
"""
import cv2
import numpy as np

import frame_camera
import video_io

L_SHOULDER, R_SHOULDER, L_HIP, R_HIP = 5, 6, 9, 10
SHRINK = 0.6               # share of the trunk quadrilateral that is measured (towards the middle)
MIN_AREA_PX = 12           # pixels: below this the trunk is too small for a colour
MIN_BRIGHT = 120.0        # sum of R, G, B below which a pixel (dark sleeve, shadow, number) distorts the chromaticity and does not count
ISOLATION_M = 3.0          # m: no other player is this close, for a reading to count as unambiguous for the reference colour
MIN_ROWS = 10              # unambiguous readings from which a path has a reference colour


def chroma(rgb: np.ndarray) -> np.ndarray:
    """Chromaticity: shares of red and green in the sum (blue follows); NaN for black."""
    rgb = np.asarray(rgb, float)
    s = rgb.sum(axis=-1, keepdims=True)
    return np.where(s > 1.0, rgb[..., :2] / np.maximum(s, 1.0), np.nan)


def torso_rgb(image: np.ndarray, kp: np.ndarray) -> np.ndarray:
    """Mean colour in the shrunk trunk quadrilateral of the keypoints kp (70, 2) in the image; NaN if it is too small or outside."""
    quad = kp[[L_SHOULDER, R_SHOULDER, R_HIP, L_HIP]].astype(float)
    centre = quad.mean(axis=0)
    quad = centre + (quad - centre) * SHRINK
    mask = np.zeros(image.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, np.round(quad).astype(np.int32), 255)
    if int((mask > 0).sum()) < MIN_AREA_PX:
        return np.full(3, np.nan)
    px = image[mask > 0].reshape(-1, image.shape[2])[:, :3].astype(float)
    px = px[px.sum(axis=1) >= MIN_BRIGHT]
    return px.mean(axis=0) if len(px) >= MIN_AREA_PX // 2 else np.full(3, np.nan)


def torso_chroma(video: str, body: dict, lenses: int = 2) -> np.ndarray:
    """Chromaticity (n, 2) of the trunk for each row of the body reading (body from tools/veo_body.py); NaN where it cannot be measured.
    lenses: lens images stacked in a video frame (2 for the Veo panorama, 1 for a broadcast clip)."""
    n = len(body["player"])
    out = np.full((n, 2), np.nan)
    cap = video_io.open_video(video)
    ratio = video_io.frame_rate(video) / video_io.SCENE_FPS
    for f in np.unique(body["frame"]):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(f * ratio)))
        ok, image = cap.read()
        if not ok:
            continue
        views = frame_camera.lens_images(image, lenses)
        for r in np.flatnonzero(body["frame"] == f):
            li = int(body["lens"][r])
            lens = cv2.cvtColor(views[li], cv2.COLOR_BGR2RGB)
            out[r] = chroma(torso_rgb(lens, body["kp2d"][r]))
    cap.release()
    return out


def team_of(name: str) -> str:
    return name.split("-")[0]


def references(body: dict, chromas: np.ndarray, tracks: dict, row_of: str = "row") -> dict:
    """Shirt colour per team (identifier before the hyphen: own, opponent, referee): median of the chromaticity of all assigned readings in which no other
    player stood closer than ISOLATION_M. Per path the colour varies a lot (sleeves, number, shadow), per team it is stable, and only the difference
    between the teams decides. body: assigned readings (with `row` = row in chromas, `player` = index in `ids`, `frame`);
    tracks: {identifier: (total, 2)} in metres. Teams with fewer than MIN_ROWS unambiguous readings are missing."""
    ids = list(body["ids"])
    found = {}
    for k, name in enumerate(ids):
        for r in np.flatnonzero(body["player"] == k):
            f = int(body["frame"][r])
            c = chromas[body[row_of][r]]
            if np.isnan(c).any():
                continue
            others = [np.linalg.norm(tracks[o][f] - tracks[name][f]) for o in ids if o != name and not np.isnan(tracks[o][f, 0])]
            if not others or min(others) > ISOLATION_M:
                found.setdefault(team_of(name), []).append(c)
    return {t: np.median(np.array(v), axis=0) for t, v in found.items() if len(v) >= MIN_ROWS and t != "referee"}   # referee not as an opposing colour
