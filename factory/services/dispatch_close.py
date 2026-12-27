"""One close per original pair. The signature covers both seats even as the audience shrinks."""
from dataclasses import dataclass

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import decode, require
from . import dispatch_line as line, dispatch_list as lists
from .pair_dispatch import guards, roster, slot, still_current

OBSOLETE = "already closed"
COMPLETE = "both seats already closed"
CHANGED = "close evidence changed"
GRACE = 120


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
    def reservations(self):
        # The old list key covers the pair. Seat keys also serialize an
        # explicit personal close for just one member of that same pair.
        return [self.reservation, *("dispatch/close/seat/" + ref for ref in self.members.values())]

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
        if "blanket" in m:
            require(seats and request.get("reference") == dict(team=seats[0]["team"], round=seats[0]["round"]),
                    "name the original team and round for a close")
        source = group["checked"]["sections"][i] if "blanket" in m else {}
        yield seats, source.get("revision"), source.get("review")


def current(d, m, batch=None, *, landed=True):
    for seats, revision, review in sections(m):
        if "blanket" in m or "standing" in m:
            yield inspect(d, seats, batch=batch, revision=revision, review=review, landed=landed)
        else:
            # The person can settle a stopped or superseded round directly.
            # The ordinary recipient and landing conditions still apply.
            members = {s["name"]: s["assignment"] for s in seats}
            closed = frozenset(s["name"] for s in seats if retired(d.work, m, s))
            yield State(seats[0]["team"], seats[0]["round"], "", "", members, closed, ())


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


def reusable(d, state, prior):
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
    if "chat" in old:
        from .dispatch_permission import PERMISSION
        ended |= d.work.value(PERMISSION)[0] != old["chat"]["permission"] or old["chat"]["until"] <= d.clock()
    require(ended or all(s == "withdrawn" for s in states), "a close is pending · check dispatch overview")


def earlier_closes(d, state, seats):
    """Before shared reservations, a numbered close left only its delivery commands."""
    seen = set()
    for seat in seats:
        member = seat["assignment"]
        since = d.work.show(member)["seq"]
        for row in d.work.events(kind="DispatchDelivery", owner=seat["owner"], after=since):
            data = row["event"]["data"]
            if data["batch"] in seen:
                continue
            seen.add(data["batch"])
            old = decode(d.vault.read(data["manifest"]))
            if old["scope"] != d.scope:
                continue
            if any(state.members.get(s["name"]) == s["assignment"]
                   for people, _, _ in sections(old) for s in people):
                yield data["batch"]


def claim(d, state, batch, name=None):
    """Share the existing standing reservation with blanket and personal group approvals."""
    name = name or state.reservation
    prior, generation = d.work.value(name)
    if prior:
        reusable(d, state, prior)
    return itl.put(name, batch, generation)


def reserve(d, m, batch):
    changes = []
    for state in current(d, m, landed="standing" not in m):
        if not state.remaining:
            raise Finished(state.describe())
        if not d.work.value(state.reservation)[0]:
            people = [s for s in m["recipients"] if s["name"] in state.members]
            for prior in earlier_closes(d, state, people):
                reusable(d, state, prior)
        changes.extend(state.checks)
        changes.extend(claim(d, state, batch, k) for k in state.reservations)
    return changes


def gate(d, m, batch, name):
    checks = []
    for state in current(d, m, batch):
        if name in state.closed:
            raise Finished(f"{name} · {OBSOLETE} · {state.describe()}. Nothing to do.")
        checks.extend(state.checks)
        for marker in state.reservations:
            value, generation = d.work.value(marker)
            # Existing numbered approvals predate the shared reservation.
            require(value in (None, batch), "close replaced")
            checks.append(itl.check(name=marker, generation=generation))
    return checks


def availability(d, m, batch):
    result = {}
    try:
        for state in current(d, m, batch, landed="standing" not in m):
            result.update({n: OBSOLETE for n in state.closed})
    except Problem as exc:
        reason = "moving" if str(exc).startswith("workspace moving") else CHANGED + " · " + str(exc)
        return {s["name"]: reason for s in m["recipients"]}
    return result


def window_pairs(grant):
    """Never combine complementary partial grants to make a pair."""
    teams = {}
    for name, seat in grant["seats"].items():
        teams.setdefault(seat["team"], []).append(dict(seat, name=name))
    return [{s["role"]: s for s in team} for team in teams.values()
            if len(team) == 2 and {s["role"] for s in team} == set(pairing.EDITORS)]


def half_closed(d, pairs, *, delayed=False):
    """Read-only facts for the wait and both reports, including rounds begun before opening."""
    from .dispatch_blanket_limits import snapshot
    by_pair = {tuple((s["name"], s["owner"]) for s in (pair[k] for k in pairing.EDITORS)): pair
               for pair in pairs if set(pair) == set(pairing.EDITORS)}
    names = sorted({name for pair in by_pair for name, _ in pair})
    rows = snapshot(d.work, [{"value": pairing.active(n)} for n in names])
    active = {name: row["value"] for name, row in zip(names, rows, strict=True)}
    for identity, pair in by_pair.items():
        names = [n for n, _ in identity]
        opened = [name for name in names if active[name]]
        if len(opened) != 1:
            continue
        name = opened[0]
        member = pairing.event(d.work, active[name], "PairAssigned")
        team, number = member["data"]["team"], member["data"]["round"]
        other = next(n for n in names if n != name)
        partner = key(["assignment", other, team, number])
        closed = d.work.show(key(["closed", partner]))
        if not closed or (delayed and d.clock() < closed["recorded"]["at"] / 1000 + GRACE):
            continue  # The partner may still be joining, or both are finishing together.
        label = f"{team}/{number} · still open {name}"
        recorded = False
        try:
            entries, _ = roster(d.work, names)
            seats = [s for s, _, _ in entries]
            if any(s["team"] != team or s["round"] != number for s in seats):
                continue
            require(all(s["role"] == role and s["round"] == number and s["team"] == team
                        and all(s[k] == pair[role][k] for k in ("name", "team", "client", "owner"))
                        for s, role in zip(seats, pairing.EDITORS)), "different assignment or owner")
            state = inspect(d, seats, landed=False)
            if state.remaining != opened:
                continue
            prior = d.work.value(state.reservation)[0]
            if prior:
                recorded = True
                reason = "close recorded · check dispatch overview"
            elif line.missing(d, [state.revision]):
                reason = "awaiting landing " + state.revision
            else:
                reason = "reviewed and landed " + state.revision + " · check review, then send close"
        except Problem as exc:
            reason = "close unavailable · " + str(exc)
        yield active[name], label + " · " + reason, recorded


def notices(d, pairs):
    """The same transition may belong to two grants or two concurrent waits."""
    lines, changes = [], []
    for member, text, recorded in half_closed(d, pairs, delayed=True):
        marker = "dispatch/close/notice/" + key([d.scope, member])
        old, generation = d.work.value(marker)
        if old == key(text) or old and recorded:
            continue
        lines.append(text)
        changes.append(itl.put(marker, key(text), generation))
    return lines, changes


def stalled(d, m, batch, rows):
    """A scheduled close can lose its review without a change of writer line."""
    issues = [r for r in rows if r["state"] == "waiting" and r["availability"].startswith(CHANGED)]
    if not issues:
        return None
    marker = "dispatch/close/stalled/" + batch
    if d.work.value(marker)[0]:
        return None
    line = issues[0]["availability"] + f" · dispatch status {batch}"
    if len(m["sections"]) == 1 and len(issues) == len(rows):
        line += (f"\nIf still untouched, dispatch withdraw {batch} --section 1"
                 "\nCheck the latest handoff, review and landing before a fresh close.")
    else:
        line += " · check individual receipts, never repeat an uncertain notice"
    checks = [itl.check(command=row["delivery"], state=["pending"]) for row in issues]
    return line, [*checks, itl.put(marker, True, 0)]
