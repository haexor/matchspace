"""tools/shot_list.py: cuts, transitions and shot kinds on synthetic clips (032 US1)."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import shot_list as sl  # noqa: E402

GREEN, RED, BLUE = (40, 140, 40), (40, 40, 180), (170, 90, 30)   # BGR


def pitch(colour, shift, seed):
    """A coloured picture with white lines that move with `shift` (a panning camera) and some noise."""
    rng = np.random.default_rng(seed)
    img = np.empty((90, 160, 3), np.uint8)
    img[:] = colour
    for x in range(-200, 360, 40):
        c = x + shift
        if 0 <= c < 158:
            img[:, c:c + 2] = 230
    return np.clip(img.astype(int) + rng.integers(-6, 7, img.shape), 0, 255).astype(np.uint8)


def clip(parts):
    """Frames from (colour, count) parts; a part ("dissolve", a, b, count) blends colour a into colour b."""
    frames, f = [], 0
    for part in parts:
        if part[0] == "dissolve":
            _, a, b, count = part
            for k in range(count):
                w = (k + 1) / (count + 1)
                frames.append((pitch(a, f, f) * (1 - w) + pitch(b, f, f) * w).astype(np.uint8))
                f += 1
        else:
            colour, count = part
            for _ in range(count):
                frames.append(pitch(colour, f, f))
                f += 1
    return frames


def cuts_of(frames):
    feats = [sl.frame_features(img) for img in frames]
    return sl.find_cuts([h for h, _, _ in feats], [g for _, g, _ in feats])


class Cuts(unittest.TestCase):
    def test_a_panning_shot_has_no_cut(self):
        self.assertEqual(cuts_of(clip([(GREEN, 60)])), [])

    def test_hard_cut_at_the_right_frame(self):
        self.assertEqual(cuts_of(clip([(GREEN, 40), (RED, 40)])), [(40, "hard")])

    def test_dissolve_separates_the_two_shots_inside_it(self):
        frames = clip([(GREEN, 40), ("dissolve", GREEN, BLUE, 12), (BLUE, 40)])
        shots = [s for s in sl.shots_from_cuts(cuts_of(frames), len(frames)) if not s["transition"]]
        self.assertEqual(len(shots), 2, shots)
        self.assertEqual(shots[0]["start"], 0)
        self.assertTrue(40 <= shots[0]["end"] <= 52, shots)
        self.assertTrue(40 <= shots[1]["start"] <= 53, shots)
        self.assertEqual(shots[1]["end"], len(frames))

    def test_slow_dissolve_is_a_soft_cut(self):
        hists = [np.full((30, 16, 1), 0, np.float32) for _ in range(60)]
        for i, h in enumerate(hists):   # mass moves from bin 5 to bin 20 over frames 20..29, one small step per frame
            w = min(max((i - 20) / 10, 0.0), 1.0)
            h[5, 3, 0], h[20, 3, 0] = 1 - w, w
            h[12, 8, 0] = 0.3
        greys = [np.zeros((90, 160), np.float32)] * 60
        cuts = sl.find_cuts(hists, greys)
        self.assertEqual([k for _, k in cuts], ["soft"], cuts)
        self.assertTrue(20 <= cuts[0][0] <= 30, cuts)

class Shots(unittest.TestCase):
    def test_shots_cover_the_video_without_gap_or_overlap(self):
        shots = sl.shots_from_cuts([(30, "hard"), (34, "hard"), (38, "hard"), (90, "soft")], 150)
        self.assertEqual(shots[0]["start"], 0)
        self.assertEqual(shots[-1]["end"], 150)
        for a, b in zip(shots, shots[1:]):
            self.assertEqual(a["end"], b["start"])

    def test_close_cuts_form_one_transition(self):
        shots = sl.shots_from_cuts([(30, "hard"), (34, "hard"), (38, "hard")], 100)
        self.assertEqual([(s["start"], s["end"], s["transition"]) for s in shots], [(0, 30, False), (30, 38, True), (38, 100, False)])

    def test_replay_between_two_transitions(self):
        shots = [{"kind": k} for k in ("main", "transition", "main", "transition", "main")]
        self.assertEqual([s["kind"] for s in sl.mark_replays(shots)], ["main", "transition", "replay", "transition", "main"])


class Kinds(unittest.TestCase):
    def shot(self, frames=250):
        return {"start": 0, "end": frames, "transition": False}

    def test_main_camera(self):
        self.assertEqual(sl.classify(self.shot(), 0.7, 60.0, 15, 25.0), "main")

    def test_large_persons_are_a_closeup(self):
        self.assertEqual(sl.classify(self.shot(), 0.6, 300.0, 2, 25.0), "closeup")

    def test_a_picture_without_any_person_is_not_the_main_camera(self):
        self.assertEqual(sl.classify(self.shot(), 0.7, None, 0, 25.0), "closeup")

    def test_without_the_person_detector_the_colour_decides(self):
        self.assertEqual(sl.classify(self.shot(), 0.7, None, None, 25.0), "main")

    def test_no_pitch_is_other(self):
        self.assertEqual(sl.classify(self.shot(), 0.05, None, 0, 25.0), "other")

    def test_very_short_shot_is_a_transition(self):
        self.assertEqual(sl.classify(self.shot(10), 0.7, 60.0, 15, 25.0), "transition")


if __name__ == "__main__":
    unittest.main()
