"""Evidence for a conclusion. No checkout discovery, imports or action dispatch.

Projectors write ordinary inference rows. A case names ordered groups of evidence
IDs. Only the selected group and visible evidence values enter a calculation.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import re

from itl_inference import RELATIONS, Ledger, encode, pin, require, same_value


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


_SCALARS = (str, int, float, bool, type(None))


def _own(item):
    """A copy of one citation that shares nothing with it. Most hold scalars alone and need no walk."""
    for value in item.values():
        if type(value) not in _SCALARS:
            return deepcopy(item)
    return dict(item)


def _agreement(minimum, origins, distinct, value):
    if distinct > 1:
        return dict(state="unresolved", reason="conflicting observations")
    if origins < minimum:
        noun = "source" if origins == 1 else "sources"
        return dict(state="unresolved", reason=f"{origins} independent {noun}, need {minimum}")
    return dict(state="determined", value=value if type(value) in _SCALARS else deepcopy(value), reason=None)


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


def _origin_withdrawals(rule, case, evidence, groups, owners):
    """Remove one origin per trial. Visit each requirement a bounded number of times."""
    visible, gaps = case["visible"], case["gaps"]
    if rule["type"] == "all":
        # Only the earliest new or original gap can supply the reason.
        positions = {item: i for i, item in enumerate(case["inputs"])}
        first = next(iter(gaps), None)
        for origin, items in groups.items():
            if first is not None and positions[first] < positions[items[0]]:
                yield origin, _missing(rule, first, gaps[first])
            else:
                yield origin, _missing(rule, items[0], "withheld")
    elif rule["type"] == "threshold":
        yes = rule["choices"][0]
        count = sum(evidence[item]["value"] == yes for item in visible)
        for origin, items in groups.items():
            lost = [item for item in items if item not in gaps]
            remaining = count - sum(evidence[item]["value"] == yes for item in lost)
            yield origin, _threshold(rule, remaining, len(gaps) + len(lost))
    else:
        # A value disappears only if this origin supplies every copy.
        # Unattributed values can still contradict a surviving source.
        values = {item: encode(evidence[item]["value"]) for item in visible}
        counts = Counter(values.values())
        origins = {owners[item] for item in visible if item in owners}
        for origin, items in groups.items():
            removed = Counter(values[item] for item in items if item in values)
            distinct = len(counts) - sum(counts[v] == n for v, n in removed.items())
            # Only one origin can require looking beyond the first visible item.
            value = None
            if distinct == 1:
                other = next(item for item in visible if owners.get(item) != origin)
                value = evidence[other]["value"]
            yield origin, _agreement(rule["minimum"], len(origins) - bool(removed), distinct, value)


def _supported(case):
    return case["state"] in ("covered", "determined")


def _restorations(rule, current, items, evidence, gaps):
    """Put back one original observation at a time, sharing the visible counts."""
    visible, missing = current["visible"], current["gaps"]
    if rule["type"] == "all":
        # The first gap determines the reason. Only restoring that ID can
        # expose the second gap, and the original may itself be illegible.
        keys = iter(missing)
        first, second = next(keys), next(keys, None)
        for item in items:
            if item != first:
                yield item, _verdict(current)
            elif item in gaps:
                yield item, _missing(rule, item, gaps[item])
            elif second is not None:
                yield item, _missing(rule, second, missing[second])
            else:
                yield item, dict(state="covered", reason=None)
    elif rule["type"] == "threshold":
        yes = rule["choices"][0]
        count = sum(evidence[key]["value"] == yes for key in visible)
        for item in items:
            if item in gaps:
                yield item, _verdict(current)
            else:
                yield item, _threshold(rule, count + (evidence[item]["value"] == yes), len(missing) - 1)
    else:
        origins = {evidence[k]["origin"] for k in visible if _name(evidence[k].get("origin"))}
        values = {encode(evidence[k]["value"]) for k in visible}
        for item in items:
            if item in gaps:
                yield item, _verdict(current)
                continue
            origin, value = evidence[item].get("origin"), evidence[item]["value"]
            independent = len(origins) + (_name(origin) and origin not in origins)
            distinct = len(values) + (encode(value) not in values)
            yield item, _agreement(rule["minimum"], independent, distinct, value)


def _verdict(case):
    return {k: case[k] for k in ("state", "reason", "value", "possible") if k in case}


def _transition(before, after):
    if not _supported(before):
        return "gained" if _supported(after) else "unsupported"
    if not _supported(after):
        return "lost"
    return "retained" if encode(before.get("value")) == encode(after.get("value")) else "revised"


def _restoration_summary(trials):
    """Count each case once per effect even when many records could produce it."""
    effects = {name: set() for name in ("restored", "lost", "provisional")}
    best = max(t["counts"].get("restored", 0) for t in trials)
    leaders, losses, mixed, provisional = [], [], [], []
    for trial in trials:
        key, counts = trial["restore"], trial["counts"]
        if best and counts.get("restored") == best:
            leaders.append(key)
        if "lost" in counts:
            losses.append(key)
            if "restored" in counts:
                mixed.append(key)
        if "provisional" in counts:
            provisional.append(key)
        for hit in trial["cases"]:
            if hit["change"] in effects:
                effects[hit["change"]].add(hit["case"])
    return dict(most_restored=best, leaders=leaders, with_loss=losses, mixed=mixed,
                with_provisional=provisional, distinct_cases={k: len(v) for k, v in effects.items()})


def _recovery_choices(rule, intact, evidence, hidden):
    """For a supported intact case, count necessary units and group interchangeable IDs."""
    inputs = intact["inputs"]
    visible = intact["visible"]
    if rule["type"] == "all":
        options = [[k] for k in inputs if k in hidden]
        return "required records", len(inputs), len(inputs) - len(options), options

    minimum = rule["minimum"]
    if rule["type"] == "threshold":
        # To force the second outcome even if all remaining gaps vote
        # for the first, we need n - minimum + 1 opposing votes.
        side = rule["outcomes"].index(intact["value"])
        choice = rule["choices"][side]
        count = max(0, len(inputs) - minimum + 1) if side else minimum
        matches = [k for k in visible if evidence[k]["value"] == choice]
        options = [[k] for k in matches if k in hidden]
        return choice, count, len(matches) - len(options), options

    # There is no disagreement even with every value present. One
    # identified observation from each new source is sufficient.
    present, sources = set(), {}
    for key in visible:
        origin = evidence[key].get("origin")
        if _name(origin):
            if key in hidden:
                sources.setdefault(origin, []).append(key)
            else:
                present.add(origin)
    return "distinct origins", minimum, len(present), [v for k, v in sources.items() if k not in present]


class _Selection:
    """Raw requirements at one checked revision, before applying any rule."""
    def __init__(self, ledger, group):
        self.revision = ledger.revision
        self.groups, self.sources, self.excluded = {}, {}, {}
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
                self.excluded[key] = excluded[group]
            self.groups[key] = ids
            self.sources[key] = row["source"]
        require(self.groups, "no case roster in this inventory")
        self.evidence, self.gaps, self.users = {}, {}, {}
        active = {key: ids for key, ids in self.groups.items() if ids}
        if active:
            found = {}

            def keep(key, row):
                facts = row["facts"]
                item = dict(value=facts["value"], source=row["source"])
                if "origin" in facts:
                    item["origin"] = facts["origin"]
                if "sha256" in facts:
                    item["sha256"] = facts["sha256"]
                found[key] = item

            # The watch decodes each required row to judge it. Take the evidence from that decoding.
            watch = ledger.watch_requirements(kind="evidence", groups=active,
                                              modes=["external", "derived"], field="value").observing(keep)
            summary = watch.statuses()
            self.gaps.update(dict.fromkeys(summary["absent"], "absent"))
            self.gaps.update(summary["unknown"])
            self.gaps.update(summary["excluded"])
            self.users = dict(watch.memberships())
            self.evidence = {key: found[key] for key in summary["met"]}
        self.gap_sources = {key: ledger[key]["source"] for key in self.gaps if key in ledger}
        # A withdrawal may be irrelevant to this group but used under another policy.
        self.available = dict.fromkeys(ledger.ids("evidence"))
        self._ledger = ledger
        self._origins = None

    def by_origin(self):
        """Include gaps and other groups at the original cutoff, even after appends."""
        if self._origins is None:
            origins = {}
            for key in self.available:
                facts = self.evidence.get(key)
                if facts is None:
                    facts = self._ledger[key]["facts"]
                origin = facts.get("origin")
                if _name(origin):
                    origins.setdefault(origin, []).append(key)
            self._origins = origins
        return self._origins

    def view(self, without):
        return dict(base=self.revision, without=without, kind="hypothetical" if without else "recorded")

    def resolve_view(self, without, without_origin):
        require(isinstance(without, (tuple, list)), "expected an array of IDs to withhold")
        without = list(without)
        _ids(without, "without")
        require(isinstance(without_origin, (tuple, list)), "expected an array of origins to withhold")
        without_origin = list(without_origin)
        _ids(without_origin, "without_origin")
        require(not (without and without_origin), "choose either evidence IDs or origins")
        if without_origin:
            origins = self.by_origin()
            for name in without_origin:
                require(name in origins, f"no evidence with origin {name!r} in this inventory")
                without.extend(origins[name])
        require(set(without) <= self.available.keys(), "can only withhold evidence IDs present in this inventory")
        view = self.view(without)
        if without_origin:
            view["without_origin"] = without_origin
        return view


def _select(ledger, group, observations):
    require(_name(group), "expected a support group")
    if observations is None:
        return _Selection(ledger, group)
    key = ledger.revision, "support", group
    if key not in observations:
        observations[key] = _Selection(ledger, group)
    return observations[key]


def profile(ledger, group, *, without=(), without_origin=(), _observations=None):
    """Inspect one plan before choosing a rule. Count each distinct required ID once."""
    return _profile(_select(ledger, group, _observations), group, without, without_origin)


def _profile(selected, group, without, without_origin):
    view = selected.resolve_view(without, without_origin)
    widths = Counter(len(ids) for ids in selected.groups.values() if ids)
    values, origins = {}, set()
    unidentified = 0
    gaps = 0
    first_gap = None
    hidden = set(view["without"])
    for key, users in selected.users.items():
        if key in hidden:
            continue
        if key in selected.gaps:
            gaps += 1
            if first_gap is None:
                first_gap = dict(id=key, case=users[0], source=selected.gap_sources.get(key),
                                 reason=selected.gaps[key])
            continue
        item = selected.evidence[key]
        value = item["value"]
        code = encode(value)
        if code not in values:
            values[code] = dict(value=deepcopy(value), count=0, first=key, case=users[0])
        values[code]["count"] += 1
        if _name(item.get("origin")):
            origins.add(item["origin"])
        else:
            unidentified += 1
    excluded = len(selected.excluded)
    result = dict(group=group, revision=selected.revision, cases=len(selected.groups),
                  excluded=excluded, empty=len(selected.groups) - excluded - sum(widths.values()),
                  widths=[dict(inputs=n, cases=widths[n]) for n in sorted(widths)],
                  slots=sum(n * count for n, count in widths.items()), distinct=len(selected.users),
                  gaps=gaps, first_gap=first_gap, values=list(values.values()),
                  origins=len(origins), unidentified=unidentified)
    if hidden:
        result["withheld"] = len(hidden & selected.users.keys())
    return result


class Study:
    """Index one checked cutoff. Repeated trials touch only users of the hidden ID."""
    def __init__(self, ledger, spec, *, _legacy=False, _observations=None):
        validate(spec)
        self._legacy = _legacy
        self._spec = deepcopy(spec)
        selected = self._selected = _select(ledger, spec["group"], _observations)
        self._evidence = selected.evidence
        self._gaps = selected.gaps
        self._gap_sources = selected.gap_sources
        rule = spec["rule"]
        if rule["type"] == "threshold" or (_legacy and rule["type"] == "agreement"):
            # Codes unknown under this rule may be valid in the next study.
            self._evidence = {}
            self._gaps = selected.gaps.copy()
            self._gap_sources = selected.gap_sources.copy()
            for key, item in selected.evidence.items():
                if rule["type"] == "threshold" and item["value"] not in rule["choices"]:
                    self._gaps[key] = "unrecognized choice"
                elif _legacy and rule["type"] == "agreement" and not _name(item.get("origin")):
                    self._gaps[key] = "unidentified source"
                else:
                    self._evidence[key] = item
                    continue
                self._gap_sources[key] = item["source"]

    def profile(self, *, without=(), without_origin=()):
        """Inspect requirements before choice filtering, optionally withholding evidence."""
        return _profile(self._selected, self._spec["group"], without, without_origin)

    def origins(self):
        """Evidence row counts by exact origin, across the entire frozen inventory."""
        return {name: len(keys) for name, keys in self._selected.by_origin().items()}

    def __len__(self):
        return len(self._selected.groups)

    def subjects(self):
        """Recorded targets of upstream paths, separately from policy use of a particular ID."""
        for key in self._selected.groups:
            yield key, "case", (key,)
        for key, users in self._selected.users.items():
            if key in self._selected.available:
                yield key, "evidence", users

    def uses(self, item, *, without=(), without_origin=()):
        """Inspect a case or a requirement, even if absent. Only simulate loss of a visible input."""
        view = self._resolve_view(without, without_origin)
        return self._uses(item, set(view["without"]), self._trial_pin(view))

    def _uses(self, item, hidden, trial_pin):
        require(_name(item), "expected an observation ID")
        cases = []
        if item in self._selected.groups:
            case = self._case(item, hidden, None)
            cases.append(dict(case=item, source=case["source"], before=_verdict(case)))
        if item in self._evidence and item not in hidden:
            withdrawal = trial_pin(item)
        else:
            withdrawal = None
        for key in self._selected.users.get(item, ()):
            before = self._case(key, hidden, None)
            match = dict(case=key, source=before["source"], before=_verdict(before),
                         gap=before["gaps"].get(item))
            if withdrawal is not None:
                after = self._case(key, hidden, None, extra=item)
                match.update(view_sha256=withdrawal, without=_verdict(after), change=_transition(before, after))
            cases.append(match)
        return cases

    def _case(self, key, hidden, policy, *, extra=None):
        inputs = self._selected.groups[key]
        visible, gaps = {}, {}
        for item in inputs:
            if item == extra or item in hidden:
                gaps[item] = "withheld"
            elif item in self._gaps:
                gaps[item] = self._gaps[item]
            else:
                visible[item] = self._evidence[item]
        if key in self._selected.excluded:
            result = dict(state="excluded", reason=self._selected.excluded[key])
        elif policy is None:
            result = decide(self._spec["rule"], visible, gaps)
        else:
            result = policy(deepcopy(self._spec["rule"]), deepcopy(visible), gaps.copy())
            require(isinstance(result, dict) and _name(result.get("state")) and "reason" in result,
                    "a policy must return a state and reason")
        return dict(result, source=self._selected.sources[key], inputs=inputs.copy(), visible=list(visible), gaps=gaps)

    def trials(self, *, without=(), without_origin=(), policy=None):
        """Withhold each remaining input once, starting from the same view every time."""
        view = self._resolve_view(without, without_origin)
        yield from self._trials(set(view["without"]), policy)

    def _trials(self, hidden, policy):
        for item, users in self._selected.users.items():
            if item in self._evidence and item not in hidden:
                hidden.add(item)
                rows = {key: self._case(key, hidden, policy) for key in users}
                hidden.remove(item)
                yield item, rows

    def _trial_pin(self, view, *, batch=False):
        # Each trial pins the expanded IDs just as a direct withdrawal
        # would. Reuse the common prefix across both sweeps and lookups.
        raw = encode(self._selected.view([*view["without"], None]))
        tail = b"null]}"
        require(raw.endswith(tail), "expected withdrawal IDs at the end of the canonical view")
        base = sha256(raw[:-len(tail)])

        def trial_pin(item):
            digest = base.copy()
            encoded = encode(item)
            # For a nonempty batch splice its elements into the existing array.
            if batch:
                require(isinstance(item, list) and item, "expected a nonempty withdrawal batch")
                encoded = encoded[1:-1]
            digest.update(encoded + b"]}")
            return digest.hexdigest()

        return trial_pin

    def _impact(self, baseline, view, policy):
        by_item, counts = {}, Counter()

        def record(key, item, after):
            change = _transition(baseline[key], after)
            counts[change] += 1
            by_item.setdefault(item, []).append(dict(case=key, change=change, **_verdict(after)))

        if policy is None:
            for key, before in baseline.items():
                for item, after in _withdrawals(self._spec["rule"], before, self._evidence):
                    record(key, item, after)
        else:
            # Preserve callback order and deliver every visible field on each invocation.
            for item, affected in self._trials(set(view["without"]), policy):
                for key, after in affected.items():
                    record(key, item, after)
        trial_pin = self._trial_pin(view)
        trials = [dict(without=item, view_sha256=trial_pin(item), cases=rows)
                  for item, rows in by_item.items()]
        return dict(trials=trials, counts=dict(counts), memberships=sum(counts.values()))

    def origin_impact(self, *, without=(), without_origin=(), case=None, policy=None):
        """Test each remaining named origin as a unit, from the same fixed starting view."""
        view = self._resolve_view(without, without_origin)
        require(case is None or case in self._selected.groups, "case outside the roster")
        hidden = set(view["without"])
        keys = self._selected.groups if case is None else [case]
        cases = {k: self._case(k, hidden, policy) for k in keys}
        return self._origin_impact(cases, view, policy)

    def _origin_impact(self, cases, view, policy):
        hidden = set(view["without"])
        remaining = {name: [i for i in ids if i not in hidden]
                     for name, ids in self._selected.by_origin().items()}
        owners = {i: name for name, ids in remaining.items() for i in ids}
        hits, unidentified = {}, set()
        rule = self._spec["rule"]
        for key, before in cases.items():
            groups = {}
            for item in before["inputs"]:
                if item in owners:
                    groups.setdefault(owners[item], []).append(item)
                elif item in self._evidence and item not in hidden:
                    unidentified.add(item)
            if not groups:
                continue
            if policy is None:
                effects = _origin_withdrawals(rule, before, self._evidence, groups, owners)
            else:
                effects = ((name, self._case(key, hidden.union(items), policy)) for name, items in groups.items())
            singles = None
            for name, after in effects:
                items = groups[name]
                change = _transition(before, after)
                hit = dict(case=key, withdrawn=items, change=change, after=_verdict(after))
                if change in ("lost", "gained"):
                    # A single-row trial can miss an effect of losing several
                    # records together. Compare from the same starting view.
                    if len(items) == 1:
                        hit["alone"] = items.copy()
                    elif policy is None:
                        if singles is None:
                            singles = {i: _transition(before, result)
                                       for i, result in _withdrawals(rule, before, self._evidence)}
                        hit["alone"] = [i for i in items if singles.get(i) == change]
                    else:
                        hit["alone"] = [i for i in items
                                        if _transition(before, self._case(key, hidden, policy, extra=i)) == change]
                hits.setdefault(name, []).append(hit)

        trial_pin = self._trial_pin(view, batch=True)
        trials = []
        for name, ids in remaining.items():
            if name in hits:
                rows = hits[name]
                counts = Counter(r["change"] for r in rows)
                together = Counter(r["change"] for r in rows if r.get("alone") == [])
                trials.append(dict(origin=name, records=len(ids), view_sha256=trial_pin(ids),
                                   counts=dict(counts), only_together=dict(together), cases=rows))
        summary = dict(origins=len(trials), unidentified=len(unidentified),
                       memberships=sum(len(t["cases"]) for t in trials))
        for change in ("lost", "gained"):
            best = max((t["counts"].get(change, 0) for t in trials), default=0)
            summary[change] = dict(maximum=best, origins=[t["origin"] for t in trials
                                                         if best and t["counts"].get(change) == best])
        return dict(summary=summary, trials=trials, view_sha256=pin(encode(view)),
                    policy_sha256=pin(encode(self._spec)), calculation="declared" if policy is None else "custom, unchecked")

    def _resolve_view(self, without, without_origin):
        return self._selected.resolve_view(without, without_origin)

    def _recovery_view(self, without, without_origin):
        view = self._resolve_view(without, without_origin)
        require(view["without"], "recovery needs a hypothetical withdrawal with --without or --without-origin")
        return view

    def _recovery_table(self, view, hidden, keys, policy):
        cases, citations, gaps = {}, {}, {}
        for key in keys:
            current = self._case(key, hidden, policy)
            intact = self._case(key, (), policy)
            for item in intact["visible"]:
                if item not in citations:
                    citations[item] = _own(self._evidence[item])
            for item in intact["gaps"]:
                if item in self._gap_sources:
                    gaps[item] = self._gap_sources[item]
            cases[key] = dict(current=current, intact=intact)
        return dict(view=view, view_sha256=pin(encode(view)), policy_sha256=pin(encode(self._spec)),
                    roster=list(cases), cases=cases, citations=citations, gap_sources=gaps)

    def recovery(self, *, without=(), without_origin=(), case=None):
        """Read intact values explicitly. Find minimum restorations separately for each case."""
        view = self._recovery_view(without, without_origin)
        hidden = set(view["without"])
        require(case is None or case in self._selected.groups, "case outside the roster")
        keys = [case] if case is not None else self._selected.groups
        table = self._recovery_table(view, hidden, keys, None)
        for key, row in table["cases"].items():
            current, intact = row["current"], row["intact"]
            row.update(minimum=None, restore=None)
            if not _supported(intact):
                # Never suggest suppressing contradictory reports to obtain agreement.
                row["status"] = ("masked_conflict" if _supported(current) else
                                 "excluded" if intact["state"] == "excluded" else "unresolved")
                continue
            unit, target, have, options = _recovery_choices(self._spec["rule"], intact, self._evidence, hidden)
            need = max(0, target - have)
            restore = [ids[0] for ids in options[:need]]
            # Only this case's memberships matter here. Avoid copying the
            # entire withdrawal set per case for a large source outage.
            remaining = {k for k in current["inputs"] if k in hidden}
            remaining.difference_update(restore)
            after = self._case(key, remaining, None) if need else current
            require(len(restore) == need and _transition(intact, after) == "retained",
                    f"restoration did not reproduce the intact conclusion at {key}")
            row.update(status="recoverable" if need else "retained", minimum=need, restore=restore,
                       unit=unit, target=target, have=have, options=options if need else [],
                       after=_verdict(after))
        table["counts"] = dict(Counter(r["status"] for r in table["cases"].values()))
        return table

    def restorations(self, *, without=(), without_origin=(), record=None, policy=None):
        """Test returning each withheld ID alone. Read intact values to check apparent gains."""
        view = self._recovery_view(without, without_origin)
        hidden = set(view["without"])
        require(record is None or (_name(record) and record in hidden), "choose a withheld evidence ID")
        selected = [record] if record is not None else view["without"]
        users = self._selected.users
        trials = {item: dict(restore=item, cases=[]) for item in selected}
        if record is not None:
            keys = users.get(record, ())
        else:
            touched = {key for item in selected for key in users.get(item, ())}
            keys = (key for key in self._selected.groups if key in touched)
        table = self._recovery_table(view, hidden, keys, policy)
        for key, row in table["cases"].items():
            current, intact = row["current"], row["intact"]
            items = [item for item in current["inputs"] if item in trials]
            if policy is None:
                results = _restorations(self._spec["rule"], current, items, self._evidence, self._gaps)
            else:
                # Explicit Python policies get a fresh view for every trial.
                results = self._custom_restorations(key, items, hidden, policy)
            for item, after in results:
                change = _transition(current, after)
                if change == "gained":
                    change = "restored" if _transition(intact, after) == "retained" else "provisional"
                trials[item]["cases"].append(dict(case=key, change=change, after=after))
        for item, trial in trials.items():
            trial["counts"] = dict(Counter(r["change"] for r in trial["cases"]))
            if item in self._gaps:
                trial["gap"] = self._gaps[item]
        table.update(trials=list(trials.values()), summary=_restoration_summary(trials.values()),
                     total=len(self), record=record,
                     calculation="custom, unchecked" if policy is not None else "declared")
        return table

    def _custom_restorations(self, key, items, hidden, policy):
        for item in items:
            hidden.remove(item)
            after = self._case(key, hidden, policy)
            hidden.add(item)
            yield item, _verdict(after)

    def answer(self, *, without=(), without_origin=(), withdraw_each=False, policy=None, implementation=None):
        """Custom code runs only on a caller's explicit request. Its identity is self-reported."""
        require(implementation is None or (policy is not None and isinstance(implementation, bytes)),
                "supply the implementation bytes only alongside a custom policy")
        require(type(withdraw_each) is bool, "withdraw_each must be a boolean")
        view = self._resolve_view(without, without_origin)
        hidden = set(view["without"])
        cases = {k: self._case(k, hidden, policy) for k in self._selected.groups}
        answer = dict(view=view, view_sha256=pin(encode(view)), roster=list(cases), cases=cases,
                      counts=dict(Counter(c["state"] for c in cases.values())),
                      citations={k: _own(v) for k, v in self._evidence.items() if k not in hidden},
                      example_order=self._spec["examples"].copy(), assumptions=self._spec["assumptions"],
                      policy_sha256=pin(encode(self._spec)), group=self._spec["group"], rule=deepcopy(self._spec["rule"]),
                      custom_sha256=pin(implementation) if implementation is not None else None,
                      calculation="custom, unchecked" if policy is not None else "declared")
        if not self._legacy:
            answer["support_version"] = 2
            answer["gap_sources"] = {k: v for k, v in self._gap_sources.items() if k not in hidden}
        if withdraw_each:
            answer["impact"] = self._impact(cases, view, policy)
        return answer


def impact_summary(impact, *, include_leaders=False):
    """Count records separately from case memberships. One ID can both cost and gain an answer."""
    trials = impact["trials"]
    leaders = {name: dict(maximum=0, records=[]) for name in ("lost", "gained")}
    losses = gains = 0
    for trial in trials:
        lost = gained = 0
        for case in trial["cases"]:
            lost += case["change"] == "lost"
            gained += case["change"] == "gained"
        losses += lost > 0
        gains += gained > 0
        if include_leaders:
            for name, count in (("lost", lost), ("gained", gained)):
                top = leaders[name]
                if count > top["maximum"]:
                    top["maximum"] = count
                    top["records"].clear()
                if count and count == top["maximum"]:
                    top["records"].append(trial["without"])
    summary = dict(records=len(trials), with_loss=losses, with_gain=gains,
                   memberships=impact["memberships"], transitions=impact["counts"].copy())
    if include_leaders:
        summary["leaders"] = leaders
    return summary


def impact_breakdown(ledger, answer, *, group_by=(), by_link=None):
    """Group existing single withdrawals by case facts and direct citation labels.

    One record can play different roles in different cases. Count the pair once,
    even if the case cites that record several times. Never use a label to infer
    a requirement or to settle the case.
    """
    require(ledger.revision == answer["view"]["base"], "inventory differs from the answer")
    require(not answer["view"]["without"], "case context needs an intact view · omit --group-by and --by-link")
    require("impact" in answer, "use answer(withdraw_each=True) for single withdrawals")
    require(isinstance(group_by, (tuple, list)), "expected a list of case fields")
    fields = list(group_by)
    _ids(fields, "group_by")
    require(by_link is None or (_name(by_link) and by_link in RELATIONS), "unknown link relation")
    require(fields or by_link, "choose a case field or link relation")

    # The sweep is organized by input. Invert it once so even a wide case
    # needs just one row decode and one pass over its links.
    hits = {}
    for trial in answer["impact"]["trials"]:
        for hit in trial["cases"]:
            hits.setdefault(hit["case"], []).append((trial["without"], hit["change"]))
    threshold = answer["calculation"] == "declared" and answer["rule"]["type"] == "threshold"
    unknown, gaps, untested, groups = set(fields), {}, [], {}
    for key in answer["roster"]:
        row = ledger[key]
        facts = row["facts"]
        values = [facts.get(f) for f in fields]
        for f, value in zip(fields, values):
            if f in facts or f in row["gaps"]:
                unknown.discard(f)
            if value is None:
                gaps.setdefault(key, {})[f] = row["gaps"].get(f, "unavailable")
        if key not in hits:
            untested.append(key)
            continue
        labels = {}
        if by_link:
            for relation, item, label, *_ in row["links"]:
                if relation == by_link:
                    labels.setdefault(item, []).append(label)
        context = encode(values) if fields else None
        for item, change in hits[key]:
            roles = labels.get(item, [])
            code = context, tuple(roles)
            if code not in groups:
                group = dict(key=values + ([roles] if by_link else []), pairs={}, counts={}, records=set())
                if threshold:
                    group["lost_threshold"] = dict(met=0, below=0)
                groups[code] = group
            group = groups[code]
            group["records"].add(item)
            group["pairs"].setdefault(change, []).append([key, item])
            if threshold and change == "lost":
                met = answer["cases"][key]["value"] == answer["rule"]["outcomes"][0]
                group["lost_threshold"]["met" if met else "below"] += 1
    require(not unknown, "unknown case fields · " + ", ".join(sorted(unknown)))
    for group in groups.values():
        group["records"] = len(group["records"])
        group["counts"] = {change: len(pairs) for change, pairs in group["pairs"].items()}
    return dict(fields=fields, by_link=by_link, groups=list(groups.values()), gaps=gaps, untested=untested)


def _different_views(left, right):
    """Compare transitions only on matched record/case pairs, never pool the two baselines."""
    def transitions(impact):
        return {(trial["without"], c["case"]): c["change"]
                for trial in impact["trials"] for c in trial["cases"]}

    a, b = transitions(left), transitions(right)
    changed, unpaired = [], []
    paired = len(a)
    for (item, key), x in a.items():
        y = b.get((item, key))
        if x == y:
            continue
        if y is None:
            paired -= 1
            unpaired.append(dict(record=item, case=key, left=x, right=None))
        else:
            changed.append(dict(record=item, case=key, left=x, right=y))
    unpaired.extend(dict(record=item, case=key, left=None, right=y)
                    for (item, key), y in b.items() if (item, key) not in a)
    return dict(left=impact_summary(left), right=impact_summary(right), paired=paired,
                unchanged=paired - len(changed), changed=changed, unpaired=unpaired)


def _joint_impact(left, right):
    """Align trials by record and case. An unused record has no effect on that reader."""
    if "impact" not in left or "impact" not in right:
        return dict(unavailable="run both questions with --withdraw-each")
    if left["view"]["base"] != right["view"]["base"] or left["roster"] != right["roster"]:
        return dict(unavailable="select the same inventory and roster for both questions")
    if left["view"] != right["view"]:
        return dict(unavailable="different starting views · no joint loss counts",
                    by_view=_different_views(left["impact"], right["impact"]))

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


def agreement_evidence(answer, case):
    """Count named origins and cite conflicting pairs without enumerating all pairs."""
    rule = answer["rule"]
    require(answer["calculation"] == "declared" and rule["type"] == "agreement",
            "choose a declared agreement answer")
    row = answer["cases"][case]
    if row["state"] not in ("determined", "unresolved"):
        return None
    citations = answer["citations"]
    first, within = {}, {}
    unnamed = None

    def different(i, j):
        return not same_value(citations[i]["value"], citations[j]["value"])

    for key in row["visible"]:
        origin = citations[key].get("origin")
        if not _name(origin):
            if unnamed is None:
                unnamed = key
        elif origin not in first:
            first[origin] = key
        elif origin not in within and different(first[origin], key):
            within[origin] = [first[origin], key]

    between = unidentified = None
    if len(first) > 1:
        # If the representatives agree, a second value from any one
        # origin still contradicts a representative of every other origin.
        representative = next(iter(first.values()))
        for key in first.values():
            if different(representative, key):
                between = [representative, key]
                break
        if between is None and within:
            origin, pair = next(iter(within.items()))
            between = [next(k for name, k in first.items() if name != origin), pair[1]]
    if unnamed is not None:
        for key in row["visible"]:
            if different(unnamed, key):
                unidentified = [unnamed, key]
                break
    return dict(origins=len(first), minimum=rule["minimum"], within=within,
                between=between, unidentified=unidentified)


def _conflicts(answer, key):
    evidence = agreement_evidence(answer, key)
    return tuple(kind for kind in ("within", "between", "unidentified") if evidence[kind])


def compare_uncertainty(left, right):
    """What changed for cases that stayed unresolved or stayed incomplete?"""
    if left["calculation"] != "declared" or right["calculation"] != "declared":
        return None
    agreement = left["rule"]["type"] == right["rule"]["type"] == "agreement"
    result, conflicts = {}, {}
    for key in left["roster"]:
        x = left["cases"][key]
        state = x["state"]
        if state not in ("unresolved", "incomplete"):
            continue
        y = right["cases"].get(key)
        if y is None or y["state"] != state:
            continue
        if state not in result:
            result[state] = dict(both=0, reason_changed=[], gaps_changed=[])
        group = result[state]
        group["both"] += 1
        if x["reason"] != y["reason"]:
            group["reason_changed"].append(key)
        if x["gaps"] != y["gaps"]:
            group["gaps_changed"].append(key)
        if agreement and state == "unresolved":
            before, after = _conflicts(left, key), _conflicts(right, key)
            if before != after:
                conflicts.setdefault((before, after), []).append(key)
    if agreement and "unresolved" in result:
        result["unresolved"]["conflicts"] = [
            dict(before=list(a), after=list(b), ids=ids) for (a, b), ids in conflicts.items()]
    return result


def threshold_bounds(answer, case):
    """Explain one declared threshold using only visible citations and unknown slots."""
    rule = answer["rule"]
    require(answer["calculation"] == "declared" and rule["type"] == "threshold",
            "choose a declared threshold answer")
    row = answer["cases"][case]
    if row["state"] not in ("determined", "unresolved"):
        return None  # no test on an excluded or empty plan
    choice = rule["choices"][0]
    lower = sum(answer["citations"][key]["value"] == choice for key in row["visible"])
    upper = lower + len(row["gaps"])
    minimum = rule["minimum"]
    return dict(choice=choice, minimum=minimum, lower=lower, upper=upper,
                met=None if lower < minimum <= upper else lower >= minimum)


def compare_thresholds(left, right):
    """Compare passing the two minima separately from the names given to the results."""
    a, b = left["rule"], right["rule"]
    if a["type"] != "threshold" or b["type"] != "threshold":
        return None
    if left["calculation"] != "declared" or right["calculation"] != "declared":
        return dict(unavailable="A custom calculation need not apply the declared threshold.")
    if a["choices"] != b["choices"]:
        return dict(unavailable="Different ordered choices. Check which value each rule counts.")
    result = dict(choice=a["choices"][0], minimum=[a["minimum"], b["minimum"]],
                  groups=[left["group"], right["group"]], determined=0,
                  met_only_left=[], met_only_right=[], determined_only_left=[], determined_only_right=[],
                  same_result_new_label=[], same_label_new_result=[])
    # A declared rule has two distinct, ordered outcomes. Classify the
    # two results by position without scanning the evidence again.
    for key in left["roster"]:
        x, y = left["cases"][key], right["cases"].get(key)
        if y is None:
            continue
        if x["state"] != "determined" or y["state"] != "determined":
            if x["state"] == "determined":
                result["determined_only_left"].append(key)
            elif y["state"] == "determined":
                result["determined_only_right"].append(key)
            continue
        result["determined"] += 1
        before, after = x["value"], y["value"]
        left_met, right_met = before == a["outcomes"][0], after == b["outcomes"][0]
        if left_met != right_met:
            result["met_only_left" if left_met else "met_only_right"].append(key)
            if before == after:
                result["same_label_new_result"].append(key)
        elif before != after:
            result["same_result_new_label"].append(key)
    return result


def compare(left, right):
    """Compare support answers by stable case ID. Matching counts alone prove nothing."""
    same = dict(inventory=left["view"]["base"] == right["view"]["base"],
                withdrawal=left["view"]["without"] == right["view"]["without"],
                population=left["roster"] == right["roster"],
                reader=left.get("support_version", 1) == right.get("support_version", 1),
                question=left["policy_sha256"] == right["policy_sha256"])
    if "without_origin" in left["view"] or "without_origin" in right["view"]:
        same["without_origin"] = left["view"].get("without_origin") == right["view"].get("without_origin")
    a, b = left["cases"], right["cases"]
    added = [k for k in right["roster"] if k not in a]
    removed = [k for k in left["roster"] if k not in b]
    gained, lost, changed, unchanged, details = [], [], [], [], {}
    both, neither, different_values = [], [], []

    def sources(answer):
        return {**answer["citations"], **{k: dict(source=v) for k, v in answer.get("gap_sources", {}).items()}}

    evidence = {}
    first, second = sources(left), sources(right)
    declared = left["calculation"] == right["calculation"] == "declared"
    for k in dict.fromkeys([*first, *second]):
        x, y = first.get(k), second.get(k)
        # A missing citation already differs. Check the fields of matching
        # records individually so textual marks need no JSON round trip.
        if x != y or any(not same_value(value, y[field]) for field, value in x.items()):
            evidence[k] = [x, y]
    for k in [*left["roster"], *added]:
        x, y = a.get(k), b.get(k)
        if x and y:
            before, after = _supported(x), _supported(y)
            if before:
                (both if after else lost).append(k)
            else:
                (gained if after else neither).append(k)
            old, new = x.get("value"), y.get("value")
            # Compare textual outcomes directly. Structured values still
            # need canonical equality, even when Python equates 0 and False.
            if declared and (old is new or isinstance(old, str)):
                revised = old != new
            else:
                revised = encode(old) != encode(new)
            if before and after and revised and "value" in x and "value" in y:
                different_values.append(k)
            if revised or x["state"] != y["state"]:
                changed.append(k)
            else:
                unchanged.append(k)
                # Apart from the checked value, declared cases contain
                # only names, reasons, ordered IDs and nulls. Extensions
                # can add arbitrary JSON, including typed diagnostics.
                equal = x == y if declared else encode(x) == encode(y)
                if equal and evidence.keys().isdisjoint(x["inputs"]):
                    continue
        details[k] = dict(before=x, after=y)
    if declared:
        # Python callers can compare semantics without claiming identical installed modules.
        same["implementation"] = None
    elif left["calculation"] != right["calculation"]:
        same["implementation"] = False
    else:
        same["implementation"] = (left["custom_sha256"] == right["custom_sha256"]
                                  if left["custom_sha256"] and right["custom_sha256"] else None)
    result = dict(same=same, sizes=[len(a), len(b)], added=added, removed=removed,
                  gained=gained, lost=lost, both=both, neither=neither, changed=changed, unchanged=unchanged,
                  different_values=different_values, details=details, evidence=evidence,
                  views=[left["view"], right["view"]])
    uncertainty = compare_uncertainty(left, right)
    if uncertainty:
        result["uncertainty"] = uncertainty
    thresholds = compare_thresholds(left, right)
    if thresholds is not None:
        result["thresholds"] = thresholds
    if "impact" in left or "impact" in right:
        result["impact"] = _joint_impact(left, right)
    return result
