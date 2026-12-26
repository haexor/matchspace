import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from tests import helpers  # noqa: F401  (makes tools/ importable)
from figures import export_figure as ef

FRAMES = 5
DTYPES = (("points", "<f4", 3), ("colour", "u1", 4), ("covariance", "<f2", 6), ("bones", "u1", 4), ("weights", "u1", 4))


def ball(sigma: float) -> list[float]:
    return [sigma ** 2, 0, 0, sigma ** 2, 0, sigma ** 2]


def splats(count: int = 400) -> ef.Splats:
    """A slab of small balls: the left half moves with bone 1, the right half with bone 2."""
    random = np.random.default_rng(0)
    points = random.uniform((-0.2, 0, 0), (0.2, 0.1, 0.02), (count, 3))
    weights = np.zeros((count, 55))
    weights[np.arange(count), np.where(points[:, 0] < 0, 1, 2)] = 1
    return ef.Splats(points, np.tile([0.8, 0.2, 0.1], (count, 1)), np.full(count, 0.9), np.tile(ball(0.006), (count, 1)), weights)


def skeleton() -> dict:
    """Bone 1 hangs on bone 0 and bone 2 on bone 1, all others on bone 0."""
    joints = np.zeros((55, 3))
    joints[1], joints[2] = (0, 1, 0), (0, 2, 0)
    parents = np.zeros(55, int)
    parents[0], parents[2] = -1, 1
    return {"joints": joints, "parents": parents, "hands": np.zeros((30, 3))}


def movement() -> dict:
    return {"root": np.zeros((FRAMES, 3)), "body": np.zeros((FRAMES, 21, 3)), "hip": np.tile([10.0, 5, 0.9], (FRAMES, 1)), "hip0": np.array([0, -0.4, 0]), "scale": np.array(1.1)}


def unpack(blob: bytes, level: dict) -> dict[str, np.ndarray]:
    out, at = {}, level["offset"]
    for name, dtype, width in DTYPES:
        out[name] = np.frombuffer(blob, dtype, level["n"] * width, at).reshape(-1, width)
        at += out[name].nbytes
    return out


class MergeTest(unittest.TestCase):
    def test_merged_splats_keep_colour_place_and_size(self):
        before = splats()
        after = ef.merge(before, 0.03)
        self.assertLess(len(after.points), 100)
        np.testing.assert_allclose(after.colour, np.tile([0.8, 0.2, 0.1], (len(after.colour), 1)))
        np.testing.assert_allclose(after.points.mean(axis=0), before.points.mean(axis=0), atol=0.01)
        self.assertTrue((after.covariance[:, 0] >= before.covariance[0, 0]).all())
        self.assertTrue(((after.opacity > 0) & (after.opacity < 1)).all())

    def test_two_parts_of_the_body_never_become_one_splat(self):
        self.assertTrue((ef.merge(splats(), 1.0).weights.max(axis=1) == 1).all())

    def test_two_splats_at_one_place_become_their_mean(self):
        two = ef.Splats(np.zeros((2, 3)) + 0.001, np.array([[1.0, 0, 0], [0, 1, 0]]), np.array([0.5, 0.5]), np.tile(ball(0.01), (2, 1)), np.eye(55)[[3, 3]])
        one = ef.merge(two, 0.01)
        np.testing.assert_allclose(one.colour, [[0.5, 0.5, 0]])
        np.testing.assert_allclose(one.opacity, [0.75])
        np.testing.assert_allclose(one.covariance, [ball(0.01)])


class BonesTest(unittest.TestCase):
    def at(self, motion: dict, bone: int, point) -> np.ndarray:
        return ef.bone_places(skeleton(), motion)[0, bone] @ [*point, 1]

    def test_the_hip_stands_where_the_movement_says(self):
        np.testing.assert_allclose(self.at(movement(), 0, (0, -0.4, 0)), (10, 0.9, -5))       # y up, z towards the near side line

    def test_a_joint_turns_everything_that_hangs_on_it(self):
        motion = movement()
        motion["body"][:, 0] = 0, 0, np.pi / 2                       # bone 1 turns about its joint at (0, 1, 0)
        start = np.array(self.at(motion, 0, (0, 0, 0)))
        turned = np.array(self.at(motion, 2, (0, 2, 0))) - start     # the joint of bone 2 lies now beside that of bone 1
        np.testing.assert_allclose(turned, 1.1 * ef.TO_VIEWER @ (-1, 1, 0), atol=1e-9)

    def test_every_bone_stays_rigid(self):
        motion = movement()
        random = np.random.default_rng(1)
        motion["root"], motion["body"] = random.normal(size=(FRAMES, 3)), random.normal(size=(FRAMES, 21, 3))
        turn = ef.bone_places(skeleton(), motion)[..., :3].reshape(-1, 3, 3) / 1.1
        np.testing.assert_allclose(turn @ turn.transpose(0, 2, 1), np.tile(np.eye(3), (len(turn), 1, 1)), atol=1e-9)
        self.assertTrue(np.allclose(Rotation.from_matrix(turn[0]).as_matrix(), turn[0]))


class FilesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.splats = splats()
        self.splats.opacity[:10] = 0.001
        values = {name: getattr(self.splats, name) for name in self.splats.__dataclass_fields__}
        np.savez(self.folder / "figure.npz", standing=self.splats.points, **values, **skeleton())
        np.savez(self.folder / "motion.npz", **movement())
        self.measured = {"skin": 1.0, "white": 1.0, "players": {}}

    def export(self, shift=((1.0, 0.0),), fps: float = 25) -> str:
        return ef.export(self.folder, self.folder, "a", fps, np.array(shift), self.measured)

    def test_the_files_hold_what_the_browser_reads(self):
        self.export()
        description, blob = json.loads((self.folder / "a.json").read_text()), (self.folder / "a.bin").read_bytes()
        self.assertEqual((len(description["levels"]), description["levels"][0]["n"], description["frames"], description["hip"][0]), (4, 390, FRAMES, [11, -5]))
        first = unpack(blob, description["levels"][0])
        np.testing.assert_allclose(first["points"], self.splats.points[10:], atol=1e-6)
        self.assertEqual((first["colour"][0].tolist(), first["weights"][0].tolist()), ([204, 51, 26, 230], [255, 0, 0, 0]))
        np.testing.assert_allclose(first["covariance"][0], np.array(ball(0.006)) * 1e4, rtol=1e-3)
        last = unpack(blob, description["levels"][-1])
        self.assertEqual(len(blob), description["levels"][-1]["offset"] + sum(array.nbytes for array in last.values()))
        self.assertEqual((self.folder / "a.bones").stat().st_size, FRAMES * 55 * 12 * 4)

    def test_a_player_is_written_again_only_when_something_changed(self):
        self.assertIn("splats", self.export())
        self.assertEqual(self.export(), "unchanged")
        self.measured["players"]["b"] = {"shirt": None, "hair": 20}
        self.assertEqual(self.export(), "unchanged")
        self.assertIn("splats", self.export(((2.0, 0.0),)))
        self.measured["skin"] = 0.9
        self.assertIn("splats", self.export(((2.0, 0.0),)))

    def test_another_frame_rate_or_a_missing_file_writes_again(self):
        self.export()
        self.assertIn("splats", self.export(fps=30))
        self.assertEqual(json.loads((self.folder / "a.json").read_text())["fps"], 30)
        for name in ("a.bin", "a.bones"):
            (self.folder / name).unlink()
            self.assertIn("splats", self.export(fps=30))
            self.assertTrue((self.folder / name).exists())


if __name__ == "__main__":
    unittest.main()
