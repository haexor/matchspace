import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import eval_register_check as erc

HEADER = "| id | area | own | baseline | measure | threshold | group | licence | licence_cost | state |\n|---|---|---|---|---|---|---|---|---|---|\n"


def row(id="kloppy", threshold="+3 points coverage", licence_cost="none", state="registered", licence="BSD-3"):
    return f"| {id} | data | tools/convert_metrica.py | Metrica sample | same positions | {threshold} | A | {licence} | {licence_cost} | {state} |\n"


def record(decision="KEEP OWN: equal within noise", licence="BSD-3, no limits"):
    return f"# kloppy\n\n## Decision\n\n{decision}\n\n## Licence\n\n{licence}\n"


class Spec:
    """A temporary spec folder with a register, records and optionally a summary."""

    def __init__(self, test, rows, records=None, summary=None):
        self.dir = Path(tempfile.mkdtemp())
        test.addCleanup(lambda: __import__("shutil").rmtree(self.dir, ignore_errors=True))
        (self.dir / "register.md").write_text(HEADER + "".join(rows))
        (self.dir / "records").mkdir()
        for name, text in (records or {}).items():
            (self.dir / "records" / f"{name}.md").write_text(text)
        if summary is not None:
            (self.dir / "summary.md").write_text(summary)

    def check(self, final=False):
        return erc.check(self.dir, final=final)


def errors(result):
    return [p for p in result if p.startswith("ERROR")]


def pending(result):
    return [p for p in result if p.startswith("PENDING")]


class RegisterTest(unittest.TestCase):
    def test_complete_registered_row_has_no_error_but_is_pending(self):
        result = Spec(self, [row()]).check()
        self.assertEqual(errors(result), [])
        self.assertEqual(len(pending(result)), 1)

    def test_empty_threshold_is_an_error(self):
        result = Spec(self, [row(threshold="")]).check()
        self.assertTrue(any("threshold" in p for p in errors(result)))

    def test_empty_licence_cost_is_an_error_but_unknown_is_fine(self):
        self.assertTrue(any("licence_cost" in p for p in errors(Spec(self, [row(licence_cost="")]).check())))
        self.assertEqual(errors(Spec(self, [row(licence_cost="unknown")]).check()), [])

    def test_duplicate_id_is_an_error(self):
        result = Spec(self, [row(), row()]).check()
        self.assertTrue(any("duplicate" in p for p in errors(result)))

    def test_unknown_state_is_an_error(self):
        result = Spec(self, [row(state="done")]).check()
        self.assertTrue(any("state" in p for p in errors(result)))

    def test_candidate_excluded_for_its_licence_is_an_error(self):
        for state in ("skipped", "excluded: licence", "blocked: licence"):
            result = Spec(self, [row(state=state)]).check()
            self.assertTrue(any("licence" in p and "excluded" in p for p in errors(result)), state)

    def test_missing_column_is_an_error(self):
        spec = Spec(self, [row()])
        (spec.dir / "register.md").write_text("| id | area |\n|---|---|\n| kloppy | data |\n")
        self.assertTrue(any("column" in p for p in errors(spec.check())))


class RecordTest(unittest.TestCase):
    def test_decided_row_without_record_is_an_error(self):
        result = Spec(self, [row(state="decided")]).check()
        self.assertTrue(any("record" in p for p in errors(result)))

    def test_decided_row_with_valid_record_passes(self):
        spec = Spec(self, [row(state="decided")], {"kloppy": record()})
        self.assertEqual(errors(spec.check()), [])

    def test_record_without_decision_is_an_error(self):
        spec = Spec(self, [row(state="decided")], {"kloppy": "# kloppy\n\n## Licence\n\nBSD\n"})
        self.assertTrue(any("Decision" in p for p in errors(spec.check())))

    def test_record_with_unknown_decision_word_is_an_error(self):
        spec = Spec(self, [row(state="decided")], {"kloppy": record(decision="maybe later")})
        self.assertTrue(any("Decision" in p for p in errors(spec.check())))

    def test_record_without_licence_text_is_an_error(self):
        spec = Spec(self, [row(state="decided")], {"kloppy": record(licence="")})
        self.assertTrue(any("Licence" in p for p in errors(spec.check())))

    def test_decided_row_needs_a_real_decision_not_blocked(self):
        spec = Spec(self, [row(state="decided")], {"kloppy": record(decision="BLOCKED: card occupied")})
        self.assertTrue(any("Decision" in p for p in errors(spec.check())))

    def test_not_runnable_row_needs_not_runnable_record(self):
        good = Spec(self, [row(state="not runnable")], {"kloppy": record(decision="NOT RUNNABLE: needs CUDA 13")})
        self.assertEqual(errors(good.check()), [])
        bad = Spec(self, [row(state="not runnable")], {"kloppy": record(decision="KEEP OWN: equal")})
        self.assertTrue(any("Decision" in p for p in errors(bad.check())))

    def test_blocked_row_may_have_no_record_and_is_pending(self):
        result = Spec(self, [row(state="blocked: card occupied")]).check()
        self.assertEqual(errors(result), [])
        self.assertEqual(len(pending(result)), 1)


class SummaryTest(unittest.TestCase):
    def test_summary_must_list_every_row_that_has_left_registered(self):
        spec = Spec(self, [row(state="decided")], {"kloppy": record()}, summary="| id |\n|---|\n| other |\n")
        self.assertTrue(any("summary" in p for p in errors(spec.check())))
        ok = Spec(self, [row(state="decided")], {"kloppy": record()}, summary="| `kloppy` | KEEP OWN |\n")
        self.assertEqual(errors(ok.check()), [])

    def test_final_mode_counts_pending_as_errors(self):
        result = Spec(self, [row()]).check(final=True)
        self.assertEqual(len(errors(result)), 1)


if __name__ == "__main__":
    unittest.main()
