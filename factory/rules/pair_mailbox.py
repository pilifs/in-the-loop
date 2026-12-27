"""Offline contract for ordinary Pairs. No client, journal, delivery, message text or write."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import zip_longest

from factory.base.refs import key
from factory.rules import pair_updates, pairs

# Separate observations, even where the owners use the same journal.
KINDS = {"round": ("partner", "review"), "checkpoint": ("hint",), "advice": ("offer",), "dispatch": ("delivery",)}
POINTS = ("checkpoint", "handoff", "stop", "start")


@dataclass(frozen=True)
class Plan:
    boundary: tuple[str, str] | None
    collect: bool
    seconds: int


def plan(action="receive", *, seconds=0, request=None, returning=False):
    """The caller describes a break or a wait. Only the owning procedure can establish a return."""
    if type(seconds) is not int or not 0 <= seconds <= 300:
        raise ValueError("wait up to five minutes")
    if action == "wait" and seconds and request is None:
        return Plan(None, False, seconds)
    if action == "receive" and not seconds and request is None:
        return Plan(None, True, 0)
    if action in POINTS and not seconds and isinstance(request, str) and (action != "start" or returning is True):
        from factory.base.pairing import word
        return Plan((action, word(request)), True, 0)
    raise ValueError("give one circumstance and a stable ID only for a real boundary")


@dataclass(frozen=True)
class Recipient:
    """Internal binding from current ownership, never a participant's choice of filters."""
    repository: str
    assignment: str
    owner: str
    generation: int


@dataclass(frozen=True)
class Item:
    """A locator or a status change. Even a delivery locator carries no instruction or authority."""
    kind: str
    identity: str
    version: str
    state: str = ""
    scope: tuple[str, ...] = ()
    watch: str = ""

    @property
    def slot(self):
        return self.kind, self.identity


@dataclass(frozen=True)
class Source:
    """An owner's bounded observation for exactly one binding. Evidence is private to the adapter."""
    recipient: Recipient
    evidence: str
    items: tuple[Item, ...]
    status: str = "complete"


@dataclass(frozen=True)
class Cursor:
    """Local to this active watch or page sequence. Never presented as a read or a decision."""
    recipient: Recipient
    health: tuple[str, ...]
    shown: frozenset[Item]
    pending: tuple[Item, ...]


@dataclass(frozen=True)
class Page:
    items: tuple[Item, ...]
    coverage: str
    evidence: dict
    changed: bool
    cursor: Cursor | None

    @property
    def more(self):
        return bool(self.cursor and self.cursor.pending)

    @property
    def empty(self):
        return self.coverage == "complete" and not self.items and not self.more and not self.cursor.shown


def _watches(prepared):
    """Pairs.stopped covers either editor. The desk's review watch covers only reviewers."""
    owners = {b.member: b.owner for b in prepared.bindings if b.active}
    latest = {}
    for event in prepared.events:
        member = event.member
        if event.kind == "PairBoundary":
            latest.pop(member, None)
            if event.point in ("stop", "start") and owners.get(member) == event.actor:
                latest[member] = event
        elif event.kind == "PairHandoff" and member in latest:
            if event.state in ("working", "testing", "closed") or latest[member].point == "start":
                del latest[member]
    return latest


def round_state(recipient, journal, writer):
    """Project the recipient's one ordinary round using Q157. Never send the desk or another seat's inbox."""
    stamp = key([journal.repository, journal.head, writer.line, writer.journal])
    unavailable = Source(recipient, stamp, (), "unavailable")
    if journal.repository != recipient.repository or journal.problem or journal.paused:
        return unavailable
    binding = next((b for b in journal.bindings if b.member == recipient.assignment), None)
    if not binding or not binding.active or binding.moving or (binding.owner, binding.generation) != (
            recipient.owner, recipient.generation):
        return unavailable
    # The adapter supplies an already scoped journal. Never ask for the whole roster.
    try:
        prepared = pair_updates.prepare(journal)
    except ValueError:
        return unavailable
    rows = pairs.evaluate(prepared, writer, 0)["rounds"]
    if len(rows) != 1:
        return unavailable
    row, = rows
    people = [p for p in row["seats"] if p["role"] in ("worker", "reviewer")]
    me = next((p for p in people if p["assignment"] == recipient.assignment), None)
    # The binding above identifies the caller. "current" says whose
    # progress was reported. A verified successor may have no report yet.
    if not me or not me["active"]:
        return unavailable
    watches = _watches(prepared)
    items = []
    for peer in people:
        if peer["role"] == me["role"]:
            continue
        # A report ID, watch declaration or replacement can change independently
        # of the state word. Neither time passing nor a private note is a change.
        progress = peer["progress"] if peer["current"] else None
        watch = watches.get(peer["assignment"]) if peer["current"] else None
        version = key([peer["active"], peer["generation"], peer["activeGeneration"], peer["current"],
                       peer["moving"], progress, watch.id if watch else None])
        state = "closed" if peer["active"] is False else "unknown" if not peer["current"] else (
            progress["state"] if progress else "assigned")
        items.append(Item("partner", peer["assignment"], version, state, watch=watch.point if watch else ""))
    workers = [p for p in people if p["active"] and p["role"] == "worker"]
    target = pairs.scope(workers[0], "handoff") if len(workers) == 1 else None
    if target:
        review = row["review"]
        latest = workers[0]["progress"]["id"]
        version = key([target, review["state"], sorted(review["matches"]), row["baseReplaced"], row["integration"]])
        state = review["state"]
        if state == "partial" and me["role"] == "reviewer":
            state = "observed-match" if me["assignment"] in review["matches"] else "unmatched"
        items.append(Item("review", latest, version, state, target))
    # Q157 always leaves verdict, authorization and the required reviewers
    # to their owners. Only its observation problems are mailbox gaps.
    partial = (row["problems"] or writer.problem or len(workers) > 1
               or target and row["review"]["state"] == "unknown")
    return Source(recipient, stamp, tuple(items), "partial" if partial else "complete")


def page(recipient, sources, *, previous=None, limit=16):
    """Compare fresh native observations, without consuming them or treating one stamp as another."""
    if type(limit) is not int or not 1 <= limit <= 64:
        raise ValueError("page size must be 1 to 64")
    if (not recipient or not recipient.repository or not recipient.assignment or not recipient.owner
            or type(recipient.generation) is not int or recipient.generation < 1 or
            (previous and previous.recipient != recipient)):
        return Page((), "ownership-changed", {}, True, None)
    lanes, evidence = [], {}
    for name, allowed in KINDS.items():
        source = sources.get(name)
        if source is None:
            source = Source(recipient, "", (), "unavailable")
        if source.recipient != recipient:
            return Page((), "ownership-changed", {}, True, None)
        if (source.status not in ("complete", "partial", "unavailable")
                or (source.status != "unavailable" and not source.evidence)
                or (source.status == "unavailable" and source.items)
                or any(item.kind not in allowed or not item.identity or not item.version for item in source.items)
                or len({item.slot for item in source.items}) != len(source.items)):
            raise ValueError("invalid source observation")
        evidence[name] = (source.status, source.evidence)
        lanes.append(source.items)

    health = tuple(state for state, _ in evidence.values())
    coverage = ("complete" if all(s == "complete" for s in health) else
                "unavailable" if all(s == "unavailable" for s in health) else "partial")
    # Interleave sources. Carry waiting positions ahead of arrivals, but only
    # with the freshly checked version. A superseded or expired ID disappears.
    ordered = [item for row in zip_longest(*lanes) for item in row if item is not None]
    current = {item.slot: item for item in ordered}
    before = previous.shown if previous else frozenset()
    shown = before.intersection(ordered)
    pending = {item.slot: current[item.slot] for item in previous.pending if item.slot in current} if previous else {}
    pending.update((item.slot, item) for item in ordered if item not in shown)
    fresh = tuple(pending.values())
    batch = fresh[:limit]
    changed = bool(batch or before - shown or (previous.health != health if previous else coverage != "complete"))
    cursor = Cursor(recipient, health, shown.union(batch), fresh[limit:])
    return Page(batch, coverage, evidence, changed, cursor)


def watch(seconds, observe, *, previous=None, limit=16, clock, sleep):
    """Reference watch over read-only probes. Owners must honor the same monotonic deadline."""
    deadline = clock() + plan("wait", seconds=seconds).seconds
    while True:
        recipient, sources = observe(deadline)
        result = page(recipient, sources, previous=previous, limit=limit)
        left = deadline - clock()
        if result.changed or left <= 0:
            return result
        previous = result.cursor
        sleep(min(1, left))
