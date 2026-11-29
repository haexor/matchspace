import unittest

from tests import helpers  # noqa: F401  (makes tools/ importable)
import reference as ref
from tests.test_reference import answer, identity, part, spot


def two_spots():
    """a and b cross at frame 30 and again at frame 70, each time proposed unchanged, so a stays one person."""
    ident = identity(a=("own", range(100), 0), b=("own", range(100), 1))
    s1 = spot("s1", 30, [part("a", "A", 29, 0), part("b", "B", 29, 1)], [part("a", "A", 30, 0), part("b", "B", 30, 1)])
    s2 = spot("s2", 70, [part("a", "A", 69, 0), part("b", "B", 69, 1)], [part("a", "A", 70, 0), part("b", "B", 70, 1)])
    return ident, [s1, s2]


class NumberClashTest(unittest.TestCase):
    def test_two_different_numbers_for_one_person_are_reported(self):
        ident, spots = two_spots()
        answers = [answer("s1", "proposed", numbers={"A": 7}), answer("s2", "proposed", numbers={"A": 9})]
        p = ref.persons(ident, spots, answers)
        warnings = ref.conflicts(ident, p)
        self.assertTrue(any("different numbers: 7, 9" in w for w in warnings), warnings)

    def test_same_number_twice_is_no_conflict(self):
        ident, spots = two_spots()
        answers = [answer("s1", "proposed", numbers={"A": 7}), answer("s2", "proposed", numbers={"A": 7})]
        p = ref.persons(ident, spots, answers)
        self.assertEqual(p.number_clash, {})
        self.assertFalse(any("different numbers" in w for w in ref.conflicts(ident, p)))

    def test_number_of_the_person_is_still_the_last_answer(self):
        ident, spots = two_spots()
        answers = [answer("s1", "proposed", numbers={"A": 7}), answer("s2", "proposed", numbers={"A": 9})]
        p = ref.persons(ident, spots, answers)
        self.assertEqual(sorted(p.number.values()), [9])


if __name__ == "__main__":
    unittest.main()
