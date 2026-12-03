"""Calibration report and verdict (FR-009, data-model.md Calibration): which pitch lines are found where the model expects them, how far
off they are in pixels, and a verdict per unit."""
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from live.calib import extrinsics
from live.common import files

# Starting values, tuned by Phase A. Pixel limits are for an image 3840 pixels wide and scale with the width.
OK_MEDIAN_PX, OK_P90_PX = 3.0, 8.0
WEAK_MEDIAN_PX, WEAK_P90_PX = 6.0, 16.0
FOUND_MEDIAN_PX = 12.0            # a line counts as found when its median deviation is at most this
MIN_SAMPLES = 20                  # samples in view for a line to be expected at all (5 m of line at the 0.25 m spacing)
MIN_LINES = 2
REFERENCE_WIDTH = 3840


def verdict(median_px, p90_px, lines_found, image_width):
    """`ok` when the median deviation is at most 3 px and the 90th percentile at most 8 px at 3840 px width, `weak` within twice that,
    otherwise `failed`; fewer than 2 lines found is always `failed`."""
    scale = image_width / REFERENCE_WIDTH
    if lines_found < MIN_LINES:
        return "failed"
    if median_px <= OK_MEDIAN_PX * scale and p90_px <= OK_P90_PX * scale:
        return "ok"
    if median_px <= WEAK_MEDIAN_PX * scale and p90_px <= WEAK_P90_PX * scale:
        return "weak"
    return "failed"


@dataclass
class CalibrationReport:
    lines_expected: int
    lines_found: int
    median_px: float
    p90_px: float
    verdict: str
    lines: dict = field(default_factory=dict)       # name -> {"samples", "medianPx", "found"}

    def to_dict(self):
        return {"linesExpected": self.lines_expected, "linesFound": self.lines_found, "medianPx": self.median_px, "p90Px": self.p90_px,
                "verdict": self.verdict, "lines": self.lines}

    @classmethod
    def from_dict(cls, raw):
        return cls(raw["linesExpected"], raw["linesFound"], raw["medianPx"], raw["p90Px"], raw["verdict"], raw.get("lines", {}))


def evaluate(image, camera_matrix, dist_coeffs, pose, length=105.0, width=68.0):
    """Measures how well the projected pitch model of pose lies on the lines of image."""
    try:
        per_line = extrinsics.deviations(image, camera_matrix, dist_coeffs, pose, length, width)
    except extrinsics.ExtrinsicsError:
        return CalibrationReport(0, 0, float("inf"), float("inf"), "failed")
    scale = image.shape[1] / REFERENCE_WIDTH
    expected = {name: d for name, d in per_line.items() if len(d) >= MIN_SAMPLES}
    lines = {name: {"samples": int(len(d)), "medianPx": float(np.median(d)), "found": bool(np.median(d) <= FOUND_MEDIAN_PX * scale)} for name, d in expected.items()}
    found = sum(1 for entry in lines.values() if entry["found"])
    if not expected:
        return CalibrationReport(0, 0, float("inf"), float("inf"), "failed")
    everything = np.concatenate(list(expected.values()))
    median, p90 = float(np.median(everything)), float(np.percentile(everything, 90))
    return CalibrationReport(len(expected), found, median, p90, verdict(median, p90, found, image.shape[1]), lines)


@dataclass
class Calibration:
    unit_id: str
    match_id: str
    pose: extrinsics.Pose
    pitch: tuple                                    # (length, width) in metres
    report: CalibrationReport
    valid_from: str | None = None
    valid_to: str | None = None
    drift: list = field(default_factory=list)       # [{"from", "to", "pixels"}], filled by the drift check


def save(record, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    files.write_json(path, {
        "unitId": record.unit_id, "matchId": record.match_id, **record.pose.to_dict(), "pitch": {"length": record.pitch[0], "width": record.pitch[1]},
        "report": record.report.to_dict(), "validFrom": record.valid_from, "validTo": record.valid_to, "drift": record.drift}, indent=2)


def load(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return Calibration(raw["unitId"], raw["matchId"], extrinsics.Pose.from_dict(raw), (raw["pitch"]["length"], raw["pitch"]["width"]),
                       CalibrationReport.from_dict(raw["report"]), raw.get("validFrom"), raw.get("validTo"), raw.get("drift", []))
