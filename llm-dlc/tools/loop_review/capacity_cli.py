"""Fork a runner's worker, CPU and memory limits at the same recorded admission."""
import json
from pathlib import Path
import sys

from . import PORTABLE, capacity, capacity_fork, digest, encode, engine, files, reservations


def arguments(cmd):
    cmd.add_argument("history", type=Path, nargs=None if PORTABLE else "?", help="a private admissions or capacity history")
    if not PORTABLE:
        cmd.add_argument("--rev", help="import this exact commit with its runner versions")
        cmd.add_argument("--save", type=Path, help="save the private import with version checks")
        cmd.add_argument("--package", type=Path, help="save the private history, reader and comparison as a ZIP")
    cmd.add_argument("--sweep", type=Path, help="compare a JSON array of local ceilings on one history")
    cmd.add_argument("--workers", type=int, help="cap the number of local workers")
    cmd.add_argument("--cpus", type=float, help="cap the runner CPU budget")
    cmd.add_argument("--memory-gib", type=float, help="cap the runner memory budget in GiB")
    cmd.add_argument("--require-source", action="store_true", help="count only claims with a reconstructed runner and known rule")
    cmd.add_argument("--allow", action="append", choices=("all", *engine.PURPOSES), help="intended changed purposes")
    fork = cmd.add_mutually_exclusive_group()
    fork.add_argument("--protect-others", action="store_true", help="raise ceilings for visible demand outside --allow")
    fork.add_argument("--fork", type=Path, help="reproduce a returned proposal against the original arguments")
    cmd.add_argument("--save-fork", type=Path, help="write the proposal produced by --protect-others")
    cmd.add_argument("--job", help="inspect one job, its peers and any group bound")
    cmd.add_argument("--json", action="store_true", help="print all comparisons and group bounds")
    cmd.add_argument("--html", type=Path, help="open a comparison of alternatives offline")
    cmd.add_argument("--expect", metavar="SHA256", help="require this report digest")
    cmd.add_argument("--require-preserved", action="store_true", help="require preservation of every job outside --allow")
    cmd.add_argument("--check", action="store_true", help="fail on established changes outside the intended scope")


def _command(view, pin):
    cmd = ["python3 -I -S reader.pyz capacity jobs.loop"]
    if view["summary"]["requireSource"]:
        cmd.append("--require-source")
    policy = view["policy"]
    for k, option in (("workers", "--workers"), ("cpus", "--cpus"), ("memoryGiB", "--memory-gib")):
        if policy[k] is not None:
            cmd.extend([option, str(policy[k])])
    for purpose in policy["allow"]:
        cmd.extend(["--allow", purpose])
    return " ".join([*cmd, "--expect", pin])


def _alternatives(comparison, report):
    policy = report["policy"]
    original = dict(workers=None, cpus=None, memoryGiB=None, allow=policy["allow"])
    yield "Proposal" if original != policy else "Original", policy
    if policy != original:
        yield "Original", original
    for k, label in (("workers", "Workers"), ("cpus", "CPU"), ("memoryGiB", "Memory")):
        if policy[k] is not None:
            yield label + " only", dict(original, **{k: policy[k]})
            yield "Restore " + (label if label == "CPU" else label.lower()), dict(policy, **{k: None})
    # These are lower bounds on what the recorded starts needed. Hidden
    # work can still conflict. The three peaks can occur at different jobs.
    demands = [r["required"] for r in comparison.rows if r["basis"] and not r["violations"]]
    demands.extend(g["required"] for g in comparison.ties)
    if demands:
        yield "Observed peaks", dict(original, workers=max(r["workers"] for r in demands),
                                     cpus=float(max(r["cpus"] for r in demands)),
                                     memoryGiB=max(r["memoryBytes"] for r in demands) / capacity.GiB)


def _views(comparison, report, fork=None):
    views, seen = [], set()
    for label, policy in _alternatives(comparison, report):
        if encode(policy) in seen:
            continue
        seen.add(encode(policy))
        alt = report if policy == report["policy"] else comparison.view(**_ceilings(policy))
        pin = digest(encode(alt))
        views.append(dict(alt, label=label, reportSha256=pin, command=_command(alt, pin)))
        if fork and alt is report:
            child = fork["report"]
            seen.add(encode(child["policy"]))
            child_pin = fork["receipt"]["reportSha256"]
            command = _command(report, child_pin) + " --protect-others"
            views.append(dict(child, label="Cover others", command=command, reportSha256=child_pin,
                              reasons=fork["reasons"], proposal=(encode(fork["receipt"]) + b"\n").decode()))
    for view in views:
        view["coverage"] = comparison.coverage(view)
    return views


def _page(data, comparison, report, export, html, fork, selected):
    from . import capacity_page
    views = _views(comparison, report, fork)
    # Share observations across plans. The browser selects the reader's
    # computed verdicts and has no second implementation of the gates.
    facts = {r["id"]: r for r in data["history"]["jobs"]}
    evidence = {}
    for row in report["rows"]:
        k = row["id"]
        fact, worker = facts[k], data["inputs"].get(k, {}).get("worker") or {}
        evidence[k] = dict(source=row["source"],
                           **{field: fact.get(field) for field in ("id", "admittedAt", "startedAt", "finishedAt",
                                                                   "runnerCommit", "runnerDigest", "status", "purpose")},
                           **{field: worker.get(field) for field in ("jobCpus", "jobMemoryBytes", "assignment", "capacity")})
    # Jobs, gaps and gate verdicts repeat across plans. Store one complete
    # row per job, then one index into a table of distinct changes per plan.
    variants, codes = [], {}
    for v in views[1:]:
        indices = []
        for r in v.pop("rows"):
            change = {k: r[k] for k in ("proposed", "outcome", "reason", "exceeded")}
            index = codes.setdefault(encode(change), len(variants))
            if index == len(variants):
                variants.append(change)
            indices.append(index)
        v["indices"] = indices
    page = capacity_page.render(views, evidence, variants, selected).encode()
    if html:
        files.put(html, page)
    if export:
        from . import portable
        text = ["Private capacity review", "", "This folder includes real job names and worker observations.",
                "Open review.html offline or use a trusted reader and a report pin supplied separately.",
                "The commands reproduce the import's calculations. No execution or authorship is authenticated.",
                "Other reservations are held fixed. The observed peaks can underestimate what a job needs.", ""]
        for v in views:
            text.extend([v["label"], v["command"], ""])
        raw = portable.archive({"reader.pyz": portable.reader(), "review.html": page,
                                "jobs.loop": report["historySha256"].encode() + b"\n" + encode(data) + b"\n",
                                "README.txt": "\n".join(text).encode()})
        files.put(export, raw)
        print("Private package SHA-256", digest(raw), file=sys.stderr)


def _describe(s, pin):
    print(f"{s['total']:,} jobs · {s['exact']:,} reservation snapshots · {s['bounded']:,} clock bounds · "
          f"{s['requests']:,} request bounds · {s['violations']} violations")
    print("Runner sources ·", " · ".join(f"{n:,} {k}" for k, n in sorted(s["sources"].items())))
    print("Only matching versions counted." if s["requireSource"] else
          "Unverified versions assume the reported limits and charging rule.")
    print(" · ".join(f"{s[k]:,} {k}" for k in ("preserved", "intended", "unexpected", "unknown")))
    hits = s["byGate"]
    print(f"{s['changed']:,} identified · workers {hits['workers']} · CPU {hits['cpus']} · memory {hits['memoryBytes']} · "
          f"multiple {s['multiple']}")
    print(f"At least {s['minimum']:,} conflicts including simultaneous starts · at least {s['minimumPasses']:,} "
          f"historical passes · at least {s['unexpected']+s['extraUnexpected']:,} outside scope")
    for reason, count in sorted(s["gaps"].items()):
        print(f"{count:,} · {reason}")
    if s["first"]:
        print("First identified conflict ·", s["first"])
    print("Other reservations held fixed. Queue order and subsequent outcomes remain open.")
    print("Report SHA-256", pin)


def _ceilings(policy):
    return {k: policy[k] for k in ("workers", "cpus", "memoryGiB")}


def _sweep(args, comparison):
    single = ("workers", "cpus", "memory_gib", "job", "package", "html", "save_fork", "fork", "save")
    if any(getattr(args, k, None) is not None for k in single) or (
            args.require_preserved and not args.protect_others):
        raise ValueError("use --sweep with a history, --allow, --require-source, --protect-others, --check or --expect")

    def plan(items):
        terms = dict(items)
        if len(terms) != len(items) or set(terms) - {"workers", "cpus", "memoryGiB"}:
            raise ValueError("expected unique workers, cpus or memoryGiB ceilings")
        return terms

    edits = json.loads(args.sweep.read_bytes(), object_pairs_hook=plan)
    if not isinstance(edits, list) or not edits or any(not isinstance(p, dict) for p in edits):
        raise ValueError("supply a nonempty JSON array of resource proposals")
    result = dict(revision=comparison.base["revision"], historySha256=comparison.sha,
                  allow=comparison.allow, requireSource=args.require_source)
    if args.protect_others:
        result.update(schema="factory-capacity-protection/v1", **comparison.protect(edits))
        summaries = [row["covered"]["summary"] for row in result["trials"]]
    else:
        summaries = comparison.sweep(edits)
        trials = [dict(ceilings=edit, summary=row) for edit, row in zip(edits, summaries, strict=True)]
        result.update(schema="factory-capacity-sweep/v1", trials=trials)
    pin = digest(encode(result))
    if args.expect is not None and args.expect != pin:
        raise ValueError("capacity sweep differs from supplied pin")
    sys.stdout.buffer.write(encode(dict(result, sweepSha256=pin)) + b"\n")
    if args.require_preserved and any(row["covered"]["unknownOutside"] for row in result["trials"]):
        return 1
    return int(any(_failure(s, args.check) for s in summaries))


def _failure(summary, check):
    return bool(summary["violations"] or check and (
        summary.get("sourceGaps") or summary["unexpected"] or summary["extraUnexpected"]))


def run(args, offline):
    revision, save, export = (getattr(args, k, None) for k in ("rev", "save", "package"))
    if bool(revision) == bool(args.history) or save and not revision:
        raise ValueError("supply a history or --rev with optional --save")
    if revision:
        from . import admission_capture
        data = admission_capture.at(revision, include_capacity=True)
        sha = digest(encode(data))
    sys.addaudithook(offline)
    if not revision:
        data, sha = files.read(args.history)
        if digest(encode(data)) != sha:
            raise ValueError("expected a canonical capacity history")
    comparison = reservations.Review(data, sha, args.allow or [], require_source=args.require_source)
    if comparison.source_gaps:
        print(f"Partial import · {comparison.source_gaps:,} source gaps · comparing only retained jobs", file=sys.stderr)
        if args.protect_others or args.fork:
            raise ValueError("need a complete import for a capacity counterproposal")
    if args.sweep:
        return _sweep(args, comparison)
    if args.save_fork and not args.protect_others:
        raise ValueError("--save-fork needs --protect-others")
    parent = report = comparison.view(workers=args.workers, cpus=args.cpus, memoryGiB=args.memory_gib)
    fork = None
    selected = 0
    if args.protect_others or args.fork or args.html or export:
        fork = comparison.offer(parent)
    if args.fork:
        capacity_fork.check(fork, args.fork.read_bytes())
    if args.protect_others or args.fork:
        if not fork:
            raise ValueError("no counterproposal, check the baseline and select a scope with visible outside pressure")
        report, selected = fork["report"], 1
    pin = digest(encode(report))
    if args.expect is not None and pin != args.expect:
        raise ValueError("capacity review differs from supplied pin")
    s = report["summary"]
    coverage = comparison.coverage(report)
    if args.job:
        row = next((r for r in report["rows"] if r["id"] == args.job), None)
        if not row:
            raise ValueError("job outside this history")
        tie = next((t for t in report["ties"] if args.job in t["members"]), None)
        keys = {args.job, *row["peers"], *((tie or {}).get("members", []))}
        evidence = {f["id"]: dict(f, worker=data["inputs"].get(f["id"], {}).get("worker"))
                    for f in data["history"]["jobs"] if f["id"] in keys}
        print(json.dumps(dict(row=row, tie=tie, evidence=evidence, reportSha256=pin,
                              **({"sourceGaps": comparison.source_gaps} if comparison.source_gaps else {})), indent=2, sort_keys=True))
    elif args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        if selected:
            before = parent["summary"]
            print(f"Fork · prior minimum {before['minimum']} · at least "
                  f"{before['unexpected']+before['extraUnexpected']} outside scope")
            for item in fork["reasons"]:
                name = item["resource"]
                value = item["required"][name]
                peers = item["together"]
                unit = "CPUs" if name == "cpus" else name
                label = f"{value/capacity.GiB:g} GiB" if name == "memoryBytes" else f"{value:g} {unit}"
                print(f"Cover {label} · {item['id']}" + (f" with {len(peers)-1} simultaneous starts" if peers else ""))
            print("Other jobs can still be affected where reservations are missing.")
        if coverage["total"]:
            print(f"Outside scope · {coverage['preserved']:,} of {coverage['total']:,} preserved · "
                  f"{coverage['unknown']:,} individually unknown")
        _describe(s, pin)
    if args.save_fork:
        files.put(args.save_fork, encode(fork["receipt"]) + b"\n")
    if save:
        files.save(save, data)
    if args.html or export:
        _page(data, comparison, parent, export, args.html, fork, selected)
    if args.require_preserved and not coverage["ok"]:
        print("Preservation unconfirmed ·", coverage["preserved"], "of", coverage["total"],
              "outside scope established ·", s["violations"], "baseline violations", file=sys.stderr)
        if coverage["firstUnknown"]:
            print("First unconfirmed job ·", coverage["firstUnknown"], file=sys.stderr)
        return 1
    return int(_failure(s, args.check))
