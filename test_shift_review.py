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
