"""Paid image calls of the tools (photo_ai.py, kit_sheet.py): what the price list says, when the cost limit stops a run, what a dry run sends."""
import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import image_api as api
import kit_sheet
import photo_ai
from tests.test_image_api import MODEL, answer, ledger_of


class PriceTest(unittest.TestCase):
    def test_only_complete_lines_of_charged_images_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "costs.jsonl"
            entry = {"kind": "image", "model": "lab/painter", "source": "openrouter"}
            ledger.write_text("\n".join([json.dumps({**entry, "cost": 0.04}), json.dumps({**entry, "cost": 0.06}),
                                         json.dumps({**entry, "cost": 0.0, "ok": False}), json.dumps({**entry, "cost": 0.0, "source": "unknown"}),
                                         '{"kind": "image", "model": "lab/pai']))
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
            cv2.imwrite(str(cand / player / "back.png"), np.full((40, 20, 3), 90 + k, np.uint8))
            index[player] = {"team": "own", "views": {"back": {}}}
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

        args = argparse.Namespace(candidates=str(self.root / "cand"), teams=str(self.root / "teams.json"), output=str(self.root / "out"), views="back",
                                  players=None, model="lab/painter", fallback="lab/second", max_cost=limit, dry_run=False)
        with mock.patch.object(api, "request", request), mock.patch.object(photo_ai, "BENCH_LEDGER", self.root / "none.jsonl"), \
                mock.patch.object(photo_ai.time, "sleep"), redirect_stdout(io.StringIO()):
            photo_ai.cmd_run(args)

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
            (root / "ai" / "own-6").mkdir(parents=True)
            cv2.imwrite(str(root / "ai" / "own-6" / "front.png"), np.full((40, 20, 3), 90, np.uint8))
            (root / "teams.json").write_text(json.dumps({"own": {"shirt": "red", "shorts": "black", "socks": "red"}}))
            args = argparse.Namespace(team="own", ai_dir=str(root / "ai"), teams=str(root / "teams.json"), reference=["own-6"], output=str(root / "kit"),
                                      model="lab/painter", max_cost=0.03, redo=False, dry_run=False, scene=None)
            with mock.patch.object(api, "image_models", return_value=[MODEL]), mock.patch.object(api, "generate_image") as called:
                with self.assertRaises(SystemExit):
                    kit_sheet.main(args)
            called.assert_not_called()


if __name__ == "__main__":
    unittest.main()
