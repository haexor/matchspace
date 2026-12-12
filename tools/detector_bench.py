#!/usr/bin/env python3
"""Compares detection methods (YOLO, SAHI tiles, RF-DETR) for people and ball, each on the same scene videos.

In the end what is measured is what counts: the own tracking (tools/track_players.py, against Veo as a second opinion) and the own
ball search (tools/veo_ball.py). The detection itself only runs here if a method is missing; for YOLO there is tools/veo_detect.py.

    detector_bench.py detect VIDEO OUTPUT.json --method sahi|rfdetr|rfdetr-whole [--weights W.pt] [--task person|ball]
                      [--tile 640] [--overlap 0.25] [--image-size 1280] [--threshold 0.2] [--rf RFDETRMedium] [--frames N]
        Person: output like veo_detect.py (then tools/veo_colors.py). Ball: raw hits for DETECTIONS.json.ballcands.json.
    detector_bench.py measure DETECTIONS.json CAMERA.json VEO_DIR VEO_ALIGN.json START_S [--thresholds 0.2,0.3,0.4] [--tracker NAME]
        Tracking per confidence threshold, with coverage, purity and identity switches against Veo. --tracker scores another
        tracker (registered in known_trackers(), feature 029) by the same numbers; the default is the own tracker.
    detector_bench.py fuse A.json B.json OUTPUT.json [--single 0.5]
        Merge the person detections of two models before tracking.
    detector_bench.py ball-merge A.ball.npz B.ball.npz OUTPUT.npz [BASE_MATCH START_S]
        Fill gaps of ball track A with hits from B (only where the ball can reach them); for measuring only, veo_scene.py does not read it.
        BASE_MATCH and START_S as for veo_ball.py: distance to Veo's ball track.

SAHI, RF-DETR and their dependencies do not belong in the project's environment (RF-DETR pulls its own versions of torch and
transformers); `detect` runs in its own environment. All other commands run in the project's environment.
Licences: SAHI MIT, RF-DETR (sizes Nano to Large) Apache-2.0, Ultralytics weights AGPL-3.0.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import detector_fusion as fusion  # noqa: E402
import video_io  # noqa: E402

BALL_CLASS_YOLO, PERSON_CLASS_YOLO = 32, 0
COCO91 = {"person": 1, "ball": 37}   # RF-DETR returns COCO ids with gaps: person 1, sports ball 37


def sahi_detector(weights, task, size, overlap, image_size, threshold, device):
    from sahi import AutoDetectionModel
    from sahi.predict import get_sliced_prediction
    import cv2
    wanted = PERSON_CLASS_YOLO if task == "person" else BALL_CLASS_YOLO
    model = AutoDetectionModel.from_pretrained(model_type="ultralytics", model_path=weights, confidence_threshold=threshold,
                                               device=device, image_size=image_size)

    def detect(lens):
        result = get_sliced_prediction(cv2.cvtColor(lens, cv2.COLOR_BGR2RGB), model, slice_height=size, slice_width=size,
                                       overlap_height_ratio=overlap, overlap_width_ratio=overlap, perform_standard_pred=True,
                                       postprocess_type="GREEDYNMM", postprocess_match_metric="IOS", postprocess_match_threshold=0.5, verbose=0)
        return [[float(o.bbox.minx), float(o.bbox.miny), float(o.bbox.maxx), float(o.bbox.maxy), float(o.score.value)]
                for o in result.object_prediction_list if o.category.id == wanted]
    return detect


def rfdetr_detector(variant, task, size, overlap, threshold, whole_lens):
    import cv2
    import rfdetr
    from PIL import Image
    model = getattr(rfdetr, variant)()

    def detect(lens):
        height, width = lens.shape[:2]
        origins = [(0, 0)] if whole_lens else [(x, y) for y in fusion.tile_origins(height, size, overlap) for x in fusion.tile_origins(width, size, overlap)]
        crops = [lens[y:y + size, x:x + size] for x, y in origins] if not whole_lens else [lens]
        found = model.predict([Image.fromarray(cv2.cvtColor(c, cv2.COLOR_BGR2RGB)) for c in crops], threshold=threshold)
        found = found if isinstance(found, list) else [found]
        boxes = [[float(b[0]) + x, float(b[1]) + y, float(b[2]) + x, float(b[3]) + y, float(s)]
                 for d, (x, y) in zip(found, origins) for b, c, s in zip(d.xyxy, d.class_id, d.confidence) if int(c) == COCO91[task]]
        return fusion.greedy_nms(boxes, 0.5)
    return detect


def cmd_detect(a):
    import cv2
    if a.method == "sahi":
        detect = sahi_detector(a.weights, a.task, a.tile, a.overlap, a.image_size, a.threshold, a.device)
    else:
        detect = rfdetr_detector(a.rf, a.task, a.tile, a.overlap, a.threshold, a.method == "rfdetr-whole")
    cap = video_io.open_video(a.video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    half = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) // 2
    frames, index = [], 0
    while a.frames == 0 or index < a.frames:
        ok, image = cap.read()
        if not ok:
            break
        left, right = detect(image[:half]), detect(image[half:])
        if a.task == "person":
            frames.append({"frame": index, "t": index / fps, "left": [[round(v, 1) for v in b[:4]] + [b[4]] for b in left],
                           "right": [[round(v, 1) for v in b[:4]] + [b[4]] for b in right]})
        else:
            frames.append([[li, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[4]] for li, boxes in enumerate((left, right)) for b in boxes])
        index += 1
        if index % 150 == 0:
            print(f"{index} frames", flush=True)
    out = ({"video": a.video, "fps": fps, "lensSize": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), half], "frames": frames}
           if a.task == "person" else frames)
    atomic_write.write_json(a.output, out)
    cap.release()
    print(f"{index} frames -> {a.output}")


EVAL_ENV = Path(__file__).parent.parent / "data" / "work" / "eval"   # one environment per candidate (feature 029), never the project's
TRACKER_RUNNER = """
import json, sys
import numpy as np
import supervision as sv
import trackers
algorithm, params, src, dst = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3], sys.argv[4]
data = json.load(open(src))
cls = {"bytetrack": trackers.ByteTrackTracker, "botsort": trackers.BoTSORTTracker, "ocsort": trackers.OCSORTTracker}[algorithm]
if algorithm == "botsort":
    params.setdefault("enable_cmc", False)      # the panorama camera does not move
out = []
for lens in data["lenses"]:                      # one tracker per lens: boxes are in image pixels
    tracker, found = cls(frame_rate=data["fps"], **params), []
    for f, boxes in enumerate(lens):
        b = np.array(boxes, float).reshape(-1, 6)
        d = sv.Detections(xyxy=b[:, :4], confidence=b[:, 4], class_id=np.zeros(len(b), int), data={"row": b[:, 5].astype(int)})
        r = tracker.update(d)
        found += [[f, int(row), int(i)] for row, i in zip(r.data["row"], r.tracker_id) if i >= 0]
    out.append(found)
json.dump(out, open(dst, "w"))
"""


def external_tracker(candidate, algorithm, **params):
    """Adapter for a tracker that lives in its own environment (data/work/eval/CANDIDATE/venv): same call as track_players.track.
    The candidate follows boxes in image pixels, one tracker per lens; it gets the boxes the own tracker would track (on the pitch, inner and
    double boxes removed, track_players.detections), so only the association differs. The foot points of the followed boxes are already
    on the ground in those rows, so the same compare_veo scores both. Tracks of the lenses stay separate (no hand-over at the lens edge)."""
    def track(det, cam):
        import json as _json
        import subprocess
        import tempfile
        import track_players
        python = EVAL_ENV / candidate / "venv" / "bin" / "python"
        if not python.exists():
            sys.exit(f"No environment for {candidate}: {python}")
        rows = track_players.detections(det, cam)
        lenses = [[[[*map(float, r[4:8]), float(det["frames"][f][lens][int(r[8])][4]), i] for i, r in enumerate(fr) if r[3] == li]
                   for f, fr in enumerate(rows)] for li, lens in enumerate(("left", "right"))]
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp, "in.json"), Path(tmp, "out.json")
            atomic_write.write_text(src, _json.dumps({"fps": det["fps"], "lenses": lenses}))
            subprocess.run([str(python), "-W", "ignore", "-c", TRACKER_RUNNER, algorithm, _json.dumps(params), str(src), str(dst)],
                           check=True, env={**os.environ, "CUDA_VISIBLE_DEVICES": ""})
            found = _json.loads(dst.read_text())
        return tracks_from_rows(rows, found, det["fps"])
    return track


def tracks_from_rows(rows, found, fps, min_length_s=1.0):
    """Own result form from followed boxes: found[lens] = [[frame, index of the row in that frame, track number], ...]."""
    grouped = {}
    for li, hits in enumerate(found):
        for f, i, n in hits:
            grouped.setdefault((li, n), {})[f] = rows[f][i]
    out = []
    for frames in grouped.values():
        if (max(frames) - min(frames)) / fps >= min_length_s:
            colours = [int(r[2]) for r in frames.values()]
            out.append({"colour": max(set(colours), key=colours.count), "frames": frames})
    return out


def known_trackers():
    """Trackers `measure` can score by name. `own` is tools/track_players.py; the others are candidates of feature 029 (see their records)."""
    import track_players
    return {"own": track_players.track,
            "bytetrack": external_tracker("roboflow-trackers", "bytetrack"),
            "botsort": external_tracker("roboflow-trackers", "botsort"),
            "ocsort": external_tracker("roboflow-trackers", "ocsort"),
            # variants with the confidence split at 0.3 (the default 0.6 / 0.7 leaves most boxes of a low-confidence detector as "low")
            "bytetrack-tuned": external_tracker("roboflow-trackers", "bytetrack", track_activation_threshold=0.3, high_conf_det_threshold=0.3),
            "botsort-tuned": external_tracker("roboflow-trackers", "botsort", track_activation_threshold=0.3, high_conf_det_threshold=0.3),
            "ocsort-tuned": external_tracker("roboflow-trackers", "ocsort", lost_track_buffer=90, minimum_iou_threshold=0.1, high_conf_det_threshold=0.3)}


def resolve_tracker(name, registry=None):
    registry = known_trackers() if registry is None else registry
    if name not in registry:
        sys.exit(f"Unknown tracker '{name}'; known: {', '.join(sorted(registry))}")
    return registry[name]


def cmd_measure(a):
    import track_players
    import veo_camera
    track = resolve_tracker(a.tracker)
    det = json.loads(Path(a.detections).read_text())
    cam = veo_camera.load(a.camera)
    for threshold in (float(t) for t in a.thresholds.split(",")):
        filtered = fusion.filter_by_confidence(det, threshold)
        result = track(filtered, cam)
        print(f"Confidence >= {threshold}: {len(result)} tracks")
        track_players.compare_veo(result, filtered, a.veo_dir, a.veo_align, a.start)


def cmd_fuse(a):
    fused = fusion.fuse_detections(json.loads(Path(a.a).read_text()), json.loads(Path(a.b).read_text()), single_conf=a.single)
    atomic_write.write_json(a.output, fused)
    print(f"-> {a.output}")


def cmd_ball_merge(a):
    import veo_ball
    first, second = np.load(a.a), np.load(a.b)
    fps = float(first["fps"])
    if abs(fps - float(second["fps"])) > 1e-6:
        sys.exit(f"Frame rates differ: A {fps}, B {float(second['fps'])}")
    merged, added = fusion.merge_ball_tracks(first["pos"], second["pos"], fps)
    print(f"Ball in {int((~np.isnan(first['pos'][:, 0])).sum())} frames (A), {int((~np.isnan(second['pos'][:, 0])).sum())} (B), "
          f"{int((~np.isnan(merged[:, 0])).sum())} merged of {len(merged)}; {added} frames added from B")
    if a.base_match:
        veo_ball.compare_veo(merged, fps, a.base_match, float(a.start))
    atomic_write.save_npz(a.output, pos=merged, fps=fps)
    print(f"-> {a.output}")


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detect")
    d.add_argument("video"); d.add_argument("output")
    d.add_argument("--method", choices=["sahi", "rfdetr", "rfdetr-whole"], required=True)
    d.add_argument("--weights", default="models/yolo11m.pt")
    d.add_argument("--task", choices=["person", "ball"], default="person")
    d.add_argument("--tile", type=int, default=640); d.add_argument("--overlap", type=float, default=0.25)
    d.add_argument("--image-size", type=int, default=1280); d.add_argument("--threshold", type=float, default=0.2)
    d.add_argument("--device", default="cuda:0", help="device for SAHI, e.g. cuda:0 or cpu"); d.add_argument("--rf", default="RFDETRMedium"); d.add_argument("--frames", type=int, default=0)
    d.set_defaults(run=cmd_detect)
    m = sub.add_parser("measure")
    m.add_argument("detections"); m.add_argument("camera"); m.add_argument("veo_dir"); m.add_argument("veo_align"); m.add_argument("start")
    m.add_argument("--thresholds", default="0.2,0.3,0.4")
    m.add_argument("--tracker", default="own", help="tracker to score by name (default: the own tracker, tools/track_players.py)")
    m.set_defaults(run=cmd_measure)
    f = sub.add_parser("fuse")
    f.add_argument("a"); f.add_argument("b"); f.add_argument("output")
    f.add_argument("--single", type=float, default=fusion.SINGLE_CONF)
    f.set_defaults(run=cmd_fuse)
    b = sub.add_parser("ball-merge")
    b.add_argument("a"); b.add_argument("b"); b.add_argument("output"); b.add_argument("base_match", nargs="?"); b.add_argument("start", nargs="?")
    b.set_defaults(run=cmd_ball_merge)
    return p


if __name__ == "__main__":
    args = build_parser().parse_args()
    if args.cmd == "ball-merge" and bool(args.base_match) != bool(args.start):
        sys.exit("BASE_MATCH and START_S belong together")
    args.run(args)
