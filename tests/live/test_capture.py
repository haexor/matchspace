import unittest

from live.unit import capture


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)


def controls(calls):
    """Collects every name=value pair set through --set-ctrl."""
    out = {}
    for args in calls:
        for arg in args:
            if arg.startswith("--set-ctrl="):
                for pair in arg[len("--set-ctrl="):].split(","):
                    name, value = pair.split("=")
                    out[name] = int(value)
    return out


class ConfigureTests(unittest.TestCase):
    def test_exposure_is_converted_to_tenths_of_a_millisecond(self):
        run = Recorder()
        capture.configure_camera("/dev/video2", exposure_ms=2.0, gain=16, runner=run)
        values = controls(run.calls)
        self.assertEqual(values["exposure_time_absolute"], 20)
        self.assertEqual(values["gain"], 16)

    def test_manual_exposure_mode_and_automatic_white_balance(self):
        run = Recorder()
        capture.configure_camera("/dev/video2", runner=run)
        values = controls(run.calls)
        self.assertEqual(values["auto_exposure"], 1)                 # 1 = manual mode in the UVC menu
        self.assertEqual(values["white_balance_automatic"], 1)

    def test_default_exposure_is_one_five_hundredth_of_a_second(self):
        self.assertEqual(capture.DEFAULT_EXPOSURE_MS, 2.0)
        run = Recorder()
        capture.configure_camera("/dev/video2", runner=run)
        self.assertEqual(controls(run.calls)["exposure_time_absolute"], 20)

    def test_exposure_range_is_one_to_sixty_six_milliseconds(self):
        capture.configure_camera("/dev/video2", exposure_ms=1, runner=Recorder())
        capture.configure_camera("/dev/video2", exposure_ms=66, runner=Recorder())
        for bad in (0.5, 67, 0):
            with self.assertRaises(ValueError):
                capture.configure_camera("/dev/video2", exposure_ms=bad, runner=Recorder())

    def test_every_call_names_the_device(self):
        run = Recorder()
        capture.configure_camera("/dev/video7", runner=run)
        self.assertTrue(run.calls)
        for args in run.calls:
            self.assertIn("/dev/video7", args)

    def test_failed_control_call_is_an_error(self):
        def failing(args):
            raise capture.CameraControlError("no such control")
        with self.assertRaises(capture.CameraControlError):
            capture.configure_camera("/dev/video2", runner=failing)

    def test_open_camera_asks_for_4k_mjpeg_raw(self):
        source = capture.open_camera("/dev/video2", fps=30, runner=Recorder(), capture_factory=lambda d: None)
        self.assertEqual((source.width, source.height, source.fps, source.raw), (3840, 2160, 30, True))


if __name__ == "__main__":
    unittest.main()
