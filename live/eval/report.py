"""EvaluationReport (data-model.md, Phase A): the numbers of one board with one model, the verdict against SC-005 and SC-006, and the
one-line comparison of several boards (T024)."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from live.common import files
from live.eval import metrics as metrics_module

SC006_MIN_FPS = 10.0       # at least 10 analysis frames per second, in every window of the run, without throttling


@dataclass
class EvaluationReport:
    board: str
    model: str
    units: list
    metrics: dict
    bench: dict
    time_offset_ms: dict                    # unit id -> offset to the first unit, from the flash marks
    verdict: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def to_dict(self):
        m, b = self.metrics, self.bench
        return {
            "board": self.board, "model": self.model, "units": self.units,
            "detectionRate": m["detectionRate"], "ballRate": m["ballRate"], "keypointRate": m["keypointRate"], "fusedRate": m["fusedRate"],
            "error3d": m["error3d"], "error1u": m["error1u"], "ballError3d": m["ballError3d"],
            "timeOffsetMs": self.time_offset_ms,
            "analysisFps": {"mean": b["fpsMean"], "min": b["fpsMin"]},
            "powerWatts": {"mean": b["powerMeanW"], "max": b["powerMaxW"]},
            "temperatureC": {"mean": b["temperatureMeanC"], "max": b["temperatureMaxC"]},
            "bench": b, "verdict": self.verdict, "notes": self.notes}

    @classmethod
    def from_dict(cls, raw):
        metrics = {k: raw[k] for k in ("detectionRate", "ballRate", "keypointRate", "fusedRate", "error3d", "error1u", "ballError3d")}
        return cls(raw["board"], raw["model"], raw["units"], metrics, raw["bench"], raw["timeOffsetMs"], raw["verdict"], raw.get("notes", []))


def sc006(bench):
    """Every window at 10 frames per second or more and no throttling; false without a measurement."""
    return bench.get("fpsMin") is not None and bench["fpsMin"] >= SC006_MIN_FPS and not bench.get("throttled", False)


def judge(metrics, bench):
    five, six = metrics_module.meets_sc005(metrics), sc006(bench)
    return {"sc005": five, "sc006": six, "ok": five and six}


def build(board, model, units, metrics, bench, time_offset_ms, notes=()):
    return EvaluationReport(board, model, list(units), metrics, bench, time_offset_ms, judge(metrics, bench), list(notes))


def save(report, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    files.write_json(path, report.to_dict(), indent=2)


def load(path):
    return EvaluationReport.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def _num(value, pattern="{:.1f}"):
    return "-" if value is None else pattern.format(value)


def _near_far(rates):
    """Detection rate in the first and the last distance band that had opportunities."""
    seen = [r["rate"] for r in rates.values() if r["rate"] is not None]
    return (_num(seen[0], "{:.0%}"), _num(seen[-1], "{:.0%}")) if seen else ("-", "-")


def compare_line(report):
    d = report.to_dict()
    near, far = _near_far(d["detectionRate"])
    return (f"{report.board:<14} {report.model:<16} fps {_num(d['analysisFps']['min']):>5} "
            f"W {_num(d['powerWatts']['mean']):>5} T {_num(d['temperatureC']['max']):>5} "
            f"det {near}/{far} err {_num(d['error3d']['median'], '{:.2f}')}/{_num(d['error3d']['p90'], '{:.2f}')} m "
            f"SC-005 {'ok' if report.verdict['sc005'] else 'MISS'} SC-006 {'ok' if report.verdict['sc006'] else 'MISS'}")


def compare(reports):
    return [compare_line(r) for r in reports]
