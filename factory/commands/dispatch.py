"""A message never grants authority. Live operations require a separate installation."""
from functools import wraps
import inspect

from ..run import Answer, CHANGE, LATER, Refused, command


def participant(call):
    @wraps(call)
    def invoke(*args, **kwargs):
        from engine.python import itl_work as itl
        from ..services.dispatch_delivery import Deliveries, recipient_actor
        from ..services.dispatch_installation import connect
        try:
            return call(Deliveries(connect()), recipient_actor(), *args, **kwargs)
        except (itl.WorkError, OSError, ValueError, KeyError, TypeError):
            raise Refused("dispatch evidence unavailable, check status before continuing", LATER) from None
    sig = inspect.signature(call)
    invoke.__signature__ = sig.replace(parameters=list(sig.parameters.values())[2:])
    return invoke


@command("dispatch", group=True)
def dispatch():
    """Try signed messages with fictional recipients. Live delivery is off."""
    return Answer(["Rehearsal only. No client is contacted."], next="dispatch demo")


@command("dispatch group", CHANGE)
@participant
def group(desk, actor, file, *, single=False):
    """Freeze a refresh of messages and windows or add one separate --single message."""
    from ..services.dispatch_groups import listing, submit
    number = submit(desk.d, actor, file, single=single)
    lines = listing(desk.d, number)
    return Answer(lines, dict(group=number, lines=lines), whole=True)


@command("dispatch show")
@participant
def show(desk, actor, group):
    """Display a frozen group directly without approving or delivering."""
    from ..services.dispatch_groups import listing
    lines = listing(desk.d, group)
    return Answer(lines, lines, whole=True)


@command("dispatch draft", CHANGE)
@participant
def draft(desk, actor, file):
    """Freeze final seats, text, sections and UTC expires (YYYY-MM-DDTHH:MM:SSZ).

    A new final draft replaces your previous pending approval line.
    Remove excluded names from seats and sections before submitting.
    """
    from ..base.pairing import session
    name = desk.work.value(session(actor))[0]
    if not name:
        raise Refused("drafting requires an active actions assignment")
    ref = desk.d.draft(file, name, actor)
    n = len(desk.d.proposal(ref)["recipients"])
    if desk.d.programs:
        from ..services.dispatch_approval import line
        command = line(desk.d, ref)
        audience = "1 recipient" if n == 1 else f"{n} recipients"
        return Answer([f"Draft {ref} · {audience}", command], dict(draft=ref, count=n, approval=command))
    return Answer([f"Draft {ref} · {n} proposed"], dict(draft=ref, count=n))


@command("dispatch withdraw", CHANGE)
@participant
def withdraw(desk, actor, draft):
    """Withdraw your own unapproved draft."""
    desk.d.close(draft, withdraw_by=actor)
    return Answer(["Withdrawn " + draft], dict(withdrawn=draft))


@command("dispatch status")
@participant
def status(desk, actor, batch):
    """Show delivery evidence without attempting any notices."""
    from ..services.dispatch_terminal import progress
    rows = desk.status(batch)
    return Answer(progress(rows), rows, whole=True)


@command("dispatch inbox")
@participant
def inbox(desk, actor):
    """List messages for this exact conversation awaiting acknowledgment."""
    found = desk.inbox(actor)
    return Answer(found or ["No messages."], found)


@command("dispatch wait")
@participant
def wait(desk, actor, *, seconds=120, draft="", group=""):
    """Wait for unread messages or decisions on your --draft or --group.

    A recipient can wait up to 300 seconds. The Claude actions advisor can
    wait up to eight hours for a draft decision. Neither route sends.
    """
    if group:
        if draft:
            raise Refused("choose one group or one draft")
        from ..services.dispatch_groups import wait_group
        lines = wait_group(desk, actor, group, seconds)
        return Answer(lines or ["No waiting Claude notices."], lines, whole=True)
    if draft:
        batch = desk.wait_decision(draft, actor, seconds)
        if not batch:
            return Answer(["No approved batch."], {"batch": None})
        if desk.d.programs:
            from ..services.dispatch_approval import executable
            return Answer(["Approved batch " + batch, f"{executable(desk.d)} relay {batch}"], {"batch": batch})
        return Answer(["Approved batch " + batch], {"batch": batch}, next="dispatch relay " + batch)
    found = desk.inbox(actor, seconds)
    return Answer(found or ["No unread messages."], found)


@command("dispatch read", CHANGE)
@participant
def read(desk, actor, delivery):
    """Verify the signature and recipient and collect this delivery. Acknowledge separately."""
    text = desk.read(delivery, actor)
    return Answer([text], dict(text=text), whole=True)


@command("dispatch ack", CHANGE)
@participant
def ack(desk, actor, delivery):
    """Record receipt of a message you have read. Grants no permissions."""
    return Answer([desk.read(delivery, actor, acknowledge=True)], dict(acknowledged=delivery))


@command("dispatch relay", CHANGE)
@participant
def relay(desk, actor, batch):
    """For the drafting Claude session, reserve each pending notice before showing it once."""
    from ..services.dispatch_routes import relay_offers
    results = relay_offers(desk, actor, batch)
    lines = [f"{x['name']} · to {x['to']} · {x['notice']}" if x["to"] else
             f"{x['name']} · no unique open session, still waiting" for x in results]
    if desk.d.programs and any(not row["to"] for row in results):
        lines.append("Check for a missing or duplicate name. Never guess. After a session change, "
                     "confirm enrollment and submit a new draft just for the replaced seat.")
    if desk.d.programs and any(row["to"] for row in results):
        from ..services.dispatch_approval import executable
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
    from ..services.dispatch_routes import relayed as record
    outcome = record(desk, actor, delivery, outcome)
    return Answer([delivery + " · " + outcome], dict(delivery=delivery, outcome=outcome))


@command("dispatch example")
def example():
    """Print a packet for the 16 fictional recipients. Save it with --json to edit."""
    import json
    from ..services.dispatch_lab import sample
    packet = sample(16)
    return Answer([json.dumps(packet, ensure_ascii=False, indent=2)], packet, whole=True)


@command("dispatch demo", CHANGE)
def demo():
    """Walk through a signed 16-recipient rehearsal in a disposable journal, with no live sending."""
    from ..services.dispatch_walkthrough import walkthrough
    lines = walkthrough()
    return Answer(lines, lines, whole=True)
