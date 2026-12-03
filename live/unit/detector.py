"""Person, keypoint and ball detection on a unit (R1, R3): one interface, a backend chosen by name.

The ONNX Runtime backend reads the raw head output of the YOLO family, so the same code runs the models the repository already uses
(`yolo11*-pose`: persons with 17 COCO keypoints; `yolo11*`: 80 COCO classes, persons and `sports ball`) and any export with the same layout.
Other runtimes (TensorRT on a Jetson, RKNN on an RK3588) are added as further backends once the evaluation has chosen a board (T028);
until then asking for them raises with a clear message. Confidences are 0 to 1; the unit converts to the wire format.
"""
from dataclasses import dataclass, field

import cv2
import numpy as np

KEYPOINTS = 17
PERSON_CLASS = 0
BALL_CLASS = 32                  # COCO "sports ball"
POSE_ROWS = 4 + 1 + 3 * KEYPOINTS
DETECT_ROWS = 4 + 80


@dataclass
class Person:
    box: tuple                   # x, y, width, height in source pixels
    conf: float
    kp: np.ndarray = field(default_factory=lambda: np.zeros((KEYPOINTS, 3)))   # 17 x (x, y, confidence); zeros when the model has no keypoints


@dataclass
class Ball:
    x: float
    y: float
    r: float
    conf: float


@dataclass
class Result:
    persons: list
    balls: list


class Detector:
    def detect(self, image):
        """Returns a Result for a BGR image."""
        raise NotImplementedError

    def close(self):
        pass


def letterbox(image, size):
    """The image scaled to fit size (width, height) with grey borders; returns (RGB float blob NCHW in 0..1, scale, (pad_x, pad_y))."""
    width, height = size
    h, w = image.shape[:2]
    scale = min(width / w, height / h)
    new_w, new_h = round(w * scale), round(h * scale)
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    pad_x, pad_y = (width - new_w) // 2, (height - new_h) // 2
    canvas = np.full((height, width, 3), 114, np.uint8)
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized
    blob = canvas[:, :, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255.0
    return np.ascontiguousarray(blob), scale, (pad_x, pad_y)


def _nms(boxes, scores, iou):
    if not len(boxes):
        return []
    keep = cv2.dnn.NMSBoxes([[float(v) for v in b] for b in boxes], [float(s) for s in scores], 0.0, iou)
    return [int(i) for i in np.array(keep).reshape(-1)]


class OnnxDetector(Detector):
    def __init__(self, model_path, input_size=(1280, 1280), conf=0.25, ball_conf=0.1, iou=0.5, session_factory=None, providers=None):
        self.input_size, self.conf, self.ball_conf, self.iou = tuple(input_size), conf, ball_conf, iou
        if session_factory is None:
            import onnxruntime as ort
            wanted = providers or ["TensorrtExecutionProvider", "CUDAExecutionProvider", "CPUExecutionProvider"]
            available = [p for p in wanted if p in ort.get_available_providers()]
            session_factory = lambda path: ort.InferenceSession(str(path), providers=available)
        self.session = session_factory(model_path)
        self.input_name = self.session.get_inputs()[0].name

    def detect(self, image):
        blob, scale, (pad_x, pad_y) = letterbox(image, self.input_size)
        raw = np.asarray(self.session.run(None, {self.input_name: blob})[0])
        rows = raw.reshape(raw.shape[-2], raw.shape[-1]) if raw.ndim == 3 else raw
        if rows.shape[0] in (POSE_ROWS, DETECT_ROWS):
            rows = rows.T                                      # (channels, anchors) -> (anchors, channels)
        if rows.shape[1] not in (POSE_ROWS, DETECT_ROWS):
            raise ValueError(f"unsupported model output {tuple(raw.shape)}: expected a YOLO head with {POSE_ROWS} (pose) or {DETECT_ROWS} (detect) values per anchor")
        height, width = image.shape[:2]

        def to_source(x, y):
            return (x - pad_x) / scale, (y - pad_y) / scale

        def box_of(row):
            cx, cy, w, h = row[:4]
            x0, y0 = to_source(cx - w / 2, cy - h / 2)
            x1, y1 = to_source(cx + w / 2, cy + h / 2)
            x0, y0, x1, y1 = max(0.0, x0), max(0.0, y0), min(float(width), x1), min(float(height), y1)
            return (float(x0), float(y0), float(max(0.0, x1 - x0)), float(max(0.0, y1 - y0)))

        pose = rows.shape[1] == POSE_ROWS
        person_scores = rows[:, 4] if pose else rows[:, 4 + PERSON_CLASS]
        candidates = np.flatnonzero(person_scores >= self.conf)
        boxes = [box_of(rows[i]) for i in candidates]
        persons = []
        for k in _nms(boxes, person_scores[candidates], self.iou):
            row = rows[candidates[k]]
            kp = np.zeros((KEYPOINTS, 3))
            if pose:
                for j in range(KEYPOINTS):
                    x, y = to_source(row[5 + 3 * j], row[6 + 3 * j])
                    kp[j] = (x, y, row[7 + 3 * j])
            persons.append(Person(boxes[k], float(person_scores[candidates[k]]), kp))
        balls = []
        if not pose:
            ball_scores = rows[:, 4 + BALL_CLASS]
            candidates = np.flatnonzero(ball_scores >= self.ball_conf)
            boxes = [box_of(rows[i]) for i in candidates]
            for k in _nms(boxes, ball_scores[candidates], self.iou):
                x, y, w, h = boxes[k]
                balls.append(Ball(x + w / 2, y + h / 2, (w + h) / 4, float(ball_scores[candidates[k]])))
        return Result(persons, balls)


class Combined(Detector):
    """Persons and keypoints from one detector, balls from another (a pose model has no ball class)."""

    def __init__(self, people, ball):
        self.people, self.ball = people, ball

    def detect(self, image):
        return Result(self.people.detect(image).persons, self.ball.detect(image).balls)

    def close(self):
        self.people.close()
        self.ball.close()


BACKENDS = {"onnx": OnnxDetector}
PLANNED = ("tensorrt", "rknn")       # added for the board that T028 chooses


def create(backend, model_path, **options):
    """The detector of the named backend (the LIVE detector switch)."""
    if backend in BACKENDS:
        return BACKENDS[backend](model_path, **options)
    if backend in PLANNED:
        raise NotImplementedError(f"the {backend} backend is added once the board evaluation (T028) has chosen a board")
    raise ValueError(f"unknown detector backend {backend!r}; choose one of {', '.join(sorted(BACKENDS))}")
