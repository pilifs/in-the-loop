"""Validate a saved desk answer and select bounded identities. Never forward prose from the file."""
from collections import defaultdict
import re

from factory.base.refs import OID, encoded, key
from factory.rules import pairs

SCHEMA = "factory.pairs.desk/v1"
ID = r"[a-f0-9]{64}"
NAME = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}"
GAPS = {"journal-unavailable", "journal-paused", "journal-moved", "repository-changed",
        "writer-unavailable", "writer-moved", "writer-unknown", "writer-conflict", "writer-base-unknown",
        "queues", "binding", "current-owner-report", "move"}
LIMITS = {"required-reviewers", "verdicts", "series-checks", "preview", "authorization"}
EVENTS = {"PairAssigned", "PairHandoff", "PairBoundary", "PairAdvice", "PairOffer", "PairDecision",
          "PairMove", "PairMoveChecked"}
JOURNAL_GAPS = {"journal-unavailable", "journal-moved", "repository-changed"}
WRITER_GAPS = {"writer-unavailable", "writer-moved"}


def require(ok):
    if not ok:
        raise ValueError("invalid desk observation")


def matches(pattern, value):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def number(value):
    return type(value) is int and 0 <= value < 2**63


def items(values, limit=100_000):
    require(type(values) is list and len(values) <= limit)
    return values


def unique(index, identity, value):
    require(identity not in index)
    index[identity] = value


def seat(p, events):
    """The producer's cleanup label alone cannot establish an explicit close."""
    ident = p["assignment"]
    require(matches(ID, ident) and matches(NAME, p["seat"]))
    require(p["role"] in ("worker", "reviewer", "advisor", "actions", "log", "watcher"))
    require(p["active"] is None or type(p["active"]) is bool)
    require(p["cleanup"] in ("open", "due", "closed", "unknown"))
    require(type(p["current"]) is bool and type(p["report"]) is bool)
    for field in ("generation", "activeGeneration", "moveGeneration"):
        require(number(p[field]) if p["active"] else p[field] is None)
    require(not p["active"] or p["generation"] > 0)
    require(p["active"] or not p["current"])
    require(p["inbox"] is None or number(p["inbox"]))
    require(events and events[0]["kind"] == "PairAssigned" and events[0]["id"] == ident)
    reports = [e for e in events if e["kind"] == "PairHandoff"]
    closed = [e for e in reports if e["state"] == "closed"]
    if closed:
        require(closed == [events[-1]] and closed[0]["id"] == key(["closed", ident]))
        reports.pop()
    if p["active"] is None:
        require(p["cleanup"] == "unknown" and "binding" in p["missing"])
    elif p["active"]:
        require(not closed and p["cleanup"] in ("open", "due"))
    else:
        require(closed and p["cleanup"] == "closed")
    require(p["progress"] == (reports[-1] if reports else None))
    require(set(items(p["missing"])) <= GAPS)
    require((p["held"] is None) == (p["inbox"] is None))
    if p["held"] is not None:
        require(set(p["held"]) == {"checkpoint", "handoff", "stop"} and all(number(n) for n in p["held"].values()))
    for field in ("boundary", "watch"):
        if p[field] is not None:
            require(p[field]["kind"] == "PairBoundary" and p[field] in events)
    return {k: p[k] for k in ("assignment", "seat", "role", "generation", "activeGeneration", "cleanup", "current")}


def snapshot(data):
    require(isinstance(data, dict) and data["schema"] == SCHEMA and data["policy"] == pairs.POLICY)
    require(number(data["observedAt"]))
    cut, coverage = data["cut"], data["coverage"]
    require(set(cut) == {"repository", "head", "seq", "line", "writerJournal", "writerControl"})
    require(cut["repository"] is None or matches(r"[a-f0-9]{32}", cut["repository"]))
    require((cut["head"] is None and cut["seq"] is None)
            or (matches(ID, cut["head"]) and number(cut["seq"])))
    for field in ("line", "writerJournal", "writerControl"):
        require(cut[field] is None or matches(OID, cut[field]))
    gaps = items(coverage["gaps"])
    require(set(gaps) <= GAPS and gaps == sorted(set(gaps)))
    roster = coverage["roster"]
    require(roster in ("unknown", "empty", "active"))
    require(coverage["watcher"] == coverage["clients"] == "unknown")
    unavailable = bool(set(gaps) & JOURNAL_GAPS)
    require((roster == "unknown") == (unavailable or "binding" in gaps))
    if not cut["repository"] or not cut["head"]:
        require(unavailable and not data["rounds"])
    if not cut["line"] or not cut["writerJournal"]:
        require(bool(set(gaps) & WRITER_GAPS))

    rounds, seats, actions, history, sequences = {}, {}, {}, {}, set()
    problems = set()
    for row in items(data["rounds"], 10_000):
        team, name, subject = row["team"], row["round"], row["subject"]
        require(matches(NAME, team) and matches(NAME, name) and matches(ID, row["material"]))
        require(subject == key([cut["repository"], team, name]) and type(row["closed"]) is bool)
        require(set(items(row["problems"])) <= set(gaps) and set(items(row["missing"])) <= GAPS | LIMITS)
        problems.update(row["problems"])
        require(row["pin"] == cut["line"] and row["ready"] is None)
        require(row["baseReplaced"] is None or type(row["baseReplaced"]) is bool)
        require(row["review"]["state"] in ("unknown", "no-current-handoff", "partial", "unmatched", "observed-match"))
        integration = row["integration"]
        require(integration["state"] in (*pairs.INCLUDED, "outside", "unknown", "no-change", "unreported", "conflict"))
        for field in ("incoming", "candidate", "before", "after", "descriptor"):
            require(integration[field] == "" or matches(OID, integration[field]))
        members, events = {}, defaultdict(list)
        previous = 0
        for event in items(row["history"]):
            seq, ident, member = event["seq"], event["id"], event["assignment"]
            require(number(seq) and previous < seq <= cut["seq"] and seq not in sequences)
            require(event["kind"] in EVENTS and matches(ID, member) and number(event["at"]))
            require(matches(r"(?:checked-|offer-|decision-)?(?:[a-f0-9]{32}|[a-f0-9]{64})", ident))
            if event["kind"] == "PairHandoff":
                require(matches(NAME, event["phase"]) and event["state"] in (
                    "working", "waiting", "testing", "blocked", "incomplete", "reviewed", "handoff", "closed"))
                for field in ("base", "revision"):
                    require(field not in event or matches(OID, event[field]))
            if event["kind"] == "PairAssigned":
                require(ident == member)
            unique(history, ident, event)
            sequences.add(seq)
            events[member].append(event)
            previous = seq
        for p in items(row["seats"], 10_000):
            member = p["assignment"]
            require(member == key(["assignment", p["seat"], team, name]))
            person = seat(p, events[member])
            require(set(p["missing"]) <= set(row["problems"]))
            unique(members, member, person)
            unique(seats, member, person)
        require(members and members.keys() == events.keys())
        require(row["closed"] == all(p["cleanup"] == "closed" for p in members.values()))
        require(row["closed"] or row["actions"])
        require(set(items(row["review"]["matches"])) <= members.keys() and row["review"]["required"] == "unknown")
        summary = dict(team=team, round=name, material=row["material"], closed=row["closed"],
                       review=row["review"]["state"], integration=integration["state"],
                       revision=integration["incoming"], seats=members)
        unique(rounds, subject, summary)
        for a in items(row["actions"]):
            member, reason, owner = a["assignment"], a["reason"], a["owner"]
            p = members[member]
            require(reason in pairs.CHECKS and matches(ID, a["material"]))
            require(a["missing"] == row["missing"] and a["pin"] == row["pin"])
            require((a["next"], a["expires"]) == pairs.CHECKS[reason])
            require(a["generation"] is None or number(a["generation"]))
            require(a["generation"] == p["generation"] and owner == (p["seat"] if p["generation"] is not None else None))
            refs = items(a["evidence"])
            require(refs and all(r in history and history[r]["assignment"] in members for r in refs))
            stop = refs[0] if reason in ("check-return", "check-offers", "check-holding") else None
            if stop:
                require(history[stop].get("point") == "stop" and history[stop]["assignment"] == member)
            require(a["subject"] == key([subject, member, a["generation"], "return" if stop else reason, stop]))
            identity = dict(team=team, round=name, roundSubject=subject, assignment=member, owner=owner,
                            generation=p["generation"], activeGeneration=p["activeGeneration"],
                            reason=reason, material=a["material"], revision=integration["incoming"])
            unique(actions, a["subject"], identity)
    require(set(gaps) - JOURNAL_GAPS - WRITER_GAPS - {"journal-paused"} == problems)
    if roster != "unknown":
        require((roster == "active") == any(not r["closed"] for r in rounds.values()))
    coming = data["comingUp"]
    wait = coming["landingWait"]
    require(wait in (None, "landing-hold", "writer-paused"))
    # Check the producer's grouping, including all hidden rows, against the original
    # actions. Never rely on the headline, row count or a supplied member label.
    writer = pairs.Writer("", "", paused=wait == "writer-paused", problem="missing" if set(gaps) & WRITER_GAPS else "")
    require(encoded(coming) == encoded(pairs.coming_up(data["rounds"], writer, wait == "landing-hold")))
    groups = {}
    for group in coming["rows"]:
        ids = sorted(m["subject"] for m in group["members"])
        reason = group["reason"]
        shared = reason in ("cleanup", "move", "writer-paused", "landing-hold") or (
            reason == "check-writer" and writer.problem)
        group_id = reason if shared else next(i for i in ids if actions[i]["reason"] == reason)
        unique(groups, group_id, dict(reason=reason, priority=group["priority"], members=ids))
        for ident in ids:
            actions[ident].update(group=group_id, priority=group["priority"])
    return dict(cut=cut, roster=roster, gaps=gaps, wait=wait, rounds=rounds, actions=actions, groups=groups,
                history=history)
