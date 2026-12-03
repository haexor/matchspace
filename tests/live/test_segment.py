import unittest

import numpy as np

from live.common import segment


def sample(frames=5, entities=40, players=(0, 3, 17), poses=True):
    rng = np.random.default_rng(1)
    pos = rng.uniform(-50, 50, (frames, entities, 3))
    pos = np.round(pos, 2)
    flags = rng.integers(0, 8, (frames, entities), dtype=np.uint8)
    pose = rng.integers(-900, 900, (frames, len(players), 20, 3), dtype=np.int16) if poses else None
    return segment.Segment(index=12, first_frame=60, positions=pos, flags=flags, slots=list(players), poses=pose)


class SegmentTests(unittest.TestCase):
    def test_round_trip(self):
        seg = sample()
        out = segment.decode(segment.encode(seg))
        self.assertEqual((out.index, out.first_frame, out.frames, out.entities), (12, 60, 5, 40))
        self.assertEqual(out.slots, [0, 3, 17])
        np.testing.assert_allclose(out.positions, seg.positions, atol=0.0051)
        np.testing.assert_array_equal(out.flags, seg.flags)
        np.testing.assert_array_equal(out.poses, seg.poses)

    def test_header_layout(self):
        raw = segment.encode(sample())
        self.assertEqual(raw[:4], b"MSLS")
        self.assertEqual(raw[4], 1)                      # version
        self.assertEqual(raw[5] & 1, 1)                  # poses present
        self.assertEqual(int.from_bytes(raw[6:8], "little"), 5)
        self.assertEqual(int.from_bytes(raw[8:12], "little"), 12)
        self.assertEqual(int.from_bytes(raw[12:16], "little"), 60)
        self.assertEqual(int.from_bytes(raw[16:18], "little"), 40)
        self.assertEqual(int.from_bytes(raw[18:20], "little"), 3)
        self.assertEqual(list(raw[20:23]), [0, 3, 17])

    def test_not_captured_uses_the_sentinel(self):
        seg = sample(poses=False)
        seg.positions[2, 5, :] = np.nan
        raw = segment.encode(seg)
        out = segment.decode(raw)
        self.assertTrue(np.isnan(out.positions[2, 5]).all())
        self.assertFalse(np.isnan(out.positions[2, 6]).any())
        # the sentinel in the byte stream
        offset = 20 + 3
        index = ((2 * 40) + 5) * 3
        value = int.from_bytes(raw[offset + index * 2: offset + index * 2 + 2], "little", signed=True)
        self.assertEqual(value, -32768)

    def test_no_poses_means_flag_clear_and_smaller(self):
        with_poses = segment.encode(sample(poses=True))
        without = segment.encode(sample(poses=False))
        self.assertEqual(without[5] & 1, 0)
        self.assertEqual(segment.decode(without).poses, None)
        self.assertLess(len(without), len(with_poses))

    def test_shorter_last_segment(self):
        seg = sample(frames=2)
        out = segment.decode(segment.encode(seg))
        self.assertEqual(out.frames, 2)
        self.assertEqual(out.positions.shape, (2, 40, 3))

    def test_more_than_five_frames_is_refused(self):
        with self.assertRaises(segment.SegmentError):
            segment.encode(sample(frames=6))

    def test_size_stays_under_one_megabyte_for_a_full_match_scene(self):
        seg = sample(players=tuple(range(36)))
        self.assertLess(len(segment.encode(seg)), 1024 * 1024)

    def test_flag_bits(self):
        self.assertEqual(segment.FLAG_INFERRED, 1)
        self.assertEqual(segment.FLAG_LATE, 2)
        self.assertEqual(segment.FLAG_NOT_TRACKED, 4)

    def test_truncated_input_is_refused(self):
        raw = segment.encode(sample())
        with self.assertRaises(segment.SegmentError):
            segment.decode(raw[:-1])
        with self.assertRaises(segment.SegmentError):
            segment.decode(raw + b"\x00")

    def test_wrong_magic_and_higher_version_are_refused(self):
        raw = bytearray(segment.encode(sample()))
        bad = bytes(b"XXXX" + raw[4:])
        with self.assertRaises(segment.SegmentError):
            segment.decode(bad)
        raw[4] = 2
        with self.assertRaises(segment.SegmentError):
            segment.decode(bytes(raw))

    def test_pose_shape_must_match_the_slot_list(self):
        seg = sample()
        seg.poses = seg.poses[:, :2]
        with self.assertRaises(segment.SegmentError):
            segment.encode(seg)

    def test_position_precision_is_one_centimetre(self):
        seg = sample(poses=False)
        seg.positions[0, 0] = [12.344, -3.456, 0.5]
        out = segment.decode(segment.encode(seg))
        np.testing.assert_allclose(out.positions[0, 0], [12.34, -3.46, 0.5], atol=0.0051)


if __name__ == "__main__":
    unittest.main()
