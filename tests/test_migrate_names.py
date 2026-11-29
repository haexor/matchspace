"""Tests for tools/migrate_names.py (feature 014): every block of the data migration on synthetic folders, dry run, idempotence, conflicts, token-wise case ids, folder renames."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401  (makes tools/ importable)
import migrate_names as mig

KNOWN_DE = "Veo-Positionsdaten (ca. 2,5 Hz), auf 25 Hz interpoliert. Keine Ballhöhe."
KNOWN_EN = "Veo position data (about 2.5 Hz), interpolated to 25 Hz. No ball height."
FREE_TEXT = "Von Hand geschrieben, nicht von einem Werkzeug."
OUTLOOK_DE = "Fortsetzung = Wurfparabel ohne Luftwiderstand aus den letzten Lagen des Flugs; keine Messung."
ALIGN_DE = "H bildet Veo-Anteile (x, y) auf Meter ab; Zeit im Video = Veo-Zeit - timeOffsetS"


def put(path, obj=None, text=None):
    """Writes a file (JSON with indent 2 and a final newline unless `text` is given), creating folders; empty content for neither."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text is not None else json.dumps(obj, indent=2, ensure_ascii=False) + "\n" if obj is not None else "x")
    return path


def get(path):
    return json.loads(Path(path).read_text())


def snapshot(root):
    """Names and bytes of everything below root (folders as None)."""
    return {str(p.relative_to(root)): None if p.is_dir() else p.read_bytes() for p in sorted(Path(root).rglob("*"))}


def meta(**over):
    base = {"format": "matchspace-track", "version": 1, "frames": 10,
            "teams": {"own": {"name": "Wir", "color": "#f00"}, "opponent": {"name": "Gegner", "color": "#00f"}, "referee": {"name": "Schiedsrichter", "color": "#ff0"}},
            "entities": [{"id": "ball", "kind": "ball"}, {"id": "r", "kind": "referee", "label": "SR"}, {"id": "k", "kind": "player", "label": "TW"}, {"id": "s", "kind": "player", "label": "S12"},
                         {"id": "p", "kind": "player", "label": "7"}],
            "source": {"name": "Test, Szene ab Videosekunde 42", "notes": KNOWN_DE}, "ballOutlookNote": OUTLOOK_DE,
            "poses": {"source": "Natürliche Bewegung aus den Laufwegen (tools/synth_poses.py, Vorlagen aus tools/motion_clips.py)"},
            "pitch": {"texture": {"note": "Luftbild aus dem Veo-Panorama, Median über die Zeit (tools/veo_ground.py)"}, "backdrop": {"note": FREE_TEXT}},
            "looks": {"fromPhoto": {"own-1": {"hinten": "hinten.png", "vorn": "mein-foto.png"}}}}
    base.update(over)
    return base


def make_scene(root, name="scene-a", **over):
    folder = Path(root) / name
    put(folder / "meta.json", meta(**over))
    put(folder / "tracks.bin.vor-fill")
    put(folder / "poses.vor-fill" / "000.bin")
    put(folder / "analysis.json", {"rows": [], "note": "Hüftposition statt vorderstem Körperteil; Urteile mit `close` sind knapp und nicht entschieden."})
    return folder


def make_work_files(root):
    folder = Path(root) / "match"
    put(folder / "scenes" / "ranking.json", [{"szene": "a", "punkte": 1.5, "fensterStartS": 2.0, "zone": 0.4, "beteiligte": 3, "bilder": 9}], text='[{"szene":"a","punkte":1.5,"fensterStartS":2.0,"zone":0.4,"beteiligte":3,"bilder":9}]')
    put(folder / "a.det.json.outlook.json", {"flights": [], "events": [], "note": OUTLOOK_DE})
    put(folder / "camera.json", {"lenses": {"left": {"K": [1]}, "right": {"K": [2]}}, "model": FREE_TEXT, "fit": {"start": "Handpunkte, Raster ohne Veo"}})
    put(folder / "veo_align.json", {"H": [[1, 0, 0]], "note": ALIGN_DE})
    return folder


def make_candidates(root):
    folder = Path(root) / "cand"
    put(folder / "index.json", {"own-1": {"team": "own", "views": {"hinten": {"frame": 3}, "vorn": {"frame": 4}}}})
    for name in ("hinten.png", "vorn.png"):
        put(folder / "own-1" / name)
    put(folder / "uebersicht.png")
    return folder


def make_ai(root):
    folder = Path(root) / "ai"
    put(folder / "index.json", {"own-1": {"hinten": {"ok": True, "model": "lab/painter", "digest": "d1", "input": "cand/own-1/hinten.png", "team": "own"},
                                         "rechts": {"ok": True, "model": "gespiegelt", "digest": "mirror:x", "mirrored_from": "links"}}})
    for name in ("hinten.png", "rechts.png"):
        put(folder / "own-1" / name)
    return folder


def make_bench(root):
    folder = Path(root) / "bench"
    put(folder / "cases.json", [{"id": "own-1-hinten", "player": "own-1", "team": "own", "view": "hinten", "input": "eingabe/own-1-hinten.png"},
                                {"id": "opp-2-hinten-eigen", "player": "opp-2", "team": "opp", "view": "hinten", "input": "eingabe/opp-2-hinten-eigen.png", "reference": "eingabe/opp-2-hinten-eigen-referenz.png"}], )
    put(folder / "results.json", {"own-1-hinten|lab/links-model": {"ok": True, "file": "ergebnis/own-1-hinten/lab__links-model.png"}, "opp-2-hinten-eigen|lab/painter": {"ok": True, "file": "ergebnis/opp-2-hinten-eigen/lab__painter.png"}})
    put(folder / "judge.json", {"own-1-hinten|lab/links-model": {"note": "Rücken schief", "_cost": 0.01}})
    put(folder / "sterne.json", {"stars": {"own-1-hinten|lab/links-model": 4}, "weights": {"zahl": 3, "text": 1, "ansicht": 2, "sterne": 5}})
    for name in ("own-1-hinten.png", "opp-2-hinten-eigen.png", "opp-2-hinten-eigen-referenz.png"):
        put(folder / "eingabe" / name)
    put(folder / "ergebnis" / "own-1-hinten" / "lab__links-model.png")
    put(folder / "ergebnis" / "opp-2-hinten-eigen" / "lab__painter.png")
    put(folder / "own-1-hinten.prompt.txt")
    put(folder / "bericht.html")
    put(folder / "prompt1" / "results.json", {"opp-2-hinten-eigen|lab/painter": {"ok": True, "file": "ergebnis/opp-2-hinten-eigen/lab__painter.png"}})
    put(folder / "prompt1" / "ergebnis" / "opp-2-hinten-eigen" / "lab__painter.png")
    return folder


LEDGER_LINES = ['{"time": 1, "kind": "bild", "case": "own-1-hinten", "model": "lab/painter", "cost": 0.04, "source": "openrouter"}',
                '{"time": 2, "kind": "urteil", "case": "opp-2-hinten-eigen", "model": "lab/judge", "bewertet": "lab/painter", "cost": 0.01, "source": "geschätzt"}',
                '{"time": 3, "kind": "kit", "case": "own", "cost": 0.05, "source": "unbekannt"}', '{"time": 4, "kind": "bild", "case": "own-1-lin', "", '{"time": 5, "kind": "bild", "case": "own-1-links", "model": "lab/links-model", "cost": 0.06, "source": "openrouter"}']


def make_ledger(root, name="kosten.jsonl"):
    return put(Path(root) / "led" / name, text="\n".join(LEDGER_LINES) + "\n")


def make_team_text(root):
    folder = Path(root) / "team-text"
    for name in ("own_ruecken.png", "own_einzeln.png", "opponent_band.png"):
        put(folder / name)
    return folder


def make_all(root):
    make_scene(root)
    make_work_files(root)
    make_candidates(root)
    make_ai(root)
    make_bench(root)
    make_ledger(root)
    make_team_text(root)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def apply(self, changes):
        self.assertEqual(mig.execute(changes), [])

    def names(self, changes, kind):
        return sorted(f"{c.path.name}>{c.target.name}" if c.target else f"{c.path.name}:{c.what}" for c in changes if c.kind == kind)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mig.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()


class TokenTest(Case):
    def test_case_ids_change_by_token_not_by_substring(self):
        self.assertEqual(mig.case_id("own-6-hinten"), "own-6-back")
        self.assertEqual(mig.case_id("opponent-15-hinten-eigen"), "opponent-15-back-manual")
        self.assertEqual(mig.case_id("opponent-15-hinten-eigen-referenz"), "opponent-15-back-manual-reference")
        self.assertEqual(mig.case_id("own-1-linksaussen"), "own-1-linksaussen")
        self.assertEqual(mig.case_id("eigen-1-hinten"), "eigen-1-back")        # -eigen only as the last token, after a view

    def test_a_case_key_keeps_the_model_id_even_when_it_contains_a_view_word(self):
        self.assertEqual(mig.case_key("own-6-hinten|model/x"), "own-6-back|model/x")
        self.assertEqual(mig.case_key("own-6-links|lab/links-model"), "own-6-left|lab/links-model")

    def test_paths_follow_the_renames_of_files_and_folders(self):
        self.assertEqual(mig.path_text("ergebnis/own-6-hinten/lab__links.png"), "results/own-6-back/lab__links.png")
        self.assertEqual(mig.path_text("eingabe/own-6-hinten-eigen-referenz.png"), "inputs/own-6-back-manual-reference.png")
        self.assertEqual(mig.path_text("cand/own-1/rechts.png"), "cand/own-1/right.png")
        self.assertEqual(mig.path_text("somewhere/vorn-links.png"), "somewhere/vorn-links.png")


class SceneTest(Case):
    def test_the_scene_plan_lists_the_rewrite_the_fill_renames_and_the_unknown_text(self):
        folder = make_scene(self.root)
        plan = mig.plan_scene(folder)
        self.assertEqual(self.names(plan, "rename"), ["poses.vor-fill>poses.pre-fill", "tracks.bin.vor-fill>tracks.bin.pre-fill"])
        rewrites = {c.path.name: c.what for c in plan if c.kind == "rewrite"}
        self.assertEqual(sorted(rewrites), ["analysis.json", "meta.json"])
        self.assertEqual(self.names(plan, "keep"), ["meta.json:pitch.backdrop.note: free text left as is"])

    def test_applying_the_scene_plan_gives_english_labels_names_notes_and_view_keys(self):
        folder = make_scene(self.root)
        self.apply(mig.plan_scene(folder))
        m = get(folder / "meta.json")
        self.assertEqual([e.get("label") for e in m["entities"]], [None, "REF", "GK", "T12", "7"])
        self.assertEqual([t["name"] for t in m["teams"].values()], ["Own", "Opponent", "Referee"])
        self.assertEqual(m["source"], {"name": "Test, scene from video second 42", "notes": KNOWN_EN})
        self.assertEqual(m["ballOutlookNote"], "Continuation = projectile parabola without air resistance from the last positions of the flight; not a measurement.")
        self.assertTrue(m["poses"]["source"].startswith("Natural motion from the running paths"))
        self.assertEqual(m["pitch"]["backdrop"]["note"], FREE_TEXT)                        # unknown text stays
        self.assertEqual(m["looks"]["fromPhoto"], {"own-1": {"back": "back.png", "front": "mein-foto.png"}})   # a hand-supplied name stays
        self.assertTrue((folder / "tracks.bin.pre-fill").is_file() and (folder / "poses.pre-fill" / "000.bin").is_file() and not (folder / "poses.vor-fill").exists())
        self.assertTrue(get(folder / "analysis.json")["note"].startswith("Hip position instead of"))

    def test_the_own_tracking_marker_is_set_before_the_note_is_translated(self):
        source = {"name": "x", "notes": "Positionen und Spuren aus dem Panorama gemessen (eigenes Tracking, ohne Veo), Spieler ohne Rückennummer."}
        folder = make_scene(self.root, source=source)
        self.apply(mig.plan_scene(folder))
        got = get(folder / "meta.json")["source"]
        self.assertIs(got["ownTracking"], True)
        self.assertNotIn("eigenes", got["notes"])
        self.assertTrue(got["notes"].startswith("Positions and tracks measured from the panorama (own tracking, without Veo)"))

    def test_a_note_with_the_marker_but_unknown_wording_gets_the_field_and_stays_as_written(self):
        folder = make_scene(self.root, source={"name": "x", "notes": "Meine Messung (eigenes Tracking) mit Zusatz."})
        plan = mig.plan_scene(folder)
        self.assertIn("source.notes: free text left as is", [c.what for c in plan if c.kind == "keep"])
        self.apply(plan)
        self.assertEqual(get(folder / "meta.json")["source"], {"name": "x", "notes": "Meine Messung (eigenes Tracking) mit Zusatz.", "ownTracking": True})

    def test_a_scene_without_the_marker_gets_no_field_and_the_default_team_names_of_the_sample_game(self):
        folder = make_scene(self.root, teams={"home": {"name": "Heim"}, "away": {"name": "Gast"}}, source={"name": "Sample", "notes": "Anonymisiert. Keine Ballhöhe, keine Körperposen."})
        self.apply(mig.plan_scene(folder))
        m = get(folder / "meta.json")
        self.assertNotIn("ownTracking", m["source"])
        self.assertEqual([t["name"] for t in m["teams"].values()], ["Home", "Away"])
        self.assertEqual(m["source"]["notes"], "Anonymised. No ball height, no body poses.")

    def test_user_written_team_names_are_not_touched(self):
        folder = make_scene(self.root, teams={"own": {"name": "SV Musterhausen"}})
        self.apply(mig.plan_scene(folder))
        self.assertEqual(get(folder / "meta.json")["teams"]["own"]["name"], "SV Musterhausen")

    def test_a_folder_with_a_meta_file_that_is_not_a_scene_is_left_alone(self):
        put(self.root / "other" / "meta.json", {"title": "nothing", "teams": {"own": {"name": "Wir"}}})
        self.assertEqual(mig.plan_scene(self.root / "other"), [])

    def test_the_formatting_of_each_file_is_kept(self):
        folder = make_scene(self.root)
        put(folder / "meta.json", text=json.dumps(meta(), indent=1, ensure_ascii=False))               # indent 1, no final newline
        self.apply(mig.plan_scene(folder))
        text = (folder / "meta.json").read_text()
        self.assertTrue(text.startswith('{\n "format"') and not text.endswith("\n") and '\n  "own"' in text)
        put(folder / "meta.json", text=json.dumps(meta(), separators=(",", ":"), ensure_ascii=False) + "\n")   # compact
        self.apply(mig.plan_scene(folder))
        self.assertTrue((folder / "meta.json").read_text().startswith('{"format":"matchspace-track","version":1') and (folder / "meta.json").read_text().endswith("\n"))


class WorkFilesTest(Case):
    def test_the_plan_names_each_work_file_that_has_german_keys_or_notes(self):
        plan = mig.plan_work_files(make_work_files(self.root))
        self.assertEqual(sorted(c.path.name for c in plan if c.kind == "rewrite"), ["a.det.json.outlook.json", "camera.json", "veo_align.json"])
        self.assertEqual(self.names(plan, "keep"), ["camera.json:model: free text left as is"])
        self.assertEqual(self.names(mig.plan_work_files(self.root / "match" / "scenes"), "rewrite"), ["ranking.json:ranking keys"])

    def test_the_applied_plan_renames_the_ranking_keys_and_translates_the_known_notes_but_not_the_lens_names(self):
        folder = make_work_files(self.root)
        self.apply(mig.plan_work_files(folder) + mig.plan_work_files(folder / "scenes"))
        self.assertEqual(list(get(folder / "scenes" / "ranking.json")[0]), ["scene", "points", "windowStartS", "zone", "involved", "frames"])
        self.assertEqual((folder / "scenes" / "ranking.json").read_text(), '[{"scene":"a","points":1.5,"windowStartS":2.0,"zone":0.4,"involved":3,"frames":9}]')   # compact stays compact
        self.assertTrue(get(folder / "a.det.json.outlook.json")["note"].startswith("Continuation = projectile parabola"))
        self.assertEqual(get(folder / "veo_align.json")["note"], "H maps Veo fractions (x, y) to metres; time in the video = Veo time - timeOffsetS")
        camera = get(folder / "camera.json")
        self.assertEqual((camera["fit"]["start"], camera["model"], list(camera["lenses"])), ("hand-picked points, grid without Veo", FREE_TEXT, ["left", "right"]))


class ViewFolderTest(Case):
    def test_the_candidates_plan_renames_the_images_the_overview_and_the_view_keys(self):
        plan = mig.plan_candidates(make_candidates(self.root))
        self.assertEqual(self.names(plan, "rename"), ["hinten.png>back.png", "uebersicht.png>overview.png", "vorn.png>front.png"])
        self.assertEqual(self.names(plan, "rewrite"), ["index.json:views keys"])
        self.assertEqual(mig.plan_ai(self.root / "cand"), [])

    def test_applying_the_candidates_plan_leaves_english_keys_and_files(self):
        folder = make_candidates(self.root)
        self.apply(mig.plan_candidates(folder))
        self.assertEqual(sorted(p.name for p in (folder / "own-1").iterdir()), ["back.png", "front.png"])
        self.assertTrue((folder / "overview.png").is_file() and not (folder / "uebersicht.png").exists())
        self.assertEqual(list(get(folder / "index.json")["own-1"]["views"]), ["back", "front"])

    def test_the_ai_plan_renames_keys_values_and_images(self):
        plan = mig.plan_ai(make_ai(self.root))
        self.assertEqual(self.names(plan, "rename"), ["hinten.png>back.png", "rechts.png>right.png"])
        self.assertEqual(self.names(plan, "rewrite"), ["index.json:view keys, input paths, model values, mirrored_from values"])
        self.assertEqual(mig.plan_candidates(self.root / "ai"), [])

    def test_applying_the_ai_plan_translates_the_mirrored_entry_and_the_input_path(self):
        folder = make_ai(self.root)
        self.apply(mig.plan_ai(folder))
        index = get(folder / "index.json")["own-1"]
        self.assertEqual(list(index), ["back", "right"])
        self.assertEqual((index["right"]["model"], index["right"]["mirrored_from"], index["back"]["input"], index["back"]["model"]), ("mirrored", "left", "cand/own-1/back.png", "lab/painter"))
        self.assertTrue((folder / "own-1" / "back.png").is_file() and (folder / "own-1" / "right.png").is_file())

    def test_an_index_that_is_neither_candidates_nor_ai_is_not_touched(self):
        put(self.root / "misc" / "index.json", {"a": {"hinten": 1}})
        self.assertEqual(mig.plan_candidates(self.root / "misc") + mig.plan_ai(self.root / "misc"), [])


class ComparisonTest(Case):
    def test_the_comparison_plan_covers_cases_results_judge_stars_folders_and_prompts(self):
        plan = mig.plan_comparison(make_bench(self.root))
        self.assertEqual(self.names(plan, "rename"), ["eingabe>inputs", "ergebnis>results", "opp-2-hinten-eigen-referenz.png>opp-2-back-manual-reference.png", "opp-2-hinten-eigen.png>opp-2-back-manual.png",
                                                      "opp-2-hinten-eigen>opp-2-back-manual", "own-1-hinten.png>own-1-back.png", "own-1-hinten.prompt.txt>own-1-back.prompt.txt", "own-1-hinten>own-1-back", "sterne.json>stars.json"])
        self.assertEqual(sorted(c.path.name for c in plan if c.kind == "rewrite"), ["cases.json", "judge.json", "results.json", "sterne.json"])
        self.assertEqual(self.names(plan, "keep"), ["bericht.html:derived page, regenerate it with the report sub-command"])
        self.assertEqual(self.names(mig.plan_comparison(self.root / "bench" / "prompt1"), "rewrite"), ["results.json:case keys, file paths"])

    def test_applying_the_comparison_plan_rewrites_ids_keys_paths_and_weights_without_touching_model_ids(self):
        folder = make_bench(self.root)
        self.apply(mig.plan_comparison(folder) + mig.plan_comparison(folder / "prompt1"))
        cases = get(folder / "cases.json")
        self.assertEqual([(c["id"], c["view"], c["input"], c.get("reference")) for c in cases],
                         [("own-1-back", "back", "inputs/own-1-back.png", None), ("opp-2-back-manual", "back", "inputs/opp-2-back-manual.png", "inputs/opp-2-back-manual-reference.png")])
        results = get(folder / "results.json")
        self.assertEqual(list(results), ["own-1-back|lab/links-model", "opp-2-back-manual|lab/painter"])
        self.assertEqual(results["own-1-back|lab/links-model"]["file"], "results/own-1-back/lab__links-model.png")
        self.assertTrue((folder / results["opp-2-back-manual|lab/painter"]["file"]).is_file())          # the paths in the JSON lead to the renamed files
        self.assertEqual(list(get(folder / "judge.json")), ["own-1-back|lab/links-model"])
        stars = get(folder / "stars.json")
        self.assertEqual((stars["stars"], list(stars["weights"])), ({"own-1-back|lab/links-model": 4}, ["number", "text", "view", "stars"]))
        self.assertFalse((folder / "sterne.json").exists())
        self.assertTrue((folder / "prompt1" / "results" / "opp-2-back-manual" / "lab__painter.png").is_file() and list(get(folder / "prompt1" / "results.json")) == ["opp-2-back-manual|lab/painter"])
        self.assertTrue((folder / "bericht.html").is_file())                                           # the derived page is never renamed or deleted

    def test_a_folder_with_a_results_file_of_another_shape_is_ignored(self):
        put(self.root / "x" / "results.json", {"total": 3})
        put(self.root / "x" / "ergebnis" / "a.txt")
        self.assertEqual(mig.plan_comparison(self.root / "x"), [])


class TeamTextAndLedgerTest(Case):
    def test_the_team_text_plan_renames_the_back_and_single_images_only(self):
        folder = make_team_text(self.root)
        plan = mig.plan_team_text(folder)
        self.assertEqual(self.names(plan, "rename"), ["own_einzeln.png>own_single.png", "own_ruecken.png>own_back.png"])
        self.apply(plan)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["opponent_band.png", "own_back.png", "own_single.png"])

    def test_the_ledger_plan_renames_the_file_and_rewrites_the_old_lines(self):
        path = make_ledger(self.root)
        plan = mig.plan_ledger(path)
        self.assertEqual(self.names(plan, "rename"), ["kosten.jsonl>costs.jsonl"])
        self.assertEqual(self.names(plan, "rewrite"), ["kosten.jsonl:4 ledger lines"])
        self.assertEqual(self.names(plan, "keep"), ["kosten.jsonl:1 unreadable line(s) kept as they are"])

    def test_the_applied_ledger_counts_for_the_price_estimate_as_before(self):
        path = make_ledger(self.root)
        self.apply(mig.plan_ledger(path))
        rows = [json.loads(line) for line in (path.parent / "costs.jsonl").read_text().splitlines() if line.startswith("{") and line.endswith("}")]
        self.assertEqual([(r["kind"], r["case"], r.get("source")) for r in rows], [("image", "own-1-back", "openrouter"), ("verdict", "opp-2-back-manual", "estimated"), ("kit", "own", "unknown"), ("image", "own-1-left", "openrouter")])
        self.assertEqual((rows[1]["judged"], "bewertet" in rows[1], rows[1]["model"]), ("lab/painter", False, "lab/judge"))
        priced = [r["cost"] for r in rows if r["kind"] == "image" and r["model"] == "lab/painter" and r["source"] == "openrouter"]   # what the estimate selects
        self.assertEqual(priced, [0.04])

    def test_a_broken_ledger_line_and_a_blank_line_stay_byte_for_byte(self):
        path = make_ledger(self.root)
        self.apply(mig.plan_ledger(path))
        lines = (path.parent / "costs.jsonl").read_text().split("\n")
        self.assertEqual((lines[3], lines[4]), (LEDGER_LINES[3], ""))
        self.assertTrue((path.parent / "costs.jsonl").read_text().endswith("\n"))

    def test_a_ledger_that_is_already_english_plans_nothing(self):
        path = put(self.root / "costs.jsonl", text='{"kind": "image", "case": "own-1-back", "source": "openrouter", "cost": 0.04}\n')
        self.assertEqual(mig.plan_ledger(path), [])

    def test_a_hand_renamed_ledger_keeps_its_suffix(self):
        path = make_ledger(self.root, "kosten_lauf1.jsonl")
        self.assertEqual(self.names(mig.plan_ledger(path), "rename"), ["kosten_lauf1.jsonl>costs_lauf1.jsonl"])


class RunTest(Case):
    def test_a_dry_run_changes_nothing_but_lists_every_block(self):
        make_all(self.root)
        before = snapshot(self.root)
        code, out, _ = self.run_main(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(snapshot(self.root), before)                                                  # names and bytes
        self.assertIn("rename ", out)
        self.assertIn("rewrite ", out)
        self.assertIn("by block: A ", out)
        self.assertIn("dry run, nothing changed", out)
        for block in "ABCDEFL":
            self.assertRegex(out, rf"by block:.*\b{block} \d+")

    def test_applying_everything_leaves_no_german_file_name_and_a_second_run_finds_nothing(self):
        make_all(self.root)
        code, out, err = self.run_main(self.root, "--apply")
        self.assertEqual((code, err), (0, ""))
        german = ("hinten", "vorn", "links.png", "rechts", "kosten", "eingabe", "ergebnis", "sterne", "uebersicht", "ruecken", "einzeln", "vor-fill")
        self.assertEqual([n for n in snapshot(self.root) if any(g in n for g in german)], [])
        self.assertEqual([c for c in mig.plan([self.root]) if c.apply], [])
        code, out, _ = self.run_main(self.root)
        self.assertEqual(code, 0)
        self.assertIn("summary: 0 renames, 0 rewrites", out)

    def test_a_rename_onto_an_existing_file_is_a_conflict_skipped_while_everything_else_is_done(self):
        folder = make_candidates(self.root)
        put(folder / "own-1" / "back.png", text="precious")
        make_team_text(self.root)
        code, out, _ = self.run_main(self.root, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("conflict", out)
        self.assertEqual((folder / "own-1" / "back.png").read_text(), "precious")                      # never overwritten
        self.assertTrue((folder / "own-1" / "hinten.png").is_file())                                   # the source stays
        self.assertTrue((folder / "own-1" / "front.png").is_file() and (self.root / "team-text" / "own_back.png").is_file())
        self.assertEqual(list(get(folder / "index.json")["own-1"]["views"]), ["back", "front"])

    def test_a_target_that_exists_is_a_conflict_and_overlapping_roots_plan_every_change_once(self):
        folder = make_team_text(self.root)
        put(folder / "own_back.png", text="there")
        self.assertEqual([c.kind for c in mig.plan_team_text(folder)], ["rename", "conflict"])
        plan = mig.plan([self.root, folder])
        self.assertEqual(len(plan), len({(c.kind, c.path, c.what) for c in plan}))

    def test_symlinks_are_not_followed_and_hidden_folders_are_skipped(self):
        outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside)
        make_candidates(outside)
        (self.root / "data").mkdir()
        os.symlink(outside / "cand", self.root / "data" / "link-to-candidates")
        make_candidates(self.root / ".hidden")
        before = snapshot(outside)
        code, out, _ = self.run_main(self.root, "--apply")
        self.assertEqual((code, snapshot(outside)), (0, before))
        self.assertIn("summary: 0 renames, 0 rewrites", out)

    def test_a_root_that_is_no_folder_is_an_error(self):
        code, _, err = self.run_main(self.root / "missing")
        self.assertEqual(code, 2)
        self.assertIn("not a folder", err)


class FolderNamesTest(Case):
    def build(self):
        scene = make_scene(self.root / "data", "veo-szene-nah-eigen")
        run = self.root / "data" / "lauf-1"
        make_candidates(run).rename(run / "kandidaten")
        make_ai(run).rename(run / "ki")
        put(self.root / "data" / "scene_1.identity.json", {"scene": scene.name, "teams": {}})
        put(self.root / "data" / "report.json", {"scene": "veo-szene-unknown"})
        return scene

    def test_without_the_switch_folders_stay_and_the_plan_says_which_ones_need_it(self):
        self.build()
        plan = mig.plan([self.root])
        needing = sorted(c.what for c in plan if c.kind == "keep" and "needs" in c.what)
        self.assertEqual(needing, ["needs --rename-folders (kandidaten -> candidates)", "needs --rename-folders (ki -> ai)", "needs --rename-folders (lauf-1 -> run-1)",
                                   "needs --rename-folders (veo-szene-nah-eigen -> veo-scene-close-own)"])
        self.apply(plan)
        self.assertTrue((self.root / "data" / "veo-szene-nah-eigen").is_dir() and (self.root / "data" / "lauf-1" / "kandidaten").is_dir())
        self.assertEqual(get(self.root / "data" / "scene_1.identity.json")["scene"], "veo-szene-nah-eigen")

    def test_with_the_switch_folders_are_renamed_token_by_token_nested_ones_included(self):
        self.build()
        code, out, _ = self.run_main(self.root, "--apply", "--rename-folders")
        self.assertEqual(code, 0)
        data = self.root / "data"
        self.assertEqual(sorted(p.name for p in data.iterdir() if p.is_dir()), ["run-1", "veo-scene-close-own"])
        self.assertEqual(sorted(p.name for p in (data / "run-1").iterdir()), ["ai", "candidates"])
        self.assertTrue((data / "run-1" / "candidates" / "own-1" / "back.png").is_file() and (data / "run-1" / "ai" / "own-1" / "right.png").is_file())
        self.assertEqual([c for c in mig.plan([self.root], True) if c.apply], [])

    def test_a_number_behind_a_token_stays_when_the_token_is_renamed(self):
        self.assertEqual([mig.folder_token(t) for t in ("nah2", "nah", "foto", "wurf3", "veo", "705", "nahe")], ["close2", "close", "photo", "throw3", "veo", "705", "nahe"])
        make_scene(self.root / "data", "veo-szene-nah2-foto")
        self.run_main(self.root, "--apply", "--rename-folders")
        self.assertTrue((self.root / "data" / "veo-scene-close2-photo").is_dir())

    def test_a_folder_name_with_a_newline_does_not_abort_the_plan(self):
        self.assertEqual(mig.folder_token("na\nh2"), "na\nh2")
        make_scene(self.root / "data", "veo-szene-a\nb")
        self.assertEqual(self.run_main(self.root, "--rename-folders")[0], 0)

    def test_a_reference_is_not_rewritten_when_its_folder_rename_loses_a_duplicate_target(self):
        data = self.root / "data"
        make_scene(data, "veo-szene-close2")
        make_scene(data, "veo-szene-nah2")
        put(data / "a.identity.json", {"scene": str(data / "veo-szene-nah2"), "teams": {}})
        code, out, _ = self.run_main(self.root, "--apply", "--rename-folders")
        self.assertEqual(code, 1)
        self.assertIn("conflict", out)
        self.assertTrue((data / "veo-szene-nah2").is_dir())
        self.assertEqual(get(data / "a.identity.json")["scene"], str(data / "veo-szene-nah2"))

    def test_the_scene_field_of_identity_files_follows_a_renamed_scene_folder_and_other_names_stay(self):
        self.build()
        self.apply(mig.plan([self.root], True))
        self.assertEqual(get(self.root / "data" / "scene_1.identity.json"), {"scene": "veo-scene-close-own", "teams": {}})
        self.assertEqual(get(self.root / "data" / "report.json"), {"scene": "veo-szene-unknown"})

    def test_a_folder_target_that_exists_is_a_conflict(self):
        self.build()
        (self.root / "data" / "veo-scene-close-own").mkdir()
        code, out, _ = self.run_main(self.root, "--rename-folders")
        self.assertEqual(code, 1)
        self.assertIn("conflict", out)

    def test_folders_inside_a_results_folder_are_renamed_as_case_ids_and_not_by_the_folder_table(self):
        make_bench(self.root)
        plan = mig.plan([self.root], True)
        targets = sorted({c.target.name for c in plan if c.kind == "rename" and c.path.parent.name == "ergebnis"})
        self.assertEqual(targets, ["opp-2-back-manual", "own-1-back"])
        self.assertEqual([c for c in plan if c.block == "N" and "bench" in str(c.path)], [])


if __name__ == "__main__":
    unittest.main()
