"""Optional cross-component suggestions for a review. Exact scope and its follow-ups are independent of ranking."""
from collections import Counter, defaultdict
import re

from build.checks import escapes


# A failure category, the register vocabulary or a few common verbs alone are poor evidence.
_COMMON = frozenset("""
the and are for has had have was were its with when then than after before from into that this those these
out but only can cannot not how what where why which who may still would should could did each every
all any both same other two one without through while under over about such between also first last use
must own their never there another later new earlier second even keep them since
anything something everything nothing someone somebody anyone anybody nobody
test run ran file change changed case check checked failure fail failed error missing scenario integration
weak assertion review guard record report result unknown issue fix fixed defect escape
""".split())
_LINKS = ("related", "recurrenceOf", "duplicateOf", "corrects", "correctedBy")


def _terms(text):
    result = set()
    for word in re.findall(r"[^\W_]+", text.casefold()):
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "is", "us")):
            word = word[:-1]
        if len(word) >= 3 and word not in _COMMON and not word.isdecimal():
            result.add(word)
    return result


def _words(row):
    values = (row.get(k) for k in ("symptom", "cause", "lesson", "invariant", "expected", "component"))
    return _terms(" ".join(v for v in values if isinstance(v, str)))


def _groups(register, problems):
    """Join copies and explicit corrections. A common revision, guard, link or finding number alone is insufficient."""
    parent = {r["id"]: r["id"] for r in register}

    def group(key):
        while key != parent[key]:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def join(a, b):
        a, b = group(a), group(b)
        parent[max(a, b)] = min(a, b)

    copies, corrected, corrections, links = {}, set(), set(), defaultdict(set)
    for row in register:
        key = row["id"]
        if "gap" in row and not isinstance(row["gap"], str):
            problems.append(f"{key} · invalid gap")
        first = row.get("firstFailure") or row.get("head")
        signature = (first if isinstance(first, str) else None, row["evidence"], " ".join(row["symptom"].casefold().split()))
        join(key, copies.setdefault(signature, key))
        for field in _LINKS:
            values = row.get(field, [])
            for other in values if isinstance(values, list) else [values]:
                if not isinstance(other, str) or other not in parent or other == key:
                    problems.append(f"{key} · unresolved {field} reference")
                elif field in ("related", "recurrenceOf"):
                    links[key].add(other)
                    links[other].add(key)
                else:
                    join(key, other)
                    if field == "corrects":
                        corrected.add(other)
                        corrections.add(key)
                    elif field == "correctedBy":
                        corrected.add(key)
                        corrections.add(other)
    groups = defaultdict(list)
    for row in register:
        groups[group(row["id"])].append(row)
    return groups.values(), corrected, corrections, links


def _match(row, source, query, terms, frequencies, links):
    key = row["id"]
    reference = source["id"] if source else None
    common = terms[key] & terms[reference]
    shared = set(row.get("symbols", ())) & (set(source.get("symbols", ())) if source else {query})
    invariant = row.get("invariant", "")
    same = bool(source and invariant == source.get("invariant") and len(_terms(invariant)) >= 2)
    linked = reference in links[key]
    # A pair of common words matches far too much of a large register. In a small register
    # allow a term in up to eight records before treating its frequency as informative.
    rare = max(8, (len(terms)-1)//50)
    enough = len(common) >= 3 or len(common) == 2 and min(frequencies[w] for w in common) <= rare
    if not (linked or shared or same or enough):
        return None
    # Prefer explicit relationships, symbols, equal invariants, then overlap. Break ties toward rarer words.
    rank = (linked, bool(shared), same, len(common), -sum(frequencies[t] for t in common))
    words = sorted(common, key=lambda t: (frequencies[t], t))
    return rank, dict(matched=key, reference=reference, linked=linked, symbols=sorted(shared),
                      sameInvariant=same, words=words)


def _suggest(register, exact, seeds, query, problems):
    terms = {r["id"]: _words(r) for r in register}
    frequencies = Counter(t for words in terms.values() for t in words)
    terms[None] = _terms(query)
    groups, corrected, corrections, links = _groups(register, problems)
    excluded = {r["id"] for r in [*exact, *seeds]}
    ranked, companions = [], []
    for members in groups:
        if any(r["id"] in excluded for r in members):
            companions.extend(r for r in members if r["id"] not in excluded)
            continue
        matches = [m for r in members for source in seeds or (None,)
                   if (m := _match(r, source, query, terms, frequencies, links))]
        if not matches:
            continue
        rank, reason = max(matches, key=lambda m: m[0])
        # A correction remains with the original. Do not recommend a superseded account as a separate lesson.
        primary = min(members, key=lambda r: (r["id"] in corrected, r["id"] not in corrections, bool(r.get("duplicateOf")),
                                              r["id"] != reason["matched"], r["id"]))
        ranked.append((rank, dict(id=primary["id"], reason=reason, record=primary,
                                  also=[r for r in members if r is not primary])))
    ranked.sort(key=lambda item: item[1]["id"])
    ranked.sort(key=lambda item: item[0], reverse=True)
    suggestions = [s for _, s in ranked[:3]]
    # A submission can have multiple faults described on the same page. Retain distinct
    # accounts, but show the shared source before a reader treats them as corroboration.
    for item in suggestions:
        row = item["record"]
        first = row.get("firstFailure")
        item["sameEvidenceAs"] = [other["id"] for other in (s["record"] for s in suggestions)
                                  if other["id"] != row["id"] and isinstance(first, str)
                                  and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", first)
                                  and first == other.get("firstFailure") and row["evidence"] == other["evidence"]]
    return dict(suggestions=suggestions, candidates=len(ranked), companions=companions)


def _short(value, limit=115):
    if not isinstance(value, str):
        return "unavailable"
    text = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    return text if len(text) <= limit else text[:limit-1] + "…"


def _reason(why):
    parts = []
    if why["linked"]:
        parts.append("record link")
    if why["symbols"]:
        parts.append("symbol " + why["symbols"][0])
    if why["sameInvariant"]:
        parts.append("same invariant")
    if why["words"]:
        parts.append("words " + ", ".join(why["words"][:5]))
    return _short(" · ".join(parts))


def _lines(data, query, files):
    rows = data["records"]
    needs = {r["id"]:r["needs"] for r in data["followUp"]}
    changed = set(files or ()) | ({query.removeprefix("./").rstrip("/")} if query else set())
    direct = [r for r in rows if r["id"] in changed or changed.intersection(r["paths"])]
    pending = [r for r in rows if needs[r["id"]]]
    gaps = [r for r in pending if r.get("gap")]
    lines = [f"Exact scope  {len(rows)} · needs work {len(pending)} · guard health {data['guardHealth']}"]
    if data["registerIssues"]:
        lines.append(f"Incomplete register · {len(data['registerIssues'])} issues · {_short(data['registerIssues'][0])}")
    if other := data["companions"]:
        ids = ", ".join(r["id"] for r in other[:3])
        lines.append(f"Other accounts of scope or reference · {len(other)} · {ids}" +
                     (" · more in --full" if len(other) > 3 else ""))
    # Give the strongest path and an outstanding follow-up a place even in a very large scope.
    shown = {}
    for r in [*direct[:1], *gaps[:1], *pending[:1], *direct, *pending, *rows]:
        shown[r["id"]] = r
    room = 5 - len(lines)
    for key, r in list(shown.items())[:room]:
        flags = ", ".join(needs[key]) or "no outstanding needs recorded"
        detail = r.get("gap") or (r["next"] if needs[key] else r.get("lesson") or r["symptom"])
        lines.append(f"{key} · {r.get('classification', 'unknown')} · {flags} · {_short(detail)}")
    if len(rows) > room:
        lines[0] += f" · {len(rows)-room} more exact records in --full"
    count = data["candidates"]
    heading = f"Suggestions  {len(data['suggestions'])} of {count} · verify each by ID"
    if not count:
        heading = "No suggestions · no strong match"
    lines.append(heading)
    for item in data["suggestions"]:
        r, why = item["record"], item["reason"]
        extra = ""
        if item["also"]:
            states = sorted({a.get("classification", "unknown") for a in item["also"]})
            extra = f" · other accounts {len(item['also'])} ({', '.join(states)})"
        if why["matched"] != r["id"]:
            extra += " · matched " + why["matched"]
        if item["sameEvidenceAs"]:
            extra += " · same first-failure revision and evidence as " + ", ".join(item["sameEvidenceAs"])
        sightings = len({s["evidence"] for a in [r, *item["also"]] for s in a.get("sightings", [])})
        if sightings:
            extra += f" · additional sightings {sightings}"
        guards = escapes.selectors(r)
        follow = ("guard " + _short(guards[0])) if guards else "no guard recorded"
        if r.get("gap"):
            follow += " · gap " + _short(r["gap"], 70)
        lines.extend([f"{r['id']} · {r.get('classification','unknown')}{extra} · {_reason(why)}",
                      "  Invariant  " + _short(r.get("invariant") or "unknown"),
                      "  " + ("Lesson  " if r.get("lesson") else "Symptom  ") + _short(r.get("lesson") or r["symptom"]) +
                      " · " + follow])
    return lines


def view(root, query, files, related, anchors):
    problems = []
    register = escapes.records(root, problems=problems)
    rows = escapes.lookup(root, query, files=files, register=register)
    data = dict(records=rows, **escapes.health(root, rows))
    if files is not None:
        data["changedIds"] = escapes.changed_ids(files)
        known = {r["id"] for r in register}
        problems.extend(f"{key} · missing changed record" for key in data["changedIds"] if key not in known)
    # Reuse the exact scope's existing obligations. Suggested records supply metadata only, including VF-150.
    _, data = escapes.outstanding(root, rows, data, anchors)
    words = related.strip()
    seeds = []
    if words.startswith(("esc-", "VF-")):
        seeds = escapes.lookup(root, words, register=register)
        if not seeds:
            raise ValueError("unknown related record or finding")
    data.update(_suggest(register, rows, seeds, words, problems), references=[r["id"] for r in seeds],
                registerIssues=problems, complete=not problems)
    return _lines(data, query, files), data
