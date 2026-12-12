"""Which session worked on which brief, and which briefs a session worked (brief_queue.py report).

Until 2026-12-04 the queue's `start` line named the session a brief began in, and the rest was scattered: a run's
legs in its own record, a restart after an error, a compaction at a handover, the Proof Workflow's phases in
sessions of their own. This module keeps one record and reads it in both directions.

**What the queue records from now on** (`note`, in `queue.json` under `sessions`), at every start it makes:

    sessions[SESSION] = {"client", "kind", "primary": BOOL, "parent": SESSION or None,
                         "forkedAt": {"time", "line", "parentTranscript": {"bytes", "lines"} or None} or None,
                         "first": TIME, "worked": [{"entry", "phase", "run", "started", "workspace"}]}

`primary`: the session `session=previous` continues for its kind and client. A fork has its `parent` and the point
it was forked at: the time the queue started it, the landed line's commit then, and how long the parent's
transcript was (its bytes and lines, when it could be found), which is as near as the queue can say where in the
parent's conversation the copy was taken. A session's state is not stored: it is read from the entry's steps and
the run (`state`), so no landing has to write here.

**What is read** (`worked`): one row for each leg of each run, from the run's own record (`watch.json`: its
session, client, model, what it was forked from, and each leg's start, end and exit status), the leg's loop record
(the count of its cycles and the line that says how it ended), the queue's entries and log (which brief and phase
the run was for) and the record above (parentage). A run from before the record is there in full all the same:
its rows say `reconstructed`. What no record holds is `None`, never a guess.

It reads the queue store; `note` and `primary` change the dictionary they are given and nothing else.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import queue_state

KEY = "sessions"
PHASES = ("generate", "setup", "domain", "review")
ENDS = ("Stopped", "Ended", "Interrupted")
HOW_MAX = 220


# -- what the queue records at a start

def note(data: dict, session: str | None, *, client: str, kind: str | None, entry: str, phase: str, run: str, at: str,
         workspace: str | None = None, parent: str | None = None, forked_at: dict | None = None) -> dict | None:
    """A start the queue made: SESSION works ENTRY's PHASE as RUN from AT. With PARENT, the session is a fork of it."""
    if not session:
        return None
    row = queue_state.worked_sessions(data).setdefault(session, {"client": client, "kind": kind, "primary": False, "parent": None,
                                                        "forkedAt": None, "first": at, "worked": []})
    if parent and not row.get("parent"):
        row.update(parent=parent, forkedAt=forked_at)
    if not any(w.get("run") == run and w.get("started") == at for w in row["worked"]):
        row["worked"].append({"entry": entry, "phase": phase, "run": run, "started": at,
                              **({"workspace": workspace} if workspace else {})})
    return row


def primary(data: dict, session: str | None, client: str, kind: str | None) -> None:
    """SESSION is now the one `previous` continues for KIND and CLIENT: no other session of them is."""
    if not session:
        return
    for name, row in (data.get(KEY) or {}).items():
        if row.get("client") == client and row.get("kind") == kind:
            row["primary"] = name == session


def fork_point(root: Path, parent: str, at: str, line: str | None, projects: Path | None = None) -> dict:
    """The point a fork is taken at: the time, the landed line's commit, and the length of the parent's transcript
    as it stands (the newest file of that session under the client's projects; only its size is read)."""
    import os
    projects = projects or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    size = None
    try:
        found = sorted(projects.glob(f"*/{parent}.jsonl"), key=lambda p: p.stat().st_mtime)
        if found:
            raw = found[-1].read_bytes()
            size = {"bytes": len(raw), "lines": raw.count(b"\n")}
    except OSError:
        size = None
    return {"time": at, "line": line, "parentTranscript": size}


# -- what is read

def _entries(data: dict) -> list[dict]:
    return [e for key in ("entries", "deadLetter") for e in data.get(key) or []]


def _phase_of(entry: str | None, run: str) -> str | None:
    """A run's phase by the queue's naming, when nothing records it: NAME is the domain run, NAME-setup and
    NAME-generate the others."""
    if entry and run == entry:
        return "domain"
    for phase in ("setup", "generate"):
        if entry and run == f"{entry}-{phase}":
            return phase
    return None


def _leg_record(path: str | None) -> tuple[int | None, str | None]:
    """A leg's count of cycles and the line that says how it ended, from its loop record; None for what it lacks."""
    if not path:
        return None, None
    try:
        lines = Path(path).read_text(errors="replace").splitlines()
    except OSError:
        return None, None
    cycles = sum(1 for line in lines if re.match(r"- cycle \d+,", line))
    how = next((line for line in reversed(lines) if line.startswith(ENDS)), None)
    return cycles, (how[:HOW_MAX] + ("..." if len(how) > HOW_MAX else "")) if how else None


def named_runs(data: dict, log: list[dict]) -> dict[str, dict]:
    """Every run the queue names, with the brief and phase it was for and where that is said: the entries' own
    `runs`, the sessions record, and the log's `start` and `set run=` lines (a run an entry no longer names)."""
    runs: dict[str, dict] = {}
    for e in _entries(data):
        for phase, run in (e.get("runs") or {}).items():
            runs[run] = {"entry": e["name"], "phase": phase, "by": "the queue's entry"}
    for session, row in (data.get(KEY) or {}).items():
        for w in row.get("worked") or []:
            runs.setdefault(w["run"], {"entry": w["entry"], "phase": w.get("phase"), "by": "the sessions record"})
    for line in log:
        run = line.get("run") if line.get("action") == "start" else (line.get("settings") or {}).get("run") if line.get("action") == "set" else None
        if run and line.get("name"):
            said = runs.setdefault(run, {"entry": line["name"], "phase": (line.get("ranWith") or {}).get("phase") or _phase_of(line["name"], run),
                                         "by": "the queue's log"})
            if line.get("action") == "start":
                said.setdefault("logged", {"time": line.get("time"), "session": line.get("session")})
    return runs


def worked(root: Path, data: dict, log: list[dict], run_record, every_run=()) -> list[dict]:
    """One row for each leg of each run. RUN_RECORD gives a run's own record by its name ({} when it has none);
    EVERY_RUN names the runs that have a record here, so that one no entry names is listed too, as nobody's."""
    named = named_runs(data, log)
    for run in every_run:
        named.setdefault(run, {"entry": None, "phase": None, "by": "the run's own record: no entry of the queue names it"})
    kept = data.get(KEY) or {}
    rows = []
    for run, said in named.items():
        record = run_record(run) or {}
        session = record.get("session") or (said.get("logged") or {}).get("session")
        known = kept.get(session) or {}
        queued = record.get("queue") or {}
        base = {"entry": said["entry"], "phase": said["phase"] or queued.get("phase"), "run": run, "session": session,
                "client": record.get("client") or known.get("client"), "model": record.get("model"), "effort": record.get("effort"),
                "kind": queued.get("kind") or known.get("kind"), "workspace": record.get("workspace"),
                "forkOf": record.get("fork") or known.get("parent"), "forkedAt": known.get("forkedAt"),
                "continuedASession": bool(record.get("continued")) if record else None,
                "namedBy": said["by"], "basis": "the sessions record" if any(w.get("run") == run for w in known.get("worked") or []) else "reconstructed"}
        legs = record.get("legs") or []
        if not legs:
            logged = said.get("logged") or {}
            rows.append({**base, "leg": None, "legs": 0, "started": logged.get("time"), "ended": None, "status": None, "cycles": None,
                         "how": None, "basis": "reconstructed" if logged else base["basis"],
                         "unknown": "the run has no record here: only what the queue's log says of its start" if logged
                         else "the run has no leg on record"})
            continue
        for i, leg in enumerate(legs, 1):
            cycles, how = _leg_record(leg.get("record"))
            rows.append({**base, "leg": i, "legs": len(legs), "started": leg.get("started"), "ended": leg.get("ended"),
                         "status": leg.get("status"), "first": leg.get("first"), "cycles": cycles, "how": how,
                         **({"compactedFirst": True} if leg.get("compactFirst") else {}),
                         **({"landed": record["landed"]} if record.get("landed") and i == len(legs) else {})})
    return sorted(rows, key=lambda r: (r["started"] or "", r["run"], r["leg"] or 0))


def of_brief(rows: list[dict], name: str) -> list[dict]:
    return [r for r in rows if r["entry"] == name]


def of_session(rows: list[dict], session: str) -> list[dict]:
    return [r for r in rows if (r["session"] or "").startswith(session)]


def since(rows: list[dict], when: str | None) -> list[dict]:
    """The rows that began at WHEN or later, or were still going then (WHEN is a date or a time, as the rows' own)."""
    return rows if not when else [r for r in rows if (r["started"] or "") >= when or (r["leg"] and (r["ended"] or "9") >= when)]


def sessions(rows: list[dict], data: dict, last: dict | None = None) -> list[dict]:
    """The other direction: each session with what it worked, in order, what it was forked from, and whether it is
    the one `previous` continues (by the record, or by the queue's last sessions for a session from before it)."""
    kept, out = data.get(KEY) or {}, {}
    for r in rows:
        if not r["session"]:
            continue
        s = out.setdefault(r["session"], {"session": r["session"], "client": r["client"], "kind": None, "forkOf": None,
                                          "forkedAt": None, "primary": None, "worked": []})
        s["worked"].append(r)
        s["forkOf"], s["forkedAt"] = s["forkOf"] or r["forkOf"], s["forkedAt"] or r["forkedAt"]
        s["kind"] = s["kind"] or r["kind"]
    for name, s in out.items():
        if name in kept:
            s["primary"], s["basis"] = bool(kept[name].get("primary")), "the sessions record"
        else:
            told = [what for what, value in (last or {}).items() if value == name]
            s["primary"], s["basis"] = (True if told else None), "reconstructed"
            if told:
                s["primaryBy"] = told
        s["first"], s["last"] = s["worked"][0]["started"], s["worked"][-1]["ended"]
        s["briefs"] = list(dict.fromkeys(r["entry"] for r in s["worked"] if r["entry"]))
    return sorted(out.values(), key=lambda s: s["first"] or "")


# -- for a reader

def _span(r: dict) -> str:
    return f"{r['started'] or 'start not on record'} to {r['ended'] or ('not ended' if r['leg'] else 'end not on record')}"


def row_line(r: dict, *, brief: bool, session: bool) -> str:
    leg = f"leg {r['leg']} of {r['legs']}" if r["leg"] else "no leg on record"
    under_way = bool(r["leg"]) and not r["ended"]
    cycles = ("under way" if under_way else "its cycles are not on record") if r["cycles"] is None else f"{r['cycles']} cycle(s) ended with a record"
    status = "" if r["status"] is None else f", exit {r['status']}"
    agent = " ".join(str(x) for x in (r["client"], r["model"], r["effort"]) if x)
    parts = [_span(r)]
    if brief:
        parts.append(f"brief {r['entry'] or '(no queue entry names this run)'}")
    parts.append(f"{r['phase'] or 'phase not on record'} run {r['run']}, {leg}{' (the continue message)' if r.get('first') == 'the continue message' else ''}")
    if session:
        parts.append(f"session {r['session'] or 'not on record'}" + (f" ({agent})" if agent else "")
                     + (f", forked from {r['forkOf']}" if r["forkOf"] else ""))
    parts.append(f"{cycles}{status}")
    text = "; ".join(parts) + (f": {r['how']}" if r["how"] else "") + f" [{r['basis']}]"
    return text + (f" ({r['unknown']})" if r.get("unknown") else "")


def brief_text(name: str, rows: list[dict]) -> str:
    if not rows:
        return f"{name}: no run of it is on record"
    ids = list(dict.fromkeys(r["session"] for r in rows if r["session"]))
    lines = [f"{name}: {len(ids)} session(s) worked it, in {len(rows)} run leg(s), in this order"]
    lines += [f"- {row_line(r, brief=False, session=True)}" for r in rows]
    return "\n".join(lines)


def session_text(s: dict) -> str:
    fork = (f"forked from {s['forkOf']}" + (f" at {s['forkedAt'].get('time')} (line {str(s['forkedAt'].get('line'))[:12]}, parent "
                                                f"transcript {(s['forkedAt'].get('parentTranscript') or {}).get('lines', '?')} lines)"
                                                if s.get("forkedAt") else "")) if s["forkOf"] else "not a fork"
    role = ("the one `previous` continues" + (f" ({', '.join(s['primaryBy'])})" if s.get("primaryBy") else "") if s["primary"]
            else "not the one `previous` continues" if s["primary"] is False else "whether `previous` continues it is not on record")
    head = (f"session {s['session']} ({s['client'] or 'client not on record'}{', kind ' + s['kind'] if s['kind'] else ''}): {fork}; {role}; "
            f"{len(s['briefs'])} brief(s), {len(s['worked'])} run leg(s) [{s['basis']}]")
    return "\n".join([head, *[f"- {row_line(r, brief=True, session=False)}" for r in s["worked"]]])


def read_log(path: Path) -> list[dict]:
    out = []
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out
