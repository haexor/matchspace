"""Time base: UTC nanoseconds, and the clock model that turns a unit's time into the fusion clock (data-model.md Unit.clock)."""
import time
from dataclasses import dataclass


def now_ns():
    return time.time_ns()


@dataclass(frozen=True)
class ClockModel:
    """fusion = unit + offset + drift * (unit - ref); all times are integer nanoseconds, drift is a dimensionless rate."""
    ref_ns: int
    offset_ns: int
    drift: float = 0.0

    def to_fusion(self, unit_ns):
        return unit_ns + self.offset_ns + round(self.drift * (unit_ns - self.ref_ns))

    def to_unit(self, fusion_ns):
        guess = fusion_ns - self.offset_ns
        for _ in range(4):          # each pass shrinks the error by the drift (parts per million for real clocks): exact to a nanosecond
            guess = fusion_ns - self.offset_ns - round(self.drift * (guess - self.ref_ns))
        return guess


def fit_marks(marks):
    """Fits a ClockModel to marks [(unit_ns, fusion_ns), ...] by least squares; one mark gives an offset without drift.
    Needs at least one mark; with several, their unit times must differ."""
    marks = list(marks)
    if not marks:
        raise ValueError("at least one mark is needed")
    ref = marks[0][0]
    base = marks[0][1] - marks[0][0]
    xs = [float(u - ref) for u, _ in marks]
    ys = [float((f - u) - base) for u, f in marks]        # offset change against the first mark
    n = len(marks)
    if n == 1:
        return ClockModel(ref, base, 0.0)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("marks need different unit times")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / sxx
    intercept = mean_y - slope * mean_x
    return ClockModel(ref, base + round(intercept), slope)
