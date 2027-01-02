"""Private test handoffs. Project only identities, controlled statuses and counts from the established readers.

The unit of evidence is one receipt. There is deliberately no series result, combined test count or authority
decision. An observation can be useful on a tree that does not cover the requested revision.
"""
from collections import Counter
import re

from build.checks import escapes, failed_again, guard_evidence, named_tests, quick_tests, run_evidence
from build.checks.unittest_evidence import name as method_name


# Only repository identities, never absolute or dot paths, shell words or diagnostic text.
_PATH = r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*/)*[A-Za-z0-9_][A-Za-z0-9_.-]*"
_PYTHON = quick_tests.PYTHON_SELECTOR
_GUARD = re.compile(_PATH + r"(?:\.py::\w+\.\w+|\.rs::\w+(?:::\w+)*|\.json)", re.ASCII)
_GUARD_STATES = ("matched", "mismatch", "retry-only", "timed out", "skipped", "incomplete", "ambiguous",
                 "refused", "unavailable", "stale tree", "file not reached", "time filter", "other tier")
_REPLAYS = ("matched", "mismatch", "unavailable", "refused", "timed out")
_DAMAGED = (OSError, ValueError, AttributeError, TypeError, KeyError, IndexError, RecursionError, OverflowError)


def _identity(value, pattern):
    return value if isinstance(value, str) and len(value) <= 512 and re.fullmatch(pattern, value) else None


def _exceptions(meta, attempts, failures):
    """Use the failure reader's case reconciliation, including siblings, partial results and lost retries."""
    issues = []
    for message in meta["issues"]:
        # Only the last part is a fixed reader diagnostic. Keep each occurrence, even without a usable name.
        prefix, sep, why = message.rpartition(" · ")
        name = _identity(prefix, _PATH + r"\.py(?:::[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)?")
        issues.append(f"{name or '?'} · {why}" if sep else why)
    exceptional = set(failures)
    gaps, skipped, retries, clean = [], set(), set(), 0
    for (target, number), rows in sorted(attempts.items()):
        for part in rows:
            cases = part.get("cases", {})
            if part["problem"] or "TEST_COST" not in part.get("profile", {}):
                gaps.append(dict(target=_identity(target, _PATH + r"\.py"), number=number, slot=part.get("slot"),
                                 problem=part["problem"] or "unknown profile"))
            elif number == 1 and not any(s in failed_again.FAILED for statuses in cases.values() for s in statuses):
                clean += sum(states == ["passed"] for states in cases.values())
            for name, states in cases.items():
                key = target, name
                if number == 2:
                    retries.add(key)
                if "skipped" in states:
                    skipped.add(key)
                if part["problem"]:
                    exceptional.add(key)
            exceptional.update((target, name) for name in part.get("waiting", ()))
    entries = []
    for target, name in sorted(exceptional | retries | skipped):
        key = target, name
        file = _identity(target, _PATH + r"\.py")
        case = _identity(name, r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
        if not file or not case:
            issues.append("unavailable case identity")
        entries.append(dict(target=file, name=case, firstFailure=key in failures, retry=key in retries, skip=key in skipped,
                            attempts=failed_again._case(attempts, target, name, references=True)))
    return dict(issues=sorted(issues), unsupported=[s for s in meta["unsupported"] if s != "replays"],
                firstFailures=len(failures), retried=len(retries), skipped=len(skipped), exceptions=entries,
                gaps=gaps, passedInCleanAttempts=clean)


def _replays(doc):
    """A summary alone cannot vouch for cases. Keep observations even when the list is incomplete."""
    saved = doc.get("replayEvidence")
    summary = doc.get("replaySummary")
    result = dict(complete=None, history="unknown", counts={}, exceptions=[])
    if not isinstance(saved, dict) or saved.get("schema") != "saved-replays/v1" or not isinstance(saved.get("cases"), list):
        result["problem"] = "incomplete" if "replaySummary" in doc or "replayEvidence" in doc else "not recorded"
        return result
    history = saved.get("history")
    if history in ("complete", "incomplete", "not requested"):
        result["history"] = history
    seen, counts = set(), Counter()
    complete = saved.get("complete") is True
    for position, row in enumerate(saved["cases"]):
        row = row if isinstance(row, dict) else {}
        status = row.get("status") if row.get("status") in _REPLAYS else "unknown"
        component = _identity(row.get("component"), r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
        digest = _identity(row.get("digest"), r"[0-9a-f]{64}")
        key = component, row.get("id")
        if not component or not digest or not isinstance(key[1], str) or not key[1] or key in seen or status == "unknown":
            complete, status = False, "unknown"
        else:
            seen.add(key)
        counts[status] += 1
        if status != "matched":
            result["exceptions"].append(dict(position=position, component=component, digest=digest, status=status))
    result["counts"] = dict(sorted(counts.items()))
    if summary is not None and summary != dict(complete=saved.get("complete"), history=history, counts=counts):
        complete = False
    result["complete"] = complete
    return result


def _recorded(doc):
    """These are the invocation's notices, independent of a fresh comparison with requested records."""
    items = doc.get("guardSelection")
    if not isinstance(items, list):
        return None
    rows = []
    for index, item in enumerate(items):
        item = item if isinstance(item, dict) else {}
        key = _identity(item.get("escape"), escapes.ID)
        selector = _identity(item.get("selector"), _GUARD)
        status = item.get("status")
        rows.append(dict(position=index, escape=key, selector=selector,
                         status=status if key and selector and status in _GUARD_STATES else "unknown"))
    duplicates = Counter((r["escape"], r["selector"]) for r in rows)
    for row in rows:
        if duplicates[row["escape"], row["selector"]] > 1:
            row["status"] = "ambiguous"
    return rows


def _guards(root, run, rev, ids, receipt, anchors):
    if not ids:
        return []
    try:
        rows = guard_evidence.compare(root, ids, run, rev, anchors, receipt=receipt)["records"]
    except _DAMAGED:
        return [dict(id=key, problem="guard comparison unavailable", guards=[]) for key in ids]
    checked = []
    for row in rows:
        guards = []
        for g in row["guards"]:
            selector = _identity(g["selector"], _GUARD)
            guards.append(dict(selector=selector, execution=g["execution"] if selector else "unavailable",
                               linked=g["linked"], demonstrated=g["demonstrated"]))
        problem = ("missing record" if row.get("missing") else "guard metadata incomplete" if row.get("issues")
                   else "no guards" if not guards else None)
        checked.append(dict(id=row["id"], problem=problem, guards=guards, needs=row.get("followUp", {}).get("needs", [])))
    return checked


def _reason(row):
    """Definition checks can include filenames and exception text. Only pass through fixed reasons."""
    message = row["problem"]
    if message in ("missing or ambiguous inventory test", "missing or ambiguous source test",
                   "the test file or its registration can't be read", "the selected definition differs from that revision",
                   "the packages around the selected test differ from that revision", "the selected test tier differs from that revision",
                   "definition unavailable", "revision tree changed"):
        return message
    # The named reader constructs attempt reasons from its own statuses, numbers and recognized profiles.
    if row["attempts"] and message == named_tests._doubt(row["execution"], row["attempts"]):
        return message
    return "named evidence unavailable"


def _named(root, run, rev, selectors, receipt, inventory):
    if not selectors:
        return []
    try:
        rows = named_tests.read(root, run, rev, selectors, receipt=receipt, inventory=inventory)["tests"]
    except _DAMAGED:
        return [dict(selector=s, tier=None, execution="unavailable", evidence="unknown", attempts=[],
                     selection=dict(state="unknown", reason="lookup unavailable"))
                for s in selectors]
    results = []
    for row in rows:
        item = {key: row[key] for key in ("selector", "execution", "evidence", "attempts", "uncreditedAttempts", "selection")
                if key in row}
        item["tier"] = row.get("tier") if row.get("tier") in ("unit", "tool", "proof", "timing") else None
        if "problem" in row:
            item["problem"] = _reason(row)
        results.append(item)
    return results


def _counts(selection):
    counts = selection.get("omissionCounts")
    if (isinstance(counts, dict) and set(counts) == set(quick_tests.OMISSION_GROUPS)
            and all(type(n) is int and n >= 0 for n in counts.values())):
        return counts


def refusal(selection):
    """A stopped invocation has no receipt. Project only the fields a finished quick selection can disclose."""
    if not isinstance(selection, dict) or selection.get("scope") not in ("changed-quick", "files-quick"):
        return None
    scope, size = selection["scope"], selection.get("drawCount")
    counts = _counts(selection)
    if type(size) is not int or size < 0 or counts is None or scope == "files-quick" and size:
        return None
    request = named_tests._request(selection.get("request"), scope, size)
    if request and request["policy"] == "ordinary":
        return None
    return dict(scope=scope, request=request, drawCount=size, draw=quick_tests.recorded_draw(selection),
                omissionCounts=counts)


def _filter_conflict(groups, selection, inventory, attempts):
    """Check the saved list against independent facts, including wholly filtered targets."""
    omitted = {tuple(selector.split("::")): kind for kind, selectors in groups.items() for selector in selectors}
    for (target, _), parts in attempts.items():
        for part in parts:
            if any((target, method_name(case)) in omitted for case in part.get("cases", {})):
                return "filter conflicts with observed attempt"

    registered = named_tests._registrations(inventory)
    matched = set()
    for file, name, choice in named_tests._choices(selection, registered):
        if (choice == "filtered") != ((file, name) in omitted):
            return "filter conflicts with method choices"
        if choice == "filtered":
            matched.add((file, name))
    # Only check categories for exact roster matches. New registrations cannot
    # turn an unmatched or discovery-only name from an old run into a known one.
    if matched:
        for kind, pairs in quick_tests.omission_groups(matched, registered, ()).items():
            if any(omitted[tuple(pair)] != kind for pair in pairs):
                return "filter conflicts with recorded tiers or membership"


def _filter(folder, doc, info, inventory, attempts):
    """Keep receipt counts distinct from verified names. Never rebuild a filter from today's register."""
    if "selectionGap" in info:
        return dict(quickOmissions=None, recordedOmissionCounts=None, filterGap=info["selectionGap"],
                    selectedForRemeasurement=None)
    selection = doc["quickSelection"]
    draw, counts = quick_tests.recorded_draw(selection), _counts(selection)

    def report(names=None, *, gap=None):
        if names is not None:
            gap = _filter_conflict(names, selection, inventory, attempts)
            if gap:
                names = None
        return dict(quickOmissions=names, recordedOmissionCounts=counts, filterGap=gap,
                    selectedForRemeasurement=None if "drawGap" in info else draw)

    if counts is None:
        return report(gap="invalid omission counts" if "omissionCounts" in selection else "omission counts not recorded")
    if not any(counts.values()) and "filterDigest" not in selection:
        return report({kind: [] for kind in quick_tests.OMISSION_GROUPS})
    if not _identity(selection.get("filterDigest"), r"[0-9a-f]{64}"):
        return report(gap="invalid quick-filter.json reference")
    try:
        groups = guard_evidence._read(folder, "quick-filter.json")
        if run_evidence.filter_digest(groups) != selection["filterDigest"]:
            return report(gap="quick-filter.json digest mismatch")
    except _DAMAGED:
        return report(gap="quick-filter.json missing or unreadable")
    if not isinstance(groups, dict) or set(groups) != set(counts):
        return report(gap="invalid filter groups")
    result, seen = {}, set()
    for kind in quick_tests.OMISSION_GROUPS:
        pairs = groups[kind]
        if not isinstance(pairs, list) or len(pairs) != counts[kind]:
            return report(gap="filter groups disagree with recorded counts")
        result[kind] = []
        for pair in pairs:
            if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(v, str) for v in pair):
                return report(gap="invalid filter identity")
            selector = _identity("::".join(pair), _PYTHON)
            if not selector or selector in seen:
                return report(gap="invalid or repeated filter identity")
            seen.add(selector)
            result[kind].append(selector)
    if seen.intersection(draw or ()):
        draw = None
        return report(gap="filter conflicts with draw")
    return report(result)


def _run(root, run, rev, tree, tests, ids, anchors):
    try:
        folder, doc = receipt = guard_evidence._receipt(run)
    except _DAMAGED:
        doc = None
    if not isinstance(doc, dict) or doc.get("schema") != "test-run/v1" or doc.get("id") != run:
        return dict(run=run, problem="receipt missing, unreadable or mismatched", invocation=None)
    status, problem = guard_evidence._coverage(folder, doc, tree, root)
    selection = doc.get("quickSelection")
    has_choices = isinstance(selection, dict) and selection.get("files")
    inventory = named_tests._inventory(root) if tests or has_choices else {}
    info, _, _ = named_tests._invocation(doc, status is None, inventory)
    attempts = {}
    try:
        meta, attempts, failures = failed_again._read(run, receipt=receipt)
        python = _exceptions(meta, attempts, failures)
    except _DAMAGED:
        python = None
    filtered = _filter(folder, doc, info, inventory, attempts)
    return dict(run=run, problem=problem, invocation=info, python=python, replays=_replays(doc),
                **filtered,
                recordedGuards=_recorded(doc), records=_guards(root, run, rev, ids, receipt, anchors),
                tests=_named(root, run, rev, tests, receipt, inventory))


def read(root, runs, rev, tests, ids, anchors):
    """Validate before reading anything. Resolve the commit once for every reader and the reusable command."""
    runs, tests, ids = (list(dict.fromkeys(words)) for words in (runs, tests, ids))
    if not 1 <= len(runs) <= 6 or not all(_identity(r, r"[0-9a-f]{32}") for r in runs):
        raise ValueError("give one to six distinct saved run IDs of 32 lowercase hex digits")
    if not _identity(rev, r"[0-9a-f]{12,64}"):
        raise ValueError("give a Git revision of at least 12 lowercase hex digits")
    if len(tests) + len(ids) > 32 or not all(_identity(t, _PYTHON) for t in tests) or not all(_identity(i, escapes.ID) for i in ids):
        raise ValueError("give up to 32 exact FILE.py::Class.test selectors and esc- IDs")
    try:
        commit, tree = guard_evidence.revision(root, rev, [])
    except _DAMAGED:
        raise LookupError("requested revision unavailable") from None
    return dict(schema="test-handoff/v1", revision=commit, tree=tree, selectors=tests, escapes=ids,
                runs=[_run(root, run, commit, tree, tests, ids, anchors) for run in runs])
