"""Close-up sightings (tools/closeups.py) on drawn backs and made-up keypoints: no model, no broadcast picture."""
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import closeups as C


def keypoints(ls, rs, conf=0.9, face=None):
    kp = np.zeros((17, 3), np.float32)
    kp[C.L_SHOULDER] = (*ls, conf)
    kp[C.R_SHOULDER] = (*rs, conf)
    for i, p in (face or {}).items():
        kp[i] = (*p, 0.9)
    return kp


def drawn_back(name="MILLER", number="7", shirt=(40, 30, 120), ink=(240, 240, 240), size=(300, 240)):
    """A shirt back as the crop of back_box gives it: name line in the upper part, a tall number below, grass at the sides."""
    H, W = size
    img = np.full((H, W, 3), (40, 140, 50), np.uint8)
    cv2.rectangle(img, (20, 0), (W - 20, H), shirt, -1)
    cv2.putText(img, name, (55, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.9, ink, 3, cv2.LINE_AA)
    cv2.putText(img, number, (95, 250), cv2.FONT_HERSHEY_SIMPLEX, 4.5, ink, 14, cv2.LINE_AA)
    return img


class SideTest(unittest.TestCase):
    def test_left_shoulder_on_the_left_is_the_back(self):
        self.assertEqual(C.view_side(keypoints((100, 200), (220, 205))), "back")
        self.assertEqual(C.view_side(keypoints((220, 200), (100, 205))), "front")

    def test_sideways_or_unseen_shoulders_are_neither(self):
        self.assertIsNone(C.view_side(keypoints((150, 200), (155, 260))))
        self.assertIsNone(C.view_side(keypoints((100, 200), (220, 205), conf=0.2)))


class RegionTest(unittest.TestCase):
    def test_back_box_hangs_below_the_shoulders_and_stays_in_the_image(self):
        box = C.back_box(keypoints((100, 200), (300, 200)), (720, 1280))
        self.assertEqual(box, (50, 150, 350, 430))
        box = C.back_box(keypoints((0, 650), (200, 650)), (720, 1280))
        self.assertEqual((box[0], box[3]), (0, 720))

    def test_no_back_from_narrow_shoulders(self):
        self.assertIsNone(C.back_box(keypoints((100, 200), (120, 200)), (720, 1280)))

    def test_head_box_holds_the_face_points(self):
        kp = keypoints((120, 300), (280, 300), face={C.NOSE: (200, 200), C.L_EYE: (215, 185), C.R_EYE: (185, 185),
                                                      C.L_EAR: (235, 195), C.R_EAR: (165, 195)})
        x0, y0, x1, y1 = C.head_box(kp, (720, 1280))
        self.assertTrue(x0 < 165 and x1 > 235 and y0 < 150 and y1 > 240)

    def test_shirt_colour_is_read_below_the_shoulders(self):
        img = np.zeros((400, 400, 3), np.uint8)
        img[200:] = (40, 30, 120)
        lab = C.shirt_lab(img, keypoints((100, 180), (300, 180)))
        want = cv2.cvtColor(np.uint8([[[40, 30, 120]]]), cv2.COLOR_BGR2LAB)[0, 0]
        np.testing.assert_allclose(lab, want, atol=1)


class PrintTest(unittest.TestCase):
    def test_finds_name_line_above_the_number(self):
        name, number = C.text_parts(drawn_back())
        self.assertIsNotNone(name)
        self.assertIsNotNone(number)
        self.assertLess(name[3], number[1])                  # the name lies above the number
        self.assertGreater(name[2] - name[0], 2 * (name[3] - name[1]))
        self.assertGreater(number[3] - number[1], 0.25 * 300)

    def test_dark_print_on_a_light_shirt(self):
        name, number = C.text_parts(drawn_back(shirt=(235, 235, 235), ink=(30, 30, 30)))
        self.assertIsNotNone(name)
        self.assertIsNotNone(number)

    def test_plain_shirt_has_no_print(self):
        self.assertEqual(C.text_parts(drawn_back(name="", number="")), (None, None))

    def test_padded_crop_keeps_the_box_inside(self):
        img = np.zeros((100, 100, 3), np.uint8)
        self.assertEqual(C.padded(img, (0, 0, 20, 10), 0.3).shape[:2], (10 + 2 * 4, 20 + 2 * 4))


class ReadingTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(C.clean_number(" 7."), 7)
        self.assertEqual(C.clean_number("No 23"), 23)
        self.assertIsNone(C.clean_number("123"))
        self.assertIsNone(C.clean_number("0"))
        self.assertIsNone(C.clean_number("ABC"))

    def test_names(self):
        self.assertEqual(C.clean_name("Mustergaard."), "MUSTERGAARD")
        self.assertEqual(C.clean_name("O'NEIL-SMITH"), "O'NEIL-SMITH")
        self.assertIsNone(C.clean_name("A1"))
        self.assertIsNone(C.clean_name("Cashier"))          # TrOCR's receipt words for print it cannot read
        self.assertIsNone(C.clean_name("TOTAL AMOUNT"))

    def test_a_smeared_back_is_less_sharp(self):
        back = drawn_back()
        self.assertGreater(C.sharpness(back), 2 * C.sharpness(cv2.blur(back, (25, 1))))

    def test_vote_takes_the_heaviest_value(self):
        self.assertEqual(C.vote([(3, 0.9), (1, 0.3), (3, 0.5)]), (3, 0.824))

    def test_vote_leaves_an_unclear_value_empty(self):
        value, share = C.vote([(3, 0.4), (1, 0.4), (8, 0.4)])
        self.assertIsNone(value)
        self.assertAlmostEqual(share, 0.333, places=3)
        self.assertEqual(C.vote([(None, 0.9)]), (None, 0.0))

    def test_a_number_counts_only_when_both_readers_agree(self):
        self.assertEqual(C.agreed((3, 0.9), (3, 0.6)), (3, 0.6))
        self.assertEqual(C.agreed((1, 0.9), (7, 0.8)), (None, 0.0))
        self.assertEqual(C.agreed((None, 0.9), (None, 0.8)), (None, 0.0))

    def test_similar_names_count_together_under_the_heaviest_spelling(self):
        value, share = C.vote([("MUSTERGARD", 0.4), ("MUSTERGAARD", 0.5), ("MUSTERGRRAD", 0.2), ("WWW", 0.1)], C.similar_names)
        self.assertEqual(value, "MUSTERGAARD")
        self.assertAlmostEqual(share, 1.1 / 1.2, places=3)


class FaceTest(unittest.TestCase):
    def face(self, nose_x):
        p = np.zeros((468, 2), np.float32)
        p[C.EYE_OUTER[0]], p[C.EYE_OUTER[1]] = (100, 100), (200, 100)
        p[C.NOSE_TIP] = (nose_x, 150)
        return p

    def test_straight_face_scores_one_and_a_turned_face_less(self):
        self.assertAlmostEqual(C.frontal_score(self.face(150)), 1.0)
        self.assertAlmostEqual(C.frontal_score(self.face(175)), 0.5)
        self.assertEqual(C.frontal_score(self.face(210)), 0.0)


def obs(frame, box, numbers=(), names=(), lab=None):
    return {"frame": frame, "box": list(box), "side": "back", "lab": lab, "numbers": list(numbers), "names": list(names),
            "face": None, "back": None}


class LinkTest(unittest.TestCase):
    def test_persons_continue_by_overlap(self):
        frames = [[obs(0, (0, 0, 100, 300)), obs(0, (500, 0, 600, 300))],
                  [obs(5, (10, 0, 110, 300))],
                  [obs(10, (20, 0, 120, 300)), obs(10, (510, 0, 610, 300))]]
        tracks = C.link(frames)
        self.assertEqual([[o["frame"] for o in t] for t in tracks], [[0, 5, 10], [0, 10]])

    def test_a_long_gap_starts_a_new_person(self):
        frames = [[obs(0, (0, 0, 100, 300))], [], [], [], [obs(20, (0, 0, 100, 300))]]
        self.assertEqual(len(C.link(frames)), 2)


class SummaryTest(unittest.TestCase):
    def test_votes_readings_and_finds_the_team(self):
        track = [obs(0, (0, 0, 100, 300), numbers=[(3, 0.9), (1, 0.4)], names=[("MUSTERGAARD", 0.5)], lab=[40, 150, 140]),
                 obs(5, (0, 0, 120, 360), numbers=[(3, 0.7)], names=[("MUSTERGARD", 0.4)], lab=[42, 152, 138])]
        clusters = {"centres": [[200, 128, 128], [40, 150, 140]], "classes": {"0": 0, "1": 1}}   # as veo_colors stores them
        with tempfile.TemporaryDirectory() as d:
            item = C.summarise(track, 33, "closeup", 1, Path(d), clusters)
        self.assertEqual((item["id"], item["number"], item["name"], item["team"]), ("033-01", 3, "MUSTERGAARD", 1))
        self.assertEqual(item["frames"], [0, 5])
        self.assertEqual(item["box"], [0, 0, 120, 360])
        self.assertIsNone(item["face"])

    def test_writes_the_best_face_crop(self):
        face = {"box": [1, 2, 3, 4], "frontal": 0.9, "widthPx": 120.0, "score": 0.5, "image": np.zeros((20, 20, 3), np.uint8)}
        better = dict(face, frontal=1.0, score=0.6, image=np.full((20, 20, 3), 255, np.uint8))
        track = [dict(obs(0, (0, 0, 100, 300)), face=face), dict(obs(5, (0, 0, 100, 300)), face=better)]
        with tempfile.TemporaryDirectory() as d:
            item = C.summarise(track, 6, "closeup", 0, Path(d), None)
            self.assertEqual(item["face"]["frame"], 5)
            self.assertEqual(item["face"]["frontal"], 1.0)
            self.assertEqual(cv2.imread(item["crop"]["face"]).mean(), 255)
        self.assertNotIn("image", item["face"])


class CarryOverTest(unittest.TestCase):
    """A new run keeps what the owner confirmed."""
    @staticmethod
    def sighting(id_, shot, box=(0, 0, 10, 20)):
        return {"id": id_, "shot": shot, "frames": [1, 6], "box": list(box)}

    @staticmethod
    def link(player, ids, confirmed=True):
        return {"scene": "s", "player": player, "items": ids, "confirmed": confirmed}

    def test_a_confirmed_link_stays_a_proposal_does_not(self):
        old = {"items": [self.sighting("a", 1), self.sighting("b", 1)],
               "links": [self.link("own-9", ["a"]), self.link("own-8", ["b"], confirmed=False)]}
        _, links, lost = C.carry_over(old, [self.sighting("a", 1), self.sighting("b", 1)])
        self.assertEqual(([x["player"] for x in links], lost), (["own-9"], []))

    def test_a_link_to_a_sighting_that_changed_is_lost_and_named(self):
        old = {"items": [self.sighting("a", 1)], "links": [self.link("own-9", ["a"])]}
        _, links, lost = C.carry_over(old, [self.sighting("a", 1, (50, 0, 60, 20))])
        self.assertEqual((links, [x["player"] for x in lost]), ([], ["own-9"]))

    def test_a_run_over_some_shots_keeps_the_others(self):
        old = {"items": [self.sighting("a", 1), self.sighting("b", 2)], "links": [self.link("own-9", ["a"])]}
        items, links, _ = C.carry_over(old, [self.sighting("b", 2)], only={2})
        self.assertEqual(([i["id"] for i in items], [x["player"] for x in links]), (["a", "b"], ["own-9"]))


class FrameMemoryTest(unittest.TestCase):
    """The observations of a whole video stay in memory: their crops must not hold on to the frames."""

    class Readers:
        def __init__(self, person, points):
            self.person, self.points = person, points

        def persons(self, image):
            return np.float32([[0, 0, 640, 700]]), self.person[None]

        def text(self, bgr):
            return "", 0.0

        def number(self, back, box):
            return None, 0.0

        def face(self, image, box):
            return self.points

    def test_the_back_crop_is_a_copy(self):
        frame = np.zeros((720, 1280, 3), np.uint8)
        obs, = C.observe(self.Readers(keypoints((200, 200), (400, 200)), None), frame, 0)
        self.assertFalse(np.shares_memory(obs["back"]["image"], frame))

    def test_the_face_crop_is_a_copy(self):
        frame = np.zeros((720, 1280, 3), np.uint8)
        person = keypoints((420, 400), (180, 400), face={0: (300, 200), 1: (330, 170), 2: (270, 170), 3: (370, 190), 4: (230, 190)})
        points = np.random.default_rng(0).uniform((200, 100), (400, 300), (468, 2)).astype(np.float32)
        obs, = C.observe(self.Readers(person, points), frame, 0)
        self.assertFalse(np.shares_memory(obs["face"]["image"], frame))


class ShotChoiceTest(unittest.TestCase):
    def test_only_close_ups_and_replays(self):
        shots = [{"kind": "main"}, {"kind": "closeup"}, {"kind": "replay"}, {"kind": "other"}]
        self.assertEqual([i for i, _ in C.chosen_shots(shots)], [1, 2])
        self.assertEqual([i for i, _ in C.chosen_shots(shots, {2})], [2])


if __name__ == "__main__":
    unittest.main()


class TinyTextTest(unittest.TestCase):
    def test_a_strip_a_few_pixels_high_is_not_read(self):
        readers = object.__new__(C.Readers)
        self.assertEqual(readers.text(np.zeros((3, 40, 3), np.uint8)), ("", 0.0))
