"""Proving sessions: one long session that takes the proof (domain) work of several cases in turn.

Until 2026-12-06 every phase of a case started a session of its own. Most proof successes had come from long
sessions (the 20-pull-request study ran in one, the concurrency library's legs continue one), and both of that
night's provider filter stops were sessions a few minutes old that held nothing but one case (VF-122). A round's
member may therefore name the session its domain phase works in (`settings.domain.session`, rounds.py):

  - `fresh`: a session of its own, as before, and the default;
  - `family`: the proving session of the member's family for the phase's client, one a client (`FAMILY/CLIENT`);
  - `KEY`: a proving session by its key, so that a later family can go on in one that was kept.

A proving session lives in one jj workspace of its own (a session is continued where its client keeps it), and
has one turn at a time: a case's domain run is a turn of it, started when no other case's domain phase is open in
it (started and not landed). A case whose session is busy waits, and holds nobody up; the cases that wait are the
session's inbox, in the queue's order. Each turn is the case's own run, with the case's own workspace marker (the
start replaces the marker of the turn before: single_run.claim_workspace), record, landing and cost, so a round's
seal and receipts read as they did. A case that shares a session is labelled `assisted`: the session knows the
cases before it. A case under a view that narrows its checkout (any but the line as it stands) shares none: one
checkout cannot be narrowed to one case's view for a session that has read the others'.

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

Not built: delivering a case to a session while a turn of it is under way, a session that takes several cases in
one turn or chooses their order, and a member that names its parent's own session (ARCHITECTURE.md, What is not
built yet). Standard library and dead_letter.py (itself standard library only).
"""
from __future__ import annotations

import hashlib

import dead_letter

HISTORY = 60   # how many turns a session's record keeps (each case's run has its own record of every one)
PREFIX = "proof-line-proving-"


def key_of(entry: dict) -> str | None:
    """The proving session a case's domain phase works in, or None for a session of its own."""
    return (entry.get("member") or {}).get("proving")


def record(data: dict) -> dict:
    return data.setdefault("proving", {})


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
        if entry is but or key_of(entry) != key or not _turn_open(entry) or left(data, entry):
            continue
        return entry
    return None


def inbox(data: dict, key: str, steps_due) -> list[str]:
    """The cases that wait for a turn of the session KEY, in the queue's order. STEPS_DUE gives an entry's next step."""
    return [e["name"] for e in data.get("entries") or [] if key_of(e) == key and e.get("state") not in ("done", "removed")
            and steps_due(e) == "domain-start"]


def busy(data: dict, entry: dict) -> str | None:
    """Why ENTRY's domain phase does not start now, or None: another case has the turn of its proving session."""
    key = key_of(entry)
    other = open_turn(data, key, entry) if key else None
    if other is None:
        return None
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


def began(data: dict, key: str, entry: dict, run: str, session: str | None, *, client: str | None, family: str | None, at: str,
          workspace: str | None = None) -> dict:
    """Record a turn that was started: the session it ran in (a new one becomes the key's session), the workspace,
    and the case."""
    rec = record(data).setdefault(key, {"client": client, "family": family, "workspace": workspace_of(data, key), "since": at, "turns": []})
    before = rec.get("session")
    if session and session != before:
        closed = rec.pop("closed", None)
        if before or closed:
            rec.setdefault("replaced", []).append({"from": before or (closed or {}).get("session"), "to": session, "at": at,
                                                   "why": (closed or {}).get("why") or "the queue's handover started a new session"})
        rec["session"] = session
    rec["workspace"] = workspace or workspace_of(data, key)
    rec["turns"] = [*(rec.get("turns") or []), {"entry": entry["name"], "run": run, "session": session or before, "at": at,
                                                "workspace": rec["workspace"]}][-HISTORY:]
    rec["cases"] = sorted({*(rec.get("cases") or []), entry.get("project") or entry["name"]})
    return rec


def _close(data: dict, key: str, *, why: str, at: str, entries: list[str]) -> dict:
    """Close the key's session with its workspace: the next turn starts a new session in the next workspace."""
    rec = record(data)[key]
    closed = {"session": rec.pop("session", None), "workspace": workspace_of(data, key), "at": at, "why": why,
              **({"entry": entries[0]} if len(entries) == 1 else {"entries": entries})}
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
    closed = _close(data, key, why=f"the provider flagged the session while it worked {entry['name']}: {why}", at=at, entries=[entry["name"]])
    record(data)[key].setdefault("flags", []).append({k: closed[k] for k in ("session", "workspace", "entry", "at", "why")})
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
        if key_of(entry) != key or not _turn_open(entry) or entry["name"] in counted:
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
        rows.append({"key": key, "client": rec.get("client"), "family": rec.get("family"), "workspace": workspace_of(data, key),
                     "session": rec.get("session"), "since": rec.get("since"), "turns": len(rec.get("turns") or []),
                     "cases": rec.get("cases") or [],
                     **({"turn": {"entry": turn["name"], "run": (turn.get("runs") or {}).get("domain"),
                                  **({"setAside": aside.get("why") or "set aside in the dead-letter list"} if turn.get(dead_letter.LIST) else {})}}
                        if turn else {}),
                     "inbox": inbox(data, key, steps_due),
                     **({"closed": rec["closed"]} if rec.get("closed") else {}),
                     **({"flags": rec["flags"]} if rec.get("flags") else {}),
                     **({"replaced": rec["replaced"]} if rec.get("replaced") else {})})
    return rows
