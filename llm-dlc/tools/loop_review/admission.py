"""Re-evaluate explicit job prerequisites at observed admissions, holding other gates fixed."""
from collections import Counter
from datetime import datetime
import re
import sys

from . import digest, encode, engine, files
import scheduling

HISTORY = "factory-admissions/v1"
OUTCOMES = ("preserved", "intended", "unexpected", "dependent", "unknown")
SCOPES = ("all", *engine.PURPOSES)


def clock(value):
    if value:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            raise ValueError("an admission clock needs its time zone")
        return stamp


def context(data, sha, receipt=None):
    """Prepare inputs once for many forks. Index replacement chains without future outcomes."""
    history, inputs = data["history"], data["inputs"]
    facts = {r["id"]: r for r in history["jobs"]}
    if (data["schema"] != HISTORY or not re.fullmatch("[0-9a-f]{40}", history["revision"])
            or history["schema"] != files.HISTORY or list(facts) != sorted(inputs)
            or not facts or len(facts) != len(history["jobs"]) or history["sourceGaps"]):
        raise ValueError("need the complete reconciled job cohort in order")
    specs, consumers = {}, []
    for key, row in inputs.items():
        if (not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}", key)
                or not isinstance(row["needs"], list) or any(n not in facts for n in row["needs"])
                or row["supersedes"] is not None and not isinstance(row["supersedes"], str)
                or facts[key].get("invalid")):
            raise ValueError(f"unreconciled job evidence for {key}")
        specs[key] = dict(supersedes=row["supersedes"])
        if row["needs"]:
            consumers.append(key)
    # The gate uses a little of the time review. Still reproduce it in full,
    # including any parent and every observation outside the dependency graph.
    time, proposal, surprises = {}, None, 0
    if receipt is not None:
        reviewed = files.reproduce(receipt, history, digest(encode(history)))
        if reviewed["summary"]["violations"]:
            raise ValueError("the time review has baseline violations")
        time = {r["id"]: {k: r[k] for k in ("outcome", "reason", "open", "before", "after")}
                for r in reviewed["rows"]}
        proposal = receipt["reportSha256"]
        surprises = reviewed["summary"]["unexpected"]
        policy = reviewed["policy"]
        if any(policy[k] != engine.DEFAULT[k] for k in ("multiplier", "floor")):
            for key, decision in time.items():
                if (not decision["before"] and key not in policy["keepJobs"]
                        and facts[key].get("purpose") not in policy["keep"]):
                    decision["unconfirmed"] = True
    tag = data["promotion"] or {}
    matches, queue = set(tag.get("matches", [])), set(tag.get("queueMatches", []))
    if not queue <= matches <= facts.keys():
        raise ValueError("inconsistent promotion matches")
    known = scheduling.Known(specs, {})
    relevant = set(consumers)
    for key in consumers:
        for need in inputs[key]["needs"]:
            relevant.update(known.line(need))
    evidence = {}
    for key in sorted(relevant):
        fact = {k: v for k, v in facts[key].items() if k not in ("steps", "contextSha256")}
        evidence[key] = dict(fact, **{k: inputs[key].get(k) for k in
                             ("needs", "worker", "supersedes", "readiness", "attemptNumber")}, time=time.get(key),
                             promoted=key in matches, queueMatched=key in queue)
    rules = files.source_digest(scheduling)
    rows = [baseline(evidence, known, key, data["versions"], rules) for key in consumers]
    rows.sort(key=lambda r: (r["at"] is None, r["at"], r["id"]))
    return dict(historySha256=sha, revision=history["revision"], schedulerSha256=rules,
                readerSha256=files.source_digest(sys.modules[__name__]), total=len(inputs),
                timeReportSha256=proposal, timeUnexpected=surprises, evidence=evidence,
                promotion={k: v for k, v in tag.items() if k not in ("matches", "queueMatches")} or None), rows


def baseline(facts, known, key, versions, rules):
    """Only an unambiguous strictly earlier pass can witness the observed gate.

    A result's finish precedes staging. We check consistency with a recorded
    admission, never infer the instant a file became visible from that finish.
    """
    fact = facts[key]
    at = clock(fact.get("admittedAt"))
    row = dict(id=key, at=at, needs=[], violations=[], gap=None)
    version = versions.get(fact.get("runnerCommit")) or {}
    if not at:
        row["gap"] = "No recorded admission time"
    elif not version.get("scheduler") or version["scheduler"] != rules:
        row["gap"] = "Scheduler version unavailable or different"
    elif not fact.get("runnerDigest") or fact["runnerDigest"] not in version["digests"]:
        row["gap"] = "Runner digest could not be reproduced"
    elif fact.get("attemptNumber") != 1:
        row["gap"] = "Uncertain attempt history"
    elif not clock(fact.get("startedAt")):
        row["gap"] = "No worker start time"
    elif at > clock(fact["startedAt"]):
        row["violations"].append("Admission after worker start")
    if fact.get("startedAt") and fact.get("finishedAt") and clock(fact["startedAt"]) > clock(fact["finishedAt"]):
        row["violations"].append("Worker finish before start")
    for need in fact["needs"]:
        edge = dict(job=need, by=None, collection="unknown", seconds=None)
        row["needs"].append(edge)
        if not at:
            continue
        # A job can supersede its own prerequisite. Its later result must
        # never justify this start. Do not give the earlier queue future jobs.
        witnesses = []
        uncertain = False
        for name in known.line(need):
            if name == key:
                continue
            other = facts[name]
            finish = clock(other.get("finishedAt"))
            if other.get("status") == "passed" and finish and finish < at:
                witnesses.append(name)
            elif not other.get("status") or other.get("status") == "passed" and (not finish or finish == at):
                uncertain = True
        if len(witnesses) != 1 or uncertain:
            row["gap"] = row["gap"] or "Missing or ambiguous earlier pass"
            continue
        source = facts[witnesses[0]]
        edge["by"] = source["id"]
        if collected := clock(source.get("collectedAt")):
            if collected < clock(source["finishedAt"]):
                row["violations"].append("Prerequisite collected before its finish")
            edge["seconds"] = (collected - at).total_seconds()
            if collected != at:
                edge["collection"] = "before" if collected < at else "later"
    if not row["gap"]:
        # The recorded cohort supplies the replacement links. Expose only
        # witnessed outcomes. This gate is independent of readiness and fit.
        passed = {e["by"]: "passed" for e in row["needs"]}
        job = dict(id=key, needs=[dict(job=e["job"]) for e in row["needs"]])
        states = scheduling.prerequisites(job, scheduling.Known(known.specs, passed))
        if (scheduling.decide(job, [], [], states)[0] != "queued"
                or any(s["by"] != e["by"] for s, e in zip(states, row["needs"], strict=True))):
            row["violations"].append("Earlier passes did not reproduce the admitted gate")
    return row


def compare(context, baselines, policy):
    """Process by the actual instant, breaking ties by ID only for display.

    Every supporting finish strictly precedes the admission. A changed
    provider invalidates its original pass even when already collected.
    """
    facts = context["evidence"]
    scope, start, keep, allow = (policy[k] for k in ("collectBefore", "at", "keep", "allow"))
    times = {r["id"]: r["at"] for r in baselines}
    if (scope is not None and scope not in SCOPES or any(k not in SCOPES for k in allow)
            or any(not times.get(k) for k in keep) or start and not times.get(start)
            or scope is None and (start or keep or allow)):
        raise ValueError("specify a collection policy and use only recorded consumer admissions")
    by_id = {}
    for original in baselines:
        key, at = original["id"], original["at"]
        fact = facts[key]
        active = (scope is not None and scope in ("all", fact["purpose"]) and key not in keep
                  and (not start or at is not None and at >= times[start]))
        edges = original["needs"]
        unknown = original["gap"]
        blocked = []
        for edge in edges:
            source = edge["by"]
            if not source:
                continue
            if source in times:
                parent = by_id.get(source)
                if not parent or parent["outcome"] == "unknown":
                    unknown = unknown or "Prerequisite admission unresolved"
                elif parent["outcome"] != "preserved":
                    blocked.append(source)
            decision = facts[source].get("time") or {}
            if decision.get("open"):
                blocked.append(source)
            if decision.get("unconfirmed"):
                unknown = unknown or "Prerequisite worker request unresolved"
        if original["violations"]:
            outcome, reason = "unknown", "Recorded gate disagrees with its evidence"
        elif original["gap"]:
            outcome, reason = "unknown", original["gap"]
        elif blocked:
            outcome, reason = "dependent", "A prerequisite needs fresh work before its pass can be used here"
        elif unknown:
            outcome, reason = "unknown", unknown
        elif active and any(e["collection"] == "later" for e in edges):
            outcome = "intended" if "all" in allow or fact["purpose"] in allow else "unexpected"
            reason = "The proposed gate would wait for a pass collected after this admission"
        elif active and any(e["collection"] == "unknown" for e in edges):
            outcome, reason = "unknown", "Collection missing or in the same second as admission"
        else:
            outcome = "preserved"
            reason = ("Every required pass had been collected" if active else
                      "Earlier passes support the recorded gate without requiring collection")
        by_id[key] = dict(id=key, outcome=outcome, reason=reason, needs=edges, blockedBy=sorted(set(blocked)),
                          requiresCollection=active, violations=original["violations"])
    rows = list(by_id.values())
    counts = Counter(r["outcome"] for r in rows)
    changed = [r for r in rows if r["outcome"] in ("intended", "unexpected")]
    lost = [r for r in rows if r["outcome"] != "preserved"
            and (facts[r["id"]].get("time") or {}).get("outcome") in ("intended", "unexpected")]
    summary = {k: counts[k] for k in OUTCOMES}
    summary.update(total=len(rows), first=changed[0]["id"] if changed else None,
                   lost=len(lost), firstLost=lost[0]["id"] if lost else None,
                   passes=sum(facts[r["id"]].get("status") == "passed" for r in rows
                              if r["outcome"] in ("intended", "unexpected", "dependent")),
                   violations=sum(bool(r["violations"]) for r in rows),
                   matched=sum(not r["gap"] and not r["violations"] for r in baselines),
                   gaps=dict(Counter(r["reason"] for r in rows if r["outcome"] == "unknown")))
    return dict(schema="factory-admission-review/v1", **context, policy=policy, summary=summary, rows=rows)


def protect(report):
    """Keep every changed time decision reachable using only per-consumer gate exceptions.

    Each supported admission needs all its unique earlier providers. Visit
    even the gates hidden behind another divergence. A local late collection
    forces an exception at that consumer regardless of other exceptions.
    """
    rows = {r["id"]: r for r in report["rows"]}
    todo = [k for k in rows if (report["evidence"][k]["time"] or {}).get("outcome") in ("intended", "unexpected")]
    visited, keep = set(), set(report["policy"]["keep"])
    while todo:
        key = todo.pop()
        if key not in rows or key in visited:
            continue
        visited.add(key)
        row = rows[key]
        for edge in row["needs"]:
            if row["requiresCollection"] and edge["collection"] == "later":
                keep.add(key)
            todo.append(edge["by"])
    return dict(report["policy"], keep=sorted(keep))
