#!/usr/bin/env python3
"""Blind comparison of two renderings of the viewer (feature 030): the owner judges every visible change without knowing which side is which.

Usage (in the devShell, from the repository root):
    python tools/blind_compare.py build MANIFEST.json OUTPUT_DIR [--seed N]
    python tools/blind_compare.py serve OUTPUT_DIR [--port 8030]
    python tools/blind_compare.py reveal OUTPUT_DIR VERDICTS.json [--numbers NUMBERS.json]

`build` reads a manifest {"pairs": [{"change", "kind": "image"|"clip", "old", "new", "control"?}]} and writes OUTPUT_DIR/blind/ (index.html and neutral,
metadata-free files pNN-a / pNN-b, pairs in random order, the new rendering on side A about half the time) and OUTPUT_DIR/key.json (outside blind/).
A control pair holds two renderings of the same old build. `reveal` joins the exported verdicts with the key and, only then, reads the numbers file:
it writes OUTPUT_DIR/reveal.md. `serve` shows the page on 127.0.0.1 and saves the verdicts to OUTPUT_DIR/verdicts.json as they are given (the page also exports a file). Exit 2: malformed manifest; exit 1: refused reveal (a pair without a verdict). Everything shows minors: keep it
under data/work/ (git-ignored). Contract: specs/030-three-r187-upgrade/contracts/blind-compare.md. Tests: tests/test_blind_compare.py.
"""
import argparse
import functools
import http.server
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import threading
import uuid

import cv2

CHANGE_NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")   # what the change is called in the reveal (feature 031: any slug, e.g. "eyes", "skin")
ANSWERS = {"a", "b", "none"}


class ManifestError(Exception):
    pass


class RevealRefused(Exception):
    pass


def size_of(path: Path, kind: str) -> tuple:
    """(width, height) of an image or the first frame of a clip."""
    if kind == "image":
        img = cv2.imread(str(path))
        if img is None:
            raise ManifestError(f"cannot read the image {path}")
        return img.shape[1], img.shape[0]
    cap = cv2.VideoCapture(str(path))
    try:
        ok, frame = cap.read()
    finally:
        cap.release()
    if not ok:
        raise ManifestError(f"cannot read the clip {path}")
    return frame.shape[1], frame.shape[0]


def read_manifest(path: Path) -> list:
    try:
        pairs = json.loads(path.read_text())["pairs"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise ManifestError(f"cannot read the manifest {path}: {err}") from err
    if not isinstance(pairs, list) or not pairs:
        raise ManifestError("the manifest has no pairs")
    for i, p in enumerate(pairs):
        if (not isinstance(p, dict) or not isinstance(p.get("kind"), str) or p["kind"] not in ("image", "clip")
                or not isinstance(p.get("change"), str) or not CHANGE_NAME.fullmatch(p["change"])
                or not isinstance(p.get("old"), str) or not p["old"]
                or not isinstance(p.get("new"), str) or not p["new"]):
            raise ManifestError(f"pair {i}: needs kind (image|clip), change (a lower-case slug), old and new")
        for side in ("old", "new"):
            if not Path(p[side]).is_file():
                raise ManifestError(f"pair {i}: {p[side]} does not exist")
        if size_of(Path(p["old"]), p["kind"]) != size_of(Path(p["new"]), p["kind"]):
            raise ManifestError(f"pair {i}: the two sides differ in size")
        if p.get("name") is not None and (not isinstance(p["name"], str) or not p["name"]):
            raise ManifestError(f"pair {i}: name must be a nonempty string")
        if p.get("distance") is not None and (not isinstance(p["distance"], str) or not p["distance"]):
            raise ManifestError(f"pair {i}: distance must be a nonempty string")
    return pairs


def write_neutral(src: Path, dst: Path, kind: str) -> None:
    """Re-encodes into a file that carries nothing of the source (names, tags, tool strings)."""
    if kind == "image":
        if not cv2.imwrite(str(dst), cv2.imread(str(src))):
            raise ManifestError(f"cannot write {dst}")
        return
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-map_metadata", "-1", "-map_chapters", "-1", "-an", "-c:v", "libx264",
                    "-crf", "14", "-pix_fmt", "yuv420p", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-movflags", "+faststart", str(dst)], check=True)


def draw_sides(pairs: list, rng: random.Random) -> list:
    """Per pair whether the new (second) rendering is side A; balanced over the real pairs (differs by at most one from half)."""
    real = [i for i, p in enumerate(pairs) if not p.get("control")]
    flags = [True] * (len(real) // 2) + [False] * (len(real) // 2) + ([rng.random() < 0.5] if len(real) % 2 else [])
    rng.shuffle(flags)
    new_on_a = [bool(rng.getrandbits(1)) for _ in pairs]
    for i, f in zip(real, flags):
        new_on_a[i] = f
    return new_on_a


def build(manifest: Path, out: Path, seed=None) -> dict:
    pairs = read_manifest(manifest)
    seed = random.SystemRandom().randrange(2**32) if seed is None else seed
    rng = random.Random(seed)
    new_on_a = draw_sides(pairs, rng)
    order = list(range(len(pairs)))
    rng.shuffle(order)
    folder = out / "blind"
    folder.mkdir(parents=True, exist_ok=True)
    round_id = uuid.uuid4().hex
    key, shown = {"seed": seed, "round_id": round_id, "pairs": []}, []
    for n, i in enumerate(order, 1):
        p, pid = pairs[i], f"p{n:02d}"
        ext = ".png" if p["kind"] == "image" else ".mp4"
        a_src, b_src = (p["new"], p["old"]) if new_on_a[i] else (p["old"], p["new"])
        write_neutral(Path(a_src), folder / f"{pid}-a{ext}", p["kind"])
        write_neutral(Path(b_src), folder / f"{pid}-b{ext}", p["kind"])
        control = bool(p.get("control"))
        entry = {"id": pid, "a": "old" if control or not new_on_a[i] else "new", "b": "old" if control or new_on_a[i] else "new",
                 "change": p["change"], "control": control}
        for field in ("name", "distance"):
            if p.get(field) is not None:
                entry[field] = p[field]
        key["pairs"].append(entry)
        shown.append({"id": pid, "kind": p["kind"], "a": f"{pid}-a{ext}", "b": f"{pid}-b{ext}"})
    (folder / "index.html").write_text(PAGE.replace("__PAIRS__", json.dumps(shown)).replace("__ROUND_ID__", round_id))
    (out / "key.json").write_text(json.dumps(key, indent=1))
    return key


def reveal(out: Path, verdicts_path: Path, numbers_path=None) -> str:
    key_data = json.loads((out / "key.json").read_text())
    key = key_data["pairs"]
    try:
        exported = json.loads(verdicts_path.read_text())
        if exported.get("round_id") != key_data["round_id"]:
            raise RevealRefused("the verdicts belong to a different comparison round")
        given = {v["id"]: v for v in exported["verdicts"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise RevealRefused(f"cannot read the verdicts: {err}") from err
    missing = [p["id"] for p in key if given.get(p["id"], {}).get("answer") not in ANSWERS]
    if missing:
        raise RevealRefused(f"no valid verdict for {', '.join(missing)}: judge every pair first")
    changes, controls = {}, []
    for p in key:
        v = given[p["id"]]
        if p["control"]:
            text = "no difference seen between identical renders" if v["answer"] == "none" else "difference seen between identical renders"
            controls.append(f"- {p['id']}: {text}" + (f" (note: {v['note']})" if v.get("note") else ""))
            continue
        elif v["answer"] == "none":
            text = "no difference"
        else:
            text = "new better" if p[v["answer"]] == "new" else "old better"
        group = (p["change"], p.get("distance", "unlabelled"))
        label = f"{p['name']} ({p['id']}): {text}" if p.get("name") else f"{p['id']}: {text}"
        changes.setdefault(group, []).append(f"- {label}" + (f" (note: {v['note']})" if v.get("note") else ""))
    lines = ["# Reveal", "", "## Verdicts per change and distance"]
    for change, distance in sorted(changes):
        lines += ["", f"### {change} · {distance}", *changes[(change, distance)]]
    if numbers_path:
        lines += ["", "## Numbers", "", "```json", json.dumps(json.loads(Path(numbers_path).read_text()), indent=1), "```"]
    lines += ["", "## Control answers", *controls]
    text = "\n".join(lines) + "\n"
    (out / "reveal.md").write_text(text)
    return text


class SaveHandler(http.server.SimpleHTTPRequestHandler):
    """Serves blind/ and keeps the page's verdicts in OUTPUT_DIR/verdicts.json (POST /verdicts, GET /state); nothing is cached."""
    verdicts_file = Path("verdicts.json")
    round_id = ""
    save_lock = threading.Lock()
    last_sequence = 0

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def reply(self, body: bytes, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def addressed_here(self) -> bool:
        """The pairs show the players. A foreign web page that points its own host name at 127.0.0.1 must get nothing."""
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.addressed_here():
            return self.send_error(403)
        if self.path == "/state":
            state = {"round_id": self.round_id, "sequence": 0, "verdicts": []}
            with self.save_lock:
                if self.verdicts_file.exists():
                    try:
                        saved = json.loads(self.verdicts_file.read_text())
                        if saved.get("round_id") == self.round_id:
                            state = saved
                    except (OSError, ValueError, TypeError, AttributeError):
                        pass
            return self.reply(json.dumps(state).encode())
        super().do_GET()

    def do_HEAD(self):
        if not self.addressed_here():
            return self.send_error(403)
        super().do_HEAD()

    def do_POST(self):
        if not self.addressed_here():
            return self.send_error(403)
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if (not isinstance(data, dict) or data.get("round_id") != self.round_id
                    or not isinstance(data.get("sequence"), int) or isinstance(data["sequence"], bool) or data["sequence"] < 1
                    or not isinstance(data.get("verdicts"), list)):
                return self.reply(b'{"error": "wrong round or invalid sequence"}', 409)
            rows = [{"id": str(v["id"]), "answer": v["answer"], "note": str(v.get("note", ""))} for v in data["verdicts"] if v["answer"] in ANSWERS]
        except (ValueError, KeyError, TypeError):
            return self.reply(b'{"error": "bad request"}', 400)
        snapshot = {"round_id": self.round_id, "sequence": data["sequence"], "verdicts": rows}
        with self.save_lock:
            if snapshot["sequence"] > self.last_sequence:
                self.verdicts_file.parent.mkdir(parents=True, exist_ok=True)
                temp_name = None
                try:
                    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=self.verdicts_file.parent, delete=False) as temp:
                        temp_name = temp.name
                        json.dump(snapshot, temp, indent=1)
                        temp.flush()
                        os.fsync(temp.fileno())
                    os.replace(temp_name, self.verdicts_file)
                    type(self).last_sequence = snapshot["sequence"]     # on the class: every request has a handler of its own
                finally:
                    if temp_name and os.path.exists(temp_name):
                        os.unlink(temp_name)
        self.reply(b'{"ok": true}')

    def log_message(self, *args):
        pass


def serve(out: Path, port: int) -> None:
    """Local server for the judging page on 127.0.0.1 only; the verdicts arrive in OUTPUT_DIR/verdicts.json while the owner judges."""
    key = json.loads((out / "key.json").read_text())
    saved = json.loads((out / "verdicts.json").read_text()) if (out / "verdicts.json").exists() else {}
    last_sequence = saved.get("sequence", 0) if isinstance(saved, dict) and saved.get("round_id") == key["round_id"] else 0
    if not isinstance(last_sequence, int) or isinstance(last_sequence, bool):
        last_sequence = 0
    handler = type("Handler", (SaveHandler,), {"verdicts_file": out / "verdicts.json", "round_id": key["round_id"],
                                               "last_sequence": last_sequence, "save_lock": threading.Lock()})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(handler, directory=str(out / "blind")))
    print(f"http://127.0.0.1:{port}/index.html (verdicts -> {out / 'verdicts.json'}; Ctrl+C ends)")
    server.serve_forever()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("manifest", type=Path)
    b.add_argument("output", type=Path)
    b.add_argument("--seed", type=int)
    sv = sub.add_parser("serve")
    sv.add_argument("output", type=Path)
    sv.add_argument("--port", type=int, default=8030)
    r = sub.add_parser("reveal")
    r.add_argument("output", type=Path)
    r.add_argument("verdicts", type=Path)
    r.add_argument("--numbers", type=Path)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.command == "build":
            key = build(a.manifest, a.output, a.seed)
            print(f"{len(key['pairs'])} pairs -> {a.output / 'blind' / 'index.html'} (key: {a.output / 'key.json'})")
        elif a.command == "serve":
            serve(a.output, a.port)
        else:
            print(reveal(a.output, a.verdicts, a.numbers))
    except ManifestError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    except RevealRefused as err:
        print(f"refused: {err}", file=sys.stderr)
        return 1
    return 0


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Comparison</title>
<style>
body{margin:0;background:#161616;color:#e4e4e4;font:16px system-ui,sans-serif}
header{display:flex;justify-content:space-between;align-items:center;padding:10px 18px;background:#222}
main{display:flex;gap:8px;padding:8px 12px}
figure{margin:0;flex:1;min-width:0;text-align:center;cursor:zoom-in}
figcaption{padding:4px;font-weight:600}
img,video{width:100%;height:calc(100vh - 190px);object-fit:contain;display:block}
footer{position:fixed;left:0;right:0;bottom:0;background:#222;padding:8px 0;border-top:1px solid #444}
.choice{display:flex;gap:12px;justify-content:center;padding:4px}
.choice label{padding:12px 26px;border:2px solid #555;border-radius:8px;cursor:pointer;user-select:none}
.choice input{position:absolute;opacity:0;width:1px;height:1px}
.choice label:has(input:checked){background:#2d6cdf;border-color:#2d6cdf;color:#fff}
.choice label:has(input:focus-visible){outline:3px solid #fff;outline-offset:3px}
input#note{display:block;width:min(600px,90%);margin:4px auto;padding:8px;font:inherit}
nav{display:flex;gap:12px;justify-content:center;padding-top:6px}
button{font:inherit;padding:8px 18px;border-radius:6px;border:1px solid #666;background:#2c2c2c;color:#eee;cursor:pointer}
#zoom{position:fixed;inset:0;background:#000;display:none;overflow:auto;z-index:5;cursor:zoom-out}
#zoom.on{display:block}
#zoom img,#zoom video{width:auto;height:auto;max-width:none;object-fit:none}
</style></head><body>
<header><span id="pos"></span><span id="done"></span><button id="export">Export verdicts</button></header>
<main id="main"></main>
<footer><div class="choice" id="choice">
<label><input type="radio" name="v" value="a">A is better</label>
<label><input type="radio" name="v" value="none">No difference</label>
<label><input type="radio" name="v" value="b">B is better</label>
</div>
<input id="note" type="text" placeholder="Optional note for this pair" aria-label="Optional note for this pair">
<nav><button id="prev">Back</button><button id="next">Next</button></nav></footer>
<div id="zoom"></div>
<script>
const PAIRS = __PAIRS__;
const ROUND_ID = '__ROUND_ID__';
const KEY = 'blind-verdicts';
const savedLocal = JSON.parse(localStorage.getItem(KEY) || 'null');
const store = savedLocal && savedLocal.round_id === ROUND_ID ? (savedLocal.verdicts || {}) : {};
let sequence = savedLocal && savedLocal.round_id === ROUND_ID ? (savedLocal.sequence || 0) : 0;
let i = 0;
const rows = () => PAIRS.map((p) => store[p.id]).filter(Boolean);
function save() {   // with the local server the verdicts also land in a file; without it the page still works and exports
  sequence++;
  localStorage.setItem(KEY, JSON.stringify({round_id: ROUND_ID, sequence, verdicts: store}));
  fetch('/verdicts', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({round_id: ROUND_ID, sequence, verdicts: rows()})}).catch(() => {});
}
const el = (k, s) => { const e = document.createElement(k === 'clip' ? 'video' : 'img'); e.src = s; if (k === 'clip') Object.assign(e, {loop: true, autoplay: true, muted: true}); return e; };
function show() {
  const p = PAIRS[i], main = document.getElementById('main');
  main.replaceChildren();
  for (const side of ['a', 'b']) {
    const f = document.createElement('figure'), c = document.createElement('figcaption');
    c.textContent = side.toUpperCase();
    f.append(el(p.kind, p[side]), c);
    f.onclick = () => { const z = document.getElementById('zoom'); z.replaceChildren(el(p.kind, p[side])); z.classList.add('on'); };
    main.append(f);
  }
  const v = store[p.id];
  for (const r of document.querySelectorAll('#choice input')) r.checked = Boolean(v) && r.value === v.answer;
  document.getElementById('note').value = v?.note || '';
  document.getElementById('pos').textContent = `Pair ${i + 1} of ${PAIRS.length}`;
  document.getElementById('done').textContent = `${Object.keys(store).length} of ${PAIRS.length} judged`;
  document.getElementById('prev').disabled = i === 0;
  document.getElementById('next').disabled = i === PAIRS.length - 1;
}
for (const r of document.querySelectorAll('#choice input')) r.onchange = () => {
  store[PAIRS[i].id] = {id: PAIRS[i].id, answer: r.value, note: store[PAIRS[i].id]?.note || ''};
  document.getElementById('done').textContent = `${Object.keys(store).length} of ${PAIRS.length} judged`;
  save();
};
document.getElementById('note').oninput = (e) => {
  const existing = store[PAIRS[i].id];
  if (existing) { existing.note = e.currentTarget.value; save(); }
};
document.getElementById('prev').onclick = () => { i--; show(); };
document.getElementById('next').onclick = () => { i++; show(); };
document.getElementById('zoom').onclick = (e) => e.currentTarget.classList.remove('on');
document.getElementById('export').onclick = () => {
  const open = PAIRS.length - Object.keys(store).length;
  if (open && !confirm(`${open} pairs have no verdict yet. Export anyway?`)) return;
  const blob = new Blob([JSON.stringify({round_id: ROUND_ID, sequence, verdicts: rows()}, null, 1)], {type: 'application/json'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'verdicts.json'; a.click();
};
document.querySelectorAll('#choice input, #note, #prev, #next, #export').forEach((e) => { e.disabled = true; });
fetch('/state').then((r) => r.ok ? r.json() : null).then((state) => {
  if (state && state.round_id === ROUND_ID) {
    if (state.sequence >= sequence) {
      for (const row of state.verdicts || []) store[row.id] = row;
      sequence = state.sequence;
    }
  }
}).catch(() => {}).finally(() => {
  document.querySelectorAll('#choice input, #note, #prev, #next, #export').forEach((e) => { e.disabled = false; });
  localStorage.setItem(KEY, JSON.stringify({round_id: ROUND_ID, sequence, verdicts: store}));
  show();
});
</script></body></html>
"""


if __name__ == "__main__":
    sys.exit(main())
