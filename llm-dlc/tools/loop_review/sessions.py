"""Read-only session review, with an optional pinned or fully rechecked restart."""
import sys

from . import digest, downstream, encode, files, session_case, session_replay as engine


def describe(report, sha):
    summary = report["summary"]
    print(f"Journal through event {report['through']:,} at {report['revision']}")
    print(f"{summary['total']} starts · {summary['matched']} handovers reproduced "
          f"({summary['measured']} measured, {summary['compacted']} already compacted) · "
          f"{summary['missing']} starts without a handover")
    print(f"{summary['unlabelled']} handovers have no phase label and stay outside the proposal.")
    print(" · ".join(f"{summary[k]} {k}" for k in engine.OUTCOMES))
    first = summary["first"]
    if first:
        row = next(r for r in report["rows"] if r["sequence"] == first)
        print(f"First change at event {first} · {row['run']} · {row['handover']['did']} → {row['proposed']}")
        print(f"{summary['withheld']} later handovers depend on changed inputs.")
    if "jobs" in report:
        downstream.describe(report["jobs"])
    print("No session contents read or agent actions taken.")
    print("State SHA-256", report["stateSha256"])
    print("Report SHA-256", sha)


def alternatives(history, sha, report, links=None):
    """Offer thresholds on either side of the recorded action boundary, with a pin per report."""
    current = report["policy"]
    base = current if current["threshold"] else dict(engine.BASE, threshold=400000, allow=["review"])
    hands = [row["handover"] for row in report["rows"] if row["handover"]
             and not row.get("override") and engine.selected(row, base)]
    if not hands:
        return []
    values = {400000, 450000, 550000}
    for action, edge in (("nothing", max), ("compact-first", min), ("new-session", min)):
        counts = [h["contextTokens"] for h in hands if h["did"] == action and h["contextTokens"] is not None]
        if counts and edge(counts) >= 1000:
            values.update((edge(counts), edge(counts) + 1))
    if current["phase"] in ("domain", "all") and (first := report["summary"]["first"]):
        changed = next(r for r in report["rows"] if r["sequence"] == first)
        count = changed["handover"]["contextTokens"]
        values.update((count, count + 1))
    if links:
        # Offer both sides of the first linked time change, even if its
        # measurement is inadmissible on the currently displayed branch.
        for row in report["rows"]:
            linked = links["groups"].get(str(row["sequence"]), ())
            count = (row["handover"] or {}).get("contextTokens")
            if (count is not None and count >= 1000 and engine.selected(row, base)
                    and any(j["outcome"] in ("intended", "unexpected") for j in linked)):
                values.update((count, count + 1))
                break
    variants = []
    for policy in [engine.BASE, *(dict(base, threshold=n) for n in sorted(values))]:
        if policy == current:
            continue
        snapshot = engine.replay(history, policy, report["through"])
        other = engine.report(history, sha, snapshot)
        if links:
            other["jobs"] = downstream.assess(links, other)
        changes = [d for r, d in zip(report["rows"], snapshot["state"]["decisions"], strict=True)
                   if any(r[k] != v for k, v in d.items())]
        variants.append(dict(policy=policy, changes=changes, summary=other["summary"],
                             stateSha256=other["stateSha256"], reportSha256=digest(encode(other)),
                             case=session_case.freeze(other, snapshot)))
        if links:
            variants[-1]["jobs"] = other["jobs"]
    return variants


def run(args, offline):
    revision, save = getattr(args, "rev", None), getattr(args, "save", None)
    if bool(revision) == bool(args.history) or (save and not revision):
        raise ValueError("supply a history or --rev with optional --save")
    if revision:
        from .session_capture import capture
        history = capture(revision)
        sha = digest(encode(history))
    sys.addaudithook(offline)
    if not revision:
        history, sha = files.read(args.history)
    engine.validate(history)
    if args.resume and not (args.pin or args.audit):
        raise ValueError("a restart needs a trusted snapshot --pin or --audit from the beginning")
    if not args.resume and (args.pin or args.audit):
        raise ValueError("--pin and --audit are for --resume")
    saved = files.read(args.resume, args.pin)[0] if args.resume else None
    policy = dict(threshold=args.threshold, phase=args.phase or "review", at=1 if args.at is None else args.at,
                  allow=[args.allow] if args.allow else [])
    if args.threshold is None:
        if args.phase or args.at is not None or args.allow:
            raise ValueError("a change needs --threshold")
        if saved:
            policy = saved["policy"]
    end = len(history["eventSha256"]) if args.through is None else args.through
    snapshot = engine.replay(history, policy, end, saved)
    if args.audit:
        if encode(saved) != encode(engine.replay(history, saved["policy"], saved["through"])):
            raise ValueError("snapshot differs from full replay at its recorded position")
        if encode(snapshot) != encode(engine.replay(history, policy, end)):
            raise ValueError("restored decisions or state differ from full replay")
        print("Restart matched a full replay.", file=sys.stderr)
    report = engine.report(history, sha, snapshot)
    links = downstream.read(args.jobs, history) if args.jobs else None
    if links:
        report["jobs"] = downstream.assess(links, report)
    report_sha = digest(encode(report))
    if args.expect and args.expect != report_sha:
        raise ValueError("session report differs from the supplied pin")
    if args.save_case or args.html:
        case = session_case.freeze(report, snapshot)
    if args.save_case:
        files.put(args.save_case, encode(case) + b"\n")
        print("Case SHA-256", digest(encode(case)), file=sys.stderr)
    if args.html:
        from . import session_page
        page = session_page.render(report, report_sha, case, alternatives(history, sha, report, links))
        files.put(args.html, page.encode())
    if save:
        print("History SHA-256", files.save(save, history), file=sys.stderr)
    if args.snapshot:
        print("Snapshot SHA-256", files.save(args.snapshot, snapshot), file=sys.stderr)
    if args.json:
        print(encode(report).decode())
    else:
        describe(report, report_sha)
    jobs = report.get("jobs") or {}
    return int(bool(args.check and (report["summary"]["unexpected"] or jobs.get("unexpected") or jobs.get("lost"))))
