"""motion_update carries the feet pass's counters (meta.motion.gait) from the new run into the scene (023 T019)."""
import json
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import motion_update as mu
from tests.test_motion_update import write_scene

GAIT = {"footfalls": 120, "anchored": 0.4, "read": 0.1, "bounceYield": 3, "movingFrames": 900, "pathLargest": 0.0, "pathMean": 0.0}


def builder(gait=None):
    def build(out):
        write_scene(Path(out), tag="new")
        if gait is not None:
            meta = json.loads((Path(out) / "meta.json").read_text())
            meta["motion"] = {"gait": gait}
            (Path(out) / "meta.json").write_text(json.dumps(meta))
    return build


class GaitCarriedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scene = Path(self.tmp.name) / "scene"
        write_scene(self.scene)

    def tearDown(self):
        self.tmp.cleanup()

    def meta(self):
        return json.loads((self.scene / "meta.json").read_text())

    def test_the_new_runs_gait_counters_reach_the_scene(self):
        mu.update(self.scene, builder(GAIT), version="abc")
        self.assertEqual(self.meta()["motion"], {"version": "abc", "previous": "motion.previous/", "gait": GAIT})

    def test_a_run_without_counters_leaves_none_behind(self):
        mu.update(self.scene, builder(GAIT), version="abc")
        mu.update(self.scene, builder(None), version="def")
        self.assertNotIn("gait", self.meta()["motion"])


if __name__ == "__main__":
    unittest.main()
