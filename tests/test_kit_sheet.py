"""Kit sheet of the image AI (tools/kit_sheet.py): prompt from the facts of the team and the shirt number."""
import unittest

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import kit_sheet

TEAM = {"shirt": "green", "shorts": "white", "socks": "white", "backText": [], "extra": "black long undershirt sleeves"}


class PromptTest(unittest.TestCase):
    def test_colours_and_layout_are_in_the_prompt(self):
        p = kit_sheet.prompt_for(TEAM)
        self.assertIn("green shirt, white shorts, white socks", p)
        self.assertIn("separately", p)
        self.assertIn("no boots", p)

    def test_the_back_number_is_never_on_the_sheet(self):
        p = kit_sheet.prompt_for(TEAM)
        self.assertIn("no number", p)
        self.assertNotIn("player number", p)

    def test_back_text_comes_from_the_team_only(self):
        self.assertIn('"SV Oaks"', kit_sheet.prompt_for({**TEAM, "backText": ["SV Oaks"]}))
        self.assertNotIn("SV Oaks", kit_sheet.prompt_for(TEAM))

    def test_no_undershirt_gloves_or_boots_on_the_team_sheet(self):
        self.assertIn("Do not draw any undershirt, gloves or boots", kit_sheet.prompt_for(TEAM))

    def test_a_long_sleeved_team_gets_long_sleeves_spread_out(self):
        p = kit_sheet.prompt_for({**TEAM, "sleeves": "long"})
        self.assertIn("long-sleeved shirt", p)
        self.assertIn("stretched out to the sides", p)
        self.assertNotIn("short-sleeved", p)
        self.assertIn("short-sleeved shirt", kit_sheet.prompt_for(TEAM))


class SleevesTest(unittest.TestCase):
    def test_short_unless_the_facts_say_long(self):
        self.assertEqual(kit_sheet.sleeves_of(TEAM), "short")
        self.assertEqual(kit_sheet.sleeves_of(None), "short")
        self.assertEqual(kit_sheet.sleeves_of({**TEAM, "sleeves": "long"}), "long")

    def test_an_unknown_length_is_refused(self):
        with self.assertRaises(ValueError):
            kit_sheet.sleeves_of({"sleeves": "three-quarter"})

    def test_explicit_empty_values_are_refused_only_missing_or_null_default(self):
        self.assertEqual(kit_sheet.sleeves_of({"sleeves": None}), "short")
        for value in (False, "", 0):
            with self.assertRaises(ValueError):
                kit_sheet.sleeves_of({"sleeves": value})


def sheet_with_items():
    """Sheet (1024 × 1024, light grey background) with six pieces: two per row, left and right."""
    img = np.full((1024, 1024, 3), 217, np.uint8)
    rows = [(20, 250), (330, 200), (680, 250)]
    for y, h in rows:
        cv2.rectangle(img, (180, y), (480, y + h), (40, 160, 40), -1)
        cv2.rectangle(img, (540, y), (840, y + h), (40, 40, 160), -1)
    return img


class BoxesTest(unittest.TestCase):
    def test_six_items_are_found_in_order(self):
        b = kit_sheet.boxes_of(sheet_with_items())
        self.assertEqual(len(b), 6)
        self.assertLess(b["shirtFront"][0], b["shirtBack"][0])           # front left, back right
        self.assertLess(b["shirtFront"][1], b["shortsFront"][1])          # shirt above the shorts
        self.assertLess(b["shortsFront"][1], b["sockL"][1])

    def test_a_sheet_with_another_item_count_gives_none(self):
        img = sheet_with_items()
        cv2.rectangle(img, (10, 600), (60, 650), (0, 0, 0), -1)         # seventh piece
        self.assertIsNone(kit_sheet.boxes_of(img))

    def test_the_light_fringe_of_a_piece_is_not_smeared_outwards(self):
        img = np.full((200, 200, 3), 226, np.uint8)
        cv2.rectangle(img, (60, 60), (140, 140), (190, 190, 245), 2)       # light anti-aliased outline 2 px wide
        cv2.rectangle(img, (62, 62), (138, 138), (30, 30, 220), -1)
        out = kit_sheet.extend_edges(img).astype(int)
        beside = np.concatenate([out[40:58, 40:160].reshape(-1, 3), out[142:160, 40:160].reshape(-1, 3)])
        self.assertLess(beside[:, 1].max(), 120)                           # no light pixels in the fill (the fabric has green 30)

    def test_extended_edges_leave_no_background_grey_next_to_items(self):
        out = kit_sheet.extend_edges(sheet_with_items())
        self.assertTrue((np.abs(out[150, 150].astype(int) - np.array((217, 217, 217))) > 20).any())      # 30 px beside the piece: fabric colour, not background


def shirt_mask():
    """Shirt silhouette 300 × 280: torso columns 70 to 230, from row 12; sleeves slanting down and outwards to column 5."""
    m = np.zeros((280, 300), np.uint8)
    m[12:260, 70:230] = 1
    cv2.fillPoly(m, [np.array([[70, 12], [70, 90], [5, 115], [5, 75]], np.int32)], 1)         # left sleeve
    cv2.fillPoly(m, [np.array([[230, 12], [230, 90], [295, 115], [295, 75]], np.int32)], 1)   # right sleeve
    return m.astype(bool)


class NecklineTest(unittest.TestCase):
    def shirt(self, collar_bottom):
        """Front shirt 300 × 300: inside of the back collar dark at the top, the front collar rib, its seam at collar_bottom, the body below."""
        img = np.full((300, 300, 3), (40, 40, 200), np.uint8)
        img[5:25, 110:190] = (20, 20, 110)                     # inside of the back collar, seen through the opening
        img[collar_bottom - 3:collar_bottom, 100:200] = (25, 25, 120)   # seam under the front collar
        return img

    def test_the_front_collar_lies_below_the_back_collar(self):
        n = kit_sheet.front_neckline(self.shirt(48))
        self.assertAlmostEqual(n["depth"], 48 / 300 - kit_sheet.COLLAR_BAND, delta=0.012)
        self.assertEqual(n["half"], kit_sheet.NECK_HALF)

    def test_a_plain_shirt_gives_none(self):
        self.assertIsNone(kit_sheet.front_neckline(np.full((300, 300, 3), 120, np.uint8)))


def collar_shirts(rib=(250, 250, 250), body=(40, 160, 40)):
    """Front and back shirt rectangles 400 × 380 on light grey: torso columns 80 to 320 from row 10, shoulders sloping down to row 60
    at the sides. Front: a ring (outer half width 50, centre row 20, bottom row 64; 12 pixels wide) with the dark inside of the back collar
    above it. Back: the rib as a band 14 rows high under the top edge."""
    shirts = []
    for side in ("front", "back"):
        img = np.full((380, 400, 3), 226, np.uint8)
        cv2.fillPoly(img, [np.array([[80, 60], [150, 10], [250, 10], [320, 60], [320, 370], [80, 370]], np.int32)], body)
        if side == "front":
            cv2.ellipse(img, (200, 20), (50, 44), 0, 0, 180, rib, -1)
            cv2.ellipse(img, (200, 20), (38, 32), 0, 0, 180, (30, 30, 30), -1)
            img[10:20, 162:238] = (30, 30, 30)
        else:
            img[10:24, 150:250] = rib
        shirts.append(img)
    return shirts


class CollarTest(unittest.TestCase):
    def test_front_rib_ring_and_back_rib_in_shares(self):
        c = kit_sheet.collar_of(*collar_shirts())
        self.assertAlmostEqual(c["front"][0], 54 / 380, delta=0.008)      # the rib between its edges: below the inner edge (row 20 + 32)
        self.assertAlmostEqual(c["front"][1], 62 / 380, delta=0.008)      # above the outer edge (row 64)
        self.assertAlmostEqual(c["height"][0], 12 / 380, delta=0.012)     # the whole rib with its edges
        self.assertAlmostEqual(c["ring"][1], 50 / 400, delta=0.015)       # outer half width
        self.assertAlmostEqual(c["ring"][2], 64 / 380, delta=0.008)       # outer bottom
        self.assertGreater(c["back"][0], 10 / 380)                        # inside the light outline of the back
        self.assertAlmostEqual(c["back"][1], 22 / 380, delta=0.008)
        self.assertAlmostEqual(c["height"][1], 14 / 380, delta=0.01)      # from the top of the back to the lower edge of its rib

    def test_the_ring_fit_takes_the_outer_edge_also_when_the_inside_is_darker(self):
        c = kit_sheet.collar_of(*collar_shirts(rib=(245, 245, 245), body=(30, 120, 30)))
        self.assertGreater(c["ring"][1], 44 / 400)                        # not the inner edge (half width 38)

    def test_the_ring_is_wider_than_the_neck_opening(self):
        """White rib on a white shirt with a small, strongly drawn ellipse inside the ring (a label's shadow): it is not the ring."""
        front, back = collar_shirts(rib=(250, 250, 250), body=(246, 246, 246))
        cv2.ellipse(front, (200, 20), (28, 43), 0, 0, 180, (90, 90, 90), 2)
        cv2.ellipse(front, (200, 9), (38, 8), 0, 0, 360, (226, 226, 226), -1)   # the neck opening dips below the shoulders
        self.assertGreaterEqual(kit_sheet.neck_half(front), 36)
        self.assertLessEqual(kit_sheet.neck_half(front), 52)
        c = kit_sheet.collar_of(front, back)
        self.assertGreater(c["ring"][1], 42 / 400)

    def test_a_plain_shirt_gives_none(self):
        plain = np.full((380, 400, 3), 120, np.uint8)
        self.assertIsNone(kit_sheet.collar_of(plain, plain))


class FlatShoulderTest(unittest.TestCase):
    def test_the_neck_opening_ends_where_flat_shoulders_reach_their_height(self):
        img = np.full((300, 300, 3), 226, np.uint8)
        img[10:, 20:280] = (40, 40, 200)
        img[10:30, 120:181] = 226                              # the opening: 61 pixels wide
        self.assertAlmostEqual(kit_sheet.neck_half(img), 31, delta=1)


class TopProfileTest(unittest.TestCase):
    def test_the_shoulders_slope_down_from_the_neck(self):
        front = collar_shirts()[0]
        mask = np.linalg.norm(front.astype(float) - 226, axis=2) > 18
        top = kit_sheet.top_profile(mask, [0.2, 0.8, 10 / 380])
        self.assertEqual(len(top), kit_sheet.TOP_COLUMNS)
        self.assertAlmostEqual(top[0], 60 / 380, delta=0.012)             # at the body edge: the shoulder line, not the top of the neck
        self.assertAlmostEqual(top[kit_sheet.TOP_COLUMNS // 2], 10 / 380, delta=0.006)
        self.assertGreater(top[0], top[5])

    def test_an_empty_silhouette_gives_none(self):
        self.assertIsNone(kit_sheet.top_profile(np.zeros((50, 60), bool), [0.2, 0.8, 0.0]))


class ShirtShapeTest(unittest.TestCase):
    def test_body_edges_and_top_in_fractions(self):
        s = kit_sheet.shirt_shape(shirt_mask())
        self.assertAlmostEqual(s["body"][0], 70 / 300, delta=0.01)
        self.assertAlmostEqual(s["body"][1], 229 / 300, delta=0.01)
        self.assertAlmostEqual(s["body"][2], 12 / 280, delta=0.01)

    def test_sleeve_seam_and_cuff(self):
        s = kit_sheet.shirt_shape(shirt_mask())
        self.assertAlmostEqual(s["sleeveS"][0], 70 / 300, delta=0.01)
        self.assertAlmostEqual(s["sleeveS"][1], 51 / 280, delta=0.06)       # centre of the sleeve at the torso edge (rows 12 to 90)
        self.assertLess(s["sleeveC"][0], 0.07)                              # cuff right at the outside
        self.assertGreater(s["sleeveC"][1], s["sleeveS"][1])                # the sleeve hangs downwards

    def test_the_sleeve_axis_is_perpendicular_to_the_cuff_edge(self):
        m = np.zeros((280, 300), np.uint8)
        m[12:260, 70:230] = 1
        cv2.fillPoly(m, [np.array([[70, 12], [70, 110], [40, 130], [5, 80]], np.int32)], 1)    # cuff edge from (5, 80) to (40, 130): direction (35, 50)
        s = kit_sheet.shirt_shape(m.astype(bool))
        axis = np.array([s["sleeveC"][0] * 300 - s["sleeveS"][0] * 300, s["sleeveC"][1] * 280 - s["sleeveS"][1] * 280])
        self.assertAlmostEqual(float(axis @ np.array([35.0, 50.0])), 0.0, delta=0.12 * np.linalg.norm(axis) * 61)      # axis perpendicular to the cuff edge (angle below about 7°)

    def test_sleeve_height_is_taken_from_the_connected_run_not_from_outliers(self):
        m = shirt_mask()
        m[270:275, 60:75] = True                                      # outlier (speck) far below the sleeve at the edge of the torso
        s = kit_sheet.shirt_shape(m)
        self.assertAlmostEqual(s["sleeveW"][0], 0.22, delta=0.05)      # sleeve width at the root perpendicular to the axis: rows 12 to 90 times the cosine of the sleeve angle
        self.assertLess(s["sleeveW"][1], s["sleeveW"][0])              # shorter at the cuff than at the root
        self.assertAlmostEqual(s["sleeveS"][1], 51 / 280, delta=0.06)

    def test_a_stripe_in_the_background_colour_does_not_narrow_the_torso(self):
        m = shirt_mask()
        m[154:210, 145:155] = False                                    # enclosed in the torso: a pattern, not the edge of the shirt
        s = kit_sheet.shirt_shape(m)
        self.assertAlmostEqual(s["body"][0], 70 / 300, delta=0.01)
        self.assertAlmostEqual(s["body"][1], 230 / 300, delta=0.01)

    def test_a_long_sleeve_spread_out_reaches_far_beyond_the_torso(self):
        # the layout the prompt asks for: long sleeves stretched out sideways at a gentle slant; the torso is still read where it is
        m = np.zeros((360, 760), np.uint8)
        m[12:350, 260:500] = 1
        cv2.fillPoly(m, [np.array([[260, 12], [260, 90], [10, 250], [0, 200]], np.int32)], 1)
        cv2.fillPoly(m, [np.array([[500, 12], [500, 90], [750, 250], [759, 200]], np.int32)], 1)
        s = kit_sheet.shirt_shape(m.astype(bool))
        self.assertAlmostEqual(s["body"][0], 260 / 760, delta=0.01)
        self.assertLess(s["sleeveC"][0], 0.03)
        self.assertGreater(s["sleeveC"][1], 0.5)

    def test_a_shirt_without_sleeves_gives_none(self):
        m = np.zeros((280, 300), bool)
        m[12:260, 70:230] = True
        self.assertIsNone(kit_sheet.shirt_shape(m))


def shorts_mask():
    """Shorts 200 × 160: 100 wide at the top (columns 50 to 150), 190 wide at the bottom (columns 5 to 195)."""
    m = np.zeros((160, 200), np.uint8)
    cv2.fillPoly(m, [np.array([[50, 0], [150, 0], [195, 159], [5, 159]], np.int32)], 1)
    return m.astype(bool)


class ShortsShapeTest(unittest.TestCase):
    def test_the_waist_is_narrower_than_the_hem(self):
        rows = kit_sheet.shorts_shape(shorts_mask())
        self.assertEqual(len(rows), kit_sheet.SHORTS_ROWS)
        self.assertGreater(rows[0][0], rows[-1][0] + 0.1)             # waistband: left edge further inside
        self.assertLess(rows[0][1], rows[-1][1] - 0.1)
        self.assertTrue(all(0 <= lo < hi <= 1 for lo, hi in rows))

    def test_an_empty_row_gives_none(self):
        m = shorts_mask()
        m[40:80] = False
        self.assertIsNone(kit_sheet.shorts_shape(m))


class SockShapeTest(unittest.TestCase):
    def test_the_leg_is_read_above_the_foot(self):
        m = np.zeros((300, 140), np.uint8)
        m[0:250, 80:130] = 1                                           # the leg on the right of the rectangle
        m[200:300, 10:130] = 1                                          # the foot reaching out to the left below it
        rows = kit_sheet.sock_shape(m.astype(bool))
        self.assertEqual(len(rows), kit_sheet.SHORTS_ROWS)
        self.assertAlmostEqual(rows[0][0], 80 / 140, delta=0.01)        # the leg, not the half of the rectangle
        self.assertAlmostEqual(rows[0][1], 130 / 140, delta=0.01)
        self.assertTrue(all(lo >= 80 / 140 - 0.01 for lo, _ in rows))  # rows down to SOCK_LEG: the foot (from row 200) stays out


class ToSceneTest(unittest.TestCase):
    def sheet_with_sleeves(self):
        """Sheet with six pieces; the shirts have sleeves (otherwise the shirt shape is not readable)."""
        img = np.full((1024, 1024, 3), 217, np.uint8)
        for x0 in (106, 519):
            cv2.fillPoly(img, [np.array([[x0 + 80, 30], [x0 + 320, 30], [x0 + 320, 120], [x0 + 400, 150], [x0 + 400, 100], [x0 + 320, 60],
                                         [x0 + 320, 380], [x0 + 80, 380], [x0 + 80, 60], [x0, 100], [x0, 150], [x0 + 80, 120]], np.int32)], (40, 40, 160))
        for y, h in [(430, 250), (700, 290)]:
            cv2.rectangle(img, (150, y), (450, y + h), (40, 40, 160), -1)
            cv2.rectangle(img, (570, y), (870, y + h), (40, 40, 160), -1)
        return img

    def test_a_scene_without_looks_gets_the_team_kit(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "scene"
            scene.mkdir()
            (scene / "meta.json").write_text(json.dumps({"teams": {}}))      # scene without video textures: no "looks"
            sheet = Path(tmp) / "own_kit.png"
            cv2.imwrite(str(sheet), self.sheet_with_sleeves())
            try:
                kit_sheet.to_scene(sheet, scene, "own")
            except SystemExit as stop:
                self.fail(f"Sheet not readable: {stop}")
            team = json.loads((scene / "meta.json").read_text())["looks"]["kit"]["teams"]["own"]
            self.assertEqual(set(team["boxes"]), {"shirtFront", "shirtBack", "shortsFront", "shortsBack", "sockL", "sockR"})
            self.assertIn("sleeveW", team["shape"])
            self.assertEqual(set(team["shape"]["top"]), {"front", "back"})
            self.assertEqual(len(team["shape"]["sockL"]), kit_sheet.SHORTS_ROWS)
            self.assertEqual(team["sleeves"], "short")
            self.assertTrue((scene / "kit" / "own.png").exists())
            kit_sheet.to_scene(sheet, scene, "own", "long")
            self.assertEqual(json.loads((scene / "meta.json").read_text())["looks"]["kit"]["teams"]["own"]["sleeves"], "long")



class FigureTest(unittest.TestCase):
    def scene(self, tmp):
        import json
        from pathlib import Path
        scene = Path(tmp) / "scene"
        scene.mkdir()
        (scene / "meta.json").write_text(json.dumps({"teams": {"own": {"name": "Wir", "color": "#d7263d"}}}))
        return scene

    def test_the_preset_is_entered_for_the_team(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            scene = self.scene(tmp)
            kit_sheet.set_figure(scene, "own", "adult-female")
            self.assertEqual(json.loads((scene / "meta.json").read_text())["teams"]["own"]["figure"], "adult-female")

    def test_an_unknown_preset_or_team_stops_with_the_known_ones(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            scene = self.scene(tmp)
            with self.assertRaises(SystemExit) as stop:
                kit_sheet.set_figure(scene, "own", "youth-10-male")
            self.assertIn("youth-14-male", str(stop.exception))
            with self.assertRaises(SystemExit) as stop:
                kit_sheet.set_figure(scene, "guests", "adult-male")
            self.assertIn("own", str(stop.exception))

    def args(self, tmp, scene, figure, team="own"):
        import argparse
        return argparse.Namespace(team=team, scene=str(scene), figure=figure, output=str(tmp) + "/kit")

    def test_figure_without_scene_stops(self):
        import argparse
        with self.assertRaises(SystemExit) as stop:
            kit_sheet.main(argparse.Namespace(team="own", scene=None, figure="adult-male", output="x"))
        self.assertIn("--figure needs --scene", str(stop.exception))

    def test_preset_only_run_enters_the_preset_without_importing_a_kit(self):
        import json
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            scene = self.scene(tmp)
            with mock.patch.object(kit_sheet, "to_scene") as imported:
                self.assertIsNone(kit_sheet.main(self.args(tmp, scene, "adult-female")))
            imported.assert_not_called()
            self.assertEqual(json.loads((scene / "meta.json").read_text())["teams"]["own"]["figure"], "adult-female")

    def test_a_refused_kit_sheet_leaves_the_preset_unchanged(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            scene = self.scene(tmp)
            (Path(tmp) / "kit").mkdir()
            (Path(tmp) / "kit" / "own_kit.png").write_bytes(b"")
            with mock.patch.object(kit_sheet, "to_scene", side_effect=SystemExit("wrong garment count")):
                with self.assertRaises(SystemExit):
                    kit_sheet.main(self.args(tmp, scene, "adult-female"))
            self.assertNotIn("figure", json.loads((scene / "meta.json").read_text())["teams"]["own"])


class SpeckTest(unittest.TestCase):
    def sheet(self):
        img = np.full((1024, 1024, 3), 217, np.uint8)
        for (x, y, w, h) in [(106, 22, 400, 380), (519, 22, 400, 380), (156, 428, 300, 250), (564, 428, 300, 250), (315, 694, 140, 300), (565, 694, 140, 300)]:
            cv2.rectangle(img, (x, y), (x + w, y + h), (40, 40, 160), -1)
        return img

    def boxes(self, img):
        return kit_sheet.boxes_of(img)

    def test_a_small_white_label_on_the_shorts_is_removed(self):
        img = self.sheet()
        cv2.rectangle(img, (400, 600), (420, 608), (255, 255, 255), -1)
        out = kit_sheet.remove_specks(img, self.boxes(img))
        self.assertLess(int(out[604, 410].astype(int).sum()), 3 * 120)      # fabric again instead of white

    def test_a_small_crest_on_the_shirt_is_preserved(self):
        img = self.sheet()
        cv2.rectangle(img, (250, 300), (270, 320), (255, 255, 255), -1)
        out = kit_sheet.remove_specks(img, self.boxes(img))
        self.assertGreater(int(out[310, 260].astype(int).sum()), 3 * 240)   # small prints are not labels

    def test_a_small_dark_label_on_light_shorts_is_removed(self):
        img = self.sheet()
        cv2.rectangle(img, (156, 428), (456, 678), (235, 235, 235), -1)       # white shorts
        cv2.rectangle(img, (400, 600), (420, 608), (10, 10, 10), -1)
        out = kit_sheet.remove_specks(img, self.boxes(img))
        self.assertGreater(int(out[604, 410].astype(int).sum()), 3 * 150)

    def test_a_print_of_several_pieces_on_the_shorts_stays_whole(self):
        img = self.sheet()
        cv2.rectangle(img, (156, 428), (456, 678), (235, 235, 235), -1)       # white shorts
        for k in range(3):                                                    # a maker's logo of three bars
            cv2.rectangle(img, (400 + 10 * k, 600), (406 + 10 * k, 612), (10, 10, 10), -1)
        cv2.circle(img, (200, 610), 12, (60, 170, 220), -1)                   # a crest: gold around a small dark middle
        cv2.circle(img, (200, 610), 5, (60, 20, 10), -1)
        out = kit_sheet.remove_specks(img, self.boxes(img))
        np.testing.assert_array_equal(out[595:620, 395:430], img[595:620, 395:430])
        np.testing.assert_array_equal(out[595:625, 185:215], img[595:625, 185:215])

    def test_a_long_stripe_stays(self):
        img = self.sheet()
        cv2.rectangle(img, (106, 100), (506, 112), (255, 255, 255), -1)       # stripe across the whole shirt
        out = kit_sheet.remove_specks(img, self.boxes(img))
        self.assertGreater(int(out[106, 300].astype(int).sum()), 3 * 240)


if __name__ == "__main__":
    unittest.main()
