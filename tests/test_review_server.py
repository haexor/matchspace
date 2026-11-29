import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import reference as ref
import review_server as rv

BOX = [10, 10, 20, 40]


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        (d / "scene.mp4").write_bytes(bytes(range(256)) * 4)
        det = d / "scene.det.json"
        det.write_text(json.dumps({"fps": 10, "lensSize": [64, 64], "frames": []}))
        identity = {"fps": 10, "stamp": "x", "players": {
            "a": {"team": "own", "keeper": False, "number": None, "detections": [[f, 0, 0] for f in range(100)]},
            "b": {"team": "own", "keeper": False, "number": None, "detections": [[f, 0, 1] for f in range(100)]}}}
        Path(f"{det}.identity.json").write_text(json.dumps(identity))
        part = lambda player, letter, f, box: ref.Participant(player, letter, [f, 0, box, *BOX], {f: BOX})  # noqa: E731
        spot = ref.Spot("s1", ["occlusion"], 50, 35, 65, 0, [0, 0, 64, 64],
                        [part("a", "A", 49, 0), part("b", "B", 49, 1)], [part("a", "A", 50, 0), part("b", "B", 50, 1)],
                        {"A": "A", "B": "B"}, 2.0)
        self.ref_path = Path(f"{det}.reference.json")
        self.ref_path.write_text(json.dumps(ref.to_json("scene", "x", [spot], [], 1)))
        web = d / "build"   # a fake build of the web app
        (web / "review").mkdir(parents=True)
        (web / "_nuxt" / "sub").mkdir(parents=True)
        (web / "review" / "index.html").write_text("index.html")
        (web / "index.html").write_text("main page")
        (web / "_nuxt" / "app.js").write_text("app.js")
        (web / "_nuxt" / "app.css").write_text("app.css")
        (web / "_nuxt" / "sub" / "x.js").write_text("x.js")
        (d / "x").write_text("outside the build")
        self.server = rv.make_server(rv.Review(d / "scene.mp4", det, web), 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def get(self, path, headers=None):
        return urllib.request.urlopen(urllib.request.Request(self.base + path, headers=headers or {}))

    def post(self, body):
        req = urllib.request.Request(self.base + "/answer", json.dumps(body).encode(), {"Content-Type": "application/json"})
        return urllib.request.urlopen(req)

    def test_binds_only_to_localhost(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_video_range(self):
        r = self.get("/video", {"Range": "bytes=0-99"})
        self.assertEqual((r.status, len(r.read()), r.headers["Content-Range"]), (206, 100, "bytes 0-99/1024"))

    def test_page_and_spots(self):
        for path in ("/review", "/review/", "/review?spot=2"):
            self.assertEqual(self.get(path).read(), b"index.html", path)
        data = json.loads(self.get("/spots").read())
        self.assertEqual((len(data["spots"]), data["open"], data["fps"]), (1, 1, 10))

    def test_answer_is_saved_and_reloadable(self):
        r = json.loads(self.post({"spot": "s1", "choice": "swapped", "numbers": {"A": 7}}).read())
        self.assertEqual((r["ok"], r["open"]), (True, 0))
        spots, answers, _ = ref.from_json(json.loads(self.ref_path.read_text()))
        self.assertEqual((answers[0].choice, answers[0].numbers), ("swapped", {"A": 7}))
        self.assertIn("A", answers[0].anchors)

    def test_contradiction_comes_back_as_warning(self):
        r = json.loads(self.post({"spot": "s1", "choice": "mapped", "mapping": {"A": "A", "B": "A"}}).read())
        self.assertTrue(r["ok"])
        self.assertTrue(any("two places" in w for w in r["warnings"]))

    def test_bad_answer_is_refused(self):
        for body in ({"spot": "s1", "choice": "maybe"}, {"spot": "nope", "choice": "proposed"},
                     {"spot": "s1", "choice": "mapped", "mapping": {"A": "Z"}},
                     {"spot": "s1", "choice": "proposed", "numbers": {"A": 100}},
                     {"spot": "s1", "choice": "proposed", "repeat": "false"}):
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.post(body)
            self.assertEqual(e.exception.code, 400)
        self.assertEqual(ref.from_json(json.loads(self.ref_path.read_text()))[1], [])

    def test_root_redirects_to_the_review_page(self):
        class Stay(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.build_opener(Stay).open(self.base + "/")
        self.assertEqual((e.exception.code, e.exception.headers["Location"]), (302, "/review"))
        self.assertEqual(self.get("/").read(), b"index.html")   # followed to the page

    def test_assets_come_with_their_type(self):
        for name, kind in (("app.js", "text/javascript; charset=utf-8"), ("app.css", "text/css; charset=utf-8")):
            r = self.get(f"/_nuxt/{name}")
            self.assertEqual((r.read(), r.headers["Content-Type"]), (name.encode(), kind))

    def test_other_paths_are_not_served(self):
        for path in ("/../scene.det.json", "/scene.mp4", "/web/index.html", "/index.html", "/review/index.html", "/review.js",
                     "/_nuxt/../x", "/_nuxt/sub/x.js", "/_nuxt/%2e%2e/x", "/_nuxt/sub", "/_nuxt/..", "/_nuxt/", "/_nuxt/missing.js"):
            with self.subTest(path=path), self.assertRaises(urllib.error.HTTPError) as e:
                self.get(path)
            self.assertEqual(e.exception.code, 404)

    def test_a_request_under_a_foreign_host_name_gets_nothing(self):
        for path in ("/spots", "/video", "/"):
            with self.subTest(path=path), self.assertRaises(urllib.error.HTTPError) as e:
                self.get(path, {"Host": "evil.example"})
            self.assertEqual(e.exception.code, 403)
        req = urllib.request.Request(self.base + "/answer", json.dumps({"spot": "s1", "choice": "unclear"}).encode(),
                                     {"Content-Type": "application/json", "Host": "evil.example"})
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 403)
        self.assertEqual(ref.from_json(json.loads(self.ref_path.read_text()))[1], [])

    def test_the_page_opened_as_localhost_can_answer(self):
        port = self.server.server_port
        req = urllib.request.Request(self.base + "/answer", json.dumps({"spot": "s1", "choice": "unclear"}).encode(),
                                     {"Content-Type": "application/json", "Host": f"localhost:{port}", "Origin": f"http://localhost:{port}"})
        self.assertTrue(json.loads(urllib.request.urlopen(req).read())["ok"])

    def test_a_foreign_origin_cannot_answer(self):
        req = urllib.request.Request(self.base + "/answer", json.dumps({"spot": "s1", "choice": "unclear"}).encode(),
                                     {"Content-Type": "application/json", "Origin": "http://evil.example"})
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 403)

    def test_a_scene_without_spots_file_stops_with_a_message(self):
        self.ref_path.unlink()
        with self.assertRaises(SystemExit) as e:
            rv.Review(Path(self.tmp.name) / "scene.mp4", Path(self.tmp.name) / "scene.det.json")
        self.assertIn("review_spots.py", str(e.exception))

    def test_a_missing_build_stops_with_a_message(self):
        with self.assertRaises(SystemExit) as e:
            rv.Review(Path(self.tmp.name) / "scene.mp4", Path(self.tmp.name) / "scene.det.json", Path(self.tmp.name) / "nobuild")
        self.assertIn("pnpm -C web generate", str(e.exception))


if __name__ == "__main__":
    unittest.main()
