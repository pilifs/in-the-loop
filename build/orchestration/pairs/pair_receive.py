"""Ordinary Pairs peer reception. No dispatcher, transport, activation or background work."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import os
from pathlib import Path
import re
import signal
import tempfile
import threading
import time

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import pair_mailbox as contract, pair_receive
from factory.services import pair_evidence as evidence, pair_review
from factory.services.pairs import address

PAGE = 16
HISTORY = 250
SCHEMA = "factory.pairs.receive/v1"
FAILED = evidence.UNREADABLE + (OverflowError,)


@dataclass(frozen=True)
class Owner:
    person: contract.Recipient
    seat: str
    workspace: str
    generations: tuple


def binding(room, *, support=False):
    """Validate both directions, not just a session name or an old PairAssigned."""
    me, guards = room.current()
    work, session = room.work, pairing.session(room.actor)
    data, name = me.data, me.name
    repository = (room.common / "itl/repository").read_text().strip()
    evidence.require(re.fullmatch("[0-9a-f]{32}", repository))
    evidence.require(me.role in (pairing.ROLES if support else pairing.EDITORS))
    evidence.require(me.id == key(["assignment", name, data["team"], data["round"]]))
    wanted = {session: name, pairing.active(name): me.id, address("owner", name): session}
    if me.role in pairing.EDITORS:
        wanted.update({address("workspace", data["workspace"]): name, address("home", name): data["folder"]})
    else:
        evidence.require("workspace" not in data and "folder" not in data)
    wanted[address("moving", name)] = None
    _, _, (status, *rows) = evidence.ask(work, [{"status": {}}, *({"value": k} for k in wanted)])
    evidence.require(not status["paused"] and all(v["name"] == k and v["value"] == wanted[k]
                                                 for k, v in zip(wanted, rows, strict=True)))
    generations = tuple((v["name"], v["generation"]) for v in rows)
    evidence.require(all(type(n) is int and n >= 0 for _, n in generations))
    current = dict(generations)
    evidence.require(all(current[g["check"]["name"]] == g["check"]["generation"] for g in guards))
    person = contract.Recipient(repository, me.id, session, current[address("owner", name)])
    return Owner(person, name, data.get("workspace", ""), generations), me


def guards(owner):
    return [itl.check(name=k, generation=n) for k, n in owner.generations]


def token(owner, seq):
    # A continuation is a position, never authority. Recheck all sources on use.
    return str(seq) + "." + key([asdict(owner), seq])


def observed_round(room, owner):
    who = evidence.select(room.work.show(owner.person.assignment), "PairAssigned")
    cut, line, _, issues = pair_review.scoped(room, who, limit=HISTORY)
    return pair_receive.describe(owner.person, cut, line, issues)


def advice(room, owner, me, after, collect):
    """Observe this assignment's consumers only. Open no note in a watch."""
    def queue(stage, position=0):
        return {"list": dict(consumer=address(stage, me.id), open=True, after=position, limit=HISTORY)}

    head, seq, (held, offered) = evidence.ask(room.work, [queue("held"), queue("inbox", after)])
    waiting, more_held = evidence.page(held, 0, seq)
    rows, more_offers = evidence.page(offered, after, seq)
    eligible = []
    for row in waiting:
        item = evidence.select(row, "PairAdvice")
        evidence.require(item.member == me.id)
        if item.point == "checkpoint":
            eligible.append(item.id)
    offers = []
    for row in rows:
        item = evidence.select(row, "PairOffer")
        evidence.require(item.member == me.id and item.id == "offer-" + item.advice)
        offers.append(item.advice)
    groups, next_page = [], ""
    checks = guards(owner)
    gaps = ["held-overflow"] if more_held else []
    if collect:
        groups = room.offers(me, checks, rows[:PAGE], partial=True)
        if sum(len(g["ids"]) for g in groups) != min(PAGE, len(rows)):
            gaps.append("offers-changed")
        if any(g["text"] is None for g in groups):
            gaps.append("note-unavailable")
        if len(rows) > PAGE or more_offers:
            next_page = token(owner, rows[PAGE-1]["seq"])
    elif more_offers:
        gaps.append("offers-overflow")
    return (dict(checkpoint=len(eligible), offers=len(offers), advice=groups, after=next_page,
                 adviceEvidence=dict(head=head, seq=seq, more=bool(more_offers))),
            key([eligible, offers]), gaps, checks)


def dispatch(availability, person, deadline):
    """D injects C's bounded availability adapter here. Nothing returned here can contain text."""
    if availability is None:
        return dict(status="unavailable", available=None), "", []
    try:
        source = availability(person, deadline)
        evidence.require(isinstance(source, contract.Source) and source.recipient == person)
        contract.page(person, {"dispatch": source})
        markers = [(i.identity, i.version) for i in source.items]
        gaps = [] if source.status == "complete" else ["dispatch-" + source.status]
        return dict(status=source.status, available=len(markers) if source.status != "unavailable" else None), key(markers), gaps
    except FAILED:
        return dict(status="unavailable", available=None), "", ["dispatch-unavailable"]


def unavailable(reason, boundary=None):
    return dict(schema=SCHEMA, result="unavailable", recipient=None, round=None, advice=[], checkpoint=None,
                offers=None, after="", dispatch=dict(status="unavailable", available=None), boundary=boundary,
                gaps=[reason])


def observe(room, owner, me, after, collect, availability, deadline, boundary):
    """No common watermark. A bad round need not hide the recipient's own open offers."""
    gaps = []
    try:
        view, material, problems = observed_round(room, owner) if owner.workspace else (None, "", [])
        gaps.extend(problems)
    except OverflowError:
        view, material = None, ""
        gaps.append("round-overflow")
    except FAILED:
        view, material = None, ""
        gaps.append("round-unavailable")
    signed, deliveries, problems = dispatch(availability, owner.person, deadline)
    gaps.extend(problems)
    extra = {}
    if me.role == "actions" and hasattr(availability, "desk"):
        try:
            desk = availability.desk(deadline)
            if desk is not None:
                extra["queue"] = desk
        except FAILED:
            gaps.append("queue-receipts")
    if availability is not None and me.role == "watcher":
        from factory.services import pair_merges
        try:
            extra["merges"] = pair_merges.requests(room, me)
        except FAILED:
            gaps.append("merge-requests")
    try:
        incoming, notices, problems, checks = advice(room, owner, me, after, collect)
        gaps.extend(problems)
    except FAILED:
        incoming, notices, checks = dict(checkpoint=None, offers=None, advice=[], after=""), "", []
        gaps.append("advice-unavailable")
    # Recheck after private reads and independent probes, immediately before disclosure.
    try:
        current, _ = binding(room, support=not owner.workspace)
    except FAILED:
        return unavailable("assignment-changed", boundary), ""
    if current != owner:
        return unavailable("assignment-changed", boundary), ""
    if checks:
        values = pairing.values(room.work, *(g["check"]["name"] for g in checks))
        if any((v["name"], v["generation"]) != (g["check"]["name"], g["check"]["generation"])
               for v, g in zip(values, checks, strict=True)):
            return unavailable("offers-changed", boundary), ""
    if boundary and not boundary.get("complete"):
        gaps.append("retry-boundary")
    recipient = {k: me.data[k] for k in ("seat", "team", "role", "round")}
    recipient["workspace"] = owner.workspace or None
    recipient.update(repository=owner.person.repository, assignment=me.id, ownerGeneration=owner.person.generation)
    result = dict(incoming, **extra, schema=SCHEMA, result="current", recipient=recipient, round=view,
                  boundary=boundary, dispatch=signed, gaps=sorted(set(gaps)))
    return result, key([material, notices, deliveries, result["gaps"], extra])


def memo_path(owner, integrated):
    home = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return home / "in-the-loop/pair-watch" / key([asdict(owner), integrated])


def remember(path, stamp):
    """Only a change detector for another wait. No event ID, item, body, receipt or obligation."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        stream.write(stamp)
    Path(stream.name).replace(path)


def watch(room, owner, me, deadline, availability, clock, sleep):
    path = memo_path(owner, availability is not None)
    try:
        previous = path.read_text()
    except FileNotFoundError:
        previous = ""
    reserve = 0
    while True:
        started = clock()
        result, stamp = observe(room, owner, me, 0, False, availability, deadline, None)
        finished = clock()
        if finished > deadline:
            return unavailable("watch-deadline")
        if not stamp:
            return result
        ready = (result["checkpoint"] or result["offers"] or result["gaps"] or result["dispatch"]["available"]
                 or result.get("merges", {}).get("requests") or result.get("queue", {}).get("selections")
                 or result["round"] and result["round"]["attention"])
        if (previous and previous != stamp) or (not previous and ready):
            result["result"] = "changed" if previous else "attention"
            remember(path, stamp)
            return result
        # Retain even a quiet baseline for changes between watch calls.
        if not previous:
            remember(path, stamp)
        previous = stamp
        # Leave room for the last observation using measured probe time.
        # An instantaneous probe can inspect the exact deadline.
        reserve = max(reserve, 2 * (finished - started))
        left = deadline - clock()
        if left <= reserve:
            if left > 0:
                try:
                    sleep(left)
                except Deadline:
                    pass  # The deadline interrupted only the final sleep.
            result["result"] = "timeout"
            return result
        sleep(min(1, left - reserve))


class Deadline(Exception):
    """Do not let a slow subprocess or a dispatcher probe extend a CLI watch."""


@contextmanager
def budget(deadline, clock):
    # An injected clock enforces its own budget in deterministic comparisons.
    if clock is not time.monotonic:
        yield
        return
    remaining = deadline - clock()
    if (remaining <= 0 or threading.current_thread() is not threading.main_thread()
            or signal.getitimer(signal.ITIMER_REAL)[0]):
        raise Deadline

    def expired(*_):
        raise Deadline

    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, remaining)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def receive(room, point=None, *, request=None, wait=0, after="", availability=None, clock=time.monotonic, sleep=time.sleep,
            support=False):
    """One participant operation. Observing and declaring a boundary are mutually exclusive."""
    if ((point is not None and point not in contract.POINTS)
            or after and (point or wait or not re.fullmatch(r"[1-9][0-9]{0,18}\.[0-9a-f]{64}", after))):
        raise Problem("Give one break or a wait. Use --after only for the next page of a plain receive.")
    try:
        plan = contract.plan(point or ("wait" if wait else "receive"), seconds=wait, request=request,
                             returning=point == "start")
    except ValueError as exc:
        raise Problem("Choose plain receive, --wait 1 to 300, or a real break with --id NAME.") from exc
    deadline = clock() + (plan.seconds or 5)
    if not plan.collect:
        try:
            with budget(deadline, clock):
                try:
                    owner, me = binding(room, support=support)
                except FAILED:
                    return unavailable("assignment-unavailable")
                return watch(room, owner, me, deadline, availability, clock, sleep)
        except Deadline:
            return unavailable("watch-deadline")
        except FAILED:
            return unavailable("watch-interrupted")
    try:
        owner, me = binding(room, support=support)
    except FAILED:
        return unavailable("assignment-unavailable")
    position = int(after.split(".")[0]) if after else 0
    if after and token(owner, position) != after:
        raise Problem("This continuation is no longer current. Receive again without --after.")
    boundary = None
    if plan.boundary:
        try:
            identity, cutoff = room.boundary(me, guards(owner), *plan.boundary, returning=point == "start")
            boundary = dict(point=point, request=request, id=identity, cutoff=cutoff)
            boundary["complete"] = room.release(me, guards(owner), point, identity, cutoff, limit=HISTORY)
        except Problem:
            raise
        except FAILED:
            return unavailable("retry-boundary", boundary or dict(point=point, request=request))
    try:
        return observe(room, owner, me, position, True, availability, deadline, boundary)[0]
    except FAILED:
        return unavailable("assignment-changed", boundary)
