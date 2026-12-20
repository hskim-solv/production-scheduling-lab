import unittest
from itertools import product

from shift_review import review_shift


JOBS = [("L-31", 4, 2), ("M", 1, 3), ("N", 3, 4)]


class ShiftReviewTests(unittest.TestCase):
    def test_shortening_shift_blocks_improvement_but_edd_still_fits(self):
        full = review_shift(JOBS, 13)
        short = review_shift(JOBS, 12)
        self.assertEqual(full["status"], "needs_review")
        self.assertEqual(full["candidate"]["overrun"], {})
        self.assertEqual(short["status"], "hold_shift_end")
        self.assertEqual(short["edd"]["overrun"], {})
        self.assertEqual(short["candidate"]["overrun"], {"L-31": 1})
        self.assertEqual(short["candidate"]["order"], ["M", "N", "L-31"])
        self.assertEqual([short[k]["total"] for k in ("edd", "candidate")], [12, 11])
        self.assertEqual(short["worse_off"], full["worse_off"])
        self.assertEqual(short["worse_off"], {"L-31": {
            "due": 2, "finish": [4, 13], "extra_late": 9,
            "ready_after_predecessor": 4, "outage_wait": 5,
        }})

    def test_late_is_not_blocked_and_touching_is_allowed(self):
        result = review_shift([("A", 5, 0), ("B", 1, 10)], 10)
        self.assertEqual(result["status"], "keep_edd")
        self.assertEqual(result["candidate"]["plan"], {"A": (0, 5, 5), "B": (9, 10, 0)})

    def test_invalid_inputs(self):
        for end, stop in [(True, (5, 9)), (-1, (5, 9)), (12, (5, 5)),
                          (12, (False, 2)), (12, (2.5, 4))]:
            with self.assertRaises(ValueError):
                review_shift(JOBS, end, stop)
        with self.assertRaises(ValueError):
            review_shift([JOBS[0], JOBS[0]], 13)

    def test_shift_boundary_against_occupied_minutes(self):
        for a, b, end in product((1, 3, 5, 6), (2, 4, 7), range(4, 18)):
            jobs = [("A", a, 3), ("B", b, 4)]
            result = review_shift(jobs, end)
            for key in ("edd", "candidate"):
                cursor = 0
                expected = {}
                for name in result[key]["order"]:
                    duration, due = {"A": (a, 3), "B": (b, 4)}[name]
                    while set(range(cursor, cursor + duration)) & set(range(5, 9)):
                        cursor += 1
                    finish = cursor + duration
                    self.assertEqual(result[key]["plan"][name],
                                     (cursor, finish, max(0, finish - due)))
                    if finish > end:
                        expected[name] = finish - end
                    cursor = finish
                self.assertEqual(result[key]["overrun"], expected)
            self.assertEqual(result["status"] == "hold_shift_end",
                             bool(result["candidate"]["overrun"]))


class ProtectedShiftTests(unittest.TestCase):
    jobs = [("L-31", 3, 2), ("M", 4, 3), ("N", 1, 4)]

    def test_shift_only_alternatives_break_protection(self):
        result = review_shift(self.jobs, 12, protected="L-31")
        self.assertEqual(result["edd"]["overrun"], {"M": 1, "N": 2})
        self.assertEqual(result["candidate"]["overrun"], {"M": 1})
        self.assertEqual(result["protection"], {
            "job": "L-31", "late_cap": 1, "shift_fits": 2, "protected_fits": 0,
            "best": None,
        })
        self.assertEqual(review_shift(self.jobs, 11, protected="L-31")
                         ["protection"]["shift_fits"], 0)

    def test_existing_lateness_allowed_at_exact_cutoff(self):
        check = review_shift(self.jobs, 13, protected="L-31")["protection"]
        self.assertEqual((check["shift_fits"], check["protected_fits"]), (5, 1))
        self.assertEqual(check["best"]["order"], ["L-31", "N", "M"])
        self.assertEqual(check["best"]["total"], 11)
        self.assertEqual(check["best"]["plan"]["L-31"], (0, 3, 1))

    def test_protection_blocks_lower_total_even_when_shift_fits(self):
        result = review_shift(JOBS, 13, protected="L-31")
        self.assertEqual(result["status"], "hold_protected")
        self.assertEqual(result["protection"]["best"], result["edd"])

    def test_invalid_protection_or_oversize_search(self):
        for jobs, label in [(JOBS, "missing"), (JOBS, []),
                            ([(str(i), 1, 0) for i in range(8)], "0")]:
            with self.assertRaises(ValueError):
                review_shift(jobs, 13, protected=label)

    def test_counts_against_minute_slots(self):
        from itertools import permutations

        for stop, end, label in product([(0, 2), (2, 5), (5, 9)], range(8, 15),
                                        ["L-31", "M", "N"]):
            def losses(order):
                cursor = 0
                late = {}
                for name, duration, due in order:
                    while set(range(cursor, cursor + duration)) & set(range(*stop)):
                        cursor += 1
                    cursor += duration
                    late[name] = max(0, cursor - due)
                return cursor, late

            # Fixture is already in due-date order.
            cap = losses(self.jobs)[1][label]
            fits = [late for finish, late in map(losses, permutations(self.jobs))
                    if finish <= end]
            totals = [sum(row.values()) for row in fits if row[label] <= cap]
            check = review_shift(self.jobs, end, stop, protected=label)["protection"]
            self.assertEqual((check["shift_fits"], check["protected_fits"]),
                             (len(fits), len(totals)))
            self.assertEqual(check["best"] and check["best"]["total"],
                             min(totals, default=None))
