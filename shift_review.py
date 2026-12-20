"""Replay the core proposal under one outage and a hard shift end."""

import argparse
import json
from itertools import permutations

from examples.review_downtime import schedule
from scheduling import simulate


def review_shift(jobs, shift_end, stop=(5, 9), *, protected=None):
    """Optionally cap one job's tardiness at its outage-adjusted EDD value."""
    if type(shift_end) is not int or shift_end < 0:
        raise ValueError("shift_end must be a nonnegative integer")
    if (not isinstance(stop, (list, tuple)) or len(stop) != 2
            or any(type(t) is not int for t in stop)
            or not 0 <= stop[0] < stop[1]):
        raise ValueError("expected a nonempty outage in integer minutes")
    proposal = simulate(jobs)
    if proposal["status"] == "invalid":
        raise ValueError("invalid jobs")

    specs = {name: (duration, due) for name, duration, due in jobs}
    if protected is not None:
        if not isinstance(protected, str) or protected not in specs:
            raise ValueError("unknown protected job")
        if len(specs) > 7:
            raise ValueError("protected search supports at most 7 jobs")

    def replay(order):
        plan = schedule(specs, order, stop)
        return {
            "order": list(order),
            "plan": plan,
            "total": sum(row[2] for row in plan.values()),
            "overrun": {k: end - shift_end for k, (_, end, _) in plan.items()
                        if end > shift_end},
        }

    baseline = replay(sorted(specs, key=lambda k: specs[k][1]))
    candidate = replay(proposal["sequence"])
    worse = {}
    previous_end = 0
    for name, (start, end, late) in candidate["plan"].items():
        before = baseline["plan"][name]
        if late > before[2]:
            worse[name] = {
                "due": specs[name][1],
                "finish": [before[1], end],
                "extra_late": late - before[2],
                "ready_after_predecessor": previous_end,
                "outage_wait": start - previous_end,
            }
        previous_end = end

    # A blocked proposal says nothing about feasibility of other permutations.
    if candidate["overrun"]:
        status = "hold_shift_end"
    elif protected in worse:
        status = "hold_protected"
    elif baseline["overrun"] or worse or candidate["total"] < baseline["total"]:
        status = "needs_review"
    else:
        status = "keep_edd"
    result = {"status": status, "shift_end": shift_end, "stop": stop,
              "edd": baseline, "candidate": candidate, "worse_off": worse}
    if protected is not None:
        cap = baseline["plan"][protected][2]
        shift_fits = protected_fits = 0
        best = None
        # Earliest starts minimize all finish times for a fixed order.
        # Equal totals retain the first permutation in input order.
        for order in permutations(specs):
            option = replay(order)
            if option["overrun"]:
                continue
            shift_fits += 1
            if option["plan"][protected][2] > cap:
                continue
            protected_fits += 1
            if best is None or option["total"] < best["total"]:
                best = option
        result["protection"] = {
            "job": protected, "late_cap": cap, "shift_fits": shift_fits,
            "protected_fits": protected_fits, "best": best,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shift_end", type=int)
    parser.add_argument("--protect", choices=["L-31", "M", "N"])
    args = parser.parse_args()
    sample = [("L-31", 4, 2), ("M", 1, 3), ("N", 3, 4)]
    print(json.dumps(review_shift(sample, args.shift_end, protected=args.protect), indent=2))
