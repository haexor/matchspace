#!/usr/bin/env python3
"""Body parts of a player not through each other, on a built scene (feature 026; contract specs/026-body-collision/contracts/body-collision-cli.md).

    python tools/body_collision.py SCENE_DIR --measure [--players ID,ID,…] [--json FILE] [--presets PRESETS.json]

--measure prints, per player, the pairs of body parts that may not touch and overlap by more than 1 cm, with the frames and the deepest
overlap, and the totals (tools/self_collision.py); with --json the measure is also written to FILE. Each player gets the body model of the
preset their figure wears (web/models/player/presets.json, or --presets). The correction of the poses follows with user story 2.

Exit status: 0 measured (whatever it finds); 1 the scene is not readable or no player's preset has a body model (rebuild the templates
with tools/template_build.py); 2 wrong arguments.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import self_collision  # noqa: E402


def print_measure(report):
    total = report["total"]
    share = total["overlapping"] / max(total["measured"], 1)
    print(f"{total['measured']} player frames measured; {total['overlapping']} ({share:.1%}) with two body parts more than "
          f"{report['tolerance'] * 100:.0f} cm in each other")
    for player in sorted(report["players"], key=lambda p: -sum(q["frames"] for q in p["pairs"])):
        if player["pairs"]:
            pairs = ", ".join(f"{q['pair']} {q['frames']} ({q['deepest'] * 100:.1f} cm)" for q in player["pairs"][:4])
            print(f"  {player['id']:16s} {player['preset']:22s} {pairs}")
    for s in report["skipped"]:
        print(f"  skipped {s['id']} (preset {s['preset']}): {s['reason']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--measure", action="store_true", help="only measure (the correction follows with user story 2)")
    ap.add_argument("--players", help="only these players (comma-separated ids)")
    ap.add_argument("--json", help="also write the measure to this file")
    ap.add_argument("--presets", help="presets listing with the body models (default web/models/player/presets.json)")
    a = ap.parse_args(argv)
    if not a.measure:
        ap.error("only --measure is available yet; the correction follows with user story 2")
    try:
        presets = self_collision.listing(a.presets)
        meta, players, joints, present = self_collision.load_poses(a.scene)
    except (OSError, ValueError, KeyError) as err:
        print(f"the scene or the presets listing is not readable: {err}", file=sys.stderr)
        return 1
    if a.players:
        wanted = set(a.players.split(","))
        keep = [k for k, p in enumerate(players) if p["id"] in wanted]
        players, joints, present = [players[k] for k in keep], joints[:, keep], present[:, keep]
    report = self_collision.measure_joints(meta, players, joints, present, presets)[0]
    print_measure(report)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(report, indent=1))
    if players and not report["players"]:
        print("no player's preset has a body model: rebuild the templates with tools/template_build.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
