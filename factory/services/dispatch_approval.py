"""Approve one immutable draft in a foreground terminal. No choices follow the paste."""
from __future__ import annotations

from datetime import datetime, timezone
import os
import sys

from factory.base.problem import Problem
from factory.rules.pair_dispatch import canonical, deadline, identity, mentions_direct_channel, require
from factory.services import dispatch_signing
from factory.services.dispatch_installation import COMMAND, home
from factory.services.dispatch_routes import offer
from factory.services.dispatch_terminal import preview, progress
from factory.services.pair_dispatch import slot


def executable(service):
    return service.vault.folder.parent / "dispatch" if service.verifier.rehearsal else COMMAND


def line(service, ref):
    return f"{executable(service)} approve {identity(ref)}"


def foreground():
    dispatch_signing.terminal()
    require(sys.stderr.isatty() and os.tcgetpgrp(0) == os.getpgrp()
            and os.ttyname(0) == os.ttyname(1) == os.ttyname(2),
            "use your own foreground terminal without redirection")


def sign(service, payload):
    foreground()
    if service.verifier.rehearsal:
        folder = service.vault.folder.parent
        private = folder.parent / ("key-" + folder.name)
    else:
        private = home() / ".ssh/itl-pairs"
    return dispatch_signing.protected_sign(payload, private, service.verifier)


def display(text):
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def approve(desk, draft):
    foreground()
    if "-" in draft:
        from factory.services.dispatch_groups import approve as approve_group
        return approve_group(desk, draft)
    d = desk.d
    ref = identity(draft)
    doc = d.proposal(ref)
    selected, generation = d.work.value(slot(ref))
    require(selected != "superseded", "draft replaced, use the newer number")
    require(selected != "withdrawn", "draft withdrawn by the advisor")
    require(selected != "cancelled", "approval cancelled")
    if generation == 2:
        require(desk.manifest(selected)["draft"] == ref, "wrong approval")
        display("Already approved · " + selected)
        display("\n".join(summary(d, selected, desk.status(selected))))
        return
    require(d.programs is not None, "use the interactive rehearsal for a simulated draft")
    expires = deadline(doc["packet"])
    manifest = d.review(ref, expires)
    payload = canonical(manifest)
    lines = preview(doc, manifest, d.verifier.sender, dispatch=d)
    if mentions_direct_channel(manifest):
        lines.append("Check the wording. Privileged decisions require the direct channel.")
    until = datetime.fromtimestamp(expires, timezone.utc)
    minutes = int((expires - d.clock()) // 60)
    left = f"{minutes} min left" if minutes > 0 else "under a minute left"
    count = len(manifest["recipients"])
    audience = "1 recipient" if count == 1 else f"{count} recipients"
    lines[0] = f"{audience} · expires {until:%Y-%m-%d %H:%M:%S} UTC · {left}"
    review = "\n".join(["Draft " + ref, *lines])
    display(f"{review}\n{lines[0]} · {len(review.splitlines())} lines above\n"
            "Ctrl-C cancels. The key password approves this message.")
    # Do not solicit a password for a draft that went stale during display.
    require(canonical(d.review(ref, expires)) == payload, "draft changed before signing")
    signature = sign(d, payload)
    foreground()
    batch = d.release(payload, signature, fresh=True)
    display("Approved batch " + batch)
    remaining(desk, batch)


def summary(service, batch, rows):
    from factory.services.dispatch_delivery import Notice
    lines = progress(rows)
    pending = [row for row in rows if row["availability"] == "open" and row["route"] != "relay"
               and not row.get("inboxWait") and not row.get("collecting")]
    if any(row["state"] == "waiting" and not (row["route"] == "paste" and row.get("landed")) for row in pending):
        lines.extend(["To finish unattempted notices only", f"{executable(service)} continue {identity(batch)}"])
    for row in pending:
        if row["route"] == "paste" and row["state"] == "offered" and not row.get("landed"):
            notice = Notice(row["name"], "paste", identity(row["delivery"]))
            lines.extend([f"Paste once for {notice.name} if you have not already", notice.line])
    return lines


def remaining(desk, batch):
    """Explicit recovery after an interruption. No ambiguous attempt can run again."""
    for notice in offer(desk, batch):
        if not notice.startswith("Paste for "):
            display(notice)
    display("\n".join(summary(desk.d, batch, desk.status(batch))))


def operator(args):
    from engine.python import itl_work as itl
    from factory.services.dispatch_delivery import Deliveries
    from factory.services.dispatch_installation import connect
    try:
        foreground()
        action, *words = args
        if action == "queue":
            from factory.services.dispatch_queue import submit
            display("\n".join(submit(words, connect)))
            return 0
        if action == "open":
            import argparse
            from factory.rules import blanket as policy
            from factory.services.dispatch_permission import open_channel
            cli = argparse.ArgumentParser(prog="dispatch open", allow_abbrev=False)
            cli.add_argument("--hours", type=int, help="blanket 1–24 (default 12), standing 1–72 (24), chat 1–72 (72)")
            modes = cli.add_mutually_exclusive_group()
            modes.add_argument("--standing", metavar="LIST", help="sign a work list such as L1, separate from chat")
            modes.add_argument("--blanket", action="store_true", help="approve checked assignments for a fixed time")
            cli.add_argument("--list", metavar="L1", help="queue snapshot for --blanket")
            cli.add_argument("--unattended", action="store_true",
                             help="with --blanket --list L1, delegate routine choices and automatically release checked groups")
            cli.add_argument("--fixed", action="store_true",
                             help="freeze queue membership at opening, even in an enrolled addition-capable trial")
            cli.add_argument("--hold-queue", nargs="+", default=[], metavar="Q1", help="exclude listed entries from blanket release")
            cli.add_argument("--hold-landings", action="store_true", help="wait for your release of each blanket start")
            cli.add_argument("--collect-decisions", action="store_true",
                             help="defer interactive questions for this blanket window only, without answering them")
            cli.add_argument("--messages", type=int,
                             help=f"blanket message cap 1–{policy.MAXIMUM['messages']} (default {policy.LIMITS['messages']})")
            cli.add_argument("--rounds", type=int, help="new rounds per pair, at most 3")
            cli.add_argument("--per-source", type=int, help="sections per source, at most 2")
            cli.add_argument("--directions", type=int,
                             help="unattended directions per round, default --per-source, up to the message cap")
            cli.add_argument("--seats", nargs="+")
            selected = cli.parse_args(words)
            overrides = {k: v for k, v in dict(messages=selected.messages, rounds=selected.rounds,
                                               perSource=selected.per_source, directions=selected.directions).items() if v is not None}
            require(selected.blanket or not (selected.list is not None or selected.hold_landings
                                             or selected.unattended or selected.collect_decisions or selected.hold_queue or selected.fixed or overrides),
                    "these options require --blanket")
            if selected.blanket:
                from factory.services import dispatch_blanket as blanket
                limits = dict(policy.LIMITS, **overrides)
                policy.limits(limits, delegated=selected.unattended)
                blanket.authorize(connect(), selected.hours if selected.hours is not None else 12, selected.seats,
                                  number=selected.list, hold=selected.hold_landings, limits=limits,
                                  excluded=selected.hold_queue, collect=selected.collect_decisions, fixed=selected.fixed,
                                  unattended=selected.unattended)
            elif selected.standing is not None:
                from factory.services.dispatch_list import authorize
                require(selected.seats is None, "standing seats come from the list")
                authorize(connect(), selected.standing, selected.hours if selected.hours is not None else 24)
            else:
                open_channel(connect(), selected.hours if selected.hours is not None else 72, selected.seats)
            return 0
        if action == "lift":
            from factory.services.dispatch_blanket_audit import lift
            require(len(words) == 3, "use lift B1 TEAM ROUND in your own terminal")
            lift(Deliveries(connect()), *words)
            return 0
        require(len(words) == (1 if action in ("approve", "cancel", "continue") else 0), "wrong number of arguments")
        desk = Deliveries(connect())
        if action == "approve":
            approve(desk, words[0])
        elif action == "close":
            from factory.services.dispatch_permission import close_channel
            close_channel(desk.d)
            display("Chat, standing and blanket permissions closed.")
        elif action == "continue":
            remaining(desk, identity(words[0]))
        elif action == "cancel":
            desk.d.close(desk.manifest(identity(words[0]))["draft"])
            display("Outstanding deliveries cancelled.")
        else:
            require(action in ("stop", "restart"))
            desk.stop(stopped=action == "stop")
            if action == "stop":
                from factory.services.dispatch_permission import close_channel
                close_channel(desk.d)
            display("Dispatch stopped." if action == "stop" else "Dispatch restarted. Ask the actions advisor to restart the landing wait. No retry.")
        return 0
    except (EOFError, KeyboardInterrupt):
        print("Interrupted. Reuse the same line to check the draft.", file=sys.stderr)
        return 130
    except Problem as exc:
        print(str(exc), file=sys.stderr)
    except (itl.WorkError, OSError, ValueError, KeyError, TypeError):
        print("Dispatch incomplete. Reuse the same line to check the draft.", file=sys.stderr)
    return 1
