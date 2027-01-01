"""Commands for interactive participants. Help and unrelated commands never open the journal."""
from datetime import datetime, timezone
from functools import wraps
import time

from . import dispatch  # noqa: F401  The other commands for interactive Pairs participants.
from .. import ROOT
from ..libs.problem import Problem
from .run import CHANGE, LATER, WRONG, Answer, Refused, command


def participant(call):
    @wraps(call)
    def invoke(*args, **kwargs):
        from engine.python import itl_work
        from factory.services.pairs import Pairs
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
    """List interactive pairs. Use pairs mailbox for your own assignment.

    Give a name for that seat's latest handoff and recent decisions on its advice. A handoff
    records evidence only. "stopped" gives the time of a declared stop without a return since.
    --wait SECONDS watches one name for a change up to five minutes. It also ends when
    a note waits for your own next checkpoint. None of this declares a boundary."""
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
                     f"{row['state']} {row.get('phase', '')} {revision}  held {row['held']}, inbox {row['inbox']}"
                     + (f"  stopped {datetime.fromtimestamp(row['stopped'] / 1000, timezone.utc):%Y-%m-%d %H:%M UTC}"
                        if "stopped" in row else ""))
        if name:
            lines.append("assignment " + row["assignment"])
            if row.get("revision"):
                lines.append("revision " + row["revision"])
            if row.get("base"):
                lines.append("base " + row["base"])
            if "report" in row:
                lines.extend("  | " + line for line in (row["report"] or
                             "The private report is missing or no longer matches its digest. Leave the handoff open.").splitlines())
            for action in row["decisions"]:
                lines.append(f"{action['topic']}  {action['decision']}  {action['advice']}")
    return Answer(lines if rows else [*lines, "No active assignment."], rows)


@command("pairs briefing", CHANGE)
def briefing(operation, fixture):
    """Maintain or read an isolated briefing rehearsal using invented data only.

    init NAME creates a private fixture. status NAME shows the base revision and cursors.
    record NAME accepts one advisor batch on stdin. observe NAME accepts one source batch.
    ingest NAME checks time again. rebuild NAME discards any uncommitted input and
    replays the committed register into a new epoch.
    read NAME only reads the last verified publication. Add --json for the exact v1 document.
    See factory/pair-briefing.md for the closed input formats. No real sources or requests."""
    import sys
    from factory.services import pair_briefing

    stream = sys.stdin.buffer if operation in ("record", "observe") else None
    result = pair_briefing.execute(operation, fixture, stream=stream)
    if result.get("state") == "interrupted":
        return Answer(["Interrupted write. Run ingest first. If this answer stays, repeat the exact input,",
                       "or rebuild to keep only committed entries."],
                      result, code=LATER)
    if "code" in result or "state" in result:
        return Answer(["Pairs briefing · " + (result.get("code") or result["state"])], result,
                      code=WRONG if result.get("state") == "invalid-input" else LATER)
    if operation == "read":
        lines = [f"Pairs briefing · {result['coverage']} · version {result['version']}"]
        if not result["subjects"]:
            lines.append("No verified roster.")
        for subject in result["subjects"]:
            name = " / ".join(s["name"] for s in subject["seats"]) or subject["type"]
            why = ", ".join(r["kind"] for r in subject["reasons"])
            lines.append(f"{name} · {subject['freshness']} · {subject['summary'] or why or 'Not reviewed'}")
        for item in result["items"]:
            lines.append(f"{item['area']} · {item['freshness']} · {item['title'] or 'details withheld'}")
        return Answer(lines, result)
    return Answer([f"Fixture · revision {result['revision']} · version {result['version']}",
                   *(f"{source} through {seq}" for source, seq in result["positions"].items())], result)


def held(notes):
    """Say that notes wait, never what they say. Only a check releases them."""
    return [f"notes waiting for you: {notes}. At your next real checkpoint use pairs mailbox checkpoint --id ID"] if notes else []


@command("pairs join", CHANGE)
@participant
def join(room, name, role, team, round_, *, replace=""):
    """Bind this session to the assigned role and reuse its own workspace.

    Roles are worker, reviewer, advisor, actions, log and watcher. Use the same TEAM and
    ROUND for both partners. Editors join from their private jj workspace. Only after
    the user confirms a session replacement, pass --replace with the exact assignment ID."""
    identity = room.join(name, role, team, round_, replace)
    return Answer([f"{name}  {team}/{round_}  assignment {identity}"], {"assignment": identity}, next="pairs mailbox")


@command("pairs leave", CHANGE)
@participant
def leave(room, recipient, topic, file, *, at="", rev=""):
    """Queue a private suggestion for the recipient's next eligible break.

    FILE contains UTF-8 prose. Reuse TOPIC to replace your outstanding suggestion.
    --at checkpoint is for workers and reviewers of your own round, handoff for those
    of related pairs, stop for anyone.
    Outside advice waits for a stop by default. --rev is the full relevant Git ID."""
    identity, point, repeated = room.leave(recipient, topic, file, at or None, rev or None)
    return Answer([f"{'already recorded' if repeated else 'held'}  {identity}  {recipient} at {point}"],
                  {"advice": identity, "earliest": point, "repeated": repeated})


def digest(items):
    lines = ["Review this advice at your discretion. Close anything already handled or no longer relevant."] if items else []
    for item in items:
        lines.append(f"{item['topic']}  {', '.join(item['senders'])}  {item['revision'] or ''}".rstrip())
        lines.extend("  " + identity for identity in item["ids"])
        lines.extend("  | " + line for line in (item["text"] or
                     "This note is missing or no longer matches its digest. Leave its IDs undecided.").splitlines())
    # Never shortened: asking for the rest with --full would declare another break and release what came since.
    return Answer(lines or ["No released advice."], items, whole=True)


@command("pairs check", CHANGE)
@participant
def check(room, point, *, id_=""):
    """Recover peer advice at a real break. Use pairs mailbox for ordinary checks.

    Use stop only after completing work. Start is the next authorized return after a
    stop. A repeated --id reuses the same cutoff. Read again with pairs inbox."""
    return digest(room.check(point, id_ or None))


@command("pairs inbox")
@participant
def inbox(room):
    """Read your released items again without declaring another boundary."""
    from ..libs.pairing import session
    from factory.services.dispatch_recipient import NO_SEAT
    if room.actor.get("kind") == "agent" and room.work.value(session(room.actor)) == (None, 0):
        raise Refused(NO_SEAT, LATER)
    answer = digest(room.inbox())
    answer.lines[:0] = held(room.waiting())
    return answer


@command("pairs receive", CHANGE)
@participant
def receive(room, point=None, *, id_: "NAME" = "", wait: "SECONDS" = 0, after: "PAGE" = ""):
    """Recover peer updates and advice without checking protected availability.

    No name is needed. --wait SECONDS watches up to 300 seconds without opening
    notes or declaring a break. For a real checkpoint, handoff or stop give
    the point and --id NAME. Use start only at an authorized return from a
    stop. Retry a break with its original point and ID. Use --after PAGE to
    continue released advice. --full and --json include exact report evidence.
    Signed dispatch is separate. See factory/pair-receive.md.
    """
    from factory.services import pair_receive
    data = pair_receive.receive(room, point, request=id_ or None, wait=wait, after=after)
    return receipt(data)


@command("pairs mailbox", CHANGE)
@participant
def mailbox(room, point=None, *, id_: "NAME" = "", wait: "SECONDS" = 0, after: "PAGE" = ""):
    """Check your assignment, advice and protected availability on join or return.

    --wait SECONDS observes both sources for up to 300 seconds without reading
    messages. Give checkpoint, handoff, stop or an authorized start with --id NAME
    only at a real break. Retry with the same point and ID. Continue open advice
    with --after PAGE on a plain check. Only the original conversation can collect
    directly with /usr/local/lib/itl-pairs/dispatch read --next. Recover lost output
    with read --next --recover. Reconcile progress before ack ID. See factory/mailbox.md.
    """
    from factory.services import pair_inbox
    data = pair_inbox.mailbox(room, point, request=id_ or None, wait=wait, after=after)
    return receipt(data, combined=True)


GAP_TEXT = {
    "assignment-unavailable": "I could not verify an active Pairs assignment for this session. Peer advice stays private.",
    "assignment-changed": "Ownership changed during this check. Discard the old page and leave that assignment alone.",
    "offers-changed": "Advice changed during this check. No decision was recorded.",
    "watch-deadline": "The mailbox watch ran out of time before it could verify a result.",
    "watch-interrupted": "The watch ended before a complete check. No break was declared.",
    "round-overflow": "Round history exceeds the mailbox limit. Leave reconciliation to the desk.",
    "round-binding": "The current round could not be matched to this session.",
    "round-unavailable": "The round or writer evidence could not be read. Do not infer a landing.",
    "round-incomplete": "Some round evidence is missing. Keep unfinished work open.",
    "advice-unavailable": "The advice journal could not be verified. Leave outstanding decisions open.",
    "note-unavailable": "A private note could not be verified. Leave it undecided and report the gap.",
    "worker-unconfirmed": "The round has no confirmed worker. Wait for the desk to reconcile ownership.",
    "reviewer-unconfirmed": "The round has no active reviewer or verified matching closed review.",
    "incomplete-handoff": "The handoff lacks a verified base, revision or report. The worker must complete it.",
    "retry-boundary": "The break was interrupted. Reuse its original ID.",
    "move": "A workspace move is pending. Keep this round open until it settles.",
    "binding": "The assignment and current owner could not be matched. Leave that seat's work alone.",
    "current-owner-report": "The current owner has not confirmed the previous session's report.",
    "queues": "The advice record and open offers disagree. Leave unresolved advice pending.",
    "writer-base-unknown": "The writer could not confirm the handoff base. Keep the review open.",
    "writer-unknown": "The writer could not confirm inclusion. Do not close the assignment.",
    "writer-conflict": "The writer recorded a conflict. The watcher needs to review the integration.",
    "merge-requests": "The merge queue could not be verified. Keep pending landings on hold.",
    "queue-receipts": "The assignment queue could not be verified. Leave existing requests pending.",
}


def receipt(data, *, combined=False):
    if combined:
        from factory.services.dispatch_recipient import NO_SEAT
        if data.get("explanation") == NO_SEAT:
            return Answer([NO_SEAT], data, code=LATER, whole=True)
    action = "mailbox" if combined else "receive"
    label = "Mailbox · " + data["coverage"] + " · " if combined else "Peer receive · "
    lines, details = [label + data["result"]], []
    if combined and data["result"] == "unavailable":
        lines = ["Mailbox · incomplete check"]
    if who := data["recipient"]:
        lines.append(f"{who['seat']}  {who['role']}  {who['team']}/{who['round']}")
        details.append(f"Assignment {who['assignment']} · owner generation {who['ownerGeneration']} · "
                       f"{who['workspace'] or 'support role'}")
    if merges := data.get("merges"):
        from factory.services.pair_merges import messages
        lines.append(f"Watcher · {merges['mode']} · {len(merges['requests'])} pending merge requests")
        lines.extend(messages(merges))
    if queue := data.get("queue"):
        lines.append(f"Assignment desk · {queue['selections']} pending selections · {queue['members']} members · "
                     f"{queue['undecided']} selections awaiting overlap review")
        if queue["selections"]:
            lines.append("Inspect the original receipts with /usr/local/lib/itl-pairs/dispatch queue-status --mailbox")
    if view := data["round"]:
        for partner in view["partners"]:
            p = partner["report"] or {}
            state = partner["state"] if partner["state"] != "unknown" else "current owner has no verified report"
            lines.append("  ".join(filter(None, [partner["seat"], state, p.get("phase"),
                                                 p.get("revision", "")[:12], partner["watch"]])))
            details.append(f"{partner['seat']} · assignment {partner['assignment']}")
            details.extend(f"  {name} {p[name]}" for name in ("id", "phase", "base", "revision") if name in p)
        if hand := view["handoff"]:
            state = view["review"]["state"]
            suffix = "" if state in ("unknown", "closed-match") else f" · review {state}"
            lines.append(f"Handoff {hand['phase']} · {hand['revision'][:12]}{suffix}")
            details.append(f"Report {hand['id']} · base {hand['base']} · revision {hand['revision']}")
        if view["summary"]:
            lines.append(view["summary"])
        if view["next"]:
            lines.append("Next report · " + ", ".join(view["next"]))
    if boundary := data["boundary"]:
        lines.append(f"Break {boundary['point']} · {boundary['request']} · cutoff {boundary.get('cutoff', 'unconfirmed')}")
        if "retry-boundary" in data["gaps"]:
            lines.append(f"Retry python3 factory pairs {action} {boundary['point']} --id {boundary['request']}")
    if data["checkpoint"]:
        lines.append(f"Checkpoint notes waiting for your next real break · {data['checkpoint']}")
    if data["gaps"]:
        for gap in data["gaps"]:
            if not gap.startswith("dispatch-"):
                lines.append(GAP_TEXT.get(gap, f"Could not verify {gap.replace('-', ' ')}. Leave that step open."))
    if combined:
        signed = data["dispatch"]
        if signed["status"] == "unavailable":
            lines.append(data.get("explanation") or
                         "The protected reader could not verify signed work. Keep existing obligations and report the gap once.")
        else:
            lines.append(f"Protected availability · {signed['status']} · {signed['available']} available · "
                         f"{signed['awaitingAck']} read and awaiting acknowledgment")
            if signed["held"]:
                lines.append("A delivery condition is pending.")
            if signed["status"] == "partial":
                lines.append("Only some deliveries could be verified. Collect any shown and leave the rest pending.")
        if data["collection"]:
            lines.extend(["Collect directly in the same conversation. Only the protected reader speaks for the sender.",
                          data["collection"]])
            if signed["awaitingAck"]:
                lines.append("Lost a read? Use /usr/local/lib/itl-pairs/dispatch read --next --recover. "
                             "Check prior progress before acknowledging each verified ID separately.")
    else:
        lines.append("This check covers peer advice only. The Pairs mailbox also checks for signed work.")
    if data["advice"]:
        lines.extend(digest(data["advice"]).lines)
    elif data["offers"]:
        lines.append(f"Released advice · {data['offers']} · use python3 factory pairs {action}")
    if data["after"]:
        lines.append(f"Continue with python3 factory pairs {action} --after " + data["after"])
    return Answer(lines, data, code=LATER if data["gaps"] else 0, whole=True, details=tuple(details))


@command("pairs decide", CHANGE)
@participant
def decide(room, advice, decision, *, reason="", rev="", until=""):
    """Record your decision on one offered suggestion.

    Use adopt, adapt, already-handled, stale, duplicate, decline or defer. Include
    --reason FILE or --rev FULL_SHA for evidence. Deferral needs a reason and
    --until handoff or stop. Keep the successor ID for its later offer. An exact
    retry returns the same link even if the successor has since been settled.
    This never executes the suggestion."""
    following = room.decide(advice, decision, reason or None, rev or None, until or None)
    lines = [f"{advice}  {decision}"]
    data = {"advice": advice, "decision": decision}
    if following:
        lines.append(f"Deferred advice · successor {following} · earliest {until}")
        data.update(successor=following, earliest=until)
    return Answer(lines, data)


@command("pairs withdraw", CHANGE)
@participant
def withdraw(room, advice):
    """Withdraw your own outstanding suggestion from circulation."""
    room.withdraw(advice)
    return Answer([f"withdrawn  {advice}"], {"withdrawn": advice})


def handoff_lines(room, identity):
    """Reporting succeeded already. A failed or superseded observation must never ask for a second write."""
    from factory.rules.review_continuity import summary
    from factory.services import pair_evidence, pair_review

    try:
        data = pair_review.read(room, identity)
        for row in data["rounds"]:
            for person in row["seats"]:
                report = person["progress"] or {}
                if (person["active"] and person["role"] == "worker" and report.get("state") == "handoff"
                        and report.get("id") == identity):
                    label = f"{row['team']}/{row['round']}  {report['revision'][:12]}"
                    return [label + "  " + summary(row, data["observedAt"]), "Details · python3 factory pairs desk --full"]
    except pair_evidence.UNREADABLE:
        pass
    return ["Handoff recorded. Check the current assignment and review with python3 factory pairs desk --full."]


@command("pairs status", CHANGE)
@participant
def status(room, state, phase, *, rev="", base="", report="", clear=False):
    """Report progress or hand off a phase at an exact revision.

    Use working, waiting, testing, blocked, incomplete, reviewed or handoff.
    A reviewer marks reviewed and the worker marks handoff with --base SHA,
    --rev SHA and --report FILE. Use full IDs and a short private report.
    For either role use blocked with --report for a required decision. Name
    the decision, who owns it, what it stops and what permits a return.
    Only a reviewer with a clean verdict on the worker's current handoff may
    add --clear to reviewed. This permits a direct fast-forward or clean replay in auto mode.
    Use waiting for a routine wait and incomplete for an unfinished check.
    Keep the reason in the report. Handoff shows the observed review gap."""
    identity = room.status(state, phase, rev or None, base or None, report or None, **({"clear": True} if clear else {}))
    lines = [f"{phase}  {state}  {identity}"]
    if state == "handoff":
        lines.extend(handoff_lines(room, identity))
    if state in ("reviewed", "handoff"):
        lines.append("Matching final reports send one merge request to the watcher. No landing is implied.")
    elif state == "blocked":
        lines.append("Record the decision, owner, effect and resume condition in the private report.")
    elif state == "incomplete":
        lines.append("Keep the reason for stopping and the remaining checks in the private report.")
    return Answer(lines, {"event": identity})


@command("pairs merge-mode", CHANGE)
@participant
def merge_mode(room, mode, *, watcher=""):
    """Set review (default) or auto --watcher NAME in the operator's terminal.

    Auto permits only a newly cleared fast-forward or clean replay. Switching back to review
    invalidates outstanding clearance. A replacement watcher starts in review.
    """
    from factory.services import pair_merges
    pair_merges.configure(room, mode, watcher)
    return Answer([f"Watcher merge mode · {mode}"], {"mode": mode})


@command("pairs merge-watch", CHANGE)
@participant
def merge_watch(room, *, wait: "SECONDS" = 0, reviewed: "REQUEST" = ""):
    """Watcher only. Fast-forward or replay one clean, cleared handoff in auto mode.

    --wait 1 to 300 watches for mailbox changes when nothing can run now.
    Repeat after each return. Review mode only reports unless the authorized
    watcher explicitly selects --reviewed REQUEST after checking both reports,
    the preview and all required decisions. A conflict stays manual. Never pushes.
    """
    from factory.services import pair_inbox, pair_merges
    from .changes import landing
    if not 0 <= wait <= 300:
        raise Problem("Use a wait between 0 and 300 seconds.")
    if reviewed and wait:
        raise Problem("Review one current request or watch for changes, separately.")
    try:
        answer = pair_merges.process(room, landing, reviewed=reviewed or None)
        if answer is not None:
            return answer
        mail = pair_inbox.mailbox(room, wait=wait)
        if wait and any(r["ready"] for r in mail.get("merges", {}).get("requests", [])):
            answer = pair_merges.process(room, landing)
            if answer is not None:
                return answer
        return receipt(mail, combined=True)
    except (KeyError, ValueError, TypeError, IndexError):
        raise Refused(GAP_TEXT["merge-requests"], LATER) from None


@command("pairs sync", CHANGE)
@participant
def sync(room, *, draft=False, partner="", rev=""):
    """Catch up in your assigned workspace after outstanding work has stopped.

    Move the clean working change onto the writer line. --draft opts into rebasing
    just your own unpublished draft. --partner NAME --rev SHA selects a partner's
    reported commit. An interrupted move is reconciled before another can start.
    The first sync of a round reports you as working."""
    from factory.services import pair_moves
    data = pair_moves.sync(room, draft=draft, partner=partner, revision=rev)
    room.begin()
    return Answer([f"{data['result']}  parent {data['parent']}"], data)


@command("pairs close", CHANGE)
@participant
def close(room):
    """End the current assignment after integration while retaining your workspace."""
    name = room.close()
    lines = [f"{name} closed"]
    close_reminder(room, lines)
    return Answer(lines, {"closed": name})


def close_reminder(room, lines):
    if room.actor.get("client") == "agy":
        from factory.services.dispatch_installation import COMMAND
        from factory.services.dispatch_recipient import reminder
        lines.append(reminder(COMMAND))


@command("pairs finish", CHANGE)
@participant
def finish(room, assignment, revision, *, apply=False):
    """Explain or finish your own landed assignment, keeping its last report.

    Use the exact assignment ID from pairs NAME and full handed-off Git ID.
    python3 factory pairs finish ASSIGNMENT REVISION
    checks the round, landing, indexed follow-up, stop, advice and clean workspace.
    A stopped answer names the first unmet check. For example, unresolved
    advice needs the ordinary check and decisions. Exit 3 leaves work to do.

    When instructed to finish, first stop anything using the files. Then run
    python3 factory pairs finish ASSIGNMENT REVISION --apply
    This syncs and closes your own ordinary seat. It never checks a boundary
    for you or grants approval. After interruption inspect the same pins first.
    """
    from factory.services.pair_finish import Finish
    data = Finish(room, assignment, revision).run(apply)
    lines = [f"{data['state']}  {revision}  workspace {data['workspace']}", data["message"]]
    if data.get("parent"):
        lines.append(f"Parent  {data['parent']}")
    if data.get("followUpCommits"):
        scope = "incoming revision only, indirect inclusion" if data["inclusion"] == "indirect" else "checked"
        lines.append(f"Follow-up ({scope})  {' '.join(data['followUpCommits'])}  pending {data['pending']}")
    if data.get("reconciled"):
        lines.append("Reconciled the previous move. No new move started.")
    if data["closed"] and apply:
        close_reminder(room, lines)
    return Answer(lines, data, code=LATER if data["state"] == "stopped" else 0)


@command("pairs desk")
def desk(*, landing_hold=False):
    """Show who can check an open pair concern and the evidence for it.

    Read declared progress, holding counts and writer receipts without joining,
    opening private reports, releasing advice or previewing a landing. --full
    adds history and reasons. Use pairs changes BEFORE AFTER with two private
    --json answers. Exit 3 means some required evidence is unavailable.
    --landing-hold groups verification behind a known external hold for this
    view only. It never sets a hold. Use pairs -- desk for a seat named desk."""
    from factory.services.pair_evidence import read
    return overview(read(ROOT, landing_hold=landing_hold))


def working(row, now_ms=None):
    from factory.rules.review_continuity import summary
    descriptions = []
    for seat in row["seats"]:
        progress = seat["progress"] or {}
        state = "closed" if seat["cleanup"] == "closed" else progress.get("state", "assigned")
        if state != "closed" and not seat["current"]:
            state = "last reported " + state
        details = [seat["seat"], state, progress.get("phase", ""), progress.get("revision", "")[:12]]
        descriptions.append(" ".join(filter(None, details)))
    text = (f"{row['team']}/{row['round']}  " + ", ".join(descriptions)
            + f"  review {row['review']['state']}  inclusion {row['integration']['state']}")
    return (text + "  " + summary(row, now_ms)).rstrip()


def evidence(row, now_ms=None):
    yield f"{row['team']}/{row['round']}  {row['subject']}  version {row['material']}"
    yield working(row, now_ms)
    result = row["integration"]
    if result["incoming"]:
        yield f"  {result['incoming']}  {result['state']}  {result['after']}  {result['descriptor']}".rstrip()
    if row["missing"]:
        yield "  Evidence still needed  " + ", ".join(row["missing"])
    for seat in row["seats"]:
        queue = seat["held"]
        held = "unknown" if queue is None else ", ".join(f"{v} {k}" for k, v in queue.items())
        yield (f"  {seat['seat']} ({seat['role']})  {seat['assignment']}  owner generation {seat['generation'] or '?'}"
               f"  cleanup {seat['cleanup']}  held {held}  inbox {seat['inbox'] if queue is not None else '?'}")
    for a in row["actions"]:
        yield f"  {a['owner'] or 'Unconfirmed owner'}  {a['reason']}  {a['next']}. Expires when {a['expires']}."
        if a["evidence"]:
            yield "    Evidence  " + " ".join(a["evidence"])
    names = {s["assignment"]: s["seat"] for s in row["seats"]}
    for e in row["history"]:
        fields = ("kind", "state", "phase", "point", "base", "revision", "advice", "boundary", "deferredFrom")
        yield f"  #{e['seq']}  {names[e['assignment']]}  {e['id']}  " + " ".join(e[k] for k in fields if k in e)


def step_text(row):
    from factory.rules.pairs import CHECKS
    why, members = row["reason"], row["members"]
    if why == "writer-paused":
        step = "Wait for the writer to resume before verification"
    elif why == "landing-hold":
        step = "Wait for the reported landing hold to clear before verification"
    else:
        step = CHECKS[why][0]
    if len(members) == 1 or why == "review":
        m = members[0]
        return "  ".join(filter(None, (m["round"], m["owner"] or "owner unknown", m["revision"][:12], step)))
    names = list(dict.fromkeys((m["team"], m["round"]) for m in members))
    rounds = ", ".join(name for _, name in names)
    unit = "round" if len(names) == 1 else "rounds"
    return f"{rounds}  {step} ({len(names)} {unit})"


def overview(data):
    cut, coverage, rounds = data["cut"], data["coverage"], data["rounds"]
    active = [r for r in rounds if not r["closed"]]
    gaps = coverage["gaps"]
    unknown = coverage["roster"] == "unknown"
    label = "roster unknown" if unknown else f"{len(active)} open  {len(rounds) - len(active)} closed"
    lines = [f"Pairs  {label}  ITL #{cut['seq'] if cut['seq'] is not None else '?'}"
             f"  line {(cut['line'] or '?')[:12]}  --full for evidence"]
    if gaps:
        lines.append("Partial evidence  " + ", ".join(gaps))
    returns = [a for r in rounds for a in r["actions"] if a["reason"] == "check-return"]
    if returns:
        first = returns[0]
        count = len(first["evidence"]) - 1
        other = "stop" if len(returns) == 2 else "stops"
        extra = f" (+{len(returns) - 1} other {other})" if len(returns) > 1 else ""
        noun = "note" if count == 1 else "notes"
        lines.append(f"Needs you  {first['owner']} checked stop. {count} checkpoint {noun} held since. "
                     f"Confirm whether a return is needed.{extra}")
    else:
        lines.append("Needs you  No decision established by the available pair evidence.")
    for i, row in enumerate(active[:5]):
        lines.append(("Working  " if not i else "         ") + working(row, data["observedAt"]))
    if not active:
        lines.append("Working  " + ("The roster could not be verified. Do not treat missing pairs as idle." if unknown
                                    else "No active assignments."))
    if len(active) > 5:
        extra = len(active) - 5
        lines.append(f"         {extra} more {'round' if extra == 1 else 'rounds'} with --full")
    lines.append("Ready to land  None established. Reports alone cannot establish readiness.")
    coming = data["comingUp"]
    steps = [step_text(row) for row in coming["rows"]]
    if not steps:
        steps.append("Keep affected work pending until the missing evidence is available." if gaps
                     else "No immediate check." if active else "Check again at the next assignment.")
    limit = len(steps) - coming["hidden"]
    for i, step in enumerate(steps[:limit]):
        lines.append(("Coming up  " if not i else "           ") + step)
    if extra := coming["hidden"]:
        lines.append(f"           {extra} more {'check' if extra == 1 else 'checks'} with --full")
    lines.append("Watcher questions  Merge requests appear in the assigned watcher's mailbox. Other holds stay with their own queues.")
    when = datetime.fromtimestamp(data["observedAt"] / 1000, timezone.utc)
    details = [f"Observed {when:%Y-%m-%d %H:%M:%S UTC}  ITL {cut['head']}  writer {cut['writerJournal']}",
               "Client availability, required reviewers, tests and approval are outside this view."]
    if coming["hidden"]:
        details.extend(["More checks", *steps[limit:]])
    for row in rounds:
        details.extend(evidence(row, data["observedAt"]))
    return Answer(lines, data, code=LATER if gaps else 0, details=tuple(details))


@command("pairs changes")
def changes(first: "BEFORE", second: "AFTER"):
    """Compare two saved private Pairs desk answers without opening live sources.

    Save each pairs desk --json with umask 077. Supply the two owner-only
    regular files in reading order, up to 16 MiB each. For example, run
    python3 factory pairs changes before.json after.json --full
    Use --json for both cutoffs, groups and all individual check identities.
    Only a recorded close counts as closure. Exit 3 flags partial or unordered
    evidence. Invalid or incompatible files exit 2. Nothing grants approval.
    """
    from factory.services.desk_changes import read
    try:
        data = read(first, second)
    except Problem as exc:
        raise Refused(str(exc), WRONG) from None
    return change_lines(data)


def change_lines(data):
    counts, before, after = data["counts"], data["before"], data["after"]
    lines = [f"Desk changes  {counts.get('new', 0)} new  {counts.get('changed', 0)} changed  "
             f"{counts.get('still-open', 0)} unchanged open checks  {counts.get('unverified', 0)} unverified",
             f"Checks on newly closed seats  {counts.get('closed', 0)}  "
             f"no longer observed  {counts.get('no-longer-observed', 0)}  (absence proves no closure)"]
    details, highlights, other = [], [], []
    if data["lostCoverage"]:
        lines.append(f"Missing earlier rounds or seats  {len(data['lostCoverage'])}. Check prior obligations.")
    if data["clearedGaps"]:
        lines.append("Gaps cleared  " + ", ".join(data["clearedGaps"]))
    for label, view in (("Before", before), ("After", after)):
        cut = view["cut"]
        if view["gaps"] or view["landingWait"] or view["roster"] == "unknown":
            gaps = ", ".join(view["gaps"]) or view["roster"]
            lines.append(f"{label}  {gaps}  {view['landingWait'] or ''}".rstrip())
        details.append(f"{label}  {cut['repository']}  #{cut['seq']}  {cut['head']}  "
                       f"line {cut['line']}  journal {cut['writerJournal']}  control {cut['writerControl']}")
    order = data["workOrder"]
    if order not in ("same", "higher-sequence"):
        lines.append(f"Work  {order}. Read as supplied, with no forward progress established.")
    details.append(f"Work  {order}  writer  {data['writerOrder']}. Independent positions cannot prove ancestry.")
    for r in data["rounds"]:
        row = r["after"] or r["before"]
        tag = f"{row['team']}/{row['round']}"
        for s in r["seats"]:
            if s["status"] in ("owner-changed", "binding-changed", "closed", "not-observed"):
                person = row["seats"].get(s["assignment"]) or r["before"]["seats"][s["assignment"]]
                highlights.append(f"{tag}  {person['seat']}  {s['status']}")
        if r["status"] != "unchanged":
            other.append(f"{tag}  round {r['status']}  review {row['review']}  inclusion {row['integration']}")
        details.append(f"{tag}  {r['status']}  {r['subject']}")
        for label in ("before", "after"):
            if value := r[label]:
                details.append(f"  {label}  version {value['material']}  review {value['review']}  "
                               f"inclusion {value['integration']}  {value['revision']}")
                for p in value["seats"].values():
                    details.append(f"    {p['seat']}  {p['role']}  {p['assignment']}  owner generation "
                                   f"{p['generation']}  active generation {p['activeGeneration']}  {p['cleanup']}")
    for change in data["groups"]:
        group = change["after"] or change["before"]
        if len(group["members"]) > 1 or change["subject"] == group["reason"]:
            highlights.append(f"Group {group['reason']}  +{len(change['added'])}  -{len(change['removed'])}")
        details.append(f"Group {change['subject']}  added {' '.join(change['added'])}  removed {' '.join(change['removed'])}")
    checks = []
    for a in data["actions"]:
        value = a["after"] or a["before"]
        owner = value["owner"] or "unassigned"
        label = f"{a['status']}  {value['team']}/{value['round']}  {owner}  {value['reason']}"
        if a["status"] != "still-open":
            (checks if a["after"] or a["status"] == "unverified" else other).append(label)
        details.append(f"{label}  subject {a['subject']}  assignment {value['assignment']}")
        for side in ("before", "after"):
            if item := a[side]:
                details.append(f"  {side}  {item['reason']}  owner generation {item['generation']}  "
                               f"version {item['material']}  group {item.get('group', '-')}")
    important = checks[:4] + highlights + checks[4:] + other
    lines.extend(important[:6])
    if len(important) > 6:
        lines.append(f"{len(important) - 6} more changes with --full")
    lines.append("Saved observations only. Confirm current evidence before acting.")
    return Answer(lines, data, code=LATER if data["partial"] else 0, details=tuple(details))


@command("pairs updates")
def updates(name=None, *, wait: "SECONDS" = 0, also: "NAME" = ()):
    """Show one current work update per open editor round or for exact seats.

    At a natural break, try python3 factory pairs updates Cedar --also Oak Elm --wait 120
    Supply up to eight distinct case-sensitive names, 32 entries including repeats.
    One board read covers all names about every 15 seconds for up to 300 seconds.
    The wait follows the original assignments only. A timeout means no qualifying
    change was observed. Read the result even on exit 0. Exit 3 means check the
    evidence. Use --full for ranges and positions or --json for all seat changes.
    Use pairs -- updates for the participant named updates. No advice is released."""
    from ..libs.pairing import word
    from factory.services.pair_updates import watch

    if not 0 <= wait <= 300 or ((wait or also) and not name):
        raise Refused("give a first name with --wait or --also and wait from 0 to 300 seconds", WRONG)
    if name is not None:
        if len(also) >= 32 or len({name, *also}) > 8:
            raise Refused("give at most 8 distinct seat names and 32 entries including repeats", WRONG)
        try:
            for seat in (name, *also):
                word(seat, "seat")
        except Problem as error:
            raise Refused(str(error), WRONG) from None
    return update_lines(watch(ROOT, name, wait, also=also))


def update_lines(data):
    when = datetime.fromtimestamp(data["observedAt"] / 1000, timezone.utc)
    cut, rows, gaps = data["cut"], data["updates"], data["problems"]
    scope = data.get("scope", {})
    names = []
    for name, item in scope.items():
        origin = item["initial"]
        current = item["current"]
        detail = f" {origin['team']}/{origin['round']}" if origin and not current else ""
        if current and current["current"]:
            detail = f" {current['state']}"
        names.append(f"{name} ({item['status']}{detail})")
    selected = ["Selected  " + "  ".join(names)] if scope else []
    if rows is None:
        return Answer([f"Factory updates unavailable  {when:%Y-%m-%d %H:%M:%S UTC}  {', '.join(gaps)}",
                       *selected, "No conclusion about open work or inclusion."], data, code=LATER)
    lines = [f"Factory updates  {when:%Y-%m-%d %H:%M:%S UTC}  ITL #{cut['seq']}",
             "Observations only. Existing instructions still govern."]
    if gaps:
        lines.append(f"Partial evidence  {', '.join(gaps)}. Inclusion cannot be confirmed.")
    if reason := data.get("wait"):
        lines.append(f"Wait ended ({reason}). Exit status alone does not establish inclusion.")
        if scope and reason == "timeout":
            lines.append("No qualifying change observed between readings.")
    lines.extend(selected)
    if not rows:
        lines.append("No matching open editor assignment at this check.")
    details = [f"Work head  {cut['head']}", f"Writer line  {cut['line'] or 'unknown'}",
               f"Writer journal  {cut['writerJournal'] or 'unknown'}  control  {cut['writerControl'] or 'none'}"]
    for name, item in scope.items():
        if p := item["initial"]:
            details.append(f"{name}  original {p['team']}/{p['round']}  {p['assignment']}  "
                           f"owner generation {p['generation']}  active generation {p['activeGeneration']}")
    for row in rows:
        group = f"{row['team']}/{row['round']}"
        seats = [*row["open"], *(f"{s} (unconfirmed)" for s in row["uncertain"])]
        if scope:
            reasons = [*row["reasons"]]
            for change in row["seatChanges"]:
                reasons.append(f"{change['seat']} {' '.join(change['reasons'])}")
            if reasons:
                group += f"  [{', '.join(reasons)}]"
            for p in row["editors"]:
                details.append(f"{p['seat']}  {p['role']}  {p['state']}  {p['assignment']}  "
                               f"owner generation {p['generation']}  active generation {p['activeGeneration']}")
        lines.append(f"{group}  {', '.join(seats)}  {row['message']}")
        if earlier := row.get("earlierHandoff"):
            details.append(f"{group}  earlier handoff by {earlier['seat']}  {earlier['revision']}  {earlier['integration']}")
        if handoff := row["handoff"]:
            details.append(f"{group}  {handoff['phase']}  {handoff['base'] or '?'}..{handoff['revision']}"
                           f"  review {row['review']}  inclusion {row['integration'] or 'unverified'}")
            details.extend(f"  Other reported review base  {base}" for base in row["otherReviewBases"])
    # All non-row lines precede the list, so the standard overflow count counts whole rounds.
    partial = gaps or any(r["kind"] == "check" for r in rows) or any(p["status"] == "ambiguous" for p in scope.values())
    return Answer(lines, data, code=LATER if partial else 0, details=tuple(details))
