"""Body-free disposition of one signed blanket window. No offer, read, latch or client call."""
from collections import Counter
from dataclasses import dataclass, field
from math import ceil

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import identity, label, landed, require
from factory.services import dispatch_blanket as window, dispatch_blanket_audit as audit, dispatch_blanket_limits as limits
from factory.services import dispatch_close as closing, dispatch_groups as groups, dispatch_line as line, dispatch_permission
from factory.services.dispatch_delivery import Deliveries
from factory.services.pair_dispatch import CONTROL, intake, last_closed, slot

PAGE = 12
ERRORS = (Problem, itl.WorkError, OSError, LookupError, ValueError, TypeError)
STATES = {
    "pending": "unoffered",
    "attempting": "attempt in progress · outcome uncertain",
    "unknown": "outcome unknown",
    "accepted": "client accepted · unread",
    "offered": "paste offered · unread",
    "read": "read · awaiting acknowledgment",
    "completed": "acknowledged",
    "withdrawn": "withdrawn",
}


@dataclass(frozen=True)
class Delivery:
    identity: str
    label: str
    state: str
    pending: bool
    effect: str
    condition: str
    recipient: str
    hold: str

    def display(self):
        return " · ".join(filter(None, (self.label, STATES[self.state], self.effect, self.condition,
                                         self.recipient, self.hold, self.identity)))


@dataclass
class Impact:
    number: str
    status: str
    until: int
    deliveries: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    head: str = field(default="", compare=False)
    deadline: int | None = field(default=None, compare=False)

    def lines(self, page=1, *, opening=False):
        counts = Counter(row.state for row in self.deliveries)
        effects = Counter(row.effect for row in self.deliveries)
        pages = max(1, ceil(len(self.deliveries) / PAGE))
        if self.gaps and page > pages:
            raise Problem("Incomplete evidence for this page. Check the first page again.")
        require(type(page) is int and 1 <= page <= pages, f"use an impact page from 1 to {pages}")
        stamp = key([self.number, self.status, self.until, [r.display() for r in self.deliveries], self.gaps])
        result = [f"{'Replacing' if opening else 'Replacement impact for'} {self.number} · {self.status}"
                  f" · signed deadline {dispatch_permission.utc(self.until)}",
                  f"{sum(r.pending for r in self.deliveries)} pending deliveries, including landing waits "
                  f"· {len(self.deliveries)} verified delivery IDs"]
        if self.gaps:
            result.insert(1, "INCOMPLETE · counts are partial · " + ", ".join(dict.fromkeys(self.gaps)))
        result.extend(f"  {count} · {effect}" for effect, count in sorted(effects.items()))
        if counts:
            result.append("  " + " · ".join(f"{counts[s]} {s}" for s in STATES if counts[s]))
        if any(row.recipient for row in self.deliveries):
            result.append("Check changed or moving recipients in the details. No approval transfers to a new owner.")
        result += ["Current evidence only. Other approvals and standing lists keep their own terms.",
                   "An offer is not a read. Never repeat an uncertain send. Check dispatch holds before landing."]
        start = PAGE * (page - 1)
        if pages > 1:
            result.append(f"View {stamp[:16]} · start again from page 1 if this changes.")
        result.append(f"Page {page}/{pages} · group-message / section · original recipient · delivery ID")
        result.extend(row.display() for row in self.deliveries[start:start+PAGE])
        if opening or pages > 1:
            next_page = page + 1 if page < pages else 1
            result.append(f"Inspect privately with dispatch show {self.number} --impact --page {next_page}")
        return result


def _state(work, batch, message, seat, row):
    """Accept a state only for its exact selected command and recorded outcome."""
    ref = identity(seat["delivery"])
    event, command = row["event"], row["command"]
    require(event["kind"] == "DispatchDelivery" and event["id"] == ref and event["inputs"] == [batch]
            and event["item"] == "dispatch/" + ref and command["selected"] and command["generation"] == 1
            and event["data"] == dict(batch=batch, owner=seat["owner"], manifest=key(message), route=seat["route"]))
    state = command["state"]
    require(state in STATES)
    if state not in ("pending", "withdrawn"):
        result = "acknowledged" if state == "completed" else state
        note = pairing.event(work, identity(command["answer"]), "DispatchReceipt")
        require(note["inputs"] == [ref] and note["data"] == dict(delivery=ref, result=result))
        if state != "attempting":  # A new reservation after a refused launch has its own generation.
            require(command["answer"] == key(["receipt", ref, result]))
        if state in ("read", "completed"):
            require(pairing.session(note["actor"]) == "pairs/session/" + seat["owner"])
    return state


def _assignment(work, name):
    """Observe the signed binding even when a stop prevents a delivery roster."""
    active, moving = pairing.values(work, pairing.active(name), "pairs/moving/" + name)
    require(active["generation"])
    ref = active["value"]
    if not ref:
        ref = last_closed(work, {name})[name]
        # As in pair_dispatch._bindings, only a confirmed close consumes this generation.
        active = dict(active, value=ref, generation=active["generation"] - 1)
    record = pairing.event(work, ref, "PairAssigned")
    data = record["data"]
    require(data["seat"] == name)
    workspace = []
    if data.get("workspace"):
        workspace = pairing.values(work, "pairs/workspace/" + data["workspace"], "pairs/home/" + name)
        require(all(row["generation"] for row in workspace))
    return active, moving["value"], record, workspace


def _recipient(d, seat, state, owners, generation):
    name = seat["name"]
    # An earlier reader can keep the ID across a close or a later round.
    session = "pairs/session/" + seat["owner"]
    pair = name, session
    if pair not in owners:
        owners[pair] = pairing.values(d.work, "pairs/owner/" + name, session)
    forward, reverse = owners[pair]
    require(forward["generation"] and reverse["generation"])
    if forward["value"] != session or reverse["value"] != name:
        return "recipient changed · no transfer"
    if state in ("read", "completed"):
        return ""
    if name not in owners:
        owners[name] = _assignment(d.work, name)
    active, moving, record, workspace = owners[name]
    if moving is not None:
        return "workspace moving · recheck"
    data = record["data"]
    if (active["value"] != seat["assignment"] or pairing.session(record["actor"]) != session
            or any(data[k] != seat[k] for k in ("role", "team", "round"))
            or workspace and [row["value"] for row in workspace] != [name, data["folder"]]
            or key([generation, [active, forward, reverse, *workspace]]) != seat["binding"]):
        return "assignment changed · no transfer"
    return ""


def _effect(state, selected, expired, status, gated, retired):
    if state == "completed":
        return "acknowledgment retained"
    if not selected or state == "withdrawn":
        return "already cancelled or withdrawn"
    if expired:
        return "delivery expired · fresh request needed"
    if status == "previous activation":
        return "previous activation · fresh request needed"
    if state == "read":
        return "read retained · original ID subject to checks"
    if retired:
        return "close already settled or superseded"
    # Intake and unattended windows also gate the first read after an offer.
    if state == "pending" or gated:
        return ("ends on replacement" if status == "current" else "window ended") + " · fresh request needed"
    return "prior attempt survives · original ID subject to checks"


def _condition(d, section, part, cache):
    revisions = tuple(landed(section))
    if part["category"] == "close" and part["revision"] not in revisions:
        revisions += tuple(landed(dict(after=dict(landed=[part["revision"]]))))
    if not revisions:
        return ""
    if revisions not in cache:
        absent = line.missing(d, revisions, strict=True)
        cache[revisions] = "waiting for landing " + ", ".join(absent) if absent else "landing confirmed"
    return cache[revisions]


def _message(d, reader, result, ref, grant, batch, now, owners, conditions, generation):
    message = reader.manifest(batch)
    require(message["blanket"]["grant"] == ref)
    group = message["group"]
    require(type(group["number"]) is int and type(group["index"]) is int)
    seats = message["recipients"]
    chosen, *rows = d.work.ask({"value": slot(message["draft"])},
                              *({"show": seat["delivery"]} for seat in seats))["answers"]
    selected = (chosen["value"], chosen["generation"]) == (batch, 2)
    expired = now >= message["expires"]
    if not expired:
        result.deadline = min(result.deadline or message["expires"], message["expires"])
    states = {}
    for seat, row in zip(seats, rows, strict=True):
        try:
            states[seat["name"]] = _state(d.work, batch, message, seat, row)
        except ERRORS:
            result.gaps.append("delivery evidence unavailable")
    entries = []
    displaced = closing.replaced(d.work, message, batch)
    holds = {}
    for seat in seats:
        if seat["name"] not in states:
            continue
        name = label(seat["name"])
        state = states[name]
        index, section = line.section_for(message, name)
        part = group["checked"]["sections"][index-1]
        try:
            condition = _condition(d, section, part, conditions)
        except ERRORS:
            condition = "landing evidence unavailable"
            result.gaps.append(condition)
        try:
            owner = _recipient(d, seat, state, owners, generation)
        except ERRORS:
            owner = "recipient evidence unavailable"
            result.gaps.append(owner)
        if index not in holds and grant["hold"] and part["category"] in policy.WORK:
            hold = ""
            try:
                if audit.held(reader.d, batch, ref, part["team"], part["round"]):
                    unattended = policy.unattended(grant)
                    harmless = ("pending", "withdrawn", "accepted", "offered") if unattended else ("pending", "withdrawn")
                    if any(states[n] not in harmless for n in section["members"]):
                        hold = "landing hold survives"
                    elif unattended and any(states[n] in ("accepted", "offered") for n in section["members"]):
                        hold = "no verified read · no continuing hold after replacement"
                    else:
                        hold = "no prior offer · no continuing hold after replacement"
            except ERRORS:
                hold = "hold evidence unavailable"
                result.gaps.append(hold)
            holds[index] = hold
        retired = name in displaced or closing.retired(d.work, message, seat)
        effect = _effect(state, selected, expired, result.status,
                         intake(d) is not None or policy.unattended(grant), retired)
        entries.append(Delivery(seat["delivery"], f"{groups.label(message)} / {index} · {name} ({label(seat['role'])})",
                                state, state == "pending" and selected and not expired, effect, condition, owner,
                                holds.get(index, "")))
    return entries


def observe(d, ref):
    """Read current facts without a ticket's first-offer effects or any transport."""
    start = d.work.ask({"status": {}}, {"value": window.GRANT}, {"value": CONTROL})
    status, active, control = start["answers"]
    grant = window.verify(d, ref, historical=True)
    now = d.clock()
    if d.scope != grant["scope"]:
        state = "previous activation"
    elif (active["value"], active["generation"]) != (ref, grant["generation"]):
        state = "closed or replaced"
    elif now >= grant["until"]:
        state = "expired"
    elif control["generation"] != grant["control"] or control["value"] is not None:
        state = "stopped"
    else:
        state = "current"
    result = Impact(grant["number"], state, grant["until"], head=start["head"])
    if state == "current":
        result.deadline = grant["until"]
    reader = audit.archive(Deliveries(d), grant)
    owners, conditions, seen = {}, {}, set()
    batches = list(d.work.events(kind=policy.APPROVAL, grant=ref, data=False))
    if d.work.value(limits.lock(ref, "serial")) != (len(batches) or None, len(batches)):
        result.gaps.append("approval count unavailable")
    for row in batches:
        try:
            batch = identity(row["event"]["id"])
            deliveries = _message(d, reader, result, ref, grant, batch, now, owners, conditions, status["generation"])
            for item in deliveries:
                if item.identity in seen:
                    result.gaps.append("duplicate delivery")
                    continue
                seen.add(item.identity)
                result.deliveries.append(item)
        except ERRORS:
            result.gaps.append("approval evidence unavailable")
    if status["paused"] or d.work.ask({"status": {}})["head"] != result.head:
        result.gaps.append("journal paused or changed · retry")
    if result.deadline is not None and d.clock() >= result.deadline:
        result.gaps.append("deadline crossed · retry")
    return result


def inspect(d, ref):
    try:
        return observe(d, ref)
    except ERRORS:
        raise Problem("Replacement evidence unavailable. Check the window before continuing.") from None


def report(desk, actor, name, page):
    audit.access(desk.d, actor)
    lookup = window.LAST if name == "blanket" else window.window(name)
    ref, _ = desk.work.value(lookup)
    require(ref, "no blanket window recorded")
    result = inspect(desk.d, ref)
    require(name in ("blanket", result.number), "window evidence changed")
    return result.lines(page), bool(result.gaps)
