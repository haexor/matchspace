import re
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import provenance as pv

TS = Path(__file__).resolve().parent.parent / "web" / "app" / "lib" / "scene" / "provenance.ts"


def ts_list(name):
    text = TS.read_text()
    body = re.search(rf"export const {name} = \[(.*?)\] as const", text, re.S).group(1)
    return tuple(re.findall(r"'([^']+)'", body))


class AttributesTest(unittest.TestCase):
    def test_lists_are_fixed(self):
        self.assertEqual(pv.ATTRIBUTES, ("height", "proportions", "girth", "hairStyle", "hairColour", "skin", "shirt", "shorts", "socks",
                                         "sleeves", "baseLayer", "gloves", "boots", "number", "numberPrint", "lettering", "faceSkin",
                                         "faceShape", "hairline", "faceDetail"))
        self.assertEqual(pv.SCENE_ATTRIBUTES, ("light", "pitch"))
        self.assertEqual(pv.ORIGINS, ("measured", "image-ai", "default"))

    def test_viewer_lists_equal_the_tool_lists(self):
        self.assertEqual(ts_list("ATTRIBUTES"), pv.ATTRIBUTES)
        self.assertEqual(ts_list("SCENE_ATTRIBUTES"), pv.SCENE_ATTRIBUTES)
        self.assertEqual(ts_list("ORIGINS"), pv.ORIGINS)


class RecordTest(unittest.TestCase):
    def test_record_writes_the_block(self):
        meta = {}
        pv.record(meta, "own-6", "skin", "measured", "video-calibration")
        pv.record_scene(meta, "light", "default", "overcast")
        self.assertEqual(meta["looks"]["origin"], {"version": 1, "players": {"own-6": {"skin": {"origin": "measured", "source": "video-calibration"}}},
                                                   "scene": {"light": {"origin": "default", "source": "overcast"}}})

    def test_unknown_attribute_or_origin_is_refused(self):
        with self.assertRaises(ValueError):
            pv.record({}, "own-6", "eyeColour", "measured", "x")
        with self.assertRaises(ValueError):
            pv.record({}, "own-6", "skin", "guessed", "x")
        with self.assertRaises(ValueError):
            pv.record({}, "own-6", "skin", "measured", "")
        with self.assertRaises(ValueError):
            pv.record_scene({}, "skin", "measured", "x")

    def test_missing_entry_is_default_unrecorded(self):
        self.assertEqual(pv.origin_of({}, "own-6", "skin"), {"origin": "default", "source": "unrecorded"})

    def test_shares_add_up(self):
        meta = {"entities": [{"id": "a", "kind": "player"}, {"id": "b", "kind": "player"}, {"id": "ball", "kind": "ball"}]}
        pv.record(meta, "a", "skin", "measured", "video")
        pv.record(meta, "b", "faceDetail", "image-ai", "ai-front")
        s = pv.shares(meta)
        total = 2 * len(pv.ATTRIBUTES) + len(pv.SCENE_ATTRIBUTES)
        self.assertAlmostEqual(sum(s.values()), 1.0)
        self.assertAlmostEqual(s["measured"], 1 / total)
        self.assertAlmostEqual(s["image-ai"], 1 / total)


if __name__ == "__main__":
    unittest.main()
