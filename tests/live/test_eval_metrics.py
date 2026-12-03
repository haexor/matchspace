import unittest

import numpy as np

from live.calib import extrinsics
from live.eval import metrics, reference
from live.fusion import triangulate
from tests.live.synthetic import K, NO_DIST

SIZE = (1920, 1080)


def make_run(unit_id, eye, frames):
    camera = triangulate.Camera(K, NO_DIST, extrinsics.look_at_pose(eye, (0.0, 0.0, 0.0)), width=SIZE[0])
    return metrics.UnitRun(unit_id, camera, SIZE, frames)


def person_at(run, point, height_px=90.0, keypoints=17, shift=(0.0, 0.0)):
    pixel, _ = extrinsics.project(run.camera.pose, run.camera.camera_matrix, run.camera.dist_coeffs, point)
    u, v = pixel[0] + shift
    return {"box": [u - height_px / 6, v - height_px, height_px / 3, height_px], "conf": 0.9,
            "kp": [[u, v - height_px / 2, 0.9 if i < keypoints else 0.1] for i in range(17)]}


def ref(*points):
    return reference.parse({"points": list(points)})


def frames_for(run, times, make):
    return [{"time": t, "persons": make(run), "ball": []} for t in times]


TIMES = [k * 0.1 for k in range(0, 31)]               # 10 fps for three seconds
PERSON = {"id": "a", "kind": "person", "position": [10.0, 5.0, 0.0], "from": 0.0, "to": 2.0}


class DetectionTest(unittest.TestCase):
    def runs(self, make, eyes=((0.0, -42.0, 5.0), (0.0, 42.0, 5.0))):
        runs = []
        for i, eye in enumerate(eyes):
            run = make_run(f"u{i}", eye, [])
            run.frames = frames_for(run, TIMES, lambda r: make(r))
            runs.append(run)
        return runs

    def test_perfect_detections(self):
        point = np.array(PERSON["position"])
        got = metrics.measure(self.runs(lambda r: [person_at(r, point)]), ref(PERSON))
        self.assertEqual(got["fusedRate"]["rate"], 1.0)
        self.assertEqual(got["keypointRate"]["rate"], 1.0)
        self.assertLess(got["error3d"]["median"], 0.1)
        self.assertEqual(got["error3d"]["count"], 11)
        self.assertTrue(metrics.meets_sc005(got))
        rates = [b["rate"] for b in got["detectionRate"].values() if b["opportunities"]]
        self.assertTrue(rates and all(r == 1.0 for r in rates))

    def test_missed_person_lowers_rate(self):
        point = np.array(PERSON["position"])
        got = metrics.measure(self.runs(lambda r: [person_at(r, point)] if r.unit_id == "u0" else []), ref(PERSON))
        self.assertEqual(got["fusedRate"]["rate"], 0.0)
        self.assertEqual(got["error3d"]["count"], 0)
        self.assertEqual(got["error1u"]["count"], 11)
        self.assertFalse(metrics.meets_sc005(got))
        total = sum(b["opportunities"] for b in got["detectionRate"].values())
        hits = sum(b["hits"] for b in got["detectionRate"].values())
        self.assertEqual((hits, total), (11, 22))

    def test_a_person_far_from_the_reference_is_not_a_hit(self):
        wrong = np.array([20.0, 5.0, 0.0])
        got = metrics.measure(self.runs(lambda r: [person_at(r, wrong)]), ref(PERSON))
        self.assertEqual(sum(b["hits"] for b in got["detectionRate"].values()), 0)

    def test_keypoint_rate_counts_confident_points(self):
        point = np.array(PERSON["position"])
        got = metrics.measure(self.runs(lambda r: [person_at(r, point, keypoints=13)]), ref(PERSON))
        self.assertAlmostEqual(got["keypointRate"]["rate"], 13 / 17)

    def test_distance_bands(self):
        point = np.array([0.0, 20.0, 0.0])                 # 62 m from the south unit, 22 m from the north one
        far = {"id": "f", "kind": "person", "position": list(point), "from": 0.0, "to": 1.0}
        got = metrics.measure(self.runs(lambda r: [person_at(r, point)]), ref(far))
        self.assertEqual(got["detectionRate"]["0-30"]["opportunities"], 6)
        self.assertEqual(got["detectionRate"]["60-90"]["opportunities"], 6)

    def test_a_person_out_of_view_is_no_opportunity(self):
        out = {"id": "o", "kind": "person", "position": [60.0, 0.0, 0.0], "from": 0.0, "to": 1.0}
        got = metrics.measure(self.runs(lambda r: []), ref(out))
        self.assertEqual(sum(b["opportunities"] for b in got["detectionRate"].values()), 0)
        self.assertIsNone(got["fusedRate"]["rate"])
        self.assertFalse(metrics.meets_sc005(got))

    def test_missing_frames_are_no_opportunity(self):
        run = make_run("u0", (0.0, -42.0, 5.0), [])
        got = metrics.measure([run], ref(PERSON))
        self.assertEqual(sum(b["opportunities"] for b in got["detectionRate"].values()), 0)

    def test_systematic_error_shows_in_error3d(self):
        point = np.array(PERSON["position"])
        got = metrics.measure(self.runs(lambda r: [person_at(r, point + np.array([0.0, 0.6, 0.0]))]), ref(PERSON))
        self.assertGreater(got["error3d"]["median"], 0.3)


class BallTest(unittest.TestCase):
    def test_ball_rate_and_error(self):
        spot = np.array([5.0, 2.0, 0.11])
        item = {"id": "b", "kind": "ball", "position": list(spot), "from": 0.0, "to": 1.0}
        runs = []
        for i, eye in enumerate(((0.0, -42.0, 5.0), (0.0, 42.0, 5.0))):
            run = make_run(f"u{i}", eye, [])
            pixel, _ = extrinsics.project(run.camera.pose, K, NO_DIST, spot)
            ball = [{"x": pixel[0][0] + 1.0, "y": pixel[0][1], "r": 4, "conf": 0.8}]
            run.frames = [{"time": t, "persons": [], "ball": ball if t < 0.5 else []} for t in TIMES]
            runs.append(run)
        got = metrics.measure(runs, ref(item))
        self.assertAlmostEqual(got["ballRate"]["rate"], 6 / 12)
        self.assertLess(got["ballError3d"]["median"], 0.2)


if __name__ == "__main__":
    unittest.main()
