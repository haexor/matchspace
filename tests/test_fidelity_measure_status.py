import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import fidelity_measure as fm


def person(shape, x0, y0, x1, y1):
    m = np.zeros(shape, bool)
    m[y0:y1, x0:x1] = True
    return m


def keypoints(x0, y0, x1, y1, conf=0.9):
    """17 keypoints spread over a box."""
    rng = np.random.default_rng(3)
    u = rng.uniform(x0 + 1, x1 - 1, 17)
    v = rng.uniform(y0 + 1, y1 - 1, 17)
    return np.column_stack([u, v, np.full(17, conf)])


class AssignTest(unittest.TestCase):
    shape = (100, 200)

    def test_each_player_gets_the_mask_with_most_of_his_keypoints(self):
        masks = [person(self.shape, 10, 10, 40, 90), person(self.shape, 100, 10, 130, 90)]
        out = fm.assign_masks(masks, {"a": keypoints(100, 10, 130, 90), "b": keypoints(10, 10, 40, 90)})
        self.assertEqual(out, {"a": 1, "b": 0})

    def test_low_confidence_keypoints_do_not_count_and_one_mask_goes_to_one_player(self):
        masks = [person(self.shape, 10, 10, 40, 90)]
        out = fm.assign_masks(masks, {"a": keypoints(10, 10, 40, 90, conf=0.3), "b": keypoints(10, 10, 40, 90), "c": keypoints(12, 10, 40, 90)})
        self.assertIsNone(out["a"])
        self.assertEqual(sorted(v for v in out.values() if v is not None), [0])

    def test_too_few_keypoints_inside_gives_no_mask(self):
        masks = [person(self.shape, 10, 10, 20, 20)]
        self.assertIsNone(fm.assign_masks(masks, {"a": keypoints(100, 10, 130, 90)})["a"])


class MeasurableTest(unittest.TestCase):
    shape = (100, 200)

    def setUp(self):
        self.solo = person(self.shape, 50, 20, 70, 80)
        self.mask = person(self.shape, 50, 20, 70, 80)

    def test_measurable(self):
        self.assertIsNone(fm.measurable(True, self.solo, self.solo, self.mask, 0.0, True))

    def test_reasons_in_order(self):
        self.assertEqual(fm.measurable(False, None, None, self.mask, 0.0, True), "noPose")
        cut = person(self.shape, 0, 20, 20, 80)
        self.assertEqual(fm.measurable(True, cut, cut, self.mask, 0.0, True), "cutOff")
        half = self.solo.copy()
        half[50:] = False
        self.assertEqual(fm.measurable(True, self.solo, half, self.mask, 0.0, True), "occluded")
        self.assertEqual(fm.measurable(True, self.solo, self.solo, self.mask, 0.3, True), "occluded")
        self.assertEqual(fm.measurable(True, self.solo, self.solo, None, 0.0, True), "noMask")
        self.assertEqual(fm.measurable(True, self.solo, self.solo, self.mask, 0.0, False), "camera")

    def test_covered_share_of_the_keypoint_box(self):
        box = fm.kp_box(keypoints(50, 20, 70, 80))
        other = person(self.shape, 60, 0, 100, 100)
        share = fm.covered(box, [other])
        self.assertGreater(share, 0.3)
        self.assertEqual(fm.covered(box, []), 0.0)
        self.assertIsNone(fm.kp_box(keypoints(50, 20, 70, 80, conf=0.1)))


if __name__ == "__main__":
    unittest.main()
