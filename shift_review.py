"""Replay the core proposal under one outage and a hard shift end."""

import argparse
import json
from itertools import permutations

from examples.review_downtime import schedule
from scheduling import simulate


def review_shift(jobs, shift_end, stop=(5, 9), *, protected=None):
    """Cap each protected job's tardiness at its own outage-adjusted EDD value."""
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
    names = ()
    if protected is not None:
        names = (protected,) if isinstance(protected, str) else protected
        if (not isinstance(names, (list, tuple)) or not names
                or any(not isinstance(j, str) or j not in specs for j in names)
                or len(set(names)) != len(names)):
            raise ValueError("expected one or more distinct known protected jobs")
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
    elif any(j in worse for j in names):
        status = "hold_protected"
    elif baseline["overrun"] or worse or candidate["total"] < baseline["total"]:
        status = "needs_review"
    else:
        status = "keep_edd"
    result = {"status": status, "shift_end": shift_end, "stop": stop,
              "edd": baseline, "candidate": candidate, "worse_off": worse}
    if names:
        caps = {j: baseline["plan"][j][2] for j in names}
        individual = dict.fromkeys(names, 0)
        shift_fits = protected_fits = 0
        best = None
        # Earliest starts minimize all finish times for a fixed order.
        # Equal totals retain the first permutation in input order.
        for order in permutations(specs):
            option = replay(order)
            if option["overrun"]:
                continue
            shift_fits += 1
            met = [j for j in names if option["plan"][j][2] <= caps[j]]
            for j in met:
                individual[j] += 1
            if len(met) != len(names):
                continue
            protected_fits += 1
            if best is None or option["total"] < best["total"]:
                best = option
        # Keep the original single-job response for existing callers.
        details = ({"job": names[0], "late_cap": caps[names[0]]} if len(names) == 1
                   else {"late_caps": caps, "individual_fits": individual})
        result["protection"] = {
            **details, "shift_fits": shift_fits, "protected_fits": protected_fits,
            "best": best,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shift_end", type=int)
    parser.add_argument("--protect", action="append", help="repeat once per job",
                        choices=["L-31", "M", "N"])
    args = parser.parse_args()
    sample = [("L-31", 4, 2), ("M", 1, 3), ("N", 3, 4)]
    try:
        result = review_shift(sample, args.shift_end, protected=args.protect)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
