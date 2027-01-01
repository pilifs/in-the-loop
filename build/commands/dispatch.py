"""A message never grants authority. Live operations require a separate installation."""
from functools import wraps
import inspect

from .run import Answer, CHANGE, LATER, Refused, command


def participant(call):
    @wraps(call)
    def invoke(*args, **kwargs):
        from engine.python import itl_work as itl
        from factory.services.dispatch_delivery import Deliveries, recipient_actor
        from factory.services.dispatch_installation import connect
        try:
            return call(Deliveries(connect()), recipient_actor(), *args, **kwargs)
        except (itl.WorkError, OSError, ValueError, KeyError, TypeError):
            raise Refused("The dispatcher could not verify the journal response. Leave the operation pending "
                          "and reconcile the original receipt before repeating it.", LATER) from None
    sig = inspect.signature(call)
    invoke.__signature__ = sig.replace(parameters=list(sig.parameters.values())[2:])
    return invoke


@command("dispatch", group=True)
def dispatch():
    """Try signed messages with fictional recipients. Live delivery is off."""
    return Answer(["Rehearsal only. No client is contacted."], next="dispatch demo")


@command("dispatch ready")
@participant
def ready(desk, actor, number="", *, file="", seats=(), hold_queue=()):
    """Preview a frozen L1 or proposed --file FILE and selected --seats before opening.

    Reports taken entries, changed pages, the selected owners and routes,
    outstanding deliveries and separate permissions. No signature or send.
    """
    from factory.services.dispatch_ready import report
    details = []
    lines = report(desk, actor, number=number, file=file, requested=seats, excluded=hold_queue, details=details)
    return Answer(lines, lines + details, whole=True, details=tuple(details))


@command("dispatch window")
@participant
def window(desk, actor, number="", *, group=0):
    """Show work, decisions and wait status for this window or B1. Use --group N for details."""
    from factory.services.dispatch_window import summary
    if group < 0:
        raise Refused("use a positive group number")
    lines = summary(desk, actor, number, group=group)
    return Answer(lines, lines, whole=True)


@command("dispatch decisions")
@participant
def decisions(desk, actor, number=""):
    """Show deferred questions for this window or B1. Use --full for earlier versions."""
    from factory.services.dispatch_decisions import listing
    details = []
    lines = listing(desk.d, actor, number, details=details)
    return Answer(lines, lines + details, whole=True, details=tuple(details))


@command("dispatch park", CHANGE)
@participant
def park(desk, actor, number, file):
    """Record a decision for later review in B1. Never answers or dispatches it.

    Supply JSON with source, reason, decision and resume. The source is a
    current editor report ID, GROUP-N or GROUP-direct-N. To document a
    discussion for a report or direct item give source and followup only.
    """
    from factory.services.dispatch_decisions import park as record
    text = record(desk.d, actor, number, file)
    return Answer([text], text)


@command("dispatch resume", CHANGE)
@participant
def resume(desk, actor, number):
    """Restore interactive review for B1 without changing any grant, delivery or hold."""
    from factory.services.dispatch_decisions import resume as restore
    text = restore(desk.d, actor, number)
    return Answer([text], text)


@command("dispatch list", CHANGE)
@participant
def work_list(desk, actor, file):
    """Freeze an unsigned list of queue entries, work pages and eligible pairs."""
    from factory.services.dispatch_list import freeze
    from factory.services.dispatch_approval import executable
    program = executable(desk.d)
    number = freeze(desk.d, actor, file)
    return Answer([f"Work list {number} frozen. Review with {program} show {number}.",
                   f"Only the person can sign in a terminal. For a standing list use {program} open --standing {number}.",
                   f"For a blanket window with this queue use {program} open --blanket --list {number}."],
                  dict(list=number))


@command("dispatch send", CHANGE)
@participant
def send(desk, actor, file):
    """Schedule a listed start, landed close or question. Show any ordinary approval still needed.

    For a close, name the team and round. Only members still open get a
    notice. A question requires two active members. A close never starts work.
    """
    from factory.services.dispatch_standing import send as schedule
    lines, data = schedule(desk, actor, file)
    return Answer(lines, dict(data, lines=lines), whole=True)


@command("dispatch group", CHANGE)
@participant
def group(desk, actor, file, *, single=False, window=""):
    """Freeze a refresh of messages and windows or add one separate --single message.

    Give each unrelated close its own numbered message. For a blanket
    close name both original seats. Only members still open receive it.
    In an unattended window this immediately releases checked messages and
    records exceptions. Use --window B1 to require that unattended window.
    Check the original group before retrying.
    """
    from engine.python import itl_work as itl
    from factory.base.problem import Problem
    from factory.services.dispatch_groups import frozen, listing, submit
    from factory.services.dispatch_blanket import release
    number = submit(desk.d, actor, file, single=single, expected_window=window)
    try:
        group, _ = frozen(desk.d, number)
        if group.get("unattended"):
            lines, batches = release(desk, actor, f"{number}-all")
            lines.insert(0, f"Unattended group {number} · inspect with dispatch show {number}")
            return Answer(lines, dict(group=number, lines=lines, batches=batches), whole=True)
        lines = listing(desk.d, number, drafting=True)
    except (Problem, itl.WorkError, OSError, ValueError, KeyError, TypeError) as exc:
        reason = str(exc) if isinstance(exc, Problem) else "journal or evidence unavailable"
        lines = [f"Group {number} saved · {reason}",
                 f"Check dispatch show {number} and dispatch window for any releases. Do not resubmit the file."]
        return Answer(lines, dict(group=number, lines=lines), code=LATER, whole=True)
    return Answer(lines, dict(group=number, lines=lines), whole=True)


@command("dispatch release", CHANGE)
@participant
def release(desk, actor, selection):
    """Release a checked group selection under the current blanket window, such as 12-all or 12-1,3."""
    from factory.services.dispatch_blanket import release as send_checked
    lines, batches = send_checked(desk, actor, selection)
    return Answer(lines, dict(lines=lines, batches=batches), whole=True)


@command("dispatch show")
@participant
def show(desk, actor, group, *, impact=False, page=1):
    """Show a group, work list L1, today, blanket or a previous window B1.

    For a private summary and individual deliveries without their text use
    show B1 --impact. Use --page N for another page of the same window.
    """
    if impact:
        from factory.services import dispatch_impact
        lines, incomplete = dispatch_impact.report(desk, actor, group, page)
        return Answer(lines, lines, whole=True, code=LATER if incomplete else 0)
    if page != 1:
        raise Refused("Use --page with --impact.")
    from factory.services.dispatch_groups import frozen, listing
    from factory.rules.pair_dispatch import landed
    if group == "blanket" or group.startswith("B"):
        from factory.services.dispatch_blanket_audit import report
        lines = report(desk, actor, group)
        return Answer(lines, lines, whole=True)
    if group == "today":
        from factory.services.dispatch_history import today
        lines = today(desk.d, actor)
        return Answer(lines, lines, whole=True)
    if group.startswith("L"):
        from factory.services import dispatch_list as lists
        book = lists.frozen(desk.d, group)
        if actor.get("kind") != "person":
            from factory.services.dispatch_permission import origin
            if actor != origin(desk.d)[1]:
                raise Refused("only the actions advisor or the person can show a standing list")
        lines = lists.describe(desk.d, book)
        return Answer(lines, lines, whole=True)
    _, docs = frozen(desk.d, group)
    if any("requests" in doc["group"] for doc in docs) or any(
            landed(s) for doc in docs for s in doc["packet"]["sections"]):
        if actor.get("kind") == "person":
            from factory.services.dispatch_signing import terminal
            terminal()
        else:
            from factory.services.dispatch_prompt import check_sender
            if actor.get("client") != "claude":
                raise Refused("conditional lists are for the person or the drafting session")
            check_sender(desk.d, actor["id"], group)
    lines = listing(desk.d, group)
    return Answer(lines, lines, whole=True)


@command("dispatch draft", CHANGE)
@participant
def draft(desk, actor, file):
    """Freeze final seats, text, sections and UTC expires (YYYY-MM-DDTHH:MM:SSZ).

    A new final draft replaces your previous pending approval line.
    Remove excluded names from seats and sections before submitting.
    """
    from ..libs.pairing import session
    name = desk.work.value(session(actor))[0]
    if not name:
        raise Refused("drafting requires an active actions assignment")
    ref = desk.d.draft(file, name, actor)
    n = len(desk.d.proposal(ref)["recipients"])
    if desk.d.programs:
        from factory.services.dispatch_approval import line
        command = line(desk.d, ref)
        audience = "1 recipient" if n == 1 else f"{n} recipients"
        return Answer([f"Draft {ref} · {audience}", command], dict(draft=ref, count=n, approval=command))
    return Answer([f"Draft {ref} · {n} proposed"], dict(draft=ref, count=n))


@command("dispatch withdraw", CHANGE)
@participant
def withdraw(desk, actor, draft, *, section=0):
    """Withdraw an open draft or GROUP-N. Use --section N for unsent seats of an approved message."""
    if section:
        from factory.services.dispatch_line import withdraw as take_back
        names, unchanged = take_back(desk, draft, section, actor)
        lines = ["Withdrawn for " + ", ".join(names)]
        if unchanged:
            lines.append("Already attempted or closed · unchanged for " + ", ".join(unchanged))
        return Answer(lines, dict(withdrawn=names, unchanged=unchanged, section=section))
    if "-" in draft:
        from factory.services import dispatch_groups as groups
        n, indices = groups.parse(draft)
        _, docs = groups.frozen(desk.d, n)
        if len(indices) != 1 or indices[0] > len(docs):
            raise Refused("name one open message as GROUP-N")
        draft = docs[indices[0]-1]["draft"]
    desk.d.close(draft, withdraw_by=actor)
    return Answer(["Withdrawn " + draft], dict(withdrawn=draft))


@command("dispatch overview")
@participant
def overview(desk, actor):
    """List open deliveries, missing revisions and sections that need attention."""
    from factory.services.dispatch_wait import display, overview as collect
    entries = collect(desk, actor)
    return Answer(display(desk.d, entries), entries, whole=True)


@command("dispatch holds")
@participant
def holds(desk, actor):
    """List landing holds for blanket starts. An unavailable answer must stop the landing."""
    from factory.services.dispatch_blanket_audit import holds as pending
    rows = pending(desk)
    lines = []
    for row in rows:
        text = f"HOLD · {row['window']} · {row['team']} · {row['round']}"
        if row.get("current") and row["current"] != row["round"]:
            text += " · check different current round " + row["current"]
        if row.get("revision"):
            text += " · " + row["revision"]
        lines.append(text)
    return Answer(lines or ["No blanket landing holds."], rows, whole=True)


@command("dispatch status")
@participant
def status(desk, actor, batch):
    """Show delivery evidence without attempting any notices."""
    from factory.services.dispatch_terminal import progress
    rows = desk.status(batch)
    return Answer(progress(rows), rows, whole=True)


def _mailbox(desk, actor, *, collect=False, recover=False, cursor="", limit=16, seconds=0):
    import time
    from factory.services.dispatch_recipient import mailbox
    if type(seconds) is not int or not 0 <= seconds <= 300:
        raise Refused("Use a probe budget of at most 300 seconds.")
    page = mailbox(desk, actor, collect=collect, recover=recover, cursor=cursor, limit=limit,
                   deadline=time.monotonic() + seconds if seconds else None)
    lines = []
    if page["held"]:
        lines.append("A signed message is waiting for a required landing. Leave it pending until the line advances.")
    if page["status"] == "ownership-changed":
        lines.append("Mailbox ownership changed. Discard this cursor and leave collection to the current owner.")
    elif page["status"] == "unavailable":
        from factory.services.dispatch_recipient import explanation
        lines.append(explanation(desk, actor, collect=collect, timed=bool(seconds)))
    elif page["gap"]:
        lines.append("Some deliveries could not be verified. Only the items shown are actionable. Leave the rest pending.")
    if page["more"]:
        action = "read --next" if collect else "inbox --available"
        lines.append(f"Continue with {action} --cursor {page['cursor']}")
    if collect and "text" in page:
        if page["items"][0]["state"] == "read":
            lines.append("Already read and awaiting acknowledgment. Check progress before continuing.")
        lines.append(page["text"])
    else:
        lines.extend(f"{i['state']} · Delivery {i['identity']}" for i in page["items"])
    if not lines and recover:
        lines.append("No earlier read on this page awaits acknowledgment.")
    if not lines:
        lines.append("No messages." if page["empty"] else "End of mailbox page.")
    return Answer(lines, page, code=LATER if page["status"] in ("unavailable", "ownership-changed") else 0, whole=True)


@command("dispatch inbox")
@participant
def inbox(desk, actor, *, available=False, cursor="", limit=16, seconds=0):
    """List messages for this exact conversation awaiting acknowledgment.

    --available checks one page without a read. Continue with --cursor, using
    --limit 1 to 64 candidates per page. --seconds rejects late probe results.
    """
    if available:
        return _mailbox(desk, actor, cursor=cursor, limit=limit, seconds=seconds)
    if cursor or seconds or limit != 16:
        raise Refused("Use --available for a mailbox page.")
    from ..libs.pairing import session
    from factory.services.dispatch_recipient import NO_SEAT
    if actor.get("kind") == "agent" and desk.work.value(session(actor)) == (None, 0):
        raise Refused(NO_SEAT, LATER)
    found = desk.inbox(actor)
    return Answer(found or ["No messages."], found)


@command("dispatch wait", CHANGE)
@participant
def wait(desk, actor, *, seconds=120, draft="", group="", landings=False):
    """Wait for unread messages, your --draft or --group, or deliver with --landings.

    Antigravity can keep one background wait up to 28800 seconds, including
    read messages awaiting confirmation. Other recipients can wait up to
    300 seconds for unread messages. The Claude actions advisor can
    wait up to eight hours. With --landings it offers notices and reports
    new handoffs, reviews and closures under standing permission. Under
    either automatic permission, a partial close names the remaining seat.
    A returned wait has ended. After compaction use dispatch window to
    check whether the advisor's background wait needs to be started again.
    """
    if landings:
        if draft or group:
            raise Refused("--landings covers all open messages, omit --draft and --group")
        from factory.services.dispatch_wait import background
        lines, more = background(desk, actor, seconds)
        return Answer(lines, dict(lines=lines, waitAgain=more), whole=True)
    if group:
        if draft:
            raise Refused("choose one group or one draft")
        from factory.services.dispatch_groups import wait_group
        lines = wait_group(desk, actor, group, seconds)
        return Answer(lines or ["No waiting Claude notices."], lines, whole=True)
    if draft:
        batch = desk.wait_decision(draft, actor, seconds)
        if not batch:
            return Answer(["No approved batch."], {"batch": None})
        if desk.d.programs:
            from factory.services.dispatch_approval import executable
            from factory.services.dispatch_wait import needs_watch, watch_line
            rows = desk.status(batch)
            lines = ["Approved batch " + batch]
            if any(row["route"] == "relay" and row["state"] == "waiting" and row["availability"] == "open"
                   for row in rows):
                lines.append(f"{executable(desk.d)} relay {batch}")
            if needs_watch(rows):
                lines.append("Keep one background wait running · " + watch_line(desk.d))
            return Answer(lines, {"batch": batch})
        return Answer(["Approved batch " + batch], {"batch": batch}, next="dispatch relay " + batch)
    found = desk.inbox(actor, seconds)
    if actor.get("client") == "agy":
        from factory.services.dispatch_approval import executable
        from factory.services.dispatch_recipient import reminder
        program = executable(desk.d)
        if not found:
            if seconds == 28800:
                return Answer(["Eight-hour wait ended with no message.", reminder(program)], found)
            return Answer(["Wait ended with no message. Do not poll."], found)
        lines = ["Pairs inbox wait ended. Verify each message before acting. Acknowledge separately.",
                 "Stop on refusal and tell the user. Leave that delivery alone."]
        for ref in found:
            lines.extend([f"{program} read {ref}", f"{program} ack {ref}"])
        lines.extend(["Keep receiving later messages even if this delivery was refused.", reminder(program)])
        return Answer(lines, found, whole=True)
    return Answer(found or ["No unread messages."], found)


@command("dispatch read", CHANGE)
@participant
def read(desk, actor, delivery="", *, next_=False, recover=False, cursor="", limit=16):
    """Collect one verified message by ID or use --next in this conversation. Acknowledge separately.

    --next prefers unread instructions. --next --recover selects only unacknowledged
    reads. Use the returned --cursor to continue. --limit bounds each scan to 1 to 64 candidates.
    """
    if next_ and not delivery:
        return _mailbox(desk, actor, collect=True, recover=recover, cursor=cursor, limit=limit)
    if not delivery or next_ or recover or cursor or limit != 16:
        raise Refused("Use a delivery ID alone or --next.")
    text = desk.read(delivery, actor, with_receipt=True)
    return Answer([text], dict(text=text), whole=True)


@command("dispatch ack", CHANGE)
@participant
def ack(desk, actor, delivery):
    """Record receipt of a message you have read. Grants no permissions."""
    lines = [desk.read(delivery, actor, acknowledge=True)]
    if actor.get("client") == "agy":
        from factory.services.dispatch_approval import executable
        from factory.services.dispatch_recipient import reminder
        lines.append(reminder(executable(desk.d)))
    return Answer(lines, dict(acknowledged=delivery))


@command("dispatch relay", CHANGE)
@participant
def relay(desk, actor, batch):
    """For the drafting Claude session, reserve each pending notice before showing it once."""
    from factory.services.dispatch_routes import relay_offers
    results = relay_offers(desk, actor, batch)
    lines = [f"{x['name']} · to {x['to']} · {x['notice']}" if x["to"] else
             f"{x['name']} · no unique open session, still waiting" for x in results]
    if desk.d.programs and any(not row["to"] for row in results):
        lines.append("Check for a missing or duplicate name. Never guess. After a session change, "
                     "confirm enrollment and submit a new draft just for the replaced seat.")
    if desk.d.programs and any(row["to"] for row in results):
        from factory.services.dispatch_approval import executable
        lines.extend(["Use SendMessage once per named session with just its waiting notice. "
                      "Never guess another name. Report accepted or unknown for each delivery.",
                      f"{executable(desk.d)} relayed ID accepted"])
    return Answer(lines or ["No relay offers."], results, whole=True)


@command("dispatch relayed", CHANGE)
@participant
def relayed(desk, actor, delivery, outcome):
    """Record accepted or unknown for a notice offered to the Claude relay."""
    if outcome not in ("accepted", "unknown"):
        raise Refused("record accepted or unknown")
    from factory.services.dispatch_routes import relayed as record
    outcome = record(desk, actor, delivery, outcome)
    return Answer([delivery + " · " + outcome], dict(delivery=delivery, outcome=outcome))


@command("dispatch example")
def example():
    """Print a packet for the 16 fictional recipients. Save it with --json to edit."""
    import json
    from factory.services.dispatch_lab import sample
    packet = sample(16)
    return Answer([json.dumps(packet, ensure_ascii=False, indent=2)], packet, whole=True)


@command("dispatch demo", CHANGE)
def demo():
    """Walk through a signed 16-recipient rehearsal in a disposable journal, with no live sending."""
    from factory.services.dispatch_walkthrough import walkthrough
    lines = walkthrough()
    return Answer(lines, lines, whole=True)
