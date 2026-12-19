"""ViTPose estimator (tools/veo_keypoints.py): runs on the CPU when no GPU is free, with the same output shape."""
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import veo_keypoints

MODEL = Path(__file__).resolve().parent.parent / veo_keypoints.MODEL_DIR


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
