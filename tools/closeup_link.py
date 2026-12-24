#!/usr/bin/env python3
"""Links close-up sightings (tools/closeups.py) to the players of a broadcast scene (feature 032): the faces of the close-ups become the
players' faces (tools/face_atlas.py --closeups), their back names and numbers enter the scene identities.

  1. Persons across the video: sightings of the same team are one person when their back names agree (a misread letter allowed), or
     when their numbers agree and no back names contradict. A person whose sightings read two different numbers has no number.
  2. Links: a person links to the scene player of the same team and the same shirt number (meta.json entities, tools/jersey_identity.py).
     Only one-to-one: a number that two persons of a team carry, or two players of the scene, gives no link (ambiguous, listed).
  3. Every link is a proposal (confirmed false) until the owner confirms it (--confirm). Where the scene has no number for a player the
     owner may link by hand (--set PLAYER=ITEM,ITEM): such a link is confirmed. Confirmed links stay when the links are proposed again.

Writes the links into CLOSEUPS.json (`links[]`: scene, player, items, number, name, confidence, confirmed) and lists them.

Usage:
    .venv/bin/python tools/closeup_link.py CLOSEUPS.json SCENE_DIR [--confirm PLAYER ...] [--set PLAYER=ITEM,ITEM ...]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402
from closeups import similar_names  # noqa: E402
from own_scene import TEAM_OF_COLOUR  # noqa: E402


def persons(items):
    """Groups of sighting ids that show the same person (lists, in item order)."""
    parent = list(range(len(items)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def same(a, b):
        if a.get("team") is None or a.get("team") != b.get("team"):
            return False
        names = a.get("name"), b.get("name")
        if all(names):
            return similar_names(*names)
        return a.get("number") is not None and a.get("number") == b.get("number")

    for i, a in enumerate(items):
        for j in range(i):
            if same(a, items[j]):
                parent[root(i)] = root(j)
    groups = {}
    for i in range(len(items)):
        groups.setdefault(root(i), []).append(i)
    out = []
    for members in groups.values():
        names = [items[i]["name"] for i in members if items[i].get("name")]
        # a misread name joins by similarity; a different name joined only through a number means two persons share it: not one
        if any(not similar_names(names[0], n) for n in names[1:]):
            out.extend([i] for i in members)
        else:
            out.append(members)
    return [[items[i]["id"] for i in g] for g in out]


def person_facts(group, by_id):
    """(team, number or None, name or None, confidence) of one person."""
    team = TEAM_OF_COLOUR.get(by_id[group[0]].get("team"))
    numbers = {by_id[i]["number"] for i in group if by_id[i].get("number") is not None}
    number = numbers.pop() if len(numbers) == 1 else None
    names = [(by_id[i]["name"], by_id[i].get("nameConf", 0)) for i in group if by_id[i].get("name")]
    name = max(names, key=lambda n: n[1])[0] if names else None
    confs = [by_id[i].get("numberConf", 0) for i in group if by_id[i].get("number") == number] if number is not None else []
    return team, number, name, round(max(confs), 3) if confs else 0.0


def propose(closeups, meta, scene):
    """Proposed links for the players of one scene and the persons left ambiguous: (links, ambiguous [(team, number, reason)])."""
    by_id = {i["id"]: i for i in closeups.get("items", [])}
    players = {}
    for e in meta.get("entities", []):
        if e.get("kind") == "player" and e.get("number") is not None:
            players.setdefault((e.get("team"), int(e["number"])), []).append(e["id"])
    found = {}
    for group in persons(closeups.get("items", [])):
        team, number, name, conf = person_facts(group, by_id)
        if team is not None and number is not None:
            found.setdefault((team, number), []).append((group, name, conf))
    links, ambiguous = [], []
    for key, people in sorted(found.items()):
        targets = players.get(key, [])
        if len(people) > 1:
            ambiguous.append((*key, f"{len(people)} close-up persons carry this number"))
        elif len(targets) > 1:
            ambiguous.append((*key, f"{len(targets)} scene players carry this number"))
        elif targets:
            group, name, conf = people[0]
            links.append({"scene": scene, "player": targets[0], "items": group, "number": key[1], "name": name, "confidence": conf,
                          "confirmed": False})
    return links, ambiguous


def merge(old, new, scene):
    """New proposals for the scene; links of other scenes and confirmed links of this one stay (the owner's word is kept)."""
    kept = [link for link in old if link.get("scene") != scene or link.get("confirmed")]
    mine = [link for link in kept if link.get("scene") == scene]
    taken = {link["player"] for link in mine}
    used = {i for link in mine for i in link["items"]}      # one sighting is one person: not proposed for a second player
    return kept + [link for link in new if link["player"] not in taken and used.isdisjoint(link["items"])]


def confirm(links, scene, players):
    missing = set(players) - {link["player"] for link in links if link.get("scene") == scene}
    if missing:
        raise SystemExit(f"no proposed link for {', '.join(sorted(missing))}")
    for link in links:
        if link.get("scene") == scene and link["player"] in players:
            link["confirmed"] = True


def set_by_hand(links, scene, spec, by_id):
    player, _, ids = spec.partition("=")
    items = [i for i in ids.split(",") if i]
    unknown = [i for i in items if i not in by_id]
    if not player or not items or unknown:
        raise SystemExit(f"--set {spec}: give PLAYER=ITEM,ITEM with known sighting ids" + (f" (unknown: {unknown})" if unknown else ""))
    def replaced(link):   # the player's earlier link, and proposals that give one of these sightings to someone else
        return link.get("scene") == scene and (link["player"] == player or not link["confirmed"] and not set(items).isdisjoint(link["items"]))

    links[:] = [link for link in links if not replaced(link)]
    names = [by_id[i]["name"] for i in items if by_id[i].get("name")]
    numbers = {by_id[i]["number"] for i in items if by_id[i].get("number") is not None}
    links.append({"scene": scene, "player": player, "items": items, "number": numbers.pop() if len(numbers) == 1 else None,
                  "name": names[0] if names else None, "confidence": None, "confirmed": True, "byHand": True})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("closeups")
    ap.add_argument("scene")
    ap.add_argument("--confirm", nargs="*", default=[], help="players whose proposed link the owner confirms")
    ap.add_argument("--set", nargs="*", default=[], dest="by_hand", help="PLAYER=ITEM,ITEM: a link the owner makes by hand")
    a = ap.parse_args(argv)
    path, scene_dir = Path(a.closeups), Path(a.scene)
    closeups = json.loads(path.read_text())
    meta = json.loads((scene_dir / "meta.json").read_text())
    scene = scene_dir.name
    new, ambiguous = propose(closeups, meta, scene)
    links = merge(closeups.get("links", []), new, scene)
    by_id = {i["id"]: i for i in closeups.get("items", [])}
    for spec in a.by_hand:
        set_by_hand(links, scene, spec, by_id)
    confirm(links, scene, a.confirm)
    closeups["links"] = links
    atomic_write.write_json(path, closeups, indent=1)
    mine = [link for link in links if link.get("scene") == scene]
    print(f"{scene}: {len(mine)} links ({sum(1 for link in mine if link['confirmed'])} confirmed)")
    for link in sorted(mine, key=lambda link: link["player"]):
        state = "confirmed" if link["confirmed"] else "proposed"
        print(f"  {link['player']:16s} <- {', '.join(link['items'])}  number {link['number']} name {link['name']}  {state}")
    for team, number, reason in ambiguous:
        print(f"  ambiguous: {team} {number}: {reason}")


if __name__ == "__main__":
    main()
