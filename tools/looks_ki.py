#!/usr/bin/env python3
"""One command for a scene: pick the best video frames per player, generate sharp back/front views with the image AI, lay them onto the avatars.

Steps (each can be called individually with its own tool):
  1. tools/photo_candidates.py   crops per player and view   -> ARBEIT/kandidaten
     tools/team_text.py + team_detect.py   detect team colours and back lettering ourselves -> ARBEIT/teams.json
  2. tools/photo_ai.py           image AI (paid, with cache, cost limit) -> ARBEIT/ki
  3. tools/looks_from_photo.py   lay the views onto the avatars      -> AUSGABESZENE

Usage:
    .venv/bin/python tools/looks_ki.py VIDEO DETEKTIONEN.json KAMERA.json HINTERGRUND.png SZENENORDNER NETZ.pkl --arbeit ORDNER --ausgabe AUSGABESZENE
        [--teams TEAMS.json] [--ansichten hinten,vorn] [--modell M] [--ersatz M] [--max-kosten 3.0] [--trocken]
--trocken: choose the crops and print the costs, no call to the AI, no output scene.
SZENENORDNER: scene with cleaned video texture (looks.png, 4×; tools/looks_clean.py --aufdruck-behalten).
Team data (colours, long sleeves, back lettering) is detected by tools/team_detect.py itself and stored in ARBEIT/teams.json; to correct it, edit that file
(it is not overwritten, except with --neu) or pass your own with --teams.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import looks_from_photo  # noqa: E402
import photo_ai  # noqa: E402
import photo_candidates  # noqa: E402
import team_detect  # noqa: E402
import team_text  # noqa: E402


def main(a):
    work = Path(a.arbeit)
    cands = work / "kandidaten"
    if a.neu or not (cands / "index.json").exists():
        photo_candidates.main(a.video, a.detektionen, a.kamera, a.hintergrund, a.szenenordner, str(cands), set(), a.min_hoehe, a.min_frontal)
    # A dry run must not trigger any model calls and must not block a later
    # regular detection with the incomplete planning data.
    teams = Path(a.teams) if a.teams else work / ("teams.plan.json" if a.trocken else "teams.json")
    if not a.teams and (a.neu or not teams.exists()):
        team_text.main([(a.video, a.detektionen, a.kamera, a.hintergrund, a.szenenordner)], str(work / "team-text"), 40)
        team_detect.main(a.szenenordner, str(teams), str(work / "team-text"), str(cands), not a.trocken, infer=not a.trocken)
    ai = argparse.Namespace(kandidaten=str(cands), teams=str(teams), ausgabe=str(work / "ki"), ansichten=a.ansichten, spieler=None,
                            modell=a.modell, ersatz=a.ersatz, max_kosten=a.max_kosten, trocken=a.trocken)
    photo_ai.cmd_lauf(ai)
    if a.trocken:
        return
    looks_from_photo.all_players(a.szenenordner, work / "ki", a.netz, a.ausgabe)
    print(f"Done: {a.ausgabe} (viewer:spieler.html?match={Path(a.ausgabe).name}&player=SPIELER)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("video", "detektionen", "kamera", "hintergrund", "szenenordner", "netz"):
        ap.add_argument(name)
    ap.add_argument("--teams", help="own team data instead of the detected ones")
    ap.add_argument("--arbeit", required=True)
    ap.add_argument("--ausgabe", required=True)
    ap.add_argument("--ansichten", default=",".join(photo_ai.VIEWS))
    ap.add_argument("--modell", default=photo_ai.MODEL)
    ap.add_argument("--ersatz", default=photo_ai.FALLBACK)
    ap.add_argument("--max-kosten", type=float, default=photo_ai.MAX_COST, dest="max_kosten")
    ap.add_argument("--trocken", action="store_true")
    ap.add_argument("--min-hoehe", type=int, default=36, dest="min_hoehe", help="smallest player height (pixels) for a crop")
    ap.add_argument("--min-frontal", type=float, default=0.7, dest="min_frontal", help="smallest frontality (cos) of the torso towards the desired side")
    ap.add_argument("--neu", action="store_true", help="choose the crops anew, even if they already exist")
    main(ap.parse_args())
