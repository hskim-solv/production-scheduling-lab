"""Independent slotted acceptance oracle. No use of production order or interval code."""

import json
import unittest
from itertools import product
from pathlib import Path

from downtime import audit, simulate


EXAMPLES = Path(__file__).parent / "examples"


def slotted(request):
    """Try every integer start, including idle time, and reject occupied minutes."""
    starts = [
        range(request["horizon"] - length + 1) for _, length, _ in request["jobs"]
    ]
    best = None
    for assignment in product(*starts):
        taken = set(range(*request["outage"]))
        cost = 0
        for start, (_, length, due) in zip(assignment, request["jobs"]):
            work = set(range(start, start + length))
            if work & taken:
                break
            taken |= work
            cost += max(0, start + length - due)
        else:
            best = cost if best is None else min(best, cost)
    return best


def request(name):
    return json.loads((EXAMPLES / name).read_text())


class DowntimeAcceptance(unittest.TestCase):
    def test_decision_and_loss(self):
        payload = request("downtime.json")
        result = simulate(payload)
        self.assertEqual(result["trace"], ["validate", "edd", "replan", "review"])
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["edd"]["loss"], 20)
        self.assertEqual(result["candidate"]["loss"], 9)
        self.assertEqual(slotted(payload), 9)
        self.assertEqual(result["worse_off"], {"L-31": [0, 6]})
        self.assertEqual(result["candidate"]["violations"], [])
        self.assertEqual(result["candidate"]["rows"][0]["end"], 5)
        self.assertEqual(result["candidate"]["rows"][1]["start"], 9)

    def test_audit_flags_injected_outage_and_omission(self):
        payload = request("downtime.json")
        rows = simulate(payload)["candidate"]["rows"]
        rows[1].update(start=8, end=9, tardiness=5)
        self.assertEqual(audit(payload, rows), ["outage/L-31"])
        self.assertEqual(
            audit(payload, rows[:-1]), ["missing_duplicate_or_unknown_job"]
        )

    def test_audit_requires_integer_tardiness_and_complete_rows(self):
        payload = request("downtime.json")
        rows = simulate(payload)["candidate"]["rows"]
        self.assertEqual(rows[0]["tardiness"], 0)
        for value in (False, 0.0, None):
            with self.subTest(value=value):
                changed = [dict(rows[0], tardiness=value), *rows[1:]]
                self.assertEqual(audit(payload, changed), ["tardiness/L-72"])
        for damaged in (None, {}, {"id": "L-72"}, dict(rows[0], id=3)):
            with self.subTest(row=damaged):
                self.assertEqual(audit(payload, [damaged, *rows[1:]]), ["invalid_row"])

    def test_no_partition_and_no_candidate(self):
        payload = request("downtime-hold.json")
        result = simulate(payload)
        self.assertEqual(result["status"], "hold")
        self.assertEqual(result["reason"], "no_nonpreemptive_partition")
        self.assertIsNone(slotted(payload))
        self.assertNotIn("candidate", result)
        self.assertEqual(result["edd"]["violations"], ["horizon/Q-3"])

    def test_separate_hold_reasons(self):
        payload = request("downtime-hold.json")
        for sizes, reason in [
            ([6, 1], "job_exceeds_each_window"),
            ([4, 4, 3], "insufficient_minutes"),
        ]:
            payload["jobs"] = [[str(i), v, 0] for i, v in enumerate(sizes)]
            self.assertEqual(simulate(payload)["reason"], reason)

    def test_late_but_legal_and_equal_loss(self):
        result = simulate({"jobs": [["P", 3, 0]], "outage": [0, 7], "horizon": 10})
        self.assertEqual(result["status"], "keep_edd")
        self.assertEqual(result["candidate"]["loss"], 10)

    def test_invalid_edd_is_not_a_global_hold(self):
        result = simulate({**request("downtime.json"), "horizon": 15})
        self.assertEqual(result["edd"]["violations"], ["horizon/L-43", "horizon/L-98"])
        self.assertEqual(result["candidate"]["violations"], [])
        self.assertEqual(result["status"], "needs_review")

    def test_malformed_input_stops_early(self):
        payload = request("downtime.json")
        for patch in [
            {"jobs": []},
            {"jobs": [["D", 2, 3], ["D", 3, 4]]},
            {"outage": [4, 4]},
            {"outage": [-1, 0]},
            {"outage": [False, 9]},
            {"outage": [4, 2]},
            {"horizon": 8},
            {"horizon": True},
            {"outage": [2, 3.5]},
            {"dispatch": True},
        ]:
            result = simulate({**payload, **patch})
            self.assertEqual(result["status"], "invalid")
            self.assertEqual(result["trace"], ["validate"])
            self.assertNotIn("candidate", result)

    def test_exhaustive_small_shifts(self):
        # 27 duration triples × 4 outage placements × 2 due-date profiles.
        checked = feasible = 0
        for sizes, outage, dues in product(
            product(range(1, 4), repeat=3),
            [[0, 2], [2, 4], [3, 4], [5, 7]],
            [[0, 2, 4], [9, 2, 2]],
        ):
            payload = {
                "jobs": [[str(i), size, dues[i]] for i, size in enumerate(sizes)],
                "outage": outage,
                "horizon": 7,
            }
            result = simulate(payload)
            expected = slotted(payload)
            if expected is None:
                self.assertEqual(result["status"], "hold", payload)
                self.assertNotIn("candidate", result)
            else:
                feasible += 1
                self.assertEqual(result["candidate"]["loss"], expected, payload)
                self.assertEqual(result["candidate"]["violations"], [], payload)
            checked += 1
        self.assertEqual(checked, 216)
        self.assertEqual(feasible, 92)
        print(
            f"Independent slot checks: {checked}, feasible: {feasible}, hold: {checked - feasible}"
        )

    def test_limit(self):
        payload = {
            "outage": [6, 10],
            "horizon": 18,
            "jobs": [[str(i), 1, 18] for i in range(14)],
        }
        self.assertEqual(simulate(payload)["candidate"]["loss"], 0)
        payload["jobs"].append(["15", 1, 100])
        self.assertEqual(simulate(payload)["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
