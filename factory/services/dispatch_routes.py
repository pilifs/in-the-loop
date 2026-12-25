"""Three notice routes. Only the rehearsal supplies a client, never an ambient daemon."""
from __future__ import annotations

import uuid

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.rules.pair_dispatch import require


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


def relay_offers(desk, actor, batch):
    rows = []
    for row in desk.status(batch):
        if row["route"] == "relay" and row["availability"] == "open" and row["state"] == "waiting":
            notice = desk.begin(row["delivery"], "relay", relay=actor)
            if notice:
                rows.append(dict(name=notice.name, delivery=notice.delivery, notice=notice.line))
    return rows
