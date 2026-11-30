import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import viewer_shot as vs


class BrowserOptionsTest(unittest.TestCase):
    def test_without_nix_variables_the_environment_is_untouched(self):
        args, env = vs.browser_options({"PATH": "/bin", "HOME": "/h"})
        self.assertEqual(env, {"PATH": "/bin", "HOME": "/h"})
        self.assertIn("--use-angle=gl", args)

    def test_mesa_paths_go_to_the_browser_only(self):
        environ = {"PATH": "/bin", "LD_LIBRARY_PATH": "/host/lib", "PLAYWRIGHT_GL_LIBRARY_PATH": "/nix/mesa/lib:/nix/glvnd/lib",
                   "PLAYWRIGHT_GL_EGL_VENDOR": "/nix/mesa/50_mesa.json", "PLAYWRIGHT_GL_DRIVERS": "/nix/mesa/dri"}
        args, env = vs.browser_options(environ)
        self.assertEqual(env["LD_LIBRARY_PATH"], "/nix/mesa/lib:/nix/glvnd/lib")
        self.assertEqual(env["__EGL_VENDOR_LIBRARY_FILENAMES"], "/nix/mesa/50_mesa.json")
        self.assertEqual(env["LIBGL_DRIVERS_PATH"], "/nix/mesa/dri")
        self.assertEqual(env["LIBGL_ALWAYS_SOFTWARE"], "1")
        self.assertEqual(environ["LD_LIBRARY_PATH"], "/host/lib")             # the shell stays unchanged

    def test_arguments_are_a_copy(self):
        args, _ = vs.browser_options({})
        args.append("--x")
        self.assertNotIn("--x", vs.GL_ARGS)


class UrlTest(unittest.TestCase):
    def test_minimal(self):
        self.assertEqual(vs.viewer_url(8000, "scene", None, None, None, True, True), "http://127.0.0.1:8000/?match=scene")

    def test_all_options(self):
        url = vs.viewer_url(8000, "scene", 3.2, "own-6", "follow", False, False)
        self.assertEqual(url, "http://127.0.0.1:8000/?match=scene&t=3.2&player=own-6&mode=follow&ui=0&ref=0")

    def test_other_page_with_extra_parameters(self):
        url = vs.viewer_url(8000, "scene", None, None, None, True, True, "/squad", "?turn=0&side=back")
        self.assertEqual(url, "http://127.0.0.1:8000/squad?match=scene&turn=0&side=back")


class FrameLineTest(unittest.TestCase):
    def test_milliseconds_and_frames_per_second(self):
        self.assertEqual(vs.frame_line(20.0), "frame time: 20.0 ms (50 fps)")

    def test_no_measurement(self):
        self.assertEqual(vs.frame_line(None), "frame time: not measured")
        self.assertEqual(vs.frame_line(float("nan")), "frame time: not measured")
        self.assertEqual(vs.frame_line(float("inf")), "frame time: not measured")


class ServeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.web, self.build = root / "web", root / "build"
        for folder in ("data/scene", "models", "_nuxt"):
            (self.web / folder).mkdir(parents=True, exist_ok=True)
        (self.build / "_nuxt").mkdir(parents=True)
        (self.build / "index.html").write_text("built index")
        (self.build / "_nuxt" / "app.js").write_text("built js")
        (self.web / "index.html").write_text("web index")                    # must not shadow the build
        (self.web / "data" / "scene" / "track.json").write_text("scene data")
        (self.web / "models" / "body.glb").write_text("model")
        (self.build / "data").mkdir()
        (self.build / "data" / "shadowed.json").write_text("from build")     # /data/ is never taken from the build

    def get(self, server, path):
        url = f"http://127.0.0.1:{server.server_address[1]}{path}"
        with urllib.request.urlopen(url) as response:
            return response.read().decode()

    def test_data_and_models_come_from_web_and_everything_else_from_the_build(self):
        server = vs.serve(self.web, self.build)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertEqual(self.get(server, "/data/scene/track.json?x=1"), "scene data")
        self.assertEqual(self.get(server, "/models/body.glb"), "model")
        self.assertEqual(self.get(server, "/"), "built index")
        self.assertEqual(self.get(server, "/?match=scene&t=1"), "built index")
        self.assertEqual(self.get(server, "/_nuxt/app.js"), "built js")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get(server, "/data/shadowed.json")
        self.assertEqual(caught.exception.code, 404)

    def test_missing_build_exits_with_the_hint(self):
        (self.build / "index.html").unlink()
        with self.assertRaises(SystemExit) as caught:
            vs.serve(self.web, self.build)
        self.assertEqual(caught.exception.code, "build the viewer first: nix develop --command pnpm -C web generate")


class ReadyTest(unittest.TestCase):
    def test_state_problem(self):
        self.assertIsNone(vs.state_problem("ready"))
        self.assertIn("error", vs.state_problem("error"))
        self.assertIn("not reported", vs.state_problem(None))

    def test_ready_expression_reads_the_language_independent_signal(self):
        self.assertIn("dataset.viewerState", vs.READY)
        self.assertIn("'loading'", vs.READY)
        self.assertNotIn("status", vs.READY)


if __name__ == "__main__":
    unittest.main()
