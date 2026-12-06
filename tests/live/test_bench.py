import tempfile
import unittest
from pathlib import Path

import numpy as np

from live.eval import bench
from live.unit import detector


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class FakeDetector:
    """Takes `cost(now)` seconds of fake time per frame and sees two persons."""

    def __init__(self, clock, cost):
        self.clock, self.cost = clock, cost

    def detect(self, image):
        self.clock.now += self.cost(self.clock.now)
        return detector.Result([detector.Person((100, 100, 60, 180), 0.9), detector.Person((300, 120, 50, 150), 0.7)], [])


IMAGES = [np.random.default_rng(0).integers(0, 255, (480, 640, 3), dtype=np.uint8)]


class RunTest(unittest.TestCase):
    def test_speed_windows_and_crops(self):
        clock = FakeClock()
        result = bench.run(FakeDetector(clock, lambda t: 0.05), IMAGES, 60, clock=clock)
        self.assertAlmostEqual(result["fpsMean"], 20.0, delta=0.5)
        # five full 10 s windows and the final partial one (bench.run includes it; fake-time sums put the window ends at 40.05 and 50.1)
        self.assertEqual(len(result["windows"]), 6)
        self.assertAlmostEqual(result["windows"][-1]["t"], result["seconds"], delta=0.1)
        self.assertAlmostEqual(result["fpsMin"], 20.0, delta=0.5)
        self.assertFalse(result["throttled"])
        self.assertGreater(result["crops"], 300)                   # 7.5 per second for 60 s, less rounding
        self.assertGreater(result["cropMsMean"], 0)
        self.assertGreater(result["cropShare"], 0)
        self.assertIsNone(result["temperatureMaxC"])               # no sensor: unknown, not zero
        self.assertIsNone(result["powerMeanW"])

    def test_slowing_down_is_throttling(self):
        clock = FakeClock()
        result = bench.run(FakeDetector(clock, lambda t: 0.05 if t < 30 else 0.2), IMAGES, 120, clock=clock)
        self.assertTrue(result["throttled"])
        self.assertEqual(result["throttleReason"], "speed drop")
        self.assertLess(result["fpsLast"], 8)

    def test_sensor_readings_and_throttle_flag(self):
        clock = FakeClock()

        class Hot(bench.Sensors):
            def __init__(self):
                self.n = 0

            def temperature_c(self):
                self.n += 1
                return 50.0 + self.n

            def power_watts(self):
                return 12.0

            def throttled(self):
                return self.n >= 3

        result = bench.run(FakeDetector(clock, lambda t: 0.05), IMAGES, 60, sensors=Hot(), clock=clock)
        self.assertEqual(result["temperatureMaxC"], 50.0 + len(result["windows"]))   # one reading per window, the hottest last
        self.assertEqual(result["powerMeanW"], 12.0)
        self.assertTrue(result["throttled"])
        self.assertEqual(result["throttleReason"], "sensor")

    def test_needs_images(self):
        with self.assertRaises(ValueError):
            bench.run(FakeDetector(FakeClock(), lambda t: 0.1), [], 10)


class CropTest(unittest.TestCase):
    def test_crop_is_a_jpeg_of_at_most_256_px_height(self):
        import cv2
        data = bench.encode_crop(IMAGES[0], (100, 50, 120, 400))
        self.assertTrue(data.startswith(b"\xff\xd8"))
        self.assertEqual(cv2.imdecode(np.frombuffer(data, np.uint8), 1).shape[0], 256)

    def test_crop_outside_the_image_does_not_fail(self):
        self.assertTrue(bench.encode_crop(IMAGES[0], (-20, -20, 50, 50)))
        self.assertTrue(bench.encode_crop(IMAGES[0], (630, 470, 50, 50)))


class LinuxSensorsTest(unittest.TestCase):
    def test_reads_thermal_zones_and_frequency(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for i, value in enumerate((41000, 67500)):
                zone = root / f"class/thermal/thermal_zone{i}"
                zone.mkdir(parents=True)
                (zone / "temp").write_text(str(value))
            freq = root / "devices/system/cpu/cpu0/cpufreq"
            freq.mkdir(parents=True)
            (freq / "cpuinfo_max_freq").write_text("2000000")
            (freq / "scaling_cur_freq").write_text("2000000")
            sensors = bench.LinuxSensors(root)
            self.assertEqual(sensors.temperature_c(), 67.5)
            self.assertFalse(sensors.throttled())
            (freq / "scaling_cur_freq").write_text("1200000")
            self.assertTrue(sensors.throttled())

    def test_missing_files_give_none_and_false(self):
        with tempfile.TemporaryDirectory() as d:
            sensors = bench.LinuxSensors(d)
            self.assertIsNone(sensors.temperature_c())
            self.assertFalse(sensors.throttled())


if __name__ == "__main__":
    unittest.main()
