"""Synthetic single-machine decision support. No plant or network I/O."""

from functools import lru_cache
from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict, total=False):
    jobs: list[tuple[str, int, int]]
    status: str
    baseline: int
    candidate: int
    sequence: list[str]
    reviewed: bool


def validate(s):
    jobs = s.get("jobs")
    if not isinstance(jobs, list) or not 1 <= len(jobs) <= 14:
        return {"status": "invalid"}
    ids = set()
    for j in jobs:
        if not isinstance(j, (list, tuple)) or len(j) != 3:
            return {"status": "invalid"}
        label, duration, due = j
        if (
            not isinstance(label, str)
            or not label.strip()
            or label in ids
            or label != label.strip()
        ):
            return {"status": "invalid"}
        if type(duration) != int or type(due) != int or duration <= 0 or due < 0:
            return {"status": "invalid"}
        ids.add(label)
    return {"status": "valid"}


def tardiness(order):
    elapsed = loss = 0
    for _, duration, due in order:
        elapsed += duration
        loss += max(0, elapsed - due)
    return loss


def optimal(jobs):
    """Subset DP. All jobs ready at zero, no setup time or preemption."""
    n = len(jobs)
    if not 1 <= n <= 14:
        raise ValueError("expected 1 to 14 jobs")

    # In a subset, the completion time of the last job is independent of order.
    @lru_cache(None)
    def solve(mask):
        if not mask:
            return 0, ()
        indices = [i for i in range(n) if mask & (1 << i)]
        finish = sum(jobs[i][1] for i in indices)
        choices = []
        for i in indices:
            cost, order = solve(mask ^ (1 << i))
            choices.append((cost + max(0, finish - jobs[i][2]), order + (i,)))
        return min(choices)  # lexicographic tie-break by original position

    loss, indices = solve((1 << n) - 1)
    solve.cache_clear()
    return loss, [jobs[i] for i in indices]


def compare(s):
    jobs = s["jobs"]
    loss, best = optimal(jobs)
    return {
        "baseline": tardiness(jobs),
        "candidate": loss,
        "sequence": [x[0] for x in best],
        "status": "compared",
    }


def review(s):
    if s["candidate"] >= s["baseline"]:
        return {"status": "keep_original"}
    return {
        "status": "reviewed_simulation" if s.get("reviewed") is True else "needs_review"
    }


flow = StateGraph(State)
for node in [validate, compare, review]:
    flow.add_node(node.__name__, node)
flow.add_edge(START, "validate")
flow.add_conditional_edges(
    "validate", lambda s: "compare" if s["status"] == "valid" else END
)
flow.add_edge("compare", "review")
flow.add_edge("review", END)
app = flow.compile()


def simulate(jobs, reviewed=False):
    return app.invoke({"jobs": jobs, "reviewed": reviewed})


example = [("A", 8, 20), ("B", 3, 4), ("C", 2, 6)]
if __name__ == "__main__":
    import json

    for jobs in [
        example,
        example[::-1],
        [("X", 4, 1), ("Y", 1, 2)],
        [],
        [("A", 2, 2), ("A", 1, 3)],
    ]:
        print(json.dumps(simulate(jobs)))
