"""Protected receipt of ordinary instructions and the single Antigravity background wait."""
from contextlib import contextmanager
import fcntl
import os
import re
import stat
import time

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import identity, require

COLLECTION_SECONDS = 300
RETRY_WAIT_SECONDS = 20


@contextmanager
def retrying(d):
    """Take turns only after a refused first read. Other writers still have to pass the same guards."""
    d.vault.check()
    # All local readers share the private directory inode. Its advisory lock
    # creates no persistent state and is independent of both background waits.
    fd = os.open(d.vault.folder, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        end = time.monotonic() + RETRY_WAIT_SECONDS
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                left = end - time.monotonic()
                require(left > 0, "Other readers are busy, retry the original read.")
                time.sleep(min(.02, left))
        yield
    finally:
        os.close(fd)


def wait_path(d, owner, *, landings=False):
    d.vault.check()
    return d.vault.folder / (("landing-wait-" if landings else "wait-") + identity(owner))


@contextmanager
def waiting(d, actor, *, landings=False):
    """Only the held lock denotes a wait. A timeout, interrupt or process exit releases it."""
    session = pairing.session(actor)
    name = d.work.value(session)[0]
    require(name and d.work.value("pairs/owner/" + name)[0] == session, "wait in the registered conversation")
    if d.programs:
        d.programs.check(d, name, actor)
    path = wait_path(d, session.split("/")[-1], landings=landings)
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_uid == os.getuid() and meta.st_nlink == 1
                and not meta.st_mode & 0o077, "expected a private wait file")
        # An overview can briefly hold a shared lock while reading the last wake-up.
        for attempt in range(3):
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if attempt == 2:
                    raise Problem("This conversation already has a wait. Leave it running.") from None
                time.sleep(.01)
        # A new wait supersedes the previous wake-up, even if interrupted.
        os.ftruncate(fd, 0)
        yield fd
    finally:
        os.close(fd)


def woke(fd, at):
    """Give this conversation time to read and to pick up any adjacent arrivals."""
    data = str(at).encode("ascii")
    try:
        if os.write(fd, data) != len(data):
            os.ftruncate(fd, 0)
    except OSError:
        pass  # Return the eligible IDs even if we cannot defer the paste.


def collection(d, owner, *, landings=False):
    """A local hint for timing a paste. It never authorizes or records a delivery."""
    try:
        fd = os.open(wait_path(d, owner, landings=landings), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return "unknown" if landings else None
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            data = os.read(fd, 64)
        except BlockingIOError:
            return "running" if landings else "inboxWait"
        finally:
            os.close(fd)
        if landings:
            return "not running"
        if data and 0 <= d.clock() - float(data) < COLLECTION_SECONDS:
            return "collecting"
    except FileNotFoundError:
        return "not running" if landings else None
    except (OSError, ValueError):
        return "unknown" if landings else None
    return None


def listening(d, owner):
    return collection(d, owner) == "inboxWait"


def reminder(program):
    return ("Antigravity · Leave an existing inbox wait running. If none is running, start one now.\n"
            "Run this as a background command. Continue your work without polling it.\n"
            f"{program} wait --seconds 28800")


# The signed source of the ordinary mailbox. Keep this in the protected reader.
# The peer mailbox can compare locators. Only Deliveries.read can present instructions.
EVIDENCE_ERRORS = (itl.WorkError, OSError, ValueError, TypeError, LookupError, AttributeError)
UNREAD = "unread"
RECOVERY = "read"


NO_SEAT = ("This conversation has no Pairs seat, so it cannot receive Pairs mail. "
           "Continue your existing duties. Rechecking will not help until you join an assigned role.")


def explanation(desk, actor, *, collect, timed):
    """No extra lookups for timed probes, and no claim that a failed read had no effect."""
    if collect:
        return ("The reader could not confirm delivery. Do not repeat the task. "
                "Recover any earlier read with read --next --recover before acknowledging it.")
    if timed:
        return "The timed check did not verify the inbox. Keep pending work until the next scheduled check."
    try:
        if desk.work.value(pairing.session(actor)) == (None, 0):
            return NO_SEAT
    except (Problem, *EVIDENCE_ERRORS):
        pass
    return ("The protected reader could not verify this session or its deliveries. "
            "Keep existing obligations and report the gap once to the operator.")


def _binding(desk, actor):
    """Resolve both directions, also for a prior reader whose last seat has closed."""
    from factory.services.pair_dispatch import CONTROL
    session = pairing.session(actor)
    name, generation = desk.work.value(session)
    require(name and generation, "missing recipient")
    status, control, reverse, forward, active, moving = desk.work.ask(
        {"status": {}}, {"value": CONTROL}, {"value": session}, {"value": "pairs/owner/" + name},
        {"value": pairing.active(name)}, {"value": "pairs/moving/" + name})["answers"]
    require(not status["paused"] and control["value"] is None, "dispatch unavailable")
    require((reverse["value"], reverse["generation"]) == (name, generation)
            and forward["value"] == session and forward["generation"] and active["generation"],
            "recipient changed")
    if desk.d.programs:
        desk.d.programs.check(desk.d, name, actor)
    return key([desk.d.scope, status["generation"], control["generation"], reverse, forward, active, moving["value"]])


def _cursor(binding, lane, position):
    # A position in one owner's index. No ticket, content or authority is carried forward.
    return f"{lane}.{position:x}." + key([binding, lane, position])


def _position(lane, token):
    if not token:
        return 0
    match = re.fullmatch(lane + r"\.([1-9a-f][0-9a-f]{0,15})\.[0-9a-f]{64}", token)
    require(match, "use a cursor from the same mailbox operation")
    return int(match[1], 16)


def _page(status, *, binding="", items=(), cursor="", held=False, gap=False, text=None, fresh=True):
    gap = gap or status in ("unavailable", "ownership-changed")
    result = dict(status=status, items=list(items), held=held, gap=gap, more=bool(cursor), cursor=cursor,
                  empty=fresh and status == "complete" and not (items or held or cursor),
                  evidence=key([binding, status, items, held, gap, cursor]))
    if text is not None:
        result.update(text=text, delivery=items[0]["identity"])
    return result


OLD_DRAFT = "draft from another activation, ask for a new line"


def _prior_activation(desk, row):
    """A grant or group can fail before the native reader reaches the draft.

    Ask the dispatcher about that exact draft. A compound refusal alone cannot
    distinguish a retired activation from bad evidence on the current one.
    """
    try:
        delivery = pairing.event(desk.work, identity(row["event"]["id"]), "DispatchDelivery")
        approval = desk.work.show(identity(delivery["data"]["batch"]))["event"]
        desk.d.proposal(identity(approval["data"]["draft"]))
    except Problem as error:
        return str(error) == OLD_DRAFT
    except EVIDENCE_ERRORS:
        pass
    return False


def _refusal(desk, row, error):
    """Only a known negative can disappear. Never relay ticket diagnostics, identities or conditions."""
    from factory.services import dispatch_blanket, dispatch_close, dispatch_standing, dispatch_list, dispatch_permission
    why = str(error)
    if why.startswith("waiting for the landing of "):
        return "held"
    if isinstance(error, dispatch_close.Finished) or (
            why.startswith("recipient changed for ") and why.endswith(", exclude that seat or refresh the draft")):
        return "ended"
    if why in ("wrong list or activation", "wrong group or activation", "invalid blanket window or activation",
               "not a standing permission", "not a permission for this dispatcher"):
        return "ended" if _prior_activation(desk, row) else "gap"
    if why in ("delivery cancelled or superseded", "section withdrawn", "approval expired",
               OLD_DRAFT, "message from another activation, ask for a new draft",
               "delivery is no longer selected", "only the intended session may collect this message",
               "only the original Claude actions session can handle this message",
               "outside the opening seats or changed recipient", "this question was already answered",
               "the member is no longer waiting", "the commissioned pair is no longer active",
               "use an answer with the exact waiting report", "report changed since this direction was frozen",
               "queue entry was reassigned", "start outside this window or cancelled",
               "close replaced", "work already assigned", "pair has other work",
               "This round is already closed. Nothing to do.", dispatch_standing.LAPSED,
               "This unread notice ended with its standing permission. Nothing to do.",
               dispatch_blanket.ENDED, dispatch_list.CLOSED, dispatch_permission.CLOSED, "chat permission expired"):
        return "ended"
    return "gap"


def _collect(desk, actor, delivery):
    """Use the direct reader, including its state races and original signed attribution."""
    try:
        text = desk.read(delivery, actor, with_receipt=True)
    except (itl.Unrecorded, InterruptedError):
        # The transition may already be durable. Only a verified original read permits recovery.
        if desk.ticket(delivery, actor).state != "read":
            raise
        text = desk.read(delivery, actor, with_receipt=True)
    # A concurrent acknowledgment can turn a direct read into an explicit reread.
    # Completed items are never part of ID-free collection.
    ticket = desk.ticket(delivery, actor)
    if ticket.state == "completed":
        return None
    require(ticket.state == "read" and ticket.answer == key(["receipt", delivery, "read"]), "missing receipt")
    return text


def _candidates(desk, owner, lane, position, limit):
    from factory.services.dispatch_delivery import STATES
    states = STATES - {"completed"}
    if lane == UNREAD:
        states = states - {"read"}
    elif lane == RECOVERY:
        states = {"read"}
    return list(desk.work.events(kind="DispatchDelivery", owner=owner, newest=True,
                                 command_state=sorted(states), after=position, limit=limit+1, data=False))


def mailbox(desk, actor, *, collect=False, recover=False, cursor="", limit=16, deadline=None):
    """A bounded page of eligible locators or one verified instruction. No transport or wait lock.

    Discovery is newest first. Collection looks for unread work first, with a separate recovery pass.
    The deadline is absolute monotonic time, for read-only probes only.
    """
    require(type(limit) is int and 1 <= limit <= 64, "use a page size from 1 to 64")
    require(collect or not recover, "recovery requires collection")
    require(not collect or deadline is None, "only availability takes a deadline")

    def late():
        return deadline is not None and time.monotonic() >= deadline

    items, held, gap, more, text = [], False, False, "", None
    attempted = False
    lanes = ["available"]
    if collect:
        lanes = [RECOVERY] if recover or cursor.startswith(RECOVERY + ".") else [UNREAD, RECOVERY]
    position = _position(lanes[0], cursor)
    try:
        if late():
            return _page("unavailable")
        binding = _binding(desk, actor)
        if cursor and cursor != _cursor(binding, lanes[0], position):
            return _page("ownership-changed")
        owner = pairing.session(actor).split("/")[-1]
        for lane in lanes:
            if late():
                return _page("unavailable")
            rows = _candidates(desk, owner, lane, position, limit)
            for i, row in enumerate(rows[:limit]):
                if late():
                    return _page("unavailable")
                more = _cursor(binding, lane, row["seq"]) if i+1 < len(rows) else ""
                try:
                    delivery = identity(row["event"]["id"])
                    ticket = desk.ticket(delivery, actor)
                    if ticket.state == "completed":
                        continue
                    state = RECOVERY if ticket.state == "read" else UNREAD
                    if state == RECOVERY:
                        require(ticket.answer == key(["receipt", delivery, "read"]), "missing receipt")
                    if collect and lane != state:
                        continue  # A concurrent reader took this item. Recovery is separate.
                except Problem as error:
                    reason = _refusal(desk, row, error)
                    held |= reason == "held"
                    gap |= reason == "gap"
                    continue
                except EVIDENCE_ERRORS:
                    gap = True
                    continue
                if collect:
                    if binding != _binding(desk, actor):
                        return _page("ownership-changed")
                    # Never attempt a second instruction after entering the reader. Even
                    # a failure presenting this one could be after a committed read.
                    attempted = True
                    try:
                        text = _collect(desk, actor, delivery)
                    except (Problem, *EVIDENCE_ERRORS):
                        gap = True
                    if text is None:
                        break
                items.append(dict(kind="delivery", identity=delivery, version=state, state=state))
                if collect:
                    break
            if items or more or cursor or attempted:
                break
        if late():
            return _page("unavailable")
        if binding != _binding(desk, actor):
            return _page("ownership-changed")
        if late():
            return _page("unavailable")
    except (Problem, *EVIDENCE_ERRORS):
        return _page("unavailable")
    status = "unavailable" if gap and not items and not more else "partial" if gap or more else "complete"
    return _page(status, binding=binding, items=items, held=held, gap=gap, text=text, cursor=more,
                 fresh=not (cursor or recover or attempted))
