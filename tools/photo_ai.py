#!/usr/bin/env python3
"""Generate sharp views (back, front, side) with an image AI from the video crops per player (tools/photo_candidates.py).

The model comes from the comparison in tools/photo_ai_bench.py (default: GPT Image 2.5 "sunburst", fallback: Meta Muse). The prompt is built from facts,
not guessed: shirt number from the player ID, shirt colours and back lettering per team from teams.json (enter once per club, also what is on the front of the shirt: `front`), hair,
skin tone and build from the crop. Results are cached per player, view, model and input: only new work costs money, a second run costs nothing.

Usage (key OPENROUTER_API_KEY from the environment or .env in the project folder):
    python tools/photo_ai.py plan   CANDIDATES TEAMS.json                       # number of images and cost, without a call
    python tools/photo_ai.py run    CANDIDATES TEAMS.json --output FOLDER       # generate (default: all four views)
        [--views back,front,left,right] [--players own-6 ...] [--model M] [--fallback M] [--max-cost 3.0] [--dry-run]
CANDIDATES is the folder from photo_candidates.py (index.json, PLAYER/VIEW.png).
Writes FOLDER/PLAYER/VIEW.png, FOLDER/index.json (model, cost, prompt checksum, input) and FOLDER/costs.jsonl.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
import image_api as api  # noqa: E402
import photo_ai_bench as bench  # noqa: E402

MODEL = "openai/gpt-image-2.5-sunburst"
FALLBACK = "meta/muse-image"
VIEWS = ("back", "front", "left", "right")
MAX_COST = 3.0
ALL_VIEWS = ("back", "front", "left", "right")
SIDES = ("left", "right")
REF_ORDER = {"back": ("front", "left", "right"), "front": ("back", "left", "right"),
             "left": ("front", "back", "right"), "right": ("front", "back", "left")}   # which finished views serve as input for a missing one
VIEW_NAME = {"back": "from behind", "front": "from the front", "left": "from his left side", "right": "from his right side"}
BENCH_LEDGER = Path(__file__).resolve().parent.parent / "data/work/ai-bench/costs.jsonl"
SPREAD = 1.25          # surcharge for retries after errors/rejection in the estimate


def price_stats(model, known=None):
    """(avg, min, max) USD per image from the paid runs of the comparison; without data from the OpenRouter price list, otherwise None."""
    costs = []
    if BENCH_LEDGER.exists():
        for line in BENCH_LEDGER.read_text().splitlines():
            try:
                e = json.loads(line)
            except ValueError:   # a line cut off by an interrupted run
                continue
            # only calls that gave an image and whose cost the service reported: failed and unknown ones would pull the average down
            if e.get("kind") == "image" and e.get("model") == model and e.get("ok", True) and e.get("source") == "openrouter":
                costs.append(e["cost"])
    if costs:
        return sum(costs) / len(costs), min(costs), max(costs)
    price = float(((known or {}).get(model, {}).get("pricing") or {}).get("image") or 0)
    return (price, price, price) if price else None


def number_of(player):
    digits = "".join(c for c in player.split("-")[-1] if c.isdigit())
    return digits if 0 < len(digits) <= 2 else "?"   # IDs from 1000 on are not shirt numbers


def kit_of(teams, entry):
    """The kit description of a candidate: a goalkeeper's own (entry "kit", e.g. own-gk) when teams.json has it, otherwise his team's."""
    return teams.get(entry.get("kit")) or teams.get(entry["team"])


def case_of(player, entry, view, cand_dir):
    """The facts of one job. A broadcast entry (tools/broadcast_candidates.py) may carry the number and back name read from its close-ups and
    a close-up face; a panorama entry gives only the number of the player ID."""
    case = {"id": f"{player}-{view}", "player": player, "team": entry["team"], "view": view, "number": number_of(player)}
    if entry.get("source") == "broadcast":
        case["source"] = "broadcast"
        if entry.get("number") is not None:
            case["number"] = str(entry["number"])
        if entry.get("backName"):
            case["backName"] = entry["backName"]
        face = (entry.get("closeup") or {}).get("face")
        if view != "back" and face and (Path(cand_dir) / player / face).exists():
            case["face"] = True
    return case


def closeup_refs(cand_dir, player, entry, view):
    """Close-up crops (feature 032) that go with a view as extra input: the face for every view but the back, the back print for the back."""
    names = entry.get("closeup") or {}
    want = ["back"] if view == "back" else ["face"]
    return [(kind, Path(cand_dir) / player / names[kind]) for kind in want if names.get(kind) and (Path(cand_dir) / player / names[kind]).exists()]


def with_closeups(prompt, refs, extra, first=None):
    """Appends the close-up crops to the input images and says in the prompt what they are; image numbers continue after the others."""
    if not extra:
        return prompt, refs
    n = (first or len(refs) + 2) - 1
    what = {"face": "a sharp close-up photograph of the same player's face from the broadcast: the face, hair and skin tone of the result must be exactly this person's",
            "back": "a sharp close-up of the same player's back from the broadcast: number, name lettering, font and kit must match it exactly"}
    prompt += "\n" + " ".join(f"Image {n + i + 1} is {what[kind]}." for i, (kind, _) in enumerate(extra))
    return prompt, list(refs) + [path for _, path in extra]


def jobs(cand_dir, teams, views, only, folder=None):
    """All (player, view) jobs for which a crop exists, with prompt and checksum."""
    index = json.loads((Path(cand_dir) / "index.json").read_text())
    out = []
    for player, entry in index.items():
        if only and player not in only:
            continue
        team = kit_of(teams, entry)
        for v in views:
            src = Path(cand_dir) / player / f"{v}.png"
            if v not in entry["views"] or not src.exists():
                continue
            if team is None:
                sys.exit(f"Team {entry['team']!r} is missing in teams.json (shirt, shorts, socks, backText, extra, front).")
            case = case_of(player, entry, v, cand_dir)
            prompt = bench.prompt_for(case, team)
            # front view: the generated back view of the same player as a second image, sides: front and back view, so that hair, face and build match
            refs = []
            if folder and v == "front":
                refs = [Path(folder) / player / "back.png"]
            elif folder and v in SIDES and {"back", "front"} & set(entry["views"]):   # else back and front are generated from this side, not the other way round
                refs = [Path(folder) / player / "front.png", Path(folder) / player / "back.png"]
            refs = [r for r in refs if r.exists()]
            extra = closeup_refs(cand_dir, player, entry, v)
            if v == "front" and refs:
                prompt += ("\nImage 2 shows the same player from behind (already finished): his hair colour, hairstyle, hair length, skin tone, build and kit must match it exactly; "
                           "image 1 is the reference for the face and the front.")
            elif v in ("left", "right") and refs:
                names = {"front.png": "from the front", "back.png": "from behind"}
                prompt += "\n" + " ".join(f"Image {i + 2} shows the same player {names[r.name]} (already finished)." for i, r in enumerate(refs)) + \
                          " His face, hair colour, hairstyle, hair length, skin tone, build and kit must match them exactly; image 1 is only the reference for the side."
            prompt, refs = with_closeups(prompt, refs, extra)
            digest = hashlib.sha256(prompt.encode() + src.read_bytes() + b"".join(r.read_bytes() for r in refs)).hexdigest()[:16]
            out.append({"case": case, "prompt": prompt, "src": src, "refs": refs, "digest": digest})
    return out


def fill_jobs(cand_dir, teams, views, only, folder, stage):
    """Generate views for which there is no video crop from the finished views of the same player (instead of filling them from the video).
    stage "front_back": missing back/front; stage "side": left, if both sides are missing (the other side is mirrored, see mirror_sides)."""
    index = json.loads((Path(cand_dir) / "index.json").read_text())
    out = []
    for player, entry in index.items():
        if only and player not in only:
            continue
        have = {v for v in ALL_VIEWS if (Path(folder) / player / f"{v}.png").exists()}
        if not have:
            continue
        team = kit_of(teams, entry)
        for v in views:
            if v in entry["views"] or v in have:
                continue
            if stage == "front_back" and v not in ("back", "front"):
                continue
            if stage == "side" and (v != "left" or any(sd in have for sd in SIDES)):
                continue
            refs = [Path(folder) / player / f"{r}.png" for r in REF_ORDER[v] if r in have]
            if not refs or team is None:
                continue
            case = case_of(player, entry, v, cand_dir)
            prompt = bench.prompt_for(case, team, crop=False)
            prompt += "\n" + " ".join(f"Image {i + 1} shows the same player {VIEW_NAME[r.stem]}." for i, r in enumerate(refs))
            prompt, refs = with_closeups(prompt, refs, closeup_refs(cand_dir, player, entry, v), first=len(refs) + 1)
            digest = hashlib.sha256(prompt.encode() + b"".join(r.read_bytes() for r in refs)).hexdigest()[:16]
            out.append({"case": case, "prompt": prompt, "src": None, "refs": refs, "digest": digest})
    return out


def mirror_sides(folder, views, only=None):
    """If exactly one side of a player is missing, it is the mirrored image of the other (free, same person); it follows when the other is generated again. Returns the mirrored files."""
    folder = Path(folder)
    index_path = folder / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    done = []
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        if only and d.name not in only:
            continue
        for src, dst in (("left", "right"), ("right", "left")):
            a, b = d / f"{src}.png", d / f"{dst}.png"
            if dst not in views or not a.exists():
                continue
            digest = "mirror:" + hashlib.sha256(a.read_bytes()).hexdigest()[:16]
            entry = index.get(d.name, {}).get(dst) or {}
            if not b.exists() or (entry.get("model") == "mirrored" and entry.get("digest") != digest):   # missing, or mirrored from an older image
                atomic_write.write_bytes(b, cv2.imencode(".png", cv2.flip(cv2.imread(str(a)), 1))[1].tobytes())
                index.setdefault(d.name, {})[dst] = {"ok": True, "model": "mirrored", "cost": 0.0, "digest": digest, "mirrored_from": src}
                done.append(str(b))
    atomic_write.write_json(index_path, index, indent=1, ensure_ascii=False)
    return done


def fill_estimate(cand_dir, views, only, folder):
    """How many views without a crop have to be generated from other views (not counting the mirrored ones) and how many are mirrored."""
    index = json.loads((Path(cand_dir) / "index.json").read_text())
    gen = mirror = 0
    for player, entry in index.items():
        if (only and player not in only) or not entry["views"]:
            continue
        crops = set(entry["views"])
        gen += sum(1 for v in ("back", "front") if v in views and v not in crops and not (Path(folder) / player / f"{v}.png").exists())
        sides = [v for v in SIDES if v in views]
        have_side = [v for v in sides if v in crops or (Path(folder) / player / f"{v}.png").exists()]
        if len(sides) == 2 and not have_side:
            gen += 1
            mirror += 1
        elif len(sides) == 2 and len(have_side) == 1:
            mirror += 1
    return gen, mirror


def cached(index, job, models, folder):
    e = index.get(job["case"]["player"], {}).get(job["case"]["view"])
    if isinstance(models, str):
        models = (models,)
    return bool(e and e.get("ok") and e.get("digest") == job["digest"] and e.get("model") in models and (folder / job["case"]["player"] / f"{job['case']['view']}.png").exists())


def cmd_plan(a, jobs_=None):
    teams = json.loads(Path(a.teams).read_text())
    views = tuple(a.views.split(","))
    folder = Path(getattr(a, "output", None) or "/nonexistent")
    todo = jobs(a.candidates, teams, views, set(a.players or []), folder)
    index = json.loads((folder / "index.json").read_text()) if (folder / "index.json").exists() else {}
    models = tuple(m for m in (a.model, a.fallback) if m)
    new = [j for j in todo if not cached(index, j, models, folder)]
    players = sorted({j["case"]["player"] for j in todo})
    stats = price_stats(a.model)
    if not stats:   # no comparison run available: OpenRouter price list (freely accessible)
        try:
            stats = price_stats(a.model, {m["id"]: m for m in api.image_models()})
        except (OSError, ValueError, LookupError) as err:   # no connection or an unexpected answer: the plan still stands, only without a price
            print(f"Price list not available: {err}")
            stats = None
    print(f"{len(players)} players with a crop, {len(todo)} views ({', '.join(views)}), of which already present {len(todo) - len(new)}, new {len(new)}.")
    for t, v in sorted({(j['case']['team'], j['case']['view']) for j in todo}):
        print(f"  {t:9s} {v:7s} {sum(1 for j in todo if j['case']['team'] == t and j['case']['view'] == v)} images")
    gen, mirror = fill_estimate(a.candidates, views, set(a.players or []), folder)
    if stats:
        avg, lo, hi = stats
        paid = len(new) + gen   # views generated from the player's other views cost the same as views from a crop
        print(f"Price {a.model}: avg {avg:.3f}, {lo:.3f}–{hi:.3f} USD per image (from the comparison). New: avg {paid * avg * SPREAD:.2f} USD (with {int((SPREAD - 1) * 100)} % surcharge for retries), "
              f"upper limit {max(paid * hi, paid * avg * SPREAD):.2f} USD.")
    else:
        print(f"No price known for {a.model} (python tools/photo_ai_bench.py models).")
    if gen or mirror:
        print(f"Without a crop: {gen} views are generated from the other views of the same player, {mirror} sides mirrored (free).")
    return new, gen


def mirror_needed(a):
    gen, mirror = fill_estimate(a.candidates, tuple(a.views.split(",")), set(a.players or []), a.output)
    return bool(mirror)


def cmd_run(a):
    new, gen = cmd_plan(a)
    for name, team in json.loads(Path(a.teams).read_text()).items():
        if team.get("test"):
            print(f"Note: team {name!r} has test=true, its back lettering is invented (for experiments only).")
    if a.dry_run or (not new and not gen and not mirror_needed(a)):
        return
    folder = Path(a.output)
    folder.mkdir(parents=True, exist_ok=True)
    teams = json.loads(Path(a.teams).read_text())
    index_path = folder / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    known = {m["id"]: m for m in api.image_models()}
    models = [a.model] + ([a.fallback] if a.fallback else [])
    cache_models = tuple(models)
    missing = [m for m in models if m not in known]
    if missing:
        sys.exit(f"Unknown to OpenRouter: {missing}")
    spent = 0.0
    estimates = {m: (price_stats(m, known) or (0.0, 0.0, 0.0))[2] for m in models}   # charged against the limit when a call's outcome stays unknown

    def run(batch):
        nonlocal spent
        for job in batch:
            case, player, view = job["case"], job["case"]["player"], job["case"]["view"]
            if spent >= a.max_cost:
                print(f"Cost limit reached ({spent:.2f} of {a.max_cost:.2f} USD), stopped. Start again (only what is missing is generated) or raise --max-cost.")
                break
            inputs = ([job["src"]] if job["src"] else []) + list(job["refs"])
            url = api.data_url(inputs[0], api.INPUT_HEIGHT)
            refs = [api.data_url(r, api.INPUT_HEIGHT) for r in inputs[1:]]
            result = None
            for model in models:
                for attempt in range(2):
                    if spent >= a.max_cost:   # the limit holds before every single call, also the second try and the second model
                        break
                    paid = api.paid_image(folder, case["id"], known[model], job["prompt"], url, refs, estimate=estimates[model])
                    spent += paid.cost
                    if paid.raw is not None:
                        out = folder / player / f"{view}.png"
                        out.parent.mkdir(parents=True, exist_ok=True)
                        atomic_write.write_bytes(out, paid.raw)
                        result = {"ok": True, "model": model, "cost": paid.cost, "digest": job["digest"], "input": str(inputs[0]), "from_crop": bool(job["src"]), "team": case["team"], "number": case["number"]}
                        break
                    result = {"ok": False, "error": paid.error}
                    if not paid.retry:
                        break
                    time.sleep(5)
                if result["ok"]:
                    break
                print(f"{case['id']}: {model} failed ({result['error'][:100]})", flush=True)
                if spent >= a.max_cost:
                    break
            index.setdefault(player, {})[view] = result
            atomic_write.write_json(index_path, index, indent=1, ensure_ascii=False)
            if result["ok"]:
                print(f"{case['id']}: {result['model']} ${result['cost']:.4f} (total ${spent:.3f})", flush=True)
    # in stages, each sees the finished images of the previous one: back, front (gets the back), then generate views without a crop from the existing ones,
    # then the sides (get front and back), generate the missing side from the other or mirror it
    views = tuple(a.views.split(","))
    only = set(a.players or [])

    def crop_stage(stage):
        nonlocal index
        index = json.loads(index_path.read_text()) if index_path.exists() else index
        run([j for j in jobs(a.candidates, teams, views, only, folder) if j["case"]["view"] in stage and not cached(index, j, cache_models, folder)])

    def fill_stage(stage):
        nonlocal index
        index = json.loads(index_path.read_text()) if index_path.exists() else index
        run([j for j in fill_jobs(a.candidates, teams, views, only, folder, stage) if not cached(index, j, cache_models, folder)])

    crop_stage(("back",))
    crop_stage(("front",))
    fill_stage("front_back")
    crop_stage(("left", "right"))
    fill_stage("front_back")   # players with a crop from the side only: now there is a view to generate from
    fill_stage("side")
    index = json.loads(index_path.read_text()) if index_path.exists() else index
    mirrored = mirror_sides(folder, views, only)
    if mirrored:
        print(f"{len(mirrored)} sides mirrored (free).")
    print(f"-> {folder} (cost of this run ${spent:.3f})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("plan", cmd_plan), ("run", cmd_run)):
        p = sub.add_parser(name)
        p.add_argument("candidates")
        p.add_argument("teams")
        p.add_argument("--output")
        p.add_argument("--views", default=",".join(VIEWS))
        p.add_argument("--players", nargs="*")
        p.add_argument("--model", default=MODEL)
        p.add_argument("--fallback", default=FALLBACK, help="second model if the first rejects or fails; empty = none")
        p.add_argument("--max-cost", type=float, default=MAX_COST)
        p.add_argument("--dry-run", action="store_true")
        p.set_defaults(fn=fn)
    a = ap.parse_args()
    if a.cmd == "plan" and not a.output:
        a.output = None
    a.fn(a)
