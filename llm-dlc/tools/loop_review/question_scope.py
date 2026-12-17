"""Select which published questions to reopen and keep every compatible budget change."""
from collections import defaultdict

from . import digest, encode, engine, implementation, path_graph, scope_minimum, stall_fit
from .dependencies import Selection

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


class Choices:
    """Bind the eligibility of the original proposal once, before choosing a target."""

    def __init__(self, scope, *, reference=False, count=None):
        self.users = users = scope["users"]
        self.fixed = sorted({i for k in users if k.startswith("phase/") for i in users[k]})
        self.jobs = {k for k in users if k.startswith("job/")}
        outside = set(scope["surprises"])
        eligible = sorted(self.jobs - outside)
        self.groups = [g for g in scope["groups"] if not g["protected"] and outside.isdisjoint(g["jobs"])]
        self.members = dict(scoped=[[k] for k in eligible], rule=[g["jobs"] for g in self.groups])
        self._plans = {}
        self.reference = reference
        self.count = len(scope["baseline"]) if count is None else count

    def plan(self, mode):
        if mode not in self._plans:
            effects = [(len(keys), sorted({i for k in keys for i in self.users[k]})) for keys in self.members[mode]]
            self._plans[mode] = Selection(self.count, self.fixed, effects, self.reference)
        return self._plans[mode]

    def narrow(self, target, policy):
        by_id = self.members["scoped"]
        kept = {by_id[i][0] for i in self.plan("scoped").within(target)}
        restore = self.jobs - kept
        scoped = dict(policy, keepJobs=sorted(set(policy["keepJobs"]) | {k[4:] for k in restore}))
        estimates = {}
        for i in self.plan("rule").within(target):
            group = self.groups[i]
            estimates.setdefault(group["purpose"], []).append(group["estimate"])
        return scoped, ExactRule(dict(policy, keepJobs=[]), estimates)

    def cases(self, questions):
        cases, targets = {}, defaultdict(list)
        parts = []
        for i, q in enumerate(questions):
            case = q["case"]
            parts.append(cases.setdefault(case, len(cases)))
            targets[case].append(i)
        individual, grouped = (self.plan(mode).isolated(parts) for mode in ("scoped", "rule"))
        return [dict(case=case, target=targets[case], scoped=individual[i], rule=grouped[i])
                for case, i in cases.items()]


def cases(questions, scope):
    return Choices(scope, count=len(questions)).cases(questions)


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
    users = ordered.projection.consumers(changed)
    return dict(target=target, users=users, groups=_groups(report["nodes"], original),
                baseline=ordered.compare({})["states"],
                crossings=["job/" + r["id"] for r in original["rows"] if any(s["crossed"] for s in r["steps"])],
                surprises=["job/" + r["id"] for r in original["rows"] if r["outcome"] == "unexpected"])


def narrow(scope, policy):
    # Earlier scripts supplied just the known links and target positions.
    last = max((i for users in scope["users"].values() for i in users), default=-1)
    count = 1 + max(last, max(scope["target"], default=-1))
    return Choices(scope, count=count).narrow(scope["target"], policy)


def _proposal(report, selected, target, preview):
    return dict(schema=SCHEMA, historySha256=report["historySha256"],
                evidenceSha256=report["evidenceSha256"], intent=report["intent"],
                branch=report["branch"], target=target, selected=selected, preview=preview)


def tradeoffs(study, mode, *, choices=None):
    """Price each distinct blocked observation once. Check every choice by forward propagation."""
    from fractions import Fraction

    if mode not in OPTIONS[1:]:
        raise ValueError("choose scoped or rule for a question comparison")
    report = study.start
    if choices is None:
        choices = Choices(index(report, study.ordered, study.original, []))
    plan = choices.plan(mode)
    schedule = plan.tradeoffs()
    members = choices.members[mode]
    jobs = {k for keys in members for k in keys}
    crossings = {"job/" + row["id"] for row in study.original["rows"] if any(s["crossed"] for s in row["steps"])}
    passes = {k for k in crossings if report["nodes"][k]["status"] == "passed"}
    target = set(schedule["reached"])
    rows, previous = [], 0
    for number, step in enumerate([*schedule["steps"], None], 1):
        # The backward index defined the optimization. Check the whole
        # output inventory in the opposite direction, including fixed edits.
        _, result = study.ordered.projection.trial(jobs.union(study.launches))
        blocked = [i for i, state in enumerate(result["states"]) if state == "B"]
        if blocked != sorted(target):
            raise ValueError("priced selection differs from forward replay")
        summary = path_graph.question_counts(report, result)
        saved = _proposal(report, mode, blocked, dict(jobs=len(jobs), blocked=blocked))
        restored = step["restored"] if step else []
        through = Fraction(step["benefit"], len(restored)) if step and restored else None
        rows.append(dict(number=number, through=str(through) if through else None, restoreAfter=restored,
                         jobs=len(jobs), changesSha256=digest(encode(sorted(jobs))),
                         crossings=len(jobs & crossings), crossingPasses=len(jobs & passes),
                         questions=summary, scopeSha256=digest(encode(saved))))
        if step:
            removed = {k for i in step["groups"] for k in members[i]}
            if (not through or through <= previous or len(removed) != step["benefit"]
                    or not removed <= jobs or not target.issuperset(restored)):
                raise ValueError("invalid withdrawal in question comparison")
            previous = through
            jobs -= removed
            target.difference_update(restored)
    if sorted(target) != choices.fixed:
        raise ValueError("price schedule changed a fixed consequence")
    counts = study.original["summary"]
    doc = dict(schema="factory-question-prices/v1", revision=report["revision"], selected=mode,
               historySha256=study.sha, evidenceSha256=report["evidenceSha256"],
               intentSha256=digest(encode(report["intent"])), branchSha256=digest(encode(report["branch"])),
               coverage=dict(total=counts["total"], plans=counts["plans"], sourceGaps=counts["sourceGaps"],
                             violations=counts["violations"], proposed=counts["open"], linkedQuestions=len(report["questions"]),
                             questions=report["questionsTotal"]), fixed=choices.fixed, reached=schedule["reached"], choices=rows)
    return dict(doc, sweepSha256=digest(encode(doc)))


def open_choice(study, prices, number):
    """Return an ordinary v1 scope and draft only after checking every changed request identity."""
    if type(number) is not int or not 1 <= number <= len(prices["choices"]):
        raise ValueError("select a choice within the question comparison")
    row = prices["choices"][number - 1]
    target = set(prices["reached"])
    for previous in prices["choices"][:number - 1]:
        target.difference_update(previous["restoreAfter"])
    mode = prices["selected"]
    report, rule = study.select(saved=None, target=sorted(target), selected=mode)
    choice = report["choices"][mode]
    changed = sorted(k for k in choice["changed"] if k.startswith("job/"))
    summary = choice["summary"]
    if (digest(encode(report["scope"]["proposal"])) != row["scopeSha256"]
            or digest(encode(changed)) != row["changesSha256"] or encode(len(changed)) != encode(row["jobs"])
            or any(encode(summary[key]) != encode(row[key]) for key in ("questions", "crossings", "crossingPasses"))
            or summary["unexpected"] or summary["violations"]):
        raise ValueError("selected scope differs from full review")
    return report, rule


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
            scope["proposal"] = _proposal(report, key, scope["target"], preview)
            if minimum := scope.get("minimum"):
                exact = not scope_minimum.failed(choice) and scope["target"] == preview["blocked"]
                if (key != "rule" or minimum["exact"] != exact or minimum["jobs"] != preview["jobs"]):
                    raise ValueError("minimum selection differs from forward replay")
                scope["proposal"].update(schema=scope_minimum.SCHEMA, objective=minimum["objective"],
                                         exact=exact, draftSha256=scope["draftSha256"])
    if saved is not None and encode(scope["proposal"]) != encode(saved):
        raise ValueError("question scope or preview differs from replay")


def rules(scope, nodes, ordered, original, objective, *, clocks=None, choices=None):
    by_job, wide = (choices or Choices(scope)).narrow(scope["target"], original["policy"])
    rule = wide
    if objective is not None:
        bands = scope_minimum.select(scope, nodes, ordered, original, wide, objective, clocks=clocks)
        rule = ExactRule(wide.policy, bands)
    scope["draftSha256"] = digest(rule.source())
    return by_job, wide, rule


def alternatives(report, ordered, original, target, replay, *, only_rule=False, objective=None):
    report["schema"] = "factory-scoped-paths/v1"
    scope = report["scope"] = index(report, ordered, original, target)
    choices = Choices(scope, reference=ordered.projection.table is None)
    policy, wide, rule = rules(scope, report["nodes"], ordered, original, objective, choices=choices)

    def apply(proposal):
        time, receipt = replay(proposal.projection(original), receipt=not only_rule)
        return proposal.check(time), receipt

    options = {}
    if objective is not None:
        report["schema"] = "factory-scoped-paths/v2"
        if not only_rule:
            options["wide"] = apply(wide)
    else:
        scope["cases"] = choices.cases(report["questions"])
        if not only_rule:
            options["scoped"] = replay(policy) if policy != original["policy"] else (original, report["intent"])
    options["rule"] = apply(rule)
    return rule, options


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
