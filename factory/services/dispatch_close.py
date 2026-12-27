"""One close per original pair. The signature covers both seats even as the audience shrinks."""
from dataclasses import dataclass

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import require
from . import dispatch_line as line, dispatch_list as lists
from .pair_dispatch import guards, roster, slot, still_current

OBSOLETE = "already closed"
COMPLETE = "both seats already closed"
CHANGED = "close evidence changed"


class Finished(Problem):
    """No member still needs this close."""


@dataclass(frozen=True)
class State:
    team: str
    number: str
    revision: str
    review: str
    members: dict
    closed: frozenset
    checks: tuple

    @property
    def reservation(self):
        return lists.GRANT + "/close/" + key(self.members)

    @property
    def remaining(self):
        return sorted(self.members.keys() - self.closed)

    def describe(self):
        if not self.remaining:
            return f"{self.team}/{self.number} · {COMPLETE}"
        return f"{self.team}/{self.number} · still open " + ", ".join(self.remaining)


def reports(d, member, active, expected, before):
    """Allow exactly the canonical closure after a final report, never skip a later status."""
    origin = member["event"]
    identity = origin["id"]
    name = origin["data"]["seat"]
    rows = d.work.events(kind="PairHandoff", member=identity, newest=True, limit=2)
    last = next(rows, None)
    require(last, f"{name} · no {expected} report")
    row = last
    if not active:
        finish = last["event"]
        require(finish["id"] == key(["closed", identity]) and finish["inputs"] == [identity]
                and finish["actor"] == origin["actor"] and finish["data"]["member"] == identity
                and finish["data"]["state"] == "closed", f"{name} · no verified close")
        row = next(rows, None)
    require(row and row["seq"] > member["seq"], f"{name} · missing {expected} before close")
    event = row["event"]
    require(event["actor"] == origin["actor"] and event["inputs"] == [identity]
            and event["data"]["member"] == identity, f"{name} · report from another assignment")
    state = event["data"]["state"]
    require(state == expected, f"{name} · latest status is {state}, need {expected} as final report before close")
    require(before is None or row["seq"] < before, f"{name} · report changed after signing")
    return event, itl.check(keys=dict(kind="PairHandoff", member=identity), after=last["seq"])


def check_hold(d, team, number):
    from . import dispatch_blanket_limits as limits, dispatch_blanket_audit as audit
    from .dispatch_delivery import Deliveries
    marker = limits.lock("round", [team, number])
    batch, generation = d.work.value(marker)
    if batch:
        event = pairing.event(d.work, batch, "DispatchBlanketApproval")
        require(not any(r["team"] == team and r["round"] == number
                        for r in audit.hold_entries(Deliveries(d), event)), "landing still held by the user")
    return itl.check(name=marker, generation=generation)


def inspect(d, seats, *, batch=None, revision=None, review=None, landed=True):
    """Pin both owners, assignments and last reports through the atomic issue or first receipt."""
    from .dispatch_sources import assignment
    require(len(seats) == 2 and {s["role"] for s in seats} == set(pairing.EDITORS),
            "name both original seats for a close")
    team, number = seats[0]["team"], seats[0]["round"]
    require(all((s["team"], s["round"]) == (team, number) for s in seats), "pair is between rounds")
    entries, snapshot = roster(d.work, [s["name"] for s in seats])
    active = {r["name"]: r["value"] for r in snapshot["answers"][1:]}
    members = assignment(d, team, number)
    before = d.work.show(batch)["seq"] if batch else None
    checks, closed, final = guards(snapshot), set(), {}
    for seat, (current, _, who) in zip(seats, entries, strict=True):
        still_current(current, seat)
        role, name = seat["role"], seat["name"]
        row = members[role]
        require(row["event"]["id"] == seat["assignment"] and row["event"]["actor"] == who
                and row["event"]["data"]["seat"] == name, "different close assignments")
        opened = active[pairing.active(name)]
        if not opened:
            closed.add(name)
        expected = "handoff" if role == "worker" else "reviewed"
        final[role], guard = reports(d, row, opened, expected, before)
        checks.append(guard)
    worker, reviewer = (final[role]["data"] for role in pairing.EDITORS)
    rev, base = worker.get("revision"), worker.get("base")
    require(rev and base and base != rev and worker.get("phase") and
            all(worker[k] == reviewer.get(k) for k in ("phase", "base", "revision")),
            "need a matching review of the same phase, base and revision")
    require(not revision or revision == rev, "the handed-over revision changed")
    review_id = final["reviewer"]["id"]
    require(not review or review == review_id, "the recorded review changed")
    checks.append(check_hold(d, team, number))
    if landed:
        line.check(d, [rev])
    bound = {s["name"]: s["assignment"] for s in seats}
    return State(team, number, rev, review_id, bound, frozenset(closed), tuple(checks))


def sections(m):
    """Only explicit closes participate. Never turn free text into a close or an approval."""
    if "standing" in m:
        info = m["standing"]
        if info.get("request", {}).get("kind") == "close":
            yield m["recipients"], info["revision"], None
        return
    group = m.get("group", {})
    for i, (part, request) in enumerate(zip(m.get("sections", []), group.get("requests", []))):
        if request.get("category") != "close":
            continue
        seats = [s for s in m["recipients"] if s["name"] in part["members"]]
        require(seats and request.get("reference") == dict(team=seats[0]["team"], round=seats[0]["round"]),
                "name the original team and round for a close")
        source = group["checked"]["sections"][i] if "blanket" in m else {}
        yield seats, source.get("revision"), source.get("review")


def current(d, m, batch=None, *, landed=True):
    for seats, revision, review in sections(m):
        yield inspect(d, seats, batch=batch, revision=revision, review=review, landed=landed)


def retired(work, m, seat):
    """A canonical close completes an unread request to close that same assignment."""
    if not any(seat in people for people, _, _ in sections(m)):
        return False
    member = seat["assignment"]
    row = work.show(key(["closed", member]))
    if not row:
        return False
    event = row["event"]
    return (event["kind"] == "PairHandoff" and event["inputs"] == [member]
            and event["data"]["member"] == member and event["data"]["state"] == "closed"
            and pairing.session(event["actor"]) == "pairs/session/" + seat["owner"])


def claim(d, state, batch):
    """Share the existing standing reservation with blanket and personal group approvals."""
    name = state.reservation
    prior, generation = d.work.value(name)
    if prior:
        from factory.rules.pair_dispatch import decode
        event = d.work.show(prior)["event"]
        old = decode(d.vault.read(event["data"]["manifest"]))
        commands = d.work.ask(*({"show": s["delivery"]} for s in old["recipients"]
                                if s["name"] in state.members))["answers"]
        states = [row["command"]["state"] for row in commands]
        require(states and all(s in ("pending", "withdrawn") for s in states),
                "a close was already offered or its outcome is uncertain · check receipts")
        ended = old["expires"] <= d.clock() or d.work.value(slot(old["draft"]))[0] != prior
        if "standing" in old:
            ended |= d.work.value(lists.GRANT)[0] != old["standing"]["grant"] or old["standing"]["until"] <= d.clock()
        if "blanket" in old:
            from .dispatch_blanket import GRANT
            ended |= d.work.value(GRANT)[0] != old["blanket"]["grant"] or old["blanket"]["until"] <= d.clock()
        require(ended or all(s == "withdrawn" for s in states), "a close is pending · check dispatch overview")
    return itl.put(name, batch, generation)


def reserve(d, m, batch):
    changes = []
    for state in current(d, m, landed="standing" not in m):
        if not state.remaining:
            raise Finished(state.describe())
        changes.extend([*state.checks, claim(d, state, batch)])
    return changes


def gate(d, m, batch, name):
    checks = []
    for state in current(d, m, batch):
        if name in state.closed:
            raise Finished(f"{name} · {OBSOLETE} · {state.describe()}. Nothing to do.")
        value, generation = d.work.value(state.reservation)
        # Existing numbered approvals predate the shared reservation.
        require(value in (None, batch), "close replaced")
        checks.extend([*state.checks, itl.check(name=state.reservation, generation=generation)])
    return checks


def availability(d, m, batch):
    result = {}
    try:
        for state in current(d, m, batch, landed="standing" not in m):
            result.update({n: OBSOLETE for n in state.closed})
    except Problem as exc:
        return {s["name"]: CHANGED + " · " + str(exc) for s in m["recipients"]}
    return result
