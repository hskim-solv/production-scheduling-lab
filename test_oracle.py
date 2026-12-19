import unittest
from itertools import permutations
from random import Random

from scheduling import optimal, simulate, tardiness


class OracleTests(unittest.TestCase):
    def test_140_small_instances(self):
        rng = Random(20261219)
        for size in range(1, 8):
            for _ in range(20):
                jobs = [
                    (str(i), rng.randint(1, 10), rng.randint(0, 40))
                    for i in range(size)
                ]
                oracle = min(permutations(jobs), key=tardiness)
                loss, best = optimal(jobs)
                self.assertEqual((loss, best), (tardiness(oracle), list(oracle)))

    def test_14_job_boundary(self):
        jobs = [(str(i), 1, 0) for i in range(14)]
        self.assertEqual(simulate(jobs)["candidate"], 105)

    def test_one_order_can_get_worse(self):
        jobs = [("X", 4, 1), ("Y", 1, 2)]
        result = simulate(jobs)
        self.assertEqual(result["sequence"], ["Y", "X"])
        self.assertEqual(result["status"], "needs_review")
        from cli import explain

        report = explain(jobs)
        self.assertEqual(report["job_tardiness"], {"X": [3, 4], "Y": [3, 0]})
        self.assertEqual(report["worse_off"], ["X"])

    def test_invalid_input_has_no_recommendation(self):
        from cli import explain

        self.assertNotIn("order", explain([["A", 0, 1]]))
