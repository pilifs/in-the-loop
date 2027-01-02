"""Three notice routes. Client programs require a separate, checked connection."""
from __future__ import annotations

import uuid

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import decode, prose, require
from factory.services.dispatch_clients import NotStarted
from factory.services.dispatch_files import read_file


def queue_argv(actor, notice):
    require(actor["client"] == "codex" and notice.route == "queue", "expected a Codex conversation")
    try:
        thread = str(uuid.UUID(actor["id"]))
    except ValueError:
        raise Problem("expected a registered thread UUID") from None
    require(thread == actor["id"], "expected a registered thread UUID")
    return ["codex", "queue", "--thread", thread, "--message", notice.line]


def check(desk, ticket):
    if desk.d.programs is None:
        require(desk.d.verifier.rehearsal, "live transport is disabled")
    else:
        desk.d.programs.check(desk.d, ticket.seat["name"], ticket.caller)


def offer(desk, batch, submit=None, *, advisor=None):
    """Submit Codex notices and expose each paste line once. The Claude relay pulls separately."""
    require((submit is None and desk.d.programs is not None) or
            (submit is not None and desk.d.verifier.rehearsal and desk.d.programs is None),
            "missing or conflicting transport")
    if desk.d.programs:
        desk.d.programs.available(desk.d)
    lines = []
    for row in desk.status(batch):
        if row["route"] == "relay" or row["availability"] != "open" or row["state"] != "waiting":
            continue
        if row.get("inboxWait") or row.get("collecting"):
            continue  # Leave the notice pending for a read or a later manual fallback.
        delivery = row["delivery"]
        try:
            ticket = desk.ticket(delivery)
            check(desk, ticket)
            if advisor is not None:
                desk.check_relay(ticket, advisor)
            if row["route"] == "queue":
                if desk.d.programs and not desk.d.programs.ready():
                    lines.append(f"{row['name']} · Codex unavailable, still waiting")
                    continue
                def send(notice):
                    try:
                        ticket = desk.ticket(notice.delivery)
                        require(ticket.state == "attempting", "notice is no longer pending")
                        argv = queue_argv(ticket.caller, notice) if submit is not None else None
                    except (Problem, itl.WorkError, OSError) as exc:
                        # Nothing below this point has run. Never classify a
                        # client error or a lost reply as a local refusal.
                        raise NotStarted() from exc
                    if submit is None:
                        return desk.d.programs.queue(desk.d, ticket.caller, notice)
                    return submit(argv)
                desk.queue(delivery, send)
            elif row["route"] == "paste":
                if (ticket.revisions or "standing" in ticket.document) and advisor is None:
                    continue  # Only the author's background wait displays a delayed paste.
                notice = desk.begin(delivery, "paste")
                if notice:
                    try:
                        check(desk, desk.ticket(delivery))
                    except (Problem, itl.WorkError, OSError):
                        desk.not_started(delivery)
                        raise
                    desk.finish(delivery, "offered")
                    lines.append(f"Paste for {notice.name} · {notice.line}")
        except Problem as exc:
            if str(exc) == "session outside the throwaway list":
                lines.append(f"{row['name']} · {exc}")
                continue
            lines.append(f"{row['name']} · check status before continuing")
        except itl.WorkError:
            lines.append(f"{row['name']} · check status before continuing")
    return lines


def claude_name(directory, recipient):
    """Resolve by session ID, never by guessing the name from a logical seat."""
    require(isinstance(directory, list), "invalid client directory")
    listing = [row for row in directory if isinstance(row, dict)]
    matches = [row for row in listing if row.get("sessionId") == recipient["id"]]
    if len(matches) != 1:
        return None
    try:
        name = prose(matches[0].get("name"), 256)
    except Problem:
        return None
    if ("\n" in name or name != name.strip() or name.casefold() in ("all", "main", "broadcast", "*")
            or sum(str(row.get("name", "")).casefold() == name.casefold() for row in listing) != 1):
        return None
    return name


def destination(desk, ticket, actor):
    """A malformed, missing or failed client listing cannot reserve a notice."""
    if ticket.revisions:
        ticket = desk.ticket(ticket.delivery)
    desk.check_relay(ticket, actor)
    if desk.d.programs is None:
        check(desk, ticket)
        path = desk.d.vault.folder.parent / "claude-directory.json"
        return claude_name(decode(read_file(path, private=True)), ticket.caller)
    desk.d.programs.check(desk.d, ticket.document["author"], actor)
    try:
        check(desk, ticket)
        listing = desk.d.programs.directory(desk.d, ticket.seat["name"], ticket.caller)
        return claude_name(listing, ticket.caller)
    except Exception:  # One broken client response leaves this seat waiting.
        return None


def relay_offers(desk, actor, batch):
    rows = []
    for row in desk.status(batch):
        if row["route"] == "relay" and row["availability"] == "open" and row["state"] == "waiting":
            ticket = desk.ticket(row["delivery"])
            to = destination(desk, ticket, actor)
            if not to or (desk.d.programs and destination(desk, ticket, actor) != to):
                rows.append(dict(name=row["name"], to=None, delivery=row["delivery"], notice=None))
                continue
            notice = desk.begin(row["delivery"], "relay", relay=actor, destination=to)
            if notice:
                rows.append(dict(name=notice.name, to=to, delivery=notice.delivery, notice=notice.line))
    return rows


def relayed(desk, actor, delivery, outcome):
    """An address reused after /clear cannot prove even client acceptance for the old session."""
    ticket = desk.ticket(delivery, recording=True)
    require(ticket.seat["route"] == "relay", "not a Claude relay")
    desk.check_relay(ticket, actor)
    if outcome == "accepted" and ticket.state == "attempting":
        name = destination(desk, ticket, actor)
        if not name or desk.work.value("dispatch/attempt/" + delivery) != (key(name), 1):
            outcome = "unknown"
    desk.finish(delivery, outcome, relay=actor)
    return outcome
