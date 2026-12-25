"""Commands for interactive participants. Help and unrelated commands never open the journal."""
from functools import wraps
import time

from .. import ROOT
from ..base.problem import Problem
from ..run import CHANGE, LATER, Answer, Refused, command


def participant(call):
    @wraps(call)
    def invoke(*args, **kwargs):
        from engine.python import itl_work
        from ..services.pairs import Pairs
        try:
            return call(Pairs(ROOT), *args, **kwargs)
        except (itl_work.WorkError, OSError, UnicodeError) as exc:
            raise Refused(f"pair operation incomplete ({exc}). Check ITL and the assignment before retrying.", LATER) from None
    # The command reader supplies only user arguments.
    import inspect
    signature = inspect.signature(call)
    invoke.__signature__ = signature.replace(parameters=list(signature.parameters.values())[1:])
    return invoke


@command("pairs", group=True)
@participant
def board(room, name=None, *, wait=0):
    """List interactive pairs. See pairs --help for feedback and workspace commands.

    Give a name for that seat's latest handoff and recent decisions on its advice. A handoff
    records evidence only. --wait SECONDS watches one name for a change up to five
    minutes. It also ends when a note waits for your own next checkpoint. None of this
    declares a boundary."""
    if wait < 0 or wait > 300 or (wait and not name):
        raise Problem("give one name and wait from 0 to 300 seconds")
    end = time.monotonic() + wait
    rows = room.board(name)
    while wait and not room.waiting() and (remaining := end - time.monotonic()) > 0:
        time.sleep(min(15, remaining))
        updated = room.board(name)
        if rows != updated:
            rows = updated
            break
    lines = held(room.waiting()) if wait else []
    for row in rows:
        revision = row.get("revision", "")[:12]
        lines.append(f"{row['seat']}  {row['role']}  {row['team']}/{row['round']}  {row.get('workspace', 'read-only')}  "
                     f"{row['state']} {row.get('phase', '')} {revision}  held {row['held']}, inbox {row['inbox']}")
        if name:
            lines.append("assignment " + row["assignment"])
            if row.get("revision"):
                lines.append("revision " + row["revision"])
            if row.get("base"):
                lines.append("base " + row["base"])
            if "report" in row:
                lines.extend("  | " + line for line in (row["report"] or "report unavailable or changed").splitlines())
            for action in row["decisions"]:
                lines.append(f"{action['topic']}  {action['decision']}  {action['advice']}")
    return Answer(lines if rows else [*lines, "No active assignment."], rows)


def held(notes):
    """Say that notes wait, never what they say. Only a check releases them."""
    return [f"notes waiting for you: {notes}. At your next break run pairs check checkpoint"] if notes else []


@command("pairs join", CHANGE)
@participant
def join(room, name, role, team, round_, *, replace=""):
    """Bind this session to the assigned role and reuse its own workspace.

    Roles are worker, reviewer, advisor, actions, log and watcher. Use the same TEAM and
    ROUND for both partners. Editors join from their private jj workspace. Only after
    the user confirms a session replacement, pass --replace with the exact assignment ID."""
    identity = room.join(name, role, team, round_, replace)
    return Answer([f"{name}  {team}/{round_}  assignment {identity}"], {"assignment": identity})


@command("pairs leave", CHANGE)
@participant
def leave(room, recipient, topic, file, *, at="", rev=""):
    """Queue a private suggestion for the recipient's next eligible break.

    FILE contains UTF-8 prose. Reuse TOPIC to replace your outstanding suggestion.
    --at checkpoint is for partners, handoff for related pairs, stop for anyone.
    Outside advice waits for a stop by default. --rev is the full relevant Git ID."""
    identity, point, repeated = room.leave(recipient, topic, file, at or None, rev or None)
    return Answer([f"{'already recorded' if repeated else 'held'}  {identity}  {recipient} at {point}"],
                  {"advice": identity, "earliest": point, "repeated": repeated})


def digest(items):
    lines = ["Review this advice at your discretion. Close anything already handled or no longer relevant."] if items else []
    for item in items:
        lines.append(f"{item['topic']}  {', '.join(item['senders'])}  {item['revision'] or ''}".rstrip())
        lines.extend("  " + identity for identity in item["ids"])
        lines.extend("  | " + line for line in (item["text"] or "private note unavailable or changed").splitlines())
    # Never shortened: asking for the rest with --full would declare another break and release what came since.
    return Answer(lines or ["No released advice."], items, whole=True)


@command("pairs check", CHANGE)
@participant
def check(room, point, *, id_=""):
    """Collect advice at your own checkpoint, handoff, stop or fresh start.

    Use stop only after completing work. Start is the next authorized return after a
    stop. A repeated --id reuses the same cutoff. Read again with pairs inbox."""
    return digest(room.check(point, id_ or None))


@command("pairs inbox")
@participant
def inbox(room):
    """Read your released items again without declaring another boundary."""
    answer = digest(room.inbox())
    answer.lines[:0] = held(room.waiting())
    return answer


@command("pairs decide", CHANGE)
@participant
def decide(room, advice, decision, *, reason="", rev="", until=""):
    """Record your decision on one offered suggestion.

    Use adopt, adapt, already-handled, stale, duplicate, decline or defer. Include
    --reason FILE or --rev FULL_SHA for evidence. Deferral needs a reason and
    --until handoff or stop. This never executes the suggestion."""
    room.decide(advice, decision, reason or None, rev or None, until or None)
    return Answer([f"{advice}  {decision}"], {"advice": advice, "decision": decision})


@command("pairs withdraw", CHANGE)
@participant
def withdraw(room, advice):
    """Withdraw your own outstanding suggestion from circulation."""
    room.withdraw(advice)
    return Answer([f"withdrawn  {advice}"], {"withdrawn": advice})


@command("pairs status", CHANGE)
@participant
def status(room, state, phase, *, rev="", base="", report=""):
    """Report progress or hand off a phase at an exact revision.

    Use working, waiting, testing, blocked, incomplete, reviewed or handoff.
    A reviewer marks reviewed and the worker marks handoff with --base SHA,
    --rev SHA and --report FILE. Use full IDs and a short private report."""
    identity = room.status(state, phase, rev or None, base or None, report or None)
    return Answer([f"{phase}  {state}  {identity}"], {"event": identity})


@command("pairs sync", CHANGE)
@participant
def sync(room, *, draft=False, partner="", rev=""):
    """Catch up in your assigned workspace after outstanding work has stopped.

    Move the clean working change onto the writer line. --draft opts into rebasing
    just your own unpublished draft. --partner NAME --rev SHA selects a partner's
    reported commit. An interrupted move is reconciled before another can start."""
    from ..services import pair_moves
    data = pair_moves.sync(room, draft=draft, partner=partner, revision=rev)
    return Answer([f"{data['result']}  parent {data['parent']}"], data)


@command("pairs close", CHANGE)
@participant
def close(room):
    """End the current assignment after integration while retaining your workspace."""
    name = room.close()
    return Answer([f"{name} closed"], {"closed": name})
