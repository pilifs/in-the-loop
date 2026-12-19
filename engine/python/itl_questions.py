"""Evaluate inert catalog questions against a caller's checked inference ledger."""
from collections import Counter

from itl_inference import Ledger, encode, require


def _name(value):
    return isinstance(value, str) and bool(value.strip())


def _names(values, field, minimum=1):
    require(isinstance(values, list) and len(values) >= minimum and all(map(_name, values))
            and len(set(values)) == len(values),
            f"expected {field} to be an array of at least {minimum} distinct names")


def validate(spec):
    """Check the entire declaration without opening any evidence."""
    require(isinstance(spec, dict) and _name(spec.get("title")), "expected a question with a title")
    base = {"schema", "title", "operation"}
    operation = spec.get("operation")
    if operation == "support":
        from itl_support import validate as validate_support
        return validate_support(spec)
    if operation in ("overview", "trace", "references"):
        require(spec.get("schema") == "itl-question/v1" and set(spec) == base,
                f"expected only schema, title and operation for itl-question/v1 {operation}")
        return
    require(operation == "patterns" and spec.get("schema") == "itl-inference-study/v1",
            "unsupported operation or question schema")
    fields = base | {"question", "measures", "compare", "examples"}
    require(set(spec) in (fields, fields | {"roster"}), "unexpected or missing study fields")
    q = spec["question"]
    require(isinstance(q, dict) and set(q) == {"kind", "by", "arm", "arms", "measure"}
            and _name(q["kind"]) and _name(q["arm"]), "expected kind, by, arm, arms and measure")
    _names(q["by"], "by")
    require(len(q["by"]) == 1 and q["arm"] not in q["by"], "expected one case key distinct from arm")
    _names(q["arms"], "arms", 2)
    _names(spec["measures"], "measures")
    require(q["measure"] in spec["measures"], "default measure must be in measures")
    _names(spec["examples"], "examples", 0)
    if "roster" in spec:
        _names(spec["roster"], "roster")
    pairs = spec["compare"]
    require(isinstance(pairs, list) and pairs, "expected an array of comparisons")
    seen = set()
    for pair in pairs:
        _names(pair, "comparison", 2)
        require(len(pair) == 2 and all(side in q["arms"] for side in pair),
                "each comparison needs two declared arms")
        key = frozenset(pair)
        require(key not in seen, "duplicate comparison")
        seen.add(key)


def _preview(row):
    # A producer can record how much was retained without disclosing the text.
    # Never infer completeness from the length of the visible field.
    facts = row["facts"]
    reasons = {"complete": "complete text", "title": "complete title only",
               "prefix": "text limited for display", "title-prefix": "title limited for display",
               "unavailable": row["gaps"].get("choice", "no choice available"),
               "unknown": "preview completeness was not recorded"}
    state = facts.get("choice_view", "unavailable" if "choice" in row["gaps"] else "unknown")
    require(isinstance(state, str) and state in reasons, "invalid choice_view")
    return dict(state=state, reason=reasons[state])


def _extra(links, baseline):
    """Cancel one equal occurrence at a time. Keep the unmatched links in input order."""
    remaining = Counter(map(encode, baseline))
    extra = []
    for link in links:
        key = encode(link)
        if remaining[key]:
            remaining[key] -= 1
        else:
            extra.append(link)
    return extra


def _trace(h, args):
    require("id" in args and set(args) <= {"id", "against"}, "trace requires id and accepts against")
    try:
        path = h.trace(args["id"])["path"]
        row = path[-1]
        result = dict(observation=row["id"], path=[r["id"] for r in path],
                      source=row["source"], mode=row["mode"], capture=row["facts"].get("capture"),
                      preview=_preview(row), links=row["links"],
                      gaps={r["id"]: r["gaps"] for r in path if r["gaps"]})
        if "against" in args:
            other = h[args["against"]]
            result.update(against=other["id"], against_links=other["links"],
                          against_preview=_preview(other), against_gaps=other["gaps"],
                          added_links=_extra(row["links"], other["links"]),
                          removed_links=_extra(other["links"], row["links"]))
        return result
    except KeyError as exc:
        raise ValueError(f"unknown observation {exc}") from exc


def _value(records):
    # Keep the occurrence list for inspection when there is no single answer.
    return records[0]["value"] if len(records) == 1 else None


def _whole_choices(h, kind):
    """Project just the comparison rows. Never change the pinned source ledger."""
    view = Ledger()
    for row in h.rows():
        if row["kind"] != kind:
            continue
        preview = _preview(row)
        facts, gaps = row["facts"].copy(), row["gaps"].copy()
        if preview["state"] != "complete":
            facts.pop("choice", None)
            gaps["choice"] = preview["reason"]
        view.add(row["id"], kind, row["source"], facts=facts, gaps=gaps, mode=row["mode"])
    return view


def _comparison(h, spec, measure):
    q = dict(spec["question"], measure=measure)
    key, = q["by"]
    ledger = _whole_choices(h, q["kind"]) if measure == "choice" else h
    watch = ledger.watch_patterns(**q)
    pairs = watch.pairwise(spec["compare"])["pairs"]
    detail = watch.answer()
    groups = {}
    for status in ("changed", "same", "unresolved"):
        for group in detail[status]:
            case = group["case"][key]
            require(_name(case), "expected string case IDs")
            groups[case] = group["slots"]

    # Pairwise uses all cases seen on any arm. A case seen only on a third
    # arm is unresolved on the first two. A plan can supply entirely unseen IDs.
    roster = spec["roster"] if "roster" in spec else sorted(groups)
    require(roster, "no matching case IDs in this inventory")
    require(groups.keys() <= set(roster), "inventory has cases outside the roster")
    absent = [case for case in roster if case not in groups]
    cases = {case: {a: groups.get(case, {}).get(a, []) for a in q["arms"]} for case in roster}
    for pair in pairs:
        ids = dict(changed=[], same=[], unresolved=[])
        for case, slots in cases.items():
            left, right = (_value(slots[pair[side]]) for side in ("left", "right"))
            if left is None or right is None:
                ids["unresolved"].append(case)
            else:
                ids["same" if encode(left) == encode(right) else "changed"].append(case)
        pair["unresolved"] += len(absent)
        for status, members in ids.items():
            require(pair[status] == len(members), "pattern counts and case memberships disagree")
            pair[status + "_ids"] = members
    examples = {case: [_value(cases[case][arm]) for arm in q["arms"]]
                for case in spec["examples"] if case in cases}
    return dict(measure=measure, arms=q["arms"].copy(), pairs=pairs, cases=cases,
                excluded=detail["excluded"], unknown=detail["unknown"],
                population="planned" if "roster" in spec else "observed",
                roster=roster.copy(), absent_ids=absent, examples=examples,
                example_order=spec["examples"].copy(),
                missing_examples=[case for case in spec["examples"] if case not in cases])


def evaluate(h, spec, args):
    """Run one question on one ledger. The caller owns target selection and pins."""
    validate(spec)
    if spec["operation"] == "support":
        from itl_support import Study
        require(isinstance(args, dict) and set(args) <= {"without", "withdraw_each"},
                "support accepts only without or withdraw_each")
        return Study(h, spec).answer(**args)
    require(isinstance(args, dict) and all(map(_name, args.values())), "expected named arguments")
    if spec["operation"] == "overview":
        require(not args, "overview accepts no arguments")
        kinds, modes, gaps = Counter(), Counter(), {}
        for row in h.rows():
            kinds[row["kind"]] += 1
            modes[row["mode"]] += 1
            if row["gaps"]:
                gaps[row["id"]] = row["gaps"]
        return dict(records=len(h), kinds=dict(kinds), modes=dict(modes), gaps=gaps)
    if spec["operation"] == "references":
        require(args.keys() == {"id"}, "references requires only id")
        return h.references(args["id"])
    if spec["operation"] == "trace":
        return _trace(h, args)

    require(set(args) <= {"measure"}, "patterns accepts only measure")
    default = spec["question"]["measure"]
    measure = args.get("measure", default)
    require(measure in spec["measures"], "choose a measure from " + ", ".join(spec["measures"]))
    result = _comparison(h, spec, measure)
    if measure != default:
        result["default_measure"] = default
        baseline = _comparison(h, spec, default)
        for pair, before in zip(result["pairs"], baseline["pairs"], strict=True):
            for field in ("changed_ids", "unresolved_ids"):
                old, new = set(before[field]), set(pair[field])
                pair["gained_" + field] = [case for case in pair[field] if case not in old]
                pair["lost_" + field] = [case for case in before[field] if case not in new]
    return result
