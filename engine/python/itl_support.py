"""Evidence for a conclusion. No checkout discovery, imports or action dispatch.

Projectors write ordinary inference rows. A case names ordered groups of evidence
IDs. Only the selected group and visible evidence values enter a calculation.
"""
from collections import Counter
from copy import deepcopy
import re

from itl_inference import Ledger, encode, pin, require


def _name(x):
    return isinstance(x, str) and bool(x.strip())


def _ids(xs, label):
    require(isinstance(xs, list) and all(map(_name, xs)) and len(set(xs)) == len(xs),
            f"expected distinct IDs in {label}")


def validate(spec):
    fields = {"schema", "operation", "title", "input", "group", "rule", "examples", "assumptions"}
    require(isinstance(spec, dict) and set(spec) == fields and spec["schema"] == "itl-support/v1"
            and spec["operation"] == "support" and all(_name(spec[k]) for k in ("title", "group", "assumptions"))
            and isinstance(spec["input"], str) and re.fullmatch("[a-z][a-z0-9-]*", spec["input"]),
            "expected itl-support/v1 with title, input, group, rule, examples and assumptions")
    _ids(spec["examples"], "examples")
    rule = spec["rule"]
    require(isinstance(rule, dict), "expected a rule")
    if rule.get("type") == "all":
        require(set(rule) <= {"type", "missing"} and _name(rule.get("missing", "-")),
                "all accepts an optional missing reason")
        return
    require(type(rule.get("minimum")) is int and rule["minimum"] > 0, "expected a positive integer minimum")
    if rule.get("type") == "agreement":
        require(set(rule) == {"type", "minimum"}, "agreement accepts only minimum")
        return
    require(rule.get("type") == "threshold" and set(rule) == {"type", "choices", "outcomes", "minimum"},
            "choose all, agreement or threshold")
    for field in ("choices", "outcomes"):
        _ids(rule[field], field)
        require(len(rule[field]) == 2, f"expected two {field}")


class Projection:
    """Build an inventory from a trusted reader. The reader owns eligibility and time."""
    def __init__(self):
        self.ledger = Ledger()

    def evidence(self, key, source, value=None, *, gap=None, origin=None):
        require((value is None and _name(gap)) or (value is not None and gap is None),
                "supply a value or explain its absence")
        facts = {} if origin is None else {"origin": origin}
        if value is not None:
            facts["value"] = value
        return self.ledger.add(key, "evidence", source, facts=facts, gaps={"value": gap} if gap else {},
                               mode="gap" if gap else "external")

    def case(self, key, source, groups, *, excluded=None, **context):
        """Cite earlier observations in group order. Keep missing IDs in the plan."""
        require(isinstance(groups, dict) and all(map(_name, groups)), "expected named groups")
        links = []
        for group, ids in groups.items():
            _ids(ids, group)
            links.extend(("cites", item, group) for item in ids if item in self.ledger)
        return self.ledger.add(key, "case", source, mode="derived",
                               facts=dict(context, groups=groups, excluded=excluded or {}), links=links)


def _missing(rule, key, gap):
    reason = rule.get("missing", "{id}").replace("{id}", key)
    if "missing" not in rule:
        reason += " · " + gap
    return dict(state="incomplete", reason=reason)


def _agreement(minimum, origins, distinct, value):
    if distinct > 1:
        return dict(state="unresolved", reason="conflicting observations")
    if origins < minimum:
        noun = "source" if origins == 1 else "sources"
        return dict(state="unresolved", reason=f"{origins} independent {noun}, need {minimum}")
    return dict(state="determined", value=deepcopy(value), reason=None)


def _threshold(rule, count, missing):
    # All completions fall between the two extremes. No recorded outcome is an input.
    first, other = rule["outcomes"]
    if count < rule["minimum"] <= count + missing:
        return dict(state="unresolved", possible=sorted((first, other)), reason="both outcomes remain possible")
    value = first if count >= rule["minimum"] else other
    return dict(state="determined", value=value, possible=[value], reason=None)


def decide(rule, visible, gaps):
    """Replaceable Python policy. Visible maps IDs to cited values, gaps to explanations."""
    if not visible and not gaps:
        return dict(state="incomplete", reason="no observations")
    if rule["type"] == "all":
        if not gaps:
            return dict(state="covered", reason=None)
        key = next(iter(gaps))
        return _missing(rule, key, gaps[key])

    if rule["type"] == "agreement":
        # A legible contradiction still matters when its author is unknown.
        origins = {item["origin"] for item in visible.values() if _name(item.get("origin"))}
        values = {encode(item["value"]): item["value"] for item in visible.values()}
        return _agreement(rule["minimum"], len(origins), len(values), next(iter(values.values()), None))

    count = sum(item["value"] == rule["choices"][0] for item in visible.values())
    return _threshold(rule, count, len(gaps))


def _withdrawals(rule, case, evidence):
    """Compute all single omissions from counts shared across a case."""
    visible, gaps = case["visible"], case["gaps"]
    if not visible:
        return
    if rule["type"] == "all":
        # An earlier gap still supplies the first reason after a later record is hidden.
        earlier = None
        for item in case["inputs"]:
            if item in gaps:
                if earlier is None:
                    earlier = _missing(rule, item, gaps[item])
            else:
                yield item, earlier or _missing(rule, item, "withheld")
    elif rule["type"] == "threshold":
        yes = rule["choices"][0]
        count = sum(evidence[item]["value"] == yes for item in visible)
        for item in visible:
            remaining = count - (evidence[item]["value"] == yes)
            yield item, _threshold(rule, remaining, len(gaps) + 1)
    else:
        # Remove an origin or a value from the distinct count only at its last occurrence.
        # When agreement is possible any remaining observation is representative.
        origins = Counter()
        values = {}
        for item in visible:
            origin = evidence[item].get("origin")
            if _name(origin):
                origins[origin] += 1
            values[item] = encode(evidence[item]["value"])
        counts = Counter(values.values())
        for item in visible:
            origin = evidence[item].get("origin")
            independent = len(origins) - (_name(origin) and origins[origin] == 1)
            distinct = len(counts) - (counts[values[item]] == 1)
            other = visible[-1] if item == visible[0] else visible[0]
            value = evidence[other]["value"] if distinct == 1 else None
            yield item, _agreement(rule["minimum"], independent, distinct, value)


def _supported(case):
    return case["state"] in ("covered", "determined")


def _transition(before, after):
    if not _supported(before):
        return "gained" if _supported(after) else "unsupported"
    if not _supported(after):
        return "lost"
    return "retained" if encode(before.get("value")) == encode(after.get("value")) else "revised"


class Study:
    """Index one checked cutoff. Repeated trials touch only users of the hidden ID."""
    def __init__(self, ledger, spec, *, _legacy=False):
        validate(spec)
        self._legacy = _legacy
        self._spec = deepcopy(spec)
        self._revision = ledger.revision
        self._groups, self._sources, self._excluded = {}, {}, {}
        group = spec["group"]
        for key in ledger.ids("case"):
            row = ledger[key]
            facts = row["facts"]
            groups, excluded = facts.get("groups"), facts.get("excluded", {})
            require(row["mode"] in ("derived", "external") and isinstance(groups, dict)
                    and group in groups and isinstance(excluded, dict), f"missing group {group} at {key}")
            ids = groups[group]
            _ids(ids, key)
            if group in excluded:
                require(not ids and _name(excluded[group]), f"invalid exclusion at {key}")
                self._excluded[key] = excluded[group]
            self._groups[key] = ids
            self._sources[key] = row["source"]
        require(self._groups, "no case roster in this inventory")
        self._evidence, self._gaps, self._users = {}, {}, {}
        active = {key: ids for key, ids in self._groups.items() if ids}
        if active:
            watch = ledger.watch_requirements(kind="evidence", groups=active,
                                              modes=["external", "derived"], field="value")
            summary = watch.answer()
            self._gaps.update(dict.fromkeys(summary["absent"], "absent"))
            self._gaps.update(summary["unknown"])
            self._gaps.update(summary["excluded"])
            self._users = dict(watch.memberships())
            for key in summary["met"]:
                row = ledger[key]
                facts = row["facts"]
                item = dict(value=facts["value"], source=row["source"])
                if "origin" in facts:
                    item["origin"] = facts["origin"]
                if "sha256" in facts:
                    item["sha256"] = facts["sha256"]
                rule = spec["rule"]
                if rule["type"] == "threshold" and item["value"] not in rule["choices"]:
                    self._gaps[key] = "unrecognized choice"
                elif _legacy and rule["type"] == "agreement" and not _name(item.get("origin")):
                    self._gaps[key] = "unidentified source"
                else:
                    self._evidence[key] = item
        self._gap_sources = {key: ledger[key]["source"] for key in self._gaps if key in ledger}
        # A withdrawal may be irrelevant to this group but used under another policy.
        self._available = set(ledger.ids("evidence"))

    def _case(self, key, hidden, policy):
        inputs = self._groups[key]
        visible, gaps = {}, {}
        for item in inputs:
            if item in hidden:
                gaps[item] = "withheld"
            elif item in self._gaps:
                gaps[item] = self._gaps[item]
            else:
                visible[item] = self._evidence[item]
        if key in self._excluded:
            result = dict(state="excluded", reason=self._excluded[key])
        elif policy is None:
            result = decide(self._spec["rule"], visible, gaps)
        else:
            result = policy(deepcopy(self._spec["rule"]), deepcopy(visible), gaps.copy())
            require(isinstance(result, dict) and _name(result.get("state")) and "reason" in result,
                    "a policy must return a state and reason")
        return dict(result, source=self._sources[key], inputs=inputs.copy(), visible=list(visible), gaps=gaps)

    def trials(self, *, policy=None):
        """Withhold each visible input once. Each trial starts at the original cutoff."""
        for item, users in self._users.items():
            if item in self._evidence:
                yield item, {key: self._case(key, {item}, policy) for key in users}

    def _view(self, without):
        return dict(base=self._revision, without=without, kind="hypothetical" if without else "recorded")

    def _impact(self, baseline, policy):
        by_item, counts = {}, Counter()

        def record(key, item, after):
            change = _transition(baseline[key], after)
            counts[change] += 1
            verdict = {k: after[k] for k in ("state", "reason", "value", "possible") if k in after}
            by_item.setdefault(item, []).append(dict(case=key, change=change, **verdict))

        if policy is None:
            for key, before in baseline.items():
                for item, after in _withdrawals(self._spec["rule"], before, self._evidence):
                    record(key, item, after)
        else:
            # Preserve callback order and deliver every visible field on each invocation.
            for item, affected in self.trials(policy=policy):
                for key, after in affected.items():
                    record(key, item, after)
        trials = [dict(without=item, view_sha256=pin(encode(self._view([item]))), cases=rows)
                  for item, rows in by_item.items()]
        return dict(trials=trials, counts=dict(counts), memberships=sum(counts.values()))

    def answer(self, *, without=(), withdraw_each=False, policy=None, implementation=None):
        """Custom code runs only on a caller's explicit request. Its identity is self-reported."""
        require(implementation is None or (policy is not None and isinstance(implementation, bytes)),
                "supply the implementation bytes only alongside a custom policy")
        require(isinstance(without, (tuple, list)), "expected an array of IDs to withhold")
        without = list(without)
        _ids(without, "without")
        require(type(withdraw_each) is bool and not (withdraw_each and without),
                "choose either one withdrawal view or separate single withdrawals")
        hidden = set(without)
        require(hidden <= self._available, "can only withhold evidence IDs present in this inventory")
        cases = {k: self._case(k, hidden, policy) for k in self._groups}
        view = self._view(without)
        answer = dict(view=view, view_sha256=pin(encode(view)), roster=list(cases), cases=cases,
                      counts=dict(Counter(c["state"] for c in cases.values())),
                      citations={k: deepcopy(v) for k, v in self._evidence.items() if k not in hidden},
                      example_order=self._spec["examples"].copy(), assumptions=self._spec["assumptions"],
                      policy_sha256=pin(encode(self._spec)), group=self._spec["group"], rule=deepcopy(self._spec["rule"]),
                      custom_sha256=pin(implementation) if implementation is not None else None,
                      calculation="custom, unchecked" if policy is not None else "declared")
        if not self._legacy:
            answer["support_version"] = 2
            answer["gap_sources"] = {k: v for k, v in self._gap_sources.items() if k not in hidden}
        if withdraw_each:
            answer["impact"] = self._impact(cases, policy)
        return answer


def _joint_impact(left, right):
    """Align trials by record and case. An unused record has no effect on that reader."""
    if "impact" not in left or "impact" not in right:
        return dict(unavailable="run both questions with --withdraw-each")
    if left["view"] != right["view"] or left["roster"] != right["roster"]:
        return dict(unavailable="select the same inventory and roster for both questions")

    def index(answer):
        return {t["without"]: {r["case"]: r for r in t["cases"]} for t in answer["impact"]["trials"]}

    a, b = index(left), index(right)
    trials = []
    for item in dict.fromkeys([*a, *b]):
        x, y = a.get(item, {}), b.get(item, {})
        losses, last, gains = [], [], []
        for key in dict.fromkeys([*x, *y]):
            after = [x.get(key, left["cases"][key]), y.get(key, right["cases"][key])]
            if any(r.get("change") == "lost" for r in after):
                losses.append(key)
                if not any(map(_supported, after)):
                    last.append(key)
            if any(r.get("change") == "gained" for r in after):
                gains.append(key)
        trials.append(dict(without=item, lost_left=[k for k in x if x[k]["change"] == "lost"],
                           lost_right=[k for k in y if y[k]["change"] == "lost"],
                           lost_either=losses, lost_all=last, gained_either=gains))
    return dict(trials=trials)


def compare(left, right):
    """Compare support answers by stable case ID. Matching counts alone prove nothing."""
    same = dict(inventory=left["view"]["base"] == right["view"]["base"],
                withdrawal=left["view"]["without"] == right["view"]["without"],
                population=left["roster"] == right["roster"],
                reader=left.get("support_version", 1) == right.get("support_version", 1),
                question=left["policy_sha256"] == right["policy_sha256"])
    a, b = left["cases"], right["cases"]
    added = [k for k in right["roster"] if k not in a]
    removed = [k for k in left["roster"] if k not in b]
    gained, lost, changed, unchanged, details = [], [], [], [], {}
    both, neither = [], []
    def sources(answer):
        return {**answer["citations"], **{k: dict(source=v) for k, v in answer.get("gap_sources", {}).items()}}

    evidence = {}
    first, second = sources(left), sources(right)
    for k in dict.fromkeys([*first, *second]):
        if encode(first.get(k)) != encode(second.get(k)):
            evidence[k] = [first.get(k), second.get(k)]
    for k in [*left["roster"], *added]:
        x, y = a.get(k), b.get(k)
        if x and y:
            if _supported(x):
                (both if _supported(y) else lost).append(k)
            else:
                (gained if _supported(y) else neither).append(k)
            if encode([x["state"], x.get("value")]) != encode([y["state"], y.get("value")]):
                changed.append(k)
            else:
                unchanged.append(k)
            if encode(x) == encode(y) and not evidence.keys() & set(x["inputs"]):
                continue
        details[k] = dict(before=x, after=y)
    if left["calculation"] == right["calculation"] == "declared":
        # Python callers can compare semantics without claiming identical installed modules.
        same["implementation"] = None
    elif left["calculation"] != right["calculation"]:
        same["implementation"] = False
    else:
        same["implementation"] = (left["custom_sha256"] == right["custom_sha256"]
                                  if left["custom_sha256"] and right["custom_sha256"] else None)
    result = dict(same=same, sizes=[len(a), len(b)], added=added, removed=removed,
                  gained=gained, lost=lost, both=both, neither=neither, changed=changed, unchanged=unchanged,
                  details=details, evidence=evidence, views=[left["view"], right["view"]])
    if "impact" in left or "impact" in right:
        result["impact"] = _joint_impact(left, right)
    return result
