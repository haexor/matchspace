"""Paid image calls (tools/photo_ai_bench.py, photo_ai.py, kit_sheet.py): what is booked, when the cost limit stops a run, what a dry run sends."""
import argparse
import base64
import io
import json
import os
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import kit_sheet
import photo_ai
import photo_ai_bench as bench

MODEL = {"id": "lab/painter", "architecture": {"output_modalities": ["image"]}, "pricing": {"image": "0.04"}}
PNG = cv2.imencode(".png", np.full((8, 6, 3), 200, np.uint8))[1].tobytes()
PNG_URL = "data:image/png;base64," + base64.b64encode(PNG).decode()


def answer(url=PNG_URL, cost=0.02):
    """An answer of /chat/completions with one image (url None: only text)."""
    message = {"content": "sorry"} if url is None else {"images": [{"image_url": {"url": url}}]}
    return {"choices": [{"message": message}], "usage": {"cost": cost}}


def ledger_of(folder):
    path = Path(folder) / "kosten.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


class GenerateImageTest(unittest.TestCase):
    def test_an_answer_with_an_image_gives_its_bytes(self):
        with mock.patch.object(bench, "request", return_value=answer()):
            raw, resp = bench.generate_image(MODEL, "p", PNG_URL)
        self.assertEqual(raw, PNG)
        self.assertEqual(resp["usage"]["cost"], 0.02)

    def test_an_answer_without_an_image_keeps_the_answer_for_its_cost(self):
        with mock.patch.object(bench, "request", return_value=answer(None)):
            with self.assertRaises(bench.NoImage) as caught:
                bench.generate_image(MODEL, "p", PNG_URL)
        self.assertEqual(caught.exception.response["usage"]["cost"], 0.02)

    def test_bytes_that_are_no_image_are_not_a_result(self):
        page = "data:image/png;base64," + base64.b64encode(b"<html>error</html>").decode()
        with mock.patch.object(bench, "request", return_value=answer(page)):
            with self.assertRaises(bench.NoImage):
                bench.generate_image(MODEL, "p", PNG_URL)

    def test_only_data_and_https_urls_are_followed(self):
        for url in ("file:///etc/hostname", "http://example.invalid/a.png"):
            with self.subTest(url=url), mock.patch.object(bench.urllib.request, "urlopen") as opened:
                with self.assertRaises(ValueError):
                    bench.image_bytes(url)
                opened.assert_not_called()


class PaidImageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def paid(self, **request):
        with mock.patch.object(bench, "request", **request):
            return bench.paid_image(self.folder, "x-hinten", MODEL, "p", PNG_URL, estimate=0.05)

    def test_an_image_is_booked_with_the_reported_cost(self):
        paid = self.paid(return_value=answer())
        self.assertEqual((paid.raw, paid.cost, paid.source), (PNG, 0.02, "openrouter"))
        self.assertEqual([(e["cost"], e["ok"]) for e in ledger_of(self.folder)], [(0.02, True)])

    def test_an_answer_without_an_image_is_booked_and_not_tried_again(self):
        paid = self.paid(return_value=answer(None))
        self.assertIsNone(paid.raw)
        self.assertEqual(paid.cost, 0.02)
        self.assertFalse(paid.retry)
        self.assertEqual([(e["cost"], e["ok"]) for e in ledger_of(self.folder)], [(0.02, False)])

    def test_no_answer_in_time_is_booked_with_the_estimate(self):
        paid = self.paid(side_effect=TimeoutError("timed out"))
        self.assertEqual((paid.cost, paid.source, paid.retry), (0.05, "geschätzt", False))
        self.assertEqual(len(ledger_of(self.folder)), 1)

    def test_a_refusal_costs_nothing_and_is_final(self):
        refusal = urllib.error.HTTPError("u", 403, "forbidden", {}, io.BytesIO(b"moderation"))
        paid = self.paid(side_effect=refusal)
        self.assertEqual((paid.cost, paid.retry), (0.0, False))
        self.assertEqual(ledger_of(self.folder), [])

    def test_a_connection_error_costs_nothing_and_may_be_tried_again(self):
        paid = self.paid(side_effect=urllib.error.URLError("no route"))
        self.assertEqual((paid.cost, paid.retry), (0.0, True))
        self.assertEqual(ledger_of(self.folder), [])


class KeyTest(unittest.TestCase):
    def sent_headers(self, call):
        seen = []

        def opened(req, timeout=None):
            seen.append({k.lower(): v for k, v in req.header_items()})
            return io.BytesIO(b'{"data": []}')

        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "secret"}), mock.patch.object(bench.urllib.request, "urlopen", opened):
            call()
        return seen[0]

    def test_the_model_list_is_read_without_the_key(self):
        self.assertNotIn("authorization", self.sent_headers(bench.image_models))

    def test_a_paid_call_carries_the_key(self):
        self.assertEqual(self.sent_headers(lambda: bench.request("/chat/completions", {}))["authorization"], "Bearer secret")


class PriceTest(unittest.TestCase):
    def test_only_complete_lines_of_charged_images_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "kosten.jsonl"
            entry = {"kind": "bild", "model": "lab/painter", "source": "openrouter"}
            ledger.write_text("\n".join([json.dumps({**entry, "cost": 0.04}), json.dumps({**entry, "cost": 0.06}),
                                         json.dumps({**entry, "cost": 0.0, "ok": False}), json.dumps({**entry, "cost": 0.0, "source": "unbekannt"}),
                                         '{"kind": "bild", "model": "lab/pai']))
            with mock.patch.object(photo_ai, "BENCH_LEDGER", ledger):
                self.assertEqual(photo_ai.price_stats("lab/painter"), (0.05, 0.04, 0.06))


class RunLimitTest(unittest.TestCase):
    """A run over five players whose calls are all answered without an image."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        cand = self.root / "cand"
        index = {}
        for k in range(5):
            player = f"own-{k + 2}"
            (cand / player).mkdir(parents=True)
            cv2.imwrite(str(cand / player / "hinten.png"), np.full((40, 20, 3), 90 + k, np.uint8))
            index[player] = {"team": "own", "views": {"hinten": {}}}
        (cand / "index.json").write_text(json.dumps(index))
        (self.root / "teams.json").write_text(json.dumps({"own": {"shirt": "red", "shorts": "black", "socks": "red"}}))
        self.calls = 0

    def run_with(self, limit):
        def request(path, payload=None, timeout=300, auth=True):
            if payload is None:
                return {"data": [{**MODEL, "architecture": {"input_modalities": ["image"], "output_modalities": ["image"]}},
                                 {**MODEL, "id": "lab/second", "architecture": {"input_modalities": ["image"], "output_modalities": ["image"]}}]}
            self.calls += 1
            return answer(None, cost=0.02)

        args = argparse.Namespace(kandidaten=str(self.root / "cand"), teams=str(self.root / "teams.json"), ausgabe=str(self.root / "out"), ansichten="hinten",
                                  spieler=None, modell="lab/painter", ersatz="lab/second", max_kosten=limit, trocken=False)
        with mock.patch.object(bench, "request", request), mock.patch.object(photo_ai, "BENCH_LEDGER", self.root / "none.jsonl"), \
                mock.patch.object(photo_ai.time, "sleep"), redirect_stdout(io.StringIO()):
            photo_ai.cmd_lauf(args)

    def test_charged_calls_without_an_image_stop_the_run_at_the_limit(self):
        self.run_with(0.03)
        self.assertEqual(self.calls, 2)   # 0.02 + 0.02 reaches the limit; before, all five players were tried on both models
        self.assertEqual(sum(e["cost"] for e in ledger_of(self.root / "out")), 0.04)

    def test_without_a_limit_in_reach_each_player_is_tried_once_per_model(self):
        self.run_with(10.0)
        self.assertEqual(self.calls, 10)


class KitSheetLimitTest(unittest.TestCase):
    def test_a_model_dearer_than_the_limit_is_refused_before_the_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ki" / "own-6").mkdir(parents=True)
            cv2.imwrite(str(root / "ki" / "own-6" / "vorn.png"), np.full((40, 20, 3), 90, np.uint8))
            (root / "teams.json").write_text(json.dumps({"own": {"shirt": "red", "shorts": "black", "socks": "red"}}))
            args = argparse.Namespace(team="own", ki=str(root / "ki"), teams=str(root / "teams.json"), referenz=["own-6"], ausgabe=str(root / "kit"),
                                      modell="lab/painter", max_kosten=0.03, neu=False, trocken=False, szene=None)
            with mock.patch.object(bench, "image_models", return_value=[MODEL]), mock.patch.object(bench, "generate_image") as called:
                with self.assertRaises(SystemExit):
                    kit_sheet.main(args)
            called.assert_not_called()


if __name__ == "__main__":
    unittest.main()
