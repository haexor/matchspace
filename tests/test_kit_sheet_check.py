"""Kit sheet flatness check and the flat-garment prompt line (tools/kit_sheet_check.py, tools/kit_sheet.py; 019 T037)."""
import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import kit_sheet  # noqa: E402
import kit_sheet_check as kc  # noqa: E402

FABRIC = (60, 150, 40)          # BGR green
BACKGROUND = (215, 215, 215)
BOXES = [(60, 40, 300, 280), (440, 40, 300, 280), (100, 380, 220, 180), (480, 380, 220, 180), (300, 600, 70, 180), (430, 600, 70, 180)]


def sheet(blotch=False, specks=0, seed=0):
    """800 x 800 sheet with six flat garments (rectangles); a trim band on the first shirt, optional shading or specks on it."""
    rng = np.random.default_rng(seed)
    s = np.empty((800, 800, 3), np.uint8)
    s[:] = BACKGROUND
    for x, y, w, h in BOXES:
        s[y:y + h, x:x + w] = FABRIC
    x, y, w, h = BOXES[0]
    s[y + 10:y + 16, x + 20:x + w - 20] = (250, 250, 250)                # a white trim: a design detail, not a speck
    if blotch:
        yy, xx = np.mgrid[0:h, 0:w]
        shade = 18 * np.sin(xx / 25.0) * np.sin(yy / 30.0)              # folds: lightness waves across the fabric
        s[y:y + h, x:x + w] = np.clip(s[y:y + h, x:x + w] + shade[..., None], 0, 255).astype(np.uint8)
    for _ in range(specks):
        cx, cy = int(rng.integers(x + 30, x + w - 30)), int(rng.integers(y + 40, y + h - 30))
        s[cy:cy + 3, cx:cx + 3] = (20, 20, 200)
    return s


class Check(unittest.TestCase):
    def test_flat_sheet_passes(self):
        result = kc.check(sheet())
        self.assertEqual(len(result), 6)
        self.assertTrue(all(r["ok"] for r in result.values()), result)
        self.assertEqual(result["shirtFront"]["specks"], 0.0)          # the trim's edges are not specks

    def test_blotches_fail(self):
        result = kc.check(sheet(blotch=True))
        self.assertFalse(result["shirtFront"]["ok"])
        self.assertGreater(result["shirtFront"]["blotch"], kc.BLOTCH_L)
        self.assertTrue(result["shirtBack"]["ok"])

    def test_specks_fail(self):
        result = kc.check(sheet(specks=40))
        self.assertFalse(result["shirtFront"]["ok"])
        self.assertGreater(result["shirtFront"]["specks"], kc.SPECKS)

    def test_exit_status(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            good, bad = Path(d) / "good.png", Path(d) / "bad.png"
            cv2.imwrite(str(good), sheet())
            cv2.imwrite(str(bad), sheet(blotch=True))
            self.assertEqual(kc.main(["--check", str(good)]), 0)
            self.assertEqual(kc.main(["--check", str(bad)]), 1)
            blank = Path(d) / "blank.png"
            cv2.imwrite(str(blank), np.full((200, 200, 3), 215, np.uint8))
            self.assertEqual(kc.main([str(blank)]), 1)                  # the six garments are not found


TEAM = {"shirt": "green", "shorts": "green", "socks": "green"}


class PromptAndCache(unittest.TestCase):
    def test_prompt_asks_for_flat_evenly_lit_garments(self):
        p = kit_sheet.prompt_for(TEAM)
        self.assertIn("perfectly flat and evenly lit", p)
        self.assertIn("no folds", p)

    def test_existing_sheet_stays_valid_until_redo(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "ai" / "own-6").mkdir(parents=True)
            cv2.imwrite(str(d / "ai" / "own-6" / "back.png"), np.zeros((8, 8, 3), np.uint8))
            (d / "teams.json").write_text(json.dumps({"own": TEAM}))
            out = d / "kit"
            out.mkdir()
            cv2.imwrite(str(out / "own_kit.png"), sheet())
            (out / "own_kit.json").write_text(json.dumps({"digest": "made-with-the-old-prompt"}))
            args = argparse.Namespace(team="own", ai_dir=str(d / "ai"), teams=str(d / "teams.json"), reference=["own-6"], output=str(out),
                                      model="m", max_cost=0.5, redo=False, dry_run=False, scene=None, figure=None)
            printed = io.StringIO()
            with mock.patch.object(kit_sheet.api, "image_models", side_effect=AssertionError("no paid call")), contextlib.redirect_stdout(printed):
                kit_sheet.main(args)
            self.assertIn("older prompt", printed.getvalue())
            args.redo, args.dry_run = True, True                         # --redo goes on to a new sheet (here only the plan)
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                kit_sheet.main(args)
            self.assertIn("perfectly flat", printed.getvalue())


if __name__ == "__main__":
    unittest.main()
