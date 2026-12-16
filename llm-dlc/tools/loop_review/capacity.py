"""Compare local admission ceilings at observed assignments and at incomplete older starts."""
from collections import Counter, defaultdict
import math
import re
import sys

import runner_capacity as gate
import worker_slots as slots
from . import admission, files, workers

GiB = 1 << 30
GATES = ("workers", "cpus", "memoryBytes")


def _source(fact, worker, versions):
    if versions is None:
        return "unchecked"
    entry = versions.get(fact.get("runnerCommit"))
    if not entry or not entry["digests"] or not fact.get("runnerDigest"):
        return "unavailable"
    if fact["runnerDigest"] not in entry["digests"]:
        return "mismatch"
    if entry["gate"] != ("recorded" if "capacity" in worker else "legacy"):
        return "unrecognized"
    return "matched"


def _positive(n):
    return type(n) in (int, float) and math.isfinite(n) and n > 0


def _check(w):
    for k in ("workers", "memoryBudgetBytes", "jobMemoryBytes"):
        if type(w[k]) is not int or w[k] <= 0:
            raise ValueError("expected a positive worker count and byte limits")
    if not _positive(w["cpus"]) or not _positive(w["jobCpus"]):
        raise ValueError("invalid runner or job CPU limit")
    if "capacity" in w:
        return gate.checked(w["capacity"], slots.checked(w["assignment"]))


def _charges(cap, worker, seen, issues):
    """Each active claim has one reservation across snapshots, even with a missing receipt."""
    record = worker["assignment"]
    initial = cap["probes"][0]
    if initial["cpus"] != worker["jobCpus"] or initial["memoryBytes"] < worker["jobMemoryBytes"]:
        issues.append("own reservation disagrees with the planned limits")
    for probe in cap["probes"]:
        if any(probe[k] < initial[k] for k in ("cpus", "memoryBytes")):
            issues.append("foreground headroom lowered the required reservation")
        if gate.below_floor(probe["availableBytes"], cap["floorBytes"], probe["memoryBytes"]):
            issues.append("admission would breach the physical memory floor")
    for charge in [dict(initial, sequence=record["sequence"]), *cap["active"]]:
        n = charge["sequence"]
        identity = record["instance"], n
        value = charge["cpus"], charge["memoryBytes"]
        if seen.setdefault(identity, value) != value:
            issues.append(f"inconsistent reservation for claim {n}")


def _limits(worker):
    return dict(workers=worker["workers"], cpus=worker["cpus"], memoryBytes=worker["memoryBudgetBytes"])


def _request(worker):
    return dict(cpus=worker["jobCpus"], memoryBytes=worker["jobMemoryBytes"])


def _total(active, request, count):
    # Keep the last addition separate as in Runner.fits, including rounding.
    return dict(workers=count, cpus=sum(r["cpus"] for r in active) + request["cpus"],
                memoryBytes=sum(r["memoryBytes"] for r in active) + request["memoryBytes"])


def _conflicts(demand, limit, own=0):
    hit = gate.exceeded(demand["cpus"], demand["memoryBytes"], limit["cpus"], limit["memoryBytes"])
    # A request over the CPU limit fails the planner even within the fit tolerance.
    if own > limit["cpus"] and "cpus" not in hit:
        hit.insert(0, "cpus")
    if not slots.room(demand["workers"] - 1, limit["workers"]):
        hit.insert(0, "workers")
    return hit


def _peers(inputs, keys):
    # The historical factory asked for whole CPUs. For incomplete histories,
    # round peer charges down to whole CPUs to avoid assuming a summation order.
    rows = [_request(inputs[k]["worker"]) for k in keys]
    return [dict(r, cpus=int(r["cpus"])) for r in rows]


def prepare(data, sha, require_source=False):
    history, inputs = data["history"], data["inputs"]
    facts = {r["id"]: r for r in history["jobs"]}
    if (data["schema"] != admission.HISTORY or history["schema"] != files.HISTORY
            or not re.fullmatch("[0-9a-f]{40}", history["revision"]) or not facts
            or list(facts) != sorted(inputs) or len(facts) != len(history["jobs"])
            or history["sourceGaps"] or any(f.get("invalid") for f in facts.values())):
        raise ValueError("expected a complete admissions history")
    versions = data.get("capacityVersions")
    if require_source and versions is None:
        raise ValueError("need a capacity import with runner versions, use capacity --rev COMMIT --save FILE")
    observations, sources = {}, {}
    for key, item in inputs.items():
        if worker := item.get("worker"):
            observations[key] = _check(worker)
            sources[key] = _source(facts[key], worker, versions)
    overlaps, assignments, issues = workers._prepare(facts, inputs)
    seen, rows, groups = {}, [], defaultdict(list)
    for key, fact in facts.items():
        item, source = inputs[key], sources.get(key)
        worker = item.get("worker")
        row = dict(id=key, status=fact.get("status"), purpose=fact["purpose"], admittedAt=fact.get("admittedAt"),
                   basis=None, peers=[], source=source, violations=issues[key], original=None, required=None,
                   proposed=None, exceeded=[], outcome="unknown", reason="missing local runner receipt")
        rows.append(row)
        if not worker:
            continue
        own = _request(worker)
        record, cap = worker.get("assignment"), observations[key]
        peers, count = overlaps.get(key, []), None
        row.update(original=_limits(worker), basis="overlap" if key in overlaps else "request")
        if record:
            instance = assignments[record["instance"]]
            peers = [instance[n][0] for n in record["active"] if n in instance]
            count = len(record["active"]) + 1 + int(record["early"])
            if cap:
                for charge in cap["active"]:
                    if charge["sequence"] in instance:
                        peer = inputs[instance[charge["sequence"]][0]]["worker"]
                        if charge["cpus"] != peer["jobCpus"] or charge["memoryBytes"] < peer["jobMemoryBytes"]:
                            row["violations"].append("active reservation disagrees with its receipt")
                _charges(cap, worker, seen, row["violations"])
                row.update(basis="claim", required=_total(cap["active"], cap["probes"][-1], count))
        elif key in overlaps:
            at, start, end = workers._interval(fact)
            if at == start and start < end:
                groups[(at, workers._group(fact, worker))].append(row)
        row["peers"] = peers
        if not cap:
            row["required"] = _total(_peers(inputs, peers), own, count or len(peers) + 1)
        if _conflicts(row["required"], row["original"], own["cpus"]):
            row["violations"].append("minimum reservation exceeds the recorded budget")
        if require_source and (source != "matched" or not cap and any(sources[p] != "matched" for p in peers)):
            row.update(basis=None, reason="runner source or peer charge unverified")
    ties = []
    for (at, _), members in sorted(groups.items(), key=lambda x: x[0][0]):
        if len(members) < 2:
            continue
        sample = members[0]
        peers = sample["peers"]
        keys = [r["id"] for r in members]
        demand = _total(_peers(inputs, [*peers, *keys]), dict(cpus=0, memoryBytes=0), len(peers) + len(keys))
        if _conflicts(demand, sample["original"]):
            for row in members:
                row["violations"].append("simultaneous starts exceed recorded capacity")
        elif all(r["basis"] and not r["violations"] for r in members):
            ties.append(dict(at=at.isoformat(), members=keys, peers=peers, required=demand))

    def order(row):
        a = inputs[row["id"]].get("worker", {}).get("assignment", {})
        return (not row["admittedAt"], admission.clock(row["admittedAt"]), a.get("instance", ""),
                a.get("sequence", 0), row["id"])
    rows.sort(key=order)
    return dict(revision=history["revision"], historySha256=sha, requireSource=require_source,
                inputs=inputs, rows=rows, ties=ties)


def _extra(inputs, peers, keys, limit):
    """Fewest failures in this subset of a tie. Give it first choice of all remaining room.

    For each attainable (count, CPU sum), retain the smallest memory sum.
    Dropping a more expensive path to the same state cannot hurt a later addition.
    """
    if not keys:
        return 0
    base = _total(_peers(inputs, peers), dict(cpus=0, memoryBytes=0), len(peers))
    if _conflicts(base, limit):
        return len(keys)
    space = {k: limit[k] - base[k] for k in GATES}
    best = {(0, 0): 0}
    for job in _peers(inputs, keys):
        for (n, cpu), memory in list(best.items()):
            c, m = cpu + job["cpus"], memory + job["memoryBytes"]
            if n >= space["workers"] or gate.exceeded(c, m, space["cpus"], space["memoryBytes"]):
                continue
            best[n+1, c] = min(best.get((n+1, c), m), m)
        if len(best) > 50000:
            raise ValueError("too many distinct costs in one tied group")
    return len(keys) - max(n for n, _ in best)


def _tie(context, rows, group, allowed):
    first = rows[group["members"][0]]
    limit = first["proposed"]
    if not _conflicts(group["required"], limit):
        return
    # Individual conflicts are already counted. Let the others go before
    # them, including when bounding passes and changes outside the scope.
    remaining = [rows[k] for k in group["members"] if not rows[k]["exceeded"]]

    def excess(subset):
        return _extra(context["inputs"], group["peers"], [r["id"] for r in subset], limit)
    if extra := excess(remaining):
        return dict(group, proposed=limit, extra=extra,
                    passes=excess(r for r in remaining if r["status"] == "passed"),
                    unexpected=excess(r for r in remaining if not allowed(r)))


def compare(context, policy):
    if ((policy["workers"] is not None and type(policy["workers"]) is not int)
            or any(x is not None and not _positive(x) for x in
                   (policy["cpus"], policy["workers"], policy["memoryGiB"]))):
        raise ValueError("supply positive finite resource ceilings")
    caps = dict(workers=policy["workers"], cpus=policy["cpus"],
                memoryBytes=int(policy["memoryGiB"] * GiB) if policy["memoryGiB"] else None)
    if caps["memoryBytes"] == 0:
        raise ValueError("memory ceiling is below one byte")

    def allowed(r):
        return "all" in policy["allow"] or r["purpose"] in policy["allow"]
    rows = {}
    for template in context["rows"]:
        r = rows[template["id"]] = template.copy()
        if original := r["original"]:
            r["proposed"] = {k: min(value, caps[k] or value) for k, value in original.items()}
        if r["violations"]:
            r["reason"] = "inconsistent baseline"
        elif r["basis"]:
            worker = context["inputs"][r["id"]]["worker"]
            r["exceeded"] = _conflicts(r["required"], r["proposed"], worker["jobCpus"])
            if r["exceeded"]:
                r.update(outcome="intended" if allowed(r) else "unexpected", reason="exceeds proposed capacity")
            elif (r["basis"] == "claim" or original == r["proposed"]
                  or worker.get("assignment") and all(original[k] == r["proposed"][k] for k in ("cpus", "memoryBytes"))):
                r.update(outcome="preserved", reason="local limits unchanged" if original == r["proposed"]
                         else "local capacity check still admits")
            else:
                r["reason"] = "reservations incomplete under a tighter limit"
    ties = [t for group in context["ties"] if (t := _tie(context, rows, group, allowed))]
    rows = list(rows.values())
    counts = Counter(r["outcome"] for r in rows)
    changes = [r for r in rows if r["exceeded"]]
    summary = {k: counts[k] for k in ("preserved", "intended", "unexpected", "unknown")}
    summary.update(total=len(rows), changed=len(changes), first=changes[0]["id"] if changes else None,
                   violations=sum(bool(r["violations"]) for r in rows),
                   passes=sum(r["status"] == "passed" for r in changes),
                   exact=sum(r["basis"] == "claim" for r in rows), bounded=sum(r["basis"] == "overlap" for r in rows),
                   requests=sum(r["basis"] == "request" for r in rows), requireSource=context["requireSource"],
                   matched=sum(r["source"] == "matched" for r in rows),
                   sources=dict(Counter(r["source"] for r in rows if r["source"])),
                   gaps=dict(Counter(r["reason"] for r in rows if r["outcome"] == "unknown")),
                   byGate={k: sum(k in r["exceeded"] for r in changes) for k in GATES},
                   multiple=sum(len(r["exceeded"]) > 1 for r in changes))
    summary.update(minimum=len(changes) + sum(g["extra"] for g in ties),
                   minimumPasses=summary["passes"] + sum(g["passes"] for g in ties),
                   extraUnexpected=sum(g["unexpected"] for g in ties))
    return dict(schema="factory-capacity-review/v1", revision=context["revision"],
                historySha256=context["historySha256"], rulesSha256=files.source_digest(gate),
                slotsSha256=files.source_digest(slots), occupancySha256=files.source_digest(workers),
                readerSha256=files.source_digest(sys.modules[__name__]),
                summary=summary, rows=rows, ties=ties, policy=policy)
