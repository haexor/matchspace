"""Puts one finished scene on the server of the scene service and adds it to its game (specs/040-scene-service-hosting).

    python3 tools/scene_upload.py web/data/SCENE --team TEAM_ID --opponent "SV Gäste" --date 2026-11-01 --minute 14 --to USER@HOST:/path/to/data

SCENE is the name under which the scene appears. TEAM_ID is the id of the team in vereinsfunk. --to is the data folder of the service
(games/ and scenes/ exist in it); a local folder works too. Sending a scene again replaces it. Needs rsync, and ssh for a remote folder.

Only the files directly in the scene's folder are copied: the service delivers no others, and the folders next to them can hold footage.

Tests: tests/test_scene_upload.py.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import unicodedata
import uuid
from datetime import date
from pathlib import Path

import scene_service


def name(text: str) -> str:
    if not scene_service.NAME.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r}: only letters without accents, digits, '.', '_' and '-'")
    return text


def day(text: str) -> str:
    if date.fromisoformat(text).isoformat() != text:
        raise ValueError(text)
    return text


def team(text: str) -> str:
    return str(uuid.UUID(text))


def plain(text: str) -> str:
    """A file name part from a club's name."""
    letters = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return "-".join("".join(sign if sign.isalnum() else " " for sign in letters).split())


def rsync(*args: str) -> None:
    # -p makes --chmod hold whatever the server's umask is; the service reads as another user
    subprocess.run(["rsync", "-p", "--chmod=D755,F644", *args], check=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--team", required=True, type=team)
    parser.add_argument("--opponent", required=True)
    parser.add_argument("--date", required=True, type=day)
    parser.add_argument("--minute", required=True, type=int)
    parser.add_argument("--title")
    parser.add_argument("--game", type=name, help="default: date, team and opponent")
    parser.add_argument("--to", required=True)
    args = parser.parse_args(argv)
    scene = args.folder.absolute().name  # not resolved: web/data/SCENE links to a folder called "web"
    if scene == "web" or not scene_service.NAME.fullmatch(scene) or not (args.folder / "scene.json").is_file():
        parser.error(f"{args.folder}: not a finished scene (web/data/SCENE: scene.json and a name of its own, not the build folder 'web')")
    game = args.game or f"{args.date}-{args.team[:8]}-{plain(args.opponent)}"
    target = args.to.rstrip("/")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / f"{game}.json"
        rsync("-rL", "--include=*.json", "--exclude=*", f"{target}/games/", folder)
        for other in Path(folder).glob("*.json"):  # one folder per scene name on the server, for all games and teams
            if other != file and any(one["id"] == scene for one in json.loads(other.read_text())["scenes"]):
                parser.error(f"the server already has a scene {scene} in game {other.stem}: give the folder another name")
        content = json.loads(file.read_text()) if file.exists() else {"scenes": []}
        if content.get("teamId", args.team) != args.team:
            parser.error(f"game {game} belongs to another team")
        others = [entry for entry in content["scenes"] if entry["id"] != scene]
        title = args.title or next((one.get("title") for one in content["scenes"] if one["id"] == scene), None)
        entry = {"id": scene, "matchMinute": args.minute, **({"title": title} if title else {})}
        content = {"teamId": args.team, "opponentName": args.opponent, "playedOn": args.date,
                   "scenes": sorted([*others, entry], key=lambda one: (one["matchMinute"], one["id"]))}
        rsync("-rtL", "--delay-updates", "--delete-delay", "--exclude=*/", "--exclude=.*", "--progress", f"{args.folder}/", f"{target}/scenes/{scene}/")
        file.write_text(json.dumps(content, ensure_ascii=False, indent=2))
        rsync(str(file), f"{target}/games/{file.name}")  # last: the game names the scene only once its files are there
    print(f"{scene} is part of game {game}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
