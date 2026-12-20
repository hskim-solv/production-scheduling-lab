"""Single non-preemptive machine with one outage. No dispatch or network tools."""

import argparse
import json
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from scheduling import validate


class State(TypedDict, total=False):
    request: dict
    status: str
    trace: list[str]
    reason: str
    edd: dict
    candidate: dict
    worse_off: dict


def check_input(state):
    request = state["request"]
    if not isinstance(request, dict) or set(request) != {"jobs", "outage", "horizon"}:
        error = "expected_jobs_outage_horizon"
    elif validate(request)["status"] != "valid":
        error = "invalid_jobs"
    else:
        outage, horizon = request["outage"], request["horizon"]
        if (
            isinstance(outage, list)
            and len(outage) == 2
            and all(type(x) is int for x in [*outage, horizon])
            and 0 <= outage[0] < outage[1] <= horizon
        ):
            return {"status": "valid", "trace": ["validate"]}
        error = "invalid_time_window"
    return {"status": "invalid", "reason": error, "trace": ["validate"]}


def sequence_table(jobs, offset):
    """Optimal order for every subset within one uninterrupted block."""
    table = [(0, ())]
    minutes = [0]
    for mask in range(1, 1 << len(jobs)):
        bit = mask & -mask
        minutes.append(minutes[mask ^ bit] + jobs[bit.bit_length() - 1][1])
        finish = offset + minutes[mask]
        candidates = []
        for i, (_, _, due) in enumerate(jobs):
            if mask & (1 << i):
                loss, order = table[mask ^ (1 << i)]
                candidates.append((loss + max(0, finish - due), (*order, i)))
        table.append(min(candidates))
    return minutes, table


def best_order(request):
    """Each feasible plan partitions into work before and after the outage.

    Moving a block left cannot increase tardiness. For each partition its two
    blocks therefore have fixed start times, independent of their within-block
    orders. Enumerate partitions, not permutations. Ties use input positions.
    """
    jobs = request["jobs"]
    stop, resume = request["outage"]
    minutes, before = sequence_table(jobs, 0)
    _, after = sequence_table(jobs, resume)
    full = len(minutes) - 1
    best = None
    for early in range(full + 1):
        late = full ^ early
        if minutes[early] <= stop and minutes[late] <= request["horizon"] - resume:
            cost_a, order_a = before[early]
            cost_b, order_b = after[late]
            proposal = (cost_a + cost_b, order_a + order_b)
            if best is None or proposal < best:
                best = proposal
    return best


def audit(request, rows):
    """Inspect the displayed intervals and recompute all reported costs."""
    jobs = {name: (duration, due) for name, duration, due in request["jobs"]}
    stop, resume = request["outage"]
    issues = []
    required = {"id", "start", "end", "tardiness"}
    if not isinstance(rows, list) or any(
        not isinstance(row, dict)
        or not required.issubset(row)
        or not isinstance(row["id"], str)
        for row in rows
    ):
        return ["invalid_row"]
    if sorted(row["id"] for row in rows) != sorted(jobs):
        return ["missing_duplicate_or_unknown_job"]
    last = 0
    for row in rows:
        name, start, end = row["id"], row["start"], row["end"]
        duration, due = jobs[name]
        if type(start) is not int or type(end) is not int:
            issues.append(f"invalid_time/{name}")
            continue
        if start < last or end - start != duration:
            issues.append(f"overlap_or_duration/{name}")
        if start < resume and end > stop:
            issues.append(f"outage/{name}")
        if end > request["horizon"]:
            issues.append(f"horizon/{name}")
        if type(row["tardiness"]) is not int or row["tardiness"] != max(0, end - due):
            issues.append(f"tardiness/{name}")
        last = end
    return issues


def timetable(request, order):
    clock = 0
    rows = []
    stop, resume = request["outage"]
    for i in order:
        name, duration, due = request["jobs"][i]
        if clock < resume and clock + duration > stop:
            clock = resume
        end = clock + duration
        rows.append(
            {"id": name, "start": clock, "end": end, "tardiness": max(0, end - due)}
        )
        clock = end
    return {
        "rows": rows,
        "loss": sum(r["tardiness"] for r in rows),
        "violations": audit(request, rows),
    }


def baseline(state):
    request = state["request"]
    order = sorted(range(len(request["jobs"])), key=lambda i: request["jobs"][i][2])
    return {"edd": timetable(request, order), "trace": state["trace"] + ["edd"]}


def replan(state):
    request = state["request"]
    result = best_order(request)
    trace = state["trace"] + ["replan"]
    if result is None:
        stop, resume = request["outage"]
        second = request["horizon"] - resume
        times = [duration for _, duration, _ in request["jobs"]]
        if max(times) > max(stop, second):
            reason = "job_exceeds_each_window"
        elif sum(times) > stop + second:
            reason = "insufficient_minutes"
        else:
            reason = "no_nonpreemptive_partition"
        return {"status": "hold", "reason": reason, "trace": trace}
    loss, order = result
    candidate = timetable(request, order)
    if candidate["violations"] or candidate["loss"] != loss:
        return {"status": "hold", "reason": "failed_interval_audit", "trace": trace}
    return {"candidate": candidate, "trace": trace}


def review(state):
    trace = state["trace"] + ["review"]
    if state["status"] == "hold":
        return {"trace": trace}
    base, plan = state["edd"], state["candidate"]
    if not base["violations"] and plan["loss"] >= base["loss"]:
        return {
            "trace": trace,
            "status": "keep_edd",
            "candidate": base,
            "worse_off": {},
        }
    delays = {r["id"]: r["tardiness"] for r in base["rows"]}
    worse = {
        r["id"]: [delays[r["id"]], r["tardiness"]]
        for r in plan["rows"]
        if r["tardiness"] > delays[r["id"]]
    }
    return {"trace": trace, "status": "needs_review", "worse_off": worse}


flow = StateGraph(State)
for name, node in [
    ("validate", check_input),
    ("edd", baseline),
    ("replan", replan),
    ("review", review),
]:
    flow.add_node(name, node)
flow.add_edge(START, "validate")
flow.add_conditional_edges(
    "validate", lambda s: "edd" if s["status"] == "valid" else END
)
flow.add_edge("edd", "replan")
flow.add_edge("replan", "review")
flow.add_edge("review", END)
app = flow.compile()


def simulate(request):
    return app.invoke({"request": request})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    for source in args.inputs:
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            parser.error(f"cannot read {source.name}: {exc}")
        print(json.dumps(simulate(payload), indent=2, ensure_ascii=False))
