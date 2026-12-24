"""Flash marks (R6): at the start and the end of a recording the operator shows a flash to every unit, for example a phone screen turned
white or a torch. Where the flash appears in each recording gives the clock offset between two units, and with a mark at both ends the drift.

The signal is the share of saturated pixels in a downscaled frame. A flash makes it jump from its baseline; the time of the jump is
interpolated between the last quiet frame and the first bright one (accurate to about one frame interval; the cameras have a rolling shutter). A running clock on a
screen would need text reading and is not supported: the operator shows a flash.
"""
from dataclasses import dataclass

import cv2
import numpy as np

from live.common import timebase

SATURATED = 235             # luma value from which a pixel counts as part of a flash
SCALE_WIDTH = 320           # frames are scaled to this width before counting
MIN_STEP = 0.002            # the least rise of the saturated share that counts as a flash (0.2 % of the pixels)
MAD_FACTOR = 8.0            # and at least this many median absolute deviations of the baseline
BASELINE_FRAMES = 30        # frames before a candidate that give the baseline
MIN_GAP_S = 5.0             # flashes closer than this are one flash
MAX_STEP_S = 1.0            # a longer step between two frames parts the series (start and end of a recording): no edge and no baseline reaches across
NS = 1_000_000_000


@dataclass(frozen=True)
class Mark:
    time_ns: int            # time of the rising edge, interpolated between frames
    strength: float         # rise of the saturated share above the baseline


def saturated_share(image):
    """Share of pixels with luma >= SATURATED in the frame scaled to SCALE_WIDTH."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    if gray.shape[1] > SCALE_WIDTH:
        gray = cv2.resize(gray, (SCALE_WIDTH, max(1, round(gray.shape[0] * SCALE_WIDTH / gray.shape[1]))), interpolation=cv2.INTER_AREA)
    return float(np.mean(gray >= SATURATED))


def series_from_frames(frames):
    """[(time_ns, share)] from frames with .time_ns and .image."""
    return [(frame.time_ns, saturated_share(frame.image)) for frame in frames]


def find_marks(series, min_step=MIN_STEP, min_gap_s=MIN_GAP_S):
    """Rising edges in a series [(time_ns, value)] sorted by time; returns Marks in time order."""
    marks = []
    times = [t for t, _ in series]
    values = np.array([v for _, v in series], float)
    last, start = None, 0                                   # start: first frame of the unbroken run that frame i belongs to
    for i in range(1, len(values)):
        if times[i] - times[i - 1] > MAX_STEP_S * NS:
            start = i
            continue
        base = values[max(start, i - BASELINE_FRAMES):i]
        median = float(np.median(base))
        mad = float(np.median(np.abs(base - median)))
        step = values[i] - median
        if step < max(min_step, MAD_FACTOR * mad):
            continue
        if last is not None and times[i] - last < min_gap_s * NS:
            continue                                        # the same flash, still on or fading
        half = median + step / 2
        previous = values[i - 1]
        # the edge lies where the signal crosses half the step, between the previous frame and this one
        fraction = 0.0 if values[i] == previous else float(np.clip((half - previous) / (values[i] - previous), 0, 1))
        marks.append(Mark(round(times[i - 1] + fraction * (times[i] - times[i - 1])), float(step)))
        last = times[i]
    return marks


def is_closed(cap):
    """False for a file whose recorder was killed: its container has no length, OpenCV cannot count its frames and cannot seek in it."""
    return cap.get(cv2.CAP_PROP_FRAME_COUNT) > 0


def seek(cap, number, position=0):
    """The next read gives frame `number`. In an unclosed file OpenCV reports a seek as done and stays where it was, so its frames are
    skipped one by one from `position`, the frame the next read would give."""
    if is_closed(cap):
        cap.set(cv2.CAP_PROP_POS_FRAMES, number)
    else:
        for _ in range(number - position):
            cap.grab()


def scan(path, times_ns, head_s=120.0, tail_s=120.0):
    """The series of a recording's first head_s and last tail_s seconds (the middle is skipped); times_ns is the frame-time index."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise OSError(f"cannot open {path}")
    try:
        count = len(times_ns)
        if count == 0:
            return []
        head_end = int(np.searchsorted(times_ns, times_ns[0] + head_s * NS))
        tail_start = max(head_end, int(np.searchsorted(times_ns, times_ns[-1] - tail_s * NS)))
        series = []
        for number in list(range(0, head_end)) + list(range(tail_start, count)):
            if number == tail_start and tail_start > head_end:
                seek(cap, tail_start, position=head_end)
            ok, image = cap.read()
            if not ok:
                break
            series.append((int(times_ns[number]), saturated_share(image)))
        return series
    finally:
        cap.release()


def clock_between(marks_a, marks_b):
    """The ClockModel that turns unit B's time into unit A's, from marks that show the same flashes in the same order.
    One flash pair gives an offset, two or more also the drift. Returns (model, residuals_ns), residuals being what is left per flash pair."""
    if len(marks_a) != len(marks_b) or not marks_a:
        raise ValueError("both units need the same number of flashes, at least one")
    model = timebase.fit_marks([(b.time_ns, a.time_ns) for a, b in zip(marks_a, marks_b)])
    return model, [a.time_ns - model.to_fusion(b.time_ns) for a, b in zip(marks_a, marks_b)]
