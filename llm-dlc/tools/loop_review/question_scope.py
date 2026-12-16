"""Select which published questions to reopen and keep every compatible budget change."""
from collections import defaultdict

from . import digest, encode, engine, files, implementation, path_graph, scope_minimum, stall_fit

SCHEMA = "factory-question-scope/v1"
OPTIONS = ("original", "scoped", "rule")


class ExactRule(stall_fit.EstimateRule):
    """Never interpolate between observed estimates."""

    def validate(self, values):
        if not values or values != sorted(set(values)):
            raise ValueError("expected distinct, ordered estimates")

    def includes(self, values, estimate):
        return estimate in values

    def condition(self, values):
        return f"estimate == {values[0]!r}" if len(values) == 1 else f"estimate in {tuple(values)!r}"


def select(questions, selectors):
    """Resolve short selectors once. The saved scope binds positions to this exact input inventory."""
    return selectors_for(questions)(selectors)


def selectors_for(questions):
    """Compile the names once for a fixed ordered question inventory."""
    matches = defaultdict(set)
    for i, q in enumerate(questions):
        parts = q["case"].split("/")
        if len(parts) < 5 or not all(parts[2:5]):
            raise ValueError("invalid question case path")
        pr = "/".join(parts[2:4]) + "#" + parts[4]
        case = pr + "@" + (q["case"].partition("/assessments/")[2] or "-")
        for key in (pr, case):
            matches[key].add(i)
            matches[key + ":" + q["id"]].add(i)

    def resolve(selectors):
        if selectors == ["none"]:
            return []
        selected = set()
        for key in selectors:
            found = matches.get(key)
            if not found:
                raise ValueError(f"no linked question for {key}")
            if "@" in key.partition(":")[0] and len({questions[i]["case"] for i in found}) > 1:
                raise ValueError(f"multiple revision pairs for {key}, use the review page to select individual questions")
            if ":" in key and len(found) != 1:
                raise ValueError(f"ambiguous question for {key}, qualify the assessment with @NAME or @-")
            selected.update(found)
        return sorted(selected)

    return resolve


def consumers(nodes, ordered, questions, changed):
    """Every downstream question, including paths through a second, shadowed change."""
    return ordered.consumers(changed, questions)


def cases(questions, scope):
    """Check every assessment in one pass. A group spanning cases helps no single-case proposal."""
    targets = defaultdict(list)
    for i, q in enumerate(questions):
        targets[q["case"]].append(i)
    users = scope["users"]
    fixed = {i for key, indices in users.items() if key.startswith("phase/") for i in indices}
    outside = set(scope["surprises"])

    def isolated(sets):
        reachable = set(fixed)
        for indices in sets:
            if indices and len({questions[i]["case"] for i in indices}) == 1:
                reachable.update(indices)
        return {case for case, indices in targets.items()
                if fixed.issubset(indices) and reachable.issuperset(indices)}

    individual = isolated(indices for k, indices in users.items() if k.startswith("job/") and k not in outside)
    grouped = isolated({i for key in g["jobs"] for i in users[key]} for g in scope["groups"]
                       if not g["protected"] and outside.isdisjoint(g["jobs"]))
    return [dict(case=case, target=indices, scoped=case in individual, rule=case in grouped)
            for case, indices in targets.items()]


def _groups(nodes, original):
    policy = original["policy"]
    exceptions = set(policy["keepJobs"])
    groups = {}
    for row in original["rows"]:
        key, fact = "job/" + row["id"], row["evidence"]
        nodes[key]["estimate"] = fact.get("estimate")
        if not row["open"]:
            if row["id"] not in exceptions or row["purpose"] in policy["keep"]:
                continue
            if row["planGap"]:
                raise ValueError("cannot generalize an unassessed job exception for " + row["id"])
            if engine.limit(fact, policy) == fact["timeout"]:
                continue
        # Numeric equality here is intentional. Both kinds of number match the same Python guard.
        group = row["purpose"], fact["estimate"]
        entry = groups.setdefault(group, dict(purpose=group[0], estimate=group[1], jobs=[], protected=[], calls=set()))
        entry["calls"].add(encode(implementation.budget_input(fact)).decode())
        entry["jobs" if row["open"] else "protected"].append(key)
    return [dict(g, calls=sorted(g["calls"])) for _, g in sorted(groups.items()) if g["jobs"]]


def index(report, ordered, original, target):
    questions = report["questions"]
    if (not isinstance(target, list) or any(type(i) is not int or not 0 <= i < len(questions) for i in target)
            or target != sorted(set(target)) or report["selected"] not in OPTIONS):
        raise ValueError("invalid question scope")
    if implementation.scope(original["policy"]) != "budget" or not original["summary"]["open"]:
        raise ValueError("question scope requires a budget proposal with changed worker requests")
    changed = report["choices"]["original"]["changed"]
    users = consumers(report["nodes"], ordered, questions, changed)
    return dict(target=target, users=users, groups=_groups(report["nodes"], original),
                baseline=path_graph.consequences(report, ordered, {})["states"],
                crossings=["job/" + r["id"] for r in original["rows"] if any(s["crossed"] for s in r["steps"])],
                surprises=["job/" + r["id"] for r in original["rows"] if r["outcome"] == "unexpected"])


def narrow(scope, policy):
    """A change can stay iff every affected question is in scope. The fork stays fixed in all choices."""
    target = set(scope["target"])
    restore = {key for key, users in scope["users"].items() if key.startswith("job/") and not target.issuperset(users)}
    restore.update(scope["surprises"])
    estimates = {}
    for group in scope["groups"]:
        if not group["protected"] and restore.isdisjoint(group["jobs"]):
            estimates.setdefault(group["purpose"], []).append(group["estimate"])
    scoped = dict(policy, keepJobs=sorted(set(policy["keepJobs"]) | {k[4:] for k in restore}))
    return scoped, ExactRule(dict(policy, keepJobs=[]), estimates)


def classify(choice, target):
    blocked = [i for i, state in enumerate(choice["states"]) if state == "blocked"]
    choice["scope"] = dict(intended=sorted(set(target).intersection(blocked)),
                           unexpected=sorted(set(blocked).difference(target)),
                           missed=sorted(set(target).difference(blocked)))
    return dict(jobs=choice["summary"]["jobs"]["changed"], blocked=blocked)


def bind(report, saved):
    scope = report["scope"]
    for key, choice in report["choices"].items():
        preview = classify(choice, scope["target"])
        # Cross-check the reverse index against independent forward replay of each time policy.
        reached = {i for change in choice["changed"] for i in scope["users"][change]}
        if preview["blocked"] != sorted(reached):
            raise ValueError("question index differs from forward replay")
        if key == report["selected"]:
            scope["proposal"] = dict(schema=SCHEMA, historySha256=report["historySha256"],
                                     evidenceSha256=report["evidenceSha256"], intent=report["intent"],
                                     branch=report["branch"], target=scope["target"], selected=key, preview=preview)
            if minimum := scope.get("minimum"):
                exact = not scope_minimum.failed(choice) and scope["target"] == preview["blocked"]
                if (key != "rule" or minimum["exact"] != exact or minimum["jobs"] != preview["jobs"]):
                    raise ValueError("minimum selection differs from forward replay")
                scope["proposal"].update(schema=scope_minimum.SCHEMA, objective=minimum["objective"],
                                         exact=exact, draftSha256=scope["draftSha256"])
    if saved is not None and encode(scope["proposal"]) != encode(saved):
        raise ValueError("question scope or preview differs from replay")


def rules(scope, nodes, ordered, original, objective, *, clocks=None):
    by_job, wide = narrow(scope, original["policy"])
    rule = wide
    if objective is not None:
        bands = scope_minimum.select(scope, nodes, ordered, original, wide, objective, clocks=clocks)
        rule = ExactRule(wide.policy, bands)
    scope["draftSha256"] = digest(rule.source())
    return by_job, wide, rule


def alternatives(report, ordered, history, original, target, *, only_rule=False, objective=None):
    report["schema"] = "factory-scoped-paths/v1"
    scope = report["scope"] = index(report, ordered, original, target)
    policy, wide, rule = rules(scope, report["nodes"], ordered, original, objective)
    sha = report["historySha256"]
    if objective is not None:
        report["schema"] = "factory-scoped-paths/v2"
        options = {} if only_rule else {"wide": wide.project(history, sha, original)}
        options["rule"] = rule.project(history, sha, original, receipt=not only_rule)
        return rule, options
    scope["cases"] = cases(report["questions"], scope)
    if only_rule:
        return rule, {"rule": rule.project(history, sha, original, receipt=False)}
    scoped = files.review(history, sha, policy, original) if policy != original["policy"] else original
    return rule, {"scoped": scoped, "rule": rule.project(history, sha, original)}


def describe(report):
    scope = report["scope"]
    if "minimum" in scope:
        scope_minimum.describe(scope, report["choices"])
    else:
        cases = scope["cases"]
        print(f"Of {len(cases)} assessments, {sum(c['scoped'] for c in cases)} can reopen alone by job, "
              f"{sum(c['rule'] for c in cases)} by purpose and estimate")
    groups = scope["groups"]
    print(f"{len(groups)} estimate groups · {sum(len(g['calls']) for g in groups)} distinct runner inputs "
          "including conflicting exceptions")
    print(f"Exact target · {len(scope['target'])} linked questions · "
          f"{sum(scope['baseline'][i] == 'unknown' for i in scope['target'])} already lacked evidence")
    for name, choice in report["choices"].items():
        q = choice["scope"]
        print(f"{name} · {len(q['intended'])} intended · {len(q['unexpected'])} outside scope · {len(q['missed'])} missed")
    choice = report["choices"][report["selected"]]
    for field, label in (("unexpected", "First outside scope"), ("missed", "First missed target")):
        if indices := choice["scope"][field]:
            i = indices[0]
            q = report["questions"][i]
            print(f"{label} · {q['case']} · {q['id']}")
            if field != "missed" or report["kind"] == "source":
                continue
            # Find a concrete witness against each otherwise eligible way of reaching this question.
            groups = {key: g for g in scope["groups"] for key in g["jobs"]}
            target = set(scope["target"])
            for key, users in scope["users"].items():
                if i not in users or key not in groups:
                    continue
                if key in scope["surprises"]:
                    print(f"  {key} is outside the declared time policy")
                    continue
                group = groups[key]
                others = [key] if report["selected"] != "rule" else group["jobs"]
                if len(others) > 1:
                    print(f"  {group['purpose']} · {group['estimate']:g} s · {len(others)} requests move together")
                    if len(group["calls"]) == 1:
                        print("  Identical budget call ·", group["calls"][0])
                witness = next(((k, j) for k in others for j in scope["users"][k] if j not in target), None)
                if witness:
                    k, j = witness
                    other = report["questions"][j]
                    print(f"  Keeping {k} protects {other['case']} · {other['id']}")
                elif group["protected"]:
                    print("  Inherited exception ·", group["protected"][0])
    if report["selected"] == "rule":
        print("Proposed draft SHA-256", scope["draftSha256"])
