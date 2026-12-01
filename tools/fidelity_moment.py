#!/usr/bin/env python3
"""One moment of the fidelity report: every visible player, the ball and the pitch measured, the same against the twin frame for the noise,
and the moments put together into the report body (helper module of tools/fidelity_report.py; research R2-R6 of specs/019)."""
from dataclasses import dataclass, field
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import appearance  # noqa: E402
import fidelity_measure as fm  # noqa: E402
import fidelity_scores as fs  # noqa: E402
import veo_camera  # noqa: E402

FREE_PAD = 9        # px: the free pitch keeps this distance from every person and figure
LINE_REACH = 6      # px: how far the line tracer looks to the side


@dataclass
class Context:
    cam: dict
    lens: str
    lens_index: int
    box: tuple
    meta: dict
    tracks: np.ndarray
    entities: list
    players: list
    ball: dict
    region_name: str = "region"      # crops/<frame>/<region_name>.jpg; "region" for the first lens, "region-<lens>" for another
    _ground: tuple = field(default=None, repr=False)

    def ground(self):
        """(pitch x (H, W), inside the pitch (H, W) bool) of every region pixel."""
        if self._ground is None:
            x0, y0, w, h = self.box
            u, v = np.meshgrid(np.arange(x0, x0 + w, dtype=float), np.arange(y0, y0 + h, dtype=float))
            g, _ = veo_camera.to_ground(self.cam, self.lens, np.column_stack([u.ravel(), v.ravel()]))
            gx, gy = g[:, 0].reshape(h, w), g[:, 1].reshape(h, w)
            pitch = self.meta["pitch"]
            with np.errstate(invalid="ignore"):
                inside = (np.abs(gx) <= pitch["length"] / 2) & (np.abs(gy) <= pitch["width"] / 2)
            self._ground = (np.nan_to_num(gx), inside)
        return self._ground


def camera_check(ctx: Context, background, video_image):
    """Median distance (px) of the pitch lines in the rendered background and in the video frame (fidelity_measure.line_offset)."""
    pitch = ctx.cam.get("pitch") or ctx.meta["pitch"]
    x0, y0 = ctx.box[0], ctx.box[1]
    curves = []
    for name, pts in veo_camera.model_lines(pitch["length"], pitch["width"]).items():
        inner = pts.copy()
        inner[:, :2] *= 1 - 0.5 / np.maximum(np.linalg.norm(pts[:, :2], axis=1, keepdims=True), 1.0)
        uv = veo_camera.project(ctx.cam, ctx.lens, pts) - [x0, y0]
        inside = veo_camera.project(ctx.cam, ctx.lens, inner) - [x0, y0]
        curves.append((uv, inside, name in veo_camera.BOUNDARY))
    return fm.line_offset(veo_camera.brightness(background), veo_camera.brightness(video_image), curves, LINE_REACH)


def _shift(image, dx, dy):
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    flags = cv2.INTER_NEAREST
    if image.dtype == bool:
        return cv2.warpAffine(image.astype(np.uint8), m, (image.shape[1], image.shape[0]), flags=flags) > 0
    return cv2.warpAffine(image, m, (image.shape[1], image.shape[0]), flags=flags, borderMode=cv2.BORDER_REPLICATE)


def _entity(ctx: Context, pid):
    return next(e for e in ctx.meta["entities"] if e["id"] == pid)


def measure(ctx: Context, frame: int, render: dict, video: dict) -> dict:
    """The moment's entry (players, ball, pitch) plus its twin items and the images for the crops (keys starting with '_')."""
    render_lab, video_lab, twin_lab = fm.to_lab(render["beauty"]), fm.to_lab(video["image"]), fm.to_lab(video["twin"])
    code, region = fm.decode_ids(render["ids"])
    sil = fm.silhouettes(code, ctx.entities)
    masks, twin_masks = video["masks"], video["twinMasks"]
    players, twins, crops = [], [], []
    for pid in ctx.players:
        mi = video["assign"].get(pid)
        vm = masks[mi] if mi is not None else None
        drawn = pid in sil
        if not drawn and vm is None:
            continue                                          # not in the picture at this moment
        e = _entity(ctx, pid)
        flags = {"uncertain": bool(e.get("uncertain", False)), "numberUnread": e.get("number") is None}
        visible = sil.get(pid)
        solo_img = render["solo"].get(pid)
        solo = fm.decode_ids(solo_img)[0] == ctx.entities.index(pid) + 1 if solo_img is not None else visible
        kp = video["kp"].get(pid)
        cover = fm.covered(fm.kp_box(kp) if kp is not None else None, [m for i, m in enumerate(masks) if i != mi])
        pe = None
        if drawn and vm is not None and solo is not None and solo.any():
            br, bv = fm.base_point(solo), fm.base_point(vm)
            pe = fm.position_error(ctx.cam, ctx.lens, ctx.box, br, bv) if br and bv else None
        reason = fm.measurable(drawn, solo, visible, vm, cover, pe is not None)
        if reason:
            players.append({"id": pid, "status": "notMeasurable", "reason": reason, **flags})
            continue
        regionmap = np.where(visible, region, -1)
        cr, cv = fm.centroid(visible), fm.centroid(vm)
        entry = {"id": pid, "status": "measured", "reason": None, **flags, **{k: fs.rnd(v) for k, v in pe.items()},
                 "centroidPx": [fs.rnd(cr[0] - cv[0]), fs.rnd(cr[1] - cv[1])], "iou": fs.rnd(fm.iou(visible, vm)),
                 "deltaE": {k: fs.rnd(v) for k, v in fm.region_colours(render_lab, video_lab, regionmap, vm).items()},
                 "crop": f"crops/{frame:04d}/{pid}.png"}
        players.append(entry)
        crops.append((pid, visible, vm))
        ti = video["twinAssign"].get(pid)
        if ti is not None:
            ct = fm.centroid(twin_masks[ti])
            dx, dy = round(cv[0] - ct[0]), round(cv[1] - ct[1])       # 33 ms of motion is not noise
            tm = _shift(twin_masks[ti], dx, dy)
            bt = fm.base_point(tm)
            tpe = fm.position_error(ctx.cam, ctx.lens, ctx.box, bt, fm.base_point(vm)) if bt else None
            twins.append({"id": pid, "status": "measured", **(tpe or {}), "iou": fm.iou(tm, vm),
                          "deltaE": fm.region_colours(None, video_lab, regionmap, vm & tm, _shift(twin_lab, dx, dy))})
    # ball
    bi = next((i for i, e in enumerate(ctx.meta["entities"]) if e["kind"] == "ball"), None)
    ball = {"status": "notMeasurable", "reason": "noPose"}
    if bi is not None and frame < len(ctx.tracks) and not np.isnan(ctx.tracks[frame, bi, 0]):
        world = np.asarray(ctx.tracks[frame, bi], float)
        px = ctx.ball["pixel"]
        detected = px[video["videoFrame"]] if video["videoFrame"] < len(px) else None
        mpp = appearance.metres_per_pixel(ctx.cam, ctx.lens_index, world[None, :2])[0]
        ball = fm.ball_error(ctx.cam, ctx.lens_index, world, detected, mpp)
        ball = {k: (fs.rnd(v) if isinstance(v, float) else v) for k, v in ball.items()}
    # pitch
    gx, inside = ctx.ground()
    people = np.zeros(code.shape, bool)
    for m in list(masks) + list(twin_masks):
        people |= m
    people |= code > 0
    free = inside & ~(cv2.dilate(people.astype(np.uint8), np.ones((2 * FREE_PAD + 1,) * 2, np.uint8)) > 0)
    pitch = fm.pitch_stats(render_lab, video_lab, free, gx)
    twin_pitch = fm.pitch_stats(twin_lab, video_lab, free, gx)
    entry = {"frame": frame, "videoFrame": video["videoFrame"], "twinFrame": video["twinFrame"],
             "time": fs.rnd(frame / ctx.meta["fps"]), "region": f"crops/{frame:04d}/{ctx.region_name}.jpg", "players": players, "ball": ball,
             "pitch": {k: fs.rnd(v) for k, v in pitch.items()} if pitch else None, "shadows": None}
    return {"entry": entry, "twins": twins, "twinPitch": twin_pitch,
            "_images": {"frame": frame, "name": ctx.region_name, "beauty": render["beauty"], "video": video["image"],
                        "renderLab": render_lab.astype(np.float32), "videoLab": video_lab.astype(np.float32), "crops": crops}}


def _rank(p):
    return 0 if p["status"] == "measured" else 1 if p.get("reason") != "noPose" else 2


def merge(parts: list) -> dict:
    """One moment from its regions (one per lens, the first lens first): per player the entry of the region that measures the player (else
    the one with the most telling reason), its twin items; the ball measured anywhere; the pitch as the mean of the regions; all region images."""
    if len(parts) == 1:
        return {**parts[0], "entry": {**parts[0]["entry"], "regions": [parts[0]["entry"]["region"]]}, "_images": [parts[0]["_images"]]}
    chosen = {}
    for k, r in enumerate(parts):
        for p in r["entry"]["players"]:
            if p["id"] not in chosen or _rank(p) < _rank(chosen[p["id"]][1]):
                chosen[p["id"]] = (k, p)
    order = [pid for r in parts for pid in (p["id"] for p in r["entry"]["players"])]
    players = [chosen[pid][1] for pid in dict.fromkeys(order)]
    twins = [t for k, r in enumerate(parts) for t in r["twins"] if chosen.get(t["id"], (None,))[0] == k]
    ball = min((r["entry"]["ball"] for r in parts), key=lambda b: 0 if b.get("status") == "measured" else 1)

    def mean(items):
        items = [i for i in items if i]
        if not items:
            return None
        return {key: fs.rnd(np.mean([i[key] for i in items if i.get(key) is not None]))
                if any(i.get(key) is not None for i in items) else None for key in items[0]}

    first = parts[0]["entry"]
    entry = {**first, "players": players, "ball": ball, "pitch": mean([r["entry"]["pitch"] for r in parts]),
             "regions": [r["entry"]["region"] for r in parts]}
    for r in parts:
        r["_images"]["crops"] = [c for c in r["_images"]["crops"] if chosen.get(c[0], (None,))[0] == parts.index(r)]
    return {"entry": entry, "twins": twins, "twinPitch": mean([r["twinPitch"] for r in parts]), "_images": [r["_images"] for r in parts]}


def assemble(results: list, ctx: Context) -> dict:
    """noiseFloor, tolerances, summary, moments and notMeasurable of the report from the measured moments."""
    moments = [r["entry"] for r in results]
    items = [fs.item_values(p) for m in moments for p in m["players"] if p["status"] == "measured"]
    items += [{"ballM": m["ball"]["errorM"]} for m in moments if m["ball"].get("status") == "measured"]
    twin_items = [fs.item_values(t) for r in results for t in r["twins"]]
    twin_items += [{"pitch.deltaE": r["twinPitch"]["deltaE"]} for r in results if r["twinPitch"]]
    floor, tol = fs.noise(twin_items)
    summary = fs.summarise(items)
    pitches = [m["pitch"] for m in moments if m["pitch"]]
    summary["pitch"] = {k: fs.rnd(np.mean([p[k] for p in pitches if p.get(k) is not None]))
                        if any(p.get(k) is not None for p in pitches) else None
                        for k in ("deltaE", "contrastRatio", "stripeCorrelation")} if pitches else None
    summary["shadows"] = None
    summary["score"] = fs.score(summary, floor)
    flat = [p for m in moments for p in m["players"]]
    summary["counts"] = {"measured": sum(p["status"] == "measured" for p in flat),
                         "notMeasurable": sum(p["status"] != "measured" for p in flat),
                         "uncertain": sum(bool(p.get("uncertain")) for p in flat),
                         "numberUnread": sum(bool(p.get("numberUnread")) for p in flat)}
    not_measurable = [{"frame": m["frame"], "id": p["id"], "reason": p["reason"]} for m in moments for p in m["players"]
                      if p["status"] != "measured"]
    return {"noiseFloor": floor, "tolerances": tol, "summary": summary, "moments": moments, "notMeasurable": not_measurable}
