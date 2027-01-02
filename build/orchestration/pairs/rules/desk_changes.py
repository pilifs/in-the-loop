"""Compare two observations in supplied order. No authority or ancestry is implied."""
from collections import Counter

from factory.rules import pairs
from factory.rules.desk_snapshot import WRITER_GAPS, snapshot


def position(left, right):
    a, b = left["cut"], right["cut"]
    if None in (a["head"], b["head"]):
        work = "unknown"
    elif a["seq"] == b["seq"]:
        work = "same" if a["head"] == b["head"] else "different-head-at-same-sequence"
    elif a["head"] == b["head"]:
        work = "inconsistent-sequence"
    else:
        work = "higher-sequence" if a["seq"] < b["seq"] else "reversed"
    fields = ("line", "writerJournal", "writerControl")
    if any(WRITER_GAPS.intersection(side["gaps"]) for side in (left, right)):
        writer = "unknown"
    elif all(a[k] == b[k] for k in fields):
        writer = "same"
    else:
        writer = "changed-direction-unknown"
    # A higher sequence alone is no proof of ancestry. Compare the visible
    # part of each journal through the common sequence before crediting a close.
    if None not in (a["head"], b["head"]):
        limit = min(a["seq"], b["seq"])
        def prefix(view):
            return {k: e for k, e in view["history"].items() if e["seq"] <= limit}
        if prefix(left) != prefix(right):
            work = "inconsistent-history"
    return work, writer


def seat_changes(old, new, forward):
    changes = []
    for member in sorted(old.keys() | new.keys()):
        before, after = old.get(member), new.get(member)
        if before == after:
            continue
        if not after:
            state = "not-observed"
        elif not before:
            state = "new"
        elif after["cleanup"] == "closed" and before["cleanup"] != "closed" and forward:
            state = "closed"
        elif before["generation"] and after["generation"] and before["generation"] != after["generation"]:
            state = "owner-changed"
        elif before["activeGeneration"] != after["activeGeneration"]:
            state = "binding-changed"
        else:
            state = "changed"
        changes.append(dict(assignment=member, status=state))
    return changes


def compare(first, second):
    left, right = snapshot(first), snapshot(second)
    a, b = left["cut"], right["cut"]
    if a["repository"] and b["repository"] and a["repository"] != b["repository"]:
        raise ValueError("different repositories")
    work, writer = position(left, right)
    ordered = work in ("higher-sequence", "same")
    forward = work == "higher-sequence"
    uncertain = not ordered or right["roster"] == "unknown"
    added_gaps = sorted(set(right["gaps"]) - set(left["gaps"]))
    recovered = sorted(set(left["gaps"]) - set(right["gaps"]))
    rounds, actions, groups = [], [], []
    lost = set()
    for subject in sorted(left["rounds"].keys() | right["rounds"].keys()):
        old, new = left["rounds"].get(subject), right["rounds"].get(subject)
        members = seat_changes(old["seats"] if old else {}, new["seats"] if new else {}, forward)
        if old and (not new or old["seats"].keys() - new["seats"].keys()):
            lost.add(subject)
        if not new:
            status = "no-longer-observed"
        elif not old:
            status = "new"
        elif new["closed"] and not old["closed"]:
            status = "closed" if forward and subject not in lost else "unverified"
        elif old == new:
            status = "unchanged"
        else:
            status = "changed"
        if status != "unchanged" or not new["closed"]:
            rounds.append(dict(subject=subject, status=status, before=old, after=new, seats=members))

    for subject in sorted(left["actions"].keys() | right["actions"].keys()):
        old, new = left["actions"].get(subject), right["actions"].get(subject)
        if not old:
            status = "new"
        elif new:
            status = "still-open" if old == new else "changed"
        else:
            row = right["rounds"].get(old["roundSubject"])
            seat = row and row["seats"].get(old["assignment"])
            prior = left["rounds"][old["roundSubject"]]["seats"][old["assignment"]]
            if forward and seat and seat["cleanup"] == "closed" and prior["cleanup"] != "closed":
                status = "closed"
            elif uncertain or right["gaps"] or not seat or seat["cleanup"] == "unknown" or old["roundSubject"] in lost:
                status = "unverified"
            else:
                status = "no-longer-observed"
        actions.append(dict(subject=subject, status=status, before=old, after=new))

    for subject in sorted(left["groups"].keys() | right["groups"].keys()):
        old, new = left["groups"].get(subject), right["groups"].get(subject)
        if old != new:
            groups.append(dict(subject=subject, before=old, after=new,
                               added=sorted(set(new["members"] if new else ()) - set(old["members"] if old else ())),
                               removed=sorted(set(old["members"] if old else ()) - set(new["members"] if new else ()))))

    counts = Counter(a["status"] for a in actions)
    partial = bool(uncertain or lost or left["gaps"] or right["gaps"] or counts["unverified"])

    def view(side):
        return dict(cut=side["cut"], roster=side["roster"], gaps=side["gaps"], landingWait=side["wait"])

    return dict(schema="factory.pairs.desk-changes/v1", policy=pairs.POLICY, before=view(left), after=view(right),
                workOrder=work, writerOrder=writer, partial=partial, lostCoverage=sorted(lost),
                addedGaps=added_gaps, clearedGaps=recovered, counts=dict(counts), rounds=rounds,
                actions=actions, groups=groups)
