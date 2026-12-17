"""Re-evaluate a reviewed policy on another capture. Only rules carry over."""
from collections import Counter

from . import bundle, digest, encode, files, native


UPDATE = "factory-time-update/v1"


def changes(before, after):
    """Reconcile unique occurrences, retaining missing IDs in the ordered union."""
    def inventory(rows):
        by_id = {}
        for fact in rows:
            key = fact["id"]
            if not isinstance(key, str) or not key or key in by_id:
                raise ValueError("empty or repeated history identity")
            if fact.get("contextSha256") is not None:
                bundle.unhex(fact["contextSha256"])
            by_id[key] = fact
        return by_id

    a, b = inventory(before), inventory(after)
    keys = sorted(a.keys() | b.keys())
    # Restore shares only untouched facts with its checked, immutable
    # parent. Keep their keys in the merge without sending their bodies.
    # One-sided entries never need comparison either.
    if native.library():
        for key in keys:
            if key not in a:
                b[key] = None
            elif key not in b:
                a[key] = None
            elif a[key] is b[key]:
                a[key] = b[key] = None
        kinds = native.query({"Revisions": [a, b]})
        return dict(zip(keys, kinds, strict=True))
    return {key: _change(a.get(key), b.get(key)) for key in keys}


def update(before_sha, history, after_sha, kinds):
    """Only locators and bound attribution can travel separately from the facts."""
    header = {k: v for k, v in history.items() if k != "jobs"}
    rows, references = [], {}
    for fact in history["jobs"]:
        key = fact["id"]
        change = kinds[key]
        if change == "references":
            references[key] = {k: fact[k] for k in ("sources", "lineage") if k in fact}
        elif change != "identical":
            rows.append(fact)
    return dict(schema=UPDATE, beforeSha256=before_sha, afterSha256=after_sha, header=header, rows=rows,
                references=references, absent=[k for k in kinds if kinds[k] == "absent"])


def restore(before, before_sha, packet, expected):
    """Always reconstruct and check the whole next history before replay."""
    if not expected or packet.get("afterSha256") != expected:
        raise ValueError("a history update requires --expect with the independent target history digest")
    if (set(packet) != {"schema", "beforeSha256", "afterSha256", "header", "rows", "references", "absent"}
            or packet["schema"] != UPDATE or packet["beforeSha256"] != before_sha
            or not isinstance(packet["header"], dict) or "jobs" in packet["header"]
            or not isinstance(packet["references"], dict) or not isinstance(packet["rows"], list)
            or not isinstance(packet["absent"], list)):
        raise ValueError("invalid history update or wrong parent")
    facts = {r["id"]: r for r in before["jobs"]}
    for key in packet["absent"]:
        if key not in facts:
            raise ValueError("invalid removal from history")
        del facts[key]
    for key, metadata in packet["references"].items():
        if key not in facts or not isinstance(metadata, dict) or not metadata.keys() <= {"sources", "lineage"}:
            raise ValueError("invalid reference update")
        fact = facts[key].copy()
        fact.pop("sources", None)
        fact.pop("lineage", None)
        facts[key] = dict(fact, **metadata)
    previous = None
    removed = set(packet["absent"])
    for row in packet["rows"]:
        key = row["id"]
        if ((previous is not None and previous >= key) or key in removed or key in packet["references"]):
            raise ValueError("unordered or repeated history edit")
        facts[key] = row
        previous = key
    target = dict(packet["header"], jobs=[facts[k] for k in sorted(facts)])
    if digest(encode(target)) != expected:
        raise ValueError("reconstructed history differs from supplied pin")
    files.validate_history(target)
    return target, expected


def _change(a, b):
    if a is None:
        return "added"
    if b is None:
        return "absent"
    if a is b or encode(a) == encode(b):
        return "identical"
    ignore = dict(sources=None)
    if a.get("contextSha256") and b.get("contextSha256"):
        if a["contextSha256"] != b["contextSha256"]:
            return "replaced"
        # A later queue import can locate the same job more precisely.
        # Keep the run, recorded facts and exact JSON types in the comparison.
        ignore["lineage"] = None
    if encode(dict(a, **ignore)) == encode(dict(b, **ignore)):
        return "references"
    return "revised"


def _crosses(row):
    return any(s["crossed"] for s in row["steps"])


def _passing(rows):
    return [r["id"] for r in rows if r["evidence"].get("status") == "passed"]


def _decision(row):
    return encode([row.get(k) for k in ("before", "after", "outcome", "open", "steps", "violations")])


def compare(prior, history, sha):
    """Reapply both proposals, with full baseline checks, including for retained IDs."""
    before = {r["id"]: r for r in prior["rows"]}
    inputs = changes((r["evidence"] for r in prior["rows"]), history["jobs"])
    parent = (prior.get("fork") or {}).get("policy")
    for policy in filter(None, (parent, prior["policy"])):
        for key in policy["keepJobs"]:
            # A named exception is only for this recorded decision, even if an
            # unrelated day index later changes or the spec gains a second locator.
            if inputs.get(key) not in ("identical", "references") or not before[key]["evidence"].get("contextSha256"):
                raise ValueError(f"cannot carry a named exception for {key} to an absent, changed or unbound job")

    previous = files.review(history, sha, parent) if parent else None
    report = files.review(history, sha, prior["policy"], previous)
    added = [r for r in report["rows"] if inputs[r["id"]] == "added"]
    covered = set((report.get("fork") or {}).get("coveredCrossings", []))
    protected = [r for r in added if r["id"] in covered]
    exposed = [r for r in added if _crosses(r)]
    counts = Counter(r["outcome"] for r in added)
    additions = {key: counts[key] for key in ("preserved", "intended", "unexpected", "unknown")}
    additions.update(total=len(added), open=sum(r["open"] for r in added),
                     crossings=[r["id"] for r in exposed], passingCrossings=_passing(exposed),
                     coveredCrossings=[r["id"] for r in protected], coveredPasses=_passing(protected))
    lost, gained, changed, risks = [], [], [], []
    for row in report["rows"]:
        key = row["id"]
        old = before.get(key)
        if row["evidence"].get("status") == "passed" and _crosses(row) and (
                not old or inputs[key] == "replaced" or old["evidence"].get("status") != "passed" or not _crosses(old)):
            risks.append(key)
        if old is None:
            continue
        if old["outcome"] != "unknown" and row["outcome"] == "unknown":
            lost.append(key)
        if old["outcome"] == "unknown" and row["outcome"] != "unknown":
            gained.append(key)
        if inputs[key] in ("replaced", "revised") and _decision(old) != _decision(row):
            changed.append(key)

    # Input categories partition the union. Coverage and risk lists can overlap.
    delta = dict(schema="factory-time-recheck/v1", prior=files.receipt(prior), current=files.receipt(report),
                 counts=dict(Counter(inputs.values())), inputs=inputs, additions=additions,
                 lostCoverage=lost, gainedCoverage=gained, changedDecisions=changed, newPassingCrossings=risks)
    return report, delta


def describe(delta):
    counts, a = delta["counts"], delta["additions"]
    print(f"Rechecked {delta['prior']['revision'][:12]} → {delta['current']['revision'][:12]}")
    print("Inputs in either history · " + " · ".join(f"{n:,} {k}" for k, n in sorted(counts.items())))
    print(f"Retained IDs · {len(delta['changedDecisions']):,} changed decisions · "
          f"{len(delta['gainedCoverage']):,} gained coverage · {len(delta['lostCoverage']):,} lost coverage")
    print(f"Added jobs · {a['total']:,} total · {a['preserved']:,} preserved · {a['intended']:,} intended · "
          f"{a['unexpected']:,} unexpected · {a['unknown']:,} unknown · {a['open']:,} open worker outcomes")
    print(f"Threshold crossings among additions · {len(a['crossings'])} jobs ({len(a['passingCrossings'])} passes) · "
          f"fork covered {len(a['coveredCrossings'])} other crossings ({len(a['coveredPasses'])} passes)")
    for label, ids in (("New passing crossing", delta["newPassingCrossings"]),
                       ("New passing job covered by fork", a["coveredPasses"]),
                       ("Lost coverage", delta["lostCoverage"])):
        if ids:
            print(f"{label} · {ids[0]}" + (f" and {len(ids)-1} more" if len(ids) > 1 else ""))


def run(args, describe_review):
    old, old_sha = files.load(args.before)
    prior = files.verify(args.receipt, old, old_sha)
    if args.from_update:
        packet, pin = files.read(args.after)
        history, sha = restore(old, old_sha, packet, args.expect)
    else:
        if args.restore:
            raise ValueError("--restore needs --from-update")
        history, sha = files.load(args.after, args.expect)
    report, delta = compare(prior, history, sha)
    if args.from_update or args.save_update:
        expected = update(old_sha, history, sha, delta["inputs"])
        if args.from_update:
            if digest(encode(expected)) != pin:
                raise ValueError("update differs from the canonical changes between these histories")
            if args.restore:
                files.save(args.restore, history)
        else:
            if digest(encode(history)) != sha:
                raise ValueError("a portable update needs a canonical target history")
            files.save(args.save_update, expected)
    if args.json:
        print(encode(delta).decode())
    else:
        describe(delta)
        describe_review(report)
    if args.save:
        files.put(args.save, encode(delta["current"]) + b"\n")
    if args.html:
        from . import page
        files.put(args.html, page.render(report, comparison=delta).encode())
    current = report["summary"]
    failed = current["violations"] or prior["summary"]["violations"]
    regression = (current["unexpected"] or delta["lostCoverage"] or delta["counts"].get("absent")
                  or delta["newPassingCrossings"] or current["sourceGaps"] > prior["summary"]["sourceGaps"])
    return int(bool(failed or (args.check and regression)))
