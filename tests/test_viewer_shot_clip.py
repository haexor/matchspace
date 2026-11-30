import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import viewer_shot as vs


class ClipTest(unittest.TestCase):
    def test_frames_at_quarter_speed(self):
        frames = vs.clip_frames(80, 82, 0.25)
        self.assertEqual(len(frames), 9)                       # 2 scene frames at a quarter: 8 steps
        self.assertAlmostEqual(frames[1] - frames[0], 0.25)
        self.assertEqual(frames[-1], 82)

    def test_frames_at_full_speed_and_empty_range(self):
        self.assertEqual(vs.clip_frames(0, 4, 1), [0, 1, 2, 3, 4])
        self.assertEqual(vs.clip_frames(5, 4, 1), [])

    def test_speed_from_the_query(self):
        self.assertEqual(vs.clip_speed("player=own-6&from=3.2&speed=0.5"), 0.5)
        self.assertEqual(vs.clip_speed("player=own-6"), 0.25)
        self.assertEqual(vs.clip_speed("speed=3"), 0.25)
        self.assertEqual(vs.clip_speed("speed=x"), 0.25)

    def test_clips_only_under_data_work(self):
        self.assertEqual(vs.clip_output("data/work/motion/a.mp4"), Path("data/work/motion/a.mp4").resolve())
        with self.assertRaises(SystemExit):
            vs.clip_output("web/data/a.mp4")
        with self.assertRaises(SystemExit):
            vs.clip_output("data/work/a.png")


if __name__ == "__main__":
    unittest.main()
