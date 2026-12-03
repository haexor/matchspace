import unittest

import numpy as np

from live.unit import detector

SIZE = (640, 640)
IMAGE = np.zeros((1080, 1920, 3), np.uint8)       # letterbox: scale 1/3, bars of 140 px above and below


class FakeInput:
    name = "images"


class FakeSession:
    def __init__(self, output):
        self.output, self.seen = output, []

    def get_inputs(self):
        return [FakeInput()]

    def run(self, names, feed):
        self.seen.append(feed["images"].shape)
        return [self.output]


def pose_row(cx, cy, w, h, score, kp_value=(0.0, 0.0, 0.0)):
    row = np.zeros(detector.POSE_ROWS)
    row[:5] = (cx, cy, w, h, score)
    for j in range(17):
        row[5 + 3 * j:8 + 3 * j] = (cx + j, cy + j, 0.9) if kp_value == (0.0, 0.0, 0.0) else kp_value
    return row


def detect_row(cx, cy, w, h, person=0.0, ball=0.0):
    row = np.zeros(detector.DETECT_ROWS)
    row[:4] = (cx, cy, w, h)
    row[4 + detector.PERSON_CLASS] = person
    row[4 + detector.BALL_CLASS] = ball
    return row


def make(rows, transpose=True):
    out = np.array(rows)
    return (out.T if transpose else out)[None]            # YOLO heads are (1, channels, anchors)


def build(rows, **options):
    session = FakeSession(make(rows))
    return detector.OnnxDetector("m.onnx", input_size=SIZE, session_factory=lambda p: session, **options), session


class LetterboxTest(unittest.TestCase):
    def test_blob_shape_scale_and_padding(self):
        blob, scale, pad = detector.letterbox(IMAGE, SIZE)
        self.assertEqual(blob.shape, (1, 3, 640, 640))
        self.assertAlmostEqual(scale, 1 / 3)
        self.assertEqual(pad, (0, 140))
        self.assertTrue(0.0 <= blob.min() and blob.max() <= 1.0)

    def test_channels_are_rgb(self):
        image = np.zeros((640, 640, 3), np.uint8)
        image[:, :, 2] = 255                                   # BGR red
        blob, _, _ = detector.letterbox(image, SIZE)
        self.assertEqual(blob[0, 0, 320, 320], 1.0)


class PoseDecodeTest(unittest.TestCase):
    def test_person_box_and_keypoints_in_source_pixels(self):
        det, session = build([pose_row(320, 320, 60, 120, 0.9)])
        result = det.detect(IMAGE)
        self.assertEqual(session.seen, [(1, 3, 640, 640)])
        self.assertEqual(len(result.persons), 1)
        person = result.persons[0]
        self.assertAlmostEqual(person.conf, 0.9)
        np.testing.assert_allclose(person.box, (870.0, 360.0, 180.0, 360.0), atol=1e-6)
        np.testing.assert_allclose(person.kp[0][:2], ((320 - 0) * 3, (320 - 140) * 3), atol=1e-6)
        self.assertEqual(person.kp.shape, (17, 3))
        self.assertEqual(result.balls, [])

    def test_low_confidence_is_dropped_and_overlaps_are_merged(self):
        det, _ = build([pose_row(300, 300, 60, 120, 0.9), pose_row(302, 300, 60, 120, 0.8), pose_row(500, 300, 60, 120, 0.1),
                        pose_row(100, 400, 60, 120, 0.7)])
        result = det.detect(IMAGE)
        self.assertEqual(sorted(round(p.conf, 1) for p in result.persons), [0.7, 0.9])

    def test_boxes_are_clipped_to_the_image(self):
        det, _ = build([pose_row(630, 150, 100, 100, 0.9)])
        x, y, w, h = det.detect(IMAGE).persons[0].box
        self.assertLessEqual(x + w, 1920.0)
        self.assertGreaterEqual(y, 0.0)

    def test_output_without_transpose_is_accepted(self):
        session = FakeSession(make([pose_row(320, 320, 60, 120, 0.9)], transpose=False))
        det = detector.OnnxDetector("m.onnx", input_size=SIZE, session_factory=lambda p: session)
        self.assertEqual(len(det.detect(IMAGE).persons), 1)


class DetectDecodeTest(unittest.TestCase):
    def test_persons_without_keypoints_and_balls(self):
        det, _ = build([detect_row(320, 320, 60, 120, person=0.8), detect_row(160, 300, 12, 12, ball=0.4)])
        result = det.detect(IMAGE)
        self.assertEqual(len(result.persons), 1)
        self.assertEqual(float(result.persons[0].kp[:, 2].max()), 0.0)
        self.assertEqual(len(result.balls), 1)
        ball = result.balls[0]
        self.assertAlmostEqual(ball.x, 480.0)
        self.assertAlmostEqual(ball.y, (300 - 140) * 3.0)
        self.assertAlmostEqual(ball.r, 18.0)

    def test_ball_threshold_is_separate(self):
        det, _ = build([detect_row(160, 300, 12, 12, ball=0.15)], ball_conf=0.2)
        self.assertEqual(det.detect(IMAGE).balls, [])

    def test_unsupported_output_is_refused(self):
        session = FakeSession(np.zeros((1, 10, 20)))
        det = detector.OnnxDetector("m.onnx", input_size=SIZE, session_factory=lambda p: session)
        with self.assertRaises(ValueError):
            det.detect(IMAGE)


class CombinedAndFactoryTest(unittest.TestCase):
    def test_combined_takes_persons_and_balls_from_different_models(self):
        people, _ = build([pose_row(320, 320, 60, 120, 0.9)])
        ball, _ = build([detect_row(160, 300, 12, 12, person=0.9, ball=0.5)])
        result = detector.Combined(people, ball).detect(IMAGE)
        self.assertEqual((len(result.persons), len(result.balls)), (1, 1))
        self.assertEqual(result.persons[0].kp[0][2], 0.9)       # from the pose model

    def test_backend_switch(self):
        det = detector.create("onnx", "m.onnx", input_size=SIZE, session_factory=lambda p: FakeSession(make([pose_row(1, 1, 1, 1, 0.0)])))
        self.assertIsInstance(det, detector.OnnxDetector)
        for planned in ("tensorrt", "rknn"):
            with self.assertRaises(NotImplementedError):
                detector.create(planned, "m")
        with self.assertRaises(ValueError):
            detector.create("quantum", "m")

    def test_real_onnxruntime_is_importable_for_the_default_session(self):
        import onnxruntime
        self.assertIn("CPUExecutionProvider", onnxruntime.get_available_providers())


if __name__ == "__main__":
    unittest.main()
