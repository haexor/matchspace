import unittest

from live.common import health

S = 1_000_000_000


def good(**changes):
    values = dict(battery_percent=80, battery_minutes_left=120, storage_free_gb=200, temperature_c=55, analysis_fps=20, dropped_frames=0, outbox_seconds=2, link_rtt_ms=15)
    values.update(changes)
    return health.Health(**values)


class HealthTests(unittest.TestCase):
    def test_healthy_record_has_no_warnings(self):
        self.assertEqual(health.warnings(good(), throttle_point_c=85), [])

    def test_each_rule_fires_at_its_threshold(self):
        cases = [
            (dict(battery_percent=19), "battery"),
            (dict(storage_free_gb=9.9), "storage"),
            (dict(temperature_c=81), "temperature"),
            (dict(analysis_fps=9), "analysisFps"),
            (dict(outbox_seconds=61), "outbox"),
        ]
        for change, name in cases:
            self.assertEqual(health.warnings(good(**change), throttle_point_c=85), [name], change)

    def test_boundaries_do_not_warn(self):
        record = good(battery_percent=20, storage_free_gb=10, temperature_c=80, analysis_fps=10, outbox_seconds=60)
        self.assertEqual(health.warnings(record, throttle_point_c=85), [])

    def test_unknown_values_do_not_warn(self):
        record = good(battery_percent=None, temperature_c=None, link_rtt_ms=None)
        self.assertEqual(health.warnings(record, throttle_point_c=85), [])

    def test_wire_round_trip_uses_contract_names(self):
        record = good()
        wire = record.to_wire()
        self.assertEqual(set(wire), {"batteryPercent", "batteryMinutesLeft", "storageFreeGB", "temperatureC", "analysisFps", "droppedFrames", "outboxSeconds", "linkRttMs"})
        self.assertEqual(health.Health.from_wire(wire), record)

    def test_lost_after_ten_seconds(self):
        self.assertFalse(health.unit_lost(100 * S, 109 * S))
        self.assertTrue(health.unit_lost(100 * S, 110 * S))
        self.assertTrue(health.unit_lost(None, 5 * S))


if __name__ == "__main__":
    unittest.main()
