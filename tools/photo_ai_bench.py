#!/usr/bin/env python3
"""Which image AI is suited to turn a small video crop of a player into a sharp view (back, front, side)?

The same crops and the same text go to many models via OpenRouter. Then a language model with image understanding judges (number and
lettering right? right view? whole body? shirt colours? face and hair as in the crop? artefacts?), and a report (HTML) puts all
results side by side. In the report you can award stars yourself (browser storage); the ranking is computed from judgement, stars and cost.

Procedure (key OPENROUTER_API_KEY from the environment or from the file .env in the project folder, which is not checked in; never in the chat):
    python tools/photo_ai_bench.py models                        # list image models with image input (no key needed)
    python tools/photo_ai_bench.py prepare FOLDER --candidates FOLDER --cases own-6:back,opponent-7:front [--custom IMAGE:PLAYER:VIEW[:REFERENCE]]
    python tools/photo_ai_bench.py run FOLDER --models a/b,c/d [--dry-run]   # --dry-run: only prompts and sizes, no call
    python tools/photo_ai_bench.py judge FOLDER [--judge MODEL]
    python tools/photo_ai_bench.py costs FOLDER                  # cost per model, per case and in total (also from costs.jsonl)
    python tools/photo_ai_bench.py report FOLDER                 # FOLDER/report.html

FOLDER contains teams.json (per team: shirt, shorts, socks, backText, extra, optional front = description of the shirt front), cases.json, inputs, results, results.json, judge.json.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

API = "https://openrouter.ai/api/v1"
DEFAULT_MODELS = [
    "google/gemini-nano-banana-2.1",        # Nano Banana
    "openai/gpt-image-2.5-sunburst",        # GPT Image 2.5 (two variants at OpenRouter)
    "openai/gpt-image-2.5-flare",
    "meta/muse-image",                      # Meta Muse
    "black-forest-labs/flux-3-image",       # FLUX 3
    "x-ai/grok-imagine-image-2.0",          # Grok Imagine 2.0
]
MAX_COST_USD = 5.0                          # run aborts when the cost of this run exceeds this limit (--max-cost)
JUDGE = "anthropic/claude-sonnet-5.5"
INPUT_HEIGHT = 768   # crops are enlarged to this height for all models alike (Lanczos), so that small images are not rejected
POSE_EN = {"back": "stands perfectly upright and square to the camera, facing directly away from it: exact back view, shoulders, hips and head all squared to the camera and not turned, weight evenly on both feet, like a standardised reference photo.",
           "front": "stands perfectly upright and square to the camera, facing directly toward it: exact front view, shoulders, hips and head squared to the camera and not turned, weight evenly on both feet, like a standardised reference photo.",
           "left": "stands perfectly upright in an exact side view, his left side toward the camera, facing toward the left edge of the image, head and body in the same plane, like a standardised reference photo.",
           "right": "stands perfectly upright in an exact side view, his right side toward the camera, facing toward the right edge of the image, head and body in the same plane, like a standardised reference photo."}
VIEW_EN = {"back": "from directly behind (back view)", "front": "from directly in front (front view, face visible)",
           "left": "from his left side (left profile)", "right": "from his right side (right profile)"}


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


def prompt_for(case, team, crop=True):
    """Prompt (English, image models understand it best) from the facts of the case. crop=False: no video crop of this view, the input images are finished views of the same player."""
    lines = []
    shot = (f"Create a sharp, photorealistic, full-body photograph of exactly this player, seen {VIEW_EN[case['view']]}, "
            f"standing upright and relaxed, arms hanging down at the sides, feet shoulder-width apart, on short-mown grass, "
            f"neutral overcast daylight, portrait orientation 3:4, the whole body from head to boots fully inside the frame, no other people.")
    if crop:
        lines.append("The input is a small, blurry, low-resolution crop from a sports-camera video of one youth football player. " + shot)
        lines.append("Take only the identity and the kit from the crop: hair colour and hairstyle, skin tone, build, kit. Ignore the pose, the motion, the head and body turn and the camera angle of the crop; "
                     "he may be running or turned there, but in the result he " + POSE_EN[case["view"]] + " Do not invent a different person.")
    else:
        lines.append("The input images are finished photographs of one youth football player seen from other sides. " + shot)
        lines.append("Keep exactly his identity and kit from the input images: hair colour and hairstyle, hair length, skin tone, build, kit. In the result he " + POSE_EN[case["view"]] + " Do not invent a different person.")
    kit = f"Kit: {team['shirt']} short-sleeved shirt"
    if team.get("extra"):
        kit += f" ({team['extra']})"
    kit += f", {team['shorts']} shorts, {team['socks']} socks."
    lines.append(kit)
    if case["view"] == "back":
        text = "; ".join(team.get("backText") or [])
        if case["number"] == "?" and not text:
            lines.append("The back of the shirt is completely plain: no number, no name, no text, no logo, no print of any kind. Do not add any lettering or digits, even if you think the shirt should have some.")
        else:
            number = f"the player number \"{case['number']}\" in large block digits" if case["number"] != "?" else "no player number (the back has no digits at all)"
            lines.append(f"The back of the shirt carries this print and nothing else: {number}" +
                         (f", and above it, in a smaller size, the text \"{text}\" in white letters, spelled and capitalised exactly as written (keep upper and lower case)" if text else "") + ". Render every character exactly as given, legible and straight; do not add other logos, names or text.")
    elif case["view"] == "front":
        if crop:
            lines.append("Show the face clearly and sharply with the same features as in the crop; no sunglasses, no cap.")
        else:
            lines.append("His face is not visible in the input images: give him a natural, plausible face that fits his skin tone, hair and age; show it clearly and sharply; no sunglasses, no cap.")
        front = team.get("front") or "completely plain: no player number, no text, no sponsor, no logo; at most a tiny club crest on the left chest"
        lines.append(f"The front of the shirt is {front}. Do not print any number or lettering on the front unless stated here.")
    else:
        lines.append("Show a clean profile of head, hair and body.")
    lines.append("Output only the image.")
    return "\n".join(lines)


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


def cmd_models(a):
    for m in sorted(image_models(), key=lambda m: m["id"]):
        p = m.get("pricing", {})
        print(f"{m['id']:48s} image output {p.get('image') or '-':>8}  token output {p.get('completion') or '-'}")


def cmd_prepare(a):
    folder = Path(a.folder)
    (folder / "inputs").mkdir(parents=True, exist_ok=True)
    teams_path = folder / "teams.json"
    if not teams_path.exists():
        teams_path.write_text(json.dumps({
            "opponent": {"shirt": "green", "shorts": "white", "socks": "white", "backText": ["SV Sampletown"], "extra": "black long undershirt sleeves", "test": True},
            "own": {"shirt": "red", "shorts": "red", "socks": "red", "backText": ["FC Example"], "extra": "black long undershirt sleeves", "test": True}}, indent=1))
        print(f"-> {teams_path} (placeholder, please check; texts with test=true are invented and only serve the lettering comparison)")
    index = json.loads((Path(a.candidates) / "index.json").read_text()) if a.candidates else {}
    cases = []
    for item in [x for x in (a.cases or "").split(",") if x]:
        player, view = item.split(":")
        src = Path(a.candidates) / player / f"{view}.png"
        team = index[player]["team"]
        number = "".join(c for c in player.split("-")[-1] if c.isdigit())
        cases.append({"id": f"{player}-{view}", "player": player, "team": team, "view": view, "number": number if len(number) <= 2 else "?", "input": str(src)})
    for item in a.custom or []:
        parts = item.split(":")
        src, player, view = parts[:3]
        team = player.split("-")[0]
        number = player.split("-")[-1]
        cases.append({"id": f"{player}-{view}-manual", "player": player, "team": team, "view": view, "number": number, "input": src, "reference": parts[3] if len(parts) > 3 else None})
    for c in cases:
        dst = folder / "inputs" / f"{c['id']}.png"
        cv2.imwrite(str(dst), cv2.imread(c["input"]))
        c["input"] = f"inputs/{c['id']}.png"
        if c.get("reference"):
            ref = folder / "inputs" / f"{c['id']}-reference.png"
            cv2.imwrite(str(ref), cv2.imread(c["reference"]))
            c["reference"] = f"inputs/{c['id']}-reference.png"
    (folder / "cases.json").write_text(json.dumps(cases, indent=1, ensure_ascii=False))
    print(f"-> {len(cases)} cases in {folder / 'cases.json'}")


def cmd_run(a):
    folder = Path(a.folder)
    cases = json.loads((folder / "cases.json").read_text())
    if a.cases:
        cases = [c for c in cases if c["id"] in a.cases.split(",")]
    teams = json.loads((folder / "teams.json").read_text())
    models = a.models.split(",") if a.models else DEFAULT_MODELS
    known = {m["id"]: m for m in image_models()}
    missing = [m for m in models if m not in known]
    if missing:
        sys.exit(f"Unknown to OpenRouter (python tools/photo_ai_bench.py models): {missing}")
    results_path = folder / "results.json"
    results = json.loads(results_path.read_text()) if results_path.exists() else {}
    spent = 0.0
    for case in cases:
        prompt = prompt_for(case, teams[case["team"]])
        (folder / f"{case['id']}.prompt.txt").write_text(prompt)
        url = data_url(folder / case["input"], INPUT_HEIGHT)
        digest = hashlib.sha256(prompt.encode() + (folder / case["input"]).read_bytes()).hexdigest()[:16]
        for model in models:
            key = f"{case['id']}|{model}"
            out = folder / "results" / case["id"] / (model.replace("/", "__") + ".png")
            old = results.get(key) or {}
            if old.get("ok") and out.exists() and old.get("digest", digest) == digest:   # results from before the digest existed stay valid
                continue
            if a.dry_run:
                print(f"[dry-run] {key}: call to {model}")
                continue
            began = time.time()
            entry = None
            for attempt in range(3):
                if spent >= a.max_cost:
                    break
                paid = paid_image(folder, case["id"], known[model], prompt, url, estimate=float((known[model].get("pricing") or {}).get("image") or 0))
                spent += paid.cost
                if paid.raw is not None:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(paid.raw)
                    entry = {"ok": True, "seconds": round(time.time() - began, 1), "cost": paid.cost, "cost_source": paid.source, "usage": paid.usage,
                             "file": str(out.relative_to(folder)), "digest": digest}
                    break
                entry = {"ok": False, "error": paid.error}
                if not paid.retry:
                    break
                time.sleep(5)
            if entry is None:
                print(f"Cost limit reached ({spent:.2f} of {a.max_cost:.2f} USD), run stopped. Raise it with --max-cost and start again.")
                return
            results[key] = entry
            results_path.write_text(json.dumps(results, indent=1, ensure_ascii=False))
            print(f"{key}: {'ok ' + str(entry['seconds']) + ' s, cost $' + format(entry['cost'], '.4f') + ' (' + entry['cost_source'] + '), total of this run $' + format(spent, '.3f') if entry['ok'] else entry['error'][:120]}", flush=True)


JUDGE_PROMPT = """You judge an AI-generated image against the task and facts below. Image 1 is the small crop that was given to the AI. Image 2 is the AI result.
Task: a sharp, photorealistic full-body photo of the SAME youth football player in image 1, seen {view}, standing upright, arms down.
Facts: shirt {shirt}, shorts {shorts}, socks {socks}. Player number {number}. Required shirt-back print: text "{text}" above the number (only if view is from behind).
Answer with JSON only, no other text, with these keys:
 "view_correct": true/false (is the player seen from the requested side?),
 "full_body": true/false (head to boots inside the frame),
 "number_read": string (the number you can read on the shirt back, "" if not visible),
 "text_read": string (the text above the number, "" if none),
 "number_correct": true/false, "text_correct": true/false (exact spelling),
 "kit_colours_ok": 1-5 (shirt, shorts, socks match the facts),
 "identity": 1-5 (hair, skin tone, build look like the person in image 1),
 "photoreal": 1-5 (looks like a real photograph, no plastic skin or distortions),
 "artifacts": 1-5 (5 = none: no extra limbs, melted hands, garbled logos, extra people),
 "note": short English sentence on the main flaw."""


def cmd_judge(a):
    folder = Path(a.folder)
    cases = {c["id"]: c for c in json.loads((folder / "cases.json").read_text())}
    teams = json.loads((folder / "teams.json").read_text())
    results = json.loads((folder / "results.json").read_text())
    judge_path = folder / "judge.json"
    judged = json.loads(judge_path.read_text()) if judge_path.exists() else {}
    for key, res in results.items():
        if not res.get("ok") or (key in judged and "error" not in judged[key]):
            continue
        case_id, model = key.split("|")
        case = cases[case_id]
        team = teams[case["team"]]
        prompt = JUDGE_PROMPT.format(view=VIEW_EN[case["view"]], shirt=team["shirt"], shorts=team["shorts"], socks=team["socks"], number=case["number"], text="; ".join(team.get("backText") or []))
        payload = {"model": a.judge, "usage": {"include": True}, "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": data_url(folder / case["input"], INPUT_HEIGHT)}},
            {"type": "image_url", "image_url": {"url": data_url(folder / res["file"])}}]}]}
        try:
            resp = request("/chat/completions", payload)
            text = resp["choices"][0]["message"]["content"]
            judged[key] = json.loads(text[text.index("{"):text.rindex("}") + 1])
            jc, source = cost_of(resp.get("usage"), {})
            judged[key]["_cost"] = jc
            ledger(folder, kind="verdict", case=case_id, model=a.judge, judged=model, cost=jc, source=source)
        except (OSError, ValueError, LookupError, TypeError) as err:   # no connection, HTTP error, or an answer that is not the asked JSON
            judged[key] = {"error": str(err)[:200]}
        judge_path.write_text(json.dumps(judged, indent=1, ensure_ascii=False))
        print(key, judged[key].get("note", judged[key].get("error")), flush=True)


REPORT = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Image AI comparison</title><style>
:root{color-scheme:dark;--bg:#14181c;--fg:#e8eaed;--mu:#9aa3ad;--ln:#2b323a}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.4 system-ui,sans-serif;padding:16px}
h1,h2{margin:.2em 0}table{border-collapse:collapse}td,th{border:1px solid var(--ln);padding:4px 8px;text-align:left;vertical-align:top}th{color:var(--mu);font-weight:500}
.grid{display:flex;gap:10px;overflow-x:auto;padding-bottom:10px}.cell{flex:0 0 230px;border:1px solid var(--ln);border-radius:6px;padding:6px;background:#1a2026}.cell img{width:100%;border-radius:4px;background:#000}
.cell small{display:block;color:var(--mu)}.stars button{background:none;border:0;color:#556;font-size:18px;cursor:pointer;padding:0 1px}.stars button.on{color:#f2c200}
.ok{color:#6fcf97}.no{color:#eb5757}.w{display:inline-flex;gap:6px;align-items:center;margin-right:14px;color:var(--mu)}input[type=range]{width:90px}.scroll{overflow-x:auto}
</style></head><body><h1>Image AI comparison</h1>
<p style="color:var(--mu)">Adjust the weights, award stars in the images (stored in the browser and, with tools/bench_server.py, in stars.json). Ranking = weighted mean of the language model's verdict and your stars.</p>
<div id="weights"></div><h2>Ranking</h2><div class="scroll"><table id="rank"></table></div><div id="cases"></div>
<script>
const DATA = __DATA__;
const W = {number:3, text:2, view:1, body:1, colours:1.5, identity:2.5, photo:1.5, artefacts:1.5, stars:4};
const labels = {number:'Number correct', text:'Lettering correct', view:'View correct', body:'Whole body', colours:'Shirt colours', identity:'Appearance like the original', photo:'Photorealism', artefacts:'Without artefacts', stars:'My stars'};
const saved = JSON.parse(localStorage.getItem('ai-bench-weights')||'{}'); Object.assign(W, saved);
const stars = JSON.parse(localStorage.getItem('ai-bench-stars-'+DATA.id)||'{}');
function score(j, key){ if(!j||j.error) return null; const b=x=>x?1:0, n=x=>(x-1)/4;
  const parts={number:b(j.number_correct),text:b(j.text_correct),view:b(j.view_correct),body:b(j.full_body),colours:n(j.kit_colours_ok),identity:n(j.identity),photo:n(j.photoreal),artefacts:n(j.artifacts)};
  const st = stars[key]; if(st) parts.stars=(st-1)/4; return parts; }
function rank(){ const rows={}; for(const [key,res] of Object.entries(DATA.results)){ const [c,m]=key.split('|'); const p=score(DATA.judge[key],key); (rows[m]??={n:0,sum:0,cost:0,sec:0,ok:0,fail:0,sumw:0}); const r=rows[m];
    if(!res.ok){r.fail++;continue} r.ok++; r.cost+=res.cost||0; r.sec+=res.seconds||0; if(!p) continue; let s=0,sw=0; for(const k in W){ if(p[k]!==undefined){s+=W[k]*p[k];sw+=W[k]} } if(sw){r.sum+=s/sw;r.n++} }
  const list=Object.entries(rows).map(([m,r])=>({m,score:r.n?r.sum/r.n:0,n:r.n,cost:r.ok?r.cost/r.ok:0,sec:r.ok?r.sec/r.ok:0,okn:r.ok,fail:r.fail})).sort((a,b)=>b.score-a.score);
  document.getElementById('rank').innerHTML='<tr><th>#</th><th>Model</th><th>Points (0–100)</th><th>Images</th><th>Cost/image</th><th>Total cost</th><th>Seconds</th><th>Failed</th></tr>'+list.map((r,i)=>`<tr><td>${i+1}</td><td>${r.m}</td><td>${(r.score*100).toFixed(0)}</td><td>${r.n}</td><td>${r.cost?'$'+r.cost.toFixed(4):'–'}</td><td>${r.cost?'$'+(r.cost*r.okn).toFixed(3):'–'}</td><td>${r.sec.toFixed(0)}</td><td>${r.fail}</td></tr>`).join(''); }
function weights(){ const el=document.getElementById('weights'); el.innerHTML=Object.keys(W).map(k=>`<span class="w">${labels[k]} <input type="range" min="0" max="5" step="0.5" value="${W[k]}" data-k="${k}"> <b>${W[k]}</b></span>`).join('');
  el.querySelectorAll('input').forEach(i=>i.oninput=()=>{W[i.dataset.k]=Number(i.value);localStorage.setItem('ai-bench-weights',JSON.stringify(W));weights();rank();sync()}); }
function cases(){ const out=[]; for(const c of DATA.cases){ let h=`<h2>${c.id}</h2><div class="grid"><div class="cell"><img src="${c.input}"><small>Input (video crop)</small></div>`;
    if(c.reference) h+=`<div class="cell"><img src="${c.reference}"><small>Reference (by hand)</small></div>`;
    for(const m of DATA.models){ const key=c.id+'|'+m, res=DATA.results[key], j=DATA.judge[key]; if(!res){continue}
      if(!res.ok){h+=`<div class="cell"><small>${m}</small><small class="no">${(res.error||'').slice(0,160)}</small></div>`;continue}
      const t=(v,l)=>v===undefined?'':`<span class="${v?'ok':'no'}">${l}${v?' ✓':' ✗'}</span> `;
      const st=[1,2,3,4,5].map(n=>`<button data-k="${key}" data-n="${n}" class="${(stars[key]||0)>=n?'on':''}">★</button>`).join('');
      h+=`<div class="cell"><img src="${res.file}" loading="lazy"><small><b>${m}</b> · ${res.seconds}s ${res.cost?'· $'+res.cost.toFixed(3):''}</small>`+(j&&!j.error?`<small>${t(j.number_correct,'No.')}${t(j.text_correct,'Text')}${t(j.view_correct,'View')}${t(j.full_body,'Body')}</small><small>Colours ${j.kit_colours_ok} · Person ${j.identity} · Photo ${j.photoreal} · Errors ${j.artifacts}</small><small>${j.note||''}</small>`:'')+`<div class="stars">${st}</div></div>`; }
    out.push(h+'</div>'); }
  const el=document.getElementById('cases'); el.innerHTML=out.join('');
  el.querySelectorAll('.stars button').forEach(b=>b.onclick=()=>{const k=b.dataset.k,n=Number(b.dataset.n); stars[k]=(stars[k]===n?0:n); localStorage.setItem('ai-bench-stars-'+DATA.id,JSON.stringify(stars)); cases(); rank(); sync()}); }
function sync(){ fetch('/stars',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({stars,weights:W})}).catch(()=>{}); }
function show(){ weights(); rank(); cases(); }
show();
// What the server holds counts where this browser has nothing of its own; the page writes only after a change, so opening it can never empty stars.json.
fetch('stars.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{ if(!d) return;
  if(!Object.keys(stars).length && d.stars) Object.assign(stars, d.stars);
  if(!Object.keys(saved).length && d.weights) Object.assign(W, d.weights);
  show(); }).catch(()=>{});
</script></body></html>"""


def cmd_costs(a):
    folder = Path(a.folder)
    path = folder / "costs.jsonl"
    if not path.exists():
        sys.exit("No costs recorded yet (costs.jsonl is missing).")
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    by_model, by_case, judge_total = {}, {}, 0.0
    for r in rows:
        if r["kind"] == "verdict":
            judge_total += r["cost"]
            continue
        m = by_model.setdefault(r["model"], {"n": 0, "cost": 0.0, "sec": 0.0, "est": 0})
        m["n"] += 1
        m["cost"] += r["cost"]
        m["sec"] += r.get("seconds") or 0
        m["est"] += r["source"] != "openrouter"
        by_case[r["case"]] = by_case.get(r["case"], 0.0) + r["cost"]
    print(f"{'Model':44s} {'Images':>6s} {'Total USD':>10s} {'per image':>9s} {'Sec/image':>9s}")
    for model, m in sorted(by_model.items(), key=lambda kv: kv[1]["cost"] / max(kv[1]["n"], 1)):
        print(f"{model:44s} {m['n']:6d} {m['cost']:10.4f} {m['cost'] / m['n']:9.4f} {m['sec'] / m['n']:9.1f}" + ("  (partly estimated)" if m["est"] else ""))
    images = sum(m["cost"] for m in by_model.values())
    print(f"\nImages total ${images:.4f}, judgements ${judge_total:.4f}, total ${images + judge_total:.4f}")


def cmd_report(a):
    folder = Path(a.folder)
    cases = json.loads((folder / "cases.json").read_text())
    results = json.loads((folder / "results.json").read_text()) if (folder / "results.json").exists() else {}
    judge = json.loads((folder / "judge.json").read_text()) if (folder / "judge.json").exists() else {}
    models = sorted({k.split("|")[1] for k in results})
    data = {"id": folder.name, "cases": cases, "results": results, "judge": judge, "models": models}
    (folder / "report.html").write_text(REPORT.replace("__DATA__", json.dumps(data, ensure_ascii=False)))
    print(f"-> {folder / 'report.html'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("models")
    p = sub.add_parser("prepare")
    p.add_argument("folder")
    p.add_argument("--candidates")
    p.add_argument("--cases")
    p.add_argument("--custom", action="append")
    p = sub.add_parser("run")
    p.add_argument("folder")
    p.add_argument("--models")
    p.add_argument("--cases", help="only these cases (comma-separated IDs from cases.json)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--max-cost", type=float, default=MAX_COST_USD, dest="max_cost", help="abort when the cost of this run reaches this sum (USD)")
    p = sub.add_parser("judge")
    p.add_argument("folder")
    p.add_argument("--judge", default=JUDGE)
    p = sub.add_parser("costs")
    p.add_argument("folder")
    p = sub.add_parser("report")
    p.add_argument("folder")
    a = ap.parse_args()
    {"models": cmd_models, "prepare": cmd_prepare, "run": cmd_run, "judge": cmd_judge, "costs": cmd_costs, "report": cmd_report}[a.cmd](a)
