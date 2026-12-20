"""Find a feasible alternative when both displayed orders miss the shift end.

Run with Python 3.12 and the dependencies in requirements.txt:
    python shift_feasibility.py
    python -m unittest test_shift_feasibility

This is a synthetic review aid. It never approves an order. Jobs are ready
at zero, have no setup times and cannot be split. Only the shift end is a
hard deadline. For per-job protections use review_shift(..., protected=...).
"""

from itertools import permutations
from math import factorial

from examples.review_downtime import schedule
from shift_review import review_shift

LIMIT = 7


def check_orders(jobs, shift_end, stop=(5, 9)):
    """Enumerate up to seven jobs, returning a witness or a scoped explanation.

    The existing proposal and EDD status stay intact. Among feasible orders
    choose minimum total tardiness and break ties by input order.
    """
    base = review_shift(jobs, shift_end, stop)
    result = {
        "upstream": base,
        "orders_checked": 0,
        "feasible_orders": None,
        "best": None,
    }
    if len(jobs) > LIMIT:
        return dict(
            result, result="unverified_size_limit", reason="more_than_seven_jobs"
        )

    specs = {key: (duration, due) for key, duration, due in jobs}
    ordinal = {key: i for i, key in enumerate(specs)}
    total = sum(item[0] for item in specs.values())
    left, right = stop
    free = min(left, shift_end) + max(0, shift_end - right)
    passing = 0
    best = None
    for order in permutations(specs):
        plan = schedule(specs, order, stop)
        result["orders_checked"] += 1
        if max(item[1] for item in plan.values()) > shift_end:
            continue
        passing += 1
        key = (sum(item[2] for item in plan.values()), tuple(ordinal[k] for k in order))
        if best is None or key < best[0]:
            best = key, order, plan
    if result["orders_checked"] != factorial(len(specs)):
        raise RuntimeError("incomplete enumeration")
    result.update(
        feasible_orders=passing, available_minutes=free, required_minutes=total
    )
    if not passing:
        return dict(
            result,
            result="infeasible_in_model",
            reason="capacity" if total > free else "nonpreemptive_partition",
        )
    (loss, _), order, plan = best
    differences = {k: plan[k][2] - base["edd"]["plan"][k][2] for k in order}
    result["best"] = dict(
        order=list(order),
        plan=plan,
        total=loss,
        finish=max(t[1] for t in plan.values()),
        late_delta_vs_edd=differences,
    )
    both_over = bool(base["edd"]["overrun"] and base["candidate"]["overrun"])
    return dict(
        result,
        result="third_order_needs_review" if both_over else "known_order_feasible",
        reason="manual_review_only",
    )


if __name__ == "__main__":
    import json

    tasks = [("A", 4, 1), ("B", 2, 2), ("C", 3, 6)]
    print(json.dumps(check_orders(tasks, 13), indent=2))
