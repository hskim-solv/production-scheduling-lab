"""Explain a recommendation without connecting to a production machine."""

import argparse
import json
from pathlib import Path

from scheduling import simulate


def explain(jobs):
    r = simulate(jobs)
    if r["status"] == "invalid":
        return {
            "status": "invalid",
            "reason": "Expected 1–14 unique [id, positive minutes, nonnegative due minute] rows.",
        }

    def losses(order):
        t = 0
        values = {}
        for name, minutes, due in order:
            t += minutes
            values[name] = max(0, t - due)
        return values

    index = {j[0]: j for j in jobs}
    before = losses(jobs)
    after = losses([index[i] for i in r["sequence"]])
    return {
        "status": r["status"],
        "order": r["sequence"],
        "input_loss": r["baseline"],
        "candidate_loss": r["candidate"],
        "job_tardiness": {i: [before[i], after[i]] for i in before},
        "worse_off": [i for i in before if after[i] > before[i]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        result = explain(json.loads(args.input.read_text(encoding="utf8")))
    except (OSError, ValueError) as e:
        parser.error(str(e))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(2 if result["status"] == "invalid" else 0)
