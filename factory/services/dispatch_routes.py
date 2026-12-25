"""Three notice routes. Only the rehearsal supplies a client, never an ambient daemon."""
from __future__ import annotations

import uuid

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.rules.pair_dispatch import decode, prose, require
from .dispatch_files import read_file


def queue_argv(actor, notice):
    require(actor["client"] == "codex" and notice.route == "queue", "expected a Codex conversation")
    try:
        thread = str(uuid.UUID(actor["id"]))
    except ValueError:
        raise Problem("expected a registered thread UUID") from None
    require(thread == actor["id"], "expected a registered thread UUID")
    return ["codex", "queue", "--thread", thread, "--message", notice.line]


def offer(desk, batch, submit):
    """Submit Codex notices and expose each paste line once. The Claude relay pulls separately."""
    require(desk.d.verifier.rehearsal, "live transport is disabled")
    lines = []
    for row in desk.status(batch):
        if row["availability"] != "open" or row["state"] != "waiting":
            continue
        delivery = row["delivery"]
        try:
            if row["route"] == "queue":
                def send(notice):
                    ticket = desk.ticket(notice.delivery)
                    require(ticket.state == "attempting", "notice is no longer pending")
                    return submit(queue_argv(ticket.caller, notice))
                desk.queue(delivery, send)
            elif row["route"] == "paste":
                notice = desk.begin(delivery, "paste")
                if notice:
                    lines.append(f"Paste for {notice.name} · {notice.line}")
                    desk.finish(delivery, "offered")
        except (Problem, itl.WorkError):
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


def relay_offers(desk, actor, batch):
    require(desk.d.verifier.rehearsal, "live relay disabled")
    rows = []
    for row in desk.status(batch):
        if row["route"] == "relay" and row["availability"] == "open" and row["state"] == "waiting":
            ticket = desk.ticket(row["delivery"])
            desk.check_relay(ticket, actor)
            # Fixture for the client listing. Never enumerate the user's live sessions.
            path = desk.d.vault.folder.parent / "claude-directory.json"
            to = claude_name(decode(read_file(path, private=True)), ticket.caller)
            if not to:
                rows.append(dict(name=row["name"], to=None, delivery=row["delivery"], notice=None))
                continue
            notice = desk.begin(row["delivery"], "relay", relay=actor)
            if notice:
                rows.append(dict(name=notice.name, to=to, delivery=notice.delivery, notice=notice.line))
    return rows
