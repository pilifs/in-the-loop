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


def decide(rule, visible, gaps):
    """Replaceable Python policy. Visible maps IDs to cited values, gaps to explanations."""
    if not visible and not gaps:
        return dict(state="incomplete", reason="no observations")
    if rule["type"] == "all":
        if not gaps:
            return dict(state="covered", reason=None)
        key = next(iter(gaps))
        reason = rule.get("missing", "{id}").replace("{id}", key)
        if "missing" not in rule:
            reason += " · " + gaps[key]
        return dict(state="incomplete", reason=reason)

    minimum = rule["minimum"]
    if rule["type"] == "agreement":
        origins = {item["origin"] for item in visible.values()}
        values = {encode(item["value"]): item["value"] for item in visible.values()}
        if len(values) > 1:
            return dict(state="unresolved", reason="conflicting observations")
        if len(origins) < minimum:
            noun = "source" if len(origins) == 1 else "sources"
            return dict(state="unresolved", reason=f"{len(origins)} independent {noun}, need {minimum}")
        return dict(state="determined", value=deepcopy(next(iter(values.values()))), reason=None)

    # All completions fall between the two extremes. No recorded outcome is an input.
    first, other = rule["outcomes"]
    count = sum(item["value"] == rule["choices"][0] for item in visible.values())
    if count < minimum <= count + len(gaps):
        return dict(state="unresolved", possible=sorted((first, other)), reason="both outcomes remain possible")
    value = first if count >= minimum else other
    return dict(state="determined", value=value, possible=[value], reason=None)


class Study:
    """Index one checked cutoff. Repeated trials touch only users of the hidden ID."""
    def __init__(self, ledger, spec):
        validate(spec)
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
                elif rule["type"] == "agreement" and not _name(item.get("origin")):
                    self._gaps[key] = "unidentified source"
                else:
                    self._evidence[key] = item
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
        """Yield (withdrawn ID, affected case rows), always starting from the original."""
        for item, users in self._users.items():
            if item in self._available:
                yield item, {key: self._case(key, {item}, policy) for key in users}

    def answer(self, *, without=(), policy=None, implementation=None):
        """Custom code runs only on a caller's explicit request. Its identity is self-reported."""
        require(implementation is None or (policy is not None and isinstance(implementation, bytes)),
                "supply the implementation bytes only alongside a custom policy")
        require(isinstance(without, (tuple, list)), "expected an array of IDs to withhold")
        without = list(without)
        _ids(without, "without")
        hidden = set(without)
        require(hidden <= self._available, "can only withhold evidence IDs present in this inventory")
        cases = {k: self._case(k, hidden, policy) for k in self._groups}
        view = dict(base=self._revision, without=without, kind="hypothetical" if hidden else "recorded")
        return dict(view=view, view_sha256=pin(encode(view)), roster=list(cases), cases=cases,
                    counts=dict(Counter(c["state"] for c in cases.values())),
                    citations={k: deepcopy(v) for k, v in self._evidence.items() if k not in hidden},
                    example_order=self._spec["examples"].copy(), assumptions=self._spec["assumptions"],
                    policy_sha256=pin(encode(self._spec)), group=self._spec["group"], rule=deepcopy(self._spec["rule"]),
                    custom_sha256=pin(implementation) if implementation is not None else None,
                    calculation="custom, unchecked" if policy is not None else "declared")


def compare(left, right):
    """Compare support answers by stable case ID. Matching counts alone prove nothing."""
    same = dict(inventory=left["view"]["base"] == right["view"]["base"],
                withdrawal=left["view"]["without"] == right["view"]["without"],
                population=left["roster"] == right["roster"],
                question=left["policy_sha256"] == right["policy_sha256"])
    a, b = left["cases"], right["cases"]
    added = [k for k in right["roster"] if k not in a]
    removed = [k for k in left["roster"] if k not in b]
    gained, lost, changed, unchanged, details = [], [], [], [], {}
    supported = {"covered", "determined"}
    evidence = {}
    for before, after in ((left, right), (right, left)):
        for k, item in before["citations"].items():
            if k not in evidence and encode(item) != encode(after["citations"].get(k)):
                evidence[k] = [left["citations"].get(k), right["citations"].get(k)]
    for k in [*left["roster"], *added]:
        x, y = a.get(k), b.get(k)
        if x and y:
            if (x["state"] in supported) != (y["state"] in supported):
                (gained if y["state"] in supported else lost).append(k)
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
    return dict(same=same, sizes=[len(a), len(b)], added=added, removed=removed,
                gained=gained, lost=lost, changed=changed, unchanged=unchanged,
                details=details, evidence=evidence, views=[left["view"], right["view"]])
