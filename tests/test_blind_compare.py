import json
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import blind_compare as bc


def write_png(path: Path, shade: int, size=(24, 16), text: bytes = b"") -> None:
    """A PNG; `text` (e.g. the build's name) is added as a tEXt chunk, which a re-encode must drop."""
    cv2.imwrite(str(path), np.full((size[1], size[0], 3), shade, np.uint8))
    if text:
        data = path.read_bytes()
        body = b"Comment\0" + text
        chunk = struct.pack(">I", len(body)) + b"tEXt" + body + struct.pack(">I", zlib.crc32(b"tEXt" + body))
        end = data.rindex(b"IEND") - 4
        path.write_bytes(data[:end] + chunk + data[end:])


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def manifest(self, count=20, controls=2, size=(24, 16)) -> Path:
        pairs = []
        for i in range(count):
            old, new = self.tmp / f"old-build-{i}.png", self.tmp / f"new-build-{i}.png"
            write_png(old, 100 + i, size, b"old-build")
            write_png(new, 110 + i, size, b"new-build")
            pairs.append({"change": ("lighting", "shadow", "edges")[i % 3], "kind": "image", "old": str(old), "new": str(new)})
        for i in range(controls):
            a, b = self.tmp / f"ctl-{i}-1.png", self.tmp / f"ctl-{i}-2.png"
            write_png(a, 90 + i, size, b"old-build")
            write_png(b, 90 + i, size, b"old-build")
            pairs.append({"change": "lighting", "kind": "image", "old": str(a), "new": str(b), "control": True})
        path = self.tmp / "manifest.json"
        path.write_text(json.dumps({"pairs": pairs}))
        return path

    def build(self, seed=1, **kw) -> Path:
        out = self.tmp / f"out-{seed}"
        bc.build(self.manifest(**kw), out, seed)
        return out


class BuildTest(Fixture):
    def test_names_and_page_do_not_show_build_change_or_control(self):
        out = self.build()
        names = sorted(p.name for p in (out / "blind").iterdir())
        self.assertTrue(all(re.fullmatch(r"p\d\d-[ab]\.png|index\.html", n) for n in names), names)
        page = (out / "blind" / "index.html").read_text().lower()
        for word in ("lighting", "shadow", "edges", "control", "old-build", "new-build", "r187", "0.170"):
            self.assertNotIn(word, page)
        self.assertIsNone(re.search(r"\bold\b", page))
        self.assertTrue((out / "key.json").exists())
        self.assertFalse((out / "blind" / "key.json").exists())

    def test_images_are_re_encoded_without_metadata(self):
        out = self.build()
        for p in (out / "blind").glob("*.png"):
            data = p.read_bytes()
            self.assertNotIn(b"old-build", data)
            self.assertNotIn(b"new-build", data)
            self.assertNotIn(b"tEXt", data)

    def test_new_is_on_side_a_about_half_the_time(self):
        for seed in (1, 2, 3):
            key = json.loads((self.build(seed=seed, count=21) / "key.json").read_text())
            real = [p for p in key["pairs"] if not p["control"]]
            on_a = sum(1 for p in real if p["a"] == "new")
            self.assertLessEqual(abs(on_a - len(real) / 2), 0.5)

    def test_same_seed_repeats_pair_layout_but_each_build_has_a_new_round(self):
        a = json.loads((self.build(seed=7) / "key.json").read_text())
        b = json.loads((self.build(seed=7) / "key.json").read_text())
        self.assertEqual(a["pairs"], b["pairs"])
        self.assertNotEqual(a["round_id"], b["round_id"])

    def test_controls_are_pairs_like_any_other(self):
        out = self.build()
        key = json.loads((out / "key.json").read_text())
        self.assertEqual(sum(p["control"] for p in key["pairs"]), 2)
        for p in key["pairs"]:
            if p["control"]:
                self.assertEqual((p["a"], p["b"]), ("old", "old"))
            self.assertTrue((out / "blind" / f"{p['id']}-a.png").exists())
            self.assertTrue((out / "blind" / f"{p['id']}-b.png").exists())

    def test_pair_order_is_not_the_manifest_order(self):
        key = json.loads((self.build() / "key.json").read_text())
        changes = [p["change"] for p in key["pairs"]]
        self.assertNotEqual(changes, [("lighting", "shadow", "edges")[i % 3] for i in range(20)] + ["lighting"] * 2)

    def test_both_sides_of_a_pair_have_the_same_size(self):
        out = self.build()
        for i in range(1, 23):
            a, b = (cv2.imread(str(out / "blind" / f"p{i:02d}-{s}.png")) for s in "ab")
            self.assertEqual(a.shape, b.shape)

    def test_pair_with_different_sizes_is_a_manifest_error(self):
        path = self.manifest(count=1, controls=0)
        data = json.loads(path.read_text())
        write_png(Path(data["pairs"][0]["new"]), 1, (30, 16))
        with self.assertRaises(bc.ManifestError):
            bc.build(path, self.tmp / "o", 1)

    def test_malformed_manifest_exits_with_2(self):
        bad = self.tmp / "bad.json"
        bad.write_text(json.dumps({"pairs": [{"kind": "image", "old": "x.png"}]}))
        self.assertEqual(bc.main(["build", str(bad), str(self.tmp / "o")]), 2)
        bad.write_text("{")
        self.assertEqual(bc.main(["build", str(bad), str(self.tmp / "o")]), 2)

    def test_change_names_are_slugs(self):
        path = self.manifest(count=1, controls=0)
        data = json.loads(path.read_text())
        data["pairs"][0]["change"] = "eyes-wet"                       # feature 031: any lower-case slug names a change
        path.write_text(json.dumps(data))
        self.assertEqual(len(bc.read_manifest(path)), 1)
        for bad in ("Eyes", "eyes wet", "", "../x", "a" * 40):
            data["pairs"][0]["change"] = bad
            path.write_text(json.dumps(data))
            with self.assertRaises(bc.ManifestError):
                bc.read_manifest(path)

    def test_build_has_no_numbers_option(self):
        with self.assertRaises(SystemExit):
            bc.build_parser().parse_args(["build", "m.json", "o", "--numbers", "n.json"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg needed")
    def test_clips_are_re_encoded_without_metadata(self):
        clips = []
        for name in ("old-build", "new-build"):
            c = self.tmp / f"{name}.mp4"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x48:rate=5:duration=1", "-metadata",
                            f"title={name}", "-pix_fmt", "yuv420p", str(c)], check=True)
            clips.append(c)
        path = self.tmp / "m.json"
        path.write_text(json.dumps({"pairs": [{"change": "shadow", "kind": "clip", "old": str(clips[0]), "new": str(clips[1])}]}))
        bc.build(path, self.tmp / "o", 3)
        for side in "ab":
            data = (self.tmp / "o" / "blind" / f"p01-{side}.mp4").read_bytes()
            self.assertNotIn(b"old-build", data)
            self.assertNotIn(b"new-build", data)


class RevealTest(Fixture):
    def verdicts(self, key, answers=None, skip=None) -> Path:
        rows = [{"id": p["id"], "answer": (answers or {}).get(p["id"], "none"), "note": ""} for p in key["pairs"] if p["id"] != skip]
        path = self.tmp / "verdicts.json"
        path.write_text(json.dumps({"round_id": key["round_id"], "sequence": 1, "verdicts": rows}))
        return path

    def test_refuses_with_a_missing_verdict_and_writes_nothing(self):
        out = self.build()
        key = json.loads((out / "key.json").read_text())
        self.assertEqual(bc.main(["reveal", str(out), str(self.verdicts(key, skip="p03"))]), 1)
        self.assertFalse((out / "reveal.md").exists())

    def test_translates_sides_through_the_key_and_reads_the_numbers_only_now(self):
        out = self.build()
        key = json.loads((out / "key.json").read_text())
        real = next(p for p in key["pairs"] if not p["control"])
        side = "a" if real["a"] == "new" else "b"
        control = next(p for p in key["pairs"] if p["control"])
        numbers = self.tmp / "numbers.json"
        numbers.write_text(json.dumps({"fidelity": {"deltaE": 1.25}}))
        v = self.verdicts(key, {real["id"]: side, control["id"]: "a"})
        self.assertEqual(bc.main(["reveal", str(out), str(v), "--numbers", str(numbers)]), 0)
        report = (out / "reveal.md").read_text()
        self.assertIn(f"{real['id']}: new better", report)
        self.assertIn(f"{control['id']}: difference seen between identical renders", report)
        self.assertIn("1.25", report)

    def test_unknown_answer_is_refused(self):
        out = self.build()
        key = json.loads((out / "key.json").read_text())
        self.assertEqual(bc.main(["reveal", str(out), str(self.verdicts(key, {"p01": "maybe"}))]), 1)


class ServeTest(Fixture):
    def start(self):
        import functools
        import http.server
        import threading
        out = self.build()
        key = json.loads((out / "key.json").read_text())
        handler = type("H", (bc.SaveHandler,), {"verdicts_file": out / "verdicts.json", "round_id": key["round_id"],
                                                  "last_sequence": 0, "save_lock": threading.Lock()})
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(out / "blind")))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        return out, f"http://127.0.0.1:{server.server_address[1]}"

    def post(self, url, body: bytes):
        import urllib.request
        import urllib.error
        try:
            return urllib.request.urlopen(urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json"})).status
        except urllib.error.HTTPError as err:
            return err.code

    def test_page_is_served_and_verdicts_are_saved_as_given(self):
        import urllib.request
        out, base = self.start()
        self.assertIn(b"Comparison", urllib.request.urlopen(base + "/index.html").read())
        key = json.loads((out / "key.json").read_text())
        self.assertEqual(json.loads(urllib.request.urlopen(base + "/state").read()), {"round_id": key["round_id"], "sequence": 0, "verdicts": []})
        payload = {"round_id": key["round_id"], "sequence": 1, "verdicts": [{"id": "p01", "answer": "a"}, {"id": "p02", "answer": "none"}]}
        self.assertEqual(self.post(base + "/verdicts", json.dumps(payload).encode()), 200)
        saved = json.loads((out / "verdicts.json").read_text())["verdicts"]
        self.assertEqual([(v["id"], v["answer"]) for v in saved], [("p01", "a"), ("p02", "none")])
        self.assertEqual(json.loads(urllib.request.urlopen(base + "/state").read()), {"round_id": key["round_id"], "sequence": 1, "verdicts": saved})

    def test_an_older_snapshot_that_arrives_late_does_not_replace_the_newer_one(self):
        out, base = self.start()
        round_id = json.loads((out / "key.json").read_text())["round_id"]
        for sequence, answer in ((5, "a"), (3, "b")):
            payload = {"round_id": round_id, "sequence": sequence, "verdicts": [{"id": "p01", "answer": answer}]}
            self.assertEqual(self.post(base + "/verdicts", json.dumps(payload).encode()), 200)
        saved = json.loads((out / "verdicts.json").read_text())
        self.assertEqual((saved["sequence"], saved["verdicts"][0]["answer"]), (5, "a"))

    def test_a_request_under_a_foreign_host_name_gets_nothing(self):
        import urllib.error
        import urllib.request
        out, base = self.start()
        for path, body, method in (("/index.html", None, "GET"), ("/state", None, "GET"), ("/index.html", None, "HEAD"), ("/verdicts", b"{}", "POST")):
            with self.assertRaises(urllib.error.HTTPError) as refused:
                urllib.request.urlopen(urllib.request.Request(base + path, data=body, method=method, headers={"Host": "evil.example"}))
            self.assertEqual(refused.exception.code, 403)

    def test_malformed_or_unknown_answers_are_not_saved(self):
        out, base = self.start()
        self.assertEqual(self.post(base + "/verdicts", b"{"), 400)
        key = json.loads((out / "key.json").read_text())
        payload = {"round_id": key["round_id"], "sequence": 1, "verdicts": [{"id": "p01", "answer": "maybe"}]}
        self.assertEqual(self.post(base + "/verdicts", json.dumps(payload).encode()), 200)
        self.assertEqual(json.loads((out / "verdicts.json").read_text())["verdicts"], [])


if __name__ == "__main__":
    unittest.main()
