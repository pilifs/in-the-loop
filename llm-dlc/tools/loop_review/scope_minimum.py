"""Find the least number of changed requests among exact purpose-and-estimate rules."""
from collections import Counter, defaultdict
from functools import cache

from . import native, path_graph, stall_fit

SCHEMA = "factory-question-scope/v2"
OBJECTIVES = ("questions", "stalls")


def cover(choices, weights, *, extra=None, outcomes=None, reach=None):
    """Select each group at most once. Every effect is charged once per domain."""
    if not native.library():
        return _portable(choices, weights, extra=extra, outcomes=outcomes, reach=reach)
    groups = [[i, weights[i], sorted(targets), sorted(outcomes[i]) if outcomes else [],
               sorted(extra[i]) if extra else [], sorted(reach[i]) if reach else []]
              for i, targets in choices.items() if targets]
    if not groups:
        return ()
    result = native.query({"Cover": groups})
    if result.get("Err") == "Budget":
        raise ValueError("minimum search exceeded 100,000 branches, narrow the question target")
    if "Err" in result:
        raise ValueError("minimum search exceeded its working space, narrow the question target")
    return tuple(result["Ok"])


def _portable(choices, weights, *, extra=None, outcomes=None, reach=None):
    """Minimum weight set cover. Costs add because the job groups are disjoint.

    Branch on a question with the fewest alternatives. Every solution needs
    one of them. Memoize the residual question set, and break equal costs by
    fewer guards then ascending group indices. For an expansion, minimize
    the union of additional questions before counting jobs. Overlapping
    groups pay once for the same additional question. When supplied, the
    union of affected primary outcomes takes precedence over both costs.
    For a plan scored on unsupported questions, break ties on all affected
    paths (including recovered and out-of-scope questions) before job cost.
    """
    providers = defaultdict(list)
    for i, questions in choices.items():
        for q in questions:
            providers[q].append(i)
    if not providers:
        return ()
    # Order the bits once, so the lowest remaining bit always gives the pivot.
    pivots = sorted(providers, key=lambda q: (len(providers[q]), q))
    bits = {q: i for i, q in enumerate(pivots)}
    masks = {i: sum(1 << bits[q] for q in questions) for i, questions in choices.items()}
    add = {i: sum(1 << q for q in extra[i]) if extra else 0 for i in choices}
    affected = {i: sum(1 << j for j in outcomes[i]) if outcomes else 0 for i in choices}
    paths = {i: sum(1 << q for q in reach[i]) if reach else 0 for i in choices}
    budget = 100_000

    @cache
    def solve(left, outside, lost, reached):
        nonlocal budget
        if not left:
            return lost.bit_count(), outside.bit_count(), reached.bit_count(), 0, 0, ()
        pivot = pivots[(left & -left).bit_length() - 1]
        best = None
        for i in providers[pivot]:
            budget -= 1
            if budget < 0:
                raise ValueError("minimum search exceeded 100,000 branches, narrow the question target")
            primary, spill, total, cost, count, tail = solve(
                left & ~masks[i], outside | add[i], lost | affected[i], reached | paths[i])
            option = primary, spill, total, cost + weights[i], count + 1, tuple(sorted((i, *tail)))
            if best is None or option < best:
                best = option
        return best

    try:
        return solve((1 << len(pivots)) - 1, 0, 0, 0)[-1]
    except RecursionError:
        raise ValueError("too many dependent choices to certify a minimum, narrow the question target") from None
    finally:
        solve.cache_clear()


def _eligible(scope, nodes, ordered, wide, passes, failures):
    _, protected = path_graph.required(nodes, ordered, [dict(needs=passes)])
    users = scope["users"]
    fixed = {k for k in users if k.startswith("phase/")}
    reached = {q for k in fixed for q in users[k]}
    eligible = {}
    costs = {}
    mandatory = set()
    wide_groups = []
    groups = scope["groups"]
    for i, group in enumerate(groups):
        if group["estimate"] not in wide.bands.get(group["purpose"], ()):
            continue
        wide_groups.append(i)
        jobs = group["jobs"]
        if protected.isdisjoint(jobs):
            eligible[i] = {q for key in jobs for q in users[key]}
            costs[i] = len(jobs)
            if not failures.isdisjoint(jobs):
                mandatory.add(i)
    return reached, eligible, costs, mandatory, wide_groups, fixed & protected


def expansion(scope, nodes, ordered, wide):
    """Consider all eligible estimates, even those reaching questions outside the request."""
    minimum = scope["minimum"]
    failures = set(minimum["failures"])
    reached, eligible, costs, mandatory, _, conflict = _eligible(
        scope, nodes, ordered, wide, minimum["passes"], failures)
    target = set(scope["target"])
    missing = target.difference(reached, *eligible.values())
    jobs = {k for i in mandatory for k in scope["groups"][i]["jobs"]}
    if conflict or missing or failures - jobs:
        return dict(unreachable=sorted(missing), missingWindows=sorted(failures - jobs), conflicts=sorted(conflict))

    for i in mandatory:
        reached.update(eligible[i])
    need = target - reached
    choices = {i: hits & need for i, hits in eligible.items() if not hits.isdisjoint(need)}
    extra = {i: eligible[i] - target - reached for i in choices}
    selected = mandatory.union(cover(choices, costs, extra=extra))
    for i in selected:
        reached.update(eligible[i])
    return dict(added=sorted(reached - target), jobs=sum(costs[i] for i in selected),
                request=dict(target=sorted(reached), minimize=minimum["objective"]))


def select(scope, nodes, ordered, original, wide, objective, *, clocks=None):
    """Keep phase edits fixed. Protect exposed passes and all their known inputs.

    Each required failed job belongs to exactly one estimate group. Force
    those groups, then solve only for questions still needing a cause. When
    infeasible, show the best reachable subset and let forward replay name
    every missed target or unavoidable conflict.
    """
    if objective not in OBJECTIVES:
        raise ValueError("unknown minimum objective")
    _, windows, at_risk, _ = clocks if clocks is not None else stall_fit.clocks(original)
    passes = ["job/" + k for k in at_risk]
    failures = {"job/" + k for k in windows} if objective == "stalls" else set()
    if objective == "stalls" and not failures:
        raise ValueError("no failed job has room for a full stall window in this proposal")
    reached, eligible, costs, mandatory, wide_groups, conflict = _eligible(
        scope, nodes, ordered, wide, passes, failures)
    groups = scope["groups"]
    need = set(scope["target"]) - reached
    for i in mandatory:
        need.difference_update(eligible[i])
    choices = {i: hits & need for i, hits in eligible.items() if not hits.isdisjoint(need)}
    selected = sorted(mandatory.union(cover(choices, costs)))
    counts = Counter(q for i in selected for q in eligible[i])
    guards = []
    bands = {}
    retained = set()
    for i in selected:
        group = groups[i]
        bands.setdefault(group["purpose"], []).append(group["estimate"])
        unique = sorted(q for q in eligible[i] - reached if counts[q] == 1)
        required = sorted(failures.intersection(group["jobs"]))
        if not unique and not required:
            raise ValueError("redundant estimate in minimum")
        guards.append(dict(group=i, questions=unique, failures=required))
        retained.update(required)
    exact = (reached.union(counts) == set(scope["target"]) and retained == failures and not conflict)
    scope["minimum"] = dict(objective=objective, passes=passes, failures=sorted(failures), guards=guards, exact=exact,
                            wideGroups=wide_groups, wideJobs=sum(len(groups[i]["jobs"]) for i in wide_groups),
                            jobs=sum(costs[i] for i in selected))
    return bands


def protection(minimum, choice, time):
    """Check the actual step clocks and the forward dependency walk independently of selection."""
    _, failed, passed, _ = stall_fit.clocks(time)
    exposed = set(minimum["passes"]).intersection(choice["blocked"])
    exposed.update("job/" + k for k in passed)
    target = set(minimum["failures"])
    retained = target.intersection("job/" + k for k in failed)
    return dict(exposed=sorted(exposed), retained=sorted(retained), missed=sorted(target - retained))


def failed(choice):
    check = choice.get("protection")
    return bool(check and (check["exposed"] or check["missed"]))


def describe(scope, choices):
    result = scope["minimum"]
    label = "Minimum" if result["exact"] else "Partial selection · constraints conflict"
    print(f"{label} · {result['jobs']} of {result['wideJobs']} compatible requests · "
          f"protect {len(result['passes'])} exposed passes and their inputs")
    for item in result["guards"]:
        group = scope["groups"][item["group"]]
        print(f"  {group['purpose']} · {group['estimate']:g} s · {len(group['jobs'])} requests · "
              f"removing this loses {len(item['questions'])} targets and {len(item['failures'])} required windows")
    for key, choice in choices.items():
        check = choice["protection"]
        print(f"{key} · {len(check['exposed'])} passes exposed · "
              f"{len(check['retained'])}/{len(result['failures'])} required failure windows retained")
        if check["exposed"]:
            print("  First exposed pass ·", check["exposed"][0])
        if check["missed"]:
            print("  First missed window ·", check["missed"][0])
