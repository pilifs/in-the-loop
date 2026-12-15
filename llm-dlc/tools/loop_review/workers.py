"""Fork just the worker-count gate at each admission, leaving peers on their original schedule."""
from collections import Counter, defaultdict
import json
import re
import sys

from . import admission, digest, encode, files
import worker_slots as slots


def _interval(fact):
    at, start, end = (admission.clock(fact.get(k)) for k in ("admittedAt", "startedAt", "finishedAt"))
    return (at, start, end) if at and start and end and at <= start <= end else None


def _group(fact, worker):
    # Runner handover can preserve the PID across a code change. Record grouping
    # assumptions explicitly and do not join unknown workers to one another.
    if (not worker or not re.fullmatch("[0-9a-f]{64}", worker["group"])
            or not fact.get("runnerDigest") or not fact.get("runnerCommit")):
        return None
    return (worker["group"], fact["runnerCommit"], fact["runnerDigest"], worker["workers"],
            worker["cpus"], worker["memoryBudgetBytes"], worker["isolation"])


def _prepare(facts, inputs):
    spans, assignments, issues = defaultdict(list), defaultdict(dict), defaultdict(list)
    for key, fact in facts.items():
        worker = inputs[key].get("worker")
        if not worker:
            continue
        if type(worker["workers"]) is not int or worker["workers"] < 1:
            raise ValueError("invalid recorded worker count")
        group = _group(fact, worker)
        if "assignment" in worker:
            record = slots.checked(worker["assignment"])
            instance = assignments[record["instance"]]
            n = record["sequence"]
            if n in instance:
                raise ValueError("two receipts for one worker assignment")
            instance[n] = (key, group, record)
        elif group and inputs[key].get("attemptNumber") == 1 and (interval := _interval(fact)):
            spans[group].append((key, *interval))
    for instance in assignments.values():
        previous, prior, identity = 0, set(), None
        for n, (key, group, record) in sorted(instance.items()):
            # Missing receipts are allowed. A previous observation can still
            # show that a running assignment had already returned its slot.
            if previous and identity != group:
                issues[key].append("runner identity changed in one instance")
            if any(k < previous and k not in prior for k in record["active"]):
                issues[key].append("released assignment reappeared")
            previous, prior, identity = n, set(record["active"]), group
    overlaps = {}
    for intervals in spans.values():
        # Process starts in clock order, holding only the intervals which
        # can still overlap. At equal clocks no peer gets priority by ID.
        starts = sorted((began, key, ended) for key, _, began, ended in intervals)
        pos, active = 0, {}
        for key, at, start, _ in sorted(intervals, key=lambda span: span[1]):
            while pos < len(starts) and starts[pos][0] < at:
                _, peer, end = starts[pos]
                active[peer] = end
                pos += 1
            active = {peer: end for peer, end in active.items() if end > at}
            overlaps[key] = sorted(peer for peer, end in active.items() if end > start)
    return overlaps, assignments, issues


def _decision(fact, row, worker, count, early, exact, limit, allow):
    baseline = worker["workers"]
    proposed = min(baseline, limit)
    required = count + 1 + int(early)
    row.update(original=baseline, proposed=proposed, occupied=count, required=required,
               basis="claim" if exact else "overlap")
    if not slots.room(count, baseline, early):
        row["violations"].append("occupied slots contradict the recorded admission")
    if row["violations"]:
        row["reason"] = "inconsistent baseline"
    elif not slots.room(count, proposed, early):
        row.update(outcome="intended" if "all" in allow or fact["purpose"] in allow else "unexpected",
                   reason="no slot under the proposed ceiling")
    elif exact or baseline == proposed:
        row.update(outcome="preserved", reason="worker-count gate still admits")
    else:
        row["reason"] = "overlap alone cannot establish an available slot"


def review(data, sha, limit, allow):
    if type(limit) is not int or limit < 1:
        raise ValueError("the worker ceiling must be positive")
    history, inputs = data["history"], data["inputs"]
    facts = {r["id"]: r for r in history["jobs"]}
    if (data["schema"] != admission.HISTORY or history["schema"] != files.HISTORY
            or list(facts) != sorted(inputs) or len(facts) != len(history["jobs"])
            or not facts or history["sourceGaps"] or any(f.get("invalid") for f in facts.values())):
        raise ValueError("expected the complete admissions history")
    overlaps, assignments, issues = _prepare(facts, inputs)
    rows, groups = [], defaultdict(list)
    for key, fact in facts.items():
        item = inputs[key]
        worker = item.get("worker")
        row = dict(id=key, admittedAt=fact.get("admittedAt"), status=fact.get("status"), purpose=fact.get("purpose"),
                   outcome="unknown", reason="no comparable worker or admission clock", basis=None,
                   violations=issues[key], peers=[])
        rows.append(row)
        group = _group(fact, worker)
        if not worker:
            continue
        if record := worker.get("assignment"):
            instance = assignments[record["instance"]]
            row.update(assignment=record, peers=[instance[n][0] for n in record["active"] if n in instance])
            _decision(fact, row, worker, len(record["active"]), record["early"], True, limit, allow)
        elif group and item.get("attemptNumber") == 1 and (interval := _interval(fact)):
            at, start, _ = interval
            # A strict interval avoids inventing a within-second order. The
            # original slot could also have been held well after the finish.
            peers = overlaps[key]
            row.update(peers=peers)
            _decision(fact, row, worker, len(peers), False, False, limit, allow)
            if at == start and start < interval[2]:
                groups[(at, group)].append(row)
    ties = []
    # Every member held a slot together at the end of that second. There is
    # no order within it. Attribute only the unavoidable excess to the group.
    for (at, _), members in sorted(groups.items(), key=lambda entry: entry[0][0]):
        if len(members) < 2:
            continue
        sample = members[0]
        floor = sample["occupied"] + len(members)
        if floor > sample["original"]:
            for row in members:
                row["violations"].append("simultaneous starts exceed recorded workers")
                row.update(outcome="unknown", reason="inconsistent baseline")
        if sample["violations"] or sample["occupied"] >= sample["proposed"] or floor <= sample["proposed"]:
            continue
        extra = floor - sample["proposed"]
        ties.append(dict(at=at.isoformat(), members=[r["id"] for r in members], peers=sample["peers"],
                         extra=extra, passes=max(0, extra - sum(r["status"] != "passed" for r in members)),
                         unexpected=max(0, extra - sum("all" in allow or r["purpose"] in allow for r in members))))
    rows.sort(key=lambda r: (not r["admittedAt"], admission.clock(r["admittedAt"]),
                             r.get("assignment", {}).get("instance", ""),
                             r.get("assignment", {}).get("sequence", 0), r["id"]))
    changed = [r for r in rows if r["outcome"] in ("intended", "unexpected")]
    counts = Counter(r["outcome"] for r in rows)
    summary = {k: counts[k] for k in ("preserved", "intended", "unexpected", "unknown")}
    summary.update(total=len(rows), changed=len(changed), passes=sum(r["status"] == "passed" for r in changed),
                   first=changed[0]["id"] if changed else None,
                   exact=sum(r["basis"] == "claim" for r in rows), bounded=sum(r["basis"] == "overlap" for r in rows),
                   violations=sum(bool(r["violations"]) for r in rows),
                   gaps=dict(Counter(r["reason"] for r in rows if r["outcome"] == "unknown")))
    summary.update(minimum=len(changed) + sum(g["extra"] for g in ties),
                   minimumPasses=summary["passes"] + sum(g["passes"] for g in ties),
                   extraUnexpected=sum(g["unexpected"] for g in ties))
    return dict(schema="factory-worker-review/v1", ties=ties, revision=history["revision"], historySha256=sha,
                rulesSha256=files.source_digest(slots), readerSha256=files.source_digest(sys.modules[__name__]),
                limit=limit, allow=allow, summary=summary, rows=rows)


def run(args, offline):
    sys.addaudithook(offline)
    data, sha = files.read(args.history)
    report = review(data, sha, args.limit, sorted(set(args.allow or [])))
    result = digest(encode(report))
    if args.expect and args.expect != result:
        raise ValueError("worker review differs from the supplied pin")
    s = report["summary"]
    if args.job:
        key = args.job
        rows = {r["id"]: r for r in report["rows"]}
        if key not in rows:
            raise ValueError("job outside this history")
        row = rows[key]
        keys = {key, *row["peers"]}
        tie = next((g for g in report["ties"] if key in g["members"]), None)
        if tie:
            keys.update(tie["members"])
        facts = {r["id"]: r for r in data["history"]["jobs"] if r["id"] in keys}
        evidence = {k: dict(facts[k], worker=data["inputs"][k].get("worker")) for k in keys}
        print(json.dumps(dict(row=row, tie=tie, evidence=evidence, reportSha256=result), indent=2, sort_keys=True))
    elif args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        print(f"{s['total']:,} jobs · {s['exact']} claim snapshots · {s['bounded']:,} clock bounds · "
              f"{s['violations']} violations")
        print(" · ".join(f"{s[k]} {k}" for k in ("preserved", "intended", "unexpected", "unknown")))
        print(f"Worker ceiling {args.limit} · {s['changed']} identified conflicts ({s['passes']} historical passes)")
        print(f"At least {s['minimum']} conflicts including tied starts · at least {s['minimumPasses']} historical passes")
        if s["extraUnexpected"]:
            print(f"Additional out-of-scope changes within ties · at least {s['extraUnexpected']}")
        for reason, count in sorted(s["gaps"].items()):
            print(f"{count} · {reason}")
        if s["first"]:
            print("First identified conflict ·", s["first"])
        if report["ties"]:
            first = report["ties"][0]
            print(f"First unresolved group · {first['at']} · at least {first['extra']} of {len(first['members'])} starts")
        print("Independent decisions at recorded occupancy. Later execution remains open.")
        print("Report SHA-256", result)
    return int(bool(s["violations"] or args.check and (s["unexpected"] or s["extraUnexpected"])))
