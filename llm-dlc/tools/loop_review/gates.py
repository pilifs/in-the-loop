"""Translate private evidence to the engine's ordered prerequisite decisions.

The source-pinned v1 reader remains an independent scheduler oracle.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import cache
import re

from . import PORTABLE, ROOT, admission, dependencies, digest, encode, engine, files, native

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
TICK = timedelta(microseconds=1)
JOB = re.compile("[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}")
_PIN = re.compile("[a-f0-9]{64}")
_INDEX = re.compile(r"verification/results/(?:(?:[0-9]{4}/[0-9]{2}/[0-9]{2}|undated)/)?index\.json")
_CLOCK = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6}0*)?(?:Z|[+-]\d\d:[0-5]\d)", re.ASCII)
_GAPS = {None: None, "Undated": "No recorded admission time", "Rule": "Scheduler version unavailable or different",
         "Source": "Runner digest could not be reproduced", "Attempt": "Uncertain attempt history",
         "Start": "No worker start time", "Witness": "Missing or ambiguous earlier pass",
         "Incomplete": "Incomplete result evidence for this admission"}
_ISSUES = {"AfterStart": "Admission after worker start", "BeforeStart": "Worker finish before start",
           "AfterFinish": "Admission after worker finish", "EarlyVisibility": "Collection before execution",
           "ProviderClocks": "Contradictory prerequisite execution clocks",
           "ProviderVisibility": "Prerequisite collected before its finish"}
_STATES = (None, *admission.scheduling.TERMINAL, "cancelled")
_ORDER = {"Earlier": "before", "Later": "later", "Unknown": "unknown"}


def tick(at):
    """A common integer microsecond clock for admissions and result handoffs."""
    return None if at is None else (at - EPOCH) // TICK


def clock(value):
    if value is None:
        return None
    if not isinstance(value, str) or not _CLOCK.fullmatch(value):
        raise ValueError("expected an exact microsecond clock with its time zone")
    return admission.clock(value)


@cache
def _layout():
    """Use the factory's own locator rules without importing the runner."""
    if PORTABLE:
        from . import verification_layout
        return verification_layout
    from importlib import util
    spec = util.spec_from_file_location("verification_layout", ROOT / "verification/layout.py")
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _incomplete(history, require_sources, *, allow_extra_gaps=False):
    """Count unpaired sources independently, even when zero gaps are claimed.
    The importer checks the underlying bytes. No locator is opened here.
    """
    count = history["sourceGaps"]
    if type(count) is not int or count < 0:
        raise ValueError("invalid count of source gaps")
    # A synthetic script can supply an entire cohort of bare facts.
    # Imports and dependency tracking always require the source records.
    if not require_sources and not count and all("sources" not in f for f in history["jobs"]):
        return set()
    layout = _layout()
    incomplete, indexes = set(), {}
    for fact in history["jobs"]:
        key = fact["id"]
        refs = fact.get("sources")
        if not isinstance(refs, list) or not refs:
            raise ValueError(f"missing source inventory for {key}")
        spec = result = embedded = None
        indexed = False
        for ref in refs:
            if not isinstance(ref, dict):
                raise ValueError(f"invalid source inventory for {key}")
            path, pin = ref.get("path"), ref.get("sha256")
            if not isinstance(path, str) or not isinstance(pin, str) or not _PIN.fullmatch(pin):
                raise ValueError(f"invalid source inventory for {key}")
            if path.endswith("/result.json") and layout.result_id_of(path) == (key, "result.json"):
                if result and pin != result:
                    raise ValueError(f"divergent result copies for {key}")
                result = pin
            elif path.endswith("/index.json") and _INDEX.fullmatch(path):
                if indexes.setdefault(path, pin) != pin:
                    raise ValueError("inconsistent result index")
                indexed = True
            elif layout.job_id_of(path) == key:
                if spec and pin != spec:
                    raise ValueError(f"divergent specification copies for {key}")
                spec = pin
            elif path.endswith("/result.json#/job/spec") and embedded is None:
                embedded = path.removesuffix("#/job/spec")
            else:
                raise ValueError(f"unrecognized admission source for {key}")
        if embedded and (not indexed or spec or not any(r["path"] == embedded for r in refs)):
            raise ValueError(f"missing embedded specification source for {key}")
        if not (spec or embedded) or bool(result) != (fact.get("status") is not None):
            raise ValueError(f"inconsistent source inventory for {key}")
        if bool(result) != indexed:
            incomplete.add(key)
    if len(incomplete) > count or (not allow_extra_gaps and len(incomplete) != count):
        raise ValueError("cannot attribute every source gap to a recorded job")
    return incomplete


def _evidence(fact, version, rules, attempt):
    code = fact.get("runnerDigest")
    if (version is not None and (not isinstance(version, dict) or not isinstance(version.get("digests"), list))
            or code is not None and (not isinstance(code, str) or not _PIN.fullmatch(code))):
        raise ValueError(f"invalid runner evidence for {fact['id']}")
    if not version or version.get("scheduler") != rules:
        return "Rule"
    if not code or code not in version["digests"]:
        return "Source"
    return "Matched" if attempt == 1 else "Attempt"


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


def _projected(facts, requests, observations, inputs, clocks, declarations):
    result = native.query({"Baseline": (observations, requests)})
    rows = []
    for request, decision in zip(requests, result["decisions"], strict=True):
        key = facts[request[0]]["id"]
        edges = []
        for need, edge in zip(inputs[key]["needs"], decision["edges"], strict=True):
            provider, delay = edge["provider"], edge["delay"]
            edges.append(dict(job=need, by=None if provider is None else facts[provider]["id"],
                              collection=_ORDER[edge["visibility"]], seconds=None if delay is None else delay / 1_000_000))
            if declarations and edge["declared"]:
                edges[-1]["declared"] = True
        rows.append(dict(id=key, at=clocks[key][0], needs=edges, gap=_GAPS[decision["gap"]],
                         violations=[_ISSUES[v] for v in decision["violations"]]))
    return [facts[i]["id"] for i in result["relevant"]], rows


def _violations(times, provider=False):
    at, start, finish, collected = times
    if at and start and at > start:
        yield _ISSUES["ProviderClocks" if provider else "AfterStart"]
    elif not start and at and finish and at > finish:
        yield _ISSUES["ProviderClocks" if provider else "AfterFinish"]
    if start and finish and start > finish:
        yield _ISSUES["ProviderClocks" if provider else "BeforeStart"]
    last = finish or start or at
    if last and collected and last > collected:
        yield _ISSUES["ProviderVisibility" if provider else "EarlyVisibility"]


def _reference(data, clocks, rules, incomplete, declarations):
    """Replay the frozen baseline against the real scheduler, then check
    clocks the original reader didn't cover. Keep the reported facts intact.
    """
    inputs = data["inputs"]
    specs = {k: dict(supersedes=r["supersedes"]) for k, r in inputs.items()}
    dependencies.Index({k: dict(needs=[p] if (p := r["supersedes"]) in inputs else []) for k, r in inputs.items()})
    known = admission.scheduling.Known(specs, {})
    facts = {}
    for f in data["history"]["jobs"]:
        k = f["id"]
        facts[k] = dict(f, needs=inputs[k]["needs"], attemptNumber=inputs[k].get("attemptNumber"),
                        status=None if k in incomplete else f.get("status"))
    relevant, rows = set(), []
    for k, f in facts.items():
        if not f["needs"]:
            continue
        relevant.add(k)
        row = admission.baseline(facts, known, k, data["versions"], rules)
        if k in incomplete or (not f["status"] and row["at"]):
            row["gap"] = _GAPS["Incomplete"]
        issues = list(_violations(clocks[k]))
        at, start, _, _ = clocks[k]
        for edge in row["needs"]:
            need, provider = edge["job"], edge["by"]
            relevant.update(known.line(need))
            if provider:
                issues.extend(_violations(clocks[provider], True))
            finish = clocks[need][2]
            if (declarations and need != k and need not in known.superseders and facts[need]["status"] == "passed"
                    and finish and start and finish < start and (not at or finish < at)
                    and not any(_violations(clocks[need]))):
                edge["declared"] = True
        row["violations"] = issues + [v for v in row["violations"] if v not in _ISSUES.values()]
        rows.append(row)
    return sorted(relevant), rows


def context(data, sha, receipt=None, *, declarations=False, require_sources=False):
    history, inputs = data["history"], data["inputs"]
    files.check_history(history)
    facts = history["jobs"]
    ids = {r["id"]: i for i, r in enumerate(facts)}
    if (data["schema"] != admission.HISTORY or not ids or len(ids) != len(facts)
            or list(ids) != sorted(inputs)):
        raise ValueError("need the complete reconciled job declarations in order")
    incomplete = _incomplete(history, require_sources or declarations)
    if incomplete and declarations:
        raise ValueError("dependency tracking requires a complete source inventory")
    requests, clocks = [], {}
    participants = set()
    rules = files.source_digest(admission.scheduling)
    compiled = native.library()
    for key, i in ids.items():
        row, fact = inputs[key], facts[i]
        parent, needs = row["supersedes"], row["needs"]
        status = fact.get("status")
        if (not isinstance(key, str) or not JOB.fullmatch(key)
                or not isinstance(needs, list) or needs and any(not isinstance(n, str) or n not in ids for n in needs)
                or needs and fact.get("purpose") not in engine.PURPOSES
                or row.get("attemptNumber") is not None and type(row["attemptNumber"]) is not int
                or parent is not None and not isinstance(parent, str) or fact.get("invalid")
                or status not in _STATES
                or status is not None and fact.get("gap") is not None):
            raise ValueError(f"unreconciled job evidence for {key}")
        if parent in ids:
            participants.add(key)
            participants.add(parent)
        if needs:
            participants.add(key)
            participants.update(needs)
            evidence = _evidence(fact, data["versions"].get(fact.get("runnerCommit")), rules, row.get("attemptNumber"))
            if key in incomplete or status is None and fact.get("admittedAt") is not None:
                evidence = "Incomplete"
            if compiled:
                requests.append((i, evidence, [ids[n] for n in needs]))
    # Isolated vertices cannot supply results. Keep every original ordinal
    # and validate all completion clocks, including those outside the review.
    empty = (None, "Excluded", None, None, None, None)
    observations = [empty] * len(facts)
    for key, i in ids.items():
        fact = facts[i]
        end = clock(fact.get("finishedAt"))
        if key not in participants:
            continue
        at = clock(fact.get("admittedAt"))
        start, visible = clock(fact.get("startedAt")), clock(fact.get("collectedAt"))
        clocks[key] = (at, start, end, visible)
        if compiled:
            status = fact.get("status")
            outcome = ("Unknown" if key in incomplete or status is None else
                       "Success" if status == "passed" else "Excluded")
            observations[i] = (ids.get(inputs[key]["supersedes"]), outcome,
                               tick(at), tick(start), tick(end), tick(visible))
    if compiled:
        relevant, rows = _projected(facts, requests, observations, inputs, clocks, declarations)
    else:
        relevant, rows = _reference(data, clocks, rules, incomplete, declarations)
    tag = data["promotion"] or {}
    matched, queue = set(tag.get("matches", [])), set(tag.get("queueMatches", []))
    if not queue <= matched <= ids.keys() or matched & incomplete:
        raise ValueError("inconsistent promotion matches")
    times, surprises = _time(receipt, history)
    evidence = {}
    for key in relevant:
        fact = {k: v for k, v in facts[ids[key]].items() if k not in ("steps", "contextSha256")}
        evidence[key] = dict(fact, **{k: inputs[key].get(k) for k in
                             ("needs", "worker", "supersedes", "readiness", "attemptNumber")},
                             time=times.get(key), promoted=key in matched, queueMatched=key in queue)
    rows.sort(key=lambda r: (r["at"] is None, r["at"], r["id"]))
    coverage = dict(sourceGaps=len(incomplete), incomplete=sorted(incomplete)) if incomplete else {}
    return dict(historySha256=sha, revision=history["revision"], schedulerSha256=rules,
                readerSha256=files.source_digest(admission), total=len(ids),
                timeReportSha256=None if receipt is None else receipt["reportSha256"],
                timeUnexpected=surprises, evidence=evidence, **coverage,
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
    if report.get("sourceGaps"):
        raise ValueError("cannot protect a time review with incomplete result evidence")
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


def _summary(item, rows):
    changed, dependent, unknown = item["direct"], item["dependent"], item["unknown"]

    def name(i):
        return None if i is None else rows[i]["id"]

    return dict(preserved=len(rows) - changed - dependent - unknown, dependent=dependent,
                intended=changed - item["unexpected"], unexpected=item["unexpected"], unknown=unknown,
                passes=item["passes"], lost=item["lost"], first=name(item["first"]), firstLost=name(item["first_lost"]))


def _scenarios(facts, unit):
    """Only the evidence of consumers and their full substitution lines matters."""
    if unit not in ("result", "index"):
        raise ValueError("choose result or index evidence")
    groups, pins = {}, {}
    for key, fact in facts.items():
        if not fact.get("status"):
            continue
        if unit == "result":
            groups[key] = [key]
            continue
        indexes = set()
        refs = fact.get("sources")
        if not isinstance(refs, list):
            raise ValueError(f"missing result sources for {key}")
        for ref in refs:
            if not isinstance(ref, dict) or not isinstance(ref.get("path"), str):
                raise ValueError(f"invalid result source for {key}")
            path = ref["path"]
            if path.startswith("verification/results/") and path.endswith("/index.json"):
                if (not _INDEX.fullmatch(path)
                        or not isinstance(ref.get("sha256"), str) or not _PIN.fullmatch(ref["sha256"])
                        or pins.setdefault(path, ref["sha256"]) != ref["sha256"]):
                    raise ValueError("inconsistent result index")
                indexes.add(path)
                groups.setdefault(path, [])
        if not indexes:
            raise ValueError(f"no result index for {key}")
        # After losing one file a second index can still corroborate this result.
        if len(indexes) == 1:
            path, = indexes
            groups[path].append(key)
    if not groups:
        raise ValueError("no result evidence for the recorded prerequisites")
    return dict(sorted(groups.items()))


def losses(context, baselines, policy, unit, focus=None, *, audit=False):
    """Withdraw result support while keeping declarations, policy and clocks fixed."""
    if context.get("sourceGaps") or any(r["violations"] for r in baselines):
        raise ValueError("loss simulation needs a reconciled import without baseline violations")
    facts = context["evidence"]
    groups = _scenarios(facts, unit)
    if focus is not None:
        if focus not in groups:
            raise ValueError("focus must name an evidence group in this simulation")
        groups = {focus: groups[focus]}
    steps, labels = _project(context, baselines, policy)
    matched = sum(s["supported"] for s in steps)
    ids = {k: i for i, k in enumerate(facts)}
    parents = [ids.get(f["supersedes"]) for f in facts.values()]
    bases = [(ids[r["id"]], [ids[e["job"]] for e in r["needs"]]) for r in baselines]

    def scalar(lost):
        # Walk upward from each unavailable observation. Its own decision
        # needs that observation, never its replacements unless declared.
        line = set()
        for k in lost:
            while k in facts and k not in line:
                line.add(k)
                k = facts[k]["supersedes"]
        rows = []
        for r in baselines:
            if not r["gap"]:
                if r["id"] in lost:
                    r = dict(r, gap="Incomplete result evidence for this admission")
                elif any(e["job"] in line for e in r["needs"]):
                    r = dict(r, gap="Missing result evidence on a prerequisite line")
            rows.append(r)
        report = admission.compare(context, rows, policy)
        summary = {k: report["summary"][k] for k in (*admission.OUTCOMES, "first", "firstLost", "passes", "lost", "matched")}
        return summary, report["rows"]

    keys, rows, details = list(groups), [], None
    for offset in range(0, len(keys), 4096):
        group = keys[offset:offset + 4096]
        batch = None
        if native.library():
            scenarios = [[ids[k] for k in groups[name]] for name in group]
            batch = native.query({"Losses": (steps, labels, parents, bases, scenarios)})
            if len(batch) != len(group):
                raise ValueError("missing evidence loss summary")
        for n, key in enumerate(group):
            if batch is not None:
                summary = dict(_summary(batch[n], baselines), matched=matched - batch[n]["missing"])
            if batch is None or audit or n % 32 == 0:
                reference, checked = scalar(set(groups[key]))
                if batch is not None and encode(summary) != encode(reference):
                    raise ValueError(f"loss scenario differs from full replay at {key}")
                summary = reference
                if focus is not None:
                    details = checked
            rows.append(dict(source=key, observations=len(groups[key]), **summary))
    return rows, details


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
                summary = _summary(batch[n], baselines)
                if (audit or n % 32 == 0) and encode(summary) != encode(scalar(i)):
                    raise ValueError(f"cutover differs from full replay at {name(i)}")
            rows.append(dict(at=name(i), admittedAt=baselines[i]["at"].isoformat(), **summary))
    return rows
