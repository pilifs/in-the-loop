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
session's inbox, in the queue's order. Each turn is the case's own run, with the case's own workspace marker, record,
landing and cost, so a round's seal and receipts read as they did. A case that shares a session is labelled
`assisted`: the session knows the cases before it.

A provider's flag ends a session for good (VF-046: a flagged session is not continued, and neither is a fork of
it). When a case of a proving session is held by that policy (`brief_queue.py hold NAME --policy
provider-filter-stop`), the session is closed here, and the next case that names its key starts a new session with
nothing of the flagged history: what it needs is in the case's own records, as for any fresh case session. The
stopped case itself stays held, and is neither retried nor rerouted.

Not built: delivering a case to a session while a turn of it is under way, a session that takes several cases in
one turn or chooses their order, and a member that names its parent's own session (ARCHITECTURE.md, What is not
built yet). Standard library only.
"""
from __future__ import annotations

import hashlib

HISTORY = 60   # how many turns a session's record keeps (each case's run has its own record of every one)


def key_of(entry: dict) -> str | None:
    """The proving session a case's domain phase works in, or None for a session of its own."""
    return (entry.get("member") or {}).get("proving")


def record(data: dict) -> dict:
    return data.setdefault("proving", {})


def workspace(key: str) -> str:
    """The jj workspace a proving session lives in: one for the key, named as a case's phase workspace is, so that
    a landing from it is held to a phase's rules (landing.py reads the name)."""
    return "proof-line-proving-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def open_turn(data: dict, key: str, but: dict | None = None) -> dict | None:
    """The case whose domain phase is open in the session KEY (started, not landed), other than BUT, or None: the
    session is at work for it, or its turn has ended and its landing is due. Either way no other turn begins."""
    for entry in data.get("entries") or []:
        if entry is but or key_of(entry) != key or entry.get("state") in ("done", "removed"):
            continue
        done = entry.get("done") or []
        if "domain-start" in done and "domain-land" not in done:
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
    return (f"waits in the inbox of the proving session {key}: {other['name']} has its turn "
            f"({(other.get('runs') or {}).get('domain')}), and a session has one turn at a time")


def session_for(data: dict, key: str) -> str | None:
    """The session a turn of KEY continues, or None when it starts one: the first turn, or the first after a flag."""
    return (record(data).get(key) or {}).get("session")


def began(data: dict, key: str, entry: dict, run: str, session: str | None, *, client: str | None, family: str | None, at: str) -> dict:
    """Record a turn that was started: the session it ran in (a new one becomes the key's session), and the case."""
    rec = record(data).setdefault(key, {"client": client, "family": family, "workspace": workspace(key), "since": at, "turns": []})
    before = rec.get("session")
    if session and session != before:
        closed = rec.pop("closed", None)
        if before or closed:
            rec.setdefault("replaced", []).append({"from": before or (closed or {}).get("session"), "to": session, "at": at,
                                                   "why": (closed or {}).get("why") or "the queue's handover started a new session"})
        rec["session"] = session
    rec["turns"] = [*(rec.get("turns") or []), {"entry": entry["name"], "run": run, "session": session or before, "at": at}][-HISTORY:]
    rec["cases"] = sorted({*(rec.get("cases") or []), entry.get("project") or entry["name"]})
    return rec


def flagged(data: dict, entry: dict, *, why: str, at: str) -> dict | None:
    """A case of a proving session was held by policy after a provider's filter stopped its run: the session is
    closed, and the key's next turn starts a new one. Returns what was closed, or None for a case with a session of
    its own (or a session that was replaced since the case ran in it)."""
    key = key_of(entry)
    rec = record(data).get(key) if key else None
    if not rec or not rec.get("session"):
        return None
    ran_in = next((t.get("session") for t in reversed(rec.get("turns") or []) if t.get("entry") == entry["name"]), None)
    if ran_in != rec["session"]:
        return None
    closed = {"session": rec.pop("session"), "entry": entry["name"], "at": at,
              "why": f"the provider flagged the session while it worked {entry['name']}: {why}"}
    rec["closed"] = closed
    rec.setdefault("flags", []).append(closed)
    return {"key": key, **closed}


def view(data: dict, steps_due) -> list[dict]:
    """Every proving session for a reader: its key, its session, who has the turn, who waits, and what ended one."""
    rows = []
    for key, rec in sorted(record(data).items()):
        turn = open_turn(data, key)
        rows.append({"key": key, "client": rec.get("client"), "family": rec.get("family"), "workspace": rec.get("workspace"),
                     "session": rec.get("session"), "since": rec.get("since"), "turns": len(rec.get("turns") or []),
                     "cases": rec.get("cases") or [],
                     **({"turn": {"entry": turn["name"], "run": (turn.get("runs") or {}).get("domain")}} if turn else {}),
                     "inbox": inbox(data, key, steps_due),
                     **({"closed": rec["closed"]} if rec.get("closed") else {}),
                     **({"replaced": rec["replaced"]} if rec.get("replaced") else {})})
    return rows
