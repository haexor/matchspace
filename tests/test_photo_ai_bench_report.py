import argparse
import json
import re
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import photo_ai_bench as bench

HOSTILE = "</script><img src=x onerror=alert(1)><!-- &     \"quote\" 'single'"


class EmbedJsonTest(unittest.TestCase):
    def test_nothing_that_can_end_or_change_a_script_is_left(self):
        text = bench.embed_json({"id": HOSTILE, "list": [HOSTILE]})
        for char in "<>&  ":
            self.assertNotIn(char, text)
        self.assertNotIn("</script", text.lower())

    def test_json_reads_back_the_original(self):
        data = {"id": HOSTILE, "n": 1.5, "ok": True, "nested": {"é": [HOSTILE, None]}}
        self.assertEqual(json.loads(bench.embed_json(data)), data)


class ReportFileTest(unittest.TestCase):
    def test_hostile_strings_cannot_close_the_script_tag(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "cases.json").write_text(json.dumps([{"id": HOSTILE, "input": "in.png"}]))
            (folder / "results.json").write_text(json.dumps({f"{HOSTILE}|{HOSTILE}": {"ok": False, "error": HOSTILE}}))
            (folder / "judge.json").write_text(json.dumps({f"{HOSTILE}|{HOSTILE}": {"note": HOSTILE}}))
            bench.cmd_report(argparse.Namespace(folder=str(folder)))
            page = (folder / "report.html").read_text()
        self.assertEqual(len(re.findall(r"</script", page, re.I)), 1)   # only the page's own closing tag
        self.assertEqual(page.count("<script"), 1)
        self.assertNotIn("<img src=x", page)

    def test_page_script_escapes_before_innerhtml(self):
        self.assertIn("const esc =", bench.REPORT)
        for field in ("c.id", "res.error", "j.note", "r.m"):
            self.assertIn(f"esc({field}", bench.REPORT.replace("esc((", "esc("))


if __name__ == "__main__":
    unittest.main()
