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


def known_trackers():
    """Trackers `measure` can score by name. Candidate trackers (feature 029) register their adapter here; `own` is tools/track_players.py."""
    import track_players
    return {"own": track_players.track}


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
