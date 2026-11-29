import unittest

import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import scene_util as su


class RunningMedianTest(unittest.TestCase):
    def test_removes_a_single_outlier(self):
        out = su.running_median(np.array([1.0, 1.0, 50.0, 1.0, 1.0]), 3)
        self.assertEqual(out.tolist(), [1.0, 1.0, 1.0, 1.0, 1.0])

    def test_ignores_gaps_inside_the_window(self):
        out = su.running_median(np.array([2.0, np.nan, 4.0]), 3)
        self.assertEqual(out[1], 3.0)

    def test_all_nan_stays_nan(self):
        self.assertTrue(np.isnan(su.running_median(np.full(4, np.nan), 3)).all())


class SegmentsTest(unittest.TestCase):
    def test_runs_of_true_with_minimum_length(self):
        mask = [0, 1, 1, 1, 0, 1, 0, 0, 1, 1]
        self.assertEqual(list(su.segments(mask, 1)), [(1, 4), (5, 6), (8, 10)])
        self.assertEqual(list(su.segments(mask, 2)), [(1, 4), (8, 10)])

    def test_run_at_the_end_is_closed(self):
        self.assertEqual(list(su.segments([False, True, True], 2)), [(1, 3)])

    def test_nothing_to_find(self):
        self.assertEqual(list(su.segments([False, False], 1)), [])
        self.assertEqual(list(su.segments([], 1)), [])

    def test_a_numpy_mask_gives_the_same_runs_as_a_list(self):
        mask = np.array([0, 1, 1, 0, 1, 0, 0, 1, 1, 1], bool)
        self.assertEqual(list(su.segments(mask, 1)), [(1, 3), (4, 5), (7, 10)])
        self.assertEqual(list(su.segments(mask, 2)), [(1, 3), (7, 10)])

    def test_the_bounds_are_plain_integers_so_that_they_can_be_written_as_json(self):
        (a, b), = su.segments(np.array([False, True, True]), 1)
        self.assertEqual((type(a), type(b)), (int, int))

    def test_equals_the_edge_detection_of_the_diff_on_random_masks(self):
        rng = np.random.default_rng(3)
        for _ in range(50):
            mask = rng.random(rng.integers(0, 60)) < rng.random()
            edges = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(int)))
            for minimum in (1, 2, 5):
                expected = [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2]) if b - a >= minimum]
                self.assertEqual(list(su.segments(mask, minimum)), expected)

    def test_a_caller_may_change_the_mask_while_it_walks_the_runs(self):
        mask = np.array([1, 1, 0, 1, 0, 1, 1, 1], bool)
        seen = []
        for a, b in su.segments(mask, 1):
            mask[a:b] = False
            seen.append((a, b))
        self.assertEqual(seen, [(0, 2), (3, 4), (5, 8)])


class UnitTest(unittest.TestCase):
    def test_scales_to_length_one_along_the_last_axis(self):
        out = su.unit(np.array([[3.0, 4.0, 0.0], [0.0, 0.0, 2.0]]))
        np.testing.assert_allclose(out, [[0.6, 0.8, 0.0], [0.0, 0.0, 1.0]])

    def test_the_zero_vector_stays_zero(self):
        self.assertEqual(su.unit(np.zeros((2, 3))).tolist(), [[0.0] * 3] * 2)

    def test_a_single_vector_works_as_well(self):
        np.testing.assert_allclose(su.unit(np.array([0.0, 5.0, 0.0])), [0.0, 1.0, 0.0])

    def test_agrees_with_plain_division_for_every_vector_longer_than_the_floor(self):
        v = np.random.default_rng(1).normal(size=(200, 20, 3)) * 10.0 ** np.random.default_rng(2).integers(-8, 3, size=(200, 20, 1))
        norm = np.linalg.norm(v, axis=-1, keepdims=True)
        longer = (norm >= 1e-9)[..., 0]
        np.testing.assert_array_equal(su.unit(v)[longer], (v / norm)[longer])

    def test_below_the_floor_the_result_is_shortened_instead_of_blown_up(self):
        self.assertLess(np.linalg.norm(su.unit(np.array([1e-12, 0.0, 0.0]))), 1e-2)


class BoxIouTest(unittest.TestCase):
    def test_identical_boxes_overlap_fully(self):
        self.assertEqual(su.box_iou((0, 0, 4, 2), (0, 0, 4, 2)), 1.0)

    def test_half_overlap_is_a_third(self):
        self.assertAlmostEqual(su.box_iou((0, 0, 2, 2), (1, 0, 3, 2)), 1 / 3)

    def test_boxes_that_only_touch_or_are_apart_have_no_overlap(self):
        self.assertEqual(su.box_iou((0, 0, 1, 1), (1, 0, 2, 1)), 0.0)
        self.assertEqual(su.box_iou((0, 0, 1, 1), (5, 5, 6, 6)), 0.0)

    def test_a_box_without_area_gives_zero_instead_of_a_division_error(self):
        self.assertEqual(su.box_iou((1, 1, 1, 1), (1, 1, 1, 1)), 0.0)

    def test_a_box_inside_another_gives_the_ratio_of_the_areas(self):
        self.assertAlmostEqual(su.box_iou((0, 0, 4, 4), (1, 1, 3, 3)), 4 / 16)

    def test_does_not_depend_on_the_order_of_the_boxes(self):
        a, b = (0.5, 1.0, 7.0, 9.5), (3.0, 0.0, 8.0, 6.0)
        self.assertEqual(su.box_iou(a, b), su.box_iou(b, a))


class HoldTest(unittest.TestCase):
    def test_fills_gaps_up_to_the_limit_with_the_nearest_valid_frame(self):
        out = su.hold(np.array([1.0, np.nan, np.nan, np.nan, np.nan, 9.0]), 2)
        self.assertEqual(out.tolist(), [1.0, 1.0, 1.0, 9.0, 9.0, 9.0])

    def test_a_gap_wider_than_twice_the_limit_stays_open_in_the_middle(self):
        out = su.hold(np.array([1.0, np.nan, np.nan, np.nan, 5.0]), 1)
        self.assertEqual((out[1], out[3]), (1.0, 5.0))
        self.assertTrue(np.isnan(out[2]))

    def test_without_any_valid_frame_nothing_changes(self):
        v = np.full((3, 2), np.nan)
        self.assertTrue(np.isnan(su.hold(v, 5)).all())

    def test_works_on_multi_dimensional_values(self):
        v = np.full((4, 3, 2), np.nan)
        v[0] = 7.0
        out = su.hold(v, 2)
        self.assertTrue((out[:3] == 7.0).all())
        self.assertTrue(np.isnan(out[3]).all())


class ResampleTest(unittest.TestCase):
    def test_interpolates_between_frames(self):
        out = su.resample(np.array([0.0, 10.0, 20.0]), 4, 0.5)
        self.assertEqual(out.tolist(), [0.0, 5.0, 10.0, 15.0])

    def test_a_missing_neighbour_makes_the_result_missing(self):
        out = su.resample(np.array([0.0, np.nan, 4.0]), 3, 1.0)
        self.assertTrue(np.isnan(out[0]) and np.isnan(out[1]))      # NaN stays NaN, also at the edge of a hole
        self.assertEqual(out[2], 4.0)

    def test_clamps_at_the_end(self):
        self.assertEqual(su.resample(np.array([0.0, 10.0]), 4, 1.0).tolist(), [0.0, 10.0, 10.0, 10.0])

    def test_vectors_keep_their_shape(self):
        self.assertEqual(su.resample(np.zeros((5, 2)), 7, 0.5).shape, (7, 2))


class ResampleKeypointsTest(unittest.TestCase):
    def points(self, *xs):
        kp = np.zeros((len(xs), 17, 3))
        kp[:, :, 0] = np.array(xs)[:, None]
        kp[:, :, 2] = 1.0
        return kp

    def test_same_lens_is_averaged(self):
        kp, lens = su.resample_keypoints(self.points(0.0, 10.0), np.array([0.0, 0.0]), 3, 0.5)
        self.assertEqual(kp[1, 0, 0], 5.0)
        self.assertEqual(lens.tolist(), [0.0, 0.0, 0.0])

    def test_different_lenses_are_not_mixed(self):
        kp, lens = su.resample_keypoints(self.points(0.0, 10.0), np.array([0.0, 1.0]), 3, 0.5)
        self.assertIn(kp[1, 0, 0], (0.0, 10.0))
        self.assertIn(lens[1], (0.0, 1.0))

    def test_missing_frames_stay_missing(self):
        kp = self.points(0.0, 10.0)
        kp[:] = np.nan
        out, lens = su.resample_keypoints(kp, np.array([np.nan, np.nan]), 2, 1.0)
        self.assertTrue(np.isnan(out).all() and np.isnan(lens).all())


class ConvolveSameTest(unittest.TestCase):
    def test_equals_numpy_for_a_series_longer_than_the_kernel(self):
        x, kernel = np.arange(20.0) ** 2, np.hanning(7)
        np.testing.assert_allclose(su.convolve_same(x, kernel), np.convolve(x, kernel, "same"))

    def test_equals_numpy_for_every_length_from_the_kernel_length_on_with_odd_and_even_kernels(self):
        rng = np.random.default_rng(5)
        for size in (1, 2, 3, 4, 5, 6, 11):
            kernel = rng.random(size)
            for n in range(size, size + 14):
                x = rng.normal(size=n)
                np.testing.assert_allclose(su.convolve_same(x, kernel), np.convolve(x, kernel, "same"), atol=1e-12)

    def test_equals_numpy_for_boolean_series_as_the_track_limits_use_them(self):
        rng = np.random.default_rng(6)
        for n in range(5, 40):
            flags = rng.random(n) < 0.3
            np.testing.assert_array_equal(su.convolve_same(flags, np.ones(5)) > 0, np.convolve(flags, np.ones(5), "same") > 0)

    def test_keeps_the_length_of_a_series_shorter_than_the_kernel(self):
        out = su.convolve_same(np.ones(3), np.ones(11))
        np.testing.assert_allclose(out, [3.0, 3.0, 3.0])


if __name__ == "__main__":
    unittest.main()
