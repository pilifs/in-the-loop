"""Reconstruct the standing send limits from durable offers and Pairs activity."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.base.problem import Problem
from factory.rules.pair_dispatch import canonical, decode, require
from factory.rules.standing import LIMITS, idle_seconds, stop_reason
from factory.services.dispatch_list import GRANT
from factory.services.pair_dispatch import slot

APPROVAL = "DispatchStandingApproval"
SERIAL = GRANT + "/sequence"
DAY = LIMITS["hours"] * 3600


def taken(queue):
    return GRANT + "/entry/" + queue


def assignment(d, batch):
    """Describe a prior claim without exposing its contents or fabricating a confirmation."""
    from factory.services.dispatch_permission import utc
    row = d.work.show(batch)
    require(row, "missing assignment record")
    message = decode(d.vault.read(row["event"]["data"]["manifest"]))
    seats = message["recipients"]
    commands = d.work.ask(*({"show": s["delivery"]} for s in seats))["answers"]
    confirmed = sum(r["command"]["state"] == "completed" for r in commands)
    return (f"{seats[0]['team']} at {utc(row['recorded']['at']//1000)} · "
            f"{confirmed}/{len(seats)} acknowledged")


def halted(ref):
    return GRANT + "/halt/" + ref


def offered(delivery):
    return GRANT + "/offer/" + delivery


def stamps(work, member):
    """A worker waiting for a review can still be in a single busy turn."""
    rows = []
    for kind in ("PairBoundary", "PairHandoff"):
        for row in work.events(kind=kind, member=member):
            data = row["event"]["data"]
            point = data.get("point", data.get("state"))
            if point in ("start", "working", "testing", "stop", "closed"):
                rows.append((row["seq"], row["recorded"]["at"]/1000, point in ("stop", "closed")))
    return [(at, idle) for _, at, idle in sorted(rows)]


def observations(d, current, *, today=False):
    """Read one view of the command states. Never interpret an ordinary approval as standing."""
    from factory.services.dispatch_close import replaced, retired
    if not d.work.value(SERIAL)[1]:
        return []
    now = d.clock()
    requests, messages = [], []
    for row in d.work.events(kind=APPROVAL, newest=True):
        event = row["event"]
        m = decode(d.vault.read(event["data"]["manifest"]))
        info = m["standing"]
        if info["at"] <= now - 4*DAY:
            break
        if info["at"] <= now - 2*DAY and info["grant"] != current:
            continue
        messages.append((event["id"], m))
        requests.append({"value": slot(m["draft"])})
        for seat in m["recipients"]:
            name, delivery = seat["name"], seat["delivery"]
            requests.extend([{"show": delivery}, {"value": offered(delivery)},
                             {"value": "pairs/owner/" + name}, {"value": pairing.active(name)}])
    result, answers, last = [], [], {}
    for offset in range(0, len(requests), 128):
        answers.extend(d.work.ask(*requests[offset:offset+128])["answers"])
    replies = iter(answers)
    for batch, m in messages:
        info = m["standing"]
        req = info["request"]
        live = current == info["grant"]
        superseded = replaced(d.work, m, batch)
        selected = next(replies)["value"] == batch
        msg = dict(batch=batch, at=info["at"], request=req, members=[], live=live, selected=selected,
                   problem="", lapsed=False, late=False, offered=False, confirmed=True, sent=None, expires=m["expires"])
        for seat in m["recipients"]:
            row, stamp, owner, active = [next(replies) for _ in range(4)]
            name = seat["name"]
            state = row["command"]["state"]
            when = stamp["value"]
            if when is not None:
                msg["sent"] = min(when, msg["sent"] if msg["sent"] is not None else when)
            pending = state == "pending"
            changed = owner["value"] != "pairs/session/" + seat["owner"]
            valid = selected and m["expires"] > now and (live or not pending)
            waiting = valid and state not in ("completed", "withdrawn")
            assignment = active["value"]
            if live and waiting and not changed and not assignment and state != "read":
                # A closed seat can also have joined and closed a later round.
                if name not in last:
                    newest = next(d.work.events(kind="PairAssigned", seat=name, newest=True, limit=1), None)
                    require(newest, "missing recipient assignment")
                    last[name] = newest["event"]["id"]
                assignment = last[name]
            detail = {"completed": "acknowledged", "offered": "needs paste", "pending": "not sent yet"}.get(state, state)
            obsolete = False
            if state in ("withdrawn", "completed"):
                pass
            elif not selected:
                detail = "cancelled"
            elif name in superseded and pending:
                detail = "close replaced"
                waiting = False
            elif live and (state == "unknown" or
                           state == "attempting" and when is not None and now - when >= 600):
                detail = "unknown"
                msg["problem"] = f"{name} · unknown delivery"
            elif live and waiting and changed:
                detail = "recipient changed"
                msg["problem"] = f"{name} · recipient changed"
            elif req["kind"] == "close" and state not in ("read", "unknown") and retired(d.work, m, seat):
                detail = "already closed"
                obsolete = True
                waiting = False
            elif live and waiting and state != "read" and assignment != seat["assignment"]:
                detail = "pair has other work"
                msg["lapsed"] = True
            elif not live and state not in ("read", "unknown"):
                detail = "permission ended · " + detail
            elif now >= m["expires"]:
                detail = "expired · " + detail
            if live and selected and not obsolete and state in ("accepted", "read", "completed") and when is not None:
                msg["offered"] = True
                msg["confirmed"] &= state == "completed"
                if state != "completed" and now - when >= LIMITS["idle"]:
                    elapsed = idle_seconds(when, now, stamps(d.work, seat["assignment"]))
                    if elapsed >= LIMITS["idle"]:
                        msg["late"] = True
                        detail += " · overdue"
                    elif now - when >= 7200:
                        detail += " · check activity"
            msg["members"].append(dict(name=name, delivery=seat["delivery"], route=seat.get("route"),
                                       state=state, detail=detail,
                                       at=when, outstanding=waiting and not pending and (live or state == "read")))
        if msg["lapsed"]:
            msg["offered"] = msg["late"] = False
            for member in msg["members"]:
                if member["state"] not in ("read", "completed", "withdrawn"):
                    member["outstanding"] = False
                    if member["detail"] not in ("unknown", "recipient changed", "already closed"):
                        member["detail"] = "pair has other work"
        if not today or max(msg["at"], msg["sent"] or 0) > now - DAY:
            result.append(msg)
    return sorted(result, key=lambda row: row["sent"] if row["sent"] is not None else row["at"])


def problem(d, ref, rows):
    flag = d.work.value(halted(ref))[0]
    return decode(d.vault.read(flag)) if flag else stop_reason([m for m in rows if m["live"]])


def pause(d, ref, why):
    flag = halted(ref)
    if not d.work.value(flag)[0]:
        try:
            d.work.apply(itl.put(flag, d.vault.save(canonical(why)), 0))
        except itl.Refused:
            require(d.work.value(flag)[0], "check standing permission again")
    raise Problem("standing sends stopped · " + why + " · review dispatch show today before signing again")


def admission(d, ref, names=(), *, batch=None, schedule=False):
    """Serialize new schedules and first offers. The delivery transition also guards the work head."""
    _, generation = d.work.value(SERIAL)
    rows = observations(d, ref)
    if why := problem(d, ref, rows):
        pause(d, ref, why)
    since = d.clock() - DAY
    recent = [m for m in rows if m["at"] > since or (m["sent"] or 0) > since]
    if schedule:
        require(len(recent) < LIMITS["messages"], "40 standing messages in 24 hours")
        return [itl.check(name=halted(ref), generation=0), itl.put(SERIAL, generation+1, generation)]
    for m in rows:
        if m["batch"] == batch:
            require(not m.get("lapsed"), "pair has other work")
        else:
            for member in m["members"]:
                require(not (member["outstanding"] and member["name"] in names),
                        f"{member['name']} has an unconfirmed message")
    return [itl.check(name=halted(ref), generation=0), itl.check(name=SERIAL, generation=generation)]


def mark(d, ticket, result):
    """A first attempt starts the clock. A reported unknown latches even if a later read succeeds."""
    if "standing" not in ticket.document:
        return []
    changes = []
    if ticket.state == "pending" and result in ("read", "attempting"):
        name = offered(ticket.delivery)
        changes.append(itl.put(name, int(d.clock()), d.work.value(name)[1]))
    if result == "unknown":
        flag = halted(ticket.document["standing"]["grant"])
        if not d.work.value(flag)[0]:
            reason = ticket.seat["name"] + " · unknown delivery"
            changes.append(itl.put(flag, d.vault.save(canonical(reason)), 0))
    return changes


def today(d, actor):
    from factory.services import dispatch_list as lists, dispatch_permission as permission
    from factory.services.dispatch_close import half_closed
    if actor.get("kind") != "person":
        name = permission.advisor(d)
        seat = pairing.member(d.work, name)
        require(seat.role == "actions" and actor["client"] == "claude" and
                d.work.value("pairs/owner/" + name)[0] == pairing.session(actor), "only the actions window or the user")
    ref = d.work.value(GRANT)[0]
    rows = observations(d, ref)
    lines = ["Standing messages · last 24 hours · UTC"]
    if ref:
        try:
            grant, book = lists.verify(d, ref)
            lists.active(d, ref, grant)
            lines.append(f"{book['number']} · until {permission.utc(grant['until'])}")
            lines.extend(text for _, text, _ in half_closed(d, book["teams"].values()))
        except Problem as exc:
            lines.append("Inactive · " + str(exc))
        if why := problem(d, ref, rows):
            lines.append(f"Stopped · {why} · check receipts before signing a new permission")
    else:
        lines.append("No open standing permission.")
    items = []
    for m in rows:
        req = m["request"]
        for member in m["members"]:
            when = member["at"] if member["at"] is not None else m["at"]
            if when <= d.clock() - DAY:
                continue
            state = member["detail"]
            action = bool(m["problem"]) or state not in ("acknowledged", "accepted", "read", "not sent yet")
            row = " | ".join([permission.utc(when), member["name"], req["kind"],
                              req["list"] + " " + req.get("queue", req.get("round", "")), state])
            items.append((not action, -when, row))
    if items:
        lines.append("Offer or schedule | Seat | Kind | List and entry or round | State")
        lines.extend(row for _, _, row in sorted(items))
    else:
        lines.append("No standing messages in the last 24 hours.")
    return lines


def relay_reminders(d, rows):
    """Claim each reminder like a cursor update. Never change the delivery itself."""
    from factory.services.dispatch_approval import executable
    now = d.clock()
    lines, changes = [], []
    for row in rows:
        if not row["live"] or not row["selected"] or row["lapsed"] or row["expires"] <= now:
            continue
        for seat in row["members"]:
            if seat["route"] != "relay" or seat["state"] != "attempting" or seat["at"] is None:
                continue
            if not 120 <= now - seat["at"] < 600:
                continue
            delivery = seat["delivery"]
            marker = GRANT + "/reminded/" + delivery
            if d.work.value(marker)[0]:
                continue
            changes.extend([itl.check(command=delivery, state=["attempting"]), itl.put(marker, True, 0)])
            command = f"{executable(d)} relayed {delivery}"
            lines.extend([f"{seat['name']} · missing relay outcome. Do not resend.",
                          "Only if the client confirmed acceptance, record it with", command + " accepted",
                          "If the outcome is uncertain, record it with", command + " unknown"])
    return lines, changes


def updates(d, actor, *, pairs=None):
    """Read first. A wait advances its cursor after preparing the offers, immediately before returning."""
    from factory.services import dispatch_list as lists
    ref, _ = d.work.value(GRANT)
    if not ref:
        return [], False, []
    try:
        grant, book = lists.verify(d, ref)
    except Problem:
        # A retired activation has no standing work for this reader. Never
        # reinterpret an invalid current signature as an idle permission.
        from factory.services.dispatch_blanket import read_signed
        old = read_signed(d, ref)
        if old.get("format") == lists.FORMAT and old["scope"] != d.scope:
            return [], False, []
        raise
    try:
        who, checks = lists.active(d, ref, grant)
    except Problem:
        return [], False, []
    if who != actor:
        return [], False, []
    rows = observations(d, ref)
    if why := problem(d, ref, rows):
        if not d.work.value(halted(ref))[0]:
            try:
                pause(d, ref, why)
            except Problem:
                pass
        notice = halted(ref) + "/shown"
        if d.work.value(notice)[0]:
            return [], False, []
        return [f"Standing sends stopped · {why} · check dispatch show today"], False, [
            *checks, itl.put(notice, True, 0)]
    cursor, gen = d.work.value(lists.CURSOR)
    if pairs is not None:
        pairs.extend(book["teams"].values())
    allowed = {s["name"]: s["owner"] for team in book["teams"].values() for s in team.values()}
    lines, changes = relay_reminders(d, rows)
    last = cursor
    # Read both kinds through the same upper bound, so the faster query cannot skip a concurrent event.
    horizon = d.work.ask({"status": {}})["seq"]
    for row in d.work.events(kind="PairHandoff", after=cursor):
        if row["seq"] > horizon:
            break
        last = max(last, row["seq"])
        data = row["event"]["data"]
        if data["state"] not in ("handoff", "reviewed", "closed"):
            continue
        member = pairing.event(d.work, data["member"], "PairAssigned")
        name = member["data"]["seat"]
        if (row["event"]["actor"] == member["actor"] and name in allowed
                and pairing.session(member["actor"]) == "pairs/session/" + allowed[name]):
            if data["state"] == "closed" and pairs is not None:
                # A single close gets a grace period from the common wait.
                # Report completion only on the second original member's close.
                team, number = member["data"]["team"], member["data"]["round"]
                pair = book["teams"].get(team, {})
                other = next((s for s in pair.values() if s["name"] != name), None)
                if other:
                    partner_id = key(["assignment", other["name"], team, number])
                    partner = d.work.show(key(["closed", partner_id]))
                    if (partner and partner["seq"] < row["seq"] and partner["event"]["inputs"] == [partner_id]
                            and pairing.session(partner["event"]["actor"]) == "pairs/session/" + other["owner"]):
                        lines.append(f"{team}/{number} · both closed · check availability for the next start")
                    continue
            lines.append(f"{name} · {member['data']['round']} · {data['state']} " + data.get("revision", "")[:12])
    for row in d.work.events(kind="PairAdvice", recipient=grant["origin"]["assignment"], after=cursor):
        if row["seq"] > horizon:
            break
        last = max(last, row["seq"])
        if row["event"]["data"]["topic"].startswith("answer-"):
            lines.append("A reply is held for the actions advisor. Collect it at the next Pairs stop.")
    if last != cursor:
        changes.append(itl.put(lists.CURSOR, last, gen))
    return lines, True, [*checks, *changes] if changes else []
