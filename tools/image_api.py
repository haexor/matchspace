"""OpenRouter client for the image AI tools: price-checked image calls with a cost ledger and a spending limit.

Holds the HTTP request (key from the environment or the project's .env, never printed), the model list, one image call
(`generate_image`) and `paid_image`, which books every charged call in FOLDER/costs.jsonl so that the cost limit of the caller sees it.
Used by photo_ai.py (views from video crops), kit_sheet.py (kit sheet), team_detect.py (reading the back lettering) and
photo_ai_bench.py (model comparison, which also owns the prompts).
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

API = "https://openrouter.ai/api/v1"
MAX_COST_USD = 5.0                          # run aborts when the cost of this run exceeds this limit (--max-cost)
JUDGE = "anthropic/claude-sonnet-5.5"       # language model with image understanding: judges the benchmark, reads lettering in team_detect
INPUT_HEIGHT = 768   # crops are enlarged to this height for all models alike (Lanczos), so that small images are not rejected


class ApiError(Exception):
    """HTTP error of a request, with the response text read."""

    def __init__(self, code, body):
        super().__init__(f"HTTP {code}: {body[:400]}")
        self.code, self.body = code, body


class NoImage(RuntimeError):
    """The model answered, and may have charged for it, but the answer holds no usable image. response is the parsed answer with its usage."""

    def __init__(self, message, response):
        super().__init__(message)
        self.response = response


@dataclass
class Paid:
    """Outcome of one image call."""
    raw: bytes | None        # PNG bytes; None if the call gave no usable image
    cost: float              # USD to count against the cost limit: reported by the service, or the estimate when the outcome is unknown
    source: str              # where the cost comes from (see cost_of)
    error: str = ""
    retry: bool = False      # nothing was charged and the same call may work a second time
    usage: dict | None = None


def load_env():
    """Take KEY=VALUE lines from .env in the project folder into the environment (values already set stay); the key is never printed."""
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip().removeprefix("export "), v.strip().strip("'\""))


def request(path, payload=None, timeout=300, auth=True):
    """auth=False: the key stays here (public endpoints such as the model list, which a dry run also reads)."""
    load_env()
    key = os.environ.get("OPENROUTER_API_KEY") if auth else None
    headers = {"Content-Type": "application/json", "X-Title": "MatchSpace image AI test"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(API + path, data=None if payload is None else json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def cost_of(usage, pricing):
    """(cost in USD, source). OpenRouter states the cost in usage.cost; if it is missing, estimate it from token counts and price list."""
    usage = usage or {}
    if usage.get("cost") is not None:
        return float(usage["cost"]), "openrouter"
    try:
        est = (usage.get("prompt_tokens") or 0) * float(pricing.get("prompt") or 0) + (usage.get("completion_tokens") or 0) * float(pricing.get("completion") or 0)
        return est, "estimated"
    except (TypeError, ValueError):
        return 0.0, "unknown"


def ledger(folder, **entry):
    """Record every paid call in costs.jsonl (persists across runs and restarted reports)."""
    entry["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(Path(folder) / "costs.jsonl", "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def data_url(path, height=None):
    img = cv2.imread(str(path))
    if height and img.shape[0] != height:
        img = cv2.resize(img, (round(img.shape[1] * height / img.shape[0]), height), interpolation=cv2.INTER_LANCZOS4)
    ok, buf = cv2.imencode(".png", img)
    return "data:image/png;base64," + base64.b64encode(buf).decode()


def image_models():
    out = []
    for m in request("/models?output_modalities=image", auth=False)["data"]:
        a = m.get("architecture", {})
        if "image" in (a.get("input_modalities") or []):
            out.append(m)
    return out


def generate_image(model_info, prompt, url, extra_urls=(), aspect="3:4"):
    """Get an image from an OpenRouter model: (PNG bytes, answer with usage). Models with text output via chat/completions, pure image models via /images.
    Raises ApiError (HTTP error with response text) or NoImage (answer without a usable image)."""
    model = model_info["id"]
    outputs = model_info["architecture"].get("output_modalities") or ["image"]
    payload = {"model": model, "modalities": ["image", "text"] if "text" in outputs else ["image"], "usage": {"include": True},
               "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}] + [{"type": "image_url", "image_url": {"url": u}} for u in (url, *extra_urls)]}]}
    if model.startswith("google/"):
        payload["image_config"] = {"aspect_ratio": aspect}
    try:
        resp = request("/chat/completions", payload)
    except urllib.error.HTTPError as err:
        body = err.read().decode()
        if err.code != 404 or "/api/v1/images" not in body:
            raise ApiError(err.code, body) from err
        # pure image models: own endpoint (POST /api/v1/images) with reference image in input_references
        try:
            resp = request("/images", {"model": model, "prompt": prompt, "aspect_ratio": aspect, "response_format": "b64_json",
                                       "input_references": [{"type": "image_url", "image_url": {"url": u}} for u in (url, *extra_urls)]})
        except urllib.error.HTTPError as err2:
            raise ApiError(err2.code, err2.read().decode()) from err2
    try:
        return image_bytes(image_url_of(resp)), resp
    except (LookupError, TypeError, ValueError, OSError) as err:   # from here on the call has been answered and may have been charged
        raise NoImage(str(err), resp) from err


def image_url_of(resp):
    """The data: or https: URL of the image in an answer of /chat/completions or /images; LookupError if there is none."""
    if "choices" not in resp:
        item = resp["data"][0]
        return "data:image/png;base64," + item["b64_json"] if item.get("b64_json") else item["url"]
    msg = resp["choices"][0]["message"]
    imgs = msg.get("images") or [p for p in (msg.get("content") or []) if isinstance(p, dict) and p.get("type") in ("image_url", "output_image")]
    if not imgs:
        raise LookupError("no image data in the answer: " + json.dumps(msg)[:200])
    return imgs[0]["image_url"]["url"] if "image_url" in imgs[0] else imgs[0]["url"]


def image_bytes(url):
    """The image behind the URL of an answer. Only data: and https: are followed, and the bytes must decode as an image (ValueError otherwise),
    so an error page or a cut-off file is never stored as a result."""
    if url.startswith("data:"):
        raw = base64.b64decode(url.split(",", 1)[1])
    elif url.startswith("https://"):
        with urllib.request.urlopen(url, timeout=120) as r:
            raw = r.read()
    else:
        raise ValueError(f"image URL is neither data: nor https: ({url[:40]})")
    if cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) is None:
        raise ValueError("the image data of the answer cannot be decoded")
    return raw


def paid_image(folder, case_id, model_info, prompt, url, extra_urls=(), aspect="3:4", kind="image", estimate=0.0):
    """One image call, booked in costs.jsonl whatever comes back, so the cost limit of the caller sees every charged call.
    An answer without a usable image is booked with the cost it reports; no answer in time, or an unreadable one, with estimate (USD),
    because the image may have been generated. Refusals and connection errors cost nothing and are not booked."""
    began = time.time()
    pricing = model_info.get("pricing")
    try:
        raw, resp = generate_image(model_info, prompt, url, extra_urls, aspect)
        paid = Paid(raw, *cost_of(resp.get("usage"), pricing), usage=resp.get("usage"))
    except NoImage as err:
        paid = Paid(None, *cost_of(err.response.get("usage"), pricing), error=f"Answer without a usable image: {err}"[:300])
    except ApiError as err:
        return Paid(None, 0.0, "", str(err)[:300], retry=err.code not in (400, 401, 402, 403, 404))   # rejection/account: a retry on the same model is no use
    except (TimeoutError, ValueError) as err:
        paid = Paid(None, estimate, "estimated", f"no readable answer: {err}"[:300])
    except OSError as err:
        return Paid(None, 0.0, "", str(err)[:300], retry=True)
    ledger(folder, kind=kind, case=case_id, model=model_info["id"], cost=paid.cost, source=paid.source, ok=paid.raw is not None, seconds=round(time.time() - began, 1))
    return paid
