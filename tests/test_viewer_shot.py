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


def _figure(id_, share, violations=0, worst=None, by_garment=None, preset="youth-14-male", frames=50, no_pose=0, unloaded=0, incomplete=None):
    return {"id": id_, "preset": preset, "frames": frames, "violations": violations, "share": share, "worst": worst,
            "byGarment": by_garment or {}, "mostVertices": 0, "unmeasured": 0, "garments": [], "covered": {},
            "fitFrame": 0 if frames else None, "noPose": no_pose, "unloaded": unloaded, "incomplete": incomplete}


def _result(*figures, failed_chunks=()):
    return {"step": 5, "frames": 50, "tolerance": 0.002, "target": 0.01, "seconds": 19.4, "verdict": "fail", "pass": False,
            "failedChunks": list(failed_chunks), "figures": list(figures)}


class ConsoleProblemTest(unittest.TestCase):
    def test_errors_fail_the_shot_but_not_the_missing_favicon(self):
        self.assertTrue(vs.console_problem("error", {"url": "http://127.0.0.1:1/_nuxt/a.js"}))
        self.assertTrue(vs.console_problem("error", None))
        self.assertFalse(vs.console_problem("error", {"url": "http://127.0.0.1:1/favicon.ico"}))
        self.assertFalse(vs.console_problem("warning", {"url": "http://127.0.0.1:1/_nuxt/a.js"}))


class PenetrationTest(unittest.TestCase):
    def test_query_turns_the_check_on_and_keeps_further_parameters(self):
        self.assertEqual(vs.penetration_query(), "check=1&fx=0")
        self.assertEqual(vs.penetration_query("?t=2&far=1"), "check=1&fx=0&t=2&far=1")

    def test_verdict_needs_every_figure_below_the_target(self):
        self.assertEqual(vs.penetration_verdict(_result(_figure("a", 0.0), _figure("b", 0.009))), "pass")
        self.assertEqual(vs.penetration_verdict(_result(_figure("a", 0.0), _figure("b", 0.01))), "fail")

    def test_verdict_is_incomplete_without_a_full_check(self):
        lost = _figure("b", 0.0, frames=40, unloaded=10, incomplete="poseChunks")
        self.assertEqual(vs.penetration_verdict(_result(_figure("a", 0.0), lost, failed_chunks=[3])), "incomplete")
        self.assertEqual(vs.penetration_verdict(_result(_figure("a", 0.02), lost, failed_chunks=[3])), "incomplete")  # not trustworthy either way
        self.assertEqual(vs.penetration_verdict(_result(_figure("a", 0.0), _figure("b", 0.0, frames=0, no_pose=50))), "incomplete")
        self.assertEqual(vs.penetration_verdict(_result()), "incomplete")
        self.assertEqual(vs.penetration_verdict(_result(_figure("a", 0.0), failed_chunks=[2])), "incomplete")

    def test_exit_status_tells_a_missed_target_from_an_incomplete_check(self):
        self.assertEqual(vs.penetration_exit(_result(_figure("a", 0.0))), 0)
        self.assertEqual(vs.penetration_exit(_result(_figure("a", 0.5))), 1)
        self.assertEqual(vs.penetration_exit(_result(_figure("a", 0.0, frames=0, unloaded=50, incomplete="poseChunks"), failed_chunks=[0])), 3)
        self.assertIn("pose chunk 0 not loaded", vs.penetration_lines(_result(_figure("a", 0.0, frames=0, unloaded=50, incomplete="poseChunks"),
                                                                          failed_chunks=[0]))[-1])


class CombinedCheckTest(unittest.TestCase):
    def test_preserves_a_cloth_failure_when_penetration_passes(self):
        passing_penetration = _result(_figure("a", 0.0))
        failing_cloth = {"runs": {"on": {"failedChunks": [], "players": [{"id": "a", "frames": 1, "incomplete": False}],
                                               "checks": {"a": {"frames": 1, "incomplete": False, "shortsInShirt": {"frames": 0}}},
                                               "limits": {"beyondMaxDistance": 1}}}}
        self.assertEqual(vs.combined_check_exit(passing_penetration, failing_cloth), 1)

    def test_incomplete_takes_precedence_over_a_failure_from_either_check(self):
        passing_penetration = _result(_figure("a", 0.0))
        incomplete_cloth = {"runs": {"on": {"failedChunks": [2], "players": [{"id": "a", "frames": 0, "incomplete": True}],
                                                 "checks": {}, "limits": {}}}}
        self.assertEqual(vs.combined_check_exit(passing_penetration, incomplete_cloth), 3)

    def test_report_lists_the_worst_figure_first_and_ends_with_the_verdict(self):
        worst = {"depth": 0.0137, "frame": 150, "garment": "Garment_baseLayer", "vertex": 8176, "bone": "lowerarm_l"}
        lines = vs.penetration_lines(_result(
            _figure("own-6", 0.0, worst={"depth": 0.0011, "frame": 205, "garment": "Garment_boots", "vertex": 4914, "bone": "foot_r"}),
            _figure("own-15", 0.06, 3, worst, {"Garment_baseLayer": 3, "Garment_boots": 1}),
            _figure("referee-1001", 0.0, preset=None)))
        self.assertIn("50 frames at a step of 5", lines[0])
        self.assertIn("more than 2 mm", lines[0])
        self.assertIn("below 1%", lines[0])
        self.assertTrue(lines[1].startswith("  FAIL own-15"))
        self.assertIn("3/50  frames   6.0%", lines[1])
        self.assertIn("deepest 13.7 mm at frame 150 (baseLayer, vertex 8176, lowerarm_l)", lines[1])
        self.assertIn("frames by garment: baseLayer 3, boots 1", lines[1])
        self.assertTrue(lines[2].startswith("  ok   own-6"))
        self.assertIn("?", lines[3])                      # no preset reported
        self.assertNotIn("deepest", lines[3])             # never outside a garment
        self.assertEqual(lines[-1], "verdict: FAIL (1 of 3 figures at or above 1%)")

    def test_report_passes_without_violations(self):
        self.assertEqual(vs.penetration_lines(_result(_figure("a", 0.0)))[-1], "verdict: PASS (0 of 1 figures at or above 1%)")

    def test_report_names_incomplete_figures_first_and_why(self):
        lines = vs.penetration_lines(_result(
            _figure("own-15", 0.06, 3),
            _figure("own-6", 0.0, frames=40, unloaded=10, incomplete="poseChunks"),
            _figure("own-7", 0.0, frames=0, no_pose=50, incomplete="noFrames"),
            failed_chunks=[3, 4]))
        self.assertTrue(lines[1].startswith("  INC  own-6"))
        self.assertIn("INCOMPLETE: pose chunks of 10 of 50 frames not loaded", lines[1])
        self.assertTrue(lines[2].startswith("  INC  own-7"))
        self.assertIn("INCOMPLETE: no frame checked (no pose in the data in 50 of 50 frames)", lines[2])
        self.assertTrue(lines[3].startswith("  FAIL own-15"))
        self.assertIn("fit at frame 0", lines[3])
        self.assertEqual(lines[-1], "verdict: INCOMPLETE (2 of 3 figures not fully checked; pose chunks 3, 4 not loaded; says nothing about the target)")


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




class SelfCollisionLinesTest(unittest.TestCase):
    def test_figures_with_body_parts_in_each_other_are_listed_with_their_pairs(self):
        clean = {"id": "a", "selfCollision": {"tolerance": 0.01, "frames": 50, "overlapping": 0, "pairs": []}}
        legs = {"id": "bb", "selfCollision": {"tolerance": 0.01, "frames": 50, "overlapping": 7,
                                               "pairs": [{"pair": "thigh.l/thigh.r", "frames": 7, "deepest": 0.052}]}}
        lines = vs.self_collision_lines({"figures": [clean, legs, {"id": "c", "selfCollision": None}]})
        self.assertIn("more than 1 cm deep", lines[0])
        self.assertEqual(len(lines), 3)
        self.assertIn("bb", lines[1])
        self.assertIn("thigh.l/thigh.r 7 (5.2 cm)", lines[1])
        self.assertIn("7 of 100 figure frames (7.0%)", lines[2])
        self.assertIn("1 figures without a body model", lines[2])

    def test_no_body_model_no_lines(self):
        self.assertEqual(vs.self_collision_lines({"figures": [{"id": "a"}]}), [])


if __name__ == "__main__":
    unittest.main()
