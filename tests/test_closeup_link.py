"""Links of close-up sightings to scene players (tools/closeup_link.py): made-up sightings and scene entities."""
import unittest

from tests import helpers  # noqa: F401  (makes tools/ importable)
import closeup_link as L

OWN, OPP = 0, 1      # colour classes of tools/veo_colors.py: 0 own, 1 opponent


def item(id_, team, number=None, name=None, conf=0.8):
    return {"id": id_, "team": team, "number": number, "numberConf": conf if number else 0.0, "name": name, "nameConf": 0.7 if name else 0.0}


def meta(*players):
    return {"entities": [{"id": "ball", "kind": "ball"}] + [{"id": f"{t}-{n}", "kind": "player", "team": t, "number": n} for t, n in players]
            + [{"id": "own-1001", "kind": "player", "team": "own", "label": "S1"}]}


class PersonsTest(unittest.TestCase):
    def test_same_name_or_same_number_is_one_person(self):
        items = [item("a", OPP, 3, "MUSTERGAARD"), item("b", OPP, None, "MUSTERGARD"), item("c", OPP, 3), item("d", OPP, 2, "BEISPIEL")]
        self.assertEqual(L.persons(items), [["a", "b", "c"], ["d"]])

    def test_same_number_other_team_is_another_person(self):
        self.assertEqual(L.persons([item("a", OPP, 3), item("b", OWN, 3)]), [["a"], ["b"]])

    def test_a_number_shared_by_two_names_joins_no_one(self):
        items = [item("a", OPP, 3, "MUSTERGAARD"), item("b", OPP, 3), item("c", OPP, 3, "BEISPIEL")]
        self.assertEqual(sorted(L.persons(items)), [["a"], ["b"], ["c"]])

    def test_no_team_is_no_one(self):
        self.assertEqual(L.persons([item("a", None, 3), item("b", None, 3)]), [["a"], ["b"]])


class ProposeTest(unittest.TestCase):
    def test_links_by_team_and_number(self):
        closeups = {"items": [item("a", OPP, 3, "MUSTERGAARD", 0.6), item("b", OPP, 3, conf=0.9), item("c", OWN, 9)]}
        links, ambiguous = L.propose(closeups, meta(("opponent", 3), ("own", 9)), "s")
        self.assertEqual([(x["player"], x["items"], x["name"], x["confidence"], x["confirmed"]) for x in links],
                         [("opponent-3", ["a", "b"], "MUSTERGAARD", 0.9, False), ("own-9", ["c"], None, 0.8, False)])
        self.assertEqual(ambiguous, [])

    def test_same_number_other_team_is_rejected(self):
        links, _ = L.propose({"items": [item("a", OWN, 3)]}, meta(("opponent", 3)), "s")
        self.assertEqual(links, [])

    def test_ambiguous_links_are_not_used(self):
        closeups = {"items": [item("a", OPP, 3, "MUSTERGAARD"), item("b", OPP, 3, "BEISPIEL")]}
        links, ambiguous = L.propose(closeups, meta(("opponent", 3)), "s")
        self.assertEqual(links, [])
        self.assertEqual(ambiguous, [("opponent", 3, "2 close-up persons carry this number")])
        links, ambiguous = L.propose({"items": [item("a", OPP, 3)]}, meta(("opponent", 3), ("opponent", 3)), "s")
        self.assertEqual((links, ambiguous[0][2]), ([], "2 scene players carry this number"))

    def test_two_numbers_read_for_one_person_give_none(self):
        links, _ = L.propose({"items": [item("a", OPP, 3, "MUSTERGAARD"), item("b", OPP, 8, "MUSTERGAARD")]}, meta(("opponent", 3)), "s")
        self.assertEqual(links, [])


class OwnerTest(unittest.TestCase):
    def test_confirmed_links_stay_when_proposed_again(self):
        old = [{"scene": "s", "player": "opponent-3", "items": ["x"], "confirmed": True},
               {"scene": "s", "player": "own-9", "items": ["c"], "confirmed": False},
               {"scene": "t", "player": "own-9", "items": ["c"], "confirmed": False}]
        new = [{"scene": "s", "player": "opponent-3", "items": ["a"], "confirmed": False},
               {"scene": "s", "player": "own-7", "items": ["d"], "confirmed": False}]
        merged = L.merge(old, new, "s")
        self.assertEqual([(x["scene"], x["player"], x["items"]) for x in merged],
                         [("s", "opponent-3", ["x"]), ("t", "own-9", ["c"]), ("s", "own-7", ["d"])])

    def test_confirm_and_set_by_hand(self):
        links = [{"scene": "s", "player": "own-9", "items": ["c"], "confirmed": False}]
        L.confirm(links, "s", ["own-9"])
        self.assertTrue(links[0]["confirmed"])
        with self.assertRaises(SystemExit):
            L.confirm(links, "s", ["own-4"])
        by_id = {"a": item("a", OPP, None, "BEISPIEL"), "b": item("b", OPP, 2)}
        L.set_by_hand(links, "s", "opponent-1001=a,b", by_id)
        self.assertEqual(links[-1], {"scene": "s", "player": "opponent-1001", "items": ["a", "b"], "number": 2, "name": "BEISPIEL",
                                     "confidence": None, "confirmed": True, "byHand": True})
        with self.assertRaises(SystemExit):
            L.set_by_hand(links, "s", "opponent-1001=zz", by_id)

    def test_a_link_by_hand_takes_its_sightings_from_proposals(self):
        links = [{"scene": "s", "player": "own-9", "items": ["a"], "confirmed": False},
                 {"scene": "t", "player": "own-9", "items": ["a"], "confirmed": False}]
        L.set_by_hand(links, "s", "own-7=a", {"a": item("a", OPP, 2)})
        self.assertEqual([(x["scene"], x["player"]) for x in links], [("t", "own-9"), ("s", "own-7")])


class ConfirmedSightingTest(unittest.TestCase):
    def test_a_confirmed_sighting_is_not_proposed_for_a_second_player(self):
        old = [{"scene": "s", "player": "own-1001", "items": ["a"], "confirmed": True}]
        new = [{"scene": "s", "player": "own-9", "items": ["a"], "confirmed": False}]
        self.assertEqual(L.merge(old, new, "s"), old)


if __name__ == "__main__":
    unittest.main()
