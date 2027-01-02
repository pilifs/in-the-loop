"""Rules for a private, synthetic briefing. No journal, clock or interpreter access."""
from collections import defaultdict, deque
import re

from factory.base.refs import key
from factory.rules.pair_briefing_sources import SOURCES, observe, valid_key

AREAS = {"title": "note", "question": "action", "answer": "note", "recommendation": "action",
         "task": "upcoming", "hold": "action", "later": "upcoming", "note": "note", "headline": "headline"}
MAX = (1 << 53) - 1
GENERAL = "general"


def require(ok):
    if not ok:
        raise ValueError("invalid briefing input")


def fields(record, names):
    require(type(record) is dict and record.keys() == set(names.split()))


def names(values, *, choices=None, minimum=0):
    require(type(values) is list and minimum <= len(values) <= 65 and all(map(valid_key, values)))
    require(len(set(values)) == len(values))
    if choices is not None:
        require(set(values) <= set(choices))


def label(value):
    require(type(value) is str and re.fullmatch("[A-Za-z][A-Za-z0-9-]{0,47}", value))
    require(not re.search(r"\b\d+-(?:all|\d+)\b|\bdispatch-(?:approve|show|close)\b", value, re.I))


def text(value, limit):
    require(type(value) is str and 0 < len(value) <= limit and value == value.strip())
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9 .,:'?!()-]*", value))
    require(not re.search(r"(?<!\d)\.(?! |$)|\.(?!\d| |$)|\d\.\d+\.\d|(?<!\d):|:(?!\d)|[a-fA-F0-9]{32}|--", value))
    require(not re.search(r"\b\d+-(?:all|\d+)\b|\bdispatch-(?:approve|show|close)\b", value, re.I))


def _slot(entry):
    fields(entry, "key kind ref until seats sources dependsOn")
    names(entry["sources"], choices=SOURCES, minimum=1)
    names(entry["dependsOn"])
    require(entry["key"] not in entry["dependsOn"])
    seats = entry["seats"]
    if entry["key"] == GENERAL:
        require(seats == [] and "journal" not in entry["sources"])
        return
    require("journal" in entry["sources"] and type(seats) is list and len(seats) == 2)
    for seat in seats:
        fields(seat, "name owner role window")
        label(seat["name"])
        require(valid_key(seat["owner"]))
        w = seat["window"]
        require(w is None or type(w) is int and 0 <= w <= 999999)
    require({s["role"] for s in seats} == {"worker", "reviewer"} and seats[0]["owner"] != seats[1]["owner"])


def _review(entry, at):
    fields(entry, "key kind ref until state summary waitingFor descriptive reviewBy")
    require(type(entry["descriptive"]) is bool)
    require(type(entry["reviewBy"]) is int and at < entry["reviewBy"] <= entry["until"])
    if entry["descriptive"]:
        require(entry["state"] in ("working", "waiting", "other"))
    state, waiting = entry["state"], entry["waitingFor"]
    require(state in ("working", "decision", "waiting", "unassigned", "other"))
    text(entry["summary"], 320)
    if waiting is not None:
        text(waiting, 320)
    require(waiting is not None or state not in ("decision", "waiting"))
    if entry["key"] == GENERAL:
        require(state == "other" and waiting is None)


def _item(entry):
    fields(entry, "key kind ref until subjects dependsOn title body gate queueId")
    names(entry["subjects"], minimum=1)
    names(entry["dependsOn"], minimum=1)
    require(set(entry["subjects"]) <= set(entry["dependsOn"]))
    text(entry["title"], 140)
    text(entry["body"], 1200)
    if entry["gate"] is not None:
        text(entry["gate"], 320)
    if entry["queueId"] is not None:
        require(entry["kind"] == "task" and re.fullmatch("Q[1-9][0-9]{0,5}", entry["queueId"]))


def _kind(source):
    return {"journal": "assignment", "list": "queue"}.get(source, source)


def _record(state, batch, revision, at):
    fields(batch, "op base author audience changes")
    author = batch["author"]
    require(author in ("advisor", "actions") and batch["audience"] == "fixture")
    require(type(batch["changes"]) is list and 1 <= len(batch["changes"]) <= 128)
    slots = state.setdefault("slots", {})
    reviews = state.setdefault("reviews", {})
    items = state.setdefault("items", {})
    affected, touched = defaultdict(set), set()
    for entry in batch["changes"]:
        require(type(entry) is dict and valid_key(entry.get("key")) and valid_key(entry.get("ref")))
        k, kind = entry["key"], entry["kind"]
        if kind == "withdraw":
            fields(entry, "kind key target ref")
            target = entry["target"]
        else:
            target = kind if kind in ("review", "slot") else "item"
        table = {"slot": slots, "review": reviews, "item": items}[target]
        require((target, k) not in touched)
        touched.add((target, k))
        old = table.get(k)
        if author == "actions":
            require(target == "item" and kind in ("question", "answer", "hold", "later", "withdraw"))
            require(not old or old["author"] == author)
        if kind == "confirm":
            fields(entry, "kind key ref")
            require(old and at < old["until"])
            old.update(review=revision, reviewed=at, reviewRef=entry["ref"])
            continue
        if kind == "withdraw":
            require(old)
            del table[k]
            if target == "slot":
                reviews.pop(k, None)
        else:
            require(type(entry["until"]) is int and at < entry["until"] <= MAX)
            saved = dict(entry, at=at, revision=revision, author=author, audience=batch["audience"])
            if kind == "slot":
                _slot(entry)
                saved["birth"] = old["birth"] if old else revision
            elif kind == "review":
                saved.setdefault("reviewBy", entry["until"])
                saved.setdefault("descriptive", False)
                _review(dict(entry, descriptive=saved["descriptive"], reviewBy=saved["reviewBy"]), at)
            else:
                require(kind in AREAS)
                _item(entry)
                if kind == "answer":
                    require(old and old["kind"] in ("question", "answer") and old["subjects"] == entry["subjects"])
                if author == "advisor":
                    saved.update(review=revision, reviewed=at, reviewRef=entry["ref"])
            table[k] = saved
        if target == "item":
            # Replacement and withdrawal invalidate the old owners too.
            for row in (old, table.get(k)):
                if row:
                    for owner in row["subjects"]:
                        affected[owner].add(("queue" if row["kind"] == "task" else "question", None))
        elif target == "slot":
            affected[k].add(("assignment", None))
        elif kind == "withdraw":
            affected[k].add(("question", None))
    require(len(slots) <= 65 and (not slots or GENERAL in slots) and len(items) <= 128)
    require(sum(row["kind"] == "headline" for row in items.values()) <= 1)
    require(reviews.keys() <= slots.keys())
    for slot in slots.values():
        require(set(slot["dependsOn"]) <= slots.keys())
    for item in items.values():
        require(set(item["dependsOn"]) <= slots.keys())
        if item["queueId"]:
            require(all("queue" in slots[s]["sources"] for s in item["subjects"]))
    return affected


def _links(slots):
    return {s: set(row["dependsOn"]) for s, row in slots.items()}


def _mark(state, before, affected, revision, at):
    # Use both edge sets exactly once. Later occurrences follow only surviving edges.
    graph = _links(state.get("slots", {}))
    parents = defaultdict(set)
    for subject, deps in graph.items():
        for dep in deps | before.get(subject, set()):
            parents[dep].add(subject)
    direct = set(affected)
    pending = deque(sorted(direct))
    marks = state.setdefault("marks", {})
    while pending:
        subject = pending.popleft()
        for dependent in sorted(parents[subject]):
            if dependent not in affected:
                pending.append(dependent)
            if dependent not in direct:
                affected[dependent].add(("linked", subject))
    for subject in marks.keys() - graph.keys():
        del marks[subject]
    for subject in graph.keys() & affected.keys():
        prior = marks.get(subject, {})
        marks[subject] = {k: v for k, v in prior.items()
                          if v["kind"] != "linked" or v["role"] in graph[subject]}
        for kind, role in affected[subject]:
            marks[subject][kind + "/" + (role or "")] = dict(kind=kind, role=role, revision=revision, at=at)


def apply(state, batch, revision, at):
    """Fold a single owned batch. The caller commits or discards the whole state."""
    require(type(batch) is dict and type(batch.get("base")) is int and batch["base"] == revision - 1)
    before = _links(state.get("slots", {}))
    if batch["op"] == "record":
        changes = _record(state, batch, revision, at)
    else:
        changes = defaultdict(set)
        for event in observe(state, batch, revision, at):
            subject = event["subject"]
            slot = state.get("slots", {}).get(subject)
            if slot and batch["source"] in slot["sources"]:
                changes[subject].add((event["kind"], event.get("role")))
    _mark(state, before, changes, revision, at)
    return state


def _why(kind, subject, at=None, seat=None):
    return dict(kind=kind, subjectId=subject, seatId=seat, atMs=at)


def _gap(row, subject, kind):
    row.update(freshness="unknown", evidenceAtMs=None, reasons=[_why("gap", subject), _why(kind, subject)])


def _fresh(row, subject, review, expires, mark, now):
    if not review:
        row.update(freshness="unreviewed", reasons=[])
    elif mark["revision"] > review:
        row.update(freshness="changed", reasons=[_why(mark["kind"], subject, mark["at"])])
    elif now >= expires:
        row.update(freshness="aged", reasons=[_why("age", subject, expires)])
    else:
        row.update(freshness="current", reasons=[])


def _depend(row, dependency):
    """Unknown dominates every state. Only a current claim can be downgraded to changed."""
    if dependency["freshness"] == "unknown" and row["freshness"] != "unknown":
        _gap(row, dependency["id"], "linked")
        return True
    if dependency["freshness"] != "current" and row["freshness"] == "current":
        row.update(freshness="changed", reasons=[_why("linked", dependency["id"], dependency["evidenceAtMs"])])
        return True
    return False


def _links_at_cut(rows):
    # Each row can change twice at most. Cycles never make the walk unbounded.
    parents = defaultdict(list)
    for row in rows.values():
        for dep in row["dependsOn"]:
            parents[dep].append(row)
    pending = deque(rows.values())
    while pending:
        dep = pending.popleft()
        for row in parents[dep["id"]]:
            if _depend(row, dep):
                pending.append(row)


def _reasons(row, events, ids, binding, review):
    """Keep the last occurrence of each kind and source. Never transfer a report to a successor."""
    result = []
    for event in sorted(events.values(), key=lambda e: (e["kind"] not in ("assignment", "group"),
                                                        -e["revision"], e["kind"], e["role"] or "")):
        if event["revision"] <= review["revision"]:
            continue
        kind, role = event["kind"], event["role"]
        who = ids[role] if kind == "linked" else row["id"]
        seat = None
        if kind in ("report", "advice"):
            if binding and event["revision"] < binding["revision"]:
                continue
            seat = next((s["id"] for s in row["seats"] if s["role"] == role), None)
        result.append(_why(kind, who, event["at"], seat))
    return result[:8]


def project(state, scope, epoch, version, at):
    """Produce a complete wire document from a bounded set of current facts."""
    facts = state.get("facts", {})
    observations = [table for group in facts.values() for table in group.values()]
    if any(f["status"] == "withheld" for table in observations for f in table.values()):
        return dict(schema="pairs.briefing-error/1", code="withheld")

    def opaque(*parts):
        return key([scope, epoch, *parts])[:32]

    slots = state.get("slots", {})
    events = state.get("marks", {})
    marks = {s: max(changes.values(), key=lambda x: x["revision"]) for s, changes in events.items()}
    reviews = state.get("reviews", {})
    items = state.get("items", {})
    ids = {s: opaque("subject", s, slot["birth"]) for s, slot in slots.items()}
    until = min(at + 60_000, MAX)
    # No cached positive answer may outlive even one of its inputs.
    for table in (slots, reviews, items, state.get("bindings", {}), *observations):
        for record in table.values():
            if record["until"] > at:
                until = min(until, record["until"])
    for review in reviews.values():
        if review["reviewBy"] > at:
            until = min(until, review["reviewBy"])
    if slots and slots[GENERAL]["until"] <= at:
        slots, items = {}, {}

    subjects, bindings = {}, {}
    for s in sorted(slots):
        slot, mark, review = slots[s], marks[s], reviews.get(s)
        binding = state.get("bindings", {}).get(s)
        missing = None
        seats = []
        if s != GENERAL:
            if not binding or binding["until"] <= at or slot["until"] <= at:
                missing = "assignment"
            else:
                bindings[s] = [binding["round"], binding["revision"]]
                for seat in slot["seats"]:
                    role = seat["role"]
                    if seat["owner"] != binding[role]:
                        missing = "assignment"
                        continue
                    seats.append(dict(id=opaque("seat", ids[s], role, binding[role], bindings[s]),
                                      name=seat["name"], role=role, window=seat["window"]))
        for source in slot["sources"]:
            by_ref = facts.get(s, {}).get(source)
            if not by_ref or any(f["status"] != "known" or f["until"] <= at for f in by_ref.values()):
                missing = _kind(source)
                break
        row = dict(id=ids[s], type="general" if s == GENERAL else "pair", seats=seats, roundId=None,
                   dependsOn=[ids[d] for d in slot["dependsOn"]], state="unknown", summary=None, waitingFor=None,
                   earlier=None, reviewedAtMs=review["at"] if review else None, evidenceAtMs=mark["at"])
        if missing:
            _gap(row, ids[s], missing)
        else:
            _fresh(row, ids[s], review and review["revision"], review and review["reviewBy"], mark, at)
            if row["freshness"] == "changed":
                row["reasons"] = _reasons(row, events[s], ids, binding, review)
            if row["freshness"] == "current" and review["state"] == "unassigned" and binding["round"] is not None:
                _gap(row, ids[s], "assignment")
        subjects[s] = row

    for item in items.values():
        if at >= item["until"] and item["kind"] in ("question", "answer", "hold", "task"):
            for owner in item["subjects"]:
                _gap(subjects[owner], ids[owner], "queue" if item["kind"] == "task" else "question")
    _links_at_cut(subjects)
    for s, row in subjects.items():
        if row["freshness"] == "current":
            row.update({field: reviews[s][field] for field in ("state", "summary", "waitingFor")})
        elif row["freshness"] in ("changed", "aged"):
            review = reviews[s]
            binding = state.get("bindings", {}).get(s)
            if (review["descriptive"] and at < review["until"] and review["revision"] >= slots[s]["revision"]
                    and (not binding or review["revision"] >= binding["revision"])
                    and all(r["kind"] in ("age", "report", "advice", "writer", "job") for r in row["reasons"])):
                row["earlier"] = review["summary"]

    complete = bool(subjects) and all(row["freshness"] != "unknown" for row in subjects.values())
    output = []
    for k in sorted(items):
        item = items[k]
        deps = item["dependsOn"]
        latest = max(deps, key=lambda s: marks[s]["revision"])
        mark = marks[latest]
        area = "queue" if item["queueId"] else AREAS[item["kind"]]
        row = dict(id=opaque("item", k), area=area, owners=[ids[s] for s in item["subjects"]],
                   dependsOn=[ids[s] for s in deps], title=None, body=None, gate=None, group=None,
                   queueId=item["queueId"], reviewedAtMs=item.get("reviewed"),
                   evidenceAtMs=max(item["at"], mark["at"]))
        _fresh(row, ids[latest], item.get("review"), item["until"], dict(mark, kind="linked"), at)
        for dep in deps:
            _depend(row, subjects[dep])
        if area == "headline" and not complete:
            _gap(row, ids[latest], "linked")
        if row["freshness"] == "current":
            row.update({field: item[field] for field in ("title", "body", "gate")})
        output.append(row)

    roster = [[row["id"], row["seats"], bindings.get(s)] for s, row in subjects.items()]
    return dict(schema="pairs.briefing/1", policy="pairs-briefing/1", scope=scope, epoch=epoch, version=version,
                selectionRevision=opaque("selection", roster), checkedAtMs=at, expiresAtMs=until,
                coverage="complete" if complete else "partial", interpreter=dict(label="Advisor", state="unknown"),
                canRefresh=False, subjects=list(subjects.values()), items=output)
