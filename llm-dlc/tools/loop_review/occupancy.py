"""Translate admissions into one occupancy projection for both resource reports."""
from collections import Counter, defaultdict
import re

from . import admission, capacity, files, gates, native, workers


def reconcile(data, require_source):
    """Only the capture's explicit quarantine rows may lack an input.
    Preserve each such position and the original gap count and file digest.
    """
    history, inputs = data["history"], data["inputs"]
    files.check_history(history)
    ids = [f["id"] for f in history["jobs"]]
    gaps = history["sourceGaps"]
    excluded = {f["id"] for f in history["jobs"] if f.get("invalid") is True
                and set(f) == {"id", "sources", "gap", "invalid"} and f["sources"] == []}
    if (data["schema"] != admission.HISTORY or not inputs or ids != sorted(inputs.keys() | excluded)
            or not excluded.isdisjoint(inputs) or type(gaps) is not int or gaps < len(excluded)
            or any(f.get("invalid") and f["id"] not in excluded for f in history["jobs"])):
        raise ValueError("expected reconciled admissions in order")
    versions = data.get("capacityVersions")
    if require_source and versions is None:
        raise ValueError("need a capacity import with runner versions, use capacity --rev COMMIT --save FILE")
    if versions is not None:
        if not isinstance(versions, dict):
            raise ValueError("invalid capacity versions")
        for commit, entry in versions.items():
            if (not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit)
                    or not isinstance(entry, dict) or "gate" not in entry
                    or entry["gate"] not in (None, "legacy", "recorded")
                    or not isinstance(pins := entry.get("digests"), list)
                    or any(not isinstance(pin, str) or not gates._PIN.fullmatch(pin) for pin in pins)
                    or pins != sorted(set(pins)) or len(pins) > 2
                    or entry["gate"] is not None and len(pins) != 1):
                raise ValueError("invalid capacity runner inventory")
    # Bare simulations have no locators and cannot substantiate a runner
    # version. Keep additional declared gaps (e.g. a broken index) visible.
    retained = [f for f in history["jobs"] if f["id"] not in excluded]
    if versions or any("sources" in f for f in retained):
        gates._incomplete(dict(jobs=retained, sourceGaps=gaps - len(excluded)),
                          require_sources=True, allow_extra_gaps=True)
    for item in inputs.values():
        w = item.get("worker")
        if w is not None:
            if type(w) is not dict or not w:
                raise ValueError("invalid worker observation")
            if type(w["workers"]) is not int or w["workers"] < 1:
                raise ValueError("invalid recorded worker count")
            if "capacity" in w and "assignment" not in w:
                raise ValueError("runner capacity has no corresponding worker assignment")
            if "assignment" in w:
                workers.slots.checked(w["assignment"])
            elif item.get("attemptNumber") is not None and type(item["attemptNumber"]) is not int:
                raise ValueError("invalid worker attempt number")
    if excluded:
        return dict(data, inputs={**inputs, **{key: {} for key in excluded}})
    return data


def _clocks(fact):
    return tuple(gates.clock(fact.get(k)) for k in ("admittedAt", "startedAt", "finishedAt"))


def check_claims(data):
    """Independent clock check for the portable reader, including transitive release bounds."""
    instances = defaultdict(list)
    for fact in data["history"]["jobs"]:
        if a := (data["inputs"][fact["id"]].get("worker") or {}).get("assignment"):
            instances[a["instance"]].append((a["sequence"], a["active"], fact))
    for entries in instances.values():
        floor, known = None, {}
        for n, active, fact in sorted(entries, key=lambda entry: entry[0]):
            current = set(active)
            for old in known.keys() - current:
                released = known.pop(old)
                if released and (floor is None or released > floor):
                    floor = released
            at, start, end = _clocks(fact)
            if at and (floor is None or at > floor):
                floor = at
            if (floor and any(t and t < floor for t in (at, start, end))) or (start and end and start > end):
                raise ValueError(f"worker clocks disagree with claim order at {fact['id']}")
            known[n] = end or start


def _native(facts, inputs, caps, sources, slots, require, allow, tolerance):
    """Supply one numeric tape. Indices in the answer still name the original inputs."""
    groups, charges, records, requests = {}, {}, [], []
    names = sorted({w["assignment"]["instance"] for item in inputs.values()
                    if (w := item.get("worker")) and "assignment" in w})
    streams = {key: i for i, key in enumerate(names)}
    maximum = (1 << 64) - 1

    def charge(value):
        return charges.setdefault((value["cpus"], value["memoryBytes"]), len(charges))

    missing = {"Interval": (None, (None, None, None))}
    for f in facts:
        key = f["id"]
        item = inputs[key]
        w = item.get("worker")
        a = w.get("assignment") if w else None
        if not a and f.get("admittedAt") is None:
            records.append(missing)
            if slots:
                requests.append(None)
                continue
        else:
            group = workers._group(f, w)
            group = groups.setdefault(group, len(groups)) if group else None
            clocks = tuple(map(gates.tick, _clocks(f)))
            if not a:
                records.append({"Interval": (group if item.get("attemptNumber") == 1 else None, clocks)})
        cap = caps.get(key)
        if w:
            if w["workers"] > maximum:
                return None
            budget = None
            if not slots:
                if (w["jobCpus"] > 2**53 or w["cpus"] > 2**53
                        or w["jobMemoryBytes"] > maximum or w["memoryBudgetBytes"] > maximum):
                    return None
                snapshot = None
                if cap:
                    if (cap["floorBytes"] > maximum or
                            any(c["cpus"] > 2**53 or c["memoryBytes"] > maximum
                                or (c.get("availableBytes") or 0) > maximum
                                for c in (*cap["probes"], *cap["active"]))):
                        return None
                    snapshot = cap["floorBytes"], [((c["cpus"], c["memoryBytes"]), c["availableBytes"])
                                                   for c in cap["probes"]]
                budget = (w["cpus"], w["memoryBudgetBytes"]), (w["jobCpus"], w["jobMemoryBytes"]), snapshot
            labels = f.get("status") == "passed", "all" not in allow and f.get("purpose") not in allow
            requests.append((w["workers"], budget, bool(a and a["early"]),
                             not require or sources[key] == "matched", labels))
        else:
            requests.append(None)
        if not a:
            continue
        if a["sequence"] > maximum:
            return None
        own = a["sequence"], charge(cap["probes"][0]) if cap else None
        active = ([(c["sequence"], charge(c)) for c in cap["active"]] if cap else
                  [(n, None) for n in a["active"]])
        records.append({"Claim": (streams[a["instance"]], (group, clocks, own, active))})
    table = native.Prepared({"Admissions": (tolerance, slots, records, requests, list(charges))})
    result = table.query("Reservations")
    if "Ok" in result:
        return table, result["Ok"]
    error = result["Err"]
    if isinstance(error, dict) and "Occupancy" in error:
        i, issue = error["Occupancy"]
        if issue == "Clocks":
            raise ValueError(f"worker clocks disagree with claim order at {facts[i]['id']}")
        if issue == "TooLarge":
            raise ValueError("too many worker overlaps")
        if issue == "Sequence":
            raise ValueError("two receipts for one worker assignment")
    # A contradictory baseline has no usable native index. Replay the
    # original reader to preserve each row's diagnostic, also for sums
    # requiring the originating runtime's rounding or arbitrary integers.
    return None


def _portable(data):
    """Use the original reader's interval sweep and claim diagnostics."""
    # Reject clocks that the source reader would silently round.
    for fact in data["history"]["jobs"]:
        if fact.get("admittedAt") is not None and not (data["inputs"][fact["id"]].get("worker") or {}).get("assignment"):
            _clocks(fact)
    check_claims(data)
    inputs = data["inputs"]
    facts = {f["id"]: f for f in data["history"]["jobs"]}
    positions = {key: i for i, key in enumerate(facts)}
    overlaps, instances, issues = workers._prepare(facts, inputs)
    times, groups, peers = [], defaultdict(list), []
    for key, f in facts.items():
        w = inputs[key].get("worker") or {}
        a = w.get("assignment") or {}
        at = admission.clock(f.get("admittedAt"))
        times.append((at is None, at, a.get("instance", ""), a.get("sequence", 0), positions[key]))
        if a:
            instance = instances[a["instance"]]
            peers.append([positions[instance[n][0]] for n in a["active"] if n in instance])
        elif key in overlaps:
            peers.append([positions[k] for k in overlaps[key]])
            _, start, end = workers._interval(f)
            if at == start < end:
                groups[at, workers._group(f, w)].append(positions[key])
        else:
            peers.append(None)
    ties = [members for _, members in sorted(groups.items(), key=lambda e: e[0][0]) if len(members) > 1]
    return dict(order=[t[-1] for t in sorted(times)], peers=peers, ties=ties), issues


def _reservation(row, w, cap, inputs, seen):
    """The Python runner's exact addition order and numeric types are part of v1."""
    peers, issues = row["peers"], row["violations"]
    record = w.get("assignment")
    count = (len(record["active"]) + int(record["early"]) if record else len(peers)) + 1
    if cap:
        active = {c["sequence"]: c for c in cap["active"]}
        for key in peers:
            other = inputs[key]["worker"]
            c = active[other["assignment"]["sequence"]]
            if c["cpus"] != other["jobCpus"] or c["memoryBytes"] < other["jobMemoryBytes"]:
                issues.append("active reservation disagrees with its receipt")
        capacity._charges(cap, w, seen, issues)
        row.update(basis="claim", required=capacity._total(cap["active"], cap["probes"][-1], count))
    else:
        row["required"] = capacity._total(capacity._peers(inputs, peers), capacity._request(w), count)
    if capacity._conflicts(row["required"], row["original"], w["jobCpus"]):
        issues.append("minimum reservation exceeds the recorded budget")


def prepare(data, sha, require_source, slots_only, *, compile_for=None):
    """Bind each reported reservation to the engine's positions without disclosing names."""
    history, inputs = data["history"], data["inputs"]
    facts, versions = history["jobs"], data.get("capacityVersions")
    caps, sources = {}, {}
    if not slots_only:
        for f in facts:
            key = f["id"]
            if w := inputs[key].get("worker"):
                caps[key] = capacity._check(w)
                sources[key] = capacity._source(f, w, versions)
    compiled = _native(facts, inputs, caps, sources, slots_only, require_source, *compile_for) if compile_for else None
    if compiled:
        table, projection = compiled
        issues = None
    else:
        table = None
        projection, issues = _portable(data)
    rows, seen = [], {}
    for i, (f, links) in enumerate(zip(facts, projection["peers"], strict=True)):
        key = f["id"]
        w = inputs[key].get("worker")
        peers = [facts[j]["id"] for j in links] if links else []
        row = dict(id=key, status=f.get("status"), purpose=f.get("purpose"), admittedAt=f.get("admittedAt"),
                   peers=peers, violations=[] if compiled else issues[key], basis=None, outcome="unknown")
        rows.append(row)
        if slots_only:
            row["reason"] = "unreconciled job evidence" if f.get("invalid") else "no comparable worker or admission clock"
            if links is not None:
                a = w.get("assignment")
                if a:
                    row["assignment"] = a
                row.update(original=w["workers"], basis="claim" if a else "overlap",
                           occupied=len(a["active"]) if a else len(peers))
                if compiled:
                    row["required"] = projection["demand"][i][0][0]
            continue
        row.update(source=sources.get(key), original=None, required=None, proposed=None, exceeded=[],
                   reason="unreconciled job evidence" if f.get("invalid") else "missing local runner receipt")
        if w:
            row.update(original=capacity._limits(w), basis="overlap" if links is not None and not w.get("assignment")
                       else "request")
            cap = caps[key]
            if compiled:
                (count, rate, size), eligible = projection["demand"][i]
                # Preserve the v1 JSON representation independently of
                # charge interning (an integral float is still a float).
                if cap:
                    row["basis"] = "claim"
                    integer = type(cap["probes"][-1]["cpus"]) is int and all(
                        type(c["cpus"]) is int for c in cap["active"])
                else:
                    integer = type(w["jobCpus"]) is int
                row["required"] = dict(workers=count, cpus=int(rate) if integer else rate, memoryBytes=size)
            else:
                _reservation(row, w, cap, inputs, seen)
                eligible = not require_source or (sources[key] == "matched" and
                                                   (cap or all(sources[p] == "matched" for p in peers)))
            if not eligible:
                row.update(basis=None, reason="runner source or peer charge unverified")
    ties, rates = [], []
    for group in projection["ties"]:
        indices = group[0] if compiled else group
        members = [rows[i] for i in indices]
        sample = members[0]
        names, peers = [r["id"] for r in members], sample["peers"]
        tie = dict(at=admission.clock(sample["admittedAt"]).isoformat(), members=names, peers=peers)
        if compiled and not slots_only:
            count, rate, size = group[1]
            rates.append(group[2])
            tie["required"] = dict(workers=count, cpus=int(rate), memoryBytes=size)
        elif not slots_only:
            demand = capacity._total(capacity._peers(inputs, peers + names), dict(cpus=0, memoryBytes=0),
                                     len(peers) + len(names))
            if capacity._conflicts(demand, sample["original"]):
                for row in members:
                    row["violations"].append("simultaneous starts exceed recorded capacity")
            if not all(r["basis"] and not r["violations"] for r in members):
                continue
            tie["required"] = demand
            rates.append(sum(int(inputs[p]["worker"]["jobCpus"]) for p in peers))
        ties.append(tie)
    result = dict(revision=history["revision"], historySha256=sha, requireSource=require_source, inputs=inputs,
                  rows=[rows[i] for i in projection["order"]], ties=ties)
    if history["sourceGaps"]:
        result["sourceGaps"] = history["sourceGaps"]
    return table, result, rates


def slots(context, limit, allow):
    """Render a worker-only comparison without a second occupancy reconstruction."""
    rows = {}
    for template in context["rows"]:
        key = template["id"]
        if not template["basis"]:
            rows[key] = template
        else:
            row = rows[key] = dict(template, violations=template["violations"].copy())
            a = row.get("assignment")
            workers._decision(row, row, context["inputs"][key]["worker"], row["occupied"],
                              bool(a and a["early"]), bool(a), limit, allow)
    ties = []
    for group in context["ties"]:
        members = [rows[k] for k in group["members"]]
        sample = members[0]
        floor = sample["occupied"] + len(members)
        if floor > sample["original"]:
            for row in members:
                row["violations"].append("simultaneous starts exceed recorded workers")
                row.update(outcome="unknown", reason="inconsistent baseline")
        elif sample["occupied"] < sample["proposed"] < floor:
            extra = floor - sample["proposed"]
            ties.append(dict(group, extra=extra, passes=max(0, extra - sum(r["status"] != "passed" for r in members)),
                             unexpected=max(0, extra - sum("all" in allow or r["purpose"] in allow for r in members))))
    rows = list(rows.values())
    changed = [r for r in rows if r["outcome"] in ("intended", "unexpected")]
    counts = Counter(r["outcome"] for r in rows)
    summary = {k: counts[k] for k in ("preserved", "intended", "unexpected", "unknown")}
    summary.update(total=len(rows), changed=len(changed), passes=sum(r["status"] == "passed" for r in changed),
                   first=changed[0]["id"] if changed else None, exact=sum(r["basis"] == "claim" for r in rows),
                   bounded=sum(r["basis"] == "overlap" for r in rows), violations=sum(bool(r["violations"]) for r in rows),
                   gaps=dict(Counter(r["reason"] for r in rows if r["outcome"] == "unknown")))
    summary.update(minimum=len(changed) + sum(g["extra"] for g in ties),
                   minimumPasses=summary["passes"] + sum(g["passes"] for g in ties),
                   extraUnexpected=sum(g["unexpected"] for g in ties))
    return dict(schema="factory-worker-review/v1", ties=ties, revision=context["revision"], limit=limit,
                historySha256=context["historySha256"], rulesSha256=files.source_digest(workers.slots),
                readerSha256=files.source_digest(workers), allow=allow, summary=summary, rows=rows)
