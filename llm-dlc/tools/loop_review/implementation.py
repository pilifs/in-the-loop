"""Check answers from a separately built runner against a review. Do not load a candidate here."""
from collections import Counter
import json
import re

from . import digest, encode, engine, files, rules

QUESTIONS = "factory-time-questions/v1"
ANSWERS = "factory-time-answers/v1"
HEX = re.compile("[0-9a-f]{64}")


def budget_input(fact):
    return ("budget", fact["purpose"], fact["estimate"], fact["explicit"], fact["ceiling"])


def warning_input(fact):
    return ("warning", fact["purpose"], fact["ratio"])


def _step(row, step):
    return (row["after"]["timeout"], step["explicit"])


def scope(policy):
    plan = any(policy[k] != engine.DEFAULT[k] for k in ("multiplier", "floor"))
    warning = policy["warning"] != engine.DEFAULT["warning"]
    if plan == warning:
        raise ValueError("check one change at a time, either budgets or duration warnings")
    return "budget" if plan else "warning"


def controls(policy):
    """Separate examples of equality, missing ratios and precedence. A named exception never generalizes."""
    for purpose in engine.PURPOSES:
        terms = engine.DEFAULT if purpose in policy["keep"] else policy
        for ratio in (None, 0, 1.25, 1.5, 2, terms["warning"], round(terms["warning"] + .01, 2)):
            yield ("warning", purpose, ratio), rules.warn(ratio, terms["warning"])
        for estimate, explicit, maximum in ((2, None, 1200), (600, None, 7200), (120, 45, 600),
                                            (12, 900, 600), (300, None, 180)):
            value = rules.job_limit(estimate, {} if explicit is None else {"timeout": explicit}, maximum,
                                    multiplier=terms["multiplier"], floor=terms["floor"])
            yield ("budget", purpose, estimate, explicit, maximum), value


def unique(values):
    # Numeric equality in Python would conflate e.g. recorded 0.0 with a generated integer 0.
    by_bytes = {encode(v): v for v in values}
    return [by_bytes[key] for key in sorted(by_bytes)]


def questions(report, *, legacy=False):
    """Only numeric rule arguments and purpose cross the boundary, no job names or expected answers."""
    kind = scope(report["policy"])
    if report["summary"]["violations"]:
        raise ValueError("resolve the baseline violations before checking an implementation")
    if not report["summary"]["assessed"]:
        raise ValueError("no assessed decisions in this review")
    probes = [k for k, _ in controls(report["policy"])]
    steps = []
    for row in report["rows"]:
        if row["outcome"] == "unknown":
            continue
        # Ask about the unchanged rule too. A proposed warning can match perfectly
        # while an implementation accidentally changes the request that led to it.
        if "timeout" in row["after"]:
            fact = row["evidence"]
            # The original v1 proposal binds only the job limit. Never
            # count a warning if a step changed under that same job limit.
            if type(row["after"].get("warning")) is bool and (
                    not rules.same_limit(fact["timeout"], row["after"]["timeout"])
                    or any(not rules.same_limit(s["before"], s["after"]) for s in row["steps"])):
                raise ValueError("warning behind a changed worker request")
            probes.append(budget_input(fact))
            steps.extend(_step(row, s) for s in fact["steps"] if rules.calls_step(s["explicit"]))
        if type(row["after"].get("warning")) is bool:
            probes.append(warning_input(row["evidence"]))
    if legacy:
        # Reconstruction only, for recorded input digests. Never issue these
        # questions for a new comparison or reuse one type's reply for another.
        return dict(schema=QUESTIONS, kind=kind, calls=sorted(set(probes), key=encode), steps=sorted(set(steps), key=encode))
    return dict(schema=QUESTIONS, kind=kind, calls=unique(probes), steps=unique(steps))


def recorded_questions(report, answers):
    q = questions(report)
    if answers is not None and digest(encode(q)) != answers["questionsSha256"]:
        q = questions(report, legacy=True)
        if digest(encode(q)) != answers["questionsSha256"]:
            raise ValueError("answers belong to another set of time rule inputs")
    return q


def _valid(limit):
    return limit is None or engine.number(limit)


def validate_questions(q):
    """Check the projection before a witness passes it to another process."""
    if (set(q) != {"schema", "kind", "calls", "steps"} or q["schema"] != QUESTIONS
            or q["kind"] not in ("budget", "warning")):
        raise ValueError("expected time rule questions")
    for group in (q["calls"], q["steps"]):
        if not isinstance(group, list) or not all(isinstance(a, (list, tuple)) for a in group):
            raise ValueError("expected arrays of time rule inputs")
    for limit, explicit in q["steps"]:
        if not engine.number(limit) or not _valid(explicit):
            raise ValueError("invalid step limit")
    for kind, purpose, *args in q["calls"]:
        if purpose not in engine.PURPOSES:
            raise ValueError("unknown job purpose")
        if kind == "warning" and len(args) == 1 and _valid(args[0]):
            continue
        if (kind == "budget" and len(args) == 3 and engine.number(args[0])
                and _valid(args[1]) and engine.number(args[2])):
            continue
        raise ValueError("invalid time rule inputs")


def answer(q):
    """Run the candidate checkout's own functions. The input never names a module or command."""
    from . import answer_v1

    validate_questions(q)
    return answer_v1.answer(q, digest(encode(q)))


def _answers(keys, values):
    if not isinstance(values, list) or len(keys) != len(values):
        raise ValueError("missing or extra time decisions")
    result = {}
    for key, value in zip(keys, values, strict=True):
        if key[0] == "warning":
            if type(value) is not bool:
                raise ValueError("invalid warning decision")
        else:
            rules.effective(value)
        result[encode(key)] = value
    return result


def agrees(kind, expected, actual):
    """The last call returns a flag. Earlier answers enter the worker request."""
    if kind == "warning":
        return type(expected) is bool and expected is actual
    if kind in ("budget", "step"):
        return rules.same_limit(expected, actual)
    raise ValueError("unknown time decision")


def _limits(row, actual, steps, violations, missing):
    fact = row["evidence"]
    expected = row["after"]["timeout"]
    if actual > fact["ceiling"]:
        violations.append(dict(id=row["id"], rule="runner ceiling", maximum=fact["ceiling"], actual=actual))
    if not rules.same_limit(expected, actual):
        return dict(rule="budget", recorded=fact["timeout"], reviewed=expected, implemented=actual,
                    uncheckedSteps=len(row["steps"]))
    differing = []
    for step, result in zip(fact["steps"], row["steps"], strict=True):
        # Even a numerically equal budget may change the type passed to the next call.
        limit = 0.0 if not rules.calls_step(step["explicit"]) else steps.get(encode((actual, step["explicit"])))
        if limit is None:
            missing.append(dict(rule="step", index=step["index"]))
            continue
        if limit > actual:
            violations.append(dict(id=row["id"], rule="job budget", index=step["index"], maximum=actual, actual=limit))
        if not rules.same_limit(result["after"], limit):
            differing.append(dict(index=step["index"], recorded=step["timeout"], reviewed=result["after"], implemented=limit))
    return dict(rule="step", steps=differing) if differing else None


def _flag(row, actual):
    fact = row["evidence"]
    expected = row["after"]["warning"]
    if agrees("warning", expected, actual):
        return None
    change = dict(rule="warning", ratio=fact["ratio"], recorded=fact["warning"],
                  reviewed=expected, implemented=actual)
    if not row["planGap"] and (notice := row.get("delivery")) and not notice["open"]:
        from . import delivery
        candidate = dict(row, after=dict(row["after"], warning=actual))
        change["flag"] = dict(reviewed=notice["after"], implemented=delivery.compare(candidate, notice)["after"])
    return change


def validate(q, answers):
    """Check a typed response even when the original jobs are unavailable."""
    if (not isinstance(answers, dict) or set(answers) != {"schema", "questionsSha256", "calls", "steps", "code"}
            or answers["schema"] != ANSWERS or answers["questionsSha256"] != digest(encode(q))
            or not isinstance(answers["code"], dict) or set(answers["code"]) != {"choices", "rules"}
            or not all(isinstance(v, str) and HEX.fullmatch(v) for v in answers["code"].values())):
        raise ValueError("answers belong to another set of time rule inputs or code is missing")
    calls = _answers(q["calls"], answers["calls"])
    steps = _answers(q["steps"], answers["steps"])
    return calls, steps


def compare(report, answers):
    """Compare every assessed job. Never reclassify a gap as agreement."""
    q = recorded_questions(report, answers)
    calls, steps = validate(q, answers)
    changes, violations, unasked = [], [], {}
    agreements = budgets = warnings = withheld = notifications = 0
    for row in report["rows"]:
        if row["outcome"] == "unknown":
            continue
        change, missing = None, []
        fact = row["evidence"]
        if "timeout" in row["after"]:
            budget = calls.get(encode(budget_input(fact)))
            if budget is None:
                missing.append(dict(rule="budget"))
            else:
                budgets += 1
                change = _limits(row, budget, steps, violations, missing)
        if type(row["after"].get("warning")) is bool:
            if change or missing:
                withheld += 1
            elif (warning := calls.get(encode(warning_input(fact)))) is None:
                missing.append(dict(rule="warning"))
            else:
                warnings += 1
                notifications += not row["planGap"] and "delivery" in row and not row["delivery"]["open"]
                change = _flag(row, warning)
        if missing:
            unasked[row["id"]] = missing
        if change:
            changes.append(dict(id=row["id"], purpose=row["purpose"], **change))
        elif not missing:
            agreements += 1

    samples = {encode(k): (k, v) for k, v in controls(report["policy"])}
    omitted = [k for key, (k, _) in samples.items() if key not in calls]
    missed = [dict(purpose=k[1], rule=k[0], input=k[2:], reviewed=value, implemented=calls[key])
              for key, (k, value) in samples.items() if key in calls and not agrees(k[0], value, calls[key])]
    counts = Counter(c["rule"] for c in changes)
    summary = dict(generated=len(samples) - len(omitted), matched=agreements, differences=len(changes), byRule=dict(counts),
                   unknown=len(report["rows"]) - agreements - len(changes), violations=len(violations),
                   unasked=len(unasked), unaskedControls=len(omitted),
                   budgets=budgets, warnings=warnings, withheldWarnings=withheld,
                   linked=notifications, flags=sum(c["flag"]["reviewed"] != c["flag"]["implemented"] for c in changes if "flag" in c),
                   uncheckedSteps=sum(c.get("uncheckedSteps", 0) for c in changes))
    return dict(schema="factory-time-implementation/v1", reviewSha256=digest(encode(report)),
                questionsSha256=answers["questionsSha256"], answersSha256=digest(encode(answers)),
                unasked=unasked, unaskedControls=omitted,
                kind=q["kind"], code=answers["code"], controls=missed, summary=summary, differences=changes, violations=violations)


def conflicts(report):
    """A deterministic call cannot have two answers. Each job contributes at most once per rule."""
    required = {}
    for row in report["rows"]:
        if row["outcome"] == "unknown":
            continue
        for key, arguments in (("timeout", budget_input), ("warning", warning_input)):
            answer = row["after"].get(key)
            if answer is None:
                continue
            call = arguments(row["evidence"])
            identity = answer if key == "warning" else rules.effective(answer).hex()
            side = required.setdefault(encode(call), {}).setdefault(identity, dict(answer=answer, example=row["id"], jobs=0))
            side["jobs"] += 1
    groups = []
    for raw, by_answer in required.items():
        kind, purpose, *args = json.loads(raw)
        if len(by_answer) > 1:
            counts = [side["jobs"] for side in by_answer.values()]
            groups.append(dict(rule=kind, purpose=purpose, inputs=args, choices=list(by_answer.values()),
                               minimum=sum(counts) - max(counts)))
    # A job can appear at both gates. Never add their bounds across gates.
    lower = max(sum(g["minimum"] for g in groups if g["rule"] == k) for k in ("budget", "warning"))
    return dict(groups=groups, minimum=lower)


def explain(conflict):
    if not conflict["groups"]:
        return "The runner receives no job ID. No conflicting calls found on the assessed inputs."
    first = conflict["groups"][0]
    examples = " and ".join(f"{r['example']} needs {r['answer']}" for r in first["choices"][:2])
    if first["rule"] == "warning":
        args = f"at {first['inputs'][0]:g}× the estimate"
    else:
        estimate, limit, ceiling = first["inputs"]
        override = "no override" if limit is None else f"{limit:g}s override"
        args = f"with a {estimate:g}s estimate, {override} and a {ceiling:g}s ceiling"
    return (f"Conflicting inputs · {len(conflict['groups'])} · minimum job differences · {conflict['minimum']}\n"
            f"For {first['purpose']} jobs {args}, {examples}.")


def draft(report):
    """Generate a proposed source edit from fixed templates and validated policy data only."""
    import runner_time

    policy, summary = report["policy"], report["summary"]
    if policy["keepJobs"]:
        raise ValueError(explain(conflicts(report)) + " Try diff --by-purpose to review a broader exception.")
    if summary["unexpected"] or summary["violations"] or not summary["intended"]:
        raise ValueError("draft a change only after reviewing at least one intended change and resolving surprises")
    raw = runner_time.__loader__.get_data(runner_time.__file__)
    if digest(raw) != "84901d6e725bc3d620c2f3b41c333072965251ae0d339c5ac07e09bdc4563aa9":
        raise ValueError("draft from the original reader before editing the runner rule")
    return edit(raw, policy)


def budget_call(policy):
    return (f"rules.job_limit(estimate, resources, ceiling, multiplier={policy['multiplier']!r}, "
            f"floor={policy['floor']!r})")


def edit(raw, policy, minimums=None):
    """Fill one fixed slot of a trusted template. Guard values are validated numbers and known purposes."""
    engine.check_policy(policy, set())
    if scope(policy) == "warning":
        call = "rules.warn(ratio)"
        new = f"rules.warn(ratio, threshold={policy['warning']!r})"
    else:
        call = "rules.job_limit(estimate, resources, ceiling)"
        new = budget_call(policy)
    keep = policy["keep"]
    guards = []
    if keep:
        guards.append(f"purpose == {keep[0]!r}" if len(keep) == 1 else f"purpose in {tuple(keep)!r}")
    for purpose, limit in sorted((minimums or {}).items()):
        if purpose not in engine.PURPOSES or not engine.number(limit):
            raise ValueError("invalid estimate exception")
        guards.append(f"purpose == {purpose!r} and estimate >= {limit!r}")
    prefix = "".join(f"if {guard}:\n        return {call}\n    " for guard in guards)
    return raw.replace(f"return {call}".encode(), f"{prefix}return {new}".encode())


def describe(result):
    s = result["summary"]
    print(f"Implementation · {result['kind']} · {s['matched']:,} matched · {s['differences']:,} differed · "
          f"{s['unknown']:,} unassessed · {s['violations']} limit violations")
    print(f"Compared {s['budgets']:,} job budgets and {s['warnings']:,} warnings on the available evidence.")
    if s["unasked"] or s["unaskedControls"]:
        print(f"Missing exact input types for {s['unasked']:,} jobs and {s['unaskedControls']} generated checks. "
              "Request fresh answers for a complete comparison.")
    if s["withheldWarnings"]:
        print(f"Withheld {s['withheldWarnings']:,} warning comparisons behind different or unconfirmed limits.")
    if s["uncheckedSteps"]:
        print(f"Withheld {s['uncheckedSteps']:,} step comparisons behind different job limits.")
    if s["linked"]:
        print(f"Inbox flags differing from the proposal · {s['flags']:,} of {s['linked']:,} compared")
    if result["differences"]:
        print("First implementation difference ·", encode(result["differences"][0]).decode())
    print(f"Generated checks · {len(result['controls'])} of {s['generated']} differed")
    if result["controls"]:
        print("First generated difference ·", encode(result["controls"][0]).decode())
    source = ("Locally computed" if result["locallyComputed"] else
              "Witnessed" if result.get("witnessed") else "Unsigned")
    print(source, "answers ·", result["answersSha256"])
    print("Reported runner rule ·", result["code"]["choices"])
    print("Reported time functions ·", result["code"]["rules"])
