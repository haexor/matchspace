import unittest

import numpy as np

from tests import helpers  # noqa: F401  (macht tools/ importierbar)
import detector_fusion as df

FPS = 30.0


def det(frames):
    return {"video": "v.mp4", "fps": FPS, "lensSize": [2048, 1024], "frames": frames}


def frame(left=(), right=(), index=0):
    return {"frame": index, "t": index / FPS, "left": [list(b) for b in left], "right": [list(b) for b in right]}


class ConfidenceTest(unittest.TestCase):
    def test_drops_boxes_below_threshold_in_both_lenses_and_keeps_extras(self):
        d = det([frame(left=[(0, 0, 10, 20, 0.25, 1), (0, 0, 10, 20, 0.6, 2)], right=[(5, 5, 15, 25, 0.1, 0)])])
        out = df.filter_by_confidence(d, 0.3)
        self.assertEqual(out["frames"][0]["left"], [[0, 0, 10, 20, 0.6, 2]])
        self.assertEqual(out["frames"][0]["right"], [])
        self.assertEqual(len(d["frames"][0]["left"]), 2, "das Original bleibt unverändert")

    def test_keeps_a_box_exactly_at_the_threshold(self):
        out = df.filter_by_confidence(det([frame(left=[(0, 0, 1, 1, 0.3)])]), 0.3)
        self.assertEqual(len(out["frames"][0]["left"]), 1)


class TileTest(unittest.TestCase):
    def test_tiles_cover_the_axis_and_end_flush(self):
        starts = df.tile_origins(2048, 640, 0.25)
        self.assertEqual(starts[0], 0)
        self.assertEqual(starts[-1], 2048 - 640)
        self.assertTrue(all(b - a <= 640 * 0.75 + 1 for a, b in zip(starts, starts[1:])), "Überlappung mindestens 25 %")

    def test_short_axis_gets_one_tile(self):
        self.assertEqual(df.tile_origins(500, 640, 0.25), [0])

    def test_exact_fit_has_no_duplicate_tile(self):
        self.assertEqual(df.tile_origins(1280, 640, 0.0), [0, 640])


    def test_invalid_parameters_are_refused(self):
        for size, overlap in ((0, 0.25), (640, 1.0), (640, -0.1)):
            with self.assertRaises(ValueError):
                df.tile_origins(2048, size, overlap)


class NmsTest(unittest.TestCase):
    def test_keeps_the_surest_of_overlapping_boxes(self):
        kept = df.greedy_nms([(0, 0, 10, 10, 0.4), (1, 1, 10, 10, 0.9), (50, 50, 60, 60, 0.3)])
        self.assertEqual([b[4] for b in kept], [0.9, 0.3])

    def test_empty(self):
        self.assertEqual(df.greedy_nms([]), [])


class FuseTest(unittest.TestCase):
    def test_matching_boxes_are_averaged_and_extras_come_from_the_first(self):
        a = det([frame(left=[(0, 0, 10, 20, 0.8, 1)])])
        b = det([frame(left=[(2, 0, 12, 20, 0.6, 0)])])
        out = df.fuse_detections(a, b)["frames"][0]["left"]
        self.assertEqual(out, [[1.0, 0.0, 11.0, 20.0, 0.7, 1]])

    def test_confidence_is_not_rounded_when_averaging(self):
        a = det([frame(left=[(0, 0, 10, 20, 0.26)])])
        b = det([frame(left=[(0, 0, 10, 20, 0.26)])])
        out = df.fuse_detections(a, b)["frames"][0]["left"]
        self.assertAlmostEqual(out[0][4], 0.26)
        self.assertEqual(len(df.filter_by_confidence(df.fuse_detections(a, b), 0.3)["frames"][0]["left"]), 0)

    def test_single_model_boxes_need_the_single_confidence(self):
        a = det([frame(left=[(0, 0, 10, 20, 0.45), (100, 0, 110, 20, 0.55)])])
        b = det([frame(left=[(200, 0, 210, 20, 0.49), (300, 0, 310, 20, 0.9)])])
        out = df.fuse_detections(a, b)["frames"][0]["left"]
        self.assertEqual([round(x[0]) for x in out], [100, 300])

    def test_each_box_of_the_second_model_matches_at_most_once(self):
        a = det([frame(left=[(0, 0, 10, 20, 0.9), (0, 1, 10, 21, 0.9)])])
        b = det([frame(left=[(0, 0, 10, 20, 0.9)])])
        out = df.fuse_detections(a, b)["frames"][0]["left"]
        self.assertEqual(len(out), 2, "die zweite Box von a hat keinen Partner und ist sicher genug")

    def test_different_frame_counts_are_refused(self):
        with self.assertRaises(ValueError):
            df.fuse_detections(det([frame()]), det([frame(), frame(index=1)]))


    def test_mismatched_frame_numbers_are_refused(self):
        with self.assertRaises(ValueError):
            df.fuse_detections(det([frame(index=0)]), det([frame(index=1)]))


class BallMergeTest(unittest.TestCase):
    @staticmethod
    def track(points):
        return np.array([[np.nan, np.nan] if p is None else p for p in points], float)

    def test_fills_a_gap_when_the_ball_can_get_there(self):
        primary = self.track([(0, 0), None, None, (0.3, 0)])
        secondary = self.track([None, (0.1, 0), (0.2, 0), None])
        merged, added = df.merge_ball_tracks(primary, secondary, FPS)
        self.assertEqual(added, 2)
        np.testing.assert_allclose(merged[1:3], [[0.1, 0], [0.2, 0]])

    def test_rejects_a_point_the_ball_cannot_reach(self):
        primary = self.track([(0, 0), None, (0.2, 0)])
        secondary = self.track([None, (30, 0), None])   # 30 m in einem Bild (1/30 s) wären über 900 m/s
        merged, added = df.merge_ball_tracks(primary, secondary, FPS)
        self.assertEqual(added, 0)
        self.assertTrue(np.isnan(merged[1, 0]))

    def test_does_not_overwrite_known_points_and_does_not_change_the_input(self):
        primary = self.track([(0, 0), (0.1, 0)])
        before = primary.copy()
        merged, added = df.merge_ball_tracks(primary, self.track([(5, 5), (5, 5)]), FPS)
        self.assertEqual(added, 0)
        np.testing.assert_array_equal(merged, before)
        np.testing.assert_array_equal(primary, before)

    def test_different_lengths_are_refused(self):
        with self.assertRaises(ValueError):
            df.merge_ball_tracks(self.track([(0, 0)]), self.track([(0, 0), None]), FPS)

    def test_edge_gap_needs_only_the_neighbour_on_one_side(self):
        primary = self.track([None, (0, 0)])
        merged, added = df.merge_ball_tracks(primary, self.track([(0.1, 0), None]), FPS)
        self.assertEqual(added, 1)

    def test_added_points_count_as_neighbours_for_the_next_gap_frame(self):
        primary = self.track([(0, 0), None, None, None, None])
        secondary = self.track([None, (0.2, 0), (0.4, 0), (0.6, 0), (4.5, 0)])
        merged, added = df.merge_ball_tracks(primary, secondary, FPS)
        # (4.5, 0) is in reach of the only primary point four frames back (5.4 m), but not of the added (0.6, 0) one frame back (1.9 m)
        self.assertEqual(added, 3)
        self.assertTrue(np.isnan(merged[4]).all())


if __name__ == "__main__":
    unittest.main()
