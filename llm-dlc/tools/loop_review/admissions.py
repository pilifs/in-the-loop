"""Review the job prerequisite gate and package checked alternatives for an offline reader."""
import json
import sys

from . import admission, digest, encode, files, gates

BASE = dict(collectBefore=None, at=None, keep=[], allow=[])


def command(report):
    policy = report["policy"]
    parts = ["python3 -I -S reader.pyz admissions jobs.loop"]
    if report["timeReportSha256"]:
        parts.append("--time-review time.json")
    if scope := policy["collectBefore"]:
        parts.extend(["--collect-before", scope])
    if start := policy["at"]:
        parts.extend(["--at", start])
    for option, key in (("--allow", "allow"), ("--keep-job", "keep")):
        for value in policy[key]:
            parts.extend([option, value])
    return " ".join([*parts, "--expect", digest(encode(report))])


def alternatives(report, context, baselines):
    """Compare the whole rule, a narrower one and a fork at the first lost time proposal."""
    policy, summary = report["policy"], report["summary"]
    options = [("Original gate", BASE)]
    active = policy if policy != BASE else dict(BASE, collectBefore="all", allow=["all"])
    if policy != BASE:
        options.insert(0, ("Proposal", policy))
    for scope in ("all", "verify", "resolve", "test"):
        if any(context["evidence"][r["id"]]["purpose"] == scope for r in baselines) or scope == "all":
            options.append(("All jobs" if scope == "all" else scope.capitalize() + " only",
                            dict(BASE, collectBefore=scope, allow=active["allow"])))
    if summary["first"]:
        first = summary["first"]
        options.append(("Exempt first change", dict(policy, keep=sorted([*policy["keep"], first]))))
    lost = summary["firstLost"]
    if lost and not context.get("sourceGaps") and context["evidence"][lost].get("admittedAt"):
        options.append(("Start at blocked time change", dict(active, at=lost)))
        targets = [("Protect time changes", active)]
        if len(active["allow"]) == 1 and active["allow"] != ["all"]:
            scope = active["allow"][0]
            targets.append((scope.capitalize() + " only + protect", dict(active, collectBefore=scope)))
        for label, target in targets:
            protected = gates.protect(gates.compare(context, baselines, target))
            if not gates.compare(context, baselines, protected)["summary"]["lost"]:
                options.append((label, protected))
    seen = set()
    for label, candidate in options:
        if encode(candidate) in seen:
            continue
        seen.add(encode(candidate))
        item = report if candidate == policy else gates.compare(context, baselines, candidate)
        yield dict(label=label, command=command(item), policy=candidate, reportSha256=digest(encode(item)),
                   summary=item["summary"], rows=item["rows"])


def package(data, review, page, variants):
    """A deterministic private export, using fixed names and no paths from a recording."""
    from . import portable
    raw = encode(data)
    inputs = {"jobs.loop": digest(raw).encode() + b"\n" + raw + b"\n", "review.html": page,
              "reader.pyz": portable.reader()}
    if review is not None:
        inputs["time.json"] = encode(review) + b"\n"
    readme = ["Private factory review", "",
              "The history includes real job names, queue evidence and worker observations.",
              "Use a trusted reader and a report digest obtained separately. No signature is included.",
              "Open review.html offline or run these commands from the extracted folder with Python 3.11+.",
              "Each checks one comparison including the scheduler, input history and optional time review.",
              "Only explicit job prerequisites are compared. Readiness and capacity are held fixed.",
              "A matching report does not authenticate execution or predict a new schedule."]
    for variant in variants:
        readme.extend(["", variant["label"], variant["command"]])
    inputs["README.txt"] = ("\n".join(readme) + "\n").encode()
    return portable.archive(inputs)


def _cutovers(args, context, baselines, report):
    rows = gates.cutovers(context, baselines, report["policy"])
    summary = report["summary"]
    comparison = dict(schema="factory-admission-cutovers/v1", parentSha256=digest(encode(report)),
                      historySha256=context["historySha256"], revision=context["revision"], policy=report["policy"],
                      timeReportSha256=context["timeReportSha256"], timeUnexpected=context["timeUnexpected"],
                      total=context["total"], consumers=summary["total"], matched=summary["matched"],
                      violations=summary["violations"], rows=rows)
    if context.get("sourceGaps"):
        comparison.update(sourceGaps=context["sourceGaps"], incomplete=context["incomplete"])
    pin = digest(encode(comparison))
    if args.expect and args.expect != pin:
        raise ValueError("admission cutovers differ from the supplied pin")
    if args.json:
        sys.stdout.buffer.write(encode(dict(comparison, cutoversSha256=pin)) + b"\n")
    else:
        print(f"{len(rows)} distinct start times · {summary['matched']}/{summary['total']} recorded gates reproduced"
              f" · {summary['violations']} violations · {context['timeUnexpected']} unexpected time changes")
        print("Admission · preserved · intended · unexpected · dependent · unknown · lost time changes · --at")
        for row in rows:
            print(" · ".join(str(row[k]) for k in ("admittedAt", *admission.OUTCOMES, "lost", "at")))
        print("Only the start changes. Readiness and capacity are held fixed.")
        print("Cutovers SHA-256", pin)
    return int(bool(summary["violations"] or args.check and (
        context.get("sourceGaps") or context["timeUnexpected"] or any(r["unexpected"] or r["lost"] for r in rows))))


def run(args, offline):
    revision, promotion = getattr(args, "rev", None), getattr(args, "promotion", None)
    save, export = getattr(args, "save", None), getattr(args, "package", None)
    if bool(revision) == bool(args.history) or (save or promotion) and not revision:
        raise ValueError("supply a history or --rev with optional --save and --promotion")
    if args.cutovers and (args.at or args.protect_time or args.focus or args.html or export or save
                          or not args.collect_before):
        raise ValueError("use --cutovers with --collect-before and no fixed start, protection, focus or export")
    if revision:
        from . import admission_capture
        data = admission_capture.at(revision, promotion)
        sha = digest(encode(data))
    sys.addaudithook(offline)
    if not revision:
        data, sha = files.read(args.history)
        if sha != digest(encode(data)):
            raise ValueError("expected a canonical history")
    review = json.loads(args.time_review.read_bytes()) if args.time_review else None
    context, baselines = gates.context(data, sha, review)
    if context.get("sourceGaps"):
        print(f"Partial import · {context['sourceGaps']} source gaps · "
              "affected admissions cannot establish preservation", file=sys.stderr)
    policy = dict(collectBefore=args.collect_before, at=args.at, keep=sorted(set(args.keep_job or [])),
                  allow=sorted(set(args.allow or [])))
    report = gates.compare(context, baselines, policy)
    if args.cutovers:
        return _cutovers(args, context, baselines, report)
    if args.protect_time:
        if not review or not args.collect_before:
            raise ValueError("--protect-time needs --time-review and --collect-before")
        report = gates.compare(context, baselines, gates.protect(report))
        if report["summary"]["lost"]:
            raise ValueError("gate exceptions cannot restore every time change with the available evidence")
    summary = report["summary"]
    report_sha = digest(encode(report))
    if args.expect and args.expect != report_sha:
        raise ValueError("admission review differs from the supplied pin")
    if args.focus and args.focus not in context["evidence"]:
        raise ValueError("select a job with explicit job prerequisites or one of its providers")
    if export or args.html:
        from . import admission_page
        variants = list(alternatives(report, context, baselines))
        page = admission_page.render(context, variants, args.focus).encode()
        if args.html:
            files.put(args.html, page)
        if export:
            raw = package(data, review, page, variants)
            files.put(export, raw)
            print("Private package SHA-256", digest(raw), file=sys.stderr)
    if save:
        files.save(save, data)
    if args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        print(f"{context['total']:,} jobs · {summary['total']} with job prerequisites · "
              f"{summary['matched']} recorded gates reproduced · {summary['violations']} violations")
        print(" · ".join(f"{summary[k]} {k}" for k in admission.OUTCOMES))
        print(f"Historical passes among changed and dependent jobs · {summary['passes']}")
        if review:
            print(f"Time changes without a supported gate · {summary['lost']} · "
                  f"unexpected changes across the time review · {context['timeUnexpected']}")
        for key in report["policy"]["keep"]:
            print("Keep the original gate ·", key)
        for reason, count in sorted(summary["gaps"].items()):
            print(f"{count} · {reason}")
        for label, field in (("First change", "first"), ("First unsupported time change", "firstLost")):
            if key := summary[field]:
                print(f"{label} · {context['evidence'][key]['admittedAt']} · {key}")
        print("Readiness and capacity held fixed. No prediction of later execution.")
        print("Report SHA-256", report_sha)
    return int(bool(summary["violations"] or args.check and (
        context.get("sourceGaps") or summary["unexpected"] or summary["lost"] or context["timeUnexpected"])))
