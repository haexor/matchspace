"""Board benchmark (T023, R1, SC-006): runs a detector on frames for a set time and records analysis speed, temperature, power and throttling,
and what encoding person crops costs on the same board.

Runs on the board itself. Sensors are injected: the Linux defaults read the thermal zones and the CPU frequency, which every candidate board
has; power draw and GPU or NPU clocks are board specific (tegrastats on a Jetson, devfreq on an RK3588) and are added as Sensors subclasses
during the pilot (T027). A missing reading is reported as None, never as zero.
"""
import glob
import time
from pathlib import Path

import cv2
import numpy as np

WINDOW_S = 10.0
THROTTLE_DROP = 0.8            # the board counts as slowing down when a late window runs below this share of its early speed
EARLY_WINDOWS = 3
CROP_RATE = 7.5                # crops per second a unit sends at most (15 tracks, one crop per 2 s, contracts/unit-protocol.md)
CROP_HEIGHT = 256
CROP_QUALITY = 80


class Sensors:
    def temperature_c(self):
        return None

    def power_watts(self):
        return None

    def throttled(self):
        return False


class LinuxSensors(Sensors):
    """Highest thermal zone temperature and the CPU running below 90 % of its maximum frequency (a sign of throttling)."""

    def __init__(self, root="/sys"):
        self.root = Path(root)

    def temperature_c(self):
        values = []
        for path in glob.glob(str(self.root / "class/thermal/thermal_zone*/temp")):
            try:
                values.append(int(Path(path).read_text()) / 1000.0)
            except (OSError, ValueError):
                continue
        return max(values) if values else None

    def throttled(self):
        base = self.root / "devices/system/cpu"
        try:
            current = int((base / "cpu0/cpufreq/scaling_cur_freq").read_text())
            top = int((base / "cpu0/cpufreq/cpuinfo_max_freq").read_text())
        except (OSError, ValueError):
            return False
        return top > 0 and current < 0.9 * top


def encode_crop(image, box):
    """JPEG bytes of the person crop scaled to CROP_HEIGHT; the work a unit does per crop."""
    x, y, w, h = (int(round(v)) for v in box)
    x0, y0 = max(0, x), max(0, y)
    crop = image[y0:max(y0 + 1, y + h), x0:max(x0 + 1, x + w)]
    if crop.shape[0] > CROP_HEIGHT:
        crop = cv2.resize(crop, (max(1, round(crop.shape[1] * CROP_HEIGHT / crop.shape[0])), CROP_HEIGHT), interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, CROP_QUALITY])
    if not ok:
        raise RuntimeError("could not encode a crop")
    return data.tobytes()


def _mean(values):
    values = [v for v in values if v is not None]
    return float(np.mean(values)) if values else None


def run(detector, images, seconds, sensors=None, clock=time.monotonic, crop_timer=time.perf_counter, window_s=WINDOW_S):
    """Analyses the images in turn (repeating them) for `seconds` and returns the measurements as a JSON-ready dict."""
    if not images:
        raise ValueError("the benchmark needs at least one image")
    sensors = sensors or Sensors()
    start = last_window = clock()
    frames = window_frames = crops = 0
    crop_seconds = 0.0
    credit = 0.0
    windows = []
    throttled_by_sensor = False
    previous = start
    while True:
        now = clock()
        if now - start >= seconds:
            break
        image = images[frames % len(images)]
        result = detector.detect(image)
        frames += 1
        window_frames += 1
        after = clock()
        credit += (after - previous) * CROP_RATE
        previous = after
        persons = sorted(result.persons, key=lambda p: -p.conf)
        for person in persons:
            if credit < 1:
                break
            credit -= 1
            t0 = crop_timer()
            encode_crop(image, person.box)
            crop_seconds += crop_timer() - t0
            crops += 1
        if after - last_window >= window_s:
            throttled_by_sensor = throttled_by_sensor or sensors.throttled()
            windows.append({"t": round(after - start, 1), "fps": window_frames / (after - last_window),
                            "temperatureC": sensors.temperature_c(), "powerW": sensors.power_watts()})
            last_window, window_frames = after, 0
    elapsed = clock() - start
    # Include the final partial window in the measured run. A short run with no
    # complete window still has no usable window measurement and therefore
    # remains a SC-006 miss.
    partial_window_s = elapsed - (last_window - start)
    if windows and window_frames and partial_window_s > 0:
        throttled_by_sensor = throttled_by_sensor or sensors.throttled()
        windows.append({"t": round(elapsed, 1), "fps": window_frames / partial_window_s,
                        "temperatureC": sensors.temperature_c(), "powerW": sensors.power_watts()})
    fps = [w["fps"] for w in windows]
    early = float(np.mean(fps[:EARLY_WINDOWS])) if fps else None
    slowed = bool(fps) and len(fps) > EARLY_WINDOWS and early and any(
        window_fps < THROTTLE_DROP * early for window_fps in fps[EARLY_WINDOWS:])
    temps = [w["temperatureC"] for w in windows if w["temperatureC"] is not None]
    return {
        "frames": frames, "seconds": elapsed, "fpsMean": frames / elapsed if elapsed > 0 else None,
        "fpsMin": min(fps) if fps else None, "fpsLast": fps[-1] if fps else None,
        "temperatureMaxC": max(temps) if temps else None, "temperatureMeanC": _mean(temps),
        "powerMeanW": _mean([w["powerW"] for w in windows]), "powerMaxW": max((w["powerW"] for w in windows if w["powerW"] is not None), default=None),
        "throttled": bool(throttled_by_sensor or slowed), "throttleReason": "sensor" if throttled_by_sensor else ("speed drop" if slowed else None),
        "crops": crops, "cropMsMean": 1000 * crop_seconds / crops if crops else None, "cropShare": crop_seconds / elapsed if elapsed > 0 else None,
        "windows": windows}
