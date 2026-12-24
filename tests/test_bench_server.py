"""Local server for the image-AI report (tools/bench_server.py)."""
import http.server
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import bench_server


class BenchServerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "report.html").write_text("report")
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), bench_server.handler(self.folder))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def call(self, path, body=None, headers=None):
        return urllib.request.urlopen(urllib.request.Request(self.base + path, body, headers or {}))

    def code_of(self, *args, **kwargs):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call(*args, **kwargs)
        return e.exception.code

    def test_serves_the_report_and_stores_the_stars(self):
        self.assertEqual(self.call("/report.html").read(), b"report")
        self.assertEqual(self.call("/stars", json.dumps({"a|b": 4}).encode()).status, 204)
        self.assertEqual(json.loads((self.folder / "stars.json").read_text()), {"a|b": 4})

    def test_a_request_under_a_foreign_host_name_gets_nothing(self):
        self.assertEqual(self.code_of("/report.html", headers={"Host": "evil.example"}), 403)
        self.assertEqual(self.code_of("/stars", b"{}", {"Host": "evil.example"}), 403)
        self.assertFalse((self.folder / "stars.json").exists())

    def test_a_foreign_page_cannot_overwrite_the_stars(self):
        self.assertEqual(self.code_of("/stars", b"{}", {"Origin": "http://evil.example", "Content-Type": "text/plain"}), 403)
        self.assertFalse((self.folder / "stars.json").exists())
        self.assertEqual(self.call("/stars", b"{}", {"Origin": self.base}).status, 204)

    def test_stars_that_are_no_json_or_too_big_are_refused(self):
        self.assertEqual(self.code_of("/stars", b"not json"), 400)
        # the server refuses by the declared length without reading the body; sending a real body that large raced with that refusal
        # (the client was still writing when the server closed: broken pipe instead of 413)
        too_big = {"Content-Length": str(bench_server.MAX_STARS_BYTES + 1)}
        self.assertEqual(self.code_of("/stars", b"[]", too_big), 413)
        self.assertFalse((self.folder / "stars.json").exists())


if __name__ == "__main__":
    unittest.main()
