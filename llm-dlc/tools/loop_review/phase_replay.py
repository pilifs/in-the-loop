"""Compare phase inputs in generation order. The invocation adapter performs no dispatch."""
from collections import Counter

from . import digest, encode
from .dependencies import Index

STAGES = ("generate", "setup", "domain")


def request_bytes(row, invocation, brief):
    return encode(["proof-phase-input/v1", row["contextSha256"], invocation, brief])


def eligible(row, stage):
    return not stage or row["stage"] == stage and (row["outcome"] in ("preserved", "fresh") or "briefChanged" in row)


def chains(rows):
    """Each launch reads the preceding start within its own generation."""
    previous = {}
    for row in rows:
        gen = row["generation"]
        parent = previous.get(gen)
        previous[gen] = row["run"]
        yield row, parent


def compare(rows, phase, effort, generation, replacement, invoke, *, proof=False):
    """Check the original requests first. Only plan edits on comparable inputs."""
    rows = [dict(r) for r in rows]
    nodes = {r["run"]: dict(needs=[] if prev is None else [prev]) for r, prev in chains(rows)}
    if len(nodes) != len(rows):
        raise ValueError("repeated phase producer")
    index = Index(nodes)
    gaps = index.explain(r["run"] for r in rows if r.get("gap"))
    changed = []
    for row in rows:
        run, stage = row["run"], row["stage"]
        brief = row.get("briefSha256")
        change = stage == phase and (generation is None or row["generation"] == generation)
        if change and replacement and brief and run in gaps:
            # A frozen input can establish divergence despite a missing
            # invocation. Equality alone cannot recover that invocation.
            row["briefChanged"] = different = replacement != brief
        else:
            if row.get("gap"):
                continue
            row["before"] = digest(request_bytes(row, row["invocation"], brief))
            if run in gaps:
                continue
            selected = invoke(row["requested"], stage, effort) if change and effort else row["invocation"]
            after = digest(request_bytes(row, selected, replacement if change and replacement else brief))
            row.update(after=after, proposed=selected)
            different = row["before"] != after
        if different:
            changed.append(run)

    edits = index.explain(changed)
    reasons = Counter(r["gap"] for r in rows if r.get("gap"))
    for row in rows:
        run = row["run"]
        row.update(outcome="unknown", historicalFinish=None)
        if run in edits:
            source = edits[run].source
            if source == run:
                row["outcome"] = "fresh"
            else:
                row.update(outcome="dependent", blockedBy=source)
                row.pop("after", None)
                row.pop("proposed", None)
        elif run not in gaps:
            row.update(outcome="preserved", historicalFinish=row["finish"])
        elif not row.get("gap") and "briefChanged" not in row:
            row["blockedBy"] = gaps[run].source
            if not proof:
                row["outcome"] = "dependent"
        # The proof view counts paths that were incomplete *before* this edit.
        # A changed frozen input and its dependents can still carry that gap.
        if proof and run in gaps and not row.get("gap"):
            row["gap"] = "preceding invocation unavailable"
    summary = dict(counts=dict(Counter(r["outcome"] for r in rows)), gaps=dict(reasons),
                   first=next((r["run"] for r in rows if r["outcome"] == "fresh"), None),
                   invocations=sum("invocation" in r for r in rows),
                   finishes=sum(bool(r["historicalFinish"]) for r in rows),
                   tasks=sum(len(r.get("tasks", ())) for r in rows),
                   keptPlans=sum("/plan-revisions/" in r.get("plan", "") for r in rows))
    return rows, summary


def context(nodes, session):
    """Make interleaved continuations distinct vertices. Return the session markers in order."""
    markers, latest = [], {}
    for position, leg in enumerate(session, 1):
        run, index = leg["run"], leg["leg"]
        start = "phase/" + run
        if start not in nodes or type(index) is not int or index != latest.get(run, 0) + 1:
            raise ValueError("unknown or out-of-order session leg")
        latest[run] = index
        phase = nodes[start]
        key = start
        if index > 1:
            key = f"leg/{run}/{index}"
            nodes[key] = dict(kind="leg", run=run, case=phase["case"], generation=phase["generation"],
                              stage=phase["stage"], start=leg["path"], gap=None, needs=[])
        node = nodes[key]
        node.update(position=position, leg=index, commit=leg["commit"])
        # An earlier session change hides every later edit in that session.
        if markers:
            node["needs"].insert(0, markers[-1])
        markers.append(key)
        phase["last"] = key
    return markers


def link(nodes, rows, session):
    """Shared topology for launch-only and combined worker comparisons."""
    for row, previous in chains(rows):
        key = "phase/" + row["run"]
        needs = [] if previous is None else ["phase/" + previous]
        needs.extend("job/" + task["job"] for task in row.get("tasks", ()))
        nodes[key] = dict(kind="phase", needs=needs, run=row["run"], stage=row["stage"],
                          case=row["case"], generation=row["generation"])
    markers = context(nodes, session)
    for row in rows:
        for job in row["jobs"]:
            node = nodes["job/" + job["id"]]
            owner = "phase/" + row["run"]
            if boundary := job.get("boundary"):
                node["boundary"] = boundary
                if boundary["leg"] > 1:
                    owner = f"leg/{row['run']}/{boundary['leg']}"
                # Exactly one sealed attempt of this run returns on each continuation.
                resume = nodes.get(f"leg/{row['run']}/{boundary['leg'] + 1}")
                if resume is not None:
                    if "returned" in resume or boundary["receiptPosition"] > resume["position"]:
                        raise ValueError("ambiguous or late worker result at session return")
                    resume["returned"] = job["id"]
                    resume["needs"].append("job/" + job["id"])
            node["needs"].append(owner)
    if any(nodes[k]["kind"] == "leg" and not nodes[k].get("returned") for k in markers):
        raise ValueError("shared continuation lacks a matching worker result")
    return markers
