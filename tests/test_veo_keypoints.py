"""ViTPose estimator (tools/veo_keypoints.py): runs on the CPU when no GPU is free, with the same output shape."""
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import veo_keypoints

MODEL = Path(__file__).resolve().parent.parent / veo_keypoints.MODEL_DIR


def shirt(bgr):
    """An image with a shirt of colour bgr and keypoints whose shoulders and hips enclose it."""
    import cv2
    image = np.full((200, 200, 3), (40, 140, 50), np.uint8)
    image[60:140, 60:140] = bgr
    kp = np.zeros((17, 3), np.float32)
    kp[[5, 6, 12, 11]] = [[70, 70, 1], [130, 70, 1], [130, 130, 1], [70, 130, 1]]
    lab = cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2LAB)[0, 0].astype(float)
    return image, kp, lab


class TorsoColourTest(unittest.TestCase):
    def test_class_of_the_nearest_colour_cluster(self):
        image, kp, lab = shirt((41, 52, 110))                       # dark red: the fixed home hues would call it red (0)
        clusters = {"centres": [[230, 128, 128], lab.tolist()], "classes": {"0": 0, "1": 1}}
        self.assertEqual(veo_keypoints.torso_colour(image, kp, clusters), 1)

    def test_far_from_every_cluster_is_no_class(self):
        image, kp, _ = shirt((0, 230, 255))
        clusters = {"centres": [[230, 128, 128], [60, 150, 140]], "classes": {"0": 0, "1": 1}}
        self.assertEqual(veo_keypoints.torso_colour(image, kp, clusters), -1)


@unittest.skipUnless((MODEL / "config.json").exists(), "ViTPose weights not present")
class CpuFallbackTest(unittest.TestCase):
    def test_runs_on_the_cpu_without_a_gpu(self):
        import torch
        with mock.patch.object(torch.cuda, "is_available", return_value=False):
            estimate = veo_keypoints.Estimator(str(MODEL))
        self.assertEqual(estimate.device, "cpu")
        self.assertEqual(estimate.dtype, torch.float32)
        image = np.full((240, 320, 3), 90, np.uint8)
        boxes = [[100, 40, 140, 200], [200, 60, 230, 180]]
        points = estimate(image, boxes)
        self.assertEqual(points.shape, (2, 17, 3))
        self.assertTrue(np.isfinite(points).all())
        centre, size = estimate.regions(boxes)    # every point lies in (or at the edge of) the crop the network saw, whatever it saw on a grey image
        reach = size[:, None] * (0.5 + 2 / 48)   # the sub-pixel step may go two heatmap pixels past the edge
        self.assertTrue((np.abs(points[..., :2] - centre[:, None]) <= reach).all())


if __name__ == "__main__":
    unittest.main()
