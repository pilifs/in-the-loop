"""Compare actual time-rule edits with every supported observation, then with declared intent."""
from collections import Counter
from functools import partial
import json
from pathlib import Path
import sys

from . import PORTABLE, bundle, conditional, delivery, digest, encode, engine, files, implementation, rules, timing

SCHEMA = "factory-runner-impact/v1"
OBSERVATION = "factory-runner-observation/v1"
REVISION = "73efcaffb19e9e7c4bdada73914ec6077f4510e9"
HISTORY = "ab848359caa081aa2b141839c4ac8627619205ff726a496146321381c06725d7"
INBOX = "bd15d12db0cdcc7311a24de0eac0d05ac4530e79a5abef8fe595ea1928cf7a80"


def arguments(parser):
    parser.add_argument("history", type=Path, nargs=None if PORTABLE else "?",
                        help="capture or signed import (checkout default: pinned 4,031 jobs and inbox)")
    if not PORTABLE:
        parser.add_argument("--runner-time", type=Path, help="trusted replacement for jobs/runner_time.py")
        parser.add_argument("--timeout-policy", type=Path, help="trusted replacement for jobs/timeout_policy.py")
        parser.add_argument("--save", type=Path, help="save the three responses for offline comparison")
        parser.add_argument("--save-case", type=Path, help="select a regression case from a matching checkout review")
    questions = parser.add_mutually_exclusive_group()
    if not PORTABLE:
        questions.add_argument("--claims", action="store_true",
                               help="show linked JVM observations at the reference revision, requiring retention with --check")
    questions.add_argument("--claim-evidence", nargs=2, metavar=("FILE", "SHA256"),
                           help="check paths from a claims import, requiring retention with --check")
    parser.add_argument("--answers", type=Path, required=PORTABLE, help="replay responses without running candidate code")
    parser.add_argument("--intent", type=Path, help="require this reproduced policy (default: preserve all decisions)")
    parser.add_argument("--publisher", help="require a signed import from this key fingerprint")
    parser.add_argument("--open", type=Path, action="append", help="also verify one job opening (repeatable)")
    parser.add_argument("--expect", help="require this digest of the entire impact report")
    parser.add_argument("--html", type=Path, help="interactive local review of the candidate")
    parser.add_argument("--job", help="show this occurrence as JSON")
    parser.add_argument("--json", action="store_true", help="show the complete report")
    parser.add_argument("--check", action="store_true", help="fail on any surprise or missed expectation")


def _example():
    """The cache is disposable. Its two pins come from this reader, never from the cache."""
    from . import inbox_capture
    import immutable

    root = Path.home() / ".cache/in-the-loop/loop-review"
    doc, notices = root / (HISTORY + ".loop"), root / (INBOX + ".json")
    if not doc.exists() or not notices.exists():
        print(f"Importing {REVISION} from local Git for first use…", file=sys.stderr)
        history, inbox, coverage = inbox_capture.at(REVISION)
        inbox_capture.describe(coverage)
        data, extra = encode(history), encode(inbox)
        if digest(data) != HISTORY or digest(extra) != INBOX:
            raise ValueError("the local Git import differs from the reference corpus")
        immutable.publish(doc, HISTORY.encode() + b"\n" + data + b"\n")
        immutable.publish(notices, extra + b"\n")
    inbox = bundle.read(notices)
    if digest(encode(inbox)) != INBOX:
        raise ValueError("unexpected reference inbox")
    return files.load(doc, HISTORY), inbox


def _questions(args):
    if args.claim_evidence:
        path, pin = args.claim_evidence
        bundle._hex(pin)
        data, _ = files.read(path, pin)
        if digest(encode(data)) != pin:
            raise ValueError("noncanonical question evidence")
        return data
    if not getattr(args, "claims", False):
        return None
    from . import claim_capture
    import immutable

    pin = "0dd8a808adae9ca66331f058c59c4b126037e7e0fdf15d5814c53e2f79a453e0"
    path = Path.home() / ".cache/in-the-loop/loop-review" / (pin + ".loop")
    if not path.exists():
        print(f"Importing project evidence at {REVISION} from local Git…", file=sys.stderr)
        raw = encode(claim_capture.at(REVISION, HISTORY, follow=True))
        if digest(raw) != pin:
            raise ValueError("the local Git import differs from the reference project evidence")
        immutable.publish(path, pin.encode() + b"\n" + raw + b"\n")
    return files.read(path, pin)[0]


def _inputs(args):
    if args.history:
        with args.history.open("rb") as stream:
            if stream.read(1) == b"{":
                package = bundle.read(args.history)
                signed, evidence = bundle.inspect(package, [bundle.read(p) for p in args.open or []], args.publisher)
                return package["history"], signed["historySha256"], evidence, None
    if args.publisher is not None or args.open:
        raise ValueError("publisher and openings require a signed import")
    if args.history:
        history, sha = files.load(args.history)
        if "inbox" in history:
            raise ValueError("use a signed import for additional inbox evidence")
        return history, sha, None, None
    (history, sha), inbox = _example()
    return history, sha, None, inbox


# One reviewed change to the observation protocol. Signatures and every
# other fixed statement still have to match v1. The three bodies must
# match together, including control flow, types, operators and literals.
_CHECKED_JOURNAL = "08e44c424636a616830f06e95edcad72b6f48d2f75dd3137003be08f0a14b50c"


def _journal_bodies(tree):
    import ast

    return [node for item in tree.body
            for node in (item.body if isinstance(item, ast.ClassDef) and item.name == "StepProgress" else [item])
            if isinstance(node, ast.FunctionDef) and node.name in {"journal", "_seconds", "replay"}]


def _journal_contract(bodies):
    import ast

    def syntax(value):
        # ast.dump's treatment of empty fields varies by Python version.
        if isinstance(value, ast.AST):
            return [type(value).__name__, {k: syntax(v) for k, v in ast.iter_fields(value)}]
        if isinstance(value, list):
            return [syntax(v) for v in value]
        return repr(value)

    return digest(encode([[n.name, syntax(n.body)] for n in bodies]))


def check_scope(candidate):
    """Check trusted source without executing it. Return whether it preserves checked journals."""
    import ast

    calls = {"job_limit", "step_limit", "warn"}
    defaults = {"DEFAULT_MULTIPLIER", "DEFAULT_FLOOR", "DEFAULT_WARNING"}
    original = ast.parse(rules.time_v1.__loader__.get_data(rules.time_v1.__file__))
    protected = {n.id for n in ast.walk(original) if isinstance(n, ast.Name)}
    protected.update(n.name for n in original.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))

    def helper(node):
        # A fresh private binding cannot shadow a reference in the fixed
        # policy. Its definition must not run expressions during import.
        if (not node.name.startswith("_") or node.name.startswith("__") or node.name in protected
                or node.decorator_list or getattr(node, "type_params", ()) or node.returns):
            return False
        args = node.args
        return (not any(a.annotation for a in ast.walk(args) if isinstance(a, ast.arg))
                and all(d is None or isinstance(d, ast.Constant) for d in (*args.defaults, *args.kw_defaults)))

    def outside(tree):
        # Only leading literal strings are documentation. Retain strings
        # used as values, journal keys, stop reasons and parsing patterns.
        for node in ast.walk(tree):
            if (isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
                    and ast.get_docstring(node, clean=False) is not None):
                del node.body[0]
        checked = False
        if tree is not original:
            methods = _journal_bodies(tree)
            checked = _journal_contract(methods) == _CHECKED_JOURNAL
            if checked:
                for method, prior in zip(methods, _journal_bodies(original), strict=True):
                    method.body = prior.body
        fixed, added = [], set()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                if node.name in calls:
                    # Keep cardinality, order, decorators, parameters and defaults.
                    node.body = []
                elif node.name not in added and helper(node):
                    added.add(node.name)
                    continue
            if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id in defaults and isinstance(node.value, ast.Constant)):
                conditional.effective(node.value.value)
                fixed.append(("numeric", node.targets[0].id))
            else:
                fixed.append(ast.dump(node))
        return fixed, checked

    try:
        proposed = ast.parse(candidate)
    except SyntaxError as exc:
        raise ValueError(f"invalid time rule source at line {exc.lineno}") from None
    reference, _ = outside(original)
    actual, checked = outside(proposed)
    if actual != reference:
        raise ValueError("unsupported timeout_policy.py change outside job_limit, step_limit, warn or their numeric defaults")
    return checked


def _candidate(args):
    """Build once, then use exactly these bytes for all three decision boundaries."""
    from . import ROOT, exchange, proposal

    paths = {"choices": args.runner_time, "rules": args.timeout_policy}
    sources = {key: (paths[key] or ROOT / "jobs" / name).read_bytes() for key, name in proposal.NAMES.items()}
    _, program = proposal.build({k: v.decode("utf-8") for k, v in sources.items()})
    expected = {k: digest(v) for k, v in sources.items()}

    def ask(questions):
        state, code, raw = exchange.observe(program, encode(questions) + b"\n")
        if state != "returned":
            raise ValueError(f"candidate {state} (exit {code}). Check the source and local Bubblewrap support")
        reply = json.loads(raw)
        if raw != encode(reply) + b"\n" or reply["code"] != expected:
            raise ValueError("candidate returned unexpected bytes or code identity")
        return reply

    return ask


def worker_request(fact, limit, steps):
    """Bind the occurrence, context and every effective limit in recorded step order."""
    limits = []
    previous = 0
    for index, value in steps:
        if type(index) is not int or index <= previous:
            raise ValueError("expected increasing positive worker step indices")
        limits.append([index, conditional.effective(value)])
        previous = index
    return digest(encode(["timed-worker/v1", fact["id"], fact["contextSha256"], conditional.effective(limit), limits]))


# Older finite replay adapters include their own source digest in v1 reports.
_request = worker_request


def _limits(row, policy, actual, parts):
    fact = row["evidence"]
    expected = engine.limit(fact, policy)
    if actual > fact["ceiling"]:
        row["violations"].append("job timeout exceeds runner ceiling")
    if fact["explicit"] is not None and actual > fact["explicit"]:
        row["violations"].append("job timeout exceeds explicit limit")
    if not rules.same_limit(actual, expected):
        row["drift"].append(dict(rule="budget", expected=expected, actual=actual))
    row["before"]["timeout"], row["after"]["timeout"] = fact["timeout"], actual
    for step in fact["steps"]:
        index, old, wall = step["index"], step["timeout"], step["wall"]
        new = next(parts, None)
        if new is None:
            raise ValueError("missing worker step answer")
        target = rules.step_limit(expected, {"timeout": step["explicit"]})
        if new > actual:
            row["violations"].append(f"step {index} timeout exceeds job limit")
        if step["explicit"] and new > step["explicit"]:
            row["violations"].append(f"step {index} timeout exceeds explicit limit")
        if not rules.same_limit(new, target):
            row["drift"].append(dict(rule="step", index=index, expected=target, actual=new))
        row["steps"].append(dict(index=index, before=old, after=new, wall=wall,
                                 crossed=engine.number(wall) and new < wall <= old))
    row["candidateRequest"] = worker_request(fact, actual, ((s["index"], s["after"]) for s in row["steps"]))
    row["open"] = row["candidateRequest"] != row["recordedRequest"]


def _decide(row, policy, warning, notice):
    fact, before, after = row["evidence"], row["before"], row["after"]
    if not row["warningGap"]:
        before["warning"] = fact["warning"]
        if row["open"]:
            after["warning"] = None
        else:
            if type(warning) is not bool:
                raise ValueError("missing admitted warning")
            actual = after["warning"] = warning
            expected = rules.warn(fact["ratio"], policy["warning"])
            if actual != expected:
                row["drift"].append(dict(rule="warning", expected=expected, actual=actual))
    if row["open"]:
        row["reason"] = "worker limits changed, outcome and warning open"
    elif before != after:
        row["reason"] = "duration warning added" if after["warning"] else "duration warning removed"
    if before:
        if not row["reason"]:
            row["outcome"] = "preserved"
        else:
            allowed = row["purpose"] in policy["allow"] or "all" in policy["allow"]
            row["outcome"] = "intended" if allowed and not row["drift"] else "unexpected"
    else:
        row["reason"] = row["planGap"]
    if notice:
        # A warning without a budget is a rule check in isolation.
        decision = delivery.compare(dict(row, open=row["open"] or bool(row["planGap"])), notice)
        row["delivery"] = dict(notice, **decision)


def _summary(rows, history):
    counts = Counter(r["outcome"] for r in rows)
    summary = {k: counts[k] for k in ("preserved", "intended", "unexpected", "unknown")}
    crossed = [r for r in rows if any(s["crossed"] for s in r["steps"])]
    steps = [s for r in rows for s in r["steps"]]
    changed = [r for r in rows if r["outcome"] in ("intended", "unexpected")]
    return dict(summary, total=len(rows), assessed=len(rows) - counts["unknown"],
                plans=sum("timeout" in r["after"] for r in rows),
                steps=len(steps), changedSteps=sum(not rules.same_limit(s["before"], s["after"]) for s in steps),
                warnings=sum(r["after"].get("warning") is not None for r in rows),
                open=sum(r["open"] for r in rows), violations=sum(bool(r["violations"]) for r in rows),
                journals=sum(r["checkedJournals"] for r in rows),
                crossings=len(crossed), crossingPasses=sum(r["evidence"]["status"] == "passed" for r in crossed),
                first=changed[0]["id"] if changed else None, firstCrossing=crossed[0]["id"] if crossed else None,
                firstUnexpected=next((r["id"] for r in rows if r["outcome"] == "unexpected"), None),
                gaps=dict(Counter(reason for r in rows for reason in {r["planGap"], r["warningGap"]} if reason)),
                missingStepTimes=sum(s["wall"] is None for s in steps), sourceGaps=history["sourceGaps"],
                linkedBriefs=sum(bool(f.get("lineage")) for f in history["jobs"]))


def compare(history, sha, intent, inbox, answer):
    return prepare(history, sha, intent, inbox)(answer)


def prepare(history, sha, intent, inbox):
    """Borrow immutable inputs. Reports share evidence, each candidate gets its own decisions."""
    policy = engine.DEFAULT
    if intent is not None:
        policy = files.reproduce(intent, history, sha)["policy"]
    return bind_policy(history, sha, intent, inbox, policy)


def bind_policy(history, sha, intent, inbox, policy):
    """Bind a reproduced policy to checked baseline rows, never to another program's answers."""
    return partial(apply, history, sha, intent, inbox, policy, baseline(history))


def baseline(history):
    facts = history["jobs"]
    keys = [f["id"] for f in facts]
    if not keys or keys != sorted(set(keys)):
        raise ValueError("empty, unordered or repeated job history")
    rows = []
    for fact, (plan, warning, errors, checked) in zip(facts, timing.baselines(facts), strict=True):
        if errors:
            raise ValueError(f"baseline violation for {fact['id']} · {errors[0]}")
        row = dict(id=fact["id"], purpose=fact.get("purpose"), evidence=fact, checkedJournals=checked,
                   planGap=plan, warningGap=warning)
        if not plan:
            steps = ((s.get("index"), s["timeout"]) for s in fact["steps"])
            row["recordedRequest"] = worker_request(fact, fact["timeout"], steps)
        rows.append(row)
    if all(r["planGap"] and r["warningGap"] for r in rows):
        raise ValueError("no supported observations")
    return conditional.prepare(rows)


def apply(history, sha, intent, inbox, policy, baseline, answer, *, joint=None, repair=None):
    """Apply one candidate to the same checked inputs as the baseline."""
    rows = [dict(row, outcome="unknown", reason=None, open=False, before={}, after={}, steps=[],
                 violations=[], drift=[]) for row in baseline.rows]
    responses = []

    controls = joint.controls() if joint else implementation.controls(policy)
    samples = {encode(k): (k, v) for k, v in controls}.values()
    boundaries = [(600, None), (600, 600), (600, 601), (600, 599), (600, 0)]
    answers = {}

    def ask(kind, calls):
        probes = boundaries if kind == "step" else [k for k, _ in samples if k[0] == kind]
        extra = repair.questions(kind) if repair else ()
        unique = implementation.unique([*probes, *calls, *extra])
        q = dict(schema=implementation.QUESTIONS, kind="budget" if kind == "step" else kind,
                 calls=[] if kind == "step" else unique, steps=unique if kind == "step" else [])
        implementation.validate_questions(q)
        reply = answer(q)
        try:
            result = implementation.validate(q, reply)[1 if kind == "step" else 0]
        except OverflowError:
            raise ValueError("time decision exceeds binary64 range") from None
        if responses and reply["code"] != responses[0]["code"]:
            raise ValueError("candidate changed between rounds")
        responses.append(reply)
        answers[kind] = result
        if repair:
            repair.record(kind, result)
        return result

    def terms(r, *, warning=False):
        if r["planGap"] and r["warningGap"]:
            return engine.DEFAULT
        if joint:
            return joint.terms(r["evidence"], warning=warning)
        return engine.DEFAULT if r["id"] in policy["keepJobs"] or r["purpose"] in policy["keep"] else policy

    def project(row, actual, parts):
        _limits(row, terms(row), actual, parts)

    warnings = baseline.replay(rows, ask, project)
    for row, warning in zip(rows, warnings, strict=True):
        _decide(row, terms(row, warning=not row["open"]), warning, inbox.get(row["id"]))

    actual = {**answers["budget"], **answers["warning"]}
    missed = [dict(rule=k[0], purpose=k[1], input=k[2:], reviewed=v, implemented=actual[encode(k)])
              for k, v in samples if not implementation.agrees(k[0], v, actual[encode(k)])]
    for limit, explicit in boundaries:
        expected = rules.time_v1.step_limit(limit, {"timeout": explicit})
        observed = answers["step"][encode((limit, explicit))]
        if not rules.same_limit(expected, observed):
            missed.append(dict(rule="step", purpose="all", input=[limit, explicit], reviewed=expected, implemented=observed))
    impact = dict(code=responses[0]["code"], intentSha256=digest(encode(intent)) if intent else None,
                  rulesSha256=files.source_digest(rules.time_v1), engineSha256=files.source_digest(engine),
                  answersSha256=digest(encode(responses)), questionsSha256=digest(encode([a["questionsSha256"] for a in responses])),
                  partial=sum(bool(r["planGap"]) != bool(r["warningGap"]) for r in rows),
                  withheldWarnings=sum(r["open"] and not r["warningGap"] for r in rows),
                  controls=missed, generated=len(samples) + len(boundaries),
                  drift=sum(bool(r["drift"]) for r in rows), firstDrift=next((r["id"] for r in rows if r["drift"]), None))
    report = dict(schema=SCHEMA, historySha256=sha, revision=history["revision"], impact=impact,
                  policy=policy, rows=rows, summary=_summary(rows, history))
    if repair:
        report["repair"] = repair.result()
    if inbox:
        notices = [r for r in rows if "delivery" in r]
        flips = [r["id"] for r in notices if r["delivery"]["changed"]]
        report["inbox"] = dict(linked=len(notices), changed=len(flips), first=flips[0] if flips else None,
                               open=sum(r["delivery"]["open"] for r in notices))
    return report, responses


def _describe(report, replay, *, witnessed=False):
    s, i = report["summary"], report["impact"]
    print(f"Runner source review · {report['revision'][:12]} · " +
          ("replayed witnessed answers" if witnessed else
           "replayed answers (execution unverified)" if replay else "computed in isolated local processes"))
    print(f"runner_time.py {i['code']['choices'][:12]} · timeout_policy.py {i['code']['rules'][:12]}")
    print(f"{s['assessed']:,}/{s['total']:,} jobs assessed ({i['partial']:,} partial) · "
          f"{s['preserved']:,} preserved · {s['intended']:,} intended · {s['unexpected']:,} unexpected · "
          f"{s['unknown']:,} unknown · {s['violations']:,} with limit violations")
    print(f"{s['plans']:,} job limits · {s['steps']:,} step limits · {s['warnings']:,} warnings · "
          f"{i['withheldWarnings']:,} warnings withheld after changed requests")
    print(f"{s['open']:,} worker outcomes open · {s['crossings']:,} new crossings ({s['crossingPasses']:,} historical passes)")
    if inbox := report.get("inbox"):
        print(f"Inbox · {inbox['changed']:,} flag changes · {inbox['open']:,} open · {inbox['linked']:,} linked")
    print(f"Expected {'reviewed behavior' if i['intentSha256'] else 'preservation'} · "
          f"{i['drift']:,} job mismatches · {len(i['controls'])}/{i['generated']} generated checks differed")
    if i["controls"]:
        print("First generated difference ·", encode(i["controls"][0]).decode())
    for label, key in (("First mismatch", i["firstDrift"]), ("First change", s["first"]),
                       ("First crossing", s["firstCrossing"]), ("First flag change", report.get("inbox", {}).get("first"))):
        if key:
            print(label, "·", key)
            if label == "First mismatch":
                row = next(r for r in report["rows"] if r["id"] == key)
                print(" ", encode(row["drift"][0]).decode())
    print("Scope · normalized job limits, step limits and warnings. No worker execution or new stop decisions.")


def fit(history, sha, intent, rule, *, inbox=None):
    """Ask every candidate about the same rule, with follow-up inputs from its own answers."""
    bound = bind_policy(history, sha, intent, inbox or history.get("inbox", {}), rule.policy)

    def compare(answer):
        report, rounds = bound(answer, joint=rule)
        report.update(schema="factory-fitted-impact/v1", bands=rule.bands)
        return report, rounds

    return compare


def evaluate(args, history, sha, intent, *, evidence=None, extra=None, fitted=None, recorded=None):
    """Use the same answer packet for the time review and its dependent proof paths."""
    saved = bundle.read(args.answers) if args.answers else recorded
    if args.answers or recorded is not None:
        if saved["intentSha256"] != (digest(encode(intent)) if intent is not None else None):
            raise ValueError("supply the same --intent used to record these answers")
        if extra is None:
            extra = saved["referenceInbox"]
        if not isinstance(saved["rounds"], list) or len(saved["rounds"]) != 3:
            raise ValueError("expected all three answer rounds")
        replies = iter(saved["rounds"])

        def answer(q):
            return next(replies)
    else:
        answer = _candidate(args)
    if extra is not None and (sha != HISTORY or digest(encode(extra)) != INBOX):
        raise ValueError("unexpected reference inbox")
    inbox = extra or history.get("inbox", {})
    if fitted is None:
        report, rounds = compare(history, sha, intent, inbox, answer)
    else:
        report, rounds = fit(history, sha, intent, fitted, inbox=inbox)(answer)
    pin = digest(encode(report))
    packet = dict(schema=OBSERVATION, historySha256=sha, manifestSha256=evidence["manifestSha256"] if evidence else None,
                  intentSha256=report["impact"]["intentSha256"], referenceInbox=extra, rounds=rounds, reportSha256=pin)
    if saved is not None and encode(saved) != encode(packet):
        raise ValueError("recorded answers do not reproduce this review")
    return report, packet


def run(args, offline):
    if args.answers and any(getattr(args, k, None) for k in ("save", "save_case", "runner_time", "timeout_policy")):
        raise ValueError("use saved answers separately from a candidate run")
    questions = _questions(args)
    if args.answers and args.history:
        sys.addaudithook(offline)
    history, sha, evidence, extra = _inputs(args)
    if args.answers and not args.history:
        sys.addaudithook(offline)
    intent = bundle.read(args.intent) if args.intent else None
    report, packet = evaluate(args, history, sha, intent, evidence=evidence, extra=extra)
    pin = packet["reportSha256"]
    # Saved answers and the runner test case still describe only the rule.
    # The optional review digest binds both the answers and the consumer paths.
    result = report
    lost = False
    if questions is not None:
        from . import claims
        links = claims.consequences(report, questions)
        lost = links["summary"]["available"] != links["summary"]["linked"]
        result = dict(report, claims=links)
        pin = digest(encode(result))
    if args.expect is not None and args.expect != pin:
        raise ValueError("impact report differs from the supplied pin")
    if getattr(args, "save_case", None):
        from . import runner_case
        case = runner_case.freeze(report, packet["rounds"])
        files.put(args.save_case, (json.dumps(case, indent=2, sort_keys=True) + "\n").encode())
        print(f"Reproduced every question with {len(case['jobs']):,} receipts · "
              f"{sum(case['distinct'].values()):,} distinct historical inputs", file=sys.stderr)
    if getattr(args, "save", None):
        files.put(args.save, encode(packet) + b"\n")
    if args.html:
        from . import page
        files.put(args.html, page.render(result, evidence).encode())
    if evidence:
        print("Signed import ·", evidence["publisher"], "·", "pinned" if evidence["pinned"] else "unpinned", file=sys.stderr)
    if args.job:
        row = next((r for r in report["rows"] if r["id"] == args.job), None)
        if not row:
            raise ValueError("job outside this history")
        if questions is not None:
            paths = [p for p in links["paths"] if any(w["job"] == row["id"] for w in p["workers"])]
            row = dict(row, questions=paths)
        print(json.dumps(dict(row=row, opening=evidence["opened"].get(args.job) if evidence else None,
                              reportSha256=pin), indent=2, sort_keys=True))
    elif args.json:
        sys.stdout.buffer.write(encode(result) + b"\n")
    else:
        _describe(report, args.answers is not None)
        if questions is not None:
            claims.describe_impact(links)
        print("Report SHA-256", pin)
    s, i = report["summary"], report["impact"]
    return int(bool(s["violations"] or args.check and (lost or i["drift"] or i["controls"] or s["unexpected"])))
