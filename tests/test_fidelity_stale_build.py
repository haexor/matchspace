"""The report refuses a viewer build older than its sources (tools/fidelity_report.stale_build)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fidelity_report  # noqa: E402


class StaleBuild(unittest.TestCase):
    def test_sources_newer_than_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            web = Path(d)
            (web / "app" / "lib").mkdir(parents=True)
            (web / ".output" / "public").mkdir(parents=True)
            source, built = web / "app" / "lib" / "looks.js", web / ".output" / "public" / "index.html"
            source.write_text("x")
            built.write_text("y")
            os.utime(source, (1000, 1000))
            os.utime(built, (2000, 2000))
            self.assertEqual(fidelity_report.stale_build(web), [])
            os.utime(source, (3000, 3000))
            self.assertEqual(fidelity_report.stale_build(web), ["app/lib/looks.js"])
            test = web / "app" / "lib" / "looks.test.ts"          # tests are not part of the build
            test.write_text("z")
            os.utime(source, (1000, 1000))
            os.utime(test, (3000, 3000))
            self.assertEqual(fidelity_report.stale_build(web), [])

    def test_no_build_is_not_stale(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(fidelity_report.stale_build(Path(d)), [])


if __name__ == "__main__":
    unittest.main()
