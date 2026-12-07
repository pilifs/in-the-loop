"""Proving sessions: one long session that takes the proof (domain) work of several cases in turn.

Until 2026-12-06 every phase of a case started a session of its own. Most proof successes had come from long
sessions (the 20-pull-request study ran in one, the concurrency library's legs continue one), and both of that
night's provider filter stops were sessions a few minutes old that held nothing but one case (VF-122). A round's
member may therefore name the session its domain phase works in (`settings.domain.session`, rounds.py):

  - `fresh`: a session of its own, as before, and the default;
  - `family`: the proving session of the member's family for the phase's client, one a client (`FAMILY/CLIENT`),
    which starts knowing nothing;
  - `parent-fork`: that same session, started as a **fork of the parent brief's own session, compacted before its
    first case** (since 2026-12-06, below);
  - `KEY`: a proving session by its key, so that a later family can go on in one that was kept.

A proving session lives in one jj workspace of its own (a session is continued where its client keeps it), and
has one turn at a time: a case's domain run is a turn of it, started when no other case's domain phase is open in
it (started and neither landed nor checkpointed while waiting for jobs). A case whose session is busy waits, and holds nobody up; the cases that wait are the
session's inbox, in the queue's order. Each turn is the case's own run, with the case's own workspace marker (the
start replaces the marker of the turn before: single_run.claim_workspace), record, landing and cost, so a round's
seal and receipts read as they did. A case that shares a session is labelled `assisted`: the session knows the
cases before it. A case under a view that asks to narrow its checkout (`narrow: true`), and a `blind` case, share none:
one checkout cannot be narrowed to one case's view for a session that has read the others'. (A case of a forked
session under a view that asks to narrow keeps the session, and the view is what is not applied: below.)

A turn is open wherever its case is: one that was set aside in the dead-letter list with its domain phase started
and not landed still has the turn, since its work is in the session's workspace and it may return (`release`, or
the re-check after a landing). The cases behind it wait, and say so. A turn that will never land is not open: its
case was removed, is held by policy, or was sealed with its round while set aside (`left`). Its work stays where it
is, so the key's next turn starts a new session in a fresh workspace (the next generation of the key's workspace):
nothing of an unlanded turn is under the case that follows it.

A provider's flag ends a session for good (VF-046: a flagged session is not continued, and neither is a fork of
it). When a case of a proving session is held by that policy (`brief_queue.py hold NAME --policy
provider-filter-stop`), the session is closed here with its workspace, and the next case that names its key starts
a new session, in a fresh workspace, with nothing of the flagged history: what it needs is in the case's own
records, as for any fresh case session. The stopped case itself stays held, and is neither retried nor rerouted.

**A forked proving session** (`settings.domain.session: parent-fork`; the user, 2026-12-06: the pattern "has worked
really well for us in the past and is much better than starting from a fresh context window"). The key's first turn
starts as a copy of the session the parent brief's last leg ran in, made on the parent's own client and compacted
before the turn's first text (single_run.py start --fork ID --compact-first). The parent's session is never written
by a case: it is what persists, and the fork is thrown away at the end of its life (`settings.domain.forkLife`):

  - `round` (the default): each round forks the parent afresh at its first case, so that the fork carries the
    parent's review of the round before. The round's cases share it in turn, and it is closed when the round seals
    (`round_sealed`), or when a case of another round takes the turn (`renew`);
  - `brief`: one fork serves all the brief's rounds, and is closed when the parent ends (`parent_ended`).

The cases follow the parent's client (round_handoff.member_settings): a fork can only be made on it. `source` says
how a turn that finds no session starts: as a fork of the parent's session; or fresh, with the reason on record, when
the parent has no domain session yet, when its session is flagged (VF-046: a flagged session is not forked, and
`flag_of` knows every session a policy hold named), or when no copy of it can be made on this machine. A fork the
provider flags is closed as any proving session is, and the next round forks the parent again, which a case's flag
does not touch. Every session a key has had is kept in its record (`sessions`: how it began, what it was forked
from, its life, its rounds and turns, how it ended), which the family's record of past forks is written from
(fork_record.py), and each case's membership says which life it ran under (`member.fork`).

A case of a forked session works in the session's whole checkout even under a view that asks to narrow: the user
decided the fork wins. Its entry says the view was not applied and why, and keeps the view's named assets.

Not built: delivering a case to a session while a turn of it is under way, and a session that takes several cases in
one turn or chooses their order (ARCHITECTURE.md, What is not built yet). Standard library and dead_letter.py
(itself standard library only).
"""
from __future__ import annotations

import queue_state

import hashlib

import dead_letter
import rounds

HISTORY = 60   # how many turns a session's record keeps (each case's run has its own record of every one)
PREFIX = "proof-line-proving-"


def key_of(entry: dict) -> str | None:
    """The proving session a case's domain phase works in, or None for a session of its own."""
    return (entry.get("member") or {}).get("proving")


def open_cases(entry: dict) -> int:
    """How many PRs this owner may have unfinished. Zero for the ordinary single-case protocol."""
    settings = (entry.get("member") or {}).get("settings") or {}
    return int(settings.get("domain", {}).get("openCases", 0))


def forks(entry: dict) -> dict | None:
    """For a case of a forked family session: its fork's life and, once its turn has started, what it was forked
    from or why it began fresh ({"life", "of", "session", "at"} or {"life", "fresh"}). None for any other case."""
    return (entry.get("member") or {}).get("fork")


def record(data: dict) -> dict:
    return queue_state.proving_sessions(data)


FLAGGED = "flaggedSessions"


def flag_session(data: dict, session: str | None, *, entry: str, why: str, at: str) -> None:
    """A provider flagged SESSION while it worked ENTRY (a policy hold says so): it is neither continued nor forked."""
    if session:
        queue_state.flagged_sessions(data).setdefault(session, {"entry": entry, "at": at, "why": why})


def flag_of(data: dict, session: str | None) -> dict | None:
    """Why SESSION is flagged ({"entry", "at", "why"}), or None: a session a policy hold named, of whatever entry and
    phase, and every proving session that was closed for a flag."""
    if not session:
        return None
    if session in (data.get(FLAGGED) or {}):
        return dict(data[FLAGGED][session])
    for rec in (data.get("proving") or {}).values():
        for flag in rec.get("flags") or []:
            if flag.get("session") == session:
                return {k: flag.get(k) for k in ("entry", "at", "why")}
    # An entry that was held by policy before the queue kept the list above (2026-12-06): the session its stopped run
    # worked in, as the queue's record of sessions has it (session_record.py). Nothing but the queue's file is read.
    worked = {row.get("run") for row in ((data.get("sessions") or {}).get(session) or {}).get("worked") or []}
    for entry in dead_letter.everywhere(data) if worked else ():
        mark = entry.get(dead_letter.LIST) or {}
        blocker = mark.get("blocker") or {}
        stopped = blocker.get("run") or (entry.get("runs") or {}).get(blocker.get("stage"))   # a hold from the queue names no run
        if blocker.get("kind") == "policy" and stopped in worked:
            return {"entry": entry["name"], "at": mark.get("since"), "why": blocker.get("why")}
    return None


def known(data: dict, key: str) -> dict:
    """A session's record as it stands, for a reader: nothing is added to the queue's file by looking."""
    return (data.get("proving") or {}).get(key) or {}


def is_workspace(name: str | None) -> bool:
    """Whether NAME is a proving session's workspace: one that takes a case a turn (single_run.claim_workspace)."""
    return bool(name) and name.startswith(PREFIX)


def workspace(key: str, generation: int = 0) -> str:
    """A jj workspace a proving session lives in: one for the key at a time, named as a case's phase workspace is, so
    that a landing from it is held to a phase's rules (landing.py reads the name). GENERATION counts the workspaces
    the key has left behind: one that holds a turn nobody will land is never given to the next case."""
    base = PREFIX + hashlib.sha256(key.encode()).hexdigest()[:12]
    return base if not generation else f"{base}-g{generation}"


def workspace_of(data: dict, key: str) -> str:
    """The workspace the key's next turn works in."""
    return workspace(key, known(data, key).get("generation") or 0)


def _turn_open(entry: dict) -> bool:
    done = entry.get("done") or []
    return "domain-start" in done and "domain-land" not in done


def left(data: dict, entry: dict) -> str | None:
    """Why ENTRY, whose domain phase is started and not landed, will never land it, or None while it may: it was
    taken off the queue, it is held by policy (neither retried nor rerouted), or its round was sealed with it set
    aside (dead_letter.closed_with_round: nothing returns it)."""
    if entry.get("state") in ("done", "removed"):
        return "it was taken off the queue" if entry.get("state") == "removed" else "its entry was closed"
    mark = entry.get(dead_letter.LIST)
    if not mark:
        return None
    if (mark.get("blocker") or {}).get("kind") == "policy":
        return "it is held by policy"
    closed = dead_letter.closed_with_round(data, entry)
    if closed:
        return f"round {closed['round']} of {closed['parent']} was sealed with it set aside"
    return None


def open_turn(data: dict, key: str, but: dict | None = None) -> dict | None:
    """The case whose domain phase is open in the session KEY (started, not landed), other than BUT, or None: the
    session is at work for it, its turn has ended and its landing is due, or it was set aside with its turn's work
    in the session's workspace and may still return. Either way no other turn begins. A turn that will never land
    (`left`) is not open."""
    for entry in dead_letter.everywhere(data):
        if entry is but or key_of(entry) != key or entry.get("jobCheckpoint") or not _turn_open(entry) or left(data, entry):
            continue
        return entry
    return None


def inbox(data: dict, key: str, steps_due) -> list[str]:
    """The cases that wait for a turn of the session KEY, in the queue's order. STEPS_DUE gives an entry's next step."""
    return [e["name"] for e in data.get("entries") or [] if key_of(e) == key and e.get("state") not in ("done", "removed")
            and steps_due(e) == "domain-start"]


def busy(data: dict, entry: dict, waiting: set[str] | None = None) -> str | None:
    """Why ENTRY's domain phase does not start now, or None: another case has the turn of its proving session."""
    key = key_of(entry)
    if not key:
        return None
    limit = open_cases(entry)
    occupied = [e for e in dead_letter.everywhere(data)
                if key_of(e) == key and _turn_open(e) and not left(data, e)]
    other = next((e for e in occupied if e is not entry and not e.get("jobCheckpoint")), None)
    # A checkpointed case keeps its place, its session and its round. Never resume a closed
    # session, even if a different one has since taken the same key.
    checkpoint = entry.get("jobCheckpoint")
    if limit and _turn_open(entry):
        expected = (checkpoint or forks(entry) or {}).get("session")
        if expected and (expected != session_for(data, key) or flag_of(data, expected)):
            return "the proving session that owns this PR is closed"
        if checkpoint and left_behind(data, key):
            return "the proving workspace holds another abandoned turn; its checkpointed PR needs attention"
    for e in occupied:
        if e is entry:
            continue
        if e.get("jobCheckpoint") and (not limit or e["member"].get("parent") != entry["member"].get("parent")):
            return "another PR owns a checkpoint in this proving session"
        if limit and not _turn_open(entry):
            domain = entry["member"]["settings"]["domain"]
            previous = ((e["member"].get("settings") or {}).get("domain") or {})
            if e.get("jobCheckpoint") and previous.get("model") != domain.get("model"):
                return "the checkpointed PR owns this model session"
            clash = rounds.overlap((e.get("work") or {}).get("writes") or [], (entry.get("work") or {}).get("writes") or [])
            if clash:
                return f"the open PR {e['name']} still owns the shared write to {clash[0][0]}"
    if limit and not _turn_open(entry) and len(occupied) >= limit:
        return f"proving session {key} has {len(occupied)} open cases (limit {limit})"
    if other is None:
        return None
    if (limit == open_cases(other) == 2 and session_for(data, key) and not other.get(dead_letter.LIST)
            and entry["member"].get("parent") == other["member"].get("parent")
            and entry["member"]["settings"]["domain"].get("model") == other["member"]["settings"]["domain"].get("model")
            and (other["name"] in waiting if waiting is not None else bool(other.get("waiting")))):
        return None  # the dispatcher must land the other run's committed progress before switching
    mark = other.get(dead_letter.LIST)
    if mark:
        why = (mark.get("blocker") or {}).get("why") or "set aside in the dead-letter list"
        return (f"waits in the inbox of the proving session {key}: the turn of {other['name']} has not landed, and {other['name']} "
                f"is set aside ({why}), with its work in the session's workspace. `brief_queue.py release {other['name']}` "
                f"returns it; `remove`, or `hold {other['name']} --policy provider-filter-stop` after a filter stop, gives "
                f"the session's next case a new session in a fresh workspace")
    return (f"waits in the inbox of the proving session {key}: {other['name']} has its turn "
            f"({(other.get('runs') or {}).get('domain')}), and a session has one turn at a time")


def session_for(data: dict, key: str) -> str | None:
    """The session a turn of KEY continues, or None when it starts one: the first turn, or the first after the
    session before was closed (a flag, a turn left unlanded in its workspace)."""
    return known(data, key).get("session")


def _row(rec: dict, session: str | None = None) -> dict | None:
    """The record of the key's session SESSION (its session now, when none is named) among `sessions`, or None: a
    session from before 2026-12-06 has none."""
    session = session or rec.get("session")
    rows = [row for row in rec.get("sessions") or [] if session and row.get("session") == session]
    if len(rows) > 1:
        # Two sides of a merge of the queue's file each changed the row (queue_merge keeps both versions of a list's
        # row): they are one session's, and are read as one. What either says of its end or its flag stands.
        first = rows[0]
        for other in rows[1:]:
            for field in ("rounds", "turns"):
                have = first.get(field) or []
                first[field] = [*have, *(x for x in (other.get(field) or []) if x not in have)]
            for field in ("ended", "flagged"):
                if field in other and field not in first:
                    first[field] = other[field]
        rec["sessions"] = [row for row in rec["sessions"] if row is first or all(row is not other for other in rows[1:])]
    return rows[0] if rows else None


def _ended(rec: dict, session: str | None, *, at: str, why: str) -> None:
    row = _row(rec, session)
    if row is not None and "ended" not in row:
        row["ended"] = {"at": at, "why": why}


def source(data: dict, entry: dict, parent: dict | None, *, there=None) -> dict:
    """How the first turn of a forked family session starts for ENTRY: {"start": "parent-fork", "forkOf": {...}}, or
    {"start": "fresh", "fresh": WHY} when no fork can be made. PARENT is what the queue read of the parent brief's
    domain run ({"entry", "run", "session", "client"}; None or no session: the brief has not had a domain leg).
    THERE(parent) says whether a copy of that session can be made on this machine (single_run.fork_source), when
    given. ValueError when the parent's session is another client's than the case's: its membership resolved the
    parent's client, the parent has changed it since, and a case does not fall back to a cold session unnoticed."""
    member = entry.get("member") or {}
    name = member.get("parent") or (parent or {}).get("entry") or "its parent"
    if not parent or not parent.get("session"):
        return {"start": "fresh", "fresh": f"the brief {name} has no domain session yet: there is nothing to fork"}
    mine = (member.get("proving") or "").rsplit("/", 1)[-1] or None
    if mine and parent.get("client") and parent["client"] != mine:
        raise ValueError(f"{entry['name']} is a case of the forked proving session {member.get('proving')}, and the session of its "
                         f"parent {name} ({parent['session']}) is {parent['client']}'s: a fork is made on the parent's own client. "
                         f"Its membership resolved {mine} when its round was released, and the brief's client has changed since: "
                         f"declare the case again, or return the brief to {mine}")
    flag = flag_of(data, parent["session"])
    if flag:
        return {"start": "fresh", "fresh": f"the session {parent['session']} of the brief {name} is flagged (it was stopped by a "
                                           f"provider's filter while it worked {flag.get('entry')}): a flagged session is not "
                                           f"forked (VF-046)"}
    if there is not None and not there(parent):
        return {"start": "fresh", "fresh": f"no copy of the session {parent['session']} of the brief {name} can be made here: its "
                                           f"{parent.get('client') or 'client'} record was not found on this machine"}
    return {"start": "parent-fork", "forkOf": {k: parent.get(k) for k in ("session", "entry", "run", "client")}}


def began(data: dict, key: str, entry: dict, run: str, session: str | None, *, client: str | None, family: str | None, at: str,
          workspace: str | None = None, origin: dict | None = None) -> dict:
    """Record a turn that was started: the session it ran in (a new one becomes the key's session), the workspace,
    and the case. ORIGIN says how a new session began (`source`, with its `life`, `model` and `effort`): it is kept
    in the session's own record, and the case's membership says what it was forked from, or why it began fresh."""
    rec = record(data).setdefault(key, {"client": client, "family": family, "workspace": workspace_of(data, key), "since": at, "turns": []})
    before = rec.get("session")
    if session and session != before:
        closed = rec.pop("closed", None)
        if before or closed:
            rec.setdefault("replaced", []).append({"from": before or (closed or {}).get("session"), "to": session, "at": at,
                                                   "why": (closed or {}).get("why") or "the queue's handover started a new session"})
        if before:
            _ended(rec, before, at=at, why="the queue's handover started a new session")
        rec["session"] = session
        given = origin or {}
        rec.setdefault("sessions", []).append({
            "session": session, "client": client, "start": given.get("start") or ("fresh" if origin is not None else "not on record"),
            **({"forkOf": {**given["forkOf"], "at": at}} if given.get("forkOf") else {}),
            **({"fresh": given["fresh"]} if given.get("fresh") else {}),
            "life": given.get("life"), "model": given.get("model"), "effort": given.get("effort"),
            "workspace": workspace or workspace_of(data, key), "generation": rec.get("generation") or 0, "since": at,
            "rounds": [], "turns": []})
    rec["workspace"] = workspace or workspace_of(data, key)
    rec["turns"] = [*(rec.get("turns") or []), {"entry": entry["name"], "run": run, "session": session or before, "at": at,
                                                "workspace": rec["workspace"]}][-HISTORY:]
    rec["cases"] = sorted({*(rec.get("cases") or []), entry.get("project") or entry["name"]})
    member = entry.get("member") or {}
    row = _row(rec, session or before)
    if row is not None:
        round_ = {"parent": member.get("parent"), "round": member.get("round")}
        if member.get("round") is not None and round_ not in row["rounds"]:
            row["rounds"].append(round_)
        row["turns"].append({"entry": entry["name"], "project": entry.get("project"), "run": run, "at": at,
                             "parent": member.get("parent"), "round": member.get("round"), "slot": member.get("slot")})
        if member.get("fork") is not None:
            # Which life the case ran under, and what its session was forked from, for the round's receipt.
            member["fork"] = {"life": row.get("life") or member["fork"].get("life"), "session": row["session"],
                              **({"of": row["forkOf"]["session"], "at": row["forkOf"]["at"]} if row.get("forkOf") else {}),
                              **({"fresh": row["fresh"]} if row.get("fresh") else {}),
                              **({"start": row["start"]} if row.get("start") not in ("parent-fork", "fresh") else {})}
    return rec


def _free(data: dict, key: str) -> bool:
    """Whether the key's session can be ended now: no case has a turn open in it."""
    return not any(key_of(e) == key and _turn_open(e) and not left(data, e)
                   for e in dead_letter.everywhere(data))


def retire(data: dict, key: str, *, why: str, at: str) -> dict | None:
    """End the key's session at the end of its life: the next turn of the key starts another. Its workspace is kept
    for that turn, since every turn of the session has landed or is accounted for (`prepare` moves on from a
    workspace that holds work nobody will land). None when the key has no session, or a turn is open in it."""
    rec = (data.get("proving") or {}).get(key)
    if not rec or not rec.get("session") or not _free(data, key):
        return None
    _ended(rec, rec["session"], at=at, why=why)
    closed = {"session": rec.pop("session"), "workspace": workspace_of(data, key), "at": at, "why": why}
    rec["closed"] = closed
    return {"key": key, **closed}


def round_sealed(data: dict, parent: str, round_: str, *, at: str) -> list[dict]:
    """Round ROUND_ of the brief PARENT was sealed: every fork with the life `round` that served it is closed. The
    next round forks the parent afresh at its first case, with the parent's review of this one in what it copies."""
    out = []
    for key, rec in sorted((data.get("proving") or {}).items()):
        row = _row(rec)
        if row and row.get("life") == "round" and {"parent": parent, "round": round_} in (row.get("rounds") or []):
            closed = retire(data, key, at=at, why=f"round {round_} of {parent} was sealed: a fork with the life `round` serves one "
                                                  f"round, and the next round forks the brief's session afresh")
            if closed:
                out.append(closed)
    return out


def parent_ended(data: dict, parent: str, *, at: str) -> list[dict]:
    """The brief PARENT ended: every fork that served its rounds is closed with it (a fork with the life `brief`, and
    one with the life `round` whose round never sealed)."""
    out = []
    for key, rec in sorted((data.get("proving") or {}).items()):
        row = _row(rec)
        served = row and ((row.get("forkOf") or {}).get("entry") == parent or any(r.get("parent") == parent for r in row.get("rounds") or []))
        if row and row.get("life") and served:
            closed = retire(data, key, at=at, why=f"the brief {parent} ended: its fork is closed with it")
            if closed:
                out.append(closed)
    return out


def overdue(data: dict, key: str, *, at: str) -> dict | None:
    """End the key's fork when its life is over and nothing ended it then: `round_sealed` and `parent_ended` leave a
    fork alone while a case has a turn open in it (a round abandoned or sealed over a case at work, a brief that
    ended so), and are not asked again. Asked when a turn of the key has landed (proof_line.py). A fork with
    the life `round` is over when every round it served is sealed or abandoned, or its brief is; one with the life
    `brief` when its brief is done or was taken off the queue. Returns what was ended, or None."""
    rec = (data.get("proving") or {}).get(key)
    row = _row(rec) if rec and rec.get("session") else None
    if not row or not row.get("life") or not row.get("rounds"):
        return None
    briefs = {e["name"]: e for e in dead_letter.everywhere(data) if not e.get("project")}

    def gone(parent):
        return parent not in briefs or briefs[parent].get("state") in ("done", "removed")

    def closed(served):
        state = ((briefs.get(served.get("parent")) or {}).get("rounds") or {}).get(served.get("round")) or {}
        return gone(served.get("parent")) or state.get("state") in ("sealed", "abandoned")

    last = row["rounds"][-1]
    if row["life"] == "round" and all(closed(served) for served in row["rounds"]):
        return retire(data, key, at=at, why=f"round {last.get('round')} of {last.get('parent')} is closed, and the fork that served it "
                                            f"was at work then: a fork with the life `round` serves one round")
    if row["life"] == "brief" and all(gone(served.get("parent")) for served in row["rounds"]):
        return retire(data, key, at=at, why=f"the brief {last.get('parent')} ended, and its fork was at work then: it is closed with it")
    return None


def renew(data: dict, key: str, entry: dict, *, at: str) -> dict | None:
    """Before a turn of KEY is started for ENTRY: end the key's session when its life does not reach this case. A
    fork with the life `round` serves one round; one with the life `brief` serves one brief; and a case of a forked
    session does not continue a session that is no fork (the family's setting changed since it began). Returns what
    was ended, so that the turn starts the key's next session."""
    rec = (data.get("proving") or {}).get(key)
    if not rec or not rec.get("session"):
        return None
    row, member = _row(rec), entry.get("member") or {}
    life = (row or {}).get("life")
    if life == "round" and row["rounds"] and {"parent": member.get("parent"), "round": member.get("round")} not in row["rounds"]:
        served = row["rounds"][-1]
        return retire(data, key, at=at, why=f"a case of round {member.get('round')} of {member.get('parent')} takes the turn, and the "
                                            f"fork served round {served.get('round')} of {served.get('parent')}: a fork with the "
                                            f"life `round` serves one round")
    if life == "brief" and row["rounds"] and all(r.get("parent") != member.get("parent") for r in row["rounds"]):
        return retire(data, key, at=at, why=f"a case of the brief {member.get('parent')} takes the turn, and the fork served "
                                            f"{row['rounds'][-1].get('parent')}: a fork is its own brief's")
    if forks(entry) is not None and not life:
        return retire(data, key, at=at, why=f"{entry['name']} is a case of a forked proving session, and the key's session is "
                                            f"no fork: the turn starts one")
    wanted = (forks(entry) or {}).get("life")
    if life and wanted and wanted != life and row["rounds"] and {"parent": member.get("parent"), "round": member.get("round")} not in row["rounds"]:
        # The family's `forkLife` was changed between two rounds: the case's own life decides, so that what its
        # receipt says of its life (`forkLife`) and of its session (`effective.fork`) agree.
        return retire(data, key, at=at, why=f"{entry['name']} is a case of a fork with the life `{wanted}`, and the key's fork has "
                                            f"the life `{life}`: the family's setting changed since it began, and the turn starts "
                                            f"a fork with the life the case was given")
    return None


def _close(data: dict, key: str, *, why: str, at: str, entries: list[str]) -> dict:
    """Close the key's session with its workspace: the next turn starts a new session in the next workspace."""
    rec = record(data)[key]
    _ended(rec, rec.get("session"), at=at, why=why)
    # A session that its life ended already (`retire`) and whose workspace is closed now is still the one that is
    # replaced: the next start's `replaced` row names it, and not nothing.
    closed = {"session": rec.pop("session", None) or (rec.get("closed") or {}).get("session"), "workspace": workspace_of(data, key),
              "at": at, "why": why, **({"entry": entries[0]} if len(entries) == 1 else {"entries": entries})}
    rec["closed"] = closed
    rec["generation"] = (rec.get("generation") or 0) + 1
    rec["workspace"] = workspace(key, rec["generation"])
    rec["leftBehind"] = sorted({*(rec.get("leftBehind") or []), *entries})
    return {"key": key, **closed, "nextWorkspace": rec["workspace"]}


def flagged(data: dict, entry: dict, *, why: str, at: str) -> dict | None:
    """A case of a proving session was held by policy after a provider's filter stopped its run: the session is
    closed with its workspace, and the key's next turn starts a new one in a fresh workspace. Returns what was
    closed, or None for a case with a session of its own, a case that had no turn in the key's session (its
    generation or its setup was stopped: those are sessions of its own), or a session that was replaced since the
    case ran in it."""
    key = key_of(entry)
    rec = known(data, key) if key else None
    if not rec or not rec.get("session"):
        return None
    ran_in = next((t.get("session") for t in reversed(rec.get("turns") or []) if t.get("entry") == entry["name"]), None)
    if ran_in != rec["session"]:
        return None
    row = _row(rec)
    closed = _close(data, key, why=f"the provider flagged the session while it worked {entry['name']}: {why}", at=at, entries=[entry["name"]])
    record(data)[key].setdefault("flags", []).append({k: closed[k] for k in ("session", "workspace", "entry", "at", "why")})
    if row is not None:
        row["flagged"] = {"at": at, "entry": entry["name"], "why": why}
    return closed


def left_behind(data: dict, key: str) -> list[tuple[str, str]]:
    """The cases whose domain turn will never land (`left`) and whose work is in the workspace the key's next turn
    would be given: (name, why). A case whose turn was in an earlier workspace of the key is not one, and neither is
    one that a close has accounted for already."""
    rec = known(data, key)
    if not rec:
        return []
    here, counted, rows = workspace_of(data, key), set(rec.get("leftBehind") or []), []
    for entry in dead_letter.everywhere(data):
        if key_of(entry) != key or not _turn_open(entry) or entry.get("jobCheckpoint") or entry["name"] in counted:
            continue
        why = left(data, entry)
        turn = next((t for t in reversed(rec.get("turns") or []) if t.get("entry") == entry["name"]), None)
        # A turn recorded before workspaces had generations was in the key's first one.
        if why and (turn is None or (turn.get("workspace") or workspace(key)) == here):
            rows.append((entry["name"], why))
    return rows


def prepare(data: dict, key: str, *, at: str) -> dict | None:
    """Before a turn of KEY is started: when a turn that will never land has its work in the key's workspace, the
    session is closed with that workspace, so the turn starts a new session in a fresh one. Returns what was closed."""
    rows = left_behind(data, key)
    if not rows:
        return None
    said = "; ".join(f"{name}: {why}" for name, why in rows)
    return _close(data, key, at=at, entries=[name for name, _ in rows],
                  why=f"a turn that was started and will not land left its work in the session's workspace ({said})")


def view(data: dict, steps_due) -> list[dict]:
    """Every proving session for a reader: its key, its session, who has the turn, who waits, and what ended one."""
    rows = []
    for key, rec in sorted((data.get("proving") or {}).items()):
        turn = open_turn(data, key)
        aside = ((turn or {}).get(dead_letter.LIST) or {}).get("blocker") or {}
        row = _row(rec) or {}
        rows.append({"key": key, "client": rec.get("client"), "family": rec.get("family"), "workspace": workspace_of(data, key),
                     "session": rec.get("session"), "since": rec.get("since"), "turns": len(rec.get("turns") or []),
                     "cases": rec.get("cases") or [],
                     # How the session began and how long it serves, for a session that has its own record.
                     **({"start": row["start"]} if row.get("start") else {}),
                     **({"forkOf": row["forkOf"]} if row.get("forkOf") else {}),
                     **({"fresh": row["fresh"]} if row.get("fresh") else {}),
                     **({"life": row["life"]} if row.get("life") else {}),
                     **({"rounds": row["rounds"]} if row.get("rounds") else {}),
                     "sessions": len(rec.get("sessions") or []),
                     **({"turn": {"entry": turn["name"], "run": (turn.get("runs") or {}).get("domain"),
                                  **({"setAside": aside.get("why") or "set aside in the dead-letter list"} if turn.get(dead_letter.LIST) else {})}}
                        if turn else {}),
                     "jobCheckpoints": [e["name"] for e in dead_letter.everywhere(data)
                                        if key_of(e) == key and e.get("jobCheckpoint") and not left(data, e)],
                     "inbox": inbox(data, key, steps_due),
                     **({"closed": rec["closed"]} if rec.get("closed") else {}),
                     **({"flags": rec["flags"]} if rec.get("flags") else {}),
                     **({"replaced": rec["replaced"]} if rec.get("replaced") else {})})
    return rows
