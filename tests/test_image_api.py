"""OpenRouter client (tools/image_api.py): what an image call books, which answers count as an image, how the key is sent, how cost is read."""
import base64
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from tests import helpers  # noqa: F401  (makes tools/ importable)
import image_api as api

MODEL = {"id": "lab/painter", "architecture": {"output_modalities": ["image"]}, "pricing": {"image": "0.04"}}
PNG = cv2.imencode(".png", np.full((8, 6, 3), 200, np.uint8))[1].tobytes()
PNG_URL = "data:image/png;base64," + base64.b64encode(PNG).decode()


def answer(url=PNG_URL, cost=0.02):
    """An answer of /chat/completions with one image (url None: only text)."""
    message = {"content": "sorry"} if url is None else {"images": [{"image_url": {"url": url}}]}
    return {"choices": [{"message": message}], "usage": {"cost": cost}}


def ledger_of(folder):
    path = Path(folder) / "costs.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


class GenerateImageTest(unittest.TestCase):
    def test_an_answer_with_an_image_gives_its_bytes(self):
        with mock.patch.object(api, "request", return_value=answer()):
            raw, resp = api.generate_image(MODEL, "p", PNG_URL)
        self.assertEqual(raw, PNG)
        self.assertEqual(resp["usage"]["cost"], 0.02)

    def test_an_answer_without_an_image_keeps_the_answer_for_its_cost(self):
        with mock.patch.object(api, "request", return_value=answer(None)):
            with self.assertRaises(api.NoImage) as caught:
                api.generate_image(MODEL, "p", PNG_URL)
        self.assertEqual(caught.exception.response["usage"]["cost"], 0.02)

    def test_bytes_that_are_no_image_are_not_a_result(self):
        page = "data:image/png;base64," + base64.b64encode(b"<html>error</html>").decode()
        with mock.patch.object(api, "request", return_value=answer(page)):
            with self.assertRaises(api.NoImage):
                api.generate_image(MODEL, "p", PNG_URL)

    def test_only_data_and_https_urls_are_followed(self):
        for url in ("file:///etc/hostname", "http://example.invalid/a.png"):
            with self.subTest(url=url), mock.patch.object(api.urllib.request, "urlopen") as opened:
                with self.assertRaises(ValueError):
                    api.image_bytes(url)
                opened.assert_not_called()


class PaidImageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def paid(self, **request):
        with mock.patch.object(api, "request", **request):
            return api.paid_image(self.folder, "x-back", MODEL, "p", PNG_URL, estimate=0.05)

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
        self.assertEqual((paid.cost, paid.source, paid.retry), (0.05, "estimated", False))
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

        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "secret"}), mock.patch.object(api.urllib.request, "urlopen", opened):
            call()
        return seen[0]

    def test_the_model_list_is_read_without_the_key(self):
        self.assertNotIn("authorization", self.sent_headers(api.image_models))

    def test_a_paid_call_carries_the_key(self):
        self.assertEqual(self.sent_headers(lambda: api.request("/chat/completions", {}))["authorization"], "Bearer secret")


class CostTest(unittest.TestCase):
    def test_cost_prefers_openrouter_figure(self):
        self.assertEqual(api.cost_of({"cost": 0.012}, {}), (0.012, "openrouter"))
        cost, source = api.cost_of({"prompt_tokens": 1000, "completion_tokens": 10}, {"prompt": "0.000001", "completion": "0.00001"})
        self.assertEqual(source, "estimated")
        self.assertAlmostEqual(cost, 0.0011)

    def test_an_unreadable_price_list_gives_zero_and_unknown(self):
        self.assertEqual(api.cost_of({"prompt_tokens": 10}, {"prompt": "free"}), (0.0, "unknown"))
        self.assertEqual(api.cost_of(None, {}), (0.0, "estimated"))


class ImageUrlTest(unittest.TestCase):
    def test_a_chat_answer_gives_the_url_of_its_first_image(self):
        self.assertEqual(api.image_url_of(answer("data:image/png;base64,AAAA")), "data:image/png;base64,AAAA")
        parts = {"choices": [{"message": {"content": [{"type": "text", "text": "x"}, {"type": "output_image", "url": "https://h/a.png"}]}}]}
        self.assertEqual(api.image_url_of(parts), "https://h/a.png")

    def test_an_images_answer_gives_base64_or_the_url(self):
        self.assertEqual(api.image_url_of({"data": [{"b64_json": "AAAA"}]}), "data:image/png;base64,AAAA")
        self.assertEqual(api.image_url_of({"data": [{"url": "https://h/b.png"}]}), "https://h/b.png")

    def test_an_answer_without_an_image_is_a_lookup_error(self):
        with self.assertRaises(LookupError):
            api.image_url_of(answer(None))


class LedgerAndDataUrlTest(unittest.TestCase):
    def test_every_call_is_appended_as_one_line_with_a_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            api.ledger(tmp, kind="image", cost=0.01)
            api.ledger(tmp, kind="kit", cost=0.02)
            self.assertEqual([(e["kind"], e["cost"], bool(e["time"])) for e in ledger_of(tmp)], [("image", 0.01, True), ("kit", 0.02, True)])

    def test_a_crop_is_enlarged_to_the_input_height_keeping_its_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crop.png"
            path.write_bytes(PNG)
            url = api.data_url(path, 16)
            img = cv2.imdecode(np.frombuffer(base64.b64decode(url.split(",", 1)[1]), np.uint8), cv2.IMREAD_COLOR)
            self.assertEqual(img.shape[:2], (16, 12))
            self.assertEqual(api.data_url(path), PNG_URL)


if __name__ == "__main__":
    unittest.main()
