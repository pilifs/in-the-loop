"""Compare phase inputs in generation order. The invocation adapter performs no dispatch."""
from collections import Counter

from . import digest, encode

STAGES = ("generate", "setup", "domain")


def request(row, invocation, brief):
    return digest(encode(["proof-phase-input/v1", row["contextSha256"], invocation, brief]))


def compare(rows, phase, effort, generation, replacement, invoke):
    """Recheck every baseline first. A changed input cuts only the rest of this generation."""
    rows = [dict(r) for r in rows]
    blocked = {}
    for row in rows:
        gen, stage = row["generation"], row["stage"]
        row.update(outcome="unknown", historicalFinish=None)
        if row.get("gap"):
            blocked.setdefault(gen, row["run"])
            continue
        brief = row.get("briefSha256")
        row["before"] = request(row, row["invocation"], brief)
        if gen in blocked:
            row.update(outcome="dependent", blockedBy=blocked[gen])
            continue
        change = stage == phase and (generation is None or gen == generation)
        selected = invoke(row["requested"], stage, effort) if change and effort else row["invocation"]
        after = request(row, selected, replacement if change and replacement else brief)
        row.update(after=after, proposed=selected)
        if row["before"] != after:
            blocked[gen] = row["run"]
            row["outcome"] = "fresh"
        else:
            row.update(outcome="preserved", historicalFinish=row["finish"])
    summary = dict(counts=dict(Counter(r["outcome"] for r in rows)),
                   gaps=dict(Counter(r["gap"] for r in rows if r.get("gap"))),
                   first=next((r["run"] for r in rows if r["outcome"] == "fresh"), None),
                   invocations=sum("invocation" in r for r in rows),
                   finishes=sum(bool(r["historicalFinish"]) for r in rows),
                   tasks=sum(len(r.get("tasks", ())) for r in rows),
                   keptPlans=sum("/plan-revisions/" in r.get("plan", "") for r in rows))
    return rows, summary
