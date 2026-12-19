import csv
import random

from scheduling import simulate, tardiness

rng = random.Random(1219)
rows = []
for i in range(100):
    jobs = [(name, rng.randint(1, 10), rng.randint(3, 35)) for name in "ABCDE"]
    r = simulate(jobs)
    edd = tardiness(sorted(jobs, key=lambda j: j[2]))
    assert r["candidate"] <= min(r["baseline"], edd)
    assert sorted(r["sequence"]) == list("ABCDE")
    rows.append((i, jobs, r["baseline"], edd, r["candidate"], "".join(r["sequence"])))
with open("cases.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["case", "jobs", "input", "earliest_due", "minimum", "sequence"])
    w.writerows(rows)
print("total job-minutes:", [sum(x[j] for x in rows) for j in [2, 3, 4]])
print("strict improvement vs earliest due:", sum(x[4] < x[3] for x in rows))
