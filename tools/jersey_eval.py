#!/usr/bin/env python3
"""For checking only: how good are identity and shirt numbers of a scene? Measured against the own reference.

The truth is the assignment of the evaluation ({det}.identity.json), corrected at the disputed spots the
user decided in the review tool ({det}.reference.json; tools/review_spots.py, tools/reference.py).
Measured per detection, not via the position of the scene (specs/003-own-reference/contracts/eval-report.md):
  - identities per person (into how many players it falls apart), wrongly assigned time, person switches ≥ 1 s;
  - numbers: correct, wrong, unknown, for persons with a number given by the user;
  - coverage: open, unclear and orphaned spots, estimate from the control spots, repeats.
Veo is only a second opinion (--veo): the same metrics against Veo, matched via the raw ground points (without
offset), and a list of the spots where Veo and the reference see different switches. Writes nothing into
the scene.

Usage:
    .venv/bin/python tools/jersey_eval.py DETECTIONS.json CAMERA.json [--veo VEO_DIR VEO_ALIGN.json START_S] [--report REPORT.json] [--read-seconds S]
"""
import argparse
import json
import sys
from array import array
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import jersey_reader  # noqa: E402
import reference as ref  # noqa: E402

TEAMS = ("own", "opponent")
NEAR_SWITCH_S = 1.0   # s: switches according to the reference and according to Veo that lie this close together are the same one


def duplicate_frames(present: Mapping[str, set[int]], numbers: Mapping[str, int | None],
                     teams: Mapping[str, str]) -> int:
    """Frames in which two players of a team wear the same number."""
    holders: dict[tuple[str, int], list[str]] = {}
    for name, number in numbers.items():
        if number is not None:
            holders.setdefault((teams[name], number), []).append(name)
    bad: set[int] = set()
    for names in holders.values():
        for a in range(len(names)):
            for b in range(a + 1, len(names)):
                bad |= present[names[a]] & present[names[b]]
    return len(bad)


def _references(frames: Mapping[int, tuple | None]) -> list[tuple]:
    return [ref for _, ref in sorted(frames.items()) if ref is not None]


def wrong_time_share(matched: Mapping[str, Mapping[int, tuple | None]]) -> float:
    """Share of the assigned player frames whose reference is not the player's main person."""
    total = wrong = 0
    for frames in matched.values():
        refs = _references(frames)
        if refs:
            total += len(refs)
            wrong += len(refs) - Counter(refs).most_common(1)[0][1]
    return wrong / total if total else 0.0


def switches(matched: Mapping[str, Mapping[int, tuple | None]], fps: float) -> int:
    """Switches of the reference person within a player; stretches under 1 s do not count."""
    count = 0
    for frames in matched.values():
        runs: list[list] = []
        for ref in _references(frames):
            if runs and runs[-1][0] == ref:
                runs[-1][1] += 1
            else:
                runs.append([ref, 1])
        stable = [ref for ref, n in runs if n >= fps]
        count += sum(1 for a, b in zip(stable, stable[1:]) if a != b)
    return count


def load_scene(scene_dir: Path) -> tuple[dict, np.ndarray]:
    meta = json.loads((scene_dir / "meta.json").read_text())
    tr = meta["tracks"]
    data = array("h")
    with open(scene_dir / tr["file"], "rb") as f:
        data.frombytes(f.read())
    xy = np.array(data, float).reshape(meta["frames"], len(meta["entities"]), 3)[:, :, :2]
    return meta, np.where(xy == tr["missing"], np.nan, xy * tr["scale"])


def reference(veo_dir: str, align_path: str):
    import veo_tracks   # Veo only here, in the checking tool
    align = json.loads(Path(align_path).read_text())
    tracks = veo_tracks.build_tracks(veo_tracks.load_export(veo_dir), align["H"])

    def at(t: float) -> dict:
        return {(tracks[k]["team"], tracks[k]["jersey"]): p
                for k, p in veo_tracks.positions_at(tracks, t + align["timeOffsetS"]) if tracks[k]["jersey"] >= 0}
    return at


def identity_metrics(matched: Mapping[str, Mapping[int, object]], fps: float) -> dict:
    """Identities per person (players that follow it for at least 1 s), wrongly assigned time, switches ≥ 1 s."""
    shared: dict = {}
    for name, frames in matched.items():
        for person, count in Counter(k for k in frames.values() if k is not None).items():
            if count >= fps:
                shared.setdefault(person, Counter())[name] = count
    identities = [len(v) for v in shared.values()]
    return {"identitiesPerPerson": round(float(np.mean(identities)), 2) if identities else None,
            "persons": len(shared), "wrongTimeShare": round(wrong_time_share(matched), 4), "switches": switches(matched, fps)}


def own_matched(identity: Mapping, persons: ref.Persons) -> dict[str, dict[int, object]]:
    """Players of the evaluation -> {frame: person of the reference or None (unclear, open)}."""
    return {name: {d[0]: persons.of.get(tuple(d)) for d in p["detections"]}
            for name, p in identity["players"].items() if p["team"] in TEAMS}


def number_report(identity: Mapping, matched: Mapping, persons: ref.Persons, fps: float) -> dict:
    """Numbers against the reference: per team persons (≥ 1 s), of those with a user number correct, wrong, unknown."""
    cover: dict = {}
    for name, frames in matched.items():
        for person, count in Counter(k for k in frames.values() if k is not None).items():
            cover.setdefault(person, Counter())[name] = count
    teams = {t: {"persons": 0, "correct": 0, "wrong": 0, "unknown": 0} for t in TEAMS}
    mismatches = []
    for person, c in cover.items():
        team = persons.team.get(person)
        if team not in teams or c.most_common(1)[0][1] < fps:
            continue
        teams[team]["persons"] += 1
        truth = persons.number.get(person)
        if truth is None:
            continue
        player = c.most_common(1)[0][0]
        number = identity["players"][player]["number"]
        key = "unknown" if number is None else ("correct" if number == truth else "wrong")
        teams[team][key] += 1
        if key == "wrong":
            mismatches.append({"player": player, "reference": truth, "read": number})
    wrong_players = []
    for name, frames in matched.items():
        number = identity["players"][name]["number"]
        main = Counter(k for k in frames.values() if k is not None).most_common(1)
        if number is not None and main and persons.number.get(main[0][0]) not in (None, number):
            wrong_players.append({"player": name, "reference": persons.number[main[0][0]], "read": number})
    return {"teams": teams, "playersWithNumber": sum(1 for p in identity["players"].values() if p["number"] is not None),
            "wrongPlayers": wrong_players, "mismatches": mismatches}


def coverage(spots: Sequence[ref.Spot], answers: Sequence[ref.Answer], persons: ref.Persons) -> dict:
    """How complete the reference is: spots, decided, unclear, open, orphaned; control spots; repeats."""
    ids = {s.id for s in spots}
    latest = {}
    for a in answers:
        if not a.repeat and a.spot in ids:
            latest[a.spot] = a
    by_id = {s.id: s for s in spots}
    controls = [s for s in spots if "control" in s.kinds]
    answered = [s for s in controls if s.id in latest]
    # a control the user could not judge says nothing about missed errors: it counts neither as an error nor in the estimate
    verdicts = [ref.mapping_of(s, latest[s.id]).get(s.after[0].letter) for s in answered]
    judged = sum(1 for v in verdicts if v != "unclear")
    errors = sum(1 for s, v in zip(answered, verdicts) if v not in (s.before[0].letter, "unclear"))
    repeats = [a for a in answers if a.repeat and a.spot in latest]
    agree = sum(1 for a in repeats if ref.mapping_of(by_id[a.spot], a) == ref.mapping_of(by_id[a.spot], latest[a.spot])
                and a.numbers == latest[a.spot].numbers)
    unclear = sum(1 for a in latest.values() if a.choice == "unclear" or "unclear" in a.mapping.values())
    auto = sum(1 for a in latest.values() if a.source == "auto")
    return {"spots": len(spots), "decided": len(latest) - unclear, "unclear": unclear, "open": len(spots) - len(latest),
            "auto": auto, "byHand": len(latest) - auto,
            "orphaned": sum(1 for a in answers if a.spot not in ids),
            "control": {"spots": len(controls), "answered": len(answered), "errorsFound": errors,
                        "missedRateEstimate": round(errors / judged, 3) if judged else None},
            "repeat": {"spots": len(repeats), "agree": agree}}


def _changes(matched: Mapping[str, Mapping[int, object]], fps: float) -> list[tuple[int, str, object, object]]:
    """Person switches ≥ 1 s per player: (frame, player, before, after)."""
    out = []
    for name, frames in matched.items():
        runs: list[list] = []
        for f in sorted(frames):
            k = frames[f]
            if k is None:
                continue
            if runs and runs[-1][0] == k:
                runs[-1][2] = f
            else:
                runs.append([k, f, f])
        stable = [r for r in runs if r[2] - r[1] >= fps]
        out += [(b[1], name, a[0], b[0]) for a, b in zip(stable, stable[1:]) if a[0] != b[0]]
    return out


def disagreements(own: Mapping, veo: Mapping, fps: float) -> list[dict]:
    """Switches that only the reference or only Veo sees (frame, player)."""
    a, b = _changes(own, fps), _changes(veo, fps)
    out = []
    for mine, other, who in ((a, b, "reference"), (b, a, "veo")):
        for f, name, before, after in mine:
            if not any(n == name and abs(g - f) <= NEAR_SWITCH_S * fps for g, n, _, _ in other):
                out.append({"frame": f, "player": name, "seenBy": who,
                            "from": before if who == "veo" else str(before), "to": after if who == "veo" else str(after)})
    return sorted(out, key=lambda d: (d["frame"], d["player"]))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("detections")
    ap.add_argument("camera")
    ap.add_argument("--veo", nargs=3, metavar=("VEO_DIR", "VEO_ALIGN", "START_S"))
    ap.add_argument("--report")
    ap.add_argument("--read-seconds", type=float)
    args = ap.parse_args(argv)
    report_path = jersey_reader.check_private_dir(args.report) if args.report else None
    for needed, made_by in ((Path(f"{args.detections}.identity.json"), "tools/veo_scene.py"), (Path(f"{args.detections}.reference.json"), "tools/review_spots.py")):
        if not needed.exists():
            sys.exit(f"{needed} is missing; run {made_by} first.")
    identity = json.loads(Path(f"{args.detections}.identity.json").read_text())
    data = json.loads(Path(f"{args.detections}.reference.json").read_text())
    spots, answers, _ = ref.from_json(data)
    if data.get("identityStamp") != identity.get("stamp"):
        print("Note: the spots belong to an older evaluation; run tools/review_spots.py first.", flush=True)
    fps = identity["fps"]
    persons = ref.persons(identity, spots, answers)
    matched = own_matched(identity, persons)
    present = {n: {d[0] for d in p["detections"]} for n, p in identity["players"].items() if p["team"] in TEAMS}
    numbers = {n: identity["players"][n]["number"] for n in present}
    report = {"scene": data["scene"], "reference": coverage(spots, answers, persons),
              "own": {**identity_metrics(matched, fps), **number_report(identity, matched, persons, fps)},
              "duplicateFrames": duplicate_frames(present, numbers, {n: identity["players"][n]["team"] for n in present}),
              "readSeconds": args.read_seconds}
    if args.veo:
        import review_spots
        import track_players
        det, _, _, ground = review_spots.load_scene(args.detections, args.camera, identity)
        at = reference(args.veo[0], args.veo[1])
        truth = [at(float(args.veo[2]) + fr["t"]) for fr in det["frames"]]
        positions = {n: {d[0]: np.asarray(ground[tuple(d)]) for d in identity["players"][n]["detections"]} for n in present}
        veo = track_players.match_reference(positions, truth)
        report["veo"] = {**identity_metrics(veo, fps), "disagreements": disagreements(matched, veo, fps)}
    c, o = report["reference"], report["own"]
    print(f"Reference: {c['spots']} spots, decided {c['decided']} (automatic {c['auto']}, by hand {c['byHand']}), unclear {c['unclear']}, open {c['open']}, orphaned {c['orphaned']}; "
          f"control {c['control']['errorsFound']} errors in {c['control']['answered']}; repeat {c['repeat']['agree']} of {c['repeat']['spots']} the same")
    for team, t in o["teams"].items():
        print(f"{team:9s} persons {t['persons']:2d}; with known number: correct {t['correct']}, wrong {t['wrong']}, unknown {t['unknown']}")
    print(f"own reference:  identities per person {o['identitiesPerPerson']}, wrongly assigned time {o['wrongTimeShare']:.1%}, "
          f"switches {o['switches']}; players with number {o['playersWithNumber']}, of which wrong {len(o['wrongPlayers'])}")
    if "veo" in report:
        v = report["veo"]
        print(f"per Veo:        identities per person {v['identitiesPerPerson']}, wrongly assigned time {v['wrongTimeShare']:.1%}, "
              f"switches {v['switches']}; disagreements {len(v['disagreements'])}")
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n")
        print(f"-> {report_path}")


if __name__ == "__main__":
    main()
