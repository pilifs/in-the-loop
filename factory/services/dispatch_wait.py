"""One view and one resumable wait over the outstanding signed deliveries."""
from __future__ import annotations

from datetime import datetime, timezone
from time import monotonic, sleep

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.rules.pair_dispatch import require
from factory.services import dispatch_line as line
from factory.services.dispatch_approval import executable
from factory.services.dispatch_delivery import Notice, STATES
from factory.services.dispatch_routes import destination, offer
from factory.services.dispatch_terminal import availability
from factory.services.pair_dispatch import CONTROL, intake, roster

ACTION = ("expired", "recipient changed", "sender changed", "permission closed", "landed, not sent yet",
          "unknown", "stale", "paused", "invalid evidence", "standing stopped", "page changed",
          "handover changed", "round ended", "pair has other work", "source changed", "pair stopped", "blanket stopped")
AGAIN = "Keep waiting with"


def batches(work, *, pending=False, since=None):
    """Commands are durable. A wait has no private cursor that a restart could lose."""
    states = ["pending"] if pending else sorted(STATES - {"completed"})
    seen = set()
    for row in work.events(kind="DispatchDelivery", command_state=states, newest=True):
        # A message lasts at most a day. Keep expired rows for one more day.
        if since is not None and row["recorded"]["at"] < since * 1000:
            break
        batch = row["event"]["data"]["batch"]
        if batch not in seen:
            seen.add(batch)
            yield batch


def pending_chat(d, ref):
    from factory.services.dispatch_delivery import Deliveries
    desk = Deliveries(d)
    count = 0
    for batch in batches(d.work, pending=True, since=d.clock() - 86400):
        try:
            if desk.manifest(batch).get("chat", {}).get("permission") == ref:
                count += sum(bool(r.get("landed")) and r["state"] == "waiting" and
                             r["availability"] in ("open", "awaiting landing", "moving")
                             for r in desk.status(batch))
        except Problem:
            continue
    return count


def state(row):
    if row["availability"] != "open":
        return row["availability"]
    if row.get("inboxWait"):
        return "Antigravity wait running"
    if row.get("collecting") and row["state"] != "read":
        return "Antigravity is collecting messages"
    if row["state"] == "waiting":
        return "landed, not sent yet" if row.get("landed") else "not sent yet"
    return {"accepted": "sent", "offered": "notice offered", "unknown": "unknown"}.get(row["state"], "sent")


def slices(members, status):
    """A failed seat must never make a successful neighbor look eligible for resubmission."""
    by_state = {}
    for name in members:
        row = status[name]
        if row["availability"] not in ("cancelled", "withdrawn"):
            by_state.setdefault(state(row), []).append(row)
    for reason, rows in by_state.items():
        if not all(row["state"] == "acknowledged" for row in rows):
            yield reason, rows


def paste_lines(desk, actor, doc, rows):
    for row in rows:
        if (row["state"] not in ("waiting", "offered", "read") or row["availability"] != "open"
                or row["route"] != "paste" or row.get("inboxWait")):
            continue
        try:
            if row["state"] == "waiting":
                # The overview cannot claim a pending notice or change a standing grant.
                require(actor is not None)
                line.sender(desk.d, doc, actor)
                if intake(desk.d):
                    desk.ticket(row["delivery"])
            else:
                ticket = desk.ticket(row["delivery"])
                if ticket.state == "completed":
                    continue
                desk.check_relay(ticket, actor)
        except Problem:
            continue
        yield (paste_hint(doc, row["name"]) + " if still needed\n" +
               Notice(row["name"], "paste", row["delivery"]).line)


def overview(desk, actor):
    entries = []
    for batch in batches(desk.work, since=desk.d.clock() - 2 * 86400):
        try:
            doc = desk.manifest(batch)
            if doc["expires"] + 86400 <= desk.d.clock():
                continue
            status = {row["name"]: row for row in desk.status(batch)}
        except Problem:
            # Expired activations have a different scope and cannot be resumed.
            continue
        group = doc.get("group")
        number = f"{group['number']}-{group['index']}" if group else batch[:12]
        for i, section in enumerate(doc["sections"], 1):
            for reason, rows in slices(section["members"], status):
                entries.append(dict(number=number, batch=batch, section=i, members=[r["name"] for r in rows],
                                    state=reason, expires=doc["expires"], missing=rows[0].get("missing", []),
                                    requires=rows[0].get("landed", []), paste=list(paste_lines(desk, actor, doc, rows)),
                                    acknowledged=sum(r["state"] == "acknowledged" for r in rows),
                                    pending=[r["name"] for r in rows if r["state"] == "waiting"]))
    return sorted(entries, key=lambda e: (e["state"] not in ACTION, e["expires"], e["number"], e["section"]))


def display(service, entries):
    if not entries:
        return ["No open deliveries."]
    lines = ["Message | For | Waits for | State | Expires (UTC)"]
    notes, can_withdraw = [], False
    for entry in entries:
        missing = ", ".join(r[:12] for r in entry["missing"]) or "—"
        expires = datetime.fromtimestamp(entry["expires"], timezone.utc).strftime("%d %b %H:%M")
        names = ", ".join(entry["members"])
        reason = entry["state"]
        if reason == "expired" and entry["missing"] and entry["pending"]:
            reason = "expired before delivery"
        if entry["requires"] and not entry["missing"] and reason in ("sent", "notice offered"):
            dates = [line.introduction(service, rev) for rev in entry["requires"]]
            if all(dates):
                reason = f"landed via merge {max(dates)} · {reason}"
        count = entry["acknowledged"]
        lines.append(f"{entry['number']} §{entry['section']} | {names} | {missing} | {availability(reason)} · "
                     f"{count}/{len(entry['members'])} acknowledged | {expires}")
        if entry["requires"] and entry["pending"]:
            can_withdraw = True
            if "-" not in entry["number"]:
                notes.append(f"{entry['number']} · batch {entry['batch']}")
        notes.extend(entry["paste"])
    if can_withdraw:
        lines.append(f"Take back untouched seats of one section · {executable(service)} withdraw MESSAGE --section N")
    return lines + notes


def advisor(d, actor):
    seat = d.work.value(pairing.session(actor))[0]
    require(seat and actor["client"] == "claude", "only the active Claude actions advisor can wait for landings")
    entries, _ = roster(d.work, [seat])
    origin, _, who = entries[0]
    require(origin["role"] == "actions" and actor == who, "only the active actions advisor can wait for landings")
    return origin


def watch_line(service):
    return f"{executable(service)} wait --landings --seconds 28800"


def stopped():
    return ["Dispatch stopped · return to interactive review. No landing wait needed."], False


def background(desk, actor, seconds):
    """The advisor lookup and lock acquisition can encounter the same outage as the wait."""
    from factory.services.dispatch_recipient import waiting
    try:
        if desk.work.value(CONTROL)[0]:
            return stopped()
        advisor(desk.d, actor)
        with waiting(desk.d, actor, landings=True):
            return wait(desk, actor, seconds)
    except itl.WorkError:
        return ["Journal temporarily unavailable. Check the overview.", f"{AGAIN} {watch_line(desk.d)}"], True


def needs_watch(rows):
    return any(r["state"] == "waiting" and (r["availability"] in ("awaiting landing", "moving") or
               (r["availability"] == "open" and (r.get("landed") or r.get("route") == "paste")))
               for r in rows)


def reachable(desk, actor, row):
    if not desk.d.programs:
        return True
    try:
        ticket = desk.ticket(row["delivery"])
        return bool(destination(desk, ticket, actor))
    except Problem:
        return False


def undecided(d, origin):
    """Include this session's refresh and any more recent separate submissions."""
    from factory.services.dispatch_groups import COUNTER, latest
    from factory.services.pair_dispatch import slot
    if not d.work.value(COUNTER)[0]:
        return False
    refresh = d.work.value(latest(origin["name"]))[0] or 0
    for row in d.work.events(kind="DispatchGroup", newest=True):
        if row["recorded"]["at"] < 1000 * (d.clock() - 86400):
            break
        data = row["event"]["data"]
        if data["scope"] != d.scope:
            continue
        from factory.rules.pair_dispatch import deadline, decode
        group = decode(d.vault.read(data["document"]))
        if group["number"] < refresh:
            break
        if group["origin"] == origin and group["refs"]:
            slots = d.work.ask(*({"value": slot(ref)} for ref in group["refs"]))["answers"]
            for ref, state in zip(group["refs"], slots, strict=True):
                if state["value"] == "open" and deadline(d.proposal(ref)["packet"]) > d.clock():
                    return True
    return False


def paste_hint(manifest, name):
    window = manifest.get("group", {}).get("windows", {}).get(name)
    return f"Paste once in window {window} for {name}" if window is not None else f"Paste once for {name}"


def drain(desk, actor, pending, *, submit=None, notifications=None):
    """A missing program or window stays pending instead of waking the advisor in a loop."""
    d = desk.d
    by = advisor(d, actor)
    lines, issues, more = [], [], undecided(d, by)
    for batch in pending:
        try:
            doc = desk.manifest(batch)
            if doc["author"] != by["name"] or doc["expires"] + 86400 <= d.clock():
                continue
            rows = desk.status(batch)
            for row in rows:
                if row["state"] == "waiting" and row["availability"] in ACTION:
                    issues.append(f"{row['name']} · {row['availability']} · check dispatch overview")
            if d.proposal(doc["draft"])["origin"] != by:
                continue
            if notifications is not None:
                from factory.services.dispatch_close import stalled
                if change := stalled(d, doc, batch, rows):
                    note, checks = change
                    facts, advance = notifications
                    facts.append(note)
                    advance.extend(checks)
            more |= any(r["state"] == "waiting" and r["availability"] in ("awaiting landing", "moving")
                        for r in rows)
            ready = [r for r in rows if r["state"] == "waiting" and r["availability"] == "open"]
            if any(r["route"] != "relay" for r in ready):
                for text in offer(desk, batch, submit, advisor=actor):
                    if text.startswith("Paste for "):
                        label, _, notice = text.partition(" · ")
                        lines.append(paste_hint(doc, label.removeprefix("Paste for ")) + "\n" + notice)
                    elif "unavailable" in text:
                        issues.append(text)
                    else:
                        lines.append(text)
                for row in desk.status(batch):
                    if row["route"] != "relay" and row["availability"] == "open":
                        if row["state"] == "waiting":
                            more = True
                        elif row["state"] == "unknown":
                            lines.append(f"{row['name']} · client result unknown · check status")
            relay = False
            for row in ready:
                if row["route"] == "relay":
                    if reachable(desk, actor, row):
                        relay = True
                    else:
                        issues.append(f"{row['name']} · no unique open Claude window")
                        more = True
            if relay:
                lines.append(f"{executable(d)} relay {batch}")
        except Problem:
            # A concurrent cancellation, replacement or stop cannot reserve a different seat.
            continue
    return lines, list(dict.fromkeys(issues)), more


def wait(desk, actor, seconds, *, submit=None):
    """Poll the line and open commands, including new approvals, without a daemon."""
    require(type(seconds) is int and 0 <= seconds <= 28800, "wait at most eight hours")
    end = monotonic() + seconds
    previous = None
    revisit = 0
    while True:
        try:
            if desk.work.value(CONTROL)[0]:
                return stopped()
            pending = list(batches(desk.work, pending=True, since=desk.d.clock() - 2 * 86400))
            from factory.services.dispatch_history import updates
            from factory.services.dispatch_blanket_audit import updates as window_updates
            from factory.services.dispatch_close import notices
            pairs = []
            facts, standing, advance = updates(desk.d, actor, pairs=pairs)
            window_facts, window_status, changes = window_updates(desk.d, actor, pairs=pairs)
            closing, reported = notices(desk.d, pairs)
            facts += window_facts + closing
            advance += changes + reported
            standing |= bool(window_status)
            seen = (pending, line.tip(desk.d), standing)
            if advance or seen != previous or monotonic() >= min(revisit, end):
                lines, issues, more = drain(desk, actor, pending, submit=submit, notifications=(facts, advance))
                if advance:
                    try:
                        desk.work.apply(*advance)
                    except itl.Refused:
                        facts = []  # Another wait reported this fact, or the permission ended.
                lines.extend(dict.fromkeys(facts))
                more |= standing
                previous, revisit = seen, monotonic() + 60
                if lines or not more or monotonic() >= end:
                    from factory.services.dispatch_blanket import LAST
                    from factory.services.dispatch_window import brief, summary
                    try:
                        if desk.work.value(LAST)[0]:
                            if not lines:
                                lines.append("Landing wait ended · no fresh events.")
                            lines.extend(summary(desk, actor, returning=True))
                    except (Problem, itl.WorkError, OSError, ValueError, KeyError, TypeError):
                        lines.append("Window evidence unavailable · check dispatch window before acting.")
                    if issues:
                        lines.extend(issues if len(issues) <= 3 else [brief("Delivery issues", issues)])
                    break
        except itl.WorkError:
            previous = None
            if monotonic() >= end:
                lines, more = ["Journal temporarily unavailable. Check the overview."], True
                break
        sleep(max(0, min(5, end - monotonic())))
    if more:
        lines.append(f"{AGAIN} {watch_line(desk.d)}")
    else:
        lines.append("No further landing wait needed for this selection.")
    return lines, more
