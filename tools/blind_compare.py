#!/usr/bin/env python3
"""Blind comparison of two renderings of the viewer (feature 030): the owner judges every visible change without knowing which side is which.

Usage (in the devShell, from the repository root):
    python tools/blind_compare.py build MANIFEST.json OUTPUT_DIR [--seed N]
    python tools/blind_compare.py reveal OUTPUT_DIR VERDICTS.json [--numbers NUMBERS.json]

`build` reads a manifest {"pairs": [{"change", "kind": "image"|"clip", "old", "new", "control"?}]} and writes OUTPUT_DIR/blind/ (index.html and neutral,
metadata-free files pNN-a / pNN-b, pairs in random order, the new rendering on side A about half the time) and OUTPUT_DIR/key.json (outside blind/).
A control pair holds two renderings of the same old build. `reveal` joins the exported verdicts with the key and, only then, reads the numbers file:
it writes OUTPUT_DIR/reveal.md. Exit 2: malformed manifest; exit 1: refused reveal (a pair without a verdict). Everything shows minors: keep it
under data/work/ (git-ignored). Contract: specs/030-three-r187-upgrade/contracts/blind-compare.md. Tests: tests/test_blind_compare.py.
"""
import argparse
import json
from pathlib import Path
import random
import subprocess
import sys

import cv2

CHANGES = {"full", "lighting", "shadow", "edges", "occlusion", "other"}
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
        if not isinstance(p, dict) or p.get("kind") not in ("image", "clip") or p.get("change") not in CHANGES or not p.get("old") or not p.get("new"):
            raise ManifestError(f"pair {i}: needs kind (image|clip), change ({'|'.join(sorted(CHANGES))}), old and new")
        for side in ("old", "new"):
            if not Path(p[side]).is_file():
                raise ManifestError(f"pair {i}: {p[side]} does not exist")
        if size_of(Path(p["old"]), p["kind"]) != size_of(Path(p["new"]), p["kind"]):
            raise ManifestError(f"pair {i}: the two sides differ in size")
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
    key, shown = {"seed": seed, "pairs": []}, []
    for n, i in enumerate(order, 1):
        p, pid = pairs[i], f"p{n:02d}"
        ext = ".png" if p["kind"] == "image" else ".mp4"
        a_src, b_src = (p["new"], p["old"]) if new_on_a[i] else (p["old"], p["new"])
        write_neutral(Path(a_src), folder / f"{pid}-a{ext}", p["kind"])
        write_neutral(Path(b_src), folder / f"{pid}-b{ext}", p["kind"])
        control = bool(p.get("control"))
        key["pairs"].append({"id": pid, "a": "old" if control or not new_on_a[i] else "new", "b": "old" if control or new_on_a[i] else "new",
                             "change": p["change"], "control": control})
        shown.append({"id": pid, "kind": p["kind"], "a": f"{pid}-a{ext}", "b": f"{pid}-b{ext}"})
    (folder / "index.html").write_text(PAGE.replace("__PAIRS__", json.dumps(shown)))
    (out / "key.json").write_text(json.dumps(key, indent=1))
    return key


def reveal(out: Path, verdicts_path: Path, numbers_path=None) -> str:
    key = json.loads((out / "key.json").read_text())["pairs"]
    try:
        given = {v["id"]: v for v in json.loads(verdicts_path.read_text())["verdicts"]}
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise RevealRefused(f"cannot read the verdicts: {err}") from err
    missing = [p["id"] for p in key if given.get(p["id"], {}).get("answer") not in ANSWERS]
    if missing:
        raise RevealRefused(f"no valid verdict for {', '.join(missing)}: judge every pair first")
    changes = {}
    for p in key:
        v = given[p["id"]]
        if p["control"]:
            text = "no difference seen between identical renders" if v["answer"] == "none" else "difference seen between identical renders"
        elif v["answer"] == "none":
            text = "no difference"
        else:
            text = "new better" if p[v["answer"]] == "new" else "old better"
        changes.setdefault(p["change"], []).append(f"- {p['id']}: {text}" + (f" (note: {v['note']})" if v.get("note") else ""))
    lines = ["# Reveal", "", "## Verdicts per change"]
    for change in sorted(changes):
        lines += ["", f"### {change}", *changes[change]]
    if numbers_path:
        lines += ["", "## Numbers", "", "```json", json.dumps(json.loads(Path(numbers_path).read_text()), indent=1), "```"]
    text = "\n".join(lines) + "\n"
    (out / "reveal.md").write_text(text)
    return text


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("manifest", type=Path)
    b.add_argument("output", type=Path)
    b.add_argument("--seed", type=int)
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
body{margin:0;background:#111;color:#ddd;font:15px system-ui,sans-serif}
header{padding:8px 14px;display:flex;gap:16px;align-items:center;background:#1b1b1b;position:sticky;top:0}
main{display:flex;gap:6px;padding:6px;justify-content:center}
figure{margin:0;flex:1;max-width:50%;text-align:center}
img,video{width:100%;height:auto;image-rendering:auto;display:block}
.solo{position:fixed;inset:60px 0 0;background:#111;display:none;z-index:3;overflow:auto}
.solo.on{display:block}
button,textarea{font:inherit}
b.v{color:#9ad}
</style></head><body>
<header><span id="pos"></span><span>1 = A better, 2 = B better, 0 = no difference, T = flip A/B in place, arrows = move, E = export</span>
<span id="verdict"></span><input id="note" placeholder="note (optional)" size="30"><button id="export">Export verdicts</button></header>
<main id="main"></main><div class="solo" id="solo"></div>
<script>
const PAIRS = __PAIRS__;
const KEY = 'blind-verdicts';
const store = JSON.parse(localStorage.getItem(KEY) || '{}');
let i = 0, flip = false;
const el = (k, s) => { const e = document.createElement(k === 'clip' ? 'video' : 'img'); e.src = s; if (k === 'clip') Object.assign(e, {loop: true, autoplay: true, muted: true}); return e; };
function show() {
  const p = PAIRS[i], main = document.getElementById('main'), solo = document.getElementById('solo');
  main.replaceChildren(); solo.replaceChildren(); solo.classList.toggle('on', flip);
  for (const side of ['a', 'b']) { const f = document.createElement('figure'); f.append(el(p.kind, p[side]), side.toUpperCase()); main.append(f); }
  if (flip) { solo.append(el(p.kind, p[flip === 'b' ? 'b' : 'a'])); }
  const v = store[p.id];
  document.getElementById('pos').textContent = `${i + 1} / ${PAIRS.length}, judged ${Object.keys(store).length}`;
  document.getElementById('verdict').innerHTML = v ? `<b class="v">${v.answer.toUpperCase()}</b>` : '';
  document.getElementById('note').value = v ? v.note : '';
}
function set(answer) {
  const p = PAIRS[i];
  store[p.id] = {id: p.id, answer, note: document.getElementById('note').value};
  localStorage.setItem(KEY, JSON.stringify(store));
  if (i < PAIRS.length - 1) i++;
  show();
}
function exportVerdicts() {
  const blob = new Blob([JSON.stringify({verdicts: PAIRS.map((p) => store[p.id]).filter(Boolean)}, null, 1)], {type: 'application/json'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'verdicts.json'; a.click();
}
document.getElementById('export').onclick = exportVerdicts;
document.addEventListener('keydown', (e) => {
  if (e.target.id === 'note') return;
  if (e.key === '1') set('a'); else if (e.key === '2') set('b'); else if (e.key === '0') set('none');
  else if (e.key === 't' || e.key === 'T') { flip = flip === 'b' ? 'a' : flip === 'a' ? 'b' : 'b'; show(); }
  else if (e.key === 'Escape') { flip = false; show(); }
  else if (e.key === 'ArrowRight' && i < PAIRS.length - 1) { i++; flip = false; show(); }
  else if (e.key === 'ArrowLeft' && i > 0) { i--; flip = false; show(); }
  else if (e.key === 'e' || e.key === 'E') exportVerdicts();
});
show();
</script></body></html>
"""


if __name__ == "__main__":
    sys.exit(main())
