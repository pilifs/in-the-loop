"""One close per original pair. The signature covers both seats even as the audience shrinks."""
from dataclasses import dataclass

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import decode, require
from factory.services import dispatch_line as line, dispatch_list as lists
from factory.services.pair_dispatch import guards, roster, slot, still_current

OBSOLETE = "already closed"
COMPLETE = "both seats already closed"
CHANGED = "close evidence changed"
GRACE = 120


class Finished(Problem):
    """No member still needs this close."""


class Occupied(Problem):
    """An earlier close prevents a fresh decision for this assignment."""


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
    from factory.services import dispatch_blanket_limits as limits, dispatch_blanket_audit as audit
    from factory.services.dispatch_delivery import Deliveries
    marker = limits.lock("round", [team, number])
    batch, generation = d.work.value(marker)
    if batch:
        event = pairing.event(d.work, batch, "DispatchBlanketApproval")
        require(not any(r["team"] == team and r["round"] == number
                        for r in audit.hold_entries(Deliveries(d), event)), "landing still held by the user")
    return itl.check(name=marker, generation=generation)


def inspect(d, seats, *, batch=None, revision=None, review=None, landed=True):
    """Pin both owners, assignments and last reports through the atomic issue or first receipt."""
    from factory.services.dispatch_sources import assignment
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


def sections(m, *, member=None):
    """Only explicit closes participate. Never turn free text into a close or an approval."""
    if "standing" in m:
        info = m["standing"]
        if info.get("request", {}).get("kind") == "close":
            yield m["recipients"], info["revision"], None
        return
    group = m.get("group", {})
    for i, (part, request) in enumerate(zip(m.get("sections", []), group.get("requests", []))):
        if request.get("category") != "close" or member is not None and member not in part["members"]:
            continue
        seats = [s for s in m["recipients"] if s["name"] in part["members"]]
        if "blanket" in m:
            require(seats and request.get("reference") == dict(team=seats[0]["team"], round=seats[0]["round"]),
                    "name the original team and round for a close")
        source = group["checked"]["sections"][i] if "blanket" in m else {}
        yield seats, source.get("revision"), source.get("review")


def current(d, m, batch=None, *, landed=True, member=None):
    for seats, revision, review in sections(m, member=member):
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
    if not any(seat in people for people, _, _ in sections(m, member=seat["name"])):
        return False
    member = seat["assignment"]
    row = work.show(key(["closed", member]))
    if not row:
        return False
    event = row["event"]
    return (event["kind"] == "PairHandoff" and event["inputs"] == [member]
            and event["data"]["member"] == member and event["data"]["state"] == "closed"
            and pairing.session(event["actor"]) == "pairs/session/" + seat["owner"])


def reusable(d, state, prior, *, personal=False, standing=None):
    event = d.work.show(prior)["event"]
    old = decode(d.vault.read(event["data"]["manifest"]))
    recipients = old["recipients"]
    commands = d.work.ask(*({"show": s["delivery"]} for s in recipients))["answers"]
    observed = [(s, row["command"]["state"]) for s, row in zip(recipients, commands, strict=True)]
    relevant = [(s, status) for s, status in observed if state.members.get(s["name"]) == s["assignment"]]
    require(relevant, "earlier close has different recipients")
    allowed = {"pending", "withdrawn"}
    # A known unread offer dies at the message deadline. A grant's
    # earlier cutoff can still leave an offered message readable.
    expired = old["expires"] <= d.clock()
    blanket_ended = False
    unattended_ended = False
    if "blanket" in old:
        from factory.services.dispatch_blanket import GRANT
        blanket_ended = d.work.value(GRANT)[0] != old["blanket"]["grant"] or old["blanket"]["until"] <= d.clock()
        unattended_ended = bool(old.get("group", {}).get("unattended")) and blanket_ended
    if expired or unattended_ended:
        allowed.update(("accepted", "offered"))
    # Replacing a list ends unread notices from it. Only a separately
    # signed standing grant can reuse this existing list rule.
    if (standing and "standing" in old and old["standing"]["grant"] != standing
            and d.work.value(lists.GRANT)[0] == standing):
        allowed.update(("accepted", "offered"))
    if any(status not in allowed for _, status in relevant):
        raise Occupied("a close was already offered or its outcome is uncertain · check receipts")
    ended = expired or d.work.value(slot(old["draft"]))[0] != prior
    if "standing" in old:
        ended |= d.work.value(lists.GRANT)[0] != old["standing"]["grant"] or old["standing"]["until"] <= d.clock()
    if "blanket" in old:
        ended |= blanket_ended
    if "chat" in old:
        from factory.services.dispatch_permission import PERMISSION
        ended |= d.work.value(PERMISSION)[0] != old["chat"]["permission"] or old["chat"]["until"] <= d.clock()
    if not ended and any(status == "pending" for _, status in relevant):
        if not personal or "standing" not in old and "blanket" not in old:
            raise Occupied("a close is pending · check dispatch overview")
        # A takeover displaces the whole original pair, including a partner
        # omitted by a personal selection. It cannot displace other sections.
        pair = {s["assignment"] for people, _, _ in sections(old)
                if any(state.members.get(x["name"]) == x["assignment"] for x in people)
                for s in people}
        relevant = [(s, status) for s, status in observed if not pair or s["assignment"] in pair]
        if any(status not in ("pending", "withdrawn") for _, status in relevant):
            raise Occupied("the earlier close was partly offered · check receipts")
    # Even after cancellation, an earlier offer may have raced the snapshot.
    return [itl.check(command=s["delivery"], state=[status]) for s, status in relevant]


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


def claim(d, state, batch, *, personal=False, standing=None, seats=()):
    """A personal close may supersede an untouched automatic one, never an attempt."""
    slots = {name: d.work.value(name) for name in state.reservations}
    earlier = {prior for prior, _ in slots.values() if prior}
    if not slots[state.reservation][0]:
        earlier.update(earlier_closes(d, state, seats))
    changes = []
    for prior in sorted(earlier):
        changes.extend(reusable(d, state, prior, personal=personal, standing=standing))
    changes.extend(itl.put(name, batch, gen) for name, (_, gen) in slots.items())
    return changes


def reserve(d, m, batch):
    """Build checks and writes. A preview discards them. Issuance rebuilds them atomically."""
    personal = "blanket" not in m and "standing" not in m
    changes, finished = [], set()
    for state in current(d, m, landed="standing" not in m):
        if not state.remaining:
            if not personal:
                raise Finished(state.describe())
            finished.update(state.members)
            continue
        people = [s for s in m["recipients"] if s["name"] in state.members]
        changes.extend(state.checks)
        changes.extend(claim(d, state, batch, personal=personal, standing=m.get("standing", {}).get("grant"), seats=people))
    if finished and finished == {s["name"] for s in m["recipients"]}:
        raise Finished(COMPLETE)
    return changes


def replaced(work, m, batch):
    """A replacement covers only the original section whose reservation moved."""
    names = set()
    if "standing" in m or "blanket" in m:
        for seats, _, _ in sections(m):
            if any(work.value("dispatch/close/seat/" + s["assignment"])[0] not in (None, batch)
                   for s in seats):
                names.update(s["name"] for s in seats)
    return names


def gate(d, m, batch, name):
    checks = []
    for state in current(d, m, batch, member=name):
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
    result = {name: "close replaced" for name in replaced(d.work, m, batch)}
    for seats, _, _ in sections(m):
        member = seats[0]["name"]
        if member in result:
            continue
        try:
            state = next(current(d, m, batch, member=member, landed="standing" not in m))
            result.update({n: OBSOLETE for n in state.closed})
        except Problem as exc:
            reason = "moving" if str(exc).startswith("workspace moving") else CHANGED + " · " + str(exc)
            result.update({s["name"]: reason for s in seats})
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
    from factory.services.dispatch_blanket_limits import snapshot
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
            if str(exc).startswith("workspace moving"):
                continue
            reason = "close unavailable · " + str(exc)
        yield active[name], label + " · " + reason, recorded


def notices(d, pairs):
    """The same transition may belong to two grants or two concurrent waits."""
    lines, changes = [], []
    for member, text, recorded in half_closed(d, pairs, delayed=True):
        marker = "dispatch/close/notice/" + key([d.scope, member, text])
        seen = "dispatch/close/notice/" + key([d.scope, member])
        known, generation = d.work.value(seen)
        if recorded and known or d.work.value(marker)[0]:
            continue
        lines.append(text)
        changes.append(itl.put(marker, True, 0))
        if not known:
            changes.append(itl.put(seen, True, generation))
    return lines, changes


def stalled(d, m, batch, rows):
    """A scheduled close can lose its review without a change of writer line."""
    if not any(r["state"] == "waiting" and r["availability"].startswith(CHANGED) for r in rows):
        return None
    notes, changes = [], []
    for index, part in enumerate(m["sections"], 1):
        members = [r for r in rows if r["name"] in part["members"]]
        issues = [r for r in members if r["state"] == "waiting" and r["availability"].startswith(CHANGED)]
        if not issues:
            continue
        marker = "dispatch/close/stalled/" + key([batch, index])
        if d.work.value(marker)[0]:
            continue
        note = issues[0]["availability"] + f" · dispatch status {batch} · section {index}"
        if len(issues) == len(part["members"]):
            note += (f"\nIf still untouched, dispatch withdraw {batch} --section {index}"
                     "\nCheck the latest handoff, review and landing before a fresh close.")
        else:
            note += " · check individual receipts, never repeat an uncertain notice"
        changes.extend(itl.check(command=row["delivery"], state=["pending"]) for row in issues)
        changes.append(itl.put(marker, True, 0))
        notes.append(note)
    return ("\n".join(notes), changes) if notes else None
