"""Resolve a focused request from reviewed claims. Only the normal test runner executes it."""
from collections import defaultdict

from build.checks import claim_strategy, escapes, quick_tests

__all__ = ["describe", "limits", "plan", "restrict", "timings"]

PREFIX = "ITL fixture selection "


def timings(groups, known, problems):
    for group in groups:
        for claim in group["claims"]:
            if "fixture" not in claim:
                continue
            for role, member in claim["members"].items():
                file, _, test = member["identity"].partition("::")
                samples = known.get(file, {}).get(test, [])
                damaged = problems.invalid.get(file, {})
                if problems.reason or damaged is None or test in damaged or (damaged and not known.get(file)):
                    status = "timing unavailable"
                elif len(samples) < quick_tests.TRIES:
                    status = "short history" if samples else "unmeasured"
                elif min(samples) > quick_tests.LIMIT:
                    status = "slow"
                else:
                    status = "quick"
                member.update(timing=status, samples=len(samples), minimum=min(samples, default=None))
                if role == "fixture" and status == "slow":
                    member["repair"] = True


def plan(root, doc, focus, known, problems):
    """Bind moved paths to their current inventory names before any test imports."""
    case, strategy, mode = focus
    if bool(case) == bool(strategy) or mode not in ("fixture", "real", "both"):
        raise ValueError("choose --case STRATEGY/ID or --strategy ID and --mode fixture, real or both")
    groups = claim_strategy.catalog(root, escapes.records(root), doc)
    index, _ = claim_strategy.fixture_index(groups)
    group = case.partition("/")[0] if case else strategy
    if group not in groups or case and case not in index:
        raise ValueError(f"unknown fixture selection {case or strategy}")
    timings([groups[group]], known, problems)
    cases, unpaired = [], set()
    for key, claim in index.items():
        if (case and key != case) or (strategy and key.partition("/")[0] != strategy):
            continue
        members = []
        unpaired.update(claim["unpairedGuards"])
        for role, member in claim["members"].items():
            members.append({**member, "role": role, "status": "selected" if mode in (role, "both") else "deferred"})
        cases.append(dict(case=key, claim=claim["claim"], boundary=claim["fixture"]["boundary"], members=members))
    if not cases:
        raise ValueError(f"no fixture pairs declared in {group}")
    return dict(strategy=group, mode=mode, cases=cases, unpairedGuards=sorted(unpaired),
                otherCaseGuards=index[case]["otherCaseGuards"] if case else [])


def selected(plan):
    return [m for case in plan["cases"] for m in case["members"] if m["status"] == "selected"]


def restrict(runs, plan):
    """The worker filters a normal module discovery. Never give it a wildcard or an empty list."""
    wanted = defaultdict(list)
    for entry in selected(plan):
        file, _, name = entry["identity"].partition("::")
        wanted[file].append(name)
    result = []
    for label, argv, env, cwd in runs:
        if label in wanted:
            names = wanted.pop(label)
            result.append((label, [*argv, "--exact"], {**env, "ITL_TESTS_ONLY": "\n".join(names)}, cwd))
    if wanted or not result:
        raise ValueError("requested tests outside this run's scope")
    return result


def describe(plan):
    yield f"Focused {plan['mode']} · {len(plan['cases'])} case(s) · no changed-series or replay coverage"
    if plan.get("launchBlocker"):
        yield "Agent launch would be refused · " + plan["launchBlocker"]
    elif plan.get("singleAttempt"):
        yield "Agent limit · one attempt, no retry"
    def issue(case):
        return any(m["status"] in ("incomplete", "failed", "error", "missing", "skipped", "filtered")
                   or len(m.get("attempts", [])) > 1 for m in case["members"])

    # Keep the stored order within each group. A late failure still belongs in the short answer.
    for case in sorted(plan["cases"], key=issue, reverse=True):
        yield f"{case['case']} · {case['boundary']}"
        yield f"  {case['claim']}"
        for m in case["members"]:
            history = " → ".join(a["status"] for a in m.get("attempts", ())) or m["status"]
            repair = " · repair costly fixture" if m.get("repair") else ""
            yield f"  {m['role']} · {history} · {m['tier']} · {m['timing']}{repair}  {m['identity']}"
    for guard in plan.get("otherCaseGuards", ()):
        yield f"Other case · deferred · {guard['case']}  {guard['selector']}"
    for guard in plan["unpairedGuards"]:
        yield f"Separate guard · deferred  {guard}"


def limits(root, runs, registered, plan, known, problems, *, quick_only, agent, preview):
    """A focused scope has no automatic suites or remeasurement draw."""
    members = selected(plan)
    slow = [m for m in members if m["timing"] == "slow"]
    # A focused subset might never accumulate three ordinary samples.
    unproven = [m for m in members if agent and m["role"] == "real" and m["timing"] != "quick"]
    if quick_only:
        stop = quick_tests.timing_stop(runs, registered, (), known, problems, root, (), (), whole=set())
        if not stop:
            stop = quick_tests.quick_only_stop(root, runs, registered, known, (), set(), named=True)
        if not stop and unproven:
            stop = (f"Quick tests stopped before launch · --quick-only · {unproven[0]['identity']}\n"
                    "An agent needs quick timing evidence for every real check.")
        if stop:
            for member in members:
                member["status"] = "filtered" if member in slow or member in unproven else "deferred"
            return stop
    uncertain = [m for m in members if m["timing"] in ("slow", "timing unavailable") or m in unproven]
    if agent and len(uncertain) == 1:
        plan["singleAttempt"] = True
    if agent and len(uncertain) > 1:
        reason = ("An agent may run only one named slower method once. Choose a single eligible case."
                  if len(slow) > 1 else
                  "Timing history is unavailable or too short. An agent may run only one such method once.")
        if preview:
            plan["launchBlocker"] = reason
        else:
            for member in members:
                member["status"] = "deferred"
            return reason
