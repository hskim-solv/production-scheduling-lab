"""Independent checks for the unprotected, nonpreemptive shift model."""

from itertools import permutations, product
import unittest

from shift_feasibility import check_orders


def require(value, reason):
    if not value:
        raise AssertionError(reason)


def possible(durations, end, stop):
    # With zero release times and no setup, assigning each job to one of two
    # free windows is necessary and sufficient. No call to schedule().
    pre, post = min(stop[0], end), max(0, end - stop[1])
    for flags in product((0, 1), repeat=len(durations)):
        before = sum(n for n, flag in zip(durations, flags) if flag)
        if before <= pre and sum(durations) - before <= post:
            return True
    return False


def minute_search(jobs, end, stop):
    feasible = []
    forbidden = set(range(*stop))
    for order in permutations(jobs):
        cursor = loss = 0
        for _, length, due in order:
            while cursor + length <= end and forbidden.intersection(
                range(cursor, cursor + length)
            ):
                cursor += 1
            cursor += length
            if cursor > end:
                break
            loss += max(0, cursor - due)
        else:
            feasible.append((loss, tuple(x[0] for x in order)))
    return sorted(feasible, key=lambda row: row[0])


def check_one(solve, jobs, end, stop):
    result = solve(jobs, end, stop)
    rows = minute_search(jobs, end, stop)
    expected = possible([j[1] for j in jobs], end, stop)
    require(bool(rows) == expected, "disagreement between references")
    require(len(rows) == result["feasible_orders"], "feasible count")
    if rows:
        best = result["best"]
        require((best["total"], tuple(best["order"])) == rows[0], "ranking")
        occupied = set(range(*stop))
        before = 0
        for job in best["order"]:
            s, e, t = best["plan"][job]
            length, due = next(x[1:] for x in jobs if x[0] == job)
            require(
                0 <= before <= s < e <= end
                and e - s == length
                and t == max(0, e - due),
                "duration or lateness",
            )
            require(not occupied.intersection(range(s, e)), "overlap")
            occupied.update(range(s, e))
            before = e
    else:
        require(
            result["result"] == "infeasible_in_model" and result["best"] is None,
            "no solution",
        )
    return result


class FeasibilityTests(unittest.TestCase):
    def test_witness_when_both_overrun(self):
        jobs = [("A", 4, 1), ("B", 2, 2), ("C", 3, 6)]
        got = check_one(check_orders, jobs, 13, (5, 9))
        self.assertEqual(got["result"], "third_order_needs_review")
        self.assertEqual(got["upstream"]["status"], "hold_shift_end")
        self.assertEqual(got["upstream"]["edd"]["overrun"], {"C": 1})
        self.assertEqual(got["upstream"]["candidate"]["overrun"], {"C": 3})
        self.assertEqual(got["feasible_orders"], 2)
        self.assertEqual(got["best"]["order"], ["B", "C", "A"])
        self.assertEqual(got["best"]["finish"], 13)
        self.assertEqual(got["best"]["total"], 12)
        self.assertEqual(got["best"]["late_delta_vs_edd"]["A"], 9)

    def test_equal_capacity_can_still_be_infeasible(self):
        jobs = [("P", 4, 2), ("Q", 4, 3), ("R", 2, 4)]
        got = check_one(check_orders, jobs, 14, (5, 9))
        self.assertEqual(got["available_minutes"], got["required_minutes"])
        self.assertEqual(got["reason"], "nonpreemptive_partition")

    def test_shift_boundaries_and_unsplittable_jobs(self):
        both = third = impossible = 0
        for lengths in product(range(1, 5), repeat=3):
            jobs = list(zip("ABC", lengths, (3, 6, 8)))
            for end in (4, 7, 9, 10, 11, 12, 14):
                with self.subTest(lengths=lengths, end=end):
                    row = check_one(check_orders, jobs, end, (4, 7))
                    base = row["upstream"]
                    if base["edd"]["overrun"] and base["candidate"]["overrun"]:
                        both += 1
                        third += row["result"] == "third_order_needs_review"
                        impossible += row["result"] == "infeasible_in_model"
        self.assertEqual((both, third, impossible), (267, 36, 231))

    def test_bound_does_not_imply_impossibility(self):
        small = check_orders([(str(i), 1, i + 1) for i in range(7)], 11, (3, 7))
        self.assertEqual(
            (small["orders_checked"], small["feasible_orders"]), (5040, 5040)
        )
        oversized = check_orders([(str(i), 2, i) for i in range(8)], 24)
        self.assertEqual(oversized["result"], "unverified_size_limit")
        self.assertIsNone(oversized["feasible_orders"])

    def test_capacity_and_endpoints(self):
        result = check_one(
            check_orders, [("s", 4, 0), ("t", 3, 1), ("u", 2, 2)], 9, (0, 3)
        )
        self.assertEqual(result["reason"], "capacity")
        self.assertEqual(check_orders([("z", 4, 0)], 4, (4, 7))["best"]["finish"], 4)
        self.assertEqual(check_orders([("z", 4, 0)], 7, (0, 3))["best"]["finish"], 7)

    def test_preserves_input_order_for_equal_costs(self):
        rows = [("z", 1, 9), ("a", 1, 9)]
        self.assertEqual(
            check_one(check_orders, rows, 4, (3, 5))["best"]["order"], ["z", "a"]
        )

    def test_invalid_specs(self):
        for bad in [
            ([("X", 1, 1), ("X", 1, 1)], 3, (1, 2)),
            ([("X", 1, 0)], 3, (3, 3)),
            ([("X", 1, 1)], True, (1, 2)),
            ([("X", 0, 1)], 2, (1, 2)),
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_orders(*bad)


if __name__ == "__main__":
    unittest.main()
