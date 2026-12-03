"""UVC capture settings for the unit camera (R2): MJPEG 3840x2160 at 30 frames/s, exposure and gain fixed through UVC controls,
white balance left automatic (the camera has no manual mode). Controls are set with v4l2-ctl."""
import subprocess

from live.common.frame_source import CameraSource

DEFAULT_EXPOSURE_MS = 2.0               # about 1/500 s
EXPOSURE_RANGE_MS = (1, 66)             # what the camera accepts
WIDTH, HEIGHT = 3840, 2160


class CameraControlError(RuntimeError):
    pass


def run_v4l2_ctl(args):
    try:
        subprocess.run(["v4l2-ctl", *args], check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise CameraControlError("v4l2-ctl is not installed") from exc
    except subprocess.CalledProcessError as exc:
        raise CameraControlError(exc.stderr.strip() or f"v4l2-ctl failed with {exc.returncode}") from exc


def configure_camera(device, exposure_ms=DEFAULT_EXPOSURE_MS, gain=None, runner=run_v4l2_ctl):
    """Sets manual exposure (milliseconds, the UVC control counts tenths of a millisecond), an optional fixed gain and automatic
    white balance. Raises ValueError for an exposure outside 1 to 66 ms and CameraControlError when a control cannot be set."""
    low, high = EXPOSURE_RANGE_MS
    if not low <= exposure_ms <= high:
        raise ValueError(f"exposure must be {low} to {high} ms, not {exposure_ms}")

    def set_control(name, value):
        runner(["-d", device, f"--set-ctrl={name}={value}"])

    set_control("auto_exposure", 1)                                    # 1 = manual mode in the UVC menu
    set_control("exposure_time_absolute", round(exposure_ms * 10))
    if gain is not None:
        set_control("gain", gain)
    try:
        set_control("white_balance_automatic", 1)
    except CameraControlError:
        pass                                                           # automatic is the camera's only mode anyway


def open_camera(device, fps=30, exposure_ms=DEFAULT_EXPOSURE_MS, gain=None, runner=run_v4l2_ctl, capture_factory=None):
    """Configures the camera and returns an unopened raw-MJPEG CameraSource for the recorder."""
    configure_camera(device, exposure_ms, gain, runner)
    return CameraSource(device, WIDTH, HEIGHT, fps, capture_factory=capture_factory, raw=True)
