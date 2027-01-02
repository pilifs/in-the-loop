"""A typed Pairs message, delivered to the CLI under a one-time personal signature."""
from __future__ import annotations

import argparse
import subprocess
import sys
import uuid

from engine.python import itl_work as itl
from factory.base import pairing, person
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.dispatch_settings import settings
from factory.rules.pair_dispatch import canonical, deadline, decode, identity, label, require
from factory.services import dispatch_approval as terminal, dispatch_codex, dispatch_pane
from factory.services.dispatch_compact import exclusive
from factory.services.dispatch_installation import connect
from factory.services.dispatch_permission import advisor, utc
from factory.services.pair_dispatch import MAX_AGE, event, guards, roster

FORMAT = "pairs.dispatch.settings/1"


def slot(ref):
    return "dispatch/settings/" + identity(ref)


def latest(seat):
    return "dispatch/settings-latest/" + identity(seat["owner"])


def bindings(d, name, author):
    names = [label(name)]
    if author != itl.PERSON and advisor(d) != name:
        names.append(advisor(d))
    entries, snapshot = roster(d.work, names)
    if author != itl.PERSON:
        sender, _, actor = entries[-1]
        require(author == actor and sender["role"] == "actions" and sender["client"] == "claude",
                "Only the current actions advisor or operator can draft settings.")
    for seat, _, actor in entries:
        if d.programs:
            d.programs.check(d, seat["name"], actor)
    return entries[0][2], dict(seats=[seat for seat, _, _ in entries], checks=guards(snapshot)), snapshot["head"]


def draft(d, author, name, values, expires):
    if author == itl.PERSON:
        terminal.foreground()
    d.expiry(expires)
    _, bound, head = bindings(d, name, author)
    target = bound["seats"][0]
    skipped = "autocompact" in values and target["client"] != "claude"
    if skipped:
        settings("claude", {"autocompact": values["autocompact"]})
        values = {k: v for k, v in values.items() if k != "autocompact"}
        if not values:
            return None
    changes = settings(target["client"], values)
    message = dict(format=FORMAT, scope=d.scope, nonce=uuid.uuid4().hex, author=key(author),
                   expires=expires, changes=changes, skipped=skipped, **bound)
    ref = d.vault.save(canonical(message))
    facts = dict(document=ref, scope=d.scope, author=key(author))
    marker = latest(target)
    d.work.apply(*bound["checks"], event(author, "DispatchSettingsDraft", ref, facts),
                 itl.put(marker, ref, d.work.value(marker)[1]), itl.put(slot(ref), "pending", 0), expect=head)
    return ref


def read(d, ref):
    record = pairing.event(d.work, identity(ref), "DispatchSettingsDraft")
    author = record["actor"]
    require(record["data"] == dict(document=ref, scope=d.scope, author=key(author)),
            "Expected a settings message from this activation.")
    message = decode(d.vault.read(ref))
    require(isinstance(message, dict) and message.get("format") == FORMAT and message.get("scope") == d.scope
            and message.get("author") == key(author) and key(message) == ref, "Wrong settings message.")
    seat = message["seats"][0]
    require(settings(seat["client"], message["changes"]) == message["changes"], "Invalid settings.")
    return message, author


def describe(message):
    seat = message["seats"][0]
    name, client = label(seat["name"]), seat["client"]
    print(f"{name} · {client} · {label(seat['team'])}/{label(seat['round'])} · owner {identity(seat['owner'])[:12]}")
    print("Requested · " + " · ".join(f"{k} {v}" for k, v in message["changes"].items()))
    print("Compare with the running client before approving. Unlisted settings stay unchanged.")
    if message["skipped"]:
        print("Autocompact skipped. This client manages its own window.")
    if client == "claude":
        print("Check /effort status and /autocompact. Claude can save settings for later sessions.")
        if "autocompact" in message["changes"]:
            print("The model's window may also sync to your account.")
    elif client == "agy":
        print("Check /effort. Antigravity may retain effort for this model family.")
    else:
        print("Check the current effort in /model.")
    print("Expires " + utc(message["expires"]))


def current(d, message, author):
    actor, bound, head = bindings(d, message["seats"][0]["name"], author)
    require(all(message[k] == v for k, v in bound.items()), "Seat or dispatch changed. Draft again.")
    mark = latest(message["seats"][0])
    value, generation = d.work.value(mark)
    require(value == key(message), "A later settings draft replaced this one.")
    d.expiry(message["expires"])
    return actor, itl.check(name=mark, generation=generation), head


def route(d, actor, check, change, dry_run, *, after=None):
    require(d.programs is not None and not d.verifier.rehearsal, "Settings need the installed dispatcher.")
    pane = dispatch_pane.locate(actor)
    if after is not None:
        require(pane == after and actor["client"] == "claude", "Client changed between settings. Check the first setting.")
    if pane is not None:
        print(dispatch_pane.submit(pane, actor, check, dry_run, change, settle=after is not None), flush=True)
        return pane
    require(actor["client"] == "codex", "No dedicated tmux client for this conversation.")
    print(dispatch_codex.submit(actor["id"], check, dry_run, change), flush=True)


def review(d, ref, *, dry_run):
    terminal.foreground()
    message, author = read(d, ref)
    describe(message)
    with exclusive(d, message["seats"][0]["owner"]):
        require(d.work.value(slot(ref)) == ("pending", 1), "Already attempted. Use settings status and check the client.")
        actor, _, _ = current(d, message, author)

        def check():
            terminal.foreground()
            current(d, message, author)

        changes = list(message["changes"].items())
        route(d, actor, check, changes[0], True)
        if dry_run:
            return
        terminal.display("The key password approves these settings now. Ctrl-C cancels.")
        payload = canonical(message)
        try:
            signature = terminal.sign(d, payload)
        except (EOFError, KeyboardInterrupt):
            raise Problem("Cancelled. Nothing was sent.") from None
        require(d.verifier.verify(payload, signature) == message, "Wrong settings approval.")
        proof = d.vault.save(signature)
        terminal.foreground()
        actor, fresh, head = current(d, message, author)
        approver = itl.service("dispatch-rehearsal") if d.verifier.rehearsal else itl.PERSON
        channel = "rehearsal" if d.verifier.rehearsal else "terminal"
        facts = dict(draft=ref, manifest=ref, proof=proof, channel=channel)
        # The occurrence is spent before any input. Even a lost answer cannot replay it.
        result = d.work.apply(*message["checks"], fresh, itl.put(slot(ref), "attempting", 1),
                              event(approver, "DispatchSettingsApproval", key([FORMAT, ref]), facts, ref), expect=head)
        require(not result["repeated"], "Already attempted. Check the client.")
        previous = None
        for index, change in enumerate(changes):
            previous = route(d, actor, check, change, False, after=previous)
            state = "submitted" if index + 1 == len(changes) else "autocompact-submitted"
            d.work.apply(itl.put(slot(ref), state, index + 2))


def status(d, ref, caller):
    message, author = read(d, ref)
    if caller == itl.PERSON:
        terminal.foreground()
    else:
        require(caller == author, "Only the author or operator can check settings.")
    state, _ = d.work.value(slot(ref))
    if state == "pending":
        current(d, message, author)
        return "Pending personal approval."
    return {"attempting": "Outcome unknown. Inspect the client before any further request.",
            "autocompact-submitted": "Autocompact submitted, effort unconfirmed. Inspect the client.",
            "submitted": "Submitted. Check the effective settings in the client."}[state]


def main(words):
    parser = argparse.ArgumentParser(prog="dispatch settings", allow_abbrev=False,
                                     description="Review and deliver a single-seat Pairs settings message.")
    commands = parser.add_subparsers(dest="action", required=True)
    new = commands.add_parser("draft", allow_abbrev=False, help="freeze a request as operator or actions advisor")
    new.add_argument("seat")
    new.add_argument("--autocompact", help="Claude window, e.g. 500k or auto. Other clients skip it.")
    new.add_argument("--effort", help="low, medium, high, xhigh, max, Claude auto or Codex ultra")
    new.add_argument("--expires", help="UTC YYYY-MM-DDTHH:MM:SSZ, default 24 hours")
    for action, help_text in (("review", "preview without sending"), ("approve", "sign and submit once"),
                              ("status", "check the receipt without sending")):
        command = commands.add_parser(action, allow_abbrev=False, help=help_text)
        command.add_argument("id")
        if action == "approve":
            command.add_argument("--idle", action="store_true", required=True,
                                 help="I verified an empty idle prompt and no pending work")
    args = parser.parse_args(words)
    try:
        d = connect()
        if args.action == "draft":
            until = deadline(vars(args)) if args.expires is not None else int(d.clock()) + MAX_AGE
            values = {k: v for k, v in vars(args).items() if k in ("effort", "autocompact") and v is not None}
            ref = draft(d, person.actor(), args.seat, values, until)
            if not ref:
                print("Autocompact skipped. No settings message needed.")
                return 0
            describe(read(d, ref)[0])
            print(f"{terminal.executable(d)} settings review {ref}")
            print(f"{terminal.executable(d)} settings approve {ref} --idle")
        elif args.action == "status":
            print(status(d, args.id, person.actor()))
        else:
            review(d, args.id, dry_run=args.action == "review")
        return 0
    except Problem as exc:
        print(str(exc), file=sys.stderr)
    except (itl.WorkError, OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError, KeyboardInterrupt):
        note = ("Settings unconfirmed. Check settings status and the client." if args.action == "approve"
                else "Settings request incomplete. Nothing was sent to the client.")
        print(note, file=sys.stderr)
    return 1
