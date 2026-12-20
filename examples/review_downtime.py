"""AI-assisted independent exercise: non-preemptive jobs on a single machine.

Run python review_downtime.py. The stopped interval is [5,9). The scheduler
starts each job as early as possible. There are no release dates or setups.
Only the synthetic examples below are evaluated.
"""
from itertools import permutations


def schedule(jobs, order, stop=(5, 9)):
    left, right = stop
    if left < 0 or right <= left or sorted(order) != sorted(jobs):
        raise ValueError("Invalid order or stop")
    clock = 0
    result = {}
    for name in order:
        length, due = jobs[name]
        if length <= 0:
            raise ValueError(name)
        if clock < right and clock + length > left:
            clock = right
        result[name] = (clock, clock + length, max(0, clock + length - due))
        clock += length
    return result


def choose(jobs, protected=()):
    if not set(protected).issubset(jobs):
        raise ValueError("Unknown protected job")
    baseline = schedule(jobs, sorted(jobs, key=lambda k: jobs[k][1]))
    choices = []
    for order in permutations(jobs):
        plan = schedule(jobs, order)
        if any(plan[k][2] for k in protected):
            continue
        worse = tuple(k for k in jobs if plan[k][2] > baseline[k][2])
        choices.append((sum(v[2] for v in plan.values()), len(worse), order, worse))
    if not choices:
        return "infeasible", None
    best = min(choices)
    return ("review" if best[-1] else "candidate"), best


if __name__ == "__main__":
    jobs = {"A": (4, 4), "B": (2, 5), "C": (3, 6)}
    if [choose(jobs, p)[0] for p in [(), ("A",), ("A", "B")]] != ["review", "candidate", "infeasible"]:
        raise RuntimeError("Review policy failed")
    for protected in [(), ("A",), ("A", "B")]:
        print(protected, choose(jobs, protected))
    for length in range(1, 12):
        for second in range(1, 12):
            out = schedule({"X": (length, 0), "Y": (second, 0)}, "XY")
            cursor = 0
            for name, duration in zip("XY", [length, second]):
                while set(range(cursor, cursor + duration)) & set(range(5, 9)):
                    cursor += 1
                if out[name][:2] != (cursor, cursor + duration):
                    raise RuntimeError((length, second))
                cursor += duration
    print("121 two-job timing cases agree with a minute-by-minute reference")
