"""Frame times name the GPU they were measured on; hybrid-graphics laptops can offload the browser to the dedicated GPU
(tools/viewer_shot.py, 022 research R1)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import viewer_shot as vs  # noqa: E402


class FakePage:
    def __init__(self, value=None, fails=False):
        self.value, self.fails = value, fails

    def evaluate(self, _expression):
        if self.fails:
            raise RuntimeError("page closed")
        return self.value


class GpuTest(unittest.TestCase):
    def test_frame_line_names_the_gpu(self):
        self.assertEqual(vs.frame_line(25.0, "NVIDIA RTX A2000"), "frame time: 25.0 ms (40 fps) on NVIDIA RTX A2000")
        self.assertEqual(vs.frame_line(None, "Mesa llvmpipe"), "frame time: not measured on Mesa llvmpipe")

    def test_frame_line_without_gpu_is_unchanged(self):
        self.assertEqual(vs.frame_line(20.0), "frame time: 20.0 ms (50 fps)")

    def test_read_gpu(self):
        self.assertEqual(vs.read_gpu(FakePage("ANGLE (NVIDIA)")), "ANGLE (NVIDIA)")
        self.assertEqual(vs.read_gpu(FakePage("")), "unknown")
        self.assertEqual(vs.read_gpu(FakePage(fails=True)), "unknown")

    def test_prime_env_adds_offload_and_keeps_the_rest(self):
        env = vs.prime_env({"PATH": "/bin"})
        self.assertEqual(env["PATH"], "/bin")
        self.assertEqual(env["__NV_PRIME_RENDER_OFFLOAD"], "1")
        self.assertEqual(env["__GLX_VENDOR_LIBRARY_NAME"], "nvidia")


class FrameMedianTest(unittest.TestCase):
    def test_drops_the_warm_up_and_takes_the_median(self):
        self.assertEqual(vs.frame_median(["143.0", "16.7", "16.9", "16.6"]), 16.7)
        self.assertEqual(vs.frame_median(["200", "80", "82"]), 81.0)

    def test_nothing_left_gives_none(self):
        self.assertIsNone(vs.frame_median(["143.0"]))
        self.assertIsNone(vs.frame_median(["143.0", None, "nan"]))


class WindowsTest(unittest.TestCase):
    def test_reads_each_new_window(self):
        class Page:
            def __init__(self):
                self.values = iter(["150", "17", "16", "18"])
                self.current = None

            def wait_for_function(self, _expression, timeout=0):
                self.current = next(self.values)

            def evaluate(self, _expression):
                return self.current
        self.assertEqual(vs.read_frame_time(Page(), windows=4), 17.0)


if __name__ == "__main__":
    unittest.main()
