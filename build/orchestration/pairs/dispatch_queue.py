"""Attended selection and separate desk scheduling for the enrolled disposable bundle."""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import datetime, timezone
import re
import sys

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy
from factory.rules.pair_dispatch import canonical, deadline, identity, landed, select
from factory.rules.planning_dispatch import need
from factory.rules.planning_selection import reference
from factory.services import dispatch_blanket as blanket, dispatch_blanket_limits as limits, dispatch_groups as groups
from factory.services import dispatch_line as line, dispatch_permission as permission, queue_authority as authority
from factory.services.dispatch_delivery import Deliveries, recipient_actor
from factory.services.pair_dispatch import guards


def _lines(words):
    lines = []
    while words:
        need(len(words) >= 2 and re.fullmatch(r"e[1-9][0-9]*", words[0]), "use eN PATH [SHA256] for each edition")
        edition, path, *words = words
        need(not any(c in path for c in "\r\n"), "one absolute path per edition")
        pin = " " + words.pop(0) if words and re.fullmatch("[0-9a-f]{64}", words[0]) else ""
        lines.append(edition + " " + path + pin)
    need(lines, "name at least one edition")
    return "\n".join(lines)


def submit(words, connect):
    from factory.services import dispatch_approval as terminal
    parser = argparse.ArgumentParser(prog="dispatch queue", allow_abbrev=False,
        description="Foreground operator only. Select exact ordinary editions and allow one start per accepted member.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--intake-only", action="store_true", help="sign a selection without any permission to assign")
    mode.add_argument("--fixed-only", action="store_true", help="disable queue additions, retaining existing audit and holds")
    mode.add_argument("--withdraw", nargs=2, metavar=("RECEIPT", "ID"))
    mode.add_argument("--renew", nargs=2, metavar=("RECEIPT", "ID"),
                      help="sign fresh terms for one exact unused member, preserving its Q and conditions")
    parser.add_argument("--request", help="stable request identity for recovery")
    parser.add_argument("--hours", type=int, help="personal permission in hours (1–12, default 12). An open window keeps its end")
    parser.add_argument("--include", action="append", help="include only this stable ID, repeat for a subset")
    parser.add_argument("--amend", nargs=2, metavar=("ID", "DELTA"), help="replace an accepted edition with a higher one")
    parser.add_argument("editions", nargs="*", help="eN PATH [SHA256] pairs, or one explicit batch cover")
    args = parser.parse_args(words)
    terminal.foreground()
    d = connect()
    gate = authority.enrolled(d)
    if args.fixed_only or args.withdraw or args.renew:
        need(not (args.editions or args.amend or args.request or args.include or args.hours is not None),
             "keep a renewal, withdrawal or rollback separate from a new selection")
        if args.renew:
            start = int(d.clock())
            terminal.display("Sign this frozen member again under the new terms. No second start or change of work.")
            result = gate.operator.renew(*args.renew, lambda old, row: authority.renewal(d, start, old, row))
            return _receipt(d, result)
        if args.fixed_only:
            terminal.display("Disable further queue-and-assign uses. Existing audit and holds remain.")
            return ["Fixed-only receipt " + gate.operator.fixed()]
        receipt, name = args.withdraw
        state, _ = gate.verifier.log.read()
        receipt = identity(receipt)
        ref = reference(state.results[receipt][name]) if receipt in state.results else dict(receipt=receipt, id=name)
        return ["Withdrawal " + gate.operator.withdraw(ref, "operator withdrew this edition")]
    lines = _lines(args.editions)
    request = args.request or key(["queue", lines, args.include, args.amend, args.hours])
    change = None
    if args.amend:
        name, delta = args.amend
        state, _ = gate.verifier.log.read()
        if not args.intake_only and request in state.requests:
            change = state.receipts[state.requests[request]]["amendment"]
            need(change and change["prior"]["id"] == name and change["delta"] == delta,
                 "request already used for another amendment")
        else:
            old = state.current[name]
            change = dict(prior=reference(old), assignment=old["assignment"], delta=delta)
    if args.intake_only:
        need(args.hours is None and args.request is None, "intake only has no assignment deadline")
        terminal.display("Intake only. No permission to assign.")
        result = gate.operator.submit(lines, subset=args.include, amendment=change)
    else:
        start = int(d.clock())
        duration = 12 if args.hours is None else args.hours

        def authorize(_):
            terms = authority.selection(d, start, duration, None)
            need(not (args.hours is not None and terms["route"] == "blanket"), "the active window fixes the deadline")
            return terms

        terminal.display("Queue and assign. Sign only the exact ordinary work shown, once per accepted item. "
                         "The desk checks overlap, recipients and timing. No approval of other decisions or actions.")
        result = gate.operator.queue(lines, authorize, subset=args.include, amendment=change, request=request)
    return _receipt(d, result)


def _receipt(d, result):
    need(result["status"] == "committed" and len(result["receipts"]) == 1, "receipt uncertain, reconcile first")
    receipt = result["receipts"][0]["receipt"]
    return ["Receipt " + receipt, *_report(d, receipt)]


def _budget(d, facts, rows):
    terms = facts.get("authority")
    if not terms:
        return "intake only · 0 starts"
    if terms["route"] == "blanket":
        count = sum(1 for _ in limits.approvals(d, terms["window"]))
        cap = terms["messages"]
        return f"{terms['number']} · {count}/{cap} signed · {max(0, cap-count)} remaining"
    count = 0
    for row in rows:
        if row.get("queues") and (batch := d.work.value(authority.once(row["queues"][0]))[0]):
            count += authority.receipt_for(Deliveries(d).manifest(batch)) == row.get("receipt")
    remaining = sum(1 for m, row in zip(facts["members"], rows, strict=True)
                    if not m["hold"] and row["status"] in ("accepted", "pending") and not row["superseded"]
                    and row["current"] not in ("withdrawn", "hold")
                    and (not row.get("queues") or not d.work.value(authority.once(row["queues"][0]))[0]))
    return f"personal · {count}/{len(rows)} issued · {remaining} unissued before checks · one per selected member"


def _capacity(d, terms):
    if not terms["window"]:
        return None
    grant = blanket.verify(d, terms["window"])
    return grant, limits.inspect(d, grant, terms["window"])


def _free(d, terms, team, capacity, q=None):
    """Use the same limits for choosing a candidate as for explaining a wait. Issue checks again."""
    authority.available(d, terms, team)
    authority.previous(d, team)
    if capacity:
        grant, (blocked, stopped, outstanding, earlier) = capacity
        need(not stopped, "window stopped · " + str(stopped))
        need(team not in blocked, team + " stopped · " + str(blocked.get(team)))
        for name, seat in authority.seats_for(terms, team).items():
            need(name not in outstanding, name + " has an outstanding notice")
            need(not limits.earlier_offer(d, terms["window"], dict(seat, name=name)),
                 name + " has an unconfirmed message from an earlier window")
        policy.budget(grant["limits"], earlier, [dict(category="queue", team=team, source="queue " + (q or "next"))])


def _report(d, receipt, issues=None, *, state=None):
    gate = authority.enrolled(d)
    if state is None:
        state, _ = gate.verifier.log.read()
    facts = state.receipts[receipt]
    rows = state.report(receipt)
    terms = facts.get("authority")
    scope = _budget(d, facts, rows)
    if "renewal" in facts:
        scope += " · renewal of " + facts["renewal"]
    live, capacity = False, None
    if terms:
        scope += " · until " + permission.utc(terms["until"])
        try:
            authority.live(gate, state, receipt)
            live = True
        except Problem as error:
            scope += " · held · " + str(error)
    lines = [scope, "Q | Member | Pair | Start condition | Status / evidence"]
    for m, row in zip(facts["members"], rows, strict=True):
        q = ",".join(row.get("queues", [])) or "—"
        team, status = row.get("assignment", "—"), row["status"]
        if row.get("reason"):
            status += " · " + row["reason"]
        if row["superseded"]:
            status = "superseded"
        elif row["current"] == "withdrawn":
            status = "withdrawn"
        elif m["hold"] or row["status"] == "hold":
            status = "held · " + (m["hold"] or row["reason"])
        elif row["current"] == "hold":
            status = "held · " + state.current[m["id"]]["reason"]
        if not row["superseded"] and issues and m["id"] in issues:
            status = "held · " + issues[m["id"]]
        waits = row["waits"]
        after = "fixtures now, final after " if m.get("finalRequires") else "after "
        condition = after + ", ".join(waits) if waits else "when available"
        if row.get("after"):
            pending = line.missing(d, row["after"])
            condition = ("awaiting landing " if pending else "landed ") + ", ".join(
                r[:12] for r in (pending or row["after"])) + " · " + condition
        if q != "—" and (batch := d.work.value(authority.once(q))[0]):
            message = Deliveries(d).manifest(batch)
            selection = authority.receipt_for(message)
            deliveries = [s["delivery"] for s in message["recipients"]]
            commands = d.work.ask(*({"show": delivery} for delivery in deliveries))["answers"]
            states = ", ".join(c["command"]["state"] for c in commands)
            if selection != receipt:
                status += f" · prior assignment {batch} · no second start"
            else:
                status += f" · issued once {batch} · {states}"
        elif (live and row["status"] == row["current"] == "accepted" and not row["superseded"]
              and m["id"] not in (issues or {})):
            try:
                capacity = capacity or _capacity(d, terms)
                _free(d, terms, team, capacity, q)
                if row["copied"]:
                    state.resolve(reference(row), "issue")
                status += " · awaiting assignment"
            except Problem as exc:
                status = "held · " + str(exc)
        lines.append(f"{q} | {m['id']} e{m['edition']} | {team} | {condition} | {status}")
    return lines


def overview(d, grant=None, pin=None):
    gate = authority.enrolled(d)
    state, _ = gate.verifier.log.read()
    result = []
    if grant and grant["list"]:
        from factory.services.dispatch_list import frozen
        book = frozen(d, grant["list"])
        need(key(book) == grant["book"], "opening list changed")
        result.append(f"Original list {grant['list']} · " + ", ".join(
            q + (" (excluded)" if q in grant["excluded"] else "") for q in book["entries"]))
    for receipt, facts in state.receipts.items():
        terms = facts.get("authority")
        if not terms or pin and terms["window"] != pin:
            continue
        heading = "Operator addition" if terms["window"] else "One-time selection"
        result.extend([f"{heading} · receipt {receipt}", *_report(d, receipt, state=state)])
    return result


def _choose(gate, state, receipt, team_overrides, holds, matches=None):
    """An accepted Q keeps its chosen team while waiting for a free slot."""
    facts = state.receipts[receipt]
    d, terms = gate.d, facts["authority"]
    selected = {m["id"] for m in facts["members"]}
    matches = matches or {}
    need(team_overrides.keys() | holds | matches.keys() <= selected, "routing outside the selected members")
    need(not (matches.keys() & (holds | team_overrides.keys())) and not (matches and facts["amendment"]),
         "choose one disposition per member, amend separately")
    teams = sorted({s["team"] for s in terms["seats"].values()})
    capacity = _capacity(d, terms)
    available = []
    for team in teams:
        try:
            _free(d, terms, team, capacity)
        except Problem:
            continue
        available.append(team)
    plans, candidates = {}, {}
    for m in facts["members"]:
        name = m["id"]
        if name in matches:
            plans[name] = dict(status="match", match=matches[name], reason="existing assignment · " + matches[name])
            continue
        constrained = [team for team in teams if not m["teams"] or team in m["teams"]]
        if name in team_overrides:
            choice = team_overrides[name]
            need(choice in constrained, "selected team outside the signed audience or allowed teams")
            authority.seats_for(terms, choice)
            constrained = [choice]
        if m["hold"] or name in holds or not constrained:
            why = m["hold"] or ("held by desk" if name in holds else "no signed pair matches restrictions")
            plans[name] = dict(status="hold", reason=why)
            continue
        candidates[name] = constrained
        plan = dict(status="accepted", objective=m["title"], reason="accepted by desk")
        if not facts["amendment"]:
            plan["assignment"] = constrained[0]
        else:
            need(facts["amendment"]["assignment"] in constrained, "prior assignment outside restrictions")
        plans[name] = plan
    if not facts["amendment"]:
        # Check overlap and pinned dependencies before reserving a scarce pair.
        draft = deepcopy(state)
        probe = gate.verifier.log.document(draft, "decide", dict(receipt=receipt, plans=plans))
        draft.apply(probe, key(probe))
        for m, row in zip(facts["members"], draft.report(receipt), strict=True):
            if row["status"] != "accepted":
                continue
            options = candidates[m["id"]]
            ready = [team for team in available if team in options]
            choices = ready or options
            preferred = m["preference"].split()[0]
            choice = preferred if preferred in choices else choices[0]
            plans[m["id"]]["assignment"] = choice
            if choice in ready and set(row["waits"]) <= set(m["finalRequires"]):
                available.remove(choice)
    return plans


def _release_once(gate, actor, doc, receipt):
    d = gate.d
    who, expected, _ = permission.origin(d)
    need(actor == expected and who == doc["origin"], "different advisor")
    expires = deadline(doc["packet"])
    message = dict(select(doc, expires), selection=receipt)
    snap = d.check_source(doc, doc["recipients"])
    proof = gate.sign_assignment(canonical(authority.envelope(gate, message)))
    batch, changes = d.issuance(message, d.vault.save(proof), queue_actor=actor)
    d.expiry(expires)
    d.work.apply(*guards(snap), *changes, expect=snap["head"])
    return batch


def _issue(gate, actor, row, terms, after):
    d = gate.d
    ref = reference(row)
    gate.desk.materialize(ref)
    handle = gate.selected(ref)
    expiry = datetime.fromtimestamp(terms["until"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    packet = gate.packet([handle], expiry, after=after)
    data = dict(messages=[packet], windows={name: 0 for name in packet["seats"]})
    path = d.vault.folder / d.vault.save(canonical(data))
    group = groups.submit(d, actor, path, single=True)
    _, (doc,) = groups.frozen(d, group)
    if terms["route"] == "blanket":
        grant = blanket.verify(d, terms["window"])
        return blanket.release_one(d, actor, doc, grant, terms["window"])
    return _release_once(gate, actor, doc, row["receipt"])


def assign(d, actor, receipt, *, teams=None, holds=(), matches=None, after=(), inbox=True):
    """Main:18 schedules one verified selection. A committed start is recovered without another offer."""
    from factory.services.dispatch_routes import offer
    gate = authority.enrolled(d)
    need(permission.origin(d)[1] == actor, "only the enrolled actions advisor assigns")
    state, _ = gate.verifier.log.read()
    state.receipts[identity(receipt)]  # An unknown receipt stops here.
    need(state.history[receipt]["action"] == "queue", "intake only, no assignment authority")
    if receipt not in state.results:
        authority.live(gate, state, receipt)
        plans = _choose(gate, state, receipt, teams or {}, set(holds), matches or {})
        if after:
            condition = dict(landed=list(after))
            for revision in landed(dict(after=condition)):
                line.title(d, revision)
            for plan in plans.values():
                if plan["status"] == "accepted":
                    plan["after"] = condition
        gate.desk.decide(receipt, plans)
        state, _ = gate.verifier.log.read()
    else:
        need(not (teams or holds or matches), "dispositions already recorded, recover with the receipt")
        need(not after or all(row.get("after") == list(after) for row in state.report(receipt)
                              if row["status"] == "accepted"), "landing conditions already recorded")
    issues, notices = {}, []
    for row in state.report(receipt):
        if row["status"] != "accepted" or row["superseded"]:
            continue
        name, q = row["id"], row["queues"][0]
        if d.work.value(authority.once(q))[0]:
            continue
        try:
            terms = authority.live(gate, state, receipt)
            authority.previous(d, row["assignment"])
            with d.work.preparing():
                batch = _issue(gate, actor, row, terms, row.get("after", []))
            if not inbox:
                notices.extend(offer(Deliveries(d), batch, advisor=actor))
        except (Problem, itl.WorkError, OSError, KeyError, ValueError, TypeError) as exc:
            # An unknown reply never authorizes another delivery. Check the durable Q claim first.
            if d.work.value(authority.once(q))[0]:
                issues[name] = "issued, check delivery before continuing"
            else:
                issues[name] = str(exc) if isinstance(exc, Problem) else (
                    "The journal did not confirm this issue. Reconcile the original receipt before retrying.")
    return [*_report(d, receipt, issues), *notices]


def mailbox(d, actor):
    """Outstanding operator selections only. Never schedule, claim a delivery or infer an overlap decision."""
    gate = authority.enrolled(d)
    origin, expected, _ = permission.origin(d)
    need(actor == expected, "Only the enrolled actions advisor can see the assignment mailbox.")
    state, cut = gate.verifier.log.read()
    pending = []
    for rid, facts in state.receipts.items():
        terms = facts.get("authority")
        if (not terms or terms.get("origin") != origin or state.history[rid]["action"] != "queue"
                or not terms["start"] <= d.clock() < terms["until"]):
            continue
        rows = state.report(rid)
        todo = sum(1 for r in rows if not r["superseded"] and r["current"] != "withdrawn" and
                   (r["status"] == "pending" or
                    r["status"] == r["current"] == "accepted" and not d.work.value(authority.once(r["queues"][0]))[0]))
        if todo:
            pending.append(dict(receipt=rid, count=todo, decided=rid in state.results))
    need(permission.origin(d)[:2] == (origin, actor) and d.work.ask({"status": {}})["head"] == cut,
         "The desk changed while checking the mailbox. No assignment was issued.")
    return pending


def desk_command(words):
    from factory.services.dispatch_installation import connect
    action, *words = words
    parser = argparse.ArgumentParser(prog="dispatch " + action, allow_abbrev=False,
                                     description="Check signed selections and recover the same Qs and deliveries.")
    parser.add_argument("receipt", nargs="?", help="full operator receipt ID")
    if action == "assign":
        parser.add_argument("--team", nargs=2, action="append", default=[], metavar=("ID", "TEAM"), help="pick an eligible team")
        parser.add_argument("--hold", action="append", default=[], metavar="ID", help="hold an overlapping or unclear member")
        parser.add_argument("--match", nargs=2, action="append", default=[], metavar=("ID", "EXISTING"),
                            help="report overlap with an already accepted stable ID without starting new work")
        parser.add_argument("--after", action="append", default=[], metavar="REV", help="require this landing before collection")
        delivery = parser.add_mutually_exclusive_group()
        delivery.add_argument("--inbox", action="store_true", help="use the mailbox only (default)")
        delivery.add_argument("--notify", action="store_true", help="also offer a neutral notice for each new start")
        control = parser.add_mutually_exclusive_group()
        control.add_argument("--pause", metavar="TEAM", help="pause assignment to this team")
        control.add_argument("--resume", metavar="TEAM", help="end this desk scheduling pause only")
    else:
        parser.add_argument("--mailbox", action="store_true", help="show selections awaiting a desk decision or issue")
        parser.add_argument("--json", action="store_true", help="return mailbox metadata only")
    args = parser.parse_args(words)
    try:
        d, actor = connect(), recipient_actor()
        gate = authority.enrolled(d)
        _, expected, snap = permission.origin(d)
        need(expected == actor, "only the enrolled actions advisor may use this desk")
        if action == "queue-status":
            need(not args.json or args.mailbox, "Use --mailbox with --json.")
            if args.mailbox:
                need(not args.receipt, "The mailbox selects pending receipts. Omit the receipt ID.")
                rows = mailbox(d, actor)
                if args.json:
                    print(json.dumps(rows))
                else:
                    for row in rows:
                        stage = "awaiting issue" if row["decided"] else "check overlap"
                        print(f"{row['receipt']} · {row['count']} members · {stage}")
                    if not rows:
                        print("No pending assignment receipts in this session. Existing delivery obligations are separate.")
                return 0
            state, _ = gate.verifier.log.read()
            receipts = [identity(args.receipt)] if args.receipt else list(state.receipts)
            lines = [line for rid in receipts for line in ["Receipt " + rid, *_report(d, rid, state=state)]]
        elif args.pause or args.resume:
            need(not (args.receipt or args.team or args.hold or args.match or args.after or args.inbox or args.notify),
                 "a scheduling pause is a separate action")
            team = args.pause or args.resume
            marker = authority.pause(team)
            _, version = d.work.value(marker)
            d.work.apply(*guards(snap), itl.put(marker, True if args.pause else None, version), expect=snap["head"])
            lines = [team + (" paused" if args.pause else " eligible for recheck")]
        else:
            need(args.receipt and len(dict(args.team)) == len(args.team) and len(dict(args.match)) == len(args.match),
                 "name the receipt and choose each team or match once")
            lines = assign(d, actor, args.receipt, teams=dict(args.team), holds=args.hold, matches=dict(args.match),
                           after=args.after, inbox=not args.notify)
        print("\n".join(lines))
        return 0
    except Problem as exc:
        print(str(exc), file=sys.stderr)
    except (itl.WorkError, OSError, KeyError, ValueError, TypeError):
        print("The queue could not confirm the outcome. Keep the original receipt and reconcile it before another attempt.",
              file=sys.stderr)
    return 1
