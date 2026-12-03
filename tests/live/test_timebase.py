import unittest

from live.common import timebase

S = 1_000_000_000


class ClockModelTests(unittest.TestCase):
    def test_offset_only(self):
        model = timebase.fit_marks([(100 * S, 103 * S), (200 * S, 203 * S)])
        self.assertEqual(model.to_fusion(150 * S), 153 * S)
        self.assertAlmostEqual(model.drift, 0.0, places=12)

    def test_drift_between_two_marks(self):
        # the unit clock runs 20 ppm fast: it advances 1.00002 s for each fusion second
        base_u = 1_700_000_000 * S
        base_f = base_u + 5 * S
        fusion_span = 3600 * S
        unit_span = round(fusion_span * 1.00002)
        model = timebase.fit_marks([(base_u, base_f), (base_u + unit_span, base_f + fusion_span)])
        self.assertEqual(model.to_fusion(base_u), base_f)
        self.assertLess(abs(model.to_fusion(base_u + unit_span) - (base_f + fusion_span)), 1000)   # within a microsecond
        self.assertLess(model.drift, 0)

    def test_round_trip_is_stable(self):
        model = timebase.fit_marks([(10 * S, 12 * S), (4000 * S, 4001 * S)])
        for t in (10 * S, 777 * S, 4000 * S):
            self.assertLess(abs(model.to_unit(model.to_fusion(t)) - t), 10)

    def test_many_marks_use_least_squares(self):
        marks = [(i * 600 * S, i * 600 * S + 2 * S + (1000 if i % 2 else -1000)) for i in range(7)]
        model = timebase.fit_marks(marks)
        self.assertLess(abs(model.to_fusion(1800 * S) - (1800 * S + 2 * S)), 5000)

    def test_a_single_mark_gives_an_offset_without_drift(self):
        model = timebase.fit_marks([(50 * S, 51 * S)])
        self.assertEqual(model.to_fusion(60 * S), 61 * S)
        self.assertEqual(model.drift, 0.0)

    def test_no_marks_is_an_error(self):
        with self.assertRaises(ValueError):
            timebase.fit_marks([])

    def test_identical_unit_times_are_an_error(self):
        with self.assertRaises(ValueError):
            timebase.fit_marks([(5 * S, 6 * S), (5 * S, 7 * S)])

    def test_now_is_utc_nanoseconds(self):
        self.assertGreater(timebase.now_ns(), 1_700_000_000 * S)


if __name__ == "__main__":
    unittest.main()
