"""Independently enumerate the 5! schedules for each saved single-machine case."""
import ast
import csv
from itertools import permutations
from pathlib import Path


def tardiness(sequence, jobs):
    elapsed = total = 0
    for name in sequence:
        duration, due = jobs[name]
        elapsed += duration
        total += max(0, elapsed - due)
    return total


def check(row):
    items = ast.literal_eval(row["jobs"])
    jobs = {name: (duration, due) for name, duration, due in items}
    if len(items) != 5 or sorted(row["sequence"]) != sorted(jobs) or len(jobs) != 5:
        raise ValueError(f"Invalid sequence in case {row['case']}")
    ordered = sorted(jobs, key=lambda name: jobs[name][1])
    baseline = tardiness(ordered, jobs)
    optimum = min(tardiness(seq, jobs) for seq in permutations(jobs))
    observed = (tardiness(jobs, jobs), baseline, optimum, tardiness(row["sequence"], jobs))
    saved = tuple(int(row[k]) for k in ("input", "earliest_due", "minimum", "minimum"))
    if observed != saved:
        raise ValueError(f"Case {row['case']}: computed {observed}, recorded {saved}")
    return baseline, optimum


if __name__ == "__main__":
    with Path(__file__).with_name("cases.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 100 or {int(r["case"]) for r in rows} != set(range(100)):
        raise ValueError("Expected cases 0 through 99 exactly once")
    results = [check(row) for row in rows]
    before, after = map(sum, zip(*results))
    print(f"cases={len(rows)} improved={sum(x > y for x, y in results)}")
    print(f"earliest_due={before} optimal={after} reduction={1 - after / before:.1%}")
