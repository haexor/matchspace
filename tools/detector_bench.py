#!/usr/bin/env python3
"""Vergleicht Erkennungsverfahren (YOLO, SAHI-Kacheln, RF-DETR) für Personen und Ball, jeweils auf denselben Szenenvideos.

Gemessen wird am Ende, was zählt: das eigene Tracking (tools/track_players.py, gegen Veo als zweite Meinung) und die eigene
Ballsuche (tools/veo_ball.py). Die Erkennung selbst läuft hier nur, wenn ein Verfahren fehlt; für YOLO gibt es tools/veo_detect.py.

    detector_bench.py erkennen VIDEO AUSGABE.json --verfahren sahi|rfdetr|rfdetr-ganz [--gewichte W.pt] [--aufgabe person|ball]
                      [--kachel 640] [--ueberlapp 0.25] [--bildgroesse 1280] [--schwelle 0.2] [--rf RFDETRMedium] [--bilder N]
        Person: Ausgabe wie veo_detect.py (danach tools/veo_colors.py). Ball: Rohtreffer für DETEKTIONEN.json.ballcands.json.
    detector_bench.py messen DETEKTIONEN.json KAMERA.json VEO_ORDNER VEO_ALIGN.json START_S [--schwellen 0.2,0.3,0.4]
        Tracking je Sicherheitsschwelle, mit Abdeckung, Reinheit und Identitätswechseln gegen Veo.
    detector_bench.py verschmelzen A.json B.json AUSGABE.json [--einzel 0.5]
        Personenerkennungen zweier Modelle vor dem Tracking verbinden.
    detector_bench.py ball-verbinden A.ball.npz B.ball.npz AUSGABE.npz [BASIS_SPIEL START_S]
        Lücken der Ballspur A mit Treffern aus B füllen (nur wo der Ball sie erreichen kann); nur zum Messen, veo_scene.py liest es nicht.
        BASIS_SPIEL und START_S wie bei veo_ball.py: Abstand zu Veos Ballspur.

SAHI, RF-DETR und ihre Abhängigkeiten gehören nicht in die Umgebung des Projekts (RF-DETR zieht eigene Versionen von torch und
transformers); `erkennen` läuft in einer eigenen Umgebung. Alle anderen Befehle laufen in der Umgebung des Projekts.
Lizenzen: SAHI MIT, RF-DETR (Größen Nano bis Large) Apache-2.0, Ultralytics-Gewichte AGPL-3.0.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import detector_fusion as fusion  # noqa: E402
import video_io  # noqa: E402

BALL_CLASS_YOLO, PERSON_CLASS_YOLO = 32, 0
COCO91 = {"person": 1, "ball": 37}   # RF-DETR liefert COCO-Nummern mit Lücken: Person 1, sports ball 37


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
    if a.verfahren == "sahi":
        detect = sahi_detector(a.gewichte, a.aufgabe, a.kachel, a.ueberlapp, a.bildgroesse, a.schwelle, a.geraet)
    else:
        detect = rfdetr_detector(a.rf, a.aufgabe, a.kachel, a.ueberlapp, a.schwelle, a.verfahren == "rfdetr-ganz")
    cap = video_io.open_video(a.video)
    if not cap.isOpened():
        sys.exit(f"Video lässt sich nicht öffnen: {a.video}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    half = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) // 2
    frames, index = [], 0
    while a.bilder == 0 or index < a.bilder:
        ok, image = cap.read()
        if not ok:
            break
        left, right = detect(image[:half]), detect(image[half:])
        if a.aufgabe == "person":
            frames.append({"frame": index, "t": index / fps, "left": [[round(v, 1) for v in b[:4]] + [b[4]] for b in left],
                           "right": [[round(v, 1) for v in b[:4]] + [b[4]] for b in right]})
        else:
            frames.append([[li, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[4]] for li, boxes in enumerate((left, right)) for b in boxes])
        index += 1
        if index % 150 == 0:
            print(f"{index} Bilder", flush=True)
    out = ({"video": a.video, "fps": fps, "lensSize": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), half], "frames": frames}
           if a.aufgabe == "person" else frames)
    Path(a.ausgabe).write_text(json.dumps(out))
    cap.release()
    print(f"{index} Bilder -> {a.ausgabe}")


def cmd_measure(a):
    import track_players
    import veo_camera
    det = json.loads(Path(a.detektionen).read_text())
    cam = veo_camera.load(a.kamera)
    for threshold in (float(t) for t in a.schwellen.split(",")):
        filtered = fusion.filter_by_confidence(det, threshold)
        result = track_players.track(filtered, cam)
        print(f"Sicherheit >= {threshold}: {len(result)} Spuren")
        track_players.compare_veo(result, filtered, a.veo_ordner, a.veo_align, a.start)


def cmd_fuse(a):
    fused = fusion.fuse_detections(json.loads(Path(a.a).read_text()), json.loads(Path(a.b).read_text()), single_conf=a.einzel)
    Path(a.ausgabe).write_text(json.dumps(fused))
    print(f"-> {a.ausgabe}")


def cmd_ball_merge(a):
    import veo_ball
    first, second = np.load(a.a), np.load(a.b)
    fps = float(first["fps"])
    if abs(fps - float(second["fps"])) > 1e-6:
        sys.exit(f"Bildrate verschieden: A {fps}, B {float(second['fps'])}")
    merged, added = fusion.merge_ball_tracks(first["pos"], second["pos"], fps)
    print(f"Ball in {int((~np.isnan(first['pos'][:, 0])).sum())} Bildern (A), {int((~np.isnan(second['pos'][:, 0])).sum())} (B), "
          f"{int((~np.isnan(merged[:, 0])).sum())} verbunden von {len(merged)}; {added} Bilder aus B ergänzt")
    if a.basis_spiel:
        veo_ball.compare_veo(merged, fps, a.basis_spiel, float(a.start))
    np.savez_compressed(a.ausgabe, pos=merged, fps=fps)
    print(f"-> {a.ausgabe}")


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="befehl", required=True)
    d = sub.add_parser("erkennen")
    d.add_argument("video"); d.add_argument("ausgabe")
    d.add_argument("--verfahren", choices=["sahi", "rfdetr", "rfdetr-ganz"], required=True)
    d.add_argument("--gewichte", default="models/yolo11m.pt")
    d.add_argument("--aufgabe", choices=["person", "ball"], default="person")
    d.add_argument("--kachel", type=int, default=640); d.add_argument("--ueberlapp", type=float, default=0.25)
    d.add_argument("--bildgroesse", type=int, default=1280); d.add_argument("--schwelle", type=float, default=0.2)
    d.add_argument("--geraet", default="cuda:0", help="Gerät für SAHI, z. B. cuda:0 oder cpu"); d.add_argument("--rf", default="RFDETRMedium"); d.add_argument("--bilder", type=int, default=0)
    d.set_defaults(run=cmd_detect)
    m = sub.add_parser("messen")
    m.add_argument("detektionen"); m.add_argument("kamera"); m.add_argument("veo_ordner"); m.add_argument("veo_align"); m.add_argument("start")
    m.add_argument("--schwellen", default="0.2,0.3,0.4")
    m.set_defaults(run=cmd_measure)
    f = sub.add_parser("verschmelzen")
    f.add_argument("a"); f.add_argument("b"); f.add_argument("ausgabe")
    f.add_argument("--einzel", type=float, default=fusion.SINGLE_CONF)
    f.set_defaults(run=cmd_fuse)
    b = sub.add_parser("ball-verbinden")
    b.add_argument("a"); b.add_argument("b"); b.add_argument("ausgabe"); b.add_argument("basis_spiel", nargs="?"); b.add_argument("start", nargs="?")
    b.set_defaults(run=cmd_ball_merge)
    return p


if __name__ == "__main__":
    args = build_parser().parse_args()
    if args.befehl == "ball-verbinden" and bool(args.basis_spiel) != bool(args.start):
        sys.exit("BASIS_SPIEL und START_S gehören zusammen")
    args.run(args)
