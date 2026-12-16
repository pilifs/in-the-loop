"""Translate admissions into one occupancy projection for both resource reports."""
from collections import Counter, defaultdict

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
    if require_source and data.get("capacityVersions") is None:
        raise ValueError("need a capacity import with runner versions, use capacity --rev COMMIT --save FILE")
    for item in inputs.values():
        if w := item.get("worker"):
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
    return tuple(admission.clock(fact.get(k)) for k in ("admittedAt", "startedAt", "finishedAt"))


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


def _native(facts, inputs, caps):
    """Intern identity and numeric charge pairs separately from worker order."""
    groups, charges, records = {}, {}, []
    names = sorted({w["assignment"]["instance"] for item in inputs.values()
                    if (w := item.get("worker")) and "assignment" in w})
    streams = {key: i for i, key in enumerate(names)}

    def charge(value):
        return charges.setdefault((value["cpus"], value["memoryBytes"]), len(charges))

    missing = {"Interval": (None, (None, None, None))}
    for f in facts:
        key = f["id"]
        item = inputs[key]
        w = item.get("worker")
        a = w.get("assignment") if w else None
        if not a and not f.get("admittedAt"):
            records.append(missing)
            continue
        group = workers._group(f, w)
        group = groups.setdefault(group, len(groups)) if group else None
        if a or group is not None and item.get("attemptNumber") == 1:
            clocks = tuple(map(gates.tick, _clocks(f)))
        else:
            clocks = (gates.tick(admission.clock(f.get("admittedAt"))), None, None)
            group = None
        if not a:
            records.append({"Interval": (group, clocks)})
            continue
        if a["sequence"] > (1 << 64) - 1:
            return None
        cap = caps.get(key)
        own = a["sequence"], charge(cap["probes"][0]) if cap else None
        active = ([(c["sequence"], charge(c)) for c in cap["active"]] if cap else
                  [(n, None) for n in a["active"]])
        claim = dict(group=group, clocks=clocks, own=own, active=active)
        records.append({"Claim": (streams[a["instance"]], claim)})
    result = native.query({"Occupancy": records})
    if "Err" in result:
        i, issue = result["Err"]
        if issue == "Clocks":
            raise ValueError(f"worker clocks disagree with claim order at {facts[i]['id']}")
        if issue == "TooLarge":
            raise ValueError("too many worker overlaps")
        if issue == "Sequence":
            raise ValueError("two receipts for one worker assignment")
        # Preserve the v1 row-level diagnostics for contradictory claims.
        return None
    return result["Ok"]


def _portable(data):
    """Use the original reader's interval sweep and claim diagnostics."""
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


def prepare(data, sha, require_source, slots_only, *, scalar=False):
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
    projection = None if scalar or not native.library() else _native(facts, inputs, caps)
    if projection is None:
        projection, issues = _portable(data)
    else:
        issues = defaultdict(list)
    rows, seen = [], {}
    for f, links in zip(facts, projection["peers"], strict=True):
        key = f["id"]
        w = inputs[key].get("worker")
        peers = [facts[i]["id"] for i in links] if links else []
        row = dict(id=key, status=f.get("status"), purpose=f.get("purpose"), admittedAt=f.get("admittedAt"),
                   peers=peers, violations=issues[key], basis=None, outcome="unknown")
        rows.append(row)
        if slots_only:
            row["reason"] = "unreconciled job evidence" if f.get("invalid") else "no comparable worker or admission clock"
            if links is not None:
                a = w.get("assignment")
                if a:
                    row["assignment"] = a
                row.update(original=w["workers"], basis="claim" if a else "overlap",
                           occupied=len(a["active"]) if a else len(peers))
            continue
        row.update(source=sources.get(key), original=None, required=None, proposed=None, exceeded=[],
                   reason="unreconciled job evidence" if f.get("invalid") else "missing local runner receipt")
        if w:
            row.update(original=capacity._limits(w), basis="overlap" if links is not None and not w.get("assignment")
                       else "request")
            _reservation(row, w, caps[key], inputs, seen)
            if require_source and (sources[key] != "matched" or not caps[key] and any(sources[p] != "matched" for p in peers)):
                row.update(basis=None, reason="runner source or peer charge unverified")
    ties = []
    for indices in projection["ties"]:
        members = [rows[i] for i in indices]
        sample = members[0]
        names, peers = [r["id"] for r in members], sample["peers"]
        tie = dict(at=admission.clock(sample["admittedAt"]).isoformat(), members=names, peers=peers)
        if not slots_only:
            demand = capacity._total(capacity._peers(inputs, peers + names), dict(cpus=0, memoryBytes=0),
                                     len(peers) + len(names))
            if capacity._conflicts(demand, sample["original"]):
                for row in members:
                    row["violations"].append("simultaneous starts exceed recorded capacity")
            if not all(r["basis"] and not r["violations"] for r in members):
                continue
            tie["required"] = demand
        ties.append(tie)
    result = dict(revision=history["revision"], historySha256=sha, requireSource=require_source, inputs=inputs,
                  rows=[rows[i] for i in projection["order"]], ties=ties)
    if history["sourceGaps"]:
        result["sourceGaps"] = history["sourceGaps"]
    return result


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
