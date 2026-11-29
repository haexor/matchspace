"""Constants that several tools share: lens names and size (tools/veo_camera.py), frame rates (tools/video_io.py), model cache of the appearance."""
import os
import subprocess
import sys
import unittest
from unittest import mock

from tests import helpers  # noqa: F401  (makes tools/ importable)
import appearance
import detector_fusion
import scene_positions
import veo_camera
import video_io


class LensConstantsTest(unittest.TestCase):
    def test_lens_names_and_size_have_one_owner(self):
        self.assertEqual(veo_camera.LENSES, ("left", "right"))
        self.assertEqual(veo_camera.LENS_SIZE, (2048, 1024))
        self.assertIs(detector_fusion.LENSES, veo_camera.LENSES)

    def test_a_default_size_is_a_width_and_a_height(self):
        width, height = veo_camera.LENS_SIZE
        self.assertEqual(width, 2 * height)


class FrameRateTest(unittest.TestCase):
    def test_video_rate_is_ntsc_and_the_scene_rate_is_the_output_rate(self):
        self.assertAlmostEqual(video_io.VIDEO_FPS, 29.97003, places=5)
        self.assertEqual(video_io.SCENE_FPS, scene_positions.OUT_FPS)


class ModelCacheTest(unittest.TestCase):
    def test_importing_the_appearance_leaves_the_environment_alone(self):
        env = {k: v for k, v in os.environ.items() if k != "HF_HOME"}
        out = subprocess.run([sys.executable, "-c", "import appearance, os; print('HF_HOME' in os.environ)"], env=env,
                             cwd=os.path.dirname(helpers.__file__) + "/../tools", capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "False")

    def test_the_model_folder_sets_the_cache_to_the_project_when_it_is_asked_for(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("HF_HOME", None)
            folder = appearance._model_dir()
            self.assertEqual(os.environ["HF_HOME"], str(appearance.REPO / "models" / "hf"))
            self.assertEqual(folder.parts[-3:-1], ("hf", "hub"))

    def test_a_cache_chosen_by_the_user_is_kept(self):
        with mock.patch.dict(os.environ, {"HF_HOME": "/somewhere"}):
            self.assertEqual(str(appearance._model_dir()).split("/hub/")[0], "/somewhere")


if __name__ == "__main__":
    unittest.main()
