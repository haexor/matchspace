#!/usr/bin/env python3
"""One-off migration of existing local data to the English names of feature 014 (specs/014-english-interface/contracts/names.md, section "Data").

Every ROOT is searched recursively; folders are recognised by their content, not by their name: A scene folder (meta.json, analysis.json, `*.vor-fill`), B work files (`*.outlook.json`,
ranking.json, camera*.json, veo_align.json), C candidates folder and D AI folder (index.json, `<player>/<view>.png`), E comparison folder (cases/results/judge/sterne.json, `eingabe/`,
`ergebnis/`), F team-text files, L ledgers (`kosten*.jsonl`, old lines keep counting for the price estimate). `source.notes` containing `eigenes Tracking` first gets
`source.ownTracking = true`. Free text is translated only when it consists of the fixed sentences the tools wrote, anything else is "left as is". Case ids are rewritten token by token
(`own-6-hinten-eigen` -> `own-6-back-manual`), never by substring.

Usage:
    .venv/bin/python tools/migrate_names.py ROOT [ROOT ...] [--apply] [--rename-folders]
Without --apply it only prints the plan (`rename A -> B`, `rewrite FILE: what`) and a summary. Nothing is deleted or overwritten: a rename whose target exists is a conflict, it is skipped and
the exit code is 1 (also in a dry run). --rename-folders also renames the folders you named yourself (and `kandidaten`, `ki`, `ki-bench`) token by token and updates the `scene` field of
identity, reference and report files (N). Idempotent; symlinks and hidden folders are not followed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

VIEWS = {"hinten": "back", "vorn": "front", "links": "left", "rechts": "right"}
ALL_VIEWS = set(VIEWS) | set(VIEWS.values())
FOLDER_TOKENS = {"szene": "scene", "eigen": "own", "nah": "close", "ki": "ai", "spiel": "match", "koerper": "body", "luft": "air", "foto": "photo", "wurf": "throw", "kandidaten": "candidates", "lauf": "run"}
WEIGHTS = {"zahl": "number", "ansicht": "view", "koerper": "body", "farben": "colours", "identitaet": "identity", "foto": "photo", "artefakte": "artefacts", "sterne": "stars"}
RANKING = {"szene": "scene", "punkte": "points", "fensterStartS": "windowStartS", "fensterS": "windowS", "ballanteilGesamt": "ballShareOverall", "ballanteil": "ballShare",
           "ballfuehrerHoehePx": "ballCarrierHeightPx", "nahtanteil": "seamShare", "beteiligte": "involved", "moeglicheKontakte": "possibleContacts", "bilder": "frames"}
TEAM_NAMES = {("own", "Wir"): "Own", ("opponent", "Gegner"): "Opponent", ("referee", "Schiedsrichter"): "Referee", ("home", "Heim"): "Home", ("away", "Gast"): "Away"}
LEDGER = {"kind": {"bild": "image", "urteil": "verdict"}, "source": {"geschätzt": "estimated", "unbekannt": "unknown"}}
def folder_token(token: str) -> str:
    """The English word for a German folder-name token; a trailing number stays (`nah2` -> `close2`)."""
    word, digits = re.fullmatch(r"(.*?)(\d*)", token, re.DOTALL).groups()
    return FOLDER_TOKENS[word] + digits if word in FOLDER_TOKENS else token

BENCH_DIRS = {"eingabe": "inputs", "ergebnis": "results"}
SENTENCES = {   # German sentence a tool wrote -> English (the tools write the English one from now on); English sentences are added below as known too, so a migrated file is not "unknown"
    "Positionen und Spuren aus dem Panorama gemessen (eigenes Tracking, ohne Veo), Rückennummern selbst aus dem Video gelesen (tools/jersey_reader.py), unlesbare bleiben unbekannt.": "Positions and tracks measured from the panorama (own tracking, without Veo), shirt numbers read from the video itself (tools/jersey_reader.py), unreadable ones stay unknown.",
    "Positionen und Spuren aus dem Panorama gemessen (eigenes Tracking, ohne Veo), Spieler ohne Rückennummer.": "Positions and tracks measured from the panorama (own tracking, without Veo), players without a shirt number.",
    "Positionen aus dem Panorama gemessen (Fußpunkt am Boden), Rückennummern und Lücken aus Veo.": "Positions measured from the panorama (foot point on the ground), shirt numbers and gaps from Veo.",
    "Körperhaltung im Kamerabild an die erkannten Gelenkpunkte angepasst (ein Blickwinkel); Tiefe, verdeckte Gelenke und Lücken folgen einer natürlichen Bewegung im Takt der Schritte.": "Body pose fitted in the camera image to the detected joint points (one viewpoint); depth, occluded joints and gaps follow a natural motion in step with the strides.",
    "Eigener Spielordner ohne Veo (tools/own_match.py); nur Grundlage für Szenen.": "Own match folder without Veo (tools/own_match.py); only a basis for scenes.",
    "Veo-Positionsdaten (ca. 2,5 Hz), auf 25 Hz interpoliert.": "Veo position data (about 2.5 Hz), interpolated to 25 Hz.", "Keine Ballhöhe.": "No ball height.",
    "Rückennummern laut Veo-Erkennung, '?' = Spur ohne erkannte Nummer.": "Jersey numbers as detected by Veo, '?' = track without a detected number.",
    "Positionen auf den selbst ausgemessenen Platz umgerechnet.": "Positions converted to the self-measured pitch.", "Platzmaße laut Veo (Länge pauschal 105 m), nicht nachgemessen.": "Pitch dimensions as given by Veo (length flat 105 m), not re-measured.",
    "Anonymisiert. Keine Ballhöhe, keine Körperposen.": "Anonymised. No ball height, no body poses.",
    "2D-Gelenkpunkte (ViTPose) je Spieler, daran angepasstes Skelett (tools/pose_fit.py) mit natürlicher Bewegung als Vorlage (tools/motion_clips.py), begrenzt durch tools/pose_limits.py. Tiefe erschlossen, Füße auf den Boden gesetzt.": "2D keypoints (ViTPose) per player, skeleton fitted to them (tools/pose_fit.py) with natural motion as the template (tools/motion_clips.py), bounded by tools/pose_limits.py. Depth inferred, feet set on the ground.",
    "Natürliche Bewegung aus den Laufwegen (tools/synth_poses.py, Vorlagen aus tools/motion_clips.py)": "Natural motion from the running paths (tools/synth_poses.py, templates from tools/motion_clips.py)",
    "Farben je Spieler aus dem Video (tools/veo_looks.py): Körperoberfläche mit der gerechneten Haltung ins Kamerabild gelegt, über alle Bilder gemittelt; nie gesehene Stellen von der Gegenseite, bei Trikot/Hose/Stutzen aus der Mannschaft und sonst aus der eigenen Zeile.": "Colours per player from the video (tools/veo_looks.py): body surface laid into the camera image with the computed pose, averaged over all frames; spots never seen come from the opposite side, for shirt/shorts/socks from the team and otherwise from the own row.",
    "Farben je Spieler aus dem Video (tools/veo_looks.py): Körperoberfläche mit der gerechneten Haltung ins Kamerabild gelegt, über alle Bilder gemittelt; nie gesehene Stellen von der Gegenseite oder aus der Mannschaft.": "Colours per player from the video (tools/veo_looks.py): body surface laid into the camera image with the computed pose, averaged over all frames; spots never seen come from the opposite side or from the team.",
    "Luftbild aus dem Veo-Panorama, Median über die Zeit (tools/veo_ground.py)": "Aerial image from the Veo panorama, median over time (tools/veo_ground.py)",
    "Umgebung aus dem Veo-Panorama auf senkrechten Flächen am Rand des Luftbilds (tools/veo_backdrop.py); nur vom Kamerastandort aus genau, sonst flache Kulisse": "Surroundings from the Veo panorama on vertical surfaces at the edge of the aerial image (tools/veo_backdrop.py); accurate only from the camera position, otherwise a flat backdrop",
    "Fortsetzung = Wurfparabel ohne Luftwiderstand aus den letzten Lagen des Flugs; keine Messung.": "Continuation = projectile parabola without air resistance from the last positions of the flight; not a measurement.",
    "Ausgefüllte Strecken sind Annahmen (Interpolation der Bahn, natürliche Bewegung), keine Messung (tools/scene_fill.py).": "Filled stretches are assumptions (interpolation of the path, natural motion), not a measurement (tools/scene_fill.py).",
    "Originalausschnitt, nur lokal; Bild n gehört zu Szenenbild n": "Original crop, local only; frame n belongs to scene frame n", "Handpunkte, Raster ohne Veo": "hand-picked points, grid without Veo",
    "Hüftposition statt vorderstem Körperteil; Urteile mit `close` sind knapp und nicht entschieden.": "Hip position instead of the foremost body part; verdicts with `close` are narrow and not decided.",
    "H bildet Veo-Anteile (x, y) auf Meter ab; Zeit im Video = Veo-Zeit - timeOffsetS": "H maps Veo fractions (x, y) to metres; time in the video = Veo time - timeOffsetS",
    "Welt -> Kamera: rotation (Drehvektor), position. Kamera -> Linse: R, t. Lochkamera K = fx, fy, cx, cy im Sensorbild mit Verzeichnung dist = k1..k6: Faktor (1 + k1 r² + k2 r⁴ + k3 r⁶) / (1 + k4 r² + k5 r⁴ + k6 r⁶). Sensor -> Bildhälfte: u = (us - map0) / map1, v = (vs - map2) / map3; unterhalb der Zeile map4 ist v um map5 gestaucht.": "World -> camera: rotation (rotation vector), position. Camera -> lens: R, t. Pinhole camera K = fx, fy, cx, cy in the sensor image with distortion dist = k1..k6: factor (1 + k1 r² + k2 r⁴ + k3 r⁶) / (1 + k4 r² + k5 r⁴ + k6 r⁶). Sensor -> image half: u = (us - map0) / map1, v = (vs - map2) / map3; below row map4, v is compressed by map5.",
}
SENTENCES.update({en: en for en in list(SENTENCES.values())})
TEXT_FIELDS = [(("poses",), "source"), (("looks",), "source"), (("pitch", "texture"), "note"), (("pitch", "backdrop"), "note"), ((), "ballOutlookNote"), ((), "filledNote"), (("reference",), "note")]

@dataclass
class Change:
    """One planned change. kind: rename, rewrite (both carry `apply`), keep (left as is, or needs a switch) or conflict (target exists, skipped)."""
    kind: str
    path: Path
    target: Path | None = None
    what: str = ""
    block: str = ""
    apply: Callable[[], None] | None = None

    def line(self) -> str:
        return f"{self.kind} {self.path} -> {self.target}" + (": target exists, skipped" * (self.kind == "conflict")) if self.target else f"{self.kind} {self.path}: {self.what}"

def read(path: Path) -> str:
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:   # byte-exact: no newline translation, undecodable bytes survive
        return f.read()

def replace_file(path: Path, data: str) -> None:
    tmp = path.with_name(f".{path.name}.migrating")
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(data)
    shutil.copymode(path, tmp)
    os.replace(tmp, path)

def load_json(path: Path, limit: int = 50_000_000) -> tuple[Any, str] | None:
    """(parsed JSON, original text), or None when the file is too large or not JSON."""
    try:
        text = read(path) if path.stat().st_size <= limit else ""
        return json.loads(text), text
    except (OSError, ValueError):
        return None

def dump_json(obj: Any, original: str) -> str:
    """JSON in the formatting style of the original: indentation, separators, final newline."""
    m = re.search(r"^([ \t]+)\S", original, re.M)
    indent = m.group(1) if m else None
    compact = indent is None and '": ' not in original[:2000]
    return json.dumps(obj, indent=indent, ensure_ascii=False, separators=(",", ":") if compact else None) + ("\n" if original.endswith("\n") else "")

def entries(folder: Path) -> tuple[list[str], list[str]]:
    """(file names, folder names) of a folder, sorted; symlinks and hidden folders left out."""
    files, dirs = [], []
    for e in sorted(os.scandir(folder), key=lambda e: e.name):
        if not e.is_symlink() and not (e.is_dir() and e.name.startswith(".")):
            (dirs if e.is_dir() else files).append(e.name)
    return files, dirs

def rename(path: Path, target: Path, block: str) -> Change:
    def run() -> None:
        if os.path.lexists(target):
            raise FileExistsError(f"{target} exists")
        os.rename(path, target)
    return Change("conflict", path, target, block=block) if os.path.lexists(target) else Change("rename", path, target, block=block, apply=run)

def replace_keys(d: Any, mapping: dict[str, str]) -> bool:
    """Renames the keys of a dict in place, keeping their order; False when nothing changed (or two keys would collide)."""
    new = {mapping.get(k, k): v for k, v in d.items()} if isinstance(d, dict) else {}
    if not new or len(new) != len(d) or list(new) == list(d):
        return False
    d.clear()
    d.update(new)
    return True

def case_id(text: str) -> str:
    """Case id or file stem, token by token: view words, a last `-eigen` after a view (-> `-manual`), a last `-referenz` (-> `-reference`)."""
    tokens = text.split("-")
    if len(tokens) > 1 and tokens[-1] == "referenz":
        return case_id("-".join(tokens[:-1])) + "-reference"
    out = [VIEWS.get(t, t) for t in tokens]
    if len(tokens) > 1 and tokens[-1] == "eigen" and tokens[-2] in VIEWS:
        out[-1] = "manual"
    return "-".join(out)

def stem_case(name: str) -> str:
    stem, dot, ext = name.partition(".")
    return case_id(stem) + dot + ext

def case_key(key: str) -> str:
    """`case|model`: only the case is rewritten, a model id may contain a view word."""
    case, bar, model = key.partition("|")
    return case_id(case) + bar + model

def path_text(text: str) -> str:
    """Path string stored in JSON: `eingabe/`, `ergebnis/`, the case below them and `<view>.png` follow the file renames; everything else stays."""
    parts = text.split("/")
    view_file = lambda p: VIEWS[p[:-4]] + ".png" if re.fullmatch(r"(hinten|vorn|links|rechts)\.png", p) else p
    return "/".join(BENCH_DIRS.get(p) or view_file(stem_case(p) if prev in BENCH_DIRS else p) for prev, p in zip([None] + parts, parts))

def translate(text: str) -> str | None:
    """The English text when `text` is made only of known sentences (German or English), otherwise None (free text is never guessed)."""
    rest, out = text.strip(), []
    while rest:
        known = next((de for de in sorted(SENTENCES, key=len, reverse=True) if rest.startswith(de)), None)
        out.append(SENTENCES.get(known))
        rest = rest[len(known or rest):].lstrip()
    return None if None in out else " ".join(out)

def sub(obj: Any, *path: str) -> dict:
    for p in path:
        obj = obj.get(p) if isinstance(obj, dict) else None
    return obj if isinstance(obj, dict) else {}

class Edits:
    """What a fixer did to a parsed file: `done` (descriptions) and `kept` (free text left as is)."""
    def __init__(self) -> None:
        self.done, self.kept = [], []

    def keys(self, holder: Any, mapping: dict[str, str], label: str) -> None:
        if replace_keys(holder, mapping) and label not in self.done:
            self.done.append(label)

    def put(self, holder: Any, key: str, fn: Callable[[str], str | None], label: str) -> None:
        old = holder.get(key) if isinstance(holder, dict) else None
        if isinstance(old, str) and fn(old) != old:
            holder[key] = fn(old)
            self.done.append(label) if label not in self.done else None

    def text(self, holder: Any, key: str, label: str) -> None:
        old = holder.get(key) if isinstance(holder, dict) else None
        if isinstance(old, str) and translate(old) is None:
            self.kept.append(label)
        else:
            self.put(holder, key, translate, label)

def rewrite_json(path: Path, fix: Callable[[Any, Edits], None], block: str, loaded: tuple[Any, str] | None = None) -> list[Change]:
    """One rewrite of a JSON file (none when `fix` changes nothing) plus a keep line for each free text that was left as is."""
    loaded = loaded or load_json(path)
    if loaded is None:
        return []
    obj, text = loaded
    ed = Edits()
    fix(obj, ed)
    out = [Change("keep", path, what=f"{k}: free text left as is", block=block) for k in ed.kept]
    return ([Change("rewrite", path, what=", ".join(ed.done), block=block, apply=lambda: replace_file(path, dump_json(obj, text)))] if ed.done else []) + out

def fix_meta(meta: dict, ed: Edits) -> None:
    for e in meta.get("entities") or []:
        ed.put(e, "label", lambda s: {"SR": "REF", "TW": "GK"}.get(s) or re.sub(r"^S(?=\d+$)", "T", s), "entities[].label")
    for key, team in sub(meta, "teams").items():
        ed.put(team, "name", lambda s: TEAM_NAMES.get((key, s), s), f"teams.{key}.name")
    src = sub(meta, "source")
    ed.put(src, "name", lambda s: re.sub(r", Szene ab Videosekunde (\d+)$", r", scene from video second \1", s), "source.name")
    if "eigenes Tracking" in str(src.get("notes")) and src.get("ownTracking") is not True:   # before the note is translated: the marker is data from now on
        src["ownTracking"] = True
        ed.done.append("source.ownTracking")
    ed.text(src, "notes", "source.notes")
    for path, key in TEXT_FIELDS:
        ed.text(sub(meta, *path), key, ".".join(path + (key,)))
    for player in sub(meta, "looks", "fromPhoto").values():
        ed.keys(player, VIEWS, "looks.fromPhoto keys")
        for view in list(player) if isinstance(player, dict) else []:
            ed.put(player, view, path_text, "looks.fromPhoto values")

def plan_scene(folder: Path) -> list[Change]:
    """Block A: scene folder."""
    files, dirs = entries(folder)
    loaded = load_json(folder / "meta.json") if "meta.json" in files else None
    if not loaded or not isinstance(loaded[0], dict) or not {"format", "entities"} & set(loaded[0]):
        return []
    out = rewrite_json(folder / "meta.json", fix_meta, "A", loaded)
    out += [rename(folder / n, folder / n.replace(".vor-fill", ".pre-fill"), "A") for n in files + dirs if n.endswith(".vor-fill")]
    return out + (rewrite_json(folder / "analysis.json", lambda o, ed: ed.text(o, "note", "note"), "A") if "analysis.json" in files else [])

def plan_work_files(folder: Path) -> list[Change]:
    """Block B: files next to the detections of a match (outlook, ranking, camera, alignment)."""
    def fix(o: Any, ed: Edits) -> None:
        if isinstance(o, list):                                              # ranking.json
            for row in o:
                ed.keys(row, RANKING, "ranking keys")
        elif isinstance(o, dict) and ("flights" in o or "H" in o):           # <det>.outlook.json, veo_align.json
            ed.text(o, "note", "note")
        elif isinstance(o, dict) and "lenses" in o:                          # camera*.json
            ed.text(o, "model", "model")
            ed.text(sub(o, "fit"), "start", "fit.start")
    names = [n for n in entries(folder)[0] if n in ("ranking.json", "veo_align.json") or n.endswith(".outlook.json") or re.fullmatch(r"camera[\w.-]*\.json", n)]
    return [c for n in names for c in rewrite_json(folder / n, fix, "B")]

def plan_views(folder: Path, block: str) -> list[Change]:
    """Blocks C (candidates folder: index.json with `views` per player) and D (AI folder: view -> entry with `ok` per player), with their `<player>/<view>.png`."""
    files, dirs = entries(folder)
    idx = load_json(folder / "index.json") if "index.json" in files else None
    players = [v for v in idx[0].values() if isinstance(v, dict)] if idx and isinstance(idx[0], dict) else []
    cand = block == "C" and any(isinstance(v.get("views"), dict) for v in players)
    ai = block == "D" and any(v and set(v) <= ALL_VIEWS and any(isinstance(e, dict) and "ok" in e for e in v.values()) for v in players)
    if not (cand or ai):
        return []

    def fix(index: dict, ed: Edits) -> None:
        for v in (v for v in index.values() if isinstance(v, dict)):
            ed.keys(v.get("views"), VIEWS, "views keys") if cand else None
            ed.keys(v, VIEWS, "view keys") if ai else None
            for e in v.values() if ai else []:
                ed.put(e, "model", lambda m: "mirrored" if m == "gespiegelt" else m, "model values")
                ed.put(e, "mirrored_from", lambda s: VIEWS.get(s, s), "mirrored_from values")
                ed.put(e, "input", path_text, "input paths")
    out = rewrite_json(folder / "index.json", fix, block, idx)
    out += [rename(folder / d / f"{v}.png", folder / d / f"{VIEWS[v]}.png", block) for d in dirs for v in VIEWS if f"{v}.png" in entries(folder / d)[0]]
    return out + ([rename(folder / "uebersicht.png", folder / "overview.png", block)] if "uebersicht.png" in files else [])

def plan_candidates(folder: Path) -> list[Change]: return plan_views(folder, "C")  # noqa: E704
def plan_ai(folder: Path) -> list[Change]: return plan_views(folder, "D")  # noqa: E704

def fix_cases(cases: list, ed: Edits) -> None:
    for c in cases:
        for key, fn in (("id", case_id), ("view", lambda v: VIEWS.get(v, v)), ("input", path_text), ("reference", path_text)):
            ed.put(c, key, fn, f"cases {key}")

def fix_keyed(obj: dict, ed: Edits) -> None:
    ed.keys(obj, {k: case_key(k) for k in obj}, "case keys")
    for e in obj.values():
        ed.put(e, "file", path_text, "file paths")

def fix_stars(obj: dict, ed: Edits) -> None:
    fix_keyed(obj["stars"], ed)
    ed.keys(obj.get("weights"), WEIGHTS, "weights keys")

def plan_comparison(folder: Path) -> list[Change]:
    """Block E: comparison folder (cases, results, judge, stars) with `eingabe/` and `ergebnis/`; also `prompt1/`-style subfolders, found by the same shape."""
    files, dirs = entries(folder)
    out = []
    for name in (n for n in files if re.fullmatch(r"cases\.json|(results|judge)[\w.-]*\.json|sterne\.json|stars\.json", n)):
        loaded = load_json(folder / name)
        obj = loaded[0] if loaded else None
        if name == "cases.json" and isinstance(obj, list) and all(isinstance(c, dict) and "id" in c for c in obj):
            fix = fix_cases
        elif name in ("sterne.json", "stars.json") and isinstance(obj, dict) and isinstance(obj.get("stars"), dict):
            fix = fix_stars
        elif isinstance(obj, dict) and obj and all("|" in k for k in obj):
            fix = fix_keyed
        else:
            continue
        out += rewrite_json(folder / name, fix, "E", loaded) + [rename(folder / name, folder / "stars.json", "E")] * (name == "sterne.json")
    if not out:
        return []
    out += [rename(folder / n, folder / stem_case(n), "E") for n in files if n.endswith(".prompt.txt") and stem_case(n) != n]
    for d in dirs:
        out += [rename(folder / d, folder / BENCH_DIRS[d], "E")] if d in BENCH_DIRS else []
        if d in ("eingabe", "inputs"):
            out += [rename(folder / d / n, folder / d / stem_case(n), "E") for n in entries(folder / d)[0] if stem_case(n) != n]
        if d in ("ergebnis", "results"):
            out += [rename(folder / d / n, folder / d / case_id(n), "E") for n in entries(folder / d)[1] if case_id(n) != n]
    return out + ([Change("keep", folder / "bericht.html", what="derived page, regenerate it with the report sub-command", block="E")] if "bericht.html" in files else [])

def plan_team_text(folder: Path) -> list[Change]:
    """Block F: `{team}_ruecken.png` -> `_back.png`, `{team}_einzeln.png` -> `_single.png`."""
    return [rename(folder / n, folder / (n[:-len(old)] + new), "F") for n in entries(folder)[0] for old, new in (("_ruecken.png", "_back.png"), ("_einzeln.png", "_single.png")) if n.endswith(old)]

def plan_ledger(path: Path) -> list[Change]:
    """Ledger `kosten*.jsonl` (also `costs*.jsonl` renamed by hand): lines are rewritten one by one, a broken line stays byte for byte."""
    lines, changed, broken = read(path).splitlines(keepends=True), 0, 0
    for i, line in enumerate(lines):
        try:
            row = json.loads(line) if line.strip() else None
        except ValueError:
            broken += 1
            continue
        if not isinstance(row, dict):
            continue
        before = list(row.items())
        for key, mapping in LEDGER.items():
            if isinstance(row.get(key), str):
                row[key] = mapping.get(row[key], row[key])
        replace_keys(row, {"bewertet": "judged"})
        if isinstance(row.get("case"), str):
            row["case"] = case_id(row["case"])
        if list(row.items()) != before:
            lines[i] = json.dumps(row, ensure_ascii=False) + line[len(line.rstrip("\r\n")):]
            changed += 1
    out = [Change("rewrite", path, what=f"{changed} ledger lines", block="L", apply=lambda: replace_file(path, "".join(lines)))] if changed else []
    out += [Change("keep", path, what=f"{broken} unreadable line(s) kept as they are", block="L")] if broken else []
    return out + ([rename(path, path.with_name("costs" + path.name[len("kosten"):]), "L")] if path.name.startswith("kosten") else [])

def plan(roots: list[Path], rename_folders: bool = False) -> list[Change]:
    """Every planned change under the roots (no side effects). Folders you named yourself are renamed only with `rename_folders`."""
    out, renamed, id_files, claimed = [], {}, [], {}   # claimed: target folder -> the folder that wants it first
    for root in roots:
        stack = [root]
        while stack:
            d = stack.pop()
            files, dirs = entries(d)
            stack.extend(d / n for n in reversed(dirs))
            out += plan_scene(d) + plan_work_files(d) + plan_candidates(d) + plan_ai(d) + plan_comparison(d) + plan_team_text(d)
            out += [c for n in files if re.fullmatch(r"(kosten|costs)[\w.-]*\.jsonl", n) for c in plan_ledger(d / n)]
            id_files += [d / n for n in files if n.endswith(".json") and re.search(r"identity|reference|report", n)]
            for name in (n for n in dirs if any(folder_token(t) != t for t in n.split("-")) and d.name not in set(BENCH_DIRS) | set(BENCH_DIRS.values())):
                new = "-".join(folder_token(t) for t in name.split("-"))
                out.append(rename(d / name, d / new, "N") if rename_folders else Change("keep", d / name, d / new, f"needs --rename-folders ({name} -> {new})", "N"))
                if out[-1].kind == "rename" and (d / name / "meta.json").is_file() and claimed.setdefault(d / new, d / name) == d / name:
                    renamed[name] = new   # not for a folder that loses a duplicate target: its references must keep naming it
    for path in id_files if renamed else []:
        loaded = load_json(path, 20_000_000)
        if loaded and isinstance(loaded[0], dict) and Path(str(loaded[0].get("scene"))).name in renamed:
            out += rewrite_json(path, lambda o, ed: ed.put(o, "scene", lambda s: str(Path(s).with_name(renamed[Path(s).name])), "scene"), "N", loaded)
    unique, targets = {}, set()
    for c in out:                                       # overlapping roots plan one change twice; two sources for one target are a conflict
        if (c.kind, c.path, c.what) not in unique:
            c.kind, c.apply = ("conflict", None) if c.kind == "rename" and c.target in targets else (c.kind, c.apply)
            targets.add(c.target) if c.kind == "rename" else None
            unique[(c.kind, c.path, c.what)] = c
    return list(unique.values())

def execute(changes: list[Change]) -> list[str]:
    """Applies the changes (rewrites first, then renames from the deepest path up); returns the error messages."""
    errors = []
    for c in sorted((c for c in changes if c.apply), key=lambda c: (c.kind != "rewrite", -len(c.path.parts))):
        try:
            c.apply()
        except OSError as e:
            errors.append(f"{c.path}: {e}")
    return errors

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Migrates local data to the English names of feature 014 (dry run unless --apply).")
    ap.add_argument("roots", nargs="+", metavar="ROOT")
    ap.add_argument("--apply", action="store_true", help="execute the plan (default: only print it)")
    ap.add_argument("--rename-folders", action="store_true", help="also rename the folders you named yourself and the fixed work subfolders")
    args = ap.parse_args(argv)
    roots = [Path(r) for r in args.roots]
    if not all(r.is_dir() for r in roots):
        print(f"not a folder: {[str(r) for r in roots if not r.is_dir()]}", file=sys.stderr)
        return 2
    changes = plan(roots, args.rename_folders)
    print("\n".join(c.line() for c in changes))
    errors = execute(changes) if args.apply else []
    print("\n".join(f"error: {e}" for e in errors), file=sys.stderr) if errors else None
    kinds = Counter(c.kind for c in changes)
    print(f"summary: {kinds['rename']} renames, {kinds['rewrite']} rewrites, {kinds['keep']} left as is or needing a switch, {kinds['conflict']} conflicts, {len(errors)} errors "
          f"({'applied' if args.apply else 'dry run, nothing changed; add --apply'})")
    print("by block: " + ", ".join(f"{b} {n}" for b, n in sorted(Counter(c.block for c in changes if c.apply).items())))
    return 1 if errors or kinds["conflict"] else 0

if __name__ == "__main__":
    sys.exit(main())
