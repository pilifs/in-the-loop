"""What the observed assignments need next. No reads, effects or implicit clock.

The history, live bindings and writer observations are separate inputs. In
particular a PairAssigned event survives both a close and an owner change.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
import re

from factory.base.refs import OID, key

POLICY = "pairs-desk/2"
MOVE_GRACE_MS = 60_000  # One observation interval, without keeping a cursor.
INCLUDED = ("accepted", "satisfied", "indirect")


@dataclass(frozen=True)
class Fact:
    """Selected fields only. Actor and topic are opaque comparison keys."""
    seq: int
    id: str
    kind: str
    member: str  # assignment, including the recipient for advice and decisions
    at: int = 0
    actor: str = ""
    workspace: str = ""
    seat: str = ""
    role: str = ""
    team: str = ""
    round: str = ""
    state: str = ""
    phase: str = ""
    base: str = ""
    revision: str = ""
    report: bool = False
    point: str = ""  # boundary or earliest release
    topic: str = ""
    advice: str = ""
    boundary: str = ""
    deferred_from: str = ""


@dataclass(frozen=True)
class Binding:
    """At one head, by assignment. Queue entries are advice IDs in both stages."""
    member: str
    active: bool
    generation: int = 0
    owner: str = ""
    moving: str = ""
    held: tuple[str, ...] = ()
    inbox: tuple[str, ...] = ()
    active_generation: int = 0
    move_generation: int = 0


@dataclass(frozen=True)
class Journal:
    repository: str
    head: str
    seq: int
    events: tuple[Fact, ...] = ()
    bindings: tuple[Binding, ...] = ()
    paused: bool = False
    problem: str = ""


@dataclass(frozen=True)
class Inclusion:
    incoming: str
    state: str
    candidate: str = ""
    before: str = ""
    after: str = ""
    descriptor: str = ""


@dataclass(frozen=True)
class Writer:
    line: str
    journal: str
    results: tuple[Inclusion, ...] = ()
    problem: str = ""
    replaced_bases: tuple[str, ...] = ()
    unknown_bases: tuple[str, ...] = ()
    control: str | None = None
    paused: bool = False


def progress(events):
    """Keep the last work report across closure, never across resumed work."""
    return {e.member: e for e in events if e.kind == "PairHandoff" and e.state != "closed"}


def handoffs(events):
    last = progress(events)
    return [p for e in events if e.kind == "PairAssigned" and e.role == "worker"
            and (p := last.get(e.id)) and p.state == "handoff" and p.revision]


def candidates(events):
    return sorted({p.revision for p in handoffs(events) if p.revision != p.base})


def open_bases(journal):
    active = {b.member for b in journal.bindings if b.active}
    return sorted({p.base for p in handoffs(journal.events) if p.member in active and p.base})


def timeline(e):
    row = dict(seq=e.seq, id=e.id, kind=e.kind, at=e.at, assignment=e.member)
    for field in ("state", "phase", "base", "revision", "point", "advice", "boundary"):
        if value := getattr(e, field):
            row[field] = value
    if e.deferred_from:
        row["deferredFrom"] = e.deferred_from
    return row


def observe(events, binding):
    """Each seat keeps its last check independently of its progress and decisions."""
    seat = events[0]
    last = progress(events).get(seat.id)
    closed = boundary = active_stop = move = None
    advice, offered, retired, stops = {}, {}, set(), {}
    for e in events:
        if e.kind == "PairBoundary":
            boundary = e
            active_stop = e if e.point == "stop" else None
        elif e.kind == "PairHandoff" and e.state == "closed":
            closed = e
            active_stop = None
        elif e.kind == "PairHandoff" and e.state in ("working", "testing"):
            active_stop = None
        elif e.kind == "PairAdvice":
            advice[e.id] = e
            if active_stop and e.point == "checkpoint":
                stops[e.id] = active_stop
        elif e.kind == "PairOffer":
            offered[e.advice] = e
        elif e.kind == "PairDecision":
            retired.add(e.advice)
        elif e.kind in ("PairMove", "PairMoveChecked"):
            move = e

    missing = []
    active = binding.active if binding else None
    if not binding or active == bool(closed) or (active and not (binding.owner and binding.generation)):
        missing.append("binding")
        active = None
    owner = binding.owner if active else None
    current = bool(owner and (last.actor == owner if last else not seat.actor or seat.actor == owner))
    if active and not current:
        missing.append("current-owner-report")
    pending = set(advice) - retired
    held, inbox = pending - offered.keys(), pending & offered.keys()
    known = (binding and held == set(binding.held) and inbox == set(binding.inbox)
             and not (closed and pending))
    if not known:
        missing.append("queues")
    if binding and active and binding.moving != (move.id if move and move.kind == "PairMove" else ""):
        missing.append("move")
    batches = defaultdict(list)
    # A contradictory queue snapshot cannot retire a known concern.
    possibly_held = held | set(binding.held) if binding else held
    for item in advice:
        if item in possibly_held and item in stops:
            batches[stops[item]].append(item)
    returns = []
    for stop, items in batches.items():
        # A new boundary alone does not settle an item. A partially offered
        # batch stays visible, but calling for a return is now out of date.
        # Resuming work without a new boundary retracts the return concern.
        resumed = any(e.kind == "PairHandoff" and e.state in ("working", "testing") and e.seq > stop.seq
                      for e in events)
        if not known or not owner or stop.actor != owner or not current:
            reason = "check-holding"
        elif boundary != stop:
            reason = "check-offers"
        elif resumed:
            continue
        else:
            reason = "check-return"
        returns.append(dict(stop=stop.id, items=items, reason=reason))

    counts = {point: sum(a.id in held and a.point == point for a in advice.values())
              for point in ("checkpoint", "handoff", "stop")} if known else None
    # A predecessor's boundary remains in history. Only this owner's own
    # declaration can describe a stop or return on the current assignment.
    watch = None
    if current and seat.role == "reviewer" and boundary and boundary.actor == owner:
        if active_stop or boundary.point == "start" and (not last or boundary.seq > last.seq):
            watch = boundary
    return dict(assignment=seat.id, seat=seat.seat, role=seat.role, active=active,
                generation=binding.generation if active else None, availability="unknown",
                activeGeneration=binding.active_generation if active else None,
                moveGeneration=binding.move_generation if active else None,
                moving=binding.moving if active else None, current=current,
                progress=timeline(last) if last else None, report=bool(last and last.report),
                boundary=timeline(boundary) if boundary else None,
                watch=timeline(watch) if watch else None,
                cleanup="closed" if closed and active is False else "open" if active else "unknown",
                held=counts, inbox=len(inbox) if known else None, returns=returns, missing=missing)


def scope(person, state):
    report = person["progress"] or {}
    if person["current"] and person["report"] and report.get("state") == state:
        fields = tuple(report.get(k) for k in ("phase", "base", "revision"))
        if all(fields) and all(re.fullmatch(OID, sha) for sha in fields[1:]):
            return fields
    return None


def review_after(events, member, target):
    """A reviewer can report first, but only for this worker's current assignment and range."""
    return max((e.seq for e in events if e.member == member and (e.kind == "PairAssigned" or
                e.kind == "PairHandoff" and (e.state != "handoff" or (e.phase, e.base, e.revision) != target))),
               default=0)


def coverage(people, events):
    workers = [p for p in people if p["role"] == "worker" and p["active"]]
    reviewers = [p for p in people if p["role"] == "reviewer" and p["active"]]
    matched = []
    worker = workers[0] if len(workers) == 1 else None
    target = worker and scope(worker, "handoff")
    if target:
        resumed = review_after(events, worker["assignment"], target)
        matched = [p["assignment"] for p in reviewers if scope(p, "reviewed") == target
                   and p["progress"]["seq"] > resumed]
    if not worker or not reviewers or any(p["active"] is None and p["role"] in ("worker", "reviewer") for p in people):
        state = "unknown"
    elif not target:
        state = "no-current-handoff"
    elif len(matched) == len(reviewers):
        state = "observed-match"
    else:
        state = "partial" if matched else "unmatched"
    return dict(state=state, matches=matched, required="unknown")


# Short enough for a single terminal row. None of these is an instruction to a client.
CHECKS = {
    "check-return": ("Confirm whether a return is needed", "holding ends or work resumes"),
    "check-offers": ("Verify the remaining offers", "holding ends"),
    "check-holding": ("Recheck ownership and holding", "binding and queues confirmed"),
    "check-binding": ("Verify the current assignment", "binding and report confirmed"),
    "move": ("Arrange a move to the current line and refresh both reports", "the reported base changes"),
    "check-move": ("Reconcile the workspace move at return", "move checked"),
    "blocked": ("Verify the reported blocker", "work report changes"),
    "incomplete": ("Identify the outstanding check", "work report changes"),
    "check-writer": ("Verify inclusion on the writer line", "writer evidence confirmed"),
    "review": ("Check the uncovered range", "report or candidate changes"),
    "roster": ("Confirm who covers the handoff", "coverage or candidate changes"),
    "verify": ("Verify verdicts, series checks and a fresh preview", "reports or candidate change"),
    "decide": ("Check pending decisions at the next break", "inbox changes"),
    "cleanup": ("Reconcile at the next authorized return", "assignment closes"),
    "observe": ("Recheck at the next report", "progress or ownership changes"),
}


def move_due(moving, events, now_ms):
    """Only a recent, timed intent can safely wait. Keep a missing or skewed clock visible."""
    if not moving:
        return False
    intent = next((e for e in reversed(events) if e.id == moving and e.kind == "PairMove"), None)
    return not (intent and intent.at > 0 and 0 <= now_ms - intent.at < MOVE_GRACE_MS)


def describe(journal, writer, events, bindings, results, now_ms):
    by_member = defaultdict(list)
    for e in events:
        by_member[e.member].append(e)
    people = [observe(rows, bindings.get(m)) for m, rows in by_member.items()]
    team, name = events[0].team, events[0].round
    review = coverage(people, events)
    active_workers = [p for p in people if p["role"] == "worker" and p["active"]]
    workers = active_workers or [p for p in people if p["role"] == "worker"]
    worker = workers[0] if len(workers) == 1 else None
    report = worker and worker["progress"]
    incoming = report.get("revision") if report and report["state"] == "handoff" else None
    integration = results.get(incoming, Inclusion(incoming or "", "unknown" if incoming else "unreported"))
    # Report scope belongs to the assignment. Another round can legitimately
    # have an admission for this same object while this one has no delta.
    if incoming and incoming == report.get("base"):
        integration = Inclusion(incoming, "no-change")
    elif writer.problem and incoming:
        integration = Inclusion(incoming, "unknown")
    closed = all(p["cleanup"] == "closed" for p in people)
    base = report.get("base") if incoming and worker["active"] else None
    replaced = base in writer.replaced_bases and not writer.problem
    unknown = base in writer.unknown_bases
    included = integration.state in INCLUDED and not (replaced or unknown)
    missing = sorted({gap for p in people for gap in p["missing"]})
    # Historical integration gaps stay visible on their own rows. Only an
    # open assignment can need a writer check or affect current coverage.
    problems = list(missing)
    if unknown:
        missing.append("writer-base-unknown")
    if integration.state in ("unknown", "conflict"):
        missing.append("writer-" + integration.state)
    if not closed:
        problems = list(missing)
        missing.extend(["required-reviewers", "verdicts", "series-checks", "preview", "authorization"])

    subject = key([journal.repository, team, name])
    actions = []
    history = [timeline(e) for e in events]

    def suggest(p, code, evidence=(), stop=None):
        step, expires = CHECKS[code]
        identity = key([subject, p["assignment"], p["generation"], "return" if stop else code, stop])
        actions.append(dict(subject=identity, owner=p["seat"] if p["active"] else None,
                            assignment=p["assignment"], generation=p["generation"],
                            reason=code, next=step, expires=expires, evidence=list(evidence)))

    for p in people:
        status = p["progress"] or {}
        evidence = [p["assignment"]] + ([status["id"]] if status else [])
        for batch in p["returns"]:
            suggest(p, batch["reason"], [batch["stop"], *batch["items"]], batch["stop"])
        if p["missing"]:
            suggest(p, "check-binding", evidence)
        if not p["active"]:
            continue
        if move_due(p["moving"], by_member[p["assignment"]], now_ms):
            suggest(p, "check-move", [p["moving"]])
        if p["current"] and status.get("state") in ("blocked", "incomplete"):
            suggest(p, status["state"], evidence)
        if p["inbox"]:
            suggest(p, "decide", [e.id for e in by_member[p["assignment"]] if e.kind == "PairOffer"
                                  and e.advice in bindings[p["assignment"]].inbox])
        if included:
            p["cleanup"] = "due"
            suggest(p, "cleanup", evidence)

    if worker and incoming and not included and not closed:
        if replaced and worker["current"]:
            suggest(worker, "move", [report["id"]])
        elif unknown or integration.state in ("unknown", "conflict"):
            suggest(worker, "check-writer", [report["id"]])
        # Missing writer evidence gates a preview, not a review of the range.
        if not replaced and scope(worker, "handoff"):
            if review["state"] == "unknown":
                suggest(worker, "roster", [report["id"]])
            elif review["state"] == "observed-match":
                if not unknown and integration.state == "outside":
                    suggest(worker, "verify", [report["id"], *(p["progress"]["id"] for p in people
                                                               if p["assignment"] in review["matches"])])
            else:
                for p in people:
                    if p["current"] and p["role"] == "reviewer" and p["assignment"] not in review["matches"]:
                        suggest(p, "review", [report["id"], p["assignment"]])
    if not actions and not closed:
        person = next((p for p in people if p["active"] and p["role"] == "worker"),
                      next(p for p in people if p["active"]))
        suggest(person, "observe", [(person["progress"] or {}).get("id", person["assignment"])])
    actions.sort(key=lambda a: list(CHECKS).index(a["reason"]))
    # Only a move needing a check changes the recommendation. The raw intent
    # and its generation are always visible in the seat and history.
    # An unknown roster can replace the individual actions with a single
    # assignment check. Observations of its known reviewers still matter.
    review_checks = set()
    if incoming and not (included or closed or replaced) and scope(worker, "handoff"):
        review_checks = {p["assignment"] for p in people if p["role"] == "reviewer" and p["current"]
                         and p["assignment"] not in review["matches"]}
    handoff_seq = evidence_order(history)[report["id"]] if review_checks else 0
    material = [(p["assignment"], p["generation"], p["activeGeneration"], p["cleanup"], p["held"], p["inbox"], p["report"],
                 ((p["watch"] or {}).get("point"), (p["progress"] or {}).get("seq", 0) > handoff_seq)
                 if p["assignment"] in review_checks else None,
                 [(p["progress"] or {}).get(k) for k in ("state", "phase", "base", "revision")])
                for p in people]
    version = key([POLICY, subject, material, review, asdict(integration), missing,
                   [(a["subject"], a["reason"], a["evidence"] if a["reason"] in
                     ("check-return", "check-offers", "check-holding", "check-move", "decide") else []) for a in actions]])
    for action in actions:
        # A partner updating an unrelated report does not change the same
        # recipient's return check or already offered batch.
        basis = ([POLICY, action["reason"], action["evidence"]] if action["reason"] in
                 ("check-return", "check-offers", "check-holding", "check-move", "decide") else version)
        action.update(material=key([basis, action["subject"]]), pin=writer.line or None, missing=missing)
    return dict(subject=subject, material=version, team=team, round=name, closed=closed,
                seats=people, review=review, integration=asdict(integration), pin=writer.line or None,
                baseReplaced=replaced if base and not (unknown or writer.problem) else None,
                ready=None, missing=missing, problems=problems, actions=actions,
                history=history)


def evidence_order(history):
    """An equivalent report can update its evidence ID without renewing the check."""
    reports, order = {}, {}
    for event in history:
        identity, seq = event["id"], event["seq"]
        if event["kind"] == "PairHandoff":
            member = event["assignment"]
            scope = tuple(event.get(k) for k in ("state", "phase", "base", "revision"))
            before, first = reports.get(member, (None, None))
            seq = first if before == scope else seq
            reports[member] = scope, seq
        order[identity] = seq
    return order


SHORT_CHECKS = 3


def coming_up(rounds, writer, landing_hold):
    """Rank checks by who can act and when the need arose. Group only known common conditions."""
    wait = "writer-paused" if writer.paused else "landing-hold" if landing_hold else None
    priorities = ("unassigned", "check", "waiting", "in-progress")
    grouped = {}
    for row in rounds:
        order = evidence_order(row["history"])
        members = {p["assignment"]: p for p in row["seats"]}
        reviews = {a["assignment"]: a["subject"] for a in row["actions"] if a["reason"] == "review"}
        for a in row["actions"]:
            why = a["reason"]
            if why in ("observe", "check-return"):
                continue  # Passive work and the separate Needs you section.
            member = members[a["assignment"]]
            reported = (member["progress"] or {}).get("state")
            # Initial sync reports working too. Only a later update can move a
            # review behind new checks, and it still says nothing about liveness.
            later = (why == "review" and member["current"] and reported in ("working", "testing", "waiting")
                     and member["progress"]["seq"] > order[a["evidence"][0]] and not member["watch"])
            if why == "verify" and wait:
                why = wait
            shared = why in ("cleanup", "move", "writer-paused", "landing-hold") or (
                why == "check-writer" and writer.problem)
            # An incomplete review and its uncovered handoff share a single
            # short check. Keep both evidence subjects in the full observation.
            if why == "incomplete" and a["assignment"] in reviews:
                group, why = reviews[a["assignment"]], "review"
            else:
                group = why if shared else a["subject"]
            priority = ("unassigned" if not a["owner"] else "in-progress" if why == "decide" else
                        "waiting" if later or why in ("writer-paused", "landing-hold") else "check")
            # A missing intent is itself a reason to check, with no sequence
            # from which to infer freshness.
            seq = max((order.get(ref, 0) for ref in a["evidence"]), default=0)
            item = grouped.setdefault(group, dict(reason=why, priority=priority, since=seq, members=[]))
            item["priority"] = min(item["priority"], priority, key=priorities.index)
            item["since"] = max(item["since"], seq)
            item["members"].append(dict(team=row["team"], round=row["round"], owner=a["owner"],
                                        subject=a["subject"], revision=row["integration"]["incoming"], since=seq))
    for item in grouped.values():
        item["members"].sort(key=lambda m: (-m["since"], m["subject"]))
    # A new landing or line replacement can act on a much older handoff.
    # Its journal sequence cannot date the writer change. At most two
    # shared rows precede ordinary checks within the same priority.
    rows = sorted(grouped.values(), key=lambda g: (priorities.index(g["priority"]),
                                                  g["reason"] not in ("cleanup", "move"),
                                                  -g["since"], g["members"][0]["subject"]))
    return dict(rows=rows, hidden=max(0, len(rows) - SHORT_CHECKS), landingWait=wait)


def evaluate(journal: Journal, writer: Writer, now_ms: int, *, landing_hold=False):
    """Return one reproducible observation. Only the adapter selects evidence."""
    groups, members = defaultdict(list), {}
    for event in journal.events:
        if event.kind == "PairAssigned":
            members[event.id] = event.team, event.round
        groups[members[event.member]].append(event)
    bindings = {b.member: b for b in journal.bindings}
    results = {r.incoming: r for r in writer.results}
    rounds = [describe(journal, writer, events, bindings, results, now_ms) for events in groups.values()]
    gaps = {r for r in (journal.problem, writer.problem) if r}
    if journal.paused:
        gaps.add("journal-paused")
    for row in rounds:
        gaps.update(row["problems"])
    rounds.sort(key=lambda r: (r["closed"], list(CHECKS).index(r["actions"][0]["reason"])
                               if r["actions"] else len(CHECKS), r["team"], r["round"]))
    roster = ("unknown" if journal.problem or "binding" in gaps else
              "active" if any(not r["closed"] for r in rounds) else "empty")
    return dict(schema="factory.pairs.desk/v1", policy=POLICY, observedAt=now_ms,
                cut=dict(repository=journal.repository or None, head=journal.head or None,
                         seq=journal.seq if journal.head else None, line=writer.line or None,
                         writerJournal=writer.journal or None, writerControl=writer.control),
                coverage=dict(roster=roster, gaps=sorted(gaps), watcher="unknown", clients="unknown"),
                rounds=rounds, comingUp=coming_up(rounds, writer, landing_hold))
