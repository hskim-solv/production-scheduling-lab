import unittest

from scheduling import example, simulate


class Scheduling(unittest.TestCase):
    def test_example(self):
        r = simulate(example)
        self.assertEqual(
            (r["baseline"], r["candidate"], r["sequence"], r["status"]),
            (14, 0, ["B", "C", "A"], "needs_review"),
        )

    def test_impossible_due_date(self):
        r = simulate([("X", 4, 1), ("Y", 1, 2)])
        self.assertEqual((r["baseline"], r["candidate"]), (6, 4))

    def test_tie(self):
        r = simulate([("B", 1, 4), ("A", 2, 5)])
        self.assertEqual((r["status"], r["sequence"]), ("keep_original", ["B", "A"]))

    def test_bad_data(self):
        for bad in [
            [],
            [("A", 2, 2), ("A", 1, 3)],
            [("A", 0, 4)],
            [("X", 2, None)],
            [("X", True, 1)],
            [("X", 2, -1)],
            [(str(i), 1, 1) for i in range(15)],
        ]:
            with self.subTest(case=bad):
                r = simulate(bad)
                self.assertEqual(r["status"], "invalid")
                self.assertNotIn("sequence", r)

    def test_review(self):
        self.assertEqual(simulate(example, True)["status"], "reviewed_simulation")
        self.assertEqual(simulate(example, "yes")["status"], "needs_review")
