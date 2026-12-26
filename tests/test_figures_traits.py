import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import body_pose as bp
from figures import traits

GRASS, SHIRT, SKIN, BLACK, BOOT = (40, 110, 30), (200, 20, 20), (190, 140, 110), (15, 15, 18), (230, 120, 20)


def figure():
    """An RGB picture of a person in front of grass, and their MHR70 points: long black sleeves, bare knees, orange boots."""
    p = np.full((70, 2), 200.0)
    p[[bp.NOSE, bp.L_EAR, bp.R_EAR, bp.NECK]] = (200, 80), (206, 76), (194, 76), (200, 110)
    for side, x in (("L", 40), ("R", -40)):
        for name, at in (("SHOULDER", (x, 130)), ("ELBOW", (x * 1.6, 180)), ("WRIST", (x * 1.8, 230)), ("HIP", (x * 0.6, 240)), ("KNEE", (x * 0.6, 320)),
                         ("ANKLE", (x * 0.6, 400)), ("HEEL", (x * 0.6, 410)), ("BIG_TOE", (x * 1.4, 415))):
            p[getattr(bp, f"{side}_{name}")] = 200 + at[0], at[1]
    image = np.full((480, 400, 3), GRASS, np.uint8)

    def limb(a, b, colour, width):
        for side in "LR":
            q = [tuple(int(v) for v in p[getattr(bp, f"{side}_{name}")]) for name in (a, b)]
            cv2.line(image, *q, colour, width)
    cv2.rectangle(image, (160, 125), (240, 245), SHIRT, -1)
    limb("HIP", "KNEE", SKIN, 24)
    limb("KNEE", "ANKLE", SHIRT, 24)
    for side in "LR":
        cv2.circle(image, tuple(int(v) for v in p[getattr(bp, f"{side}_KNEE")]), 14, SKIN, -1)
    limb("HEEL", "BIG_TOE", BOOT, 12)
    limb("SHOULDER", "WRIST", BLACK, 16)
    limb("SHOULDER", "ELBOW", BLACK, 16)
    limb("ELBOW", "WRIST", BLACK, 16)
    cv2.circle(image, (200, 78), 24, SKIN, -1)
    cv2.ellipse(image, (200, 66), (26, 22), 0, 180, 360, (90, 60, 30), -1)
    return image, p


class PartsTest(unittest.TestCase):
    def test_every_part_has_its_colour(self):
        medians = {}
        for part, pixels in traits.body_parts(*figure()):
            medians.setdefault(part, []).append(np.median(pixels, axis=0).tolist())
        self.assertEqual({part: values[0] for part, values in medians.items()},
                         {"boot": [*BOOT], "arm": [*BLACK], "upper": [*BLACK], "sock": [*SHIRT], "knee": [*SKIN], "hair": [90, 60, 30], "face": [*SKIN],
                          "shirt": [*SHIRT], "shorts": [*SKIN]})
        self.assertEqual(len(medians["boot"]), 2)

    def test_a_far_away_person_is_not_measured(self):
        image, points = figure()
        self.assertEqual(traits.body_parts(image, points * 0.1), [])


class MeasureTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "view").mkdir()
        image, points = figure()
        rel = np.zeros((30, 70, 3))
        rel[:, bp.NOSE] = 0, -1, 0                             # looks towards the camera
        rel[15:, bp.NOSE] = 0, 1, 0                            # and away from it
        self.obs = {"occluded": np.zeros(30), "k2": np.repeat(points[None], 30, axis=0) / 2, "rel": rel, "track": np.zeros((30, 2)), "C": np.full((30, 3), [0, -40, 8]),
                    "view_scale": 2.0, "view_frame": np.arange(30)}
        for f in range(30):
            cv2.imwrite(str(self.folder / "view" / f"{f:04d}.jpg"), image[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 98])

    def measure(self):
        np.savez(self.folder / "obs.npz", **self.obs)
        return traits.measure(self.folder)

    def test_the_face_counts_only_from_the_front(self):
        parts = self.measure()
        self.assertEqual((parts["face"]["n"], parts["boot"]["n"]), (5, 20))        # frames 0, 3, ... 12 of ten; both boots of ten frames
        self.assertEqual((parts["arm"]["dark"], parts["knee"]["dark"]), (1.0, 0.0))

    def test_covered_and_unread_frames_are_left_out(self):
        self.obs["occluded"][:15], self.obs["occluded"][15:27] = 0.3, np.nan
        self.assertEqual(self.measure()["arm"]["n"], 2)


class NumbersTest(unittest.TestCase):
    def test_tracks_joined_one_after_the_other_belong_to_the_last_one(self):
        meta = {"entities": [{"id": "a"}, {"id": "b", "number": 7, "joined": ["d"]}, {"id": "c", "number": 7}, {"id": "e", "number": 8}],
                "joined": [{"kept": "b", "dropped": "c"}, {"kept": "a", "dropped": "b"}]}
        self.assertEqual(traits.joined_names(meta), {"a": "a", "b": "a", "c": "a", "d": "a", "e": "e"})
        self.assertEqual([traits.safe_number(meta, p) for p in "ae"], [7, 8])
        meta["entities"][2]["number"] = 9
        self.assertIsNone(traits.safe_number(meta, "a"))

    def test_readings_of_joined_tracks_add_up(self):
        with tempfile.TemporaryDirectory() as folder:
            detections = Path(folder) / "clip.det.json"
            self.assertEqual(traits.number_sums(detections, {"entities": []}), {})
            probabilities = np.zeros((3, 100))
            probabilities[[0, 1, 2], [7, 7, 9]] = 0.9, 0.8, 0.6
            np.savez(f"{detections}.numbers.npz", frame=[0, 1, 2], lens=[0, 0, 1], box=[3, 3, 4], probs=probabilities)
            players = {"a": {"detections": [[0, 0, 3]]}, "b": {"detections": [[1, 0, 3]]}, "c": {"detections": [[2, 1, 4], [5, 0, 0]]}}
            Path(f"{detections}.identity.json").write_text(json.dumps({"players": players}))
            meta = {"entities": [{"id": "a"}, {"id": "b"}, {"id": "c"}], "joined": [{"kept": "a", "dropped": "b"}]}
            sums = traits.number_sums(detections, meta)
        self.assertAlmostEqual(sums["a"][7], 1.7)
        self.assertEqual(traits.listed(sums["c"]), {"9": 0.6})
        self.assertEqual(traits.listed(None), {})


if __name__ == "__main__":
    unittest.main()
