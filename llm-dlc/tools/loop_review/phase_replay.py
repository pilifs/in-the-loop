"""Compare phase inputs in generation order. The invocation adapter performs no dispatch."""
from collections import Counter

from . import digest, encode

STAGES = ("generate", "setup", "domain")


def request_bytes(row, invocation, brief):
    return encode(["proof-phase-input/v1", row["contextSha256"], invocation, brief])


def eligible(row, stage):
    return not stage or row["stage"] == stage and (row["outcome"] in ("preserved", "fresh") or "briefChanged" in row)


def compare(rows, phase, effort, generation, replacement, invoke):
    """Recheck every baseline first. A changed input cuts only the rest of this generation."""
    rows = [dict(r) for r in rows]
    blocked, edited = {}, set()
    for row in rows:
        gen, stage = row["generation"], row["stage"]
        row.update(outcome="unknown", historicalFinish=None)
        change = stage == phase and (generation is None or gen == generation)
        brief = row.get("briefSha256")
        # The immutable start and freeze can agree on the bytes even when the
        # client settings are lost. Equality of that one input cannot restore a finish.
        if change and replacement and brief and (row.get("gap") or gen in blocked):
            different = replacement != brief
            row.update(outcome="fresh" if different else "unknown", briefChanged=different)
            if different:
                blocked[gen] = row["run"]
                edited.add(gen)
            else:
                blocked.setdefault(gen, row["run"])
            continue
        if row.get("gap"):
            if gen in edited:
                row.update(outcome="dependent", blockedBy=blocked[gen])
            blocked.setdefault(gen, row["run"])
            continue
        row["before"] = digest(request_bytes(row, row["invocation"], brief))
        if gen in blocked:
            row.update(outcome="dependent", blockedBy=blocked[gen])
            continue
        selected = invoke(row["requested"], stage, effort) if change and effort else row["invocation"]
        after = digest(request_bytes(row, selected, replacement if change and replacement else brief))
        row.update(after=after, proposed=selected)
        if row["before"] != after:
            edited.add(gen)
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
