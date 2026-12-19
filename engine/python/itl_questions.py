"""Evaluate inert catalog questions against a caller's checked inference ledger."""
from collections import ChainMap, Counter
from copy import deepcopy
import re

from itl_inference import (DEPENDENCIES, case_id, decode, encode, pin, repeat_summary, require, route_path,
                           same_value, validate_match)


def _name(value):
    return isinstance(value, str) and bool(value.strip())


def _names(values, field, minimum=1):
    require(isinstance(values, list) and len(values) >= minimum and all(map(_name, values))
            and len(set(values)) == len(values),
            f"expected {field} to be an array of at least {minimum} distinct names")


def _filters(where):
    require(isinstance(where, dict) and all(_name(k) and v is not None for k, v in where.items()),
            "expected a table of exact non-null filters")


def _case_ids(spec, by):
    if by == "observation" or len(by) == 1:
        return
    for key in (*spec.get("roster", ()), *spec["examples"]):
        try:
            parts = decode(key)
        except ValueError:
            raise ValueError("expected canonical JSON array IDs in by order") from None
        require(isinstance(parts, list) and len(parts) == len(by) and case_id(*parts) == key,
                "expected canonical JSON array IDs in by order")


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
    if operation in ("patterns", "frequency") and "routes" in spec:
        query = spec["routes"]
        require(isinstance(query, dict) and set(query) <= {"source", "via", "exclude_labels"}
                and _name(query.get("source")), "expected routes with a source observation")
        if "via" in query:
            require(_name(query["via"]) and query["via"] != query["source"], "expected a distinct handoff")
        _names(query.get("exclude_labels", []), "exclude_labels", 0)
        base.add("routes")
    if operation == "frequency":
        fields = base | {"input", "question", "expected", "assumptions", "examples"}
        v2 = spec.get("schema") == "itl-frequency/v2"
        require((v2 or spec.get("schema") == "itl-frequency/v1")
                and fields <= set(spec) <= fields | {"roster", "context", "group_by"}
                and _name(spec["input"]) and re.fullmatch("[a-z][a-z0-9-]*", spec["input"])
                and _name(spec["assumptions"]), "expected a frequency declaration with input and assumptions")
        q = spec["question"]
        require(isinstance(q, dict) and set(q) - {"matches", "repeats", "same_as"} == {"kind", "by", "where", "measure"}
                and _name(q["kind"]) and _name(q["measure"]), "expected kind, by, where and measure")
        if q["by"] != "observation":
            _names(q["by"], "by")
            require(v2 or len(q["by"]) == 1, "use itl-frequency/v2 for multiple case fields")
            require(q["measure"] not in q["by"], "do not select cases by the measured outcome")
        _filters(q["where"])
        require(q["measure"] not in q["where"], "do not select cases by the measured outcome")
        values = spec["expected"]
        require(isinstance(values, list) and values and None not in values
                and len(set(map(encode, values))) == len(values), "expected distinct non-null outcomes")
        if "matches" in q:
            validate_match(q["matches"])
            require(all(type(v) is bool for v in values), "matches requires boolean expectations")
        if "same_as" in q:
            other = q["same_as"]
            require(v2 and _name(other) and other != q["measure"] and not {"matches", "repeats"}.intersection(q),
                    "same_as needs itl-frequency/v2 and a distinct field without matches or repeats")
            require(other not in q["where"] and (q["by"] == "observation" or other not in q["by"]),
                    "do not select cases by either measured outcome")
            require(all(type(v) is bool for v in values), "same_as requires boolean expectations")
        if "repeats" in q:
            require(v2 and q["repeats"] == "all" and q["by"] != "observation" and "matches" not in q,
                    "repeats needs itl-frequency/v2, all, case fields and no matches")
            require(all(type(v) is bool for v in values), "repeats requires boolean expectations")
        _names(spec["examples"], "examples", 0)
        _names(spec.get("context", []), "context", 0)
        if "group_by" in spec:
            _group_fields(spec["group_by"], spec.get("context", []))
        if "roster" in spec:
            _names(spec["roster"], "roster")
        _case_ids(spec, q["by"])
        return
    v2 = spec.get("schema") == "itl-inference-study/v2"
    require(operation == "patterns" and (v2 or spec.get("schema") == "itl-inference-study/v1"),
            "unsupported operation or question schema")
    fields = base | {"question", "measures", "compare", "examples"}
    selection = {"kind", "by", "arm", "arms", "measure"}
    if v2:
        fields.add("assumptions")
        if "when" in spec:
            fields.add("when")
        require(_name(spec.get("assumptions")), "describe the comparison assumptions")
        selection.add("where")
    require(fields <= set(spec) <= fields | {"roster", "input"}, "unexpected or missing study fields")
    if "input" in spec:
        require(_name(spec["input"]) and re.fullmatch("[a-z][a-z0-9-]*", spec["input"]),
                "expected a named input")
    q = spec["question"]
    require(isinstance(q, dict) and set(q) == selection
            and _name(q["kind"]) and _name(q["arm"]), "expected kind, by, arm, arms and measure")
    _names(q["by"], "by")
    require((v2 or len(q["by"]) == 1) and q["arm"] not in q["by"], "expected case fields distinct from arm")
    _names(q["arms"], "arms", 2)
    _names(spec["measures"], "measures")
    require(q["measure"] in spec["measures"], "default measure must be in measures")
    _names(spec["examples"], "examples", 0)
    if "roster" in spec:
        _names(spec["roster"], "roster")
    if v2:
        _filters(q["where"])
        require(q["arm"] not in q["where"], "select arms in arms, not where")
        require(set(spec["measures"]).isdisjoint([*q["by"], q["arm"], *q["where"]]),
                "do not select cases by any measured outcome")
        if "when" in spec:
            when = spec["when"]
            require(isinstance(when, dict) and when and when.keys() <= set(q["arms"]),
                    "when needs at least one declared arm")
            for conditions in when.values():
                _filters(conditions)
                require(conditions and q["arm"] not in conditions and conditions.keys().isdisjoint(q["where"]),
                        "use when for distinct fields outside the arm and observation filters")
        _case_ids(spec, q["by"])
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
    # A reference outcome may define a cohort after grouping. Never require
    # a particular result from the partner whose response is under study.
    for arm, conditions in spec.get("when", {}).items():
        if not conditions.keys().isdisjoint(spec["measures"]):
            require(all(left == arm for left, _ in pairs),
                    "a measured condition needs the same first arm in every comparison · put that arm first in --pair")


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


def _whole_choice(row):
    """Qualify a fresh observation before reading its fields on either end of a link."""
    preview = _preview(row)
    if preview["state"] != "complete":
        row["facts"].pop("choice", None)
        row["gaps"]["choice"] = preview["reason"]
    return row


def _arm_context(spec):
    if "when" in spec:
        return {arm: sorted(fields) for arm, fields in spec["when"].items()}


def _pattern_prepare(q, arm_context):
    # V1 qualified only the measured value. Keep old results replayable.
    if q["measure"] == "choice":
        return _whole_choice
    if arm_context and any("choice" in fields for fields in arm_context.values()):
        return _whole_choice
    if "where" in q and ("choice" in q["where"] or "choice" in q["by"] or q["arm"] == "choice"):
        return _whole_choice


def _pair_fields(h, spec, groups):
    """Find fields separating one ambiguous case without returning their values."""
    q = spec["question"]
    for slots in groups.values():
        if len(slots) != 2 or not 2 <= max(map(len, slots.values())) <= 16:
            continue
        left, right = ([h[r["id"]]["facts"] for r in records] for records in slots.values())
        candidates = set.intersection(*(set(row) for row in left + right))
        candidates.difference_update(q["by"], q["where"], spec["measures"], {q["arm"], "choice"})
        for field in sorted(candidates):
            if any(row[field] is None for row in left + right):
                continue
            a, b = ({encode(row[field]) for row in rows} for rows in (left, right))
            if len(a) == len(left) and len(b) == len(right) and not a.isdisjoint(b):
                yield field
        return


def preview_pair(h, spec):
    """Check a new pair's fields and coverage before a reader keeps a draft."""
    validate(spec)
    require(spec["schema"] == "itl-inference-study/v2" and "roster" not in spec
            and len(spec["question"]["arms"]) == 2, "expected one observed pair")
    q = spec["question"]
    context = _arm_context(spec)
    prepare = _pattern_prepare(q, context)
    unseen = {*q["by"], *q["where"], q["arm"], *spec["measures"]}
    for fields in (context or {}).values():
        unseen.update(fields)

    def check(row):
        if unseen:
            unseen.difference_update(row["facts"], row["gaps"])
        return prepare(row) if prepare else row

    detail = h.pattern_readings(**q, prepare=check, arm_context=context)
    groups = detail["groups"]
    if unseen:
        hint = " · the second --template argument is the field to compare" if q["measure"] in unseen else ""
        raise ValueError(f"unknown kind or fields · check questions fields for {q['kind']} {sorted(unseen)}{hint}")
    if not groups:
        # Offer field names for the requested labels, never sample other values.
        found = {arm: set() for arm in q["arms"]}
        for key in h.ids(q["kind"]):
            for field, value in h[key]["facts"].items():
                if isinstance(value, str) and value in found and field != "choice":
                    found[value].add(field)
        hints = [f"{label!r} occurs in {sorted(keys)}" for label, keys in found.items() if keys]
        raise ValueError(" · ".join(["no matching cases · check --by and --where",
                         f"inspect --values {q['kind']} {q['arm']}", *hints]))
    missing = {arm: sum(arm not in row for row in groups.values()) for arm in q["arms"]}
    duplicate = sum(any(len(records) > 1 for records in row.values()) for row in groups.values())
    preview = dict(cases=len(groups), missing=missing, duplicates=duplicate,
                   excluded=len(detail["excluded"]), unknown=len(detail["unknown"]))
    if context:
        membership = _eligibility(groups, spec["when"])
        preview["eligibility"] = membership["counts"]
        preview["eligible_missing"] = {
            arm: sum(arm not in groups[k] for k, state in membership["states"].items() if state == "eligible")
            for arm in q["arms"]}
    if duplicate:
        candidates = list(_pair_fields(h, spec, groups))
        if candidates:
            preview.update(kind=q["kind"], distinct_fields=candidates)
    return preview


def _grouped(h, q, context, observations, baseline=None, arm_context=None):
    """Share a scan within one crossing, before applying a roster or judging outcomes."""
    if observations is not None:
        key = h.revision, encode([q, context, arm_context])
        if key in observations:
            return observations[key]
    if context is None:
        prepare = _pattern_prepare(q, arm_context)
        also = None
        if baseline is not None and observations is not None and prepare is _pattern_prepare(baseline, arm_context):
            other = h.revision, encode([baseline, None, arm_context])
            if other not in observations:
                also = baseline["measure"]
        detail = h.pattern_readings(**q, prepare=prepare, also=also, arm_context=arm_context)
        if also is not None:
            groups = detail.pop("also")
            observations[other] = dict(detail, groups=groups)
    else:
        fields = {q["measure"], *q["where"], *context, q.get("matches", {}).get("field"), q.get("same_as")}
        if q["by"] != "observation":
            fields.update(q["by"])
        prepare = _whole_choice if "choice" in fields else None
        detail = h.readings(**q, context=context, prepare=prepare)
    if observations is not None:
        observations[key] = detail
    return detail


def _frequency_reading(reading, totals):
    """By default require a unique record. Only an explicit repeat study pools them."""
    records = reading["records"]
    if totals is None:
        if not records:
            return None, "no matching record"
        if len(records) > 1:
            return None, "multiple matching records"
        return records[0]["value"], records[0].get("gap")
    detail = reading["repeats"] = repeat_summary(records)
    totals["singletons"] += len(records) == 1
    totals["measured"] += detail["measured"]
    totals["gaps"] += detail["gaps"]
    for state, count in detail["pairs"].items():
        totals["pairs"][state] += count
    if detail["first_change"]:
        return False, None
    if not records:
        return None, "no matching record"
    if len(records) == 1:
        return None, "only one matching record"
    if detail["gaps"]:
        return None, "missing repeated value"
    return True, None


def _frequency(h, spec, observations):
    """Count cases once. Keep occurrences and gaps even when no value qualifies."""
    q = spec["question"]
    context = spec.get("context", [])
    selection = q.copy()
    repeats = selection.pop("repeats", None)
    detail = _grouped(h, selection, context, observations)
    groups = detail["groups"] if observations is None else detail["groups"].copy()
    roster = spec["roster"].copy() if "roster" in spec else sorted(groups)
    require(roster, "no matching case IDs in this inventory")
    buckets = {encode(v): dict(value=deepcopy(v), expected=True, ids=[]) for v in spec["expected"]}
    cases, unresolved, unexpected = {}, [], []
    totals = None
    if repeats:
        totals = dict(singletons=0, measured=0, gaps=0, pairs=dict(same=0, changed=0, unresolved=0))
    for case in roster:
        reading = cases[case] = dict(records=groups.pop(case, []))
        value, reason = _frequency_reading(reading, totals)
        if value is None:
            unresolved.append(case)
            reading.update(state="unresolved", reason=reason)
            continue
        raw = encode(value)
        if raw not in buckets:
            buckets[raw] = dict(value=value, expected=False, ids=[])
        bucket = buckets[raw]
        bucket["ids"].append(case)
        if not bucket["expected"]:
            unexpected.append(case)
        state = "expected" if bucket["expected"] else "unexpected"
        reading.update(state=state, value=value, reason=None)
    counts = dict(expected=len(roster) - len(unresolved) - len(unexpected),
                  unexpected=len(unexpected), unresolved=len(unresolved))
    result = dict(base=h.revision, policy_sha256=pin(encode(spec)), selection=deepcopy(q), context=context.copy(),
                assumptions=spec["assumptions"], population="planned" if "roster" in spec else "observed",
                roster=roster, cases=cases, counts=counts, example_order=spec["examples"].copy(),
                distribution=[dict(b, count=len(b["ids"])) for b in buckets.values()],
                unexpected_ids=unexpected, unresolved_ids=unresolved, outside=groups,
                excluded=detail["excluded"], unknown=detail["unknown"])
    if "linked" in detail:
        result["linked"] = detail["linked"]
    if repeats:
        result["repeats"] = totals
    return result


def linked_fields(answer, records):
    """Return only the linked fields actually consulted for these readings."""
    return {r["compared_to"]: answer["linked"][r["compared_to"]] for r in records if "compared_to" in r}


def field_values(h, kind, field, *, where=None):
    """Explicitly read one field's distribution with the catalog's preview limits."""
    if where is not None:
        _filters(where)
    if field != "choice" and not (where and "choice" in where):
        return h.value_counts(kind, field, where=where)

    # A synthetic gap explains a missing choice on an individual record.
    # It cannot establish that this kind records choices at all.
    recorded = False

    def qualify(row):
        nonlocal recorded
        recorded = recorded or "choice" in row["facts"] or "choice" in row["gaps"]
        return _whole_choice(row)

    table = h.value_counts(kind, field, where=where, prepare=qualify)
    require(recorded, f"unknown kind or field · check questions fields for {kind} ['choice']")
    return table


def record_fields(h, key):
    """Show one observation and the sources it links to, without expanding its ancestry."""
    require(_name(key) and key in h, "expected a record ID from this inventory, not a case key")
    row = h[key]
    if "choice" in row["facts"]:
        _whole_choice(row)
    sources = {}
    for link in row["links"]:
        parent = link[1]
        if parent not in sources:
            item = h[parent]
            sources[parent] = {k: item[k] for k in ("source", "kind", "mode")}
    return dict(revision=h.revision, record=row, sources=sources)


def fields(h, *, kind=None):
    """Describe the recorded vocabulary without sampling values or inferring an expectation."""
    kinds = {}
    rows = h.rows() if kind is None else (h[key] for key in h.ids(kind))
    for row in rows:
        data = kinds.setdefault(row["kind"], dict(records=0, fields={}, links={}))
        data["records"] += 1
        # Even an entirely empty or missing set of requirements can
        # belong to a named plan. Citation labels alone cannot tell us.
        groups = row["facts"].get("groups")
        if row["kind"] == "case" and isinstance(groups, dict):
            plans = data.setdefault("support_groups", {})
            for group in groups:
                if _name(group):
                    stats = plans.setdefault(group, dict(records=0))
                    stats["records"] += 1
        for key, value in row["facts"].items():
            field = data["fields"].setdefault(key, dict(present=0, gaps=0))
            field["gaps" if value is None else "present"] += 1
        for key in row["gaps"]:
            data["fields"].setdefault(key, dict(present=0, gaps=0))["gaps"] += 1
        counts = Counter((link[0], link[2]) for link in row["links"])
        for (relation, label), count in counts.items():
            group = data["links"].setdefault((relation, label),
                dict(relation=relation, label=label, occurrences=0, records=0, multiple=0))
            group["occurrences"] += count
            group["records"] += 1
            group["multiple"] += count > 1
    for data in kinds.values():
        data["links"] = list(data["links"].values())
    return kinds


def _group_fields(fields, context):
    _names(fields, "group_by")
    require(set(fields) <= set(context),
            "choose group_by fields from declared context · " + (", ".join(context) or "no context declared"))


def _group_key(records, fields):
    """A duplicate may identify its group without settling the outcome."""
    if not records:
        return None, "no matching record"
    first = None
    for record in records:
        values = record["context"]
        for field in fields:
            if field not in values:
                return None, f'{record["id"]} · {field} · {record["context_gaps"][field]}'
        # Common single-column labels can be used directly. Bytes from
        # canonical JSON keep every other key distinct, including 0 and false.
        label = values[fields[0]]
        key = label if len(fields) == 1 and isinstance(label, (str, bool)) else encode([values[f] for f in fields])
        if first is not None and first != key:
            return None, "conflicting group values"
        first = key
    return first, None


def breakdown(answer, fields):
    """Partition one frequency roster by cited context, without reselecting records."""
    _group_fields(fields, answer["context"])
    groups, membership, unassigned = {}, {}, {}
    for case in answer["roster"]:
        row = answer["cases"][case]
        key, reason = _group_key(row["records"], fields)
        if reason:
            unassigned[case] = reason
        if key not in groups:
            values = decode(key) if isinstance(key, bytes) else [key]
            groups[key] = dict(key=None if key is None else values,
                               counts=dict(expected=0, unexpected=0, unresolved=0), distribution=[], ids=[])
        membership[case] = key
        group = groups[key]
        group["ids"].append(case)
        group["counts"][row["state"]] += 1

    # Visit observed combinations only. Even when both dimensions are unique
    # to a case, never construct the product of group and outcome counts.
    for bucket in answer["distribution"]:
        counts = Counter(membership[case] for case in bucket["ids"])
        for key, count in counts.items():
            groups[key]["distribution"].append(dict(value=deepcopy(bucket["value"]),
                                                    expected=bucket["expected"], count=count))
    return dict(fields=fields.copy(), groups=list(groups.values()), unassigned=unassigned)


def _compare_groups(left, right):
    """Align only identical dimensions. Keep membership changes apart from outcome changes."""
    a, b = left.get("breakdown"), right.get("breakdown")
    fields = [s["fields"] if s else [] for s in (a, b)]
    if fields[0] != fields[1]:
        return dict(fields=fields, unavailable="different group fields", summaries=[a, b])
    before, after = ({encode(g["key"]): g for g in s["groups"]} for s in (a, b))
    groups, moves = [], set()
    for raw in dict.fromkeys([*before, *after]):
        x, y = before.get(raw), after.get(raw)
        old, new = (dict.fromkeys(g["ids"]) if g else {} for g in (x, y))
        entered = [k for k in new if k not in old]
        exited = [k for k in old if k not in new]
        moves.update(k for k in exited if k in right["cases"])
        reclassified = [k for k in old if k in new and left["cases"][k]["state"] != right["cases"][k]["state"]]
        groups.append(dict(key=(x or y)["key"], before=x and x["counts"], after=y and y["counts"],
                           entered=entered, exited=exited, reclassified=reclassified))
    return dict(fields=fields, groups=groups, moved=[k for k in left["roster"] if k in moves])


def case_records(answer, case):
    """Iterate just the cited targets in question order. Keep duplicate readings."""
    row = answer["cases"][case]
    if "arms" in answer:
        for arm in answer["arms"]:
            yield from row[arm]
    else:
        yield from row["records"]


def case_targets(answer, case):
    """Starts for an upstream walk, including explicitly consulted contextual records."""
    row = answer["cases"].get(case)
    if row is None:
        return []
    if "view" in answer:
        # Only this group's visible readings and recorded gaps. Following
        # every citation on a case would mix groups and unhide withdrawals.
        visible = set(row["visible"])
        gaps = answer.get("gap_sources", {})
        return [k for k in row["inputs"] if k in visible or k in gaps]
    records = list(case_records(answer, case))
    targets = [r["id"] for r in records]
    match = answer.get("selection", {}).get("matches")
    if match and match["relation"] not in DEPENDENCIES:
        # A question can read a field on a reference. That makes the
        # referenced row a separate start, never a dependency edge.
        targets.extend(linked_fields(answer, records))
    return list(dict.fromkeys(targets))


def compare_inputs(before, left, after, right, *, case=None, values_for=None):
    """Scan aligned studies or inspect one case. Honor each study's recorded view."""
    require(values_for is None or case is not None, "select one case to inspect changed values")
    for h, row in ((before, left), (after, right)):
        revision = h.revision
        for data, key in ((row, "revision"), (row, "base"), (row.get("view", {}), "base")):
            require(data.get(key, revision) == revision, "study and inventory revisions differ")
    cuts = dict(without=left.get("view", {}).get("without", ()),
                later_without=right.get("view", {}).get("without", ()))
    if case is not None:
        require(case in left["cases"] or case in right["cases"], "case outside both rosters")
        delta = before.compare_upstream(after, case_targets(left, case),
                                        later_targets=case_targets(right, case), **cuts)
        if values_for is not None:
            edits = delta["changed"].get(values_for, {})
            require("facts" in edits or "gaps" in edits,
                    "select a record reached on both sides with changed facts or gaps")

            def values(record):
                return {group: {k: record[group][k] for k in edits.get(group, ()) if k in record[group]}
                        for group in ("facts", "gaps")}

            delta["values"] = dict(record=values_for, before=values(before[values_for]), after=values(after[values_for]))
        return delta

    def roster(answer):
        return {k: case_targets(answer, k) for k in answer["roster"]}

    return before.scan_upstream(after, roster(left), later_cases=roster(right), **cuts)


def route_detail(routes, ids):
    """Expand paths only for the selected records. The saved result shares prefixes."""
    def step(hop):
        key = hop["id"]
        record = routes["nodes"][key]
        return dict(hop, source=record["source"], mode=record["mode"], capture=record.get("capture"))

    # Even one ambiguous slot can have thousands of targets at the end
    # of a long shared chain. Keep this presentation separate from replay.
    records = []
    keys = list(ids)
    for key in keys[:6]:
        paths = {}
        for label, side in (("through", True), ("bypass" if routes["via"] else "path", False)):
            hops = route_path(routes, key, through=side)
            if len(hops) > 12:
                hops = hops[:6] + [dict(omitted=len(hops)-12)] + hops[-6:]
            paths[label] = [step(hop) if "id" in hop else hop for hop in hops]
        records.append(dict(id=key, state=routes["targets"][key], gaps=routes["nodes"][key].get("gaps"),
                            paths=paths))
    return dict(records=records, omitted=len(keys)-len(records))


def _route_query(spec, args):
    query = dict(spec.get("routes", {}))
    query.update((k, args[k]) for k in ("source", "via") if k in args)
    return query


def _with_routes(h, spec, args, answer, index):
    query = _route_query(spec, args)
    if query:
        require("source" in query, "--via requires a source")
        require(index is None or index.ledger is h, "expected an index on this inventory")
        ids = (r["id"] for case in answer["roster"] for r in case_records(answer, case))
        reader = h if index is None else index
        answer["routes"] = reader.source_paths(targets=ids, **query)
    return answer


def _path_keys(routes, intern, targets):
    """Intern both forests together. A shared prefix costs one comparison, even on a chain."""
    cache = {}
    for target in targets:
        for column in ("bypass", "through"):
            key, side = target, column
            pending = []
            while (key, side) not in cache:
                hop = routes["nodes"][key].get(side)
                if hop is None:
                    cache[key, side] = 0
                    break
                require(len(pending) < len(routes["nodes"]), "invalid route")
                pending.append((key, side, hop))
                if key == routes["via"]:
                    side = "bypass"
                key = hop["link"][1]
            prefix = cache[key, side]
            for child, field, hop in reversed(pending):
                token = (prefix, child, encode(hop))
                prefix = cache[child, field] = intern.setdefault(token, len(intern) + 1)
    return cache


def _compare_routes(left, right, delta):
    first, second = left.get("routes"), right.get("routes")
    if first is None and second is None:
        return delta

    def settings(routes):
        if routes is not None:
            return {k: routes[k] for k in ("source", "via", "exclude_labels")}

    queries = [settings(first), settings(second)]
    delta["same"]["routes"] = queries[0] == queries[1]
    result = delta["routes"] = dict(queries=queries, counts=[r and r["counts"] for r in (first, second)])
    if first is None or second is None:
        result["unavailable"] = "One answer did not request routes."
        return delta
    a, b = first["targets"], second["targets"]
    changed = {k: [a[k], b[k]] for k in a if k in b and a[k] != b[k]}
    stable = [k for k in a if k in b and k not in changed]
    intern = {}
    x, y = _path_keys(first, intern, stable), _path_keys(second, intern, stable)
    paths = {}
    for key in stable:
        sides = [s for s in ("bypass", "through") if x[key, s] != y[key, s]]
        if sides:
            paths[key] = sides
    result.update(added=[k for k in b if k not in a], removed=[k for k in a if k not in b],
                  reclassified=changed, witness_changed=paths)
    touched = set(changed) | set(paths) | set(result["added"]) | set(result["removed"])
    result["cases"] = list(dict.fromkeys(case for answer in (left, right) for case in answer["roster"]
                                         if any(r["id"] in touched for r in case_records(answer, case))))
    if "citation_only" in delta:
        moved = set(result["cases"])
        delta["citation_only"] = [k for k in delta["citation_only"] if k not in moved]
    return delta


def _same_reading(x, y):
    # When both classifications share the very same observations there
    # is no need to serialize every nested record twice to check its types.
    return x == y and (all(v is y[k] for k, v in x.items()) or encode(x) == encode(y))


def compare_frequency(left, right):
    """Compare the reported values and the reviewer's expectations separately."""
    q, r = left["selection"], right["selection"]
    require(q["by"] == r["by"] and q["kind"] == r["kind"],
            "different case keys or kinds · align identities in Python first")

    def expectations(answer):
        return {encode(b["value"]) for b in answer["distribution"] if b["expected"]}

    same = dict(inventory=left["base"] == right["base"], question=left["policy_sha256"] == right["policy_sha256"],
                population=left["roster"] == right["roster"] and left["population"] == right["population"],
                filters=encode(q["where"]) == encode(r["where"]), measure=q["measure"] == r["measure"],
                expectations=expectations(left) == expectations(right), context=left["context"] == right["context"])
    linked, revised = {}, set()
    for field in ("repeats", "same_as"):
        if field in q or field in r:
            same[field] = q.get(field) == r.get(field)
    if "matches" in q or "matches" in r:
        same["matches"] = q.get("matches") == r.get("matches")
        before, after = left.get("linked", {}), right.get("linked", {})
        for key in dict.fromkeys([*before, *after]):
            x, y = before.get(key), after.get(key)
            if x is None or y is None or not _same_reading(x, y):
                linked[key] = dict(before=x, after=y)
                if x is None or y is None or not _same_reading(dict(x, source=y["source"]), y):
                    revised.add(key)
    a, b = left["cases"], right["cases"]
    both_expected = 0
    added = [k for k in right["roster"] if k not in a]
    removed = [k for k in left["roster"] if k not in b]
    gained, lost, changed, flagged, cleared, details = [], [], [], [], [], {}
    citation_only = []
    for k in [*left["roster"], *added]:
        x, y = a.get(k), b.get(k)
        if x and y:
            if x["state"] == "unresolved":
                if y["state"] != "unresolved":
                    gained.append(k)
            elif y["state"] == "unresolved":
                lost.append(k)
            else:
                if x["state"] == y["state"] == "expected":
                    both_expected += 1
                if not same_value(x["value"], y["value"]):
                    changed.append(k)
                if x["state"] != y["state"]:
                    (flagged if y["state"] == "unexpected" else cleared).append(k)
            # Python equality alone can conflate 0 and false, even in nested context.
            links = [row["compared_to"] for row in x["records"] if row.get("compared_to") in linked] if linked else ()
            if not links and _same_reading(x, y):
                continue
            # A journal export cites its head on every row. Keep both
            # citations, but distinguish them from changes to the readings.
            rows, other = x["records"], y["records"]
            if len(rows) == len(other) and revised.isdisjoint(links) and (
                    links or any(i["source"] != j["source"] for i, j in zip(rows, other))):
                aligned = dict(x, records=[dict(i, source=j["source"]) for i, j in zip(rows, other)])
                if aligned == y and encode(aligned) == encode(y):
                    citation_only.append(k)
        details[k] = dict(before=x, after=y)
    scope = {}
    for field in ("excluded", "unknown", "outside"):
        before, after = left[field], right[field]
        if encode(before) != encode(after):
            scope[field] = dict(before=before, after=after)
    delta = dict(same=same, sizes=[len(a), len(b)], added=added, removed=removed, gained=gained, scope=scope,
                 lost=lost, changed=changed, flagged=flagged, cleared=cleared, details=details,
                 both_expected=both_expected, citation_only=citation_only, counts=[left["counts"], right["counts"]])
    if "matches" in same:
        delta["linked"] = linked
    if "repeats" in same:
        delta["repeats"] = [left.get("repeats"), right.get("repeats")]
    if "breakdown" in left or "breakdown" in right:
        delta["breakdown"] = _compare_groups(left, right)
        same["group_by"] = "unavailable" not in delta["breakdown"]
    return _compare_routes(left, right, delta)


def compare_patterns(left, right, *, left_spec, right_spec):
    """Compare evaluated readings, keeping the original declarations beside v1 answers.

    The v1 calculation alone does not identify the case field or inventory.
    Catalog rows carry the checked revision. Plain evaluate() results do not.
    """
    for spec, answer in ((left_spec, left), (right_spec, right)):
        validate(spec)
        require(spec["operation"] == "patterns" and spec["question"]["arms"] == answer["arms"]
                and spec["compare"] == [[p["left"], p["right"]] for p in answer["pairs"]]
                and answer["measure"] in spec["measures"], "supply the corresponding study declaration")
        selection = dict(spec["question"], measure=answer["measure"]) if "where" in spec["question"] else None
        require(encode(selection) == encode(answer.get("selection")), "supply the matching selection and filters")
        require(encode(spec.get("when")) == encode(answer.get("when")), "supply the matching case conditions")
    q, r = left_spec["question"], right_spec["question"]
    require(all(q[k] == r[k] for k in ("kind", "by", "arm")),
            "different case keys, kinds or arm fields · align identities in Python first")
    same = dict(inventory=left["revision"] == right["revision"] if "revision" in left and "revision" in right else None,
                question=encode(left_spec) == encode(right_spec), measure=left["measure"] == right["measure"],
                population=left["population"] == right["population"] and left["roster"] == right["roster"],
                arms=left["arms"] == right["arms"], pairs=left_spec["compare"] == right_spec["compare"])
    a, b = left["cases"], right["cases"]
    if "where" in q or "where" in r:
        same["filters"] = encode(q.get("where", {})) == encode(r.get("where", {}))
    added = [k for k in right["roster"] if k not in a]
    removed = [k for k in left["roster"] if k not in b]
    common = [k for k in left["roster"] if k in b]
    changes, moved = {}, set()
    if "when" in left or "when" in right:
        same["when"] = encode(left.get("when")) == encode(right.get("when"))
        before, after = (_membership(row) for row in (left, right))
        shared = []
        for k in common:
            x, y = before.get(k, "eligible"), after.get(k, "eligible")
            if x != y:
                changes.setdefault((x, y), []).append(k)
                moved.add(k)
            elif x == "eligible":
                shared.append(k)
        common = shared
        same["eligibility"] = not (changes or added or removed)
    details = {}
    for k in [*left["roster"], *added]:
        x, y = a.get(k), b.get(k)
        if x is None or y is None or k in moved or not _same_reading(x, y):
            details[k] = dict(before=x, after=y)

    def indexed(answer):
        return {(p["left"], p["right"]): p for p in answer["pairs"]}

    first, second = indexed(left), indexed(right)
    pairs = []
    for key in dict.fromkeys([*first, *second]):
        before, after = first.get(key), second.get(key)
        pair = dict(left=key[0], right=key[1], before=before, after=after)
        pairs.append(pair)
        if before is None or after is None:
            continue  # A new comparison is not a newly resolved case.
        old_gap, new_gap = set(before["unresolved_ids"]), set(after["unresolved_ids"])
        old_diff, new_diff = set(before["changed_ids"]), set(after["changed_ids"])
        gained, lost, different, equal = [], [], [], []
        for k in common:
            if k in old_gap:
                if k not in new_gap:
                    gained.append(k)
            elif k in new_gap:
                lost.append(k)
            elif (k in old_diff) != (k in new_diff):
                (different if k in new_diff else equal).append(k)
        pair.update(gained=gained, lost=lost, became_different=different, became_equal=equal,
                    both_different=[k for k in common if k in old_diff and k in new_diff])
        if "eligibility" in same:
            for field, reading in (("entered", after), ("left_eligible", before)):
                pair[field] = {state: [k for k in reading[state + "_ids"] if k in moved]
                               for state in ("changed", "same", "unresolved")}
    scope = {k: dict(before=left[k], after=right[k]) for k in ("excluded", "unknown") if left[k] != right[k]}
    delta = dict(same=same, sizes=[len(a), len(b)], added=added, removed=removed,
                 measures=[left["measure"], right["measure"]], pairs=pairs, details=details, scope=scope)
    if "eligibility" in same:
        delta["eligibility"] = dict(counts=[r["eligibility"]["counts"] if "eligibility" in r
                                            else dict(eligible=len(r["roster"]), excluded=0, unknown=0)
                                            for r in (left, right)],
                                    transitions=[dict(before=x, after=y, ids=ids) for (x, y), ids in changes.items()])
    return _compare_routes(left, right, delta)


def _eligibility(cases, when):
    """Test the unique records after grouping. A known mismatch settles a conjunction."""
    def classify(slots):
        state = "eligible"
        for arm, conditions in when.items():
            records = slots.get(arm, ())
            if len(records) != 1:
                state = "unknown"
                continue
            observed = records[0]["context"]
            for field, expected in conditions.items():
                if field not in observed:
                    state = "unknown"
                elif not same_value(observed[field], expected):
                    return "excluded"
        return state

    states = {case: classify(slots) for case, slots in cases.items()}
    counts = Counter(eligible=0, excluded=0, unknown=0)
    counts.update(states.values())
    return dict(states=states, counts=dict(counts))


def _membership(answer):
    return answer.get("eligibility", {}).get("states", {})


def _ordered_readings(answer):
    # Reuse the reported partitions. A case contributes one joint reading
    # even if an arm belongs to several comparisons.
    states = {k: [] for k in answer["roster"]}
    for pair in answer["pairs"]:
        for state in ("same", "changed", "unresolved"):
            entry = (pair["left"], pair["right"], state)
            for key in pair[state + "_ids"]:
                states[key].append(entry)
    eligibility = _membership(answer)

    def reading(key):
        if key not in states:
            return None
        if eligibility.get(key, "eligible") != "eligible":
            return eligibility[key]
        problems = {}
        for left, right, state in states[key]:
            if state != "unresolved":
                continue
            for arm in (left, right):
                records = answer["cases"][key][arm]
                if not records:
                    problems[arm] = ("absent", None)
                elif len(records) > 1:
                    problems[arm] = ("duplicate", None)
                elif "gap" in records[0]:
                    problems[arm] = ("gap", records[0]["gap"])
        return tuple(states[key]), tuple(problems.items())

    return reading


def _outcome_key(case):
    # Use strings directly on the common path. For every other value
    # canonical bytes keep typed JSON distinct, including nested false vs 0.
    def typed(value):
        return value if value is None or isinstance(value, str) else encode(value)

    if case is None:
        return None
    return case["state"], typed(case.get("value")), typed(case.get("reason"))


def _group_reading(key, ordered):
    if key is None:
        return None
    if not ordered:
        return {field: decode(v) if isinstance(v, bytes) else v
                for field, v in zip(("state", "value", "reason"), key) if v is not None}
    if isinstance(key, str):
        return dict(eligibility=key)
    pairs, problems = key
    return dict(pairs=list(map(list, pairs)),
                problems={arm: dict(state=status, reason=reason) if reason else dict(state=status)
                          for arm, (status, reason) in problems})


def case_groups(answer, other=None):
    """Partition one roster or two aligned rosters by their actual readings.

    Pass results of evaluate() or Study.answer(). As in a comparison, supply
    the same case identities on both sides. Old ordered results don't carry
    their key fields, so check their declarations with compare_patterns first.
    None in a group means outside that roster, never a missing measurement.
    """
    rows = [answer] if other is None else [answer, other]
    require(all("cases" in r and "roster" in r for r in rows), "choose a question with cases")
    if other is not None:
        require(all((k in answer) == (k in other) for k in ("pairs", "view")),
                "choose answers to the same kind of question")
        if "selection" in answer and "selection" in other:
            require(all(answer["selection"].get(k) == other["selection"].get(k) for k in ("kind", "by", "arm")),
                    "different case keys, kinds or arm fields · align identities in Python first")
    ordered = "pairs" in answer
    columns = [_ordered_readings(row) for row in rows] if ordered else []
    roster = dict.fromkeys(k for row in rows for k in row["roster"])
    groups = {}
    for key in roster:
        if ordered:
            signature = tuple(read(key) for read in columns)
        else:
            signature = tuple(_outcome_key(row["cases"].get(key)) for row in rows)
        if signature not in groups:
            readings = [_group_reading(k, ordered) for k in signature]
            groups[signature] = dict(number=len(groups) + 1, readings=readings, ids=[])
        groups[signature]["ids"].append(key)
    return dict(size=len(roster), groups=list(groups.values()))


def _pair_state(slots, first, second):
    left, right = _value(slots[first]), _value(slots[second])
    if left is None or right is None:
        return "unresolved"
    return "same" if same_value(left, right) else "changed"


def _slots(groups, case, arms):
    records = groups.get(case, {})
    return {a: records.get(a, []) for a in arms}


def _comparison(h, spec, measure, observations):
    q = dict(spec["question"], measure=measure)
    baseline = spec["question"] if measure != spec["question"]["measure"] else None
    detail = _grouped(h, q, None, observations, baseline, _arm_context(spec))
    groups = detail["groups"]

    # Pairwise uses all cases seen on any arm. A case seen only on a third
    # arm is unresolved on the first two. A plan can supply entirely unseen IDs.
    roster = spec["roster"] if "roster" in spec else sorted(groups)
    require(roster, "no matching case IDs in this inventory")
    require(groups.keys() <= set(roster), "inventory has cases outside the roster")
    absent = [case for case in roster if case not in groups]
    cases = {case: _slots(groups, case, q["arms"]) for case in roster}
    selection = dict(selection=deepcopy(q), assumptions=spec["assumptions"]) if "where" in q else {}
    eligible = cases
    if "when" in spec:
        eligibility = _eligibility(cases, spec["when"])
        selection.update(when=deepcopy(spec["when"]), eligibility=eligibility)
        eligible = {k: cases[k] for k, state in eligibility["states"].items() if state == "eligible"}
    pairs = []
    for first, second in spec["compare"]:
        pair = dict(left=first, right=second)
        pairs.append(pair)
        ids = dict(changed=[], same=[], unresolved=[])
        for case, slots in eligible.items():
            ids[_pair_state(slots, first, second)].append(case)
        for status, members in ids.items():
            pair[status] = len(members)
            pair[status + "_ids"] = members
    examples = {case: [_value(cases[case][arm]) for arm in q["arms"]]
                for case in spec["examples"] if case in cases}
    return dict(**selection, measure=measure, arms=q["arms"].copy(), pairs=pairs, cases=cases,
                excluded=detail["excluded"], unknown=detail["unknown"],
                population="planned" if "roster" in spec else "observed",
                roster=roster.copy(), absent_ids=absent, examples=examples,
                example_order=spec["examples"].copy(),
                missing_examples=[case for case in spec["examples"] if case not in cases])


def _example_readings(h, spec, keys, view):
    """Project the selected cases from one ordinary calculation, including abstentions."""
    op = spec["operation"]
    require(op in ("support", "frequency", "patterns"), "choose a question with cases")
    require(isinstance(view, dict) and (not view or op == "support" and len(view) == 1
            and view.keys() <= {"without", "without_origin"}), "only support examples accept a withdrawal")
    for field, ids in view.items():
        _names(ids, field)
    row = evaluate(h, spec, view)
    cases = {}
    for key in keys:
        case = row["cases"].get(key)
        if case is None:
            continue
        if op == "patterns":
            cases[key] = dict(eligibility=_membership(row).get(key, "eligible"), arms=case, pairs=[])
        else:
            reading = cases[key] = {k: v for k, v in case.items()
                                    if k in ("state", "value", "possible", "inputs", "gaps", "repeats") or k == "reason" and v}
            if op == "frequency":
                # Keep repeated record IDs and link positions. Leave unrelated context in the fixture.
                reading["records"] = [{k: r[k] for k in ("id", "links", "compared_to", "gap", "values", "gaps") if k in r}
                                      for r in case["records"]]
    # Read the classifications that were actually reported. Scan each partition
    # once, even if every case was requested.
    for pair in row.get("pairs", ()):
        for state in ("same", "changed", "unresolved"):
            for key in pair[state + "_ids"]:
                if key in cases:
                    cases[key]["pairs"].append([pair["left"], pair["right"], state])
    if "breakdown" in row:
        for group in row["breakdown"]["groups"]:
            for key in group["ids"]:
                if key in cases:
                    cases[key]["group"] = dict(zip(row["breakdown"]["fields"], group["key"])) if group["key"] else None
    return cases


def case_examples(h, spec, cases, *, view=None):
    """Propose expectations for review on a fixed inventory. No paths or execution settings."""
    _names(cases, "cases")
    view = {} if view is None else deepcopy(view)
    readings = _example_readings(h, spec, cases, view)
    for key in cases:
        require(key in readings, f"case outside the roster · {key}")
    return dict(schema="itl-case-examples/v1", inventory_sha256=h.revision, operation=spec["operation"],
                view=view, cases=readings)


def check_examples(h, spec, examples):
    """Recalculate independently of the expected values. A dropped case always fails."""
    require(isinstance(examples, dict) and set(examples) == {"schema", "inventory_sha256", "operation", "view", "cases"}
            and examples["schema"] == "itl-case-examples/v1" and isinstance(examples["cases"], dict),
            "expected itl-case-examples/v1")
    require(examples["inventory_sha256"] == h.revision, "example inventory pin mismatch · supply the original fixture")
    require(examples["operation"] == spec["operation"], "different example operation")
    expected = examples["cases"]
    _names(list(expected), "cases")
    actual = _example_readings(h, spec, expected, examples["view"])
    return [dict(case=k, expected=v, actual=actual.get(k),
                 status="ok" if k in actual and encode(v) == encode(actual[k]) else "mismatch")
            for k, v in expected.items()]


def template(spec, args):
    """Make a portable declaration from a resolved question and its overrides.

    Keep the declared input default. The actual cutoff and any withdrawals
    belong to a particular investigation, never to a new team default.
    """
    validate(spec)
    op = spec["operation"]
    require(op in ("frequency", "patterns", "support"), "choose a frequency, patterns or support answer")
    trial = _settings(spec, args)
    validate(trial)
    return trial


def _settings(spec, args):
    trial = deepcopy(spec)
    op = spec["operation"]
    if op == "frequency" and "group_by" in args:
        trial["group_by"] = deepcopy(args["group_by"])
    if op == "patterns" and "measure" in args:
        trial["question"]["measure"] = args["measure"]
    if op != "support":
        for field in ("source", "via"):
            if field in args:
                trial.setdefault("routes", {})[field] = args[field]
    return trial


def _compare(left, right, first, second):
    op = first["operation"]
    require(op == second["operation"], "choose answers to the same kind of question")
    if op == "patterns":
        return compare_patterns(left, right, left_spec=first, right_spec=second)
    if op == "frequency":
        return compare_frequency(left, right)
    from itl_support import compare
    return compare(left, right)


def setting_changes(left, right):
    """Compare two (declaration, arguments) pairs independent of evidence views.

    These are settings for the case readings. An override can also request
    supplementary comparisons with the old default in the original packet.
    """
    first, second = template(*left), template(*right)
    fields = sorted(k for k in first.keys() | second.keys()
                    if encode(first.get(k)) != encode(second.get(k)))
    defaults = {"title", "assumptions", "examples", "input", "measures"}
    return dict(fields=fields, calculation_fields=[k for k in fields if k not in defaults])


def _edits(spec, args, proposal):
    """Compare the settings that run here, after resolving invocation overrides."""
    result = setting_changes((spec, args), (proposal, {}))
    fields, changed = result["fields"], result["calculation_fields"]
    if ("assumptions" not in fields and (
            ("assumptions" in spec and spec["operation"] in ("frequency", "patterns")
             and {"expected", "question", "roster", "compare", "when"}.intersection(changed))
            or (spec["operation"] == "support" and changed))):
        result["reminder"] = "The assumptions are unchanged. Check that they still describe the proposed rule."
    if (spec["operation"] == "support" and "rule" in changed
            and spec["rule"]["type"] == proposal["rule"]["type"] == "threshold"
            and spec["rule"]["outcomes"] == proposal["rule"]["outcomes"]):
        note = "The threshold rule changed. Check that both outcome labels still describe the new test."
        result["reminder"] = " ".join(filter(None, (result.get("reminder"), note)))
    if not changed:
        result["notice"] = "Same calculation. Changing the description alone cannot change a conclusion."
        if spec["operation"] == "support" and spec["rule"]["type"] == "all":
            result["notice"] += " The all rule only checks completeness. Use a threshold rule for a binary vote."
    return result


def challenge(h, spec, args, proposal, *, index=None):
    """Compare an edited declaration to the original on one checked evidence view."""
    observations = {}
    original = _evaluate(h, spec, args, observations=observations, index=index)
    result = _challenge(h, spec, args, proposal, original, observations, index=index)
    # Callers can experiment with the returned proposal without editing
    # the old reading through a shared list of observations.
    if observations and spec["operation"] != "support":
        result["proposal"] = deepcopy(result["proposal"])
    return result


def _challenge(h, spec, args, proposal, original, observations, *, index=None):
    validate(proposal)
    op = spec["operation"]
    require(op in ("support", "patterns", "frequency") and proposal["operation"] == op,
            "challenge a support, frequency or patterns answer with the same kind of question")
    # The proposal owns its settings. Only the support view comes from
    # the saved invocation. Never let an old override mask a proposed edit.
    view = args if op == "support" else {}
    if op == "patterns":
        view = dict(measure=proposal["question"]["measure"])
    trial = _evaluate(h, proposal, view, observations=observations, index=index)
    delta = _compare(original, trial, spec, proposal)
    delta["same"]["inventory"] = True  # plain patterns results carry no revision
    edits = _edits(spec, args, proposal)
    if op == "support" and proposal["rule"]["type"] == "threshold":
        # Name a counterexample only when the original view actually
        # supplied the value. Do not go back to the unmasked inventory.
        for case_id, case in trial["cases"].items():
            for key, gap in case["gaps"].items():
                if gap == "unrecognized choice" and key in original["citations"]:
                    edits["notice"] = "Check rule.choices. A visible value is outside the proposed binary choices."
                    edits["unrecognized"] = dict(case=case_id, id=key, **original["citations"][key])
                    break
            if "unrecognized" in edits:
                break
    return dict(original=original, proposal=trial, comparison=delta, arguments=deepcopy(view), edits=edits)


def crossed(left, right, *, case=None):
    """Run both questions on both evidence views. Each side is (ledger, spec, args).

    Supply independently checked ledgers with the same case identities. The order
    is left then right evidence, with the left then right question on each.
    A support withdrawal belongs to the evidence view. No result is an input.
    """
    return _crossed(left, right, case=case, replayed=(), observations={})


def _crossed(left, right, *, case, replayed, observations):
    # The catalog has already recomputed both diagonals. Reuse just those
    # verified rows, never let a saved answer supply the other two readings.
    sides = (left, right)
    for _, spec, args in sides:
        validate(spec)
        require(isinstance(args, dict), "expected question arguments")
        require(args.get("withdraw_each", False) is False,
                "cross one view at a time · use --without ID instead of --withdraw-each")
    op = left[1]["operation"]
    require(op == right[1]["operation"] and op in ("support", "frequency", "patterns"),
            "cross two support, frequency or patterns questions of the same kind")
    unpaired = [[], []]
    if op != "support":
        a, b = left[1]["question"], right[1]["question"]
        require(all(a.get(k) == b.get(k) for k in ("kind", "by", "arm")),
                "different case keys, kinds or arm fields · align identities in Python first")
    if op == "patterns":
        first, second = (dict.fromkeys(map(tuple, s["compare"])) for _, s, _ in sides)
        pairs = [p for p in first if p in second]
        require(pairs, "no shared ordered pair · select at least one comparison in the same direction")
        unpaired = [[list(p) for p in x if p not in y] for x, y in ((first, second), (second, first))]

    cells, rows = [], []
    names = ("left", "right")
    cache = {(r["revision"], r["question_sha256"]): (r, r["result_sha256"]) for r in replayed}
    for i, (h, _, view) in enumerate(sides):
        for j, (_, spec, settings) in enumerate(sides):
            args = view if op == "support" else settings
            key = h.revision, pin(encode([spec, args]))
            if key not in cache:
                try:
                    result = _evaluate(h, spec, args, observations=observations)
                except (ValueError, KeyError) as exc:
                    label = f"{names[j]} question on {names[i]} evidence"
                    raise ValueError(f"cannot run {label} · {exc}") from exc
                cache[key] = result, pin(encode(result))
            row, result_pin = cache[key]
            rows.append(row)
            cell = dict(evidence=names[i], question=names[j], revision=h.revision, arguments=deepcopy(args),
                        question_sha256=key[1], result_sha256=result_pin, size=len(row["roster"]))
            if op == "support":
                cell.update(view=row["view"], view_sha256=row["view_sha256"])
            else:
                cell.update(population=row["population"], excluded=len(row["excluded"]), unknown=len(row["unknown"]),
                            outside=len(row.get("outside", {})))
                if "repeats" in row:
                    cell["repeats"] = row["repeats"]
            if case is not None:
                cell["case"] = row["cases"].get(case)
                _add_sources(cell, h, row, case)
            cells.append(cell)

    roster = dict.fromkeys(k for row in rows for k in row["roster"])
    require(case is None or case in roster, "case outside all four rosters")
    result = dict(operation=op, cells=cells, case=case, unpaired=unpaired, tables=[])
    if op == "patterns":
        indices = [{(p["left"], p["right"]): p for p in row["pairs"]} for row in rows]
        for pair in pairs:
            columns = [{k: state for state in ("same", "changed", "unresolved")
                        for k in index[pair][state + "_ids"]} for index in indices]
            for column, row in zip(columns, rows):
                column.update((k, state) for k, state in _membership(row).items() if state != "eligible")
            result["tables"].append(_contrasts(roster, pair, columns))
    else:
        # Do not equate False with 0 or coerce structured conclusions to text.
        columns = [{k: encode(dict(state=r["state"], value=r["value"]))
                    if op == "support" and "value" in r else r["state"]
                    for k, r in row["cases"].items()} for row in rows]
        result["tables"].append(_contrasts(roster, None, columns))
        if op == "frequency":
            result["expected_on_both"] = _expected_on_both(result["tables"][0]["patterns"])
        else:
            from itl_support import compare_thresholds
            first = compare_thresholds(rows[0], rows[1])
            if first is not None:
                if "unavailable" in first:
                    result["thresholds"] = first
                else:
                    result["thresholds"] = dict(by_question=[first, compare_thresholds(rows[2], rows[3])],
                                                masked=_masked_thresholds(result["tables"][0], rows))
    if op != "support":
        result["value_changes"] = [_changed_values(a, b) for a, b in zip(rows[:2], rows[2:])]
    if any("breakdown" in row for row in rows):
        a, b, c, d = rows

        def groups(x, y):
            if "breakdown" not in x and "breakdown" not in y:
                return None
            delta = _compare_groups(x, y)
            # Every cell already contributes counts on the fixed-question
            # edges. Do not repeat whole memberships for incompatible keys.
            delta.pop("summaries", None)
            return delta

        result["breakdown"] = dict(by_question=[groups(a, b), groups(c, d)],
                                   by_evidence=[groups(a, c), groups(b, d)])
    if any("routes" in row for row in rows):
        a, b, c, d = rows

        def routes(x, y):
            return _compare_routes(x, y, dict(same={})).get("routes")

        result["routes"] = dict(by_question=[routes(a, b), routes(c, d)],
                                by_evidence=[routes(a, c), routes(b, d)])
    return result


def _masked_thresholds(table, rows):
    """Both saved tests settled the same way, but another combination disagreed."""
    masked = set()
    for pattern in table["patterns"]:
        if None in pattern["states"]:
            continue
        a, b, c, d = (state["value"] == row["rule"]["outcomes"][0] if isinstance(state, dict) else None
                      for state, row in zip(pattern["states"], rows))
        if a is not None and a == d and (a != b or a != c):
            masked.update(pattern["ids"])
    return [key for key in rows[0]["roster"] if key in masked]


def _add_sources(cell, h, row, case):
    item = row["cases"].get(case)
    if item is None:
        return
    if "arms" in row:
        cell["sources"] = {r["id"]: h[r["id"]]["source"] for r in case_records(row, case)}
        if "eligibility" in row:
            cell["eligibility"] = _membership(row)[case]
    if "linked" in row:
        cell["linked"] = linked_fields(row, item["records"])
    if "view" in row:
        cell["citations"] = {k: row["citations"][k] for k in item["visible"]}
        gaps = row.get("gap_sources", {})
        cell["gap_sources"] = {k: gaps[k] for k in item["gaps"] if k in gaps}
        if row["rule"]["type"] == "threshold":
            from itl_support import threshold_bounds
            cell["threshold"] = threshold_bounds(row, case)
        elif row["rule"]["type"] == "agreement":
            from itl_support import agreement_evidence
            cell["agreement"] = agreement_evidence(row, case)
    if "routes" in row:
        cell["paths"] = route_detail(row["routes"], (r["id"] for r in case_records(row, case)))


def case_readings(h, spec, args, cases, *, index=None):
    """Calculate once and return cited readings for selected case IDs in request order."""
    _names(cases, "cases")
    require(isinstance(spec, dict) and spec.get("operation") in ("frequency", "patterns", "support"),
            "choose a question with cases")
    observations = {}
    row = _evaluate(h, spec, args, observations=observations, index=index)
    return _case_readings(h, spec, args, cases, row, observations)


def _case_settings(spec, args):
    # Keep the effective settings without copying a potentially large plan or examples.
    omit = {"schema", "input", "roster", "examples", "measures"}
    return _settings({k: v for k, v in spec.items() if k not in omit}, args)


def _case_readings(h, spec, args, cases, row, observations):
    report = dict(revision=h.revision, size=len(row["roster"]), population=row.get("population", "planned"),
                  settings=_case_settings(spec, args), readings={})
    if "view" in row:
        report.update(view_sha256=row["view_sha256"], withheld_count=len(row["view"]["without"]),
                      sweep="impact" in row)
    if "default_measure" in row:
        # Replay already grouped both measures, even when they required
        # different preview checks. Take the default's own slots from that scan.
        q = spec["question"]
        original = _grouped(h, q, None, observations, arm_context=_arm_context(spec))["groups"]

    def pairs(cell):
        if cell.get("eligibility", "eligible") != "eligible":
            return []
        return [dict(left=a, right=b, state=_pair_state(cell["case"], a, b)) for a, b in spec["compare"]]

    for key in cases:
        require(key in row["cases"], f"case outside the roster · {key}")
        cell = report["readings"][key] = dict(case=row["cases"][key])
        _add_sources(cell, h, row, key)
        if "arms" in row:
            cell["pairs"] = pairs(cell)
        if "default_measure" in row:
            baseline = cell["default"] = dict(measure=row["default_measure"], case=None)
            if key in original or "roster" in spec:
                slots = baseline["case"] = _slots(original, key, row["arms"])
                if "when" in spec:
                    baseline["eligibility"] = _eligibility({key: slots}, spec["when"])["states"][key]
                baseline["pairs"] = pairs(baseline)
                sources = cell["sources"]
                ids = (r["id"] for arm in slots.values() for r in arm)
                baseline["sources"] = {k: sources[k] if k in sources else h[k]["source"] for k in ids}
    return report


def _changed_values(left, right):
    """Under one fixed question, compare only slots with a single value on both sides."""
    if left is right:
        return []

    def differ(a, b):
        if a is None or b is None:
            return False
        return not same_value(a, b)

    changed = []
    first, second = _membership(left), _membership(right)
    for key in left["roster"]:
        a, b = left["cases"][key], right["cases"].get(key)
        if b is None or first.get(key, "eligible") != "eligible" or second.get(key, "eligible") != "eligible":
            continue
        if "arms" in left:
            if any(differ(_value(a[arm]), _value(b[arm])) for arm in left["arms"]):
                changed.append(key)
        elif differ(a.get("value"), b.get("value")):
            changed.append(key)
    return changed


def _expected_on_both(patterns):
    """Hold the left rule fixed to select cases. Summarize distinct patterns, never rescan case IDs."""
    left = right = 0
    counts = dict(both=0, one=0, neither=0, unresolved=0, outside=0)
    examples = {}
    for pattern in patterns:
        a, b, c, d = pattern["states"]
        n = len(pattern["ids"])
        if b == d == "expected":
            right += n
        if a != "expected" or c != "expected":
            continue
        left += n
        if None in (b, d):
            key = "outside"
        elif "unresolved" in (b, d):
            key = "unresolved"
        elif b == d:
            key = "both" if b == "expected" else "neither"
        else:
            key = "one"
        counts[key] += n
        examples.setdefault(key, pattern["ids"][0])
    return dict(left=left, right=right, among_left=counts, examples=examples)


def _contrasts(roster, pair, columns):
    """Compare only shared members on each edge. None means outside the roster."""
    groups, masked, partial = {}, [], []
    question, evidence = [[], []], [[], []]
    for k in roster:
        states = tuple(col.get(k) for col in columns)
        a, b, c, d = states
        groups.setdefault(states, []).append(k)
        for x, y, changed in ((a, b, question[0]), (c, d, question[1]),
                              (a, c, evidence[0]), (b, d, evidence[1])):
            if x is not None and y is not None and x != y:
                changed.append(k)
        if None in states:
            partial.append(k)
        elif a == d and (a != b or a != c):
            masked.append(k)
    patterns = [dict(states=[decode(v) if isinstance(v, bytes) else v for v in states], ids=ids)
                for states, ids in groups.items()]
    counts = [Counter() for _ in columns]
    for pattern in patterns:
        for col, state in zip(counts, pattern["states"]):
            if state is not None:
                col[state["state"] if isinstance(state, dict) else state] += len(pattern["ids"])
    return dict(pair=list(pair) if pair else None, patterns=patterns, counts=list(map(dict, counts)),
                masked=masked, partial=partial,
                by_question=question, by_evidence=evidence)


def _check_support_args(args):
    require(isinstance(args, dict) and set(args) <= {"without", "without_origin", "withdraw_each"},
            "support accepts only without, without_origin or withdraw_each")
    require(type(args.get("withdraw_each", False)) is bool, "withdraw_each must be a boolean")


class QuestionIndex:
    """Map observations back to studies on one checked inventory. No catalog or files required."""

    def __init__(self, ledger, *, _observations=None):
        self._ledger = ledger
        self._revision = ledger.revision
        self._observations = {} if _observations is None else _observations
        self._studies = {}
        self._records = {}
        self._subjects = {}

    def _check(self):
        require(self._ledger.revision == self._revision, "inventory changed · rebuild the question index")

    def add(self, name, spec, arguments=None):
        """Index a declaration with evaluate's overrides. A sweep uses its starting view."""
        self._add(name, spec, {} if arguments is None else arguments)

    def _add(self, name, spec, args, *, replayed=None, legacy=False):
        # Only the catalog passes a row here, freshly recomputed from this ledger.
        self._check()
        require(_name(name) and name not in self._studies, "expected a distinct question name")
        validate(spec)
        op = spec["operation"]
        info = dict(operation=op, title=spec["title"], policy_sha256=pin(encode(spec)))
        if "assumptions" in spec:
            info["assumptions"] = spec["assumptions"]
        if op == "support":
            from itl_support import Study
            _check_support_args(args)
            reader = Study(self._ledger, spec, _observations=self._observations, _legacy=legacy)
            view = replayed["view"] if replayed is not None else reader._resolve_view(
                args.get("without", ()), args.get("without_origin", ()))
            study = dict(reader=reader, hidden=set(view["without"]), trial_pin=reader._trial_pin(view))
            info.update(group=spec["group"], rule=deepcopy(spec["rule"]), roster_size=len(reader),
                        view_sha256=pin(encode(view)), withheld_count=len(view["without"]),
                        withheld_origins=view.get("without_origin", []))
            for key, role, cases in reader.subjects():
                self._subjects.setdefault(key, []).append((name, role, cases))
        else:
            require(op in ("patterns", "frequency"), "expected a study with cases")
            answer = replayed
            if answer is None:
                answer = _evaluate(self._ledger, spec, args, observations=self._observations)
            # Retain case verdicts and the classification of each target. A lookup
            # doesn't need full distributions, group tables or earlier path forests.
            study = dict(cases=answer["cases"], compare=deepcopy(spec.get("compare")))
            if "eligibility" in answer:
                study["membership"] = _membership(answer)
                info.update(when=answer["when"], eligibility=answer["eligibility"]["counts"])
            info.update(measure=args.get("measure", spec["question"]["measure"]), roster_size=len(answer["roster"]))
            if "routes" in answer:
                info["declared_routes"] = deepcopy(_route_query(spec, args))
                study["targets"] = answer["routes"]["targets"]
            if op == "frequency":
                info["counts"] = answer["counts"]
                for field in ("repeats", "same_as"):
                    if field in spec["question"]:
                        info[field] = spec["question"][field]
                if "breakdown" in answer:
                    table = answer["breakdown"]
                    info["group_by"] = table["fields"]
                    study["groups"] = {case: group["key"] for group in table["groups"] for case in group["ids"]}
                    study["unassigned"] = table["unassigned"]
                if "linked" in answer:
                    info["matches_rule"] = deepcopy(spec["question"]["matches"])
                    study["linked"] = answer["linked"]
            for case, slots in answer["cases"].items():
                for arm in answer.get("arms", (None,)):
                    for row in slots[arm if arm is not None else "records"]:
                        self._records.setdefault(row["id"], []).append((name, case, arm, row))
        self._studies[name] = info, study

    def lookup(self, item):
        """Keep direct references, raw dependency paths and policy requirements distinct."""
        self._check()
        require(_name(item), "expected an observation ID")
        h = self._ledger
        found = item in h
        studies = {}
        withheld = False
        for name, (info, study) in self._studies.items():
            detail = studies[name] = dict(deepcopy(info), matches=[])
            if info["operation"] == "support":
                hidden = study["hidden"]
                detail.update(matches=study["reader"]._uses(item, hidden, study["trial_pin"]),
                              withheld=item in hidden, dependencies=[])
                withheld |= detail["withheld"]
        require(found or any(s["matches"] for s in studies.values()),
                f"unknown observation or requirement {item}")
        report = dict(revision=self._revision, through=len(h), observation=item, present=found,
                      studies=studies, references=[], occurrences=0)
        if not found:
            return report
        source = h[item]
        if (not withheld and source["kind"] == "evidence" and source["mode"] in ("external", "derived")
                and "value" in source["facts"]):
            report["evidence"] = source["facts"]["value"]
        report.update(h.references(item))
        direct = {r["id"] for r in report["references"]}
        # One unfiltered dependency walk for the union of roster records.
        # A declaration's own route annotation is a separate calculation.
        routes = report["routes"] = h._downstream(item, ChainMap(self._records, self._subjects))
        for target, path in routes["targets"].items():
            if path == "reached":
                for name, role, cases in self._subjects.get(target, ()):
                    link = dict(id=target, role=role, cases=list(cases))
                    if target in self._studies[name][1]["hidden"]:
                        link["withheld"] = True
                    studies[name]["dependencies"].append(link)
            for name, case, arm, row in self._records.get(target, ()):
                _, study = self._studies[name]
                slots = study["cases"][case]
                match = dict(case=case, record=deepcopy(row), path=path, direct=target in direct)
                if arm is None:
                    match.update(state=slots["state"], reason=slots["reason"])
                    if "repeats" in slots:
                        match["repeats"] = deepcopy(slots["repeats"])
                        if "value" in slots:
                            match["value"] = slots["value"]
                    if "groups" in study:
                        match["group"] = deepcopy(study["groups"][case])
                        if case in study["unassigned"]:
                            match["unassigned"] = study["unassigned"][case]
                else:
                    state = study.get("membership", {}).get(case, "eligible")
                    if "membership" in study:
                        match["eligibility"] = state
                    match.update(arm=arm, occurrences=len(slots[arm]), pairs=[
                        dict(left=a, right=b, state=_pair_state(slots, a, b) if state == "eligible" else state)
                        for a, b in study["compare"] if arm in (a, b)])
                if "targets" in study:
                    match["declared_path"] = study["targets"][target]
                studies[name]["matches"].append(match)
        for name, detail in studies.items():
            if "matches_rule" in detail:
                _, study = self._studies[name]
                detail["linked"] = deepcopy(linked_fields(study, (m["record"] for m in detail["matches"])))
                detail["consulted_by"] = list(dict.fromkeys(
                    m["case"] for m in detail["matches"] if m["record"].get("compared_to") == item))
        return report


def evaluate(h, spec, args, *, index=None):
    """Run one question on one ledger. The caller owns target selection and pins."""
    return _evaluate(h, spec, args, index=index, observations=None)


def _evaluate(h, spec, args, *, observations, index=None):
    validate(spec)
    if spec["operation"] == "support":
        from itl_support import Study
        _check_support_args(args)
        return Study(h, spec, _observations=observations).answer(**args)
    require(isinstance(args, dict), "expected named arguments")
    if spec["operation"] == "frequency":
        require(set(args) <= {"source", "via", "group_by"}, "frequency accepts only source, via and group_by")
        routes = {k: v for k, v in args.items() if k != "group_by"}
        require(all(map(_name, routes.values())), "expected named arguments")
        answer = _frequency(h, spec, observations)
        if "group_by" in args or "group_by" in spec:
            table = breakdown(answer, args.get("group_by", spec.get("group_by")))
            # Present counts ahead of the potentially long roster in JSON.
            answer = {"counts": answer["counts"], "breakdown": table, **answer}
        return _with_routes(h, spec, routes, answer, index)
    require(all(map(_name, args.values())), "expected named arguments")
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

    require(set(args) <= {"measure", "source", "via"}, "patterns accepts only measure, source and via")
    default = spec["question"]["measure"]
    measure = args.get("measure", default)
    require(measure in spec["measures"], "choose a measure from " + ", ".join(spec["measures"]))
    if measure != default and observations is None:
        observations = {}
    result = _comparison(h, spec, measure, observations)
    if measure != default:
        result["default_measure"] = default
        baseline = _comparison(h, spec, default, observations)
        for pair, before in zip(result["pairs"], baseline["pairs"], strict=True):
            for field in ("changed_ids", "unresolved_ids"):
                old, new = set(before[field]), set(pair[field])
                pair["gained_" + field] = [case for case in pair[field] if case not in old]
                pair["lost_" + field] = [case for case in before[field] if case not in new]
    return _with_routes(h, spec, args, result, index)
