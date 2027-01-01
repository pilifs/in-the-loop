"""The signed operator scope for ordinary starts in the enrolled trial."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.rules import queue_scope
from factory.rules.pair_dispatch import canonical, decode, identity
from factory.rules.planning_dispatch import need
from factory.rules.planning_selection import reference
from factory.services import dispatch_blanket as blanket
from factory.services import dispatch_blanket_limits as limits
from factory.services import dispatch_history as history, dispatch_permission as permission
from factory.services.pair_dispatch import CONTROL, guards, intake, roster, still_current

PREFIX = "planning/queue/v1/"


def enrolled(d):
    gate = intake(d)
    need(gate and gate.queue_enabled and d.verifier.rehearsal and gate.d is d,
         "This dispatcher has no enrolled selection reader. No queue action was taken. "
         "Use the existing operator approval procedure until the coordinated switch.")
    return gate


def selection(d, start, hours, seats):
    """Capture one exact window or a limited personal choice. A failed window has no fallback."""
    gate = enrolled(d)
    need(type(hours) is int and 1 <= hours <= 12, "select a deadline of 1 to 12 hours")
    marker, generation = d.work.value(blanket.GRANT)
    stop, control = d.work.value(CONTROL)
    status = d.work.ask({"status": {}})["answers"][0]
    need(not status["paused"] and not stop, "dispatch stopped or journal paused")
    origin = permission.origin(d)[0]
    terms = dict(context=gate.context, scope=d.scope, origin=origin, start=start, control=control,
                 journal=status["generation"], window=marker, generation=generation)
    if marker:
        grant = blanket.verify(d, marker)
        blanket.active(d, marker, grant)
        need(grant.get("additions") == gate.context, "fixed window excludes additions, use intake only")
        need(not seats, "a blanket addition cannot change the signed audience")
        need(start >= grant["start"], "window starts later")
        return dict(terms, route="blanket", number=grant["number"], until=grant["until"],
                    seats=grant["seats"], messages=grant["limits"]["messages"])
    need(generation == 0, "earlier window closed, no personal fallback. Use intake only or open a new window")
    audience, _ = blanket.targets(d, seats)
    return dict(terms, route="once", number="personal", until=start+hours*3600, seats=audience)


def renewal(d, start, old, row):
    """Run before, during and after signing. The journal head fences concurrent acceptance and issue."""
    terms = selection(d, start, 12, None)
    need(terms["context"] == old["context"] and terms["scope"] == old["scope"], "different activation")
    if row:
        need(old["window"] != terms["window"] or start >= old["until"], "the original permission still applies")
        q, = row["queues"]
        for marker in (once(q), history.taken(q)):
            need(d.work.value(marker) == (None, 0), "Q already issued or reserved")
        team = row["assignment"]
        need(seats_for(old, team) == seats_for(terms, team), "renewal cannot transfer an accepted assignment")
    return terms


def live(gate, state, receipt):
    """Never use this for a historical read. Verify again at each new effect."""
    d = gate.d
    need(not state.fixed_only and not state.disabled, "queue additions disabled")
    need(state.history[receipt]["action"] == "queue", "intake only")
    terms = state.receipts[receipt]["authority"]
    need(terms["context"] == gate.context and terms["scope"] == d.scope, "wrong selection context")
    need(d.work.value(CONTROL) == (None, terms["control"]), "dispatch stopped or restarted")
    status = d.work.ask({"status": {}})["answers"][0]
    need(not status["paused"] and status["generation"] == terms["journal"], "journal paused or restarted")
    need(terms["start"] <= d.clock() < terms["until"], "assignment permission expired")
    need(d.work.value(blanket.GRANT) == (terms["window"], terms["generation"]), "window changed")
    still_current(permission.origin(d)[0], terms["origin"])
    if terms["route"] == "blanket":
        grant = blanket.verify(d, terms["window"])
        blanket.active(d, terms["window"], grant)
        need(grant.get("additions") == gate.context and grant["seats"] == terms["seats"]
             and grant["until"] == terms["until"] and grant["number"] == terms["number"],
             "window does not cover this addition")
    else:
        need(terms["route"] == "once" and terms["window"] is None and terms["generation"] == 0
             and 0 < terms["until"] - terms["start"] <= 43200, "not a personal one-time selection")
    return terms


def once(queue):
    return PREFIX + "issued/" + queue


def pause(team):
    return PREFIX + "paused/" + pairing.word(team)


def occupied(team):
    return PREFIX + "team/" + pairing.word(team)


def seats_for(terms, team):
    pair = {name: seat for name, seat in terms["seats"].items() if seat["team"] == team}
    need(len(pair) == 2 and sorted(s["role"] for s in pair.values()) == sorted(pairing.EDITORS),
         "pair outside the signed audience")
    return pair


def available(d, terms, team, *, joining=None):
    """Both current sessions must still own the signed seats. A partner may have joined first."""
    need(not d.work.value(pause(team))[0], f"{team} paused")
    pair = seats_for(terms, team)
    actual, snap = roster(d.work, list(pair))
    for seat, _, actor in actual:
        d.programs.check(d, seat["name"], actor)
        need(all(seat[k] == v for k, v in pair[seat["name"]].items()), f"{team} owner or role changed")
        d.work.ordinary_checks(seat=seat["name"], team=team, owner=seat["owner"])
        active = d.work.value(pairing.active(seat["name"]))[0]
        need(not active or joining and active == key(["assignment", seat["name"], team, joining]),
             f"{team} already at work")
    return snap


def previous(d, team):
    """Reserve a pair through the closure of both members even if they already acknowledged."""
    batch, generation = d.work.value(occupied(team))
    if batch:
        event = d.work.show(batch)["event"]
        manifest = decode(d.vault.read(event["data"]["manifest"]))
        doc = d.proposal(manifest["draft"])
        units = (intake(d).unit(h) for h in doc["intake"]["units"])
        unit, = [u for u in units if u["team"] == team]
        for name in unit["members"]:
            assignment = key(["assignment", name, team, unit["round"]])
            end = d.work.show(key(["closed", assignment]))
            opened = d.work.show(assignment)
            need(end and end["event"]["kind"] == "PairHandoff" and end["event"]["inputs"] == [assignment]
                 and end["event"]["data"]["state"] == "closed" and end["event"]["data"]["member"] == assignment
                 and opened and opened["event"]["kind"] == "PairAssigned"
                 and end["event"]["actor"] == opened["event"]["actor"], f"{team} has an unfinished start")
    return generation


def check(gate, result, receipt, use):
    state, _ = gate.verifier.log.read()
    terms = live(gate, state, receipt)
    member, team = result["member"], result["assignment"]
    need(receipt == result["receipt"] and result["scope"] == "ordinary" and not member["hold"]
         and (not member["teams"] or team in member["teams"]), "assignment outside the selected work")
    queue_scope.check(gate.verifier.log.content(member).decode())
    available(gate.d, terms, team, joining=team + "-" + result["queues"][0].lower() if use == "start" else None)
    return terms


def addition(d, grant, ref, info):
    """Resolve the immutable Q from its own ledger. No list or title supplied by the advisor."""
    gate = enrolled(d)
    receipt, q = identity(info["selection"]), info["source"].split()[1]
    state, _ = gate.verifier.log.read()
    need(not state.fixed_only and not state.disabled and state.history[receipt]["action"] == "queue",
         "operator additions unavailable")
    terms = state.receipts[receipt]["authority"]
    need(grant and grant.get("additions") == gate.context and terms["route"] == "blanket"
         and terms["window"] == ref and q not in grant["excluded"], "outside the signed window")
    if grant["list"]:
        from factory.services.dispatch_list import frozen
        book = frozen(d, grant["list"])
        need(key(book) == grant["book"] and q not in book["entries"], "already in the opening list")
    rows = [r for r in state.results[receipt].values() if r["status"] == "accepted" and r["queues"] == [q]]
    need(len(rows) == 1 and rows[0]["assignment"] == info["team"], "no matching accepted assignment")
    row = state.resolve(reference(rows[0]), "offer")
    member = next(m for m in state.receipts[receipt]["members"] if m["id"] == row["id"])
    raw = gate.verifier.log.content(member)
    need(gate.verifier.log.copies.read(row["sha256"]) == raw, "selected copy changed")
    queue_scope.check(raw.decode())
    return row["id"], raw


def receipt_for(message):
    if "selection" in message:
        return message["selection"]
    parts = message.get("group", {}).get("checked", {}).get("sections", [])
    return parts[0].get("selection") if len(parts) == 1 else None


def envelope(gate, message):
    return dict(format="dispatch-queue-start/1", context=gate.context,
                receipt=identity(message["selection"]), manifest=key(message))


def verify_assignment(d, raw, proof, receipt):
    """Validate the signed historical decision. New uses also pass delivery()."""
    gate = enrolled(d)
    message = decode(raw)
    wanted = envelope(gate, message)
    log = gate.verifier.log
    need(log.pins["desk"].verify(canonical(wanted), proof) == wanted and wanted["receipt"] == receipt,
         "different personal assignment")
    state, _ = log.read()
    selected = state.receipts[receipt]
    need(state.history[receipt]["action"] == "queue" and selected["authority"]["route"] == "once"
         and message["expires"] == selected["authority"]["until"], "wrong personal selection")
    return message


def _bound(gate, unit, message):
    receipt = unit["spec"].get("selection")
    if not receipt:
        need("selection" not in message, "not a selected start")
        return None
    state, _ = gate.verifier.log.read()
    terms = live(gate, state, receipt)
    need(message["expires"] == terms["until"] and len(message["sections"]) == 1,
         "different deadline or scope")
    if terms["route"] == "blanket":
        need(message.get("blanket", {}).get("grant") == terms["window"], "use the selected blanket window")
    else:
        need(message.get("selection") == receipt, "use the attended selection only")
    return terms


def issue(gate, unit, message, batch):
    """One immutable issue per Q across all routes. Every reservation shares the issue transaction."""
    d, q, team = gate.d, unit["queue"], unit["team"]
    terms = _bound(gate, unit, message)
    need(d.work.value(once(q)) == (None, 0), "Q already issued")
    changes = [itl.put(once(q), batch, 0)]
    if terms:
        available_seats = available(d, terms, team)
        changes.extend(guards(available_seats))
        reason, generation = d.work.value(pause(team))
        need(not reason, "pair paused")
        changes.extend([itl.check(name=blanket.GRANT, generation=terms["generation"]),
                        itl.check(name=pause(team), generation=generation),
                        itl.put(occupied(team), batch, previous(d, team))])
        if terms["route"] == "once":
            need(d.work.value(history.taken(q)) == (None, 0), "Q already reserved")
            changes.append(itl.put(history.taken(q), batch, 0))
    return changes


def delivery(gate, unit, message, batch, use):
    d, q, team = gate.d, unit["queue"], unit["team"]
    terms = _bound(gate, unit, message)
    value, check = pairing.selected(d.work, once(q))
    need(value == batch, "Q reservation changed")
    checks = [check]
    if terms:
        need(d.work.value(occupied(team))[0] == batch and d.work.value(history.taken(q))[0] == batch,
             "assignment no longer current")
        reason, generation = d.work.value(pause(team))
        need(not reason, "pair paused")
        checks.extend(guards(available(d, terms, team, joining=unit["round"] if use == "start" else None)))
        if terms["route"] == "blanket":
            ref = terms["window"]
            grant = blanket.verify(d, ref)
            blocked, stopped, _, _ = limits.inspect(d, grant, ref)
            need(not stopped and team not in blocked, "window or pair stopped")
            checks.extend([itl.check(name=limits.lock(ref, "stop-all"), generation=0),
                           itl.check(name=limits.lock(ref, ["pair", team]), generation=0)])
        checks.extend([itl.check(name=blanket.GRANT, generation=terms["generation"]),
                       itl.check(name=pause(team), generation=generation)])
        need(d.clock() < terms["until"], "assignment permission expired")
    return checks
