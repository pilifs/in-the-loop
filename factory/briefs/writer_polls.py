"""Durable ordinary queue wakes, fenced by the operator's arm/stop generation."""

from contextvars import ContextVar
import time

from factory.base import decided
from factory.briefs import planned_hold
from factory.landing.commit_writer import WriterError, key

SCOPE = "brief-queue"
ACTIVE_POLL = ContextVar("authorized_ordinary_poll", default=None)


def mode(ledger):
    latest = ledger.db.execute("""SELECT id FROM events WHERE kind IN ('OrdinaryPollObserved','WatcherAttentionRequested')
                               ORDER BY seq DESC LIMIT 1""").fetchone()
    progress = {"lastHandled": latest[0] if latest else None}
    current = ledger.selected("queue-mode/" + SCOPE)
    if not current["command"]:
        return {"authority": "watcher-only", "generation": 0, "scope": SCOPE, **progress}
    cmd = ledger.command(current["command"])
    return {**cmd["payload"], "generation": cmd["generation"], **progress}


def configure(authority, choice, *, scope=SCOPE):
    if choice not in ("armed", "watcher-only", "stopped") or scope != SCOPE:
        raise WriterError("unknown polling mode or queue")
    repo = authority.baseline()["repository"]
    with authority.lock(), authority.ledger() as ledger:
        prior = mode(ledger)
        if prior["authority"] == choice:
            return prior
        generation = prior["generation"] + 1
        cmd = ledger.issue(
            repo,
            key([repo, SCOPE, generation, choice]),
            "ConfigureQueue",
            "queue-mode/" + SCOPE,
            {"authority": choice, "scope": SCOPE},
            [],
            immediate=True,
            expected=prior["generation"],
        )
        with ledger.transaction():
            ledger.fact(
                repo,
                "QueueModeChanged",
                "queue/" + SCOPE,
                cmd["id"],
                {"authority": choice, "generation": generation, "scope": scope},
            )
        return mode(ledger)


def trigger(authority, run, member_generation, source, *, outcome="due", mode_generation=None):
    repo = authority.baseline()["repository"]
    with authority.ledger() as ledger:
        generation = mode(ledger)["generation"] if mode_generation is None else mode_generation
        return _trigger(ledger, repo, run, member_generation, source, outcome, generation)


def _trigger(ledger, repo, run, member_generation, source, outcome, generation):
    logical = key([repo, SCOPE, generation, run, member_generation, source])
    payload = {
        "run": run,
        "memberGeneration": member_generation,
        "source": source,
        "outcome": outcome,
        "modeGeneration": generation,
        "scope": SCOPE,
    }
    return ledger.issue(repo, logical, "OrdinaryPollDue", "queue-wake/" + SCOPE, payload, ["poll"], select=False)


def deliver(authority, event, *, poll=None, inspect=None):
    from factory.briefs import brief_queue
    import run_common

    repo, root = event["repository"], authority.root
    payload = event["payload"]
    with authority.ledger() as ledger:
        cmd = ledger.command(event["command"])
        if cmd["state"] in ("completed", "cancelled"):
            return cmd["answer"]
        selected = mode(ledger)
        state = (inspect or (lambda: brief_queue.read(root)))()
        reason, members = None, []
        if selected["generation"] != payload["modeGeneration"] or selected["authority"] == "stopped":
            reason = "stopped-or-superseded"
        elif payload["outcome"] not in ("due", "clean"):
            reason = payload["outcome"]
        elif planned_hold.held(state) and not planned_hold.goes_on(state, payload.get("run")):
            reason = "queue-held"
        elif payload.get("run"):
            members = [
                e
                for e in state.get("entries", [])
                if payload["run"] == e.get("name") or payload["run"] in (e.get("runs") or {}).values()
            ]
            if payload["memberGeneration"] is not None and not any(
                e.get("generation", 0) == payload["memberGeneration"] for e in members
            ):
                reason = "stale-member-generation"
        folder, about = decided.folder(root), payload.get("run") or SCOPE
        with decided.recording(folder, "queue/wake", about):
            decided.save(folder, "queue/wake", about,
                         {"command": cmd["id"], "asked": payload, "polling": selected, "hold": state.get("hold"),
                          "entries": [{k: e.get(k) for k in ("name", "generation", "runs")} for e in members]},
                         {"state": reason or ("authorized" if selected["authority"] == "armed" else "watcher-attention")})
        if reason or selected["authority"] != "armed":
            answer = {"state": reason or "watcher-attention", "mutations": 0, "source": payload["source"]}
            with ledger.transaction():
                if not reason or reason in ("permission-denied", "permission-no-verdict", "sign-in", "launch_unknown"):
                    ledger.fact(repo, "WatcherAttentionRequested", "watcher/" + SCOPE, cmd["id"], answer)
                ledger.answer(cmd["id"], "completed", answer)
            return answer
        with authority.lock():
            current = mode(ledger)
            if current["generation"] != selected["generation"] or current["authority"] != "armed":
                answer = {"state": "stopped-or-superseded", "mutations": 0, "source": payload["source"]}
                ledger.answer(cmd["id"], "completed", answer)
                return answer
            with ledger.transaction():
                ledger.fact(
                    repo,
                    "OrdinaryPollAuthorized",
                    "queue/" + SCOPE,
                    cmd["id"],
                    {"modeGeneration": current["generation"], "source": payload["source"]},
                )
        token = ACTIVE_POLL.set(selected["generation"])
        try:
            outcome = (poll or (lambda: brief_queue.cmd_next(root, False, wait=0)))()
        except (TimeoutError, run_common.Problem) as exc:
            raise WriterError("ordinary poll is waiting for the existing handover. " + str(exc)) from exc
        finally:
            ACTIVE_POLL.reset(token)
        if outcome.get("busy") is not None or outcome.get("handoverBusy"):
            raise WriterError("ordinary poll is waiting for the handover lock. This wake remains eligible")

        def identifiers(value):
            if isinstance(value, dict):
                value = list(value)
            if not isinstance(value, (list, tuple)):
                value = [value] if value else []
            return [item if isinstance(item, str) else key(item) for item in value]

        answer = {
            "state": "ordinary-poll",
            "source": payload["source"],
            "started": identifiers(outcome.get("startedRuns") or outcome.get("started"))
                       + [row["started"] for row in outcome.get("others", ()) if row.get("started")],
            "landed": identifiers(outcome.get("landed") or outcome.get("steps")),
        }
        with ledger.transaction():
            ledger.fact(repo, "OrdinaryPollObserved", "queue/" + SCOPE, cmd["id"], answer)
            ledger.answer(cmd["id"], "completed", answer)
        return answer


def due(authority, interval=30, now=None):
    now = time.time() if now is None else now
    with authority.ledger() as ledger:
        selected = mode(ledger)
    if selected["authority"] == "armed":
        return trigger(authority, None, None, "timer/" + str(int(now // interval)))
    return None


def from_end(authority, event, *, ledger=None):
    """Record a wake once. Only an armed generation ever needs a separate dispatcher."""
    if ledger is None:
        with authority.ledger() as db, db.transaction():
            return from_end(authority, event, ledger=db)
    repo = event["repository"]
    cmd = _trigger(ledger, repo, event["run"], event["memberGeneration"], event["id"],
                   event["outcome"], event["pollGeneration"])
    selected = mode(ledger)
    current = selected["generation"] == event["pollGeneration"]
    if cmd["state"] == "recorded" and (not current or selected["authority"] != "armed"):
        state = "stopped-or-superseded"
        if current and selected["authority"] == "watcher-only":
            state = "watcher-attention" if event["outcome"] == "clean" else event["outcome"]
        answer = {"state": state, "mutations": 0, "source": event["id"]}
        # An old unserved wake may already have a leased poll. Its worker still owns it.
        poll = key([repo, "OrdinaryPollDue", cmd["id"]])
        if ledger.cover(poll, "poll", answer):
            if state in ("watcher-attention", "sign-in", "permission-denied", "permission-no-verdict", "launch_unknown"):
                ledger.fact(repo, "WatcherAttentionRequested", "watcher/" + SCOPE, cmd["id"], answer)
            ledger.answer(cmd["id"], "completed", answer)
    receipt = {"wake": cmd["id"], "source": event["id"]}
    ledger.cover(event["id"], "wake-queue", receipt)
    return receipt
