"""Read pair metadata and writer evidence at two independent, explicit positions."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
import re
import subprocess
import time

from engine.python import itl_work
from factory.base import pair_replay, pairing
from factory.base.problem import Problem
from factory.base.refs import JOURNAL, LINE, full_sha
from factory.landing.commit_writer import Authority
from factory.rules import pairs as rules
from factory.services.pairs import DECISIONS, POINTS, address, slot

KINDS = ("PairAssigned", "PairHandoff", "PairAdvice", "PairBoundary", "PairOffer",
         "PairDecision", "PairMove", "PairMoveChecked")
PAGE = 250
UNREADABLE = (KeyError, ValueError, TypeError, IndexError, AttributeError, Problem,
              OSError, subprocess.SubprocessError, itl_work.WorkError)


def require(condition):
    if not condition:
        raise ValueError("inconsistent pair evidence")


def choice(value, options):
    require(value in options)
    return value


def identity(value):
    # Restrict output even if another producer writes a valid ITL name.
    require(re.fullmatch(r"(?:checked-|offer-|decision-)?(?:[0-9a-f]{32}|[0-9a-f]{64})", value))
    return value


def select(row, kind):
    """Do not retain prose, note references, digests, actor IDs or consumer state."""
    e = row["event"]
    require(e["version"] == 1 and e["kind"] == kind)
    data, event = e["data"], identity(e["id"])
    at = row["recorded"]["at"]
    require(type(at) is int)
    member = event if kind == "PairAssigned" else identity(data.get("member") or data.get("recipient"))
    entry = rules.Fact(row["seq"], event, kind, member, at, pairing.session(e["actor"]))
    if kind == "PairAssigned":
        workspace = pairing.word(data["workspace"]) if "workspace" in data else ""
        return replace(entry, seat=pairing.word(data["seat"]), team=pairing.word(data["team"]),
                       round=pairing.word(data["round"]), role=choice(data["role"], pairing.ROLES),
                       workspace=workspace)
    if kind == "PairHandoff":
        states = ("working", "waiting", "testing", "blocked", "incomplete", "reviewed", "handoff", "closed")
        return replace(entry, state=choice(data["state"], states), phase=pairing.word(data["phase"]),
                       revision=full_sha(data["revision"]) if "revision" in data else "",
                       base=full_sha(data["base"]) if "base" in data else "", report="report" in data)
    if kind == "PairAdvice":
        # A deferral has a single decision input instead of two assignments.
        inputs = e["inputs"]
        prior = identity(inputs[0]) if len(inputs) == 1 else ""
        return replace(entry, topic=slot(data), deferred_from=prior,
                       point=choice(data["earliest"], ("checkpoint", "handoff", "stop")))
    if kind == "PairBoundary":
        return replace(entry, point=choice(data["point"], POINTS))
    if kind == "PairDecision":
        return replace(entry, advice=identity(data["advice"]),
                       state=choice(data["decision"], (*DECISIONS, "withdrawn", "superseded")))
    if kind == "PairOffer":
        return replace(entry, advice=identity(data["advice"]), boundary=identity(data["boundary"]))
    if kind == "PairMoveChecked":
        return replace(entry, state=choice(data["result"], ("unchanged", "moved")))
    return entry


class Moved(Exception):
    """Mutable facts must all belong to the same head, even at equal sequence."""


def ask(work, questions, cut=None):
    reply = work.ask(*questions)
    head, seq, answers = reply["head"], reply["seq"], reply["answers"]
    require(re.fullmatch("[0-9a-f]{64}", head) and type(seq) is int and seq >= 0 and len(answers) == len(questions))
    if cut and (head, seq) != (cut.head, cut.seq):
        raise Moved
    return head, seq, answers


def page(answer, after, seq):
    rows, more = answer["events"], answer["after"]
    require(len(rows) <= PAGE)
    for row in rows:
        require(type(row["seq"]) is int and after < row["seq"] <= seq)
        after = row["seq"]
    require(more is None or rows and more == after)
    return rows, more


def history(work, repository, previous, *, pause=None):
    """Read immutable events only through the first sequence. A test or an
    in-process reader can reuse a trusted prefix from this same journal.

    Only the follower supplies a pause check. None for consumers then means
    an unfinished prefix. It ends at the last event before which nothing is
    missing, has no head and cannot be used for a desk observation. A single
    page is never worth a pause. Reading it again costs the same.
    """
    after, events = 0, []
    if previous:
        require(previous.repository == repository and not previous.problem)
        after, events = previous.seq, list(previous.events)
    cursors = dict.fromkeys(KINDS, after)
    cut = None
    while cursors:
        queries = [{"list": dict(keys={"kind": k}, after=n, limit=PAGE)} for k, n in cursors.items()]
        head, seq, pages = ask(work, [{"status": {}}, *queries])
        status = pages.pop(0)
        require(status["events"] == seq and type(status["paused"]) is bool)
        if cut is None:
            require(seq >= after)
            cut = rules.Journal(repository, head, seq, paused=status["paused"])
            consumers = {c["consumer"]: c["outstanding"] for c in status["consumers"] if c["outstanding"]}
        require(seq >= cut.seq and (head != cut.head or cut.seq == seq))
        following = {}
        for (kind, start), answer in zip(cursors.items(), pages):
            rows, more = page(answer, start, seq)
            events.extend(select(r, kind) for r in rows if r["seq"] <= cut.seq)
            if more and more < cut.seq:
                following[kind] = more
        cursors = following
        if pause and len(events) - (len(previous.events) if previous else 0) > PAGE and pause():
            # Each kind advances independently. Retain only the range that *all*
            # of them covered. The rest will be requested again after this point.
            cut = replace(cut, head="", seq=min(following.values(), default=cut.seq))
            events = [e for e in events if e.seq <= cut.seq]
            consumers = None
            break
    events.sort(key=lambda e: e.seq)
    seen = {}
    last = 0
    for e in events:
        require(last < e.seq and e.id not in seen)
        last = e.seq
        seen[e.id] = e
        require(seen[e.member].kind == "PairAssigned")
        if e.advice:
            require(seen[e.advice].kind == "PairAdvice" and seen[e.advice].member == e.member)
        if e.deferred_from:
            prior = seen[e.deferred_from]
            require(prior.kind == "PairDecision" and prior.state == "defer" and prior.member == e.member
                    and seen[prior.advice].topic == e.topic and e.point in ("handoff", "stop")
                    and POINTS[e.point] >= POINTS[seen[prior.advice].point])
        if e.boundary:
            b = seen[e.boundary]
            require(b.kind == "PairBoundary" and b.member == e.member and seen[e.advice].seq < b.seq
                    and POINTS[b.point] >= POINTS[seen[e.advice].point])
    return replace(cut, events=tuple(events)), consumers


def bindings(work, cut, consumers):
    assignments = [e for e in cut.events if e.kind == "PairAssigned"]
    names = {address(k, a.seat) for a in assignments for k in ("active", "owner", "moving")}
    names.update(address("workspace", a.workspace) for a in assignments if a.workspace)
    retired = {e.advice for e in cut.events if e.kind == "PairDecision"}
    pending = [e for e in cut.events if e.kind == "PairAdvice" and e.id not in retired]
    names.update(e.topic for e in pending)
    queues = {address(k, a.id) for k in ("held", "inbox") for a in assignments}
    to_read = {c: 0 for c in consumers if c in queues}
    require(all(c in queues for c in consumers if c.startswith(("pairs/held/", "pairs/inbox/"))))
    values, opened = {}, defaultdict(list)
    # Ask for the reverse session bindings too. A replacement has no new
    # assignment event and can therefore introduce a previously unseen key.
    while names or to_read:
        queries = [{"value": name} for name in sorted(names)]
        queries.extend({"list": dict(consumer=c, open=True, data=False, after=n, limit=PAGE)}
                       for c, n in to_read.items())
        _, _, rows = ask(work, queries, cut)
        following = set()
        for name, row in zip(sorted(names), rows):
            require(row["name"] == name and type(row["generation"]) is int and row["generation"] >= 0)
            values[name] = row["value"], row["generation"]
            if name.startswith("pairs/owner/") and row["value"]:
                require(re.fullmatch(r"pairs/session/[0-9a-f]{64}", row["value"]))
                following.add(row["value"])
        later = {}
        for (c, start), answer in zip(to_read.items(), rows[len(names):]):
            batch, more = page(answer, start, cut.seq)
            for row in batch:
                opened[c].append(identity(row["event"]["id"]))
            if more:
                later[c] = more
        names, to_read = following - values.keys(), later

    require(all(values[e.topic][0] == e.id for e in pending))
    require(all(len(opened[c]) == consumers[c] for c in queues if c in consumers))
    assigned = {a.id: a for a in assignments}
    by_event = {e.id: e for e in cut.events}
    for a in assignments:
        name = a.seat
        current, generation = values[address("active", name)]
        require(not current or assigned[current].seat == name)
        active = current == a.id
        who, owner_gen = values[address("owner", name)]
        move, move_gen = values[address("moving", name)]
        if active:
            if not who or values[who][0] != name or (a.workspace and values[address("workspace", a.workspace)][0] != name):
                who = ""
            if move:
                require(by_event[move].member == a.id and by_event[move].kind == "PairMove")
        held = tuple(opened[address("held", a.id)])
        inbox = tuple(by_event[i].advice for i in opened[address("inbox", a.id)])
        yield rules.Binding(a.id, active, owner_gen if active else 0, who if active else "",
                            (move or "") if active else "", held, inbox, generation, move_gen)


def journal(work, repository, previous=None):
    cut = rules.Journal(repository, "", 0)
    for _ in range(2):
        try:
            cut, counts = history(work, repository, previous)
            return replace(cut, bindings=tuple(bindings(work, cut, counts)))
        except Moved:
            continue
        except UNREADABLE:
            return replace(cut, problem="journal-unavailable")
    return replace(cut, problem="journal-moved")


def inclusion(authority, incoming, line, journal):
    """A receipt is about a submission. Its admitted commit may be a merge."""
    submission = "land-candidate/" + incoming
    try:
        receipt = authority.receipt(submission)
        included = authority.ancestor(incoming, line)
        if receipt is None:
            return rules.Inclusion(incoming, "indirect" if included else "outside")
        before, after, candidate, descriptor = (full_sha(receipt[k]) for k in ("before", "after", "candidate", "descriptor"))
        evidence = receipt["evidence"]
        integrity = evidence["integrity"]
        replayed = pair_replay.valid(receipt, incoming)
        valid = (receipt["submission"] == submission and (included or replayed) and evidence["checkedBase"] == before
                 and type(integrity["errors"]) is int and integrity["errors"] == 0
                 and authority.ancestor(descriptor, journal) and authority.ancestor(authority.current_revision(after), line))
        if receipt["state"] == "accepted":
            valid = (valid and receipt["kind"] == "CommitLanded" and integrity["status"] == "passed"
                     and candidate == after == evidence["candidate"] and authority.ancestor(before, after)
                     and (authority.ancestor(after, line) if replayed else authority.ancestor(incoming, candidate)))
        else:
            valid = (valid and receipt["state"] == "satisfied" and receipt["kind"] == "SubmissionSatisfied"
                     and before == after and candidate == incoming and authority.ancestor(incoming, before)
                     and evidence["alreadyReachable"] is True and integrity["status"] == "already-reachable")
        if valid:
            return rules.Inclusion(incoming, receipt["state"], candidate, before, after, descriptor)
        return rules.Inclusion(incoming, "conflict")
    except UNREADABLE:
        return rules.Inclusion(incoming, "unknown")


def position(authority):
    refs = authority.look(LINE, JOURNAL)
    line, _ = refs[LINE]
    journal, record = refs[JOURNAL]
    require(record["after"] == line)
    return full_sha(line), full_sha(journal)


def writer(authority, revisions, bases=()):
    line = head = ""
    try:
        line, head = position(authority)
        mode = authority.mode()
        control = full_sha(mode["ref"]) if mode.get("ref") else None
        results = tuple(inclusion(authority, sha, line, head) for sha in revisions)
        replaced, unknown = [], []
        # The writer excludes each removed root and *all* of its descendants.
        # A private base alone proves nothing: it can be an unlanded part.
        for base in bases:
            try:
                if any(authority.ancestor(full_sha(old), base) for old in mode.get("excluded", ())):
                    require(not authority.ancestor(base, line))
                    replaced.append(base)
            except UNREADABLE:
                unknown.append(base)
        if (line, head) != position(authority) or authority.mode().get("ref") != control:
            return rules.Writer(line, head, problem="writer-moved")
        return rules.Writer(line, head, results, replaced_bases=tuple(replaced),
                            unknown_bases=tuple(unknown), control=control, paused=mode.get("mode") == "paused")
    except UNREADABLE:
        return rules.Writer(line, head, problem="writer-unavailable")


class LocalAuthority(Authority):
    def command(self, *args, **options):
        # Even a missing object in a partial clone must remain an unknown.
        return super().command("--no-lazy-fetch", *args, **options)


def read(root, *, landing_hold=False):
    cut = rules.Journal("", "", 0, problem="journal-unavailable")
    try:
        path = pairing.common_dir(root) / "itl/repository"
        repository = path.read_text().strip()
        require(re.fullmatch("[0-9a-f]{32}", repository))
        cut = journal(itl_work.Work(root), repository)
        if path.read_text().strip() != repository:
            cut = rules.Journal("", "", 0, problem="repository-changed")
    except UNREADABLE:
        cut = rules.Journal("", "", 0, problem="journal-unavailable")
    try:
        line = writer(LocalAuthority(root), rules.candidates(cut.events), rules.open_bases(cut))
    except UNREADABLE:
        line = rules.Writer("", "", problem="writer-unavailable")
    return rules.evaluate(cut, line, time.time_ns() // 1_000_000, landing_hold=landing_hold)
