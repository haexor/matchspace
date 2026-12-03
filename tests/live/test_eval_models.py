import unittest
from pathlib import Path

from live.eval import models


class ModelsTest(unittest.TestCase):
    def test_names_are_unique_and_every_entry_records_its_licence(self):
        names = [c.name for c in models.CANDIDATES]
        self.assertEqual(len(names), len(set(names)))
        for c in models.CANDIDATES:
            self.assertTrue(c.licence, c.name)
            self.assertIn(c.role, models.ROLES)

    def test_contains_what_r3_asks_for(self):
        self.assertTrue(any(c.family == "YOLO11" for c in models.by_role("detector")))
        self.assertEqual(models.get("yolo11x-pose").role, "pose")
        self.assertTrue(any(c.family == "RT-DETR" for c in models.CANDIDATES))
        self.assertTrue(any(c.family == "RTMPose" for c in models.CANDIDATES))

    def test_licence_flags(self):
        self.assertFalse(models.get("yolo11m").permissive)
        self.assertIn("AGPL", models.get("yolo11m").licence)
        self.assertTrue(models.get("rtdetrv2-r18").permissive)
        self.assertTrue(models.get("rtmpose-m").permissive)

    def test_only_yolo_head_models_are_runnable_and_the_rest_is_reported(self):
        self.assertTrue(models.get("yolo11x-pose").runnable)
        self.assertFalse(models.get("rtmpose-m").runnable)
        self.assertEqual(set(models.missing_adapters()), {c.name for c in models.CANDIDATES if not c.runnable})
        self.assertTrue(all(c.runnable for c in models.runnable()))

    def test_path_and_lookup_errors(self):
        self.assertEqual(models.get("yolo11m").path("m"), Path("m") / "yolo11m.onnx")
        with self.assertRaises(KeyError):
            models.get("nope")
        with self.assertRaises(ValueError):
            models.by_role("tracker")


if __name__ == "__main__":
    unittest.main()
