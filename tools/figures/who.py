#!/usr/bin/env python3
"""Who is who: players known from other scenes of the same match take their pictures from there, for the others everything is laid out for new ones.

    .venv/bin/python tools/figures/who.py SCENE.json          (after traits.py)

photos/PLAYER links to a folder with front.png and back.png. Links that exist stay (set by hand or by an earlier run). new/ holds what tools/photo_ai.py needs for the
players without pictures: PLAYER/VIEW.png, index.json, teams.json and overview.png to look at. This step never orders pictures, it prints the command. Goalkeepers and
referees wear a kit of their own: they are laid out only when the file of the teams describes it (TEAM-gk, referee).
who.json says per player what was found. Pairs a person confirmed lie in data/work/figures/people/MATCH.json as lists of "scene/player" and come first.
Tests: tests/test_figures_who.py.
"""
import argparse
import json
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import atomic_write  # noqa: E402
from figures import best_views, recognise, scene_file  # noqa: E402

PEOPLE = scene_file.OUTPUT / "people"
PICTURES = ("front.png", "back.png")
MIN_ARM = 8               # frames the forearm must be measured in
SLEEVES = {"black": "black long undershirt sleeves", "seen": "undershirt sleeves in exactly the colour the picture shows",
           "bare": "bare arms, no undershirt sleeves",
           "shirt": "tight long undershirt sleeves of the same colour as the shirt, covering both arms down to the wrists"}
TIGHTS = ", and black tights under the shorts covering both knees completely, no bare skin between shorts and socks"


@dataclass
class Match:
    """The earlier scenes of a match: their traits, what who.py found there, and the pairs a person confirmed."""

    traits: dict[str, dict] = field(default_factory=dict)
    found: dict[str, dict] = field(default_factory=dict)
    confirmed: list[list[str]] = field(default_factory=list)

    def links(self) -> list[tuple[str, str]]:
        by_step = [(f"{scene}/{player}", known) for scene, players in self.found.items() for player, entry in players.items() for known in entry["known"]]
        return [(a, b) for people in self.confirmed for a in people for b in people if a < b] + by_step      # what a person said comes first

    def of(self, name: str) -> dict:
        """The traits of "scene/player"."""
        scene, player = name.split("/", 1)
        return self.traits[scene][player]


def earlier_scenes(match: str, scene: str) -> Match:
    """All other scenes of the match that went through this step."""
    result = Match()
    for path in sorted(scene_file.OUTPUT.glob("*/who.json")):
        content = json.loads(path.read_text())
        if content["match"] == match and path.parent.name != scene:
            result.found[path.parent.name] = content["players"]
            result.traits[path.parent.name] = json.loads((path.parent / "traits.json").read_text())
    people = PEOPLE / f"{match}.json"
    result.confirmed = json.loads(people.read_text()) if people.exists() else []
    return result


def has_pictures(folder: Path) -> bool:
    return all((folder / name).exists() for name in PICTURES)


# ---------------------------------------------------------------- number, sleeves

def read_number(own: dict, known: list[dict]) -> int | None:
    """The shirt number: a safe reading here or in another scene, else what was read often and nearly without contradiction. None when nobody could read it."""
    safe = own["number"] or next((t["number"] for t in known if t["number"]), None)
    if safe:
        return safe
    sums = np.zeros(100)
    for traits in [own, *known]:
        for number, value in traits["numbers"].items():
            sums[int(number)] += value if number != "0" else 0
    top, share = int(sums.argmax()), sums.max() / max(sums.sum(), 1e-9)
    return top if (sums[top] >= 8 and share > 0.7) or (sums[top] >= 4 and share > 0.9) else None


def sleeves(traits: dict) -> str | None:
    """A key of SLEEVES. None when the forearm cannot be told from the grass behind it."""
    arm = traits.get("arm")
    if not arm or arm["n"] < MIN_ARM:
        return None
    if arm["dark"] >= 0.4:
        return "black"
    r, g, b = arm["rgb"]
    brightest, referee = max(arm["rgb"]), traits["team"] == "referee"
    if 0.95 * g < r < 3 * max(g, 1) and r > 1.3 * b and brightest > 55 and not referee:
        return "bare"
    if (r > 3 * max(g, 1) and r > 60) or referee:
        return "shirt"
    return "seen" if brightest > 60 and arm["dark"] < 0.1 else None


def all_sleeves(new: dict[str, dict], known: dict[str, list[dict]]) -> dict[str, tuple[str, bool]]:
    """{player: (key of SLEEVES, measured here)}. Too far away to tell: what other scenes say, else what most of the team wears."""
    measured = {player: sleeves(traits) for player, traits in new.items()}
    result = {}
    for player, own in measured.items():
        others = [s for s in map(sleeves, known[player]) if s] or [s for p, s in measured.items() if s and new[p]["team"] == new[player]["team"]]
        result[player] = (own, True) if own else (max(sorted(set(others)), key=others.count) if others else "black", False)
    return result


def wears_tights(traits: dict) -> bool:
    knee = traits.get("knee")
    return bool(knee and knee["n"] >= MIN_ARM and knee["dark"] >= 0.6)


# ---------------------------------------------------------------- pictures

def picture_name(player: str, new: dict[str, dict], numbers: dict[str, int | None]) -> str:
    """Folder of a new player's crops and pictures. tools/photo_ai.py reads the shirt number from this name, so a number that was read is in it."""
    if not numbers[player]:
        return player
    team = new[player]["team"]
    name = f"{team}-{numbers[player]}"
    twice = sum(new[p]["team"] == team and numbers[p] == numbers[player] for p in new) > 1
    return player if name != player and (name in new or twice) else name


def picture_folders(names: list[str]) -> set[Path]:
    """Where the pictures of these "scene/player" really lie."""
    return {(scene_file.OUTPUT / scene / "photos" / player).resolve() for scene, player in (name.split("/", 1) for name in names)}


def known_pictures(names: list[str]) -> Path | None:
    """The picture folder of a person from other scenes, one whose name holds the shirt number first."""

    def without_number(folder: Path) -> bool:
        last = folder.name.split("-")[-1]
        return not (last.isdigit() and len(last) < 3)

    return min((f for f in picture_folders(names) if has_pictures(f)), key=lambda f: (without_number(f), str(f)), default=None)


def kit_key(traits: dict) -> str:
    """Key of the player's kit in the file of the teams (tools/photo_ai.py knows the same names)."""
    return f"{traits['team']}-gk" if traits["keeper"] else str(traits["team"])


def link(target: Path, folder: Path) -> None:
    if folder.is_symlink():
        folder.unlink()
    folder.symlink_to(target.resolve(), target_is_directory=True)


def laid_out(folder: Path) -> dict[str, str]:
    """{player: name of their folder} of the last lay_out."""
    index = folder / "index.json"
    return {entry["player"]: name for name, entry in json.loads(index.read_text()).items()} if index.exists() else {}


def lay_out(config: scene_file.SceneFile, players: dict[str, str], new: dict[str, dict], who: dict[str, dict]) -> None:
    """Writes new/ for tools/photo_ai.py. players: {player: name of the folder}."""
    folder, index, crops = config.out / "new", {}, {}
    folder.mkdir(exist_ok=True)
    teams = json.loads(config.teams.read_text())
    bare = {player: kit_key(new[player]) for player in players if kit_key(new[player]) not in teams}
    if bare:
        print(f"no kit in {config.teams} for {', '.join(f'{player} ({key})' for player, key in bare.items())}: describe it there to get pictures of them")
    players = {player: name for player, name in players.items() if player not in bare}
    for player, name in players.items():
        crops[player] = best_views.best(config.player_dir(player))
        shutil.rmtree(folder / name, ignore_errors=True)
        (folder / name).mkdir()
        for view, crop in crops[player].items():
            cv2.imwrite(str(folder / name / f"{view}.png"), crop.picture)
        team, wears, tights = new[player]["team"], who[player]["sleeves"], wears_tights(new[player])
        index[name] = {"player": player, "team": team, "views": {view: crop.note() for view, crop in crops[player].items()}}
        kit = f"{kit_key(new[player])}-{wears}" + "-tights" * tights
        teams[kit] = {**teams[kit_key(new[player])], "extra": SLEEVES[wears] + TIGHTS * tights}
        index[name]["kit"] = kit
        if who[player]["number"]:
            index[name]["number"] = who[player]["number"]
    if players:
        cv2.imwrite(str(folder / "overview.png"), best_views.overview(crops))
    atomic_write.write_json(folder / "index.json", index, trailing_newline=True, indent=1)
    atomic_write.write_json(folder / "teams.json", teams, trailing_newline=True, indent=1, ensure_ascii=False)
    if not players:
        return
    print(f"{len(players)} without pictures: {', '.join(players)}\nlook at {folder / 'overview.png'}, then order (this costs money):")
    from_the_side = [name for name, entry in index.items() if not {"front", "back"} & set(entry["views"])]      # front and back are drawn from the side view
    for names, views in (([name for name in index if name not in from_the_side], "back,front"), (from_the_side, "back,front,left,right")):
        if names:
            print(f"  .venv/bin/python tools/photo_ai.py run {folder} {folder / 'teams.json'} --output {folder / 'ai'} --views {views} --players {' '.join(names)}")


def identify(config: scene_file.SceneFile) -> dict[str, dict]:
    """{player: number, known (names in other scenes), perhaps, distance, lead, sleeves, sleeves_measured} without touching any picture."""
    new, match = json.loads((config.out / "traits.json").read_text()), earlier_scenes(config.match, config.name)
    people = recognise.group(match.traits, match.links())
    groups, confirmed = {members[0]: members for members in people}, {}
    for player in new:
        friends = {name for group in match.confirmed if f"{config.name}/{player}" in group for name in group}
        first = next((members[0] for members in people if friends & set(members)), None)
        if first:
            confirmed[player] = first
    found = recognise.recognise(new, match.traits, people, confirmed) if people else {player: recognise.Match() for player in new}
    who = {}
    for player, result in found.items():
        members = groups.get(confirmed.get(player, result.best), [])
        sure = player in confirmed or result.sure
        near = not sure and result.distance is not None and result.distance < recognise.NEW
        who[player] = {"number": read_number(new[player], [match.of(name) for name in members] if sure else []), "known": members if sure else [],
                       "perhaps": members if near else [], "distance": result.distance, "lead": result.lead}
    for player, (kind, measured) in all_sleeves(new, {p: [match.of(name) for name in entry["known"]] for p, entry in who.items()}).items():
        who[player] |= {"sleeves": kind, "sleeves_measured": measured}
    return who


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene")
    config = scene_file.load(parser.parse_args(argv).scene)
    new, who = json.loads((config.out / "traits.json").read_text()), identify(config)
    numbers, missing = {player: entry["number"] for player, entry in who.items()}, {}
    config.photos.mkdir(parents=True, exist_ok=True)
    drawn, last = config.out / "new" / "ai", laid_out(config.out / "new")
    for player, entry in who.items():
        folder, known = config.photos / player, known_pictures(entry["known"])
        if has_pictures(folder):
            shown = folder.resolve()
            somebody_else = known and config.out.resolve() not in shown.parents and shown not in picture_folders(entry["known"])
            entry["pictures"] = "present, of somebody else" if somebody_else else "present"
        elif folder.is_dir() and not folder.is_symlink():
            entry["pictures"] = "incomplete"          # put there by hand: not touched
        elif player in last and has_pictures(drawn / last[player]):
            link(drawn / last[player], folder)
            entry["pictures"] = "new"
        elif known:
            link(known, folder)
            entry["pictures"] = "taken over"
        else:
            name = picture_name(player, new, numbers)
            taken = (drawn / name).exists() and last.get(player) != name       # pictures of somebody who had this number in an earlier run
            entry["pictures"], missing[player] = "missing", player if taken else name
        print(f"{player}: pictures {entry['pictures']}, number {entry['number']}, sleeves {entry['sleeves']}{'' if entry['sleeves_measured'] else ' (guessed)'}, "
              f"known as {', '.join(entry['known']) or '-'}, perhaps {', '.join(entry['perhaps']) or '-'}")
    atomic_write.write_json(config.out / "who.json", {"match": config.match, "players": who}, trailing_newline=True, indent=1)
    if missing:
        lay_out(config, missing, new, who)
    return 0


if __name__ == "__main__":
    sys.exit(main())
