"""Re-evaluate a reviewed policy on another capture. Only rules carry over."""
from collections import Counter

from . import encode, files


def _change(a, b):
    if a is None:
        return "added"
    if b is None:
        return "absent"
    if encode(a) == encode(b):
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


def compare(prior, history, sha):
    """Reapply both proposals, with full baseline checks, including for retained IDs."""
    before = {r["id"]: r for r in prior["rows"]}
    facts = {f["id"]: f for f in history["jobs"]}
    inputs = {k: _change(before.get(k, {}).get("evidence"), facts.get(k)) for k in sorted(before.keys() | facts.keys())}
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
        if any(old.get(f) != row.get(f) for f in ("before", "after", "outcome", "open", "steps", "violations")):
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
    history, sha = files.load(args.after, args.expect)
    prior = files.verify(args.receipt, old, old_sha)
    report, delta = compare(prior, history, sha)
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
