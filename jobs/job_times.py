"""When a job was written, announced, first seen by a runner, admitted and started.

Until 2026-12-04 a job carried one time before its start, `submitted.at`, and that is not always when the job was
written: a batch's jobs take their manifest's `created`, so that the same manifest gives the same ids however often
it is submitted (jobs/batch.py). The first review job of jsoup #2615 read as having waited 12 hours 13 minutes for
its start (`timing.queueWait`), from the hour its pull request was submitted to the queue; from the command that
wrote the job to its start it waited 40 minutes, and nothing on record said so or said where they went.

Each moment is now recorded by the command that has the clock at that moment, one JSON line each, in a file the
workspaces of the repository share (an agent writes and announces a job in its run's workspace; the runner that
admits it is the watcher's, in the default one):

    written     a command wrote the job's file (`submit`, a manifest's row, `resubmit`, `resolve`)
    announced   the first `nudge` that identified this job, with whether a runner was at work to hear it,
                here or in another workspace. A direct commit or the keeper can nudge.
    seen        a runner's look at the queue found it, the first time
    decided     the first time a runner said each state of it that is not a start (waiting, deferred, held, blocked,
                invalid, unschedulable), with the reason it gave
    admitted    a runner claimed it and started an attempt (once for each attempt)

The attempt's own start is the result's `startedAt`, as before. `block` makes of them what a result keeps
(`timing.queue`) and `shown` what a view says of a job that has not started. A span is `measured` only when both of
its ends were recorded; a job written before this file existed, or by a line that does not record, has `unknown`
there, which is not zero.

Nothing here is committed, and nothing decides anything: a line that cannot be written changes no job.

Standard library only.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
from pathlib import Path

SCHEMA = "itl-job-times/v1"
SHARED = "verification-job-times.jsonl"   # in the store every workspace of the repository shares, beside the runner's lock
LOCAL = "job-times.jsonl"                 # in the state directory, where there is no such store (a plain git checkout)
ONCE = ("written", "announced", "seen")   # the first one stands; `decided` once for each state, `admitted` every time
EVENTS = (*ONCE, "decided", "admitted")
SPANS = (("writtenToAnnounced", "written", "announced"), ("announcedToSeen", "announced", "seen"),
         ("seenToAdmitted", "seen", "admitted"), ("admittedToStart", "admitted", "started"),
         ("writtenToStart", "written", "started"))
SOURCE = "the clocks of the commands that wrote, announced and admitted the job (jobs/job_times.py)"


def file(store, state) -> Path:
    return Path(store) / SHARED if store is not None else Path(state) / LOCAL


def iso(when=None) -> str:
    return (when or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def when(text):
    """A recorded time with its zone, or None (one written without a zone is UTC)."""
    try:
        at = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00")) if text else None
    except (ValueError, TypeError):
        return None
    return at.replace(tzinfo=dt.timezone.utc) if at and at.tzinfo is None else at


def rows(path) -> list[dict]:
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue    # a line cut off by a crash is no row
        if isinstance(row, dict) and row.get("schema") == SCHEMA and row.get("job") and row.get("event") in EVENTS:
            found.append(row)
    return found


def key(row: dict) -> tuple:
    return (row["job"], row["event"], row.get("state") if row["event"] == "decided" else None)


class Seen(set):
    """The moments a caller knows to be on record, with how far into the file it has read: a runner asks about every
    job of its queue once a second, and reads only what others have added since it last looked."""
    offset = 0


def record(path, job: str, event: str, at: str | None = None, known: Seen | None = None, **fields) -> bool:
    """Add one moment of a job, unless that moment is on record already (ONCE; a `decided` state once). True when a
    line was written. KNOWN is the caller's own account of what is on record: a moment in it is not looked up
    again, and it is brought up to the file here. Never raises: these times are an account, not a gate."""
    row = {"schema": SCHEMA, "job": job, "event": event, "at": at or iso(), **{k: v for k, v in fields.items() if v is not None}}
    repeats = event == "admitted"
    if known is not None and not repeats and key(row) in known:
        return False
    known = Seen() if known is None else known
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                handle.seek(known.offset)
                for line in handle.read().splitlines():
                    try:
                        old = json.loads(line)
                        if isinstance(old, dict) and old.get("schema") == SCHEMA and old.get("job") and old.get("event") in EVENTS:
                            known.add(key(old))
                    except ValueError:
                        continue    # a line cut off by a crash is no row
                if repeats or key(row) not in known:
                    handle.write((json.dumps(row, sort_keys=True) + "\n").encode())
                    handle.flush()
                    wrote = True
                else:
                    wrote = False
                known.offset = handle.seek(0, 2)
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)
    except OSError:
        return False
    known.add(key(row))
    return wrote


def by_job(path) -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = {}
    for row in rows(path):
        found.setdefault(row["job"], []).append(row)
    return found


def moments(recorded: list[dict], started: str | None = None) -> dict:
    """The one moment of each kind that belongs to an attempt which started at STARTED (the job's latest moments when
    none is given): the first `written`, `announced` and `seen`, and the last admission that is not after the start."""
    out: dict = {}
    begun = when(started)
    for row in recorded or []:
        at = when(row.get("at"))
        if at is None:
            continue
        event = row["event"]
        if event in ONCE:
            if event not in out or at < when(out[event]["at"]):
                out[event] = row
        elif event == "admitted":
            # A second is allowed for: the attempt's own start is read off the clock just after its admission, and
            # both are kept to the second.
            if begun is None or at <= begun + dt.timedelta(seconds=1):
                if "admitted" not in out or at >= when(out["admitted"]["at"]):
                    out["admitted"] = row
    if started:
        out["started"] = {"at": started}
    return out


def decisions(recorded: list[dict]) -> list[dict]:
    """What a runner said of the job before it started it, each state once, in the order it was first said."""
    said = [r for r in recorded or [] if r["event"] == "decided" and when(r.get("at"))]
    return [{"state": r.get("state"), "why": r.get("why"), "at": r["at"]} for r in sorted(said, key=lambda r: when(r["at"]))]


def span(found: dict, start: str, end: str) -> dict:
    a, b = when((found.get(start) or {}).get("at")), when((found.get(end) or {}).get("at"))
    if a is None or b is None:
        return {"seconds": None, "state": "unknown"}
    # Two clocks kept to the second: a start read just before its admission was written is zero, not a negative wait.
    return {"seconds": round(max((b - a).total_seconds(), 0.0), 1), "state": "measured"}


def block(recorded: list[dict] | None, started: str | None) -> dict | None:
    """What a result keeps of the times before its attempt began (`timing.queue`), or None when nothing at all was
    recorded for the job: a block that is absent says "not measured", and one that is there says of each span
    whether it was."""
    if not recorded:
        return None
    found = moments(recorded, started)
    announced = found.get("announced") or {}
    out = {name + "At": (found.get(name) or {}).get("at") for name in ("written", "announced", "seen", "admitted", "started")}
    if announced:
        # Whether anyone was there to hear the announcement: with no runner at work, the job waits for whoever
        # starts one (the watcher of a run, at its next look at the queue).
        out["runnerAtWorkWhenAnnounced"] = bool(announced.get("runner") or announced.get("elsewhere"))
    for name, start, end in SPANS:
        out[name] = span(found, start, end)
    said = decisions(recorded)
    if said:
        out["decisions"] = said
    out["source"] = SOURCE
    return out


def shown(recorded: list[dict] | None, now: str | None = None) -> dict | None:
    """What a view says of a job's times so far (`times` on its row), with how long it has waited since it was
    written when it has not been admitted yet."""
    if not recorded:
        return None
    found = moments(recorded)
    out = {name + "At": found[name]["at"] for name in ("written", "announced", "seen", "admitted") if name in found}
    if "announced" in found:
        out["runnerAtWorkWhenAnnounced"] = bool(found["announced"].get("runner") or found["announced"].get("elsewhere"))
    said = decisions(recorded)
    if said:
        out["decisions"] = said
    first = when((found.get("written") or found.get("announced") or {}).get("at"))
    if first is not None and "admitted" not in found:
        out["waitingSeconds"] = round(max((when(now or iso()) - first).total_seconds(), 0.0), 1)
    return out


def clock(seconds) -> str:
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}h{minutes:02d}m" if hours else f"{minutes}m{secs:02d}s" if minutes else f"{secs}s"


def said(times: dict | None) -> str:
    """One clause for a job's line in `status` and `report`: from its writing to its start, and where that went."""
    if not times:
        return ""
    if times.get("startedAt") is None and "waitingSeconds" in times:
        # Not started: since when it waits, and whether a runner heard of it.
        heard = ("" if "announcedAt" not in times else
                 ", announced to a runner at work" if times.get("runnerAtWorkWhenAnnounced") else ", announced with no runner at work")
        return f"written {clock(times['waitingSeconds'])} ago{heard}" + ("" if "seenAt" in times else ", not seen by a runner yet")
    whole = times.get("writtenToStart") or {}
    if whole.get("state") != "measured":
        return ""
    parts = [f"{clock(times[name]['seconds'])} {words}" for name, words in
             (("writtenToAnnounced", "until its commit was announced"), ("announcedToSeen", "until a runner saw it"),
              ("seenToAdmitted", "until it was admitted"))
             if (times.get(name) or {}).get("state") == "measured" and times[name]["seconds"] >= 1]
    alone = "" if times.get("runnerAtWorkWhenAnnounced") is not False else ", announced with no runner at work"
    return f"started {clock(whole['seconds'])} after it was written" + (f" ({'; '.join(parts)}{alone})" if parts else alone)
