"""Health record of a unit and its warning rules (data-model.md Health record)."""
from dataclasses import dataclass, fields

LOST_AFTER_NS = 10_000_000_000

_WIRE = {
    "battery_percent": "batteryPercent",
    "battery_minutes_left": "batteryMinutesLeft",
    "storage_free_gb": "storageFreeGB",
    "temperature_c": "temperatureC",
    "analysis_fps": "analysisFps",
    "dropped_frames": "droppedFrames",
    "outbox_seconds": "outboxSeconds",
    "link_rtt_ms": "linkRttMs",
}


@dataclass(frozen=True)
class Health:
    battery_percent: float | None = None
    battery_minutes_left: float | None = None
    storage_free_gb: float | None = None
    temperature_c: float | None = None
    analysis_fps: float | None = None
    dropped_frames: int | None = None
    outbox_seconds: float | None = None
    link_rtt_ms: float | None = None

    def to_wire(self):
        return {_WIRE[f.name]: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_wire(cls, wire):
        return cls(**{name: wire.get(key) for name, key in _WIRE.items()})


def warnings(record, throttle_point_c):
    """Names of the rules that fire: battery below 20 %, storage below 10 GB, temperature above the throttle point minus 5 degrees,
    analysis below 10 frames/s, outbox above 60 s. A value that is unknown never warns."""
    out = []
    if record.battery_percent is not None and record.battery_percent < 20:
        out.append("battery")
    if record.storage_free_gb is not None and record.storage_free_gb < 10:
        out.append("storage")
    if record.temperature_c is not None and record.temperature_c > throttle_point_c - 5:
        out.append("temperature")
    if record.analysis_fps is not None and record.analysis_fps < 10:
        out.append("analysisFps")
    if record.outbox_seconds is not None and record.outbox_seconds > 60:
        out.append("outbox")
    return out


def unit_lost(last_record_ns, now_ns):
    """A unit without a record for 10 s is lost (SC-008); one that never reported is lost."""
    return last_record_ns is None or now_ns - last_record_ns >= LOST_AFTER_NS
