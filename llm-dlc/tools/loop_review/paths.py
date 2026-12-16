"""Follow a proposed or implemented runner edit through prepared inputs, launches and published questions."""
from pathlib import Path
import sys

from . import PORTABLE, bundle, digest, edits, encode, engine, files, impact, path_graph

REFERENCE = "bd4a2252311cee8cb3a892b67fffbc8d76bb1ede0c8b83a286aa49a23a4f6c77"
SCOPES = ("original", "cited", "inputs", "purposes")


def arguments(p):
    p.add_argument("history", type=Path, nargs=None if PORTABLE else "?", help="private time history")
    p.add_argument("--evidence", nargs=2, metavar=("FILE", "SHA256"), required=PORTABLE,
                   help="use this independently pinned projection of the dependencies")
    if not PORTABLE:
        p.add_argument("--rev", help="reimport jobs and dependencies from this exact local commit")
        p.add_argument("--save-evidence", type=Path, help="save private dependency inputs")
        p.add_argument("--save-history", type=Path, help="save private time history")
        p.add_argument("--source", action="store_true", help="check trusted runner source against the proposal")
        p.add_argument("--runner-time", type=Path, help="trusted runner_time.py replacement with --source")
        p.add_argument("--timeout-policy", type=Path, help="trusted timeout_policy.py replacement with --source")
        p.add_argument("--save-answers", type=Path, help="write an impact answer packet for offline replay")
    p.add_argument("--answers", type=Path, help="compare actual rules from saved impact answers without running source")
    p.add_argument("--intent", type=Path, help="time review to reproduce (default preservation)")
    p.add_argument("--branch", type=Path, help="also apply this recorded proof fork")
    p.add_argument("--protect", choices=SCOPES, default="original", help="which worker requests to retain in a proposal")
    p.add_argument("--save", type=Path, help="write this choice as a time receipt")
    p.add_argument("--check", action="store_true", help="fail on blocked questions, surprises or failed controls")
    p.add_argument("--expect", help="require this exact report digest")
    p.add_argument("--html", type=Path, help="inspect the evidence and keep the selected time proposal offline")
    p.add_argument("--json", action="store_true", help="show the entire review")


def _inputs(args):
    revision = getattr(args, "rev", None)
    if args.evidence:
        path, pin = args.evidence
        bundle._hex(pin)
        data, _ = files.read(path, pin)
        if digest(encode(data)) != pin:
            raise ValueError("noncanonical path inputs")
        if not revision:
            if not args.history:
                raise ValueError("supply the original time history with --evidence")
            history, sha = files.load(args.history, data["proof"]["historySha256"])
            return history, sha, data, pin
    if revision:
        from . import path_capture
        bundle._hex(revision, 40)
        history, imported = path_capture.at(revision)
        sha, imported_pin = digest(encode(history)), digest(encode(imported))
        if args.history:
            files.load(args.history, sha)
        if args.evidence and imported_pin != pin:
            raise ValueError("paths differ from the pinned Git history")
        return history, sha, imported, imported_pin

    import immutable
    root = Path.home() / ".cache/in-the-loop/loop-review"
    job_path, inputs = (root / (pin + ".loop") for pin in (impact.HISTORY, REFERENCE))
    if not inputs.exists() or not job_path.exists():
        from . import path_capture
        print(f"Importing dependencies at {impact.REVISION} from local Git…", file=sys.stderr)
        history, data = path_capture.at(impact.REVISION)
        for path, pin, doc in ((job_path, impact.HISTORY, history), (inputs, REFERENCE, data)):
            raw = encode(doc)
            if digest(raw) != pin:
                raise ValueError("dependency import differs from the reference cohort")
            if not path.exists():
                immutable.publish(path, pin.encode() + b"\n" + raw + b"\n")
    history, sha = files.load(args.history or job_path, impact.HISTORY)
    return history, sha, files.read(inputs, REFERENCE)[0], REFERENCE


def _choice(base, ordered, launches, original, time, receipt):
    changes = dict(launches)
    for row in time["rows"]:
        if row["open"]:
            steps = [{k: s[k] for k in ("index", "before", "after")} for s in row["steps"] if s["before"] != s["after"]]
            changes["job/" + row["id"]] = dict(after=row["after"]["timeout"], steps=steps)
    result = path_graph.consequences(base, ordered, changes)
    result["receipt"] = receipt
    summary = result["summary"]
    summary.update({k: time["summary"][k] for k in ("crossings", "crossingPasses", "violations", "unexpected")})
    summary["restored"] = original["summary"]["open"] - time["summary"]["open"]
    return result


def compare(history, sha, data, pin, branch, intent, selected, *, source=None):
    base, launches = path_graph.graph(history, sha, data, branch)
    original = source or (files.reproduce(intent, history, sha) if intent else files.review(history, sha, engine.DEFAULT))
    if original["summary"]["violations"]:
        raise ValueError("time rule violates recorded limits")
    nodes = base["nodes"]
    for row in original["rows"]:
        if not row.get("recordedRequest"):
            node = nodes["job/" + row["id"]]
            node["gap"] = node["gap"] or row["planGap"] or row["warningGap"] or "unknown worker request"
    ordered = path_graph.order(nodes)
    report = dict(base, schema="factory-path-review/v1", revision=history["revision"], historySha256=sha,
                  evidenceSha256=pin, selected=selected, kind="source" if source else "proposal", intent=intent)
    if source:
        if selected != "original":
            raise ValueError("check implemented rules with the original policy selection")
        report.update(code=source["impact"]["code"], impact=source["impact"], sourceReportSha256=digest(encode(source)))
        receipt = None
    else:
        receipt = intent or files.receipt(original)
    choices = report["choices"] = {"original": _choice(base, ordered, launches, original, original, receipt)}
    if source:
        return report

    # The immediate and complete alternatives share the same parent, even when it is already a fork.
    direct, required = path_graph.required(nodes, ordered, base["questions"])
    policy = original["policy"]
    changed = {r["id"] for r in original["rows"] if r["open"]}
    for label in SCOPES[1:]:
        scope = direct if label == "cited" else required
        keep = set(policy["keepJobs"]) | {k for k in changed if "job/" + k in scope}
        proposed = dict(policy, keepJobs=sorted(keep))
        if label == "purposes" and keep:
            proposed = edits.by_purpose(dict(original, policy=proposed))
        if proposed == policy:
            choices[label] = choices["original"]
        else:
            time = files.review(history, sha, proposed, original)
            choices[label] = _choice(base, ordered, launches, original, time, files.receipt(time))
    return report


def describe(report, pin):
    supply, gates = report["supply"], report["gates"]
    mode = "checking launch inputs" if report["branch"] else "holding launch choices fixed"
    print(f"{len(report['nodes']):,} decisions · {report['invocations']} comparable launches · {mode} · "
          f"{len(report['questions']):,}/{report['questionsTotal']:,} questions linked")
    print(f"Readiness · {supply['matched']}/{supply['declared']} inputs matched to {supply['resolvers']} resolvers · "
          f"{supply['early']} uses before resolver finish")
    print(f"Job prerequisites · {gates.get('admission', 0)} at admission · {gates.get('declaration', 0)} declared "
          f"with earlier pass · {gates.get('unknown', 0)} unknown")
    for label, choice in report["choices"].items():
        s = choice["summary"]
        j, p, q = s["jobs"], s["phases"], s["questions"]
        mark = " *" if label == report["selected"] else ""
        print(f"{label}{mark} · {j['changed']:,} job requests changed · {j['dependent']} more jobs and "
              f"{p['dependent']} launches depend on changes · {q['available']:,} questions available · "
              f"{q['blocked']:,} blocked ({q['indirect']:,} indirect, {q['blockedRefutations']} refuted) · "
              f"{q['unknown']} unknown")
    choice = report["choices"][report["selected"]]
    s = choice["summary"]
    j, p = s["jobs"], s["phases"]
    priced = sum(report["nodes"][k].get("reportedCents") is not None for k in choice["blocked"])
    print(f"{p['changed']} launch changes · US${p['blockedCents']/100:.2f} reported on {priced} affected launches · "
          f"{j['unknown']} jobs and {p['unknown']} launches unknown")
    print(f"{j['blockedSeconds']/3600:.2f} original worker hours affected ({j['unmeasured']} without measurements) · "
          f"{len(choice['shadowed'])} edits also blocked upstream")
    print(f"{s['unexpected']} unexpected worker decisions · {s['violations']} limit violations · "
          f"{s['crossings']} new crossings ({s['crossingPasses']} historical passes)")
    if report["kind"] == "source":
        actual = report["impact"]
        print(f"Source · {actual['drift']} mismatches · {len(actual['controls'])}/{actual['generated']} generated checks differed")
    blocked = [q for q, state in zip(report["questions"], choice["states"], strict=True) if state == "blocked"]
    if blocked:
        q = next((q for q in blocked if q["verdict"] == "refuted"), blocked[0])
        print(f"First blocked {q['verdict']} · {q['case']} · {q['id']}")
        needs = q["needs"]
        while root := next((key for key in needs if key in choice["blocked"]), None):
            print("  needs", root)
            needs = report["nodes"][root]["needs"]
    print("Holding unobserved inputs fixed. No new execution, cost or verdict inferred.")
    print("Evidence SHA-256", report["evidenceSha256"])
    print("Report SHA-256", pin)


def run(args, offline):
    live = getattr(args, "source", False)
    source_files = any(getattr(args, k, None) for k in ("runner_time", "timeout_policy", "save_answers"))
    if live and args.answers or not live and source_files:
        raise ValueError("use --source for trusted candidate files and --answers separately for offline replay")
    if (live or args.answers) and (args.protect != "original" or args.save):
        raise ValueError("save protected time proposals before checking source")
    history, sha, data, inputs_pin = _inputs(args)
    if not live:
        sys.addaudithook(offline)
    intent = bundle.read(args.intent) if args.intent else None
    branch = bundle.read(args.branch) if args.branch else None
    source = None
    if live or args.answers:
        source, packet = impact.evaluate(args, history, sha, intent)
    if live:
        sys.addaudithook(offline)
    report = compare(history, sha, data, inputs_pin, branch, intent, args.protect, source=source)
    pin = digest(encode(report))
    if args.expect is not None and args.expect != pin:
        raise ValueError("dependency review differs from the supplied pin")
    choice = report["choices"][args.protect]
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, data)
    if getattr(args, "save_history", None):
        files.save(args.save_history, history)
    if getattr(args, "save_answers", None):
        files.put(args.save_answers, encode(packet) + b"\n")
    if args.save:
        files.put(args.save, encode(choice["receipt"]) + b"\n")
    if args.html:
        from . import paths_page
        files.put(args.html, paths_page.render(report, pin).encode())
    if args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        describe(report, pin)
    s, i = choice["summary"], report.get("impact", {})
    return int(bool(args.check and (s["questions"]["blocked"] or s["unexpected"] or i.get("drift") or i.get("controls"))))
