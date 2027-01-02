"""Resolve exact editor names against one update board. Keep the first assignments pinned."""
from collections import defaultdict

from factory.rules import pairs


def group(row):
    return row["team"], row["round"]


def one(result, name, first):
    """Keep the original single-seat answer. Never follow a successor into a different round."""
    rows = result["updates"]
    if name and rows:
        rows = [r for r in rows if name in r["open"] or name in r["uncertain"]]
        if first:
            original = {group(row) for row in first["updates"]}
            rows = [row for row in rows if group(row) in original]
        result = dict(result, updates=rows)
    if result["problems"] or any(r["kind"] == "check" for r in rows or ()):
        return result, "check"
    if not rows:
        return result, "no-assignment"
    for kind in ("blocked", "included"):
        if any(r["kind"] == kind for r in rows):
            return result, kind
    if first and [r["material"] for r in rows] != [r["material"] for r in first["updates"]]:
        return result, "changed"
    return result, None


def member_changes(before, after):
    old = {p["assignment"]: p for p in before["editors"]}
    new = {p["assignment"]: p for p in after["editors"]}
    changes = []
    for member in sorted(old.keys() | new.keys()):
        a, b = old.get(member), new.get(member)
        if a == b:
            continue
        reasons = []
        if not a or not b:
            reasons.append("joined" if b else "assignment-lost")
        else:
            if a["generation"] != b["generation"]:
                reasons.append("owner-changed" if b["generation"] else "owner-unconfirmed")
            if a["activeGeneration"] != b["activeGeneration"]:
                reasons.append("binding-changed")
            if any(a.get(k) != b.get(k) for k in ("current", "state", "phase", "base", "revision", "report")):
                reasons.append("report-changed")
        changes.append(dict(seat=(a or b)["seat"], assignment=member, reasons=reasons, before=a, after=b))
    return changes


def explain(row, previous):
    reasons, changes = [], []
    if row["kind"] in ("check", "blocked", "included"):
        reasons.append(row["kind"])
    if row["kind"] == "blocked" and row["integration"] in pairs.INCLUDED:
        reasons.append("included")
    if previous:
        changes = member_changes(previous, row)
        if row["handoff"] != previous["handoff"]:
            reasons.append("handoff-changed")
        if row["review"] != previous["review"]:
            reasons.append("review-changed")
        if row["material"] != previous["material"] or changes or row["review"] != previous["review"]:
            reasons.append("changed")
    return dict(row, reasons=reasons, seatChanges=changes)


def resolve(names, rows, first):
    """A new assignment for the same spelling never supplies evidence for the old one."""
    matches = defaultdict(list)
    for row in rows:
        for p in row["editors"]:
            if p["seat"] in names:
                matches[p["seat"]].append(dict(team=row["team"], round=row["round"], **p))
    scope = {}
    for name in names:
        candidates = matches[name]
        current = candidates[0] if len(candidates) == 1 else None
        old = first and first["scope"][name]["current"]
        if not candidates:
            status = "assignment-lost" if old else "missing"
        elif not current:
            status = "ambiguous"
        elif old and old["assignment"] != current["assignment"]:
            status, current = "reassigned", None
        elif not current["generation"]:
            status = "unconfirmed"
        elif old and old["generation"] != current["generation"]:
            status = "owner-changed"
        elif old and old["activeGeneration"] != current["activeGeneration"]:
            status = "binding-changed"
        else:
            status = "resolved"
        scope[name] = dict(status=status, initial=old or current, current=current)
    return scope


def select(board, names, first):
    """Select every pinned round, even one whose only selected member just left."""
    if board["updates"] is None:
        scope = {n: dict(status="unavailable", initial=None, current=None) for n in names}
        return dict(board, scope=scope, unresolved=list(names)), "check"
    scope = resolve(names, board["updates"], first)
    wanted = {group(item["initial"]) for item in scope.values() if item["initial"]}
    earlier = {group(row): row for row in first["updates"]} if first else {}
    rows = [explain(row, earlier.get(group(row))) for row in board["updates"] if group(row) in wanted]
    unresolved = [name for name, item in scope.items() if item["status"] != "resolved"]
    statuses = {s["status"] for s in scope.values()}
    reasons = {reason for row in rows for reason in row["reasons"]}
    if board["problems"] or statuses & {"ambiguous", "unconfirmed"}:
        reasons.add("check")
    if statuses & {"assignment-lost", "missing", "reassigned"}:
        reasons.add("no-assignment")
    if statuses & {"owner-changed", "binding-changed"}:
        reasons.add("changed")
    priority = ("check", "no-assignment", "blocked", "included", "changed")
    reason = next((r for r in priority if r in reasons), None)
    return dict(board, updates=rows, scope=scope, unresolved=unresolved), reason
