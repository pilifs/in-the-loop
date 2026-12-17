"""Follow a proposed or implemented runner edit through prepared inputs, launches and published questions."""
from pathlib import Path
import sys

from . import PORTABLE, budget_forks, bundle, digest, edits, encode, engine, files, impact, path_graph, question_scope, scope_minimum, stall_fit, stall_transfer

REFERENCE = "bd4a2252311cee8cb3a892b67fffbc8d76bb1ede0c8b83a286aa49a23a4f6c77"
ROUND_REFERENCE = "e9089f1bfaf74a9f7b733e16851c936c8babcbe8ebb173f4688da9dcf17cd0af"
FINITE_REFERENCE = "9eebe291e468adf472bd862549c0d3add92d1d694e929229618bf5b83daf53ba"
FINITE_ROUNDS = "7d1a1d13235749f99a0962c1cc4909562ca4a2ed7402f25b29c56fd6b5ca8946"
FINITE_BASE = {FINITE_REFERENCE: REFERENCE, FINITE_ROUNDS: ROUND_REFERENCE}
SCOPES = ("original", "cited", "inputs", "purposes")


def arguments(p):
    p.add_argument("history", type=Path, nargs="?", help="private time history (required with --evidence offline)")
    inputs = p.add_mutually_exclusive_group(required=PORTABLE)
    inputs.add_argument("--evidence", nargs=2, metavar=("FILE", "SHA256"),
                        help="use pinned dependencies, including all measurements and round links in a v2 import")
    inputs.add_argument("--page", nargs=2, metavar=("FILE", "SHA256"),
                        help="verify a private page before opening it, optionally replay a returned --scope")
    p.add_argument("--share", type=Path, help="write a scoped HTML review with the complete private replay inputs")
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
    p.add_argument("--finite", action="store_true", help="include finite publisher measurements and their setup inputs")
    p.add_argument("--rounds", action="store_true", help="follow reconstructed requests and shared continuations in the December cohort")
    p.add_argument("--branch", type=Path, help="also apply this recorded proof fork")
    p.add_argument("--protect", choices=SCOPES + question_scope.OPTIONS[1:], default="original",
                   help="which requests to retain. With --reopen use scoped for jobs or rule for matching estimates")
    search = p.add_mutually_exclusive_group()
    search.add_argument("--sweep", type=Path, help="compare a JSON array of time policy edits on all linked questions")
    search.add_argument("--tradeoffs", choices=question_scope.OPTIONS[1:],
                        help="price distinct reopened questions against retained changes by job (scoped) or estimate (rule)")
    p.add_argument("--select", type=int, help="open one choice by its one-based position in --sweep or --tradeoffs")
    p.add_argument("--expect-sweep", help="require this digest of all policy and question comparisons")
    search.add_argument("--reopen", action="append", metavar="OWNER/REPO#PR[@ASSESSMENT][:ID]",
                        help="exact set of linked questions to block, repeatable. Use @- for the base case or none for no questions")
    search.add_argument("--scope", type=Path, help="replay a saved question selection, budget proposal and optional phase fork")
    if not PORTABLE:
        search.add_argument("--checkout", action="store_true",
                            help="with --source, reproduce the checkout's original or question regression from the full history")
    p.add_argument("--save-scope", type=Path, help="save the exact target, proposal and preview together")
    p.add_argument("--minimize", choices=scope_minimum.OBJECTIVES,
                   help="change the fewest requests by estimate for this target, protecting exposed passes. "
                        "Use stalls to also require every failed job with a full stall window")
    search.add_argument("--fit", choices=stall_fit.STRATEGIES,
                        help="narrow an earlier budget change to keep question inputs and avoid passing crossings")
    search.add_argument("--plan", type=Path, help="reproduce a fitted rule, optionally comparing its implementation")
    earlier = p.add_mutually_exclusive_group()
    earlier.add_argument("--from-cohort", nargs=2, metavar=("HISTORY", "INPUTS"),
                         help="verify --plan on these earlier files and transfer its rule onto the current history")
    if not PORTABLE:
        earlier.add_argument("--from-plan-rev", action="store_true",
                             help="transfer from the plan's pinned revision using local Git and the digest cache")
    p.add_argument("--narrow", choices=("focused", "wide"),
                   help="select a narrower alternative on the new history, staying inside the earlier ranges")
    p.add_argument("--save-plan", type=Path, help="save the selected rule and the evidence behind it")
    p.add_argument("--draft-rule", type=Path, help="write a runner_time.py draft for a fitted rule meeting its goals")
    p.add_argument("--save", type=Path, help="write this choice as a time receipt")
    p.add_argument("--check", action="store_true", help="require the exact blocked set (default empty), no surprises and passing controls")
    p.add_argument("--expect", help="require this exact report digest")
    p.add_argument("--html", type=Path, help="inspect the evidence and keep the selected time proposal offline")
    p.add_argument("--json", action="store_true", help="show the entire review")


def _inventory(data, *, finite, rounds):
    """Use all publisher and launch evidence in a pinned v2 file. Enforce explicit requests."""
    if (not isinstance(data, dict) or data.get("schema") not in (path_graph.ORIGINAL, path_graph.EXPANDED)
            or not isinstance(data.get("proof"), dict)):
        raise ValueError("unsupported path inventory")
    expanded = data["schema"] == path_graph.EXPANDED
    shared = "session" in data["proof"]
    if finite and not expanded:
        raise ValueError("--finite requires the expanded path projection")
    # The original round import requires explicit opt-in on both sides.
    if (rounds and not shared) or (shared and not rounds and not expanded):
        raise ValueError("--rounds requires the matching round projection and vice versa")
    return expanded, shared


def _inputs(args):
    revision = getattr(args, "rev", None)
    finite, rounds = args.finite, args.rounds
    if args.evidence:
        path, pin = args.evidence
        bundle.unhex(pin)
        data, _ = files.read(path, pin)
        if digest(encode(data)) != pin:
            raise ValueError("noncanonical path inputs")
        finite, rounds = _inventory(data, finite=finite, rounds=rounds)
        if not revision:
            if not args.history:
                raise ValueError("supply the original time history with --evidence")
            history, sha = files.load(args.history, data["proof"]["historySha256"])
            return history, sha, data, pin
    if revision:
        from . import path_capture
        bundle.unhex(revision, 40)
        history, imported = path_capture.at(revision, rounds=rounds)
        if finite:
            from . import finite_capture
            imported = finite_capture.expand(history, imported)
        sha, imported_pin = digest(encode(history)), digest(encode(imported))
        if args.history:
            files.load(args.history, sha)
        if args.evidence and imported_pin != pin:
            raise ValueError("paths differ from the pinned Git history")
        return history, sha, imported, imported_pin

    reference = ROUND_REFERENCE if args.rounds else REFERENCE
    if args.finite:
        reference = FINITE_ROUNDS if args.rounds else FINITE_REFERENCE
    job_path, inputs = reference_inputs(reference)
    history, sha = files.load(args.history or job_path, impact.HISTORY)
    return history, sha, files.read(inputs, reference)[0], reference


def reference_inputs(pin, *, recorded=False):
    """Only known dependency inventories may select a local Git reconstruction."""
    if pin not in (REFERENCE, ROUND_REFERENCE, *FINITE_BASE):
        raise ValueError("supply --basis for a review outside the reference cohort")
    if recorded:
        count = 19 if FINITE_BASE.get(pin, pin) == ROUND_REFERENCE else 10
        print(f"December inputs · local Git or pinned cache · recorded source matches for {count} commits "
              "outside this history", file=sys.stderr)
    return _cached(impact.REVISION, impact.HISTORY, pin, recorded=recorded)


def _cached(revision, history_pin, inputs_pin, *, recorded=False):
    import immutable
    bundle.unhex(revision, 40)
    bundle.unhex(history_pin)
    bundle.unhex(inputs_pin)
    root = Path.home() / ".cache/in-the-loop/loop-review"
    if recorded:
        root = root / "december"
    job_path, inputs = (root / (pin + ".loop") for pin in (history_pin, inputs_pin))
    if inputs_pin in FINITE_BASE and not (inputs.exists() and job_path.exists()):
        from . import finite_capture
        base = FINITE_BASE[inputs_pin]
        job_path, earlier = _cached(revision, history_pin, base, recorded=recorded)
        history, _ = files.load(job_path, history_pin)
        raw = files.frame(finite_capture.expand(history, files.read(earlier, base)[0]))
        if raw[:64].decode() != inputs_pin:
            raise ValueError("publisher links differ from the reference import")
        if not inputs.exists():
            immutable.publish(inputs, raw)
    elif not inputs.exists() or not job_path.exists():
        from . import path_capture
        print(f"Importing dependencies at {revision} from local Git…", file=sys.stderr)
        history, data = path_capture.at(revision, rounds=inputs_pin == ROUND_REFERENCE, recorded=recorded)
        for path, pin, doc in ((job_path, history_pin, history), (inputs, inputs_pin, data)):
            raw = encode(doc)
            if digest(raw) != pin:
                raise ValueError("dependency import differs from the reference cohort")
            if not path.exists():
                immutable.publish(path, pin.encode() + b"\n" + raw + b"\n")
    return job_path, inputs


def _choice(ordered, launches, original, time, receipt):
    changes = dict(launches)
    for row in time["rows"]:
        if row["open"]:
            steps = [{k: s[k] for k in ("index", "before", "after")} for s in row["steps"] if s["before"] != s["after"]]
            changes["job/" + row["id"]] = dict(after=row["after"]["timeout"], steps=steps)
    result = ordered.compare(changes)
    result["receipt"] = receipt
    summary = result["summary"]
    summary.update({k: time["summary"][k] for k in ("crossings", "crossingPasses", "violations", "unexpected")})
    summary["restored"] = original["summary"]["open"] - time["summary"]["open"]
    return result


def _source(report, source, *, rows=None):
    report.update(kind="source", code=source["impact"]["code"], impact=source["impact"],
                  sourceReportSha256=digest(encode(source) if rows is None else files.object_bytes(source, rows=rows)))


def _fit(report, ordered, history, original, plan, *, carried=None, alternatives=True):
    selected, intent = report["selected"], report["intent"]
    fit = stall_fit.constraints(original, report, ordered, allow_empty=carried is not None)
    bands = stall_fit.intervals(original["rows"], fit)
    report.update(schema="factory-fitted-paths/v1", fit=dict(fit, fromPlan=plan is not None))
    choices = report["choices"]
    if carried is not None:
        first = choices["carried"] = choices.pop("original")
        first.update(bands=carried["bands"], plan=carried, goals=stall_fit.goals(fit, first, original))
        if not alternatives or not fit["changed"]:
            if selected != "carried":
                raise ValueError("no changed requests to narrow on this cohort")
            return report
        # Whole-purpose generalization could widen the inherited range between observed estimates.
        del bands["purposes"]
    elif plan is None:
        first = choices["original"]
        first.update(bands=None, plan=None, goals=stall_fit.goals(fit, first, original))
    else:
        if selected not in bands:
            raise ValueError("unknown fitted rule")
        choices.clear()
    for label in (bands if plan is None else [selected]):
        rule = stall_fit.Rule(dict(original["policy"], keepJobs=[]), bands[label])
        if carried is not None:
            stall_transfer.contained(carried["bands"], rule.bands)
        time = rule.project(history, report["historySha256"], original)
        choice = _choice(ordered, {}, original, time, files.receipt(time))
        choice.update(bands=rule.bands, goals=stall_fit.goals(fit, choice, time))
        choice["plan"] = stall_fit.plan(intent, report["evidenceSha256"], label, choice, rule)
        if plan is not None and encode(plan) != encode(choice["plan"]):
            raise ValueError("fitted plan differs from replay on the supplied inputs")
        choices[label] = choice
    return report


def compare(history, sha, data, pin, branch, intent, selected, *, source=None, fit=False, plan=None):
    base, launches = path_graph.graph(history, sha, data, branch)
    original = source or (files.reproduce(intent, history, sha) if intent else files.review(history, sha, engine.DEFAULT))
    report, ordered = _initial(history, sha, pin, base, launches, original, intent, selected, source)
    if fit:
        return _fit(report, ordered, history, original, plan)
    if source:
        return report

    choices = report["choices"]
    nodes = report["nodes"]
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
            choices[label] = _choice(ordered, launches, original, time, files.receipt(time))
    return report


def _initial(history, sha, pin, base, launches, original, intent, selected, source=None):
    if original["summary"]["violations"]:
        raise ValueError("time rule violates recorded limits")
    nodes = base["nodes"]
    for row in original["rows"]:
        if not row.get("recordedRequest"):
            node = nodes["job/" + row["id"]]
            node["gap"] = node["gap"] or row["planGap"] or row["warningGap"] or "unknown worker request"
    ordered = path_graph.Study(base)
    report = dict(base, schema="factory-path-review/v1", revision=history["revision"], historySha256=sha,
                  evidenceSha256=pin, selected=selected, kind="source" if source else "proposal", intent=intent)
    if source:
        if selected != "original":
            raise ValueError("check implemented rules with the original policy selection")
        _source(report, source)
        receipt = None
    else:
        receipt = intent or files.receipt(original)
    report["choices"] = {"original": _choice(ordered, launches, original, original, receipt)}
    return report, ordered


def _implemented(args, history, sha, plan, rule, report, label):
    source, packet = impact.evaluate(args, history, sha, plan, fitted=rule)
    if source["summary"]["violations"]:
        raise ValueError("time rule violates recorded limits")
    _source(report, source)
    actual = _choice(path_graph.Study(report), {}, report["intent"], source, None)
    actual.update(plan=plan, bands=rule.bands, goals=stall_fit.goals(report["fit"], actual, source))
    report["choices"] = {label: actual}
    return packet


class Scope:
    """Share the checked graph and original proposal, never a candidate's answers."""

    def __init__(self, history, sha, data, pin, intent, branch):
        self.history, self.sha = history, sha
        base, self.launches = path_graph.graph(history, sha, data, branch)
        self.replay = budget_forks.Forks(history, sha, intent)
        self.original = self.replay.parent
        self.start, self.ordered = _initial(history, sha, pin, base, self.launches, self.original, intent, "original")

    def select(self, saved=None, *, selectors=None, target=None, selected=None, implementing=False, minimize=None):
        start = self.start
        if saved is not None:
            if encode((saved["intent"], saved["branch"])) != encode((start["intent"], start["branch"])):
                raise ValueError("returned scope changes the original time proposal or phase fork")
            target, selected = saved["target"], saved["selected"]
        elif target is None:
            target = question_scope.select(start["questions"], selectors)
        if minimize is not None:
            if saved is not None:
                # The selection being replaced must reproduce on this graph first.
                self._compare(target, selected, saved=saved, implementing=selected == "rule")
            return self.minimum(target, minimize)
        return self._compare(target, selected, saved=saved, implementing=implementing)

    def minimum(self, target, objective):
        return self._compare(target, "rule", objective=objective)

    def _compare(self, target, selected, *, saved=None, implementing=False, objective=None, audit=False):
        start = self.start
        if saved is not None:
            objective = saved.get("objective")
        if implementing and selected != "rule":
            raise ValueError("check runner answers against a scope saved with --protect rule")
        report = dict(start, selected=selected, choices={"original": dict(start["choices"]["original"])})
        replay = self.replay.full if audit else self.replay
        ordered = path_graph.Study(start, reference=True) if audit else self.ordered
        rule, options = question_scope.alternatives(report, ordered, self.original, target, replay,
                                                   only_rule=implementing, objective=objective)
        minimum = report["scope"].get("minimum")
        if minimum:
            first = report["choices"]["original"]
            first["protection"] = scope_minimum.protection(minimum, first, self.original)
        for key, (time, receipt) in options.items():
            choice = _choice(ordered, self.launches, self.original, time, receipt)
            if minimum:
                choice["protection"] = scope_minimum.protection(minimum, choice, time)
            report["choices"][key] = choice
        question_scope.bind(report, saved)
        return report, rule

    def implemented(self, proposal, source, *, rows=None):
        report = dict(proposal)
        _source(report, source, rows=rows)
        actual = _choice(self.ordered, self.launches, self.original, source, None)
        question_scope.classify(actual, report["scope"]["target"])
        if minimum := report["scope"].get("minimum"):
            actual["protection"] = scope_minimum.protection(minimum, actual, source)
        report["choices"] = {"rule": actual}
        return report

    def evaluate(self, args, saved=None, answers=None, *, minimize=None):
        implementing = bool(answers is not None or args.answers or getattr(args, "source", False))
        report, rule = self.select(saved, selectors=args.reopen, selected=args.protect, implementing=implementing,
                                   minimize=minimize)
        packet = None
        if implementing:
            source, packet = impact.evaluate(args, self.history, self.sha, saved, fitted=rule, recorded=answers)
            if source["summary"]["violations"]:
                raise ValueError("time rule violates recorded limits")
            report = self.implemented(report, source)
        return report, packet, rule


def _transfer(args, plan, history, sha, data, pin):
    # The original plan binds both earlier file digests. Reproduce its entire derivation first.
    old_time, old_inputs = args.from_cohort
    previous, saved = files.load(old_time, plan["intent"]["historySha256"])
    earlier, evidence = files.read(old_inputs, plan["evidenceSha256"])
    if digest(encode(earlier)) != evidence:
        raise ValueError("noncanonical earlier path inputs")
    prior = compare(previous, saved, earlier, evidence, None, plan["intent"], plan["strategy"], fit=True, plan=plan)
    # Rebuild every answer. Only the executable rule crosses histories. The
    # projection supplies today's named exceptions to the ordinary fitter.
    rule = stall_fit.Rule(dict(plan["intent"]["policy"], keepJobs=[]), plan["bands"])
    broad = files.review(history, sha, rule.policy)
    if broad["summary"]["violations"]:
        raise ValueError("time rule violates recorded limits")
    frozen = rule.project(history, sha, broad)
    base, launches = path_graph.graph(history, sha, data, None)
    report, ordered = _initial(history, sha, pin, base, launches, frozen, files.receipt(frozen),
                               args.narrow or "carried")
    check_source = args.answers or getattr(args, "source", False)
    _fit(report, ordered, history, frozen, None, carried=plan, alternatives=not check_source)
    packet = None
    if check_source:
        packet = _implemented(args, history, sha, plan, rule, report, "carried")
    report.update(schema="factory-stall-transfer/v1",
                  transfer=stall_transfer.compare(plan, previous, prior, history, report))
    return report, packet


def _coverage(report):
    if "finite" in report:
        print(f"Includes {report['finite']['additional']} additional finite publisher paths.")
    else:
        print("JVM paths only. Use --finite to include other supported publisher measurements.")


def describe(report, pin):
    _coverage(report)
    supply, gates = report["supply"], report["gates"]
    mode = "checking launch inputs" if report["branch"] else "holding launch choices fixed"
    print(f"{len(report['nodes']):,} decisions · {report['invocations']} comparable launches · {mode} · "
          f"{len(report['questions']):,}/{report['questionsTotal']:,} questions linked")
    if n := report.get("reconstructed"):
        print(f"{report['invocations']-n} recorded choices + {n} reconstructed requests · "
              "shared job requests checked against the next committed session input")
    print(f"Readiness · {supply['matched']}/{supply['declared']} inputs matched to {supply['resolvers']} resolvers · "
          f"{supply['early']} uses before resolver finish")
    print(f"Job prerequisites · {gates.get('admission', 0)} at admission · {gates.get('declaration', 0)} declared "
          f"with earlier pass · {gates.get('unknown', 0)} unknown")
    if "transfer" in report:
        stall_transfer.describe(report["transfer"])
    if "scope" in report:
        question_scope.describe(report)
    fit = report.get("fit")
    if fit:
        print(f"Keep {len(fit['linked'])} changed inputs behind linked questions · "
              f"protect {len(fit['passes'])} exposed passes and their inputs · "
              f"retain room for a full stall window on {len(fit['targets'])} historical failures")
    for label, choice in report["choices"].items():
        s = choice["summary"]
        j, p, q = s["jobs"], s["phases"], s["questions"]
        mark = " *" if label == report["selected"] else ""
        print(f"{label}{mark} · {j['changed']:,} job requests changed · {j['dependent']} more jobs and "
              f"{p['dependent']} launches depend on changes · {q['available']:,} questions available · "
              f"{q['blocked']:,} blocked ({q['indirect']:,} indirect, {q['blockedRefutations']} refuted) · "
              f"{q['unknown']} unknown")
        if fit:
            goals = choice["goals"]
            print(f"  {len(goals['retained'])}/{len(fit['targets'])} failed jobs retained · "
                  f"{len(goals['exposed'])} passes exposed · {goals['missingClocks']} missing clocks or windows")
    choice = report["choices"][report["selected"]]
    s = choice["summary"]
    j, p = s["jobs"], s["phases"]
    if fit:
        terms = [k if v is None else f"{k} {v[0]:g}–{v[1]:g}s" for k, v in sorted(choice["bands"].items())]
        print("Apply proposal only to these estimates (inclusive) ·", ", ".join(terms) or "none")
        missed = sorted(set(fit["targets"]) - set(choice["goals"]["retained"]))
        if missed:
            print("First failure outside selection ·", missed[0])
        print("Draft SHA-256", choice["plan"]["draftSha256"])
    priced = sum(report["nodes"][k].get("reportedCents") is not None for k in choice["blocked"])
    print(f"Launch changes · {p['changed']} · US${p['blockedCents']/100:.2f} reported on {priced} affected launches · "
          f"{j['unknown']} jobs and {p['unknown']} launches unknown")
    if "blockedMicros" in p:
        print(f"Blocked continuations · {p['blockedLegs']} · earlier starts affected on return · {len(p['resumed'])} · "
              f"US${p['blockedMicros']/1e6:.6f} reported on {p['roundPhases']} affected round phases, counted whole")
        print(f"Questions blocked at publication alone · {s['questions']['publicationOnly']}")
    print(f"{j['blockedSeconds']/3600:.2f} original worker hours affected ({j['unmeasured']} without measurements) · "
          f"{len(choice['shadowed'])} edits also blocked upstream")
    print(f"{s['unexpected']} unexpected worker decisions · {s['violations']} limit violations · "
          f"{s['crossings']} new crossings ({s['crossingPasses']} historical passes)")
    if report["kind"] == "source":
        actual = report["impact"]
        print(f"Source · {actual['drift']} mismatches · {len(actual['controls'])}/{actual['generated']} generated checks differed")
        if actual["firstDrift"]:
            print("First mismatch ·", actual["firstDrift"])
        if actual["controls"]:
            print("First generated mismatch ·", encode(actual["controls"][0]).decode())
    blocked = [q for q, state in zip(report["questions"], choice["states"], strict=True) if state == "blocked"]
    if "scope" in choice and choice["scope"]["unexpected"]:
        blocked = [report["questions"][i] for i in choice["scope"]["unexpected"]]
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


def _received(args):
    """Always verify the parent's entire view first, even if only the counterproposal is requested."""
    from . import scope_exchange
    raw, embedded, sha, pin = scope_exchange.read(*args.page)
    history, data = embedded["history"], embedded["inputs"]
    parent = embedded["scope"]
    study = Scope(history, sha, data, pin, parent["intent"], parent["branch"])
    report, packet, rule = study.evaluate(args, parent, embedded["answers"])
    prices = scope_exchange.reproduce_prices(study, embedded)
    if scope_exchange.render(history, data, report, digest(encode(report)), packet, prices=prices) != raw:
        raise ValueError("received page differs from the regenerated review")
    if packet is not None and (args.scope or args.save or args.draft_rule or args.minimize):
        raise ValueError("edit the proposal page separately from recorded implementation answers")
    if args.scope:
        report, packet, rule = study.evaluate(args, bundle.read(args.scope), minimize=args.minimize)
    elif args.minimize:
        report, rule = study.minimum(parent["target"], args.minimize)
    print("Verified the full private page against replay · SHA-256", args.page[1], file=sys.stderr)
    return history, data, report, packet, rule, None if args.scope or args.minimize else prices


def _save_inputs(args, data, history):
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, data)
    if getattr(args, "save_history", None):
        files.save(args.save_history, history)


def _show_prices(args, prices):
    if args.json:
        sys.stdout.buffer.write(encode(prices) + b"\n")
    else:
        c = prices["coverage"]
        print(f"{c['proposed']:,} proposed changes · {c['plans']:,}/{c['total']:,} plans · "
              f"{c['linkedQuestions']:,}/{c['questions']:,} linked questions · "
              f"{len(prices['fixed'])} fixed losses · {c['sourceGaps']} source gaps")
        print("Maximize retained changes minus price × blocked questions. At a tie keep more changes.")
        print("  Pick    Through   Changes   Blocked   Refuted   Unknown   Passing crossings")
        for row in prices["choices"]:
            q = row["questions"]
            print(f"{row['number']:6} {row['through'] or 'higher':>10} {row['jobs']:9} "
                  f"{q['blocked']:9} {q['blockedRefutations']:9} {q['unknown']:9} {row['crossingPasses']:19}")
        print("Use --select N to replay one scope. Each changed request still needs a fresh result.")
        print("Sweep SHA-256", prices["sweepSha256"])
    return int(args.check and any(row["questions"]["blocked"] for row in prices["choices"]))


def _show_sweep(args, result):
    choices = result["choices"]
    if args.json:
        sys.stdout.buffer.write(encode(result) + b"\n")
    else:
        _coverage(result)
        coverage = result["coverage"]
        print(f"{len(choices)} policies · {coverage['total']:,} jobs · "
              f"{coverage['linkedQuestions']:,}/{coverage['questions']:,} questions linked")
        print("  Pick   Changed  Crossings   Blocked  Indirect   Unknown  Unexpected")
        for row in choices:
            q = row["questions"]
            print(f"{row['number']:6} {row['open']:9} {row['crossings']:10} {q['blocked']:9} "
                  f"{q['indirect']:9} {q['unknown']:9} {row['unexpected']:11}")
        print("Open one policy with --select N. Worker outcomes after a changed request remain open.")
        print("Sweep SHA-256", result["sweepSha256"])
    return int(args.check and any(row["unexpected"] or row["questions"]["blocked"] for row in choices))


def run(args, offline):
    live = getattr(args, "source", False)
    checkout = getattr(args, "checkout", False)
    if args.sweep:
        if live or args.answers or args.minimize or args.share or args.page:
            raise ValueError("use --sweep with time proposals and an optional fixed proof fork")
        if args.select is None and (args.protect != "original" or args.html or args.save or args.expect):
            raise ValueError("use --select for a path report, protections, --expect, --html or --save")
    elif args.tradeoffs:
        if (not args.intent or live or args.answers or args.minimize or args.page or args.protect != "original"
                or args.tradeoffs == "scoped" and args.draft_rule):
            raise ValueError("use --tradeoffs with --intent and optionally a fixed --branch, draft only with rule")
        if args.select is None and (args.html or args.share or args.save_scope or args.save or args.expect or args.draft_rule):
            raise ValueError("use --select for a scope, draft, page, receipt or --expect")
    elif args.select is not None or args.expect_sweep is not None:
        raise ValueError("--select and --expect-sweep require --sweep or --tradeoffs")
    if args.finite and (args.page or checkout):
        raise ValueError("a page or checkout supplies its own question inventory")
    if checkout and (not live or args.history or args.rev or args.page or args.evidence or args.rounds or args.intent
                     or args.branch or args.runner_time or args.timeout_policy):
        raise ValueError("use --checkout with --source alone to verify the checkout's case and time sources")
    source_files = any(getattr(args, k, None) for k in ("runner_time", "timeout_policy", "save_answers"))
    if live and args.answers or not live and source_files:
        raise ValueError("use --source for trusted candidate files and --answers separately for offline replay")
    if (live or args.answers) and (args.protect != "original" or args.save):
        raise ValueError("save protected time proposals before checking source")
    fit = bool(args.fit or args.plan)
    scoped = bool(args.scope or args.reopen or args.page or args.tradeoffs)
    if args.minimize and (not scoped or live or args.answers or args.protect not in ("original", "rule")):
        raise ValueError("minimize a proposal with --reopen, --scope or --page before checking source")
    if args.page and (live or args.history or args.rounds or getattr(args, "rev", None) or args.answers or args.intent
                      or args.branch or args.reopen or args.protect != "original" or fit):
        raise ValueError("--page supplies all original inputs. Use --scope alone to check a returned selection")
    if args.share and not (scoped or checkout):
        raise ValueError("--share needs a scoped review")
    if (args.reopen and (not args.intent or args.protect not in question_scope.OPTIONS or live or args.answers)
            or args.scope and (args.intent or args.branch or args.protect != "original")
            or not scoped and (args.save_scope or args.protect not in SCOPES)):
        raise ValueError("use --reopen with --intent and optionally --protect scoped or rule, or replay --scope alone")
    if (args.fit and not args.intent or args.plan and args.intent or fit and (args.branch or args.protect != "original")
            or args.save_plan and not fit or args.draft_rule and not (fit or scoped)
            or (args.draft_rule or args.save_plan or args.save_scope) and (live or args.answers)
            or args.fit and (live or args.answers)):
        raise ValueError("save or draft a rule with its fitted plan or scope. Check source separately with --plan or --scope")
    transfer = bool(args.from_cohort or getattr(args, "from_plan_rev", False))
    if (transfer and not args.plan) or (args.narrow and (not transfer or live or args.answers)):
        raise ValueError("transfer a saved --plan, and save any narrower proposal before checking its source")
    plan = bundle.read(args.plan) if args.plan else None
    if getattr(args, "from_plan_rev", False):
        receipt = plan["intent"]
        args.from_cohort = _cached(receipt["revision"], receipt["historySha256"], plan["evidenceSha256"])
    if not (args.page or checkout):
        history, sha, data, inputs_pin = _inputs(args)
        if not args.evidence:
            _inventory(data, finite=args.finite, rounds=args.rounds)
    if not live:
        sys.addaudithook(offline)
    intent = plan["intent"] if args.plan else bundle.read(args.intent) if args.intent else None
    branch = bundle.read(args.branch) if args.branch else None
    mismatch = False
    prices = None
    if args.sweep:
        parent = files.reproduce(intent, history, sha) if intent is not None else None
        sweep = path_graph.Sweep(history, sha, data, inputs_pin, branch)
        result = budget_forks.selection(sweep, parent, args.sweep, args.select, args.expect_sweep)
        if args.select is None:
            _save_inputs(args, data, history)
            return _show_sweep(args, result)
        intent = files.receipt(result)
    if checkout:
        from . import scope_case
        history, data, report, packet, mismatch = scope_case.checkout(args)
        scoped = "scope" in report
    elif args.page:
        history, data, report, packet, rule, prices = _received(args)
    elif scoped:
        saved = bundle.read(args.scope) if args.scope else None
        if args.scope:
            intent, branch = saved["intent"], saved["branch"]
        study = Scope(history, sha, data, inputs_pin, intent, branch)
        if args.tradeoffs:
            prices = question_scope.tradeoffs(study, args.tradeoffs)
            if args.expect_sweep is not None and args.expect_sweep != prices["sweepSha256"]:
                raise ValueError("question comparison differs from the supplied sweep digest")
            if args.select is None:
                _save_inputs(args, data, history)
                return _show_prices(args, prices)
            report, rule = question_scope.open_choice(study, prices, args.select)
            packet = None
        else:
            report, packet, rule = study.evaluate(args, saved, minimize=args.minimize)
    elif transfer:
        report, packet = _transfer(args, plan, history, sha, data, inputs_pin)
    elif fit:
        selected = plan["strategy"] if args.plan else args.fit
        report = compare(history, sha, data, inputs_pin, None, intent, selected, fit=True, plan=plan)
        if live or args.answers:
            rule = stall_fit.Rule(dict(intent["policy"], keepJobs=[]), plan["bands"])
            packet = _implemented(args, history, sha, plan, rule, report, selected)
    else:
        source = None
        if live or args.answers:
            source, packet = impact.evaluate(args, history, sha, intent)
        report = compare(history, sha, data, inputs_pin, branch, intent, args.protect, source=source)
    if live:
        sys.addaudithook(offline)
    pin = digest(encode(report))
    if args.expect is not None and args.expect != pin:
        raise ValueError("dependency review differs from the supplied pin")
    choice = report["choices"][report["selected"]]
    lost = transfer and not (report["transfer"]["complete"] and report["transfer"]["earlierMet"])
    s, i = choice["summary"], report.get("impact", {})
    failed = s["unexpected"] or i.get("drift") or i.get("controls")
    if scoped:
        failed = failed or choice["scope"]["unexpected"] or choice["scope"]["missed"] or scope_minimum.failed(choice)
    else:
        failed = failed or s["questions"]["blocked"]
    if args.draft_rule:
        if scoped:
            if report["selected"] != "rule" or failed or not s["jobs"]["changed"]:
                raise ValueError("draft needs --protect rule with changed requests meeting the exact question scope")
        else:
            rule = stall_fit.Rule(dict(choice["plan"]["intent"]["policy"], keepJobs=[]), choice["bands"])
            if lost or not choice["goals"]["ok"]:
                raise ValueError("cannot draft a rule that misses the protection or stall goals or changes no requests")
        files.put(args.draft_rule, rule.source())
    if args.save_scope:
        files.put(args.save_scope, encode(report["scope"]["proposal"]) + b"\n")
    if args.save_plan:
        files.put(args.save_plan, encode(choice["plan"]) + b"\n")
    _save_inputs(args, data, history)
    if getattr(args, "save_answers", None):
        files.put(args.save_answers, encode(packet) + b"\n")
    if args.save:
        files.put(args.save, encode(choice["receipt"]) + b"\n")
    if args.share:
        from . import scope_exchange
        raw = scope_exchange.render(history, data, report, pin, packet, prices=prices)
        files.put(args.share, raw)
        print("Private page SHA-256", digest(raw), file=sys.stderr)
    if args.html:
        from . import paths_page
        files.put(args.html, paths_page.render(report, pin, prices=prices).encode())
    if args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        describe(report, pin)
    return int(bool(mismatch or args.check and (lost or failed or fit and not choice["goals"]["ok"])))
