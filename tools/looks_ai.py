#!/usr/bin/env python3
"""One command for a scene: pick the best video frames per player, generate sharp back/front views with the image AI, lay them onto the avatars.

Steps (each can be called individually with its own tool):
  1. tools/photo_candidates.py   crops per player and view   -> WORK_DIR/candidates
     tools/team_text.py + team_detect.py   detect team colours and back lettering ourselves -> WORK_DIR/teams.json
  2. tools/photo_ai.py           image AI (paid, with cache, cost limit) -> WORK_DIR/ai
  3. tools/looks_from_photo.py   lay the views onto the avatars      -> OUTPUT_SCENE

Usage:
    .venv/bin/python tools/looks_ai.py VIDEO DETECTIONS.json CAMERA.json BACKGROUND.png SCENE_DIR MESH.pkl --work-dir WORK_DIR --output OUTPUT_SCENE
        [--teams TEAMS.json] [--views back,front] [--model M] [--fallback M] [--max-cost 3.0] [--dry-run]
--dry-run: choose the crops and print the costs, no call to the AI, no output scene.
SCENE_DIR: scene with cleaned video texture (looks.png, 4×; tools/looks_clean.py --keep-print).
Team data (colours, long sleeves, back lettering) is detected by tools/team_detect.py itself and stored in WORK_DIR/teams.json; to correct it, edit that file
(it is not overwritten, except with --redo) or pass your own with --teams.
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
    work = Path(a.work_dir)
    cands = work / "candidates"
    if a.redo or not (cands / "index.json").exists():
        photo_candidates.main(a.video, a.detections, a.camera, a.background, a.scene, str(cands), set(), a.min_height, a.min_frontal)
    # A dry run must not trigger any model calls and must not block a later
    # regular detection with the incomplete planning data.
    teams = Path(a.teams) if a.teams else work / ("teams.plan.json" if a.dry_run else "teams.json")
    if not a.teams and (a.redo or not teams.exists()):
        team_text.main([(a.video, a.detections, a.camera, a.background, a.scene)], str(work / "team-text"), 40)
        team_detect.main(a.scene, str(teams), str(work / "team-text"), str(cands), not a.dry_run, infer=not a.dry_run)
    ai = argparse.Namespace(candidates=str(cands), teams=str(teams), output=str(work / "ai"), views=a.views, players=None,
                            model=a.model, fallback=a.fallback, max_cost=a.max_cost, dry_run=a.dry_run)
    photo_ai.cmd_run(ai)
    if a.dry_run:
        return
    looks_from_photo.all_players(a.scene, work / "ai", a.mesh, a.output)
    print(f"Done: {a.output} (viewer:spieler.html?match={Path(a.output).name}&player=PLAYER)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("video", "detections", "camera", "background", "scene", "mesh"):
        ap.add_argument(name)
    ap.add_argument("--teams", help="own team data instead of the detected ones")
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--views", default=",".join(photo_ai.VIEWS))
    ap.add_argument("--model", default=photo_ai.MODEL)
    ap.add_argument("--fallback", default=photo_ai.FALLBACK)
    ap.add_argument("--max-cost", type=float, default=photo_ai.MAX_COST, dest="max_cost")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-height", type=int, default=36, dest="min_height", help="smallest player height (pixels) for a crop")
    ap.add_argument("--min-frontal", type=float, default=0.7, dest="min_frontal", help="smallest frontality (cos) of the torso towards the desired side")
    ap.add_argument("--redo", action="store_true", help="choose the crops anew, even if they already exist")
    main(ap.parse_args())
