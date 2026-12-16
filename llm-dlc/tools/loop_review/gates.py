"""Map reconciled job evidence to the engine's ordered prerequisite decisions.

admission.py is the source-pinned v1 reference in every exported report.
The native path shares its scheduler and time receipts, never its answers.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
import re

from . import admission, dependencies, digest, encode, engine, files, native

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
TICK = timedelta(microseconds=1)
JOB = re.compile("[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}")


def tick(at):
    """A common integer microsecond clock for admissions and result handoffs."""
    return None if at is None else (at - EPOCH) // TICK


def _outcome(fact):
    finish = admission.clock(fact.get("finishedAt"))
    status = fact.get("status")
    if status is None:
        return "Uncertain"
    if status not in (*admission.scheduling.TERMINAL, "cancelled"):
        raise ValueError("unsupported worker status")
    if status != "passed":
        return "Excluded"
    return {"Completed": tick(finish)} if finish else "Uncertain"


def _time(receipt, history):
    if receipt is None:
        return {}, 0
    report = files.reproduce(receipt, history, digest(encode(history)))
    if report["summary"]["violations"]:
        raise ValueError("the time review has baseline violations")
    policy = report["policy"]
    revised = any(policy[k] != engine.DEFAULT[k] for k in ("multiplier", "floor"))
    keep = set(policy["keepJobs"])
    decisions = {}
    for r in report["rows"]:
        decision = {key: r[key] for key in ("outcome", "reason", "open", "before", "after")}
        if revised and not r["before"] and r["id"] not in keep and r["purpose"] not in policy["keep"]:
            decision["unconfirmed"] = True
        decisions[r["id"]] = decision
    return decisions, report["summary"]["unexpected"]


def _baseline(fact, at, sources, known, version, rules):
    key = fact["id"]
    start, end = (admission.clock(fact.get(k)) for k in ("startedAt", "finishedAt"))
    issues, edges, gap = [], [], None
    if not at:
        gap = "No recorded admission time"
    elif version.get("scheduler") != rules:
        gap = "Scheduler version unavailable or different"
    elif not fact.get("runnerDigest") or fact["runnerDigest"] not in version["digests"]:
        gap = "Runner digest could not be reproduced"
    elif fact["attemptNumber"] != 1:
        gap = "Uncertain attempt history"
    elif not start:
        gap = "No worker start time"
    elif at > start:
        issues.append("Admission after worker start")
    if start and end and start > end:
        issues.append("Worker finish before start")
    for need, source in zip(fact["needs"], sources, strict=True):
        edge = dict(job=need, by=None, collection="unknown", seconds=None)
        edges.append(edge)
        if source is None:
            gap = gap or "Missing or ambiguous earlier pass"
            continue
        edge["by"] = source["id"]
        if collected := admission.clock(source.get("collectedAt")):
            if collected < admission.clock(source["finishedAt"]):
                issues.append("Prerequisite collected before its finish")
            edge["seconds"] = (collected - at).total_seconds()
            if collected != at:
                edge["collection"] = "before" if collected < at else "later"
    if not gap:
        # Recheck the actual scheduler. The topology is private to this
        # call, and a new status map exposes only this decision's witnesses.
        known.statuses = {e["by"]: "passed" for e in edges}
        job = dict(id=key, needs=[dict(job=e["job"]) for e in edges])
        states = admission.scheduling.prerequisites(job, known)
        if (admission.scheduling.decide(job, [], [], states)[0] != "queued"
                or any(s["by"] != e["by"] for s, e in zip(states, edges, strict=True))):
            issues.append("Earlier passes did not reproduce the admitted gate")
    return dict(id=key, at=at, needs=edges, violations=issues, gap=gap)


def context(data, sha, receipt=None):
    history, inputs = data["history"], data["inputs"]
    files.check_history(history)
    facts = history["jobs"]
    ids = {r["id"]: i for i, r in enumerate(facts)}
    if (data["schema"] != admission.HISTORY or not ids or len(ids) != len(facts)
            or list(ids) != sorted(inputs) or type(history["sourceGaps"]) is not int or history["sourceGaps"]):
        raise ValueError("need the complete reconciled job cohort in order")
    records, requests, specs, clocks = [], [], {}, {}
    compiled = native.library()
    substitutions = {}
    for key, i in ids.items():
        row = inputs[key]
        parent, needs = row["supersedes"], row["needs"]
        if (not isinstance(key, str) or not JOB.fullmatch(key)
                or not isinstance(needs, list) or any(not isinstance(n, str) or n not in ids for n in needs)
                or needs and facts[i].get("purpose") not in engine.PURPOSES
                or row.get("attemptNumber") is not None and type(row["attemptNumber"]) is not int
                or parent is not None and not isinstance(parent, str) or facts[i].get("invalid")):
            raise ValueError(f"unreconciled job evidence for {key}")
        outcome = _outcome(facts[i])
        if not compiled:
            if parent in ids:
                substitutions.setdefault(parent, dict(needs=[]))
                substitutions[key] = dict(needs=[parent])
            continue
        specs[key] = dict(supersedes=parent)
        records.append((ids.get(parent), outcome))
        if needs:
            clocks[key] = admission.clock(facts[i].get("admittedAt"))
            requests.append((i, tick(clocks[key]), [ids[n] for n in needs]))
    if not compiled:
        # The v1 scheduler tolerates replacement rings. Neither reader
        # can establish the earlier version of a cyclic substitution.
        dependencies.Index(substitutions)
        return admission.context(data, sha, receipt)
    resolved = native.query({"Resolve": (records, requests)})
    tag = data["promotion"] or {}
    matched, queue = set(tag.get("matches", [])), set(tag.get("queueMatches", []))
    if not queue <= matched <= ids.keys():
        raise ValueError("inconsistent promotion matches")
    times, surprises = _time(receipt, history)
    evidence = {}
    for i in resolved["relevant"]:
        key = facts[i]["id"]
        fact = {k: v for k, v in facts[i].items() if k not in ("steps", "contextSha256")}
        evidence[key] = dict(fact, **{k: inputs[key].get(k) for k in
                             ("needs", "worker", "supersedes", "readiness", "attemptNumber")},
                             time=times.get(key), promoted=key in matched, queueMatched=key in queue)
    rules = files.source_digest(admission.scheduling)
    known = admission.scheduling.Known(specs, {})
    rows = []
    for key, providers in zip(clocks, resolved["providers"], strict=True):
        fact = evidence[key]
        version = data["versions"].get(fact.get("runnerCommit")) or {}
        sources = [facts[i] if i is not None else None for i in providers]
        rows.append(_baseline(fact, clocks[key], sources, known, version, rules))
    rows.sort(key=lambda r: (r["at"] is None, r["at"], r["id"]))
    return dict(historySha256=sha, revision=history["revision"], schedulerSha256=rules,
                readerSha256=files.source_digest(admission), total=len(ids),
                timeReportSha256=None if receipt is None else receipt["reportSha256"],
                timeUnexpected=surprises, evidence=evidence,
                promotion={k: v for k, v in tag.items() if k not in ("matches", "queueMatches")} or None), rows


def _project(context, baselines, policy):
    scope, start, keep, allow = (policy[k] for k in ("collectBefore", "at", "keep", "allow"))
    positions = {r["id"]: i for i, r in enumerate(baselines)}
    times = {r["id"]: r["at"] for r in baselines}
    if (scope is not None and scope not in admission.SCOPES or any(k not in admission.SCOPES for k in allow)
            or any(not times.get(k) for k in keep) or start and not times.get(start)
            or scope is None and (start or keep or allow)):
        raise ValueError("specify a collection policy and use only recorded consumer admissions")
    facts, keep = context["evidence"], set(keep)
    steps, labels = [], []
    for row in baselines:
        fact = facts[row["id"]]
        selected = (scope is not None and scope in ("all", fact["purpose"]) and row["id"] not in keep
                    and (not start or row["at"] is not None and row["at"] >= times[start]))
        sources = []
        for edge in row["needs"]:
            key = edge["by"]
            if key:
                result = facts[key].get("time") or {}
                sources.append((positions.get(key), bool(result.get("open")), bool(result.get("unconfirmed"))))
        states = {e["collection"] for e in row["needs"]}
        visibility = "Later" if "later" in states else "Unknown" if "unknown" in states else "Earlier"
        steps.append(dict(supported=not row["gap"] and not row["violations"], selected=selected,
                          visibility=visibility, sources=sources))
        labels.append(("all" in allow or fact["purpose"] in allow,
                       (fact.get("time") or {}).get("outcome") in ("intended", "unexpected"),
                       fact.get("status") == "passed"))
    return steps, labels


def compare(context, baselines, policy):
    if not native.library():
        return admission.compare(context, baselines, policy)
    steps, labels = _project(context, baselines, policy)
    decisions = native.query({"Gates": steps})
    rows, lost, changed, passes = [], [], [], 0
    for original, step, (allowed, protected, passed), (finding, causes) in zip(
            baselines, steps, labels, decisions, strict=True):
        key, edges = original["id"], original["needs"]
        blocked = []
        if causes:
            providers = [e["by"] for e in edges if e["by"]]
            blocked = sorted({providers[i] for i in causes})
        outcome = "unknown"
        if finding == "MissingBaseline":
            reason = "Recorded gate disagrees with its evidence" if original["violations"] else original["gap"]
        elif finding == "Dependent":
            outcome, reason = "dependent", "A prerequisite needs fresh work before its pass can be used here"
        elif finding == "MissingDecision":
            reason = "Prerequisite admission unresolved"
        elif finding == "MissingResult":
            reason = "Prerequisite worker request unresolved"
        elif finding == "Changed":
            changed.append(key)
            outcome = "intended" if allowed else "unexpected"
            reason = "The proposed gate would wait for a pass collected after this admission"
        elif finding == "MissingVisibility":
            reason = "Collection missing or in the same second as admission"
        elif finding == "Same":
            outcome = "preserved"
            reason = ("Every required pass had been collected" if step["selected"] else
                      "Earlier passes support the recorded gate without requiring collection")
        else:
            raise ValueError(f"unknown gate decision {finding}")
        if protected and outcome != "preserved":
            lost.append(key)
        passes += passed and finding in ("Changed", "Dependent")
        rows.append(dict(id=key, outcome=outcome, reason=reason, needs=edges, blockedBy=blocked,
                         requiresCollection=step["selected"], violations=original["violations"]))
    counts = Counter(row["outcome"] for row in rows)
    summary = {k: counts[k] for k in admission.OUTCOMES}
    summary.update(total=len(rows), first=next(iter(changed), None), passes=passes,
                   lost=len(lost), firstLost=next(iter(lost), None),
                   violations=sum(bool(r["violations"]) for r in rows),
                   matched=sum(step["supported"] for step in steps),
                   gaps=dict(Counter(r["reason"] for r in rows if r["outcome"] == "unknown")))
    return dict(schema="factory-admission-review/v1", **context, policy=policy, summary=summary, rows=rows)


def protect(report):
    """Follow every provider, even behind a known earlier divergence."""
    if not native.library():
        return admission.protect(report)
    facts = report["evidence"]
    nodes = {key: dict(needs=[]) for key in facts}
    targets, late, seen = [], set(), set()
    consumers = {r["id"] for r in report["rows"]}
    for r in report["rows"]:
        key = r["id"]
        if (facts[key]["time"] or {}).get("outcome") in ("intended", "unexpected"):
            targets.append(key)
        for edge in r["needs"]:
            if edge["by"]:
                if edge["by"] in consumers and edge["by"] not in seen:
                    # Missing or contradictory clocks can give backward
                    # edges and even rings. Retain the v1 diagnostics.
                    return admission.protect(report)
                nodes[key]["needs"].append(edge["by"])
            if r["requiresCollection"] and edge["collection"] == "later":
                late.add(key)
        seen.add(key)
    keep = late.intersection(dependencies.Index(nodes).required(targets))
    return dict(report["policy"], keep=sorted(keep.union(report["policy"]["keep"])))


def cutovers(context, baselines, policy, *, audit=False):
    """Compare all distinct start instants, including the whole tied group.

    Only the start changes. Every alternative is independently replayable
    with the indicated job as the --at argument.
    """
    if not policy["collectBefore"] or policy["at"] is not None:
        raise ValueError("cutovers require a collection policy without a starting job")
    steps, labels = _project(context, baselines, policy)
    dated = sum(r["at"] is not None for r in baselines)
    cuts = [i for i in range(dated) if not i or baselines[i]["at"] != baselines[i - 1]["at"]]
    if not cuts:
        raise ValueError("no dated consumer admissions")

    def name(i):
        return None if i is None else baselines[i]["id"]

    def scalar(i):
        report = admission.compare(context, baselines, dict(policy, at=name(i)))
        return {k: report["summary"][k] for k in (*admission.OUTCOMES, "first", "firstLost", "passes", "lost")}

    rows = []
    for offset in range(0, len(cuts), 4096):
        group = cuts[offset:offset + 4096]
        batch = native.query({"Cutovers": (steps, labels, dated, group)}) if native.library() else None
        if batch is not None and len(batch) != len(group):
            raise ValueError("missing cutover summary")
        for n, i in enumerate(group):
            if batch is None:
                summary = scalar(i)
            else:
                item = batch[n]
                changed, dependent, unknown = item["direct"], item["dependent"], item["unknown"]
                summary = dict(preserved=len(steps) - changed - dependent - unknown, dependent=dependent,
                               intended=changed - item["unexpected"], unexpected=item["unexpected"], unknown=unknown,
                               passes=item["passes"], lost=item["lost"], first=name(item["first"]),
                               firstLost=name(item["first_lost"]))
                if (audit or n % 32 == 0) and encode(summary) != encode(scalar(i)):
                    raise ValueError(f"cutover differs from full replay at {name(i)}")
            rows.append(dict(at=name(i), admittedAt=baselines[i]["at"].isoformat(), **summary))
    return rows
