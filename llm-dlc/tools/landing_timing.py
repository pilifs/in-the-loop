#!/usr/bin/env python3
"""Where a landing spends its time: one record for each attempt, kept with the run.

On 2026-12-04 the landing of jsoup #2615's domain phase was seen still rendering the script inventory 942 seconds
in, and nothing on record said which part of any landing took how long: a landing answered with what it did, never
with what each part cost. Every attempt now leaves one line in the run's own folder

  llm-dlc/loop-summaries/single-RUN/landings.jsonl

whether it landed, found nothing to land, or was refused (a retry is the next line). A line says:

  run, workspace, phase     who was landing: the run, its workspace, and what the queue or the Proof Workflow said
                            of it (the entry, the stage, the case and generation)
  outcome, detail           landed, nothing-to-land, refused (nothing moved), landed-incomplete (the source landed and
                            a later part was refused), failed (an error that is no refusal)
  waitingForWriterSeconds   from asking for the landing writer to holding it: another landing's time, not this one's
  underWriterSeconds        from holding the writer to giving it back: the total the stages are counted against
  outsideWriterSeconds      the rest of the attempt: what the queue did for it before and after
  stages                    each stage once, with its kind, where it ran (before, writer, after) and its seconds
  byKind                    the five kinds a landing has: merge (the rebase or the merge), checks, projections (the
                            files generated from the landed tree, each by name), publication, commits. Each is
                            `measured`, `skipped` (with why: the attempt had no such work), `not reached` (the
                            attempt stopped first) or `not measured` (it ended and nothing timed that kind)
  overhead                  underWriterSeconds and outsideWriterSeconds less their stages: what no stage accounts for
  stopped                   the stage an attempt stopped in, when it stopped in one; its partial time is in `stages`

Each interval is counted once. A stage entered inside another stops the outer one's clock until it ends, so the
seconds of the stages and the overhead add up to the elapsed time exactly. `waits` is a sixth kind for a lock other
than the writer that a stage had to wait for (sync.py's, which another session's commit holds).

landing.py opens the record when nothing else has (`single_run.py land` by hand) and times its own stages. The
brief queue opens it around a land step, so that what it does before and after the writer is in the same record,
and adds what a later step does for the same landing (`following`).

  python3 llm-dlc/tools/landing_timing.py [RUN ...] [--json] [--since TIME]
        every attempt on record in this checkout (or of the runs named), one line each with its kinds, then the
        slowest stage of each and across them all

Standard library only. The clock (`monotonic`) and the time of day (`wall`) are this module's own names, which a
test replaces.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "landing-attempt/v1"
FILE = "landings.jsonl"
KINDS = ("merge", "checks", "projections", "publication", "commits")
WAITS = "waits"
REPO = Path(__file__).resolve().parents[2]


def monotonic() -> float:
    return time.monotonic()


def wall() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Stage:
    """One stage under way. It may be named again while it runs: a merge that turns out to be a move forward, or
    to be only the question whether there is anything to land."""

    def __init__(self, kind: str, name: str, where: str, now: float):
        self.kind, self.name, self.where = kind, name, where
        self.seconds, self.resumed = 0.0, now

    def rename(self, name: str, kind: str | None = None) -> None:
        self.name, self.kind = name, kind or self.kind


class Attempt:
    """The record of one landing attempt while it is made. Nothing here can fail a landing: a record that cannot be
    written is said in the summary and nowhere else."""

    def __init__(self, directory: Path | str | None, *, run: str, workspace: str | None = None, phase: dict | None = None,
                 attempt: str | None = None, continues: bool = False):
        self.directory = Path(directory) if directory else None
        self.id = attempt or uuid.uuid4().hex[:12]
        self.run, self.workspace, self.phase = run, workspace, dict(phase or {})
        self.continues = continues
        self.opened, self.opened_at = monotonic(), wall()
        self.asked = self.acquired = None
        self.waiting = self.under = 0.0
        self.took_writer = False
        self.stack: list[Stage] = []
        self.rows: list[dict] = []
        self.landed = self.outcome = self.detail = self.stopped = self.problem = None
        self.record = None

    # The writer: asked for, held, given back. The stages between `holds` and `released` are the landing's own.
    def asks(self) -> None:
        self.asked = monotonic()

    def holds(self) -> None:
        now = monotonic()
        self.waiting += now - (self.asked if self.asked is not None else now)
        self.asked, self.acquired, self.took_writer = None, now, True

    def released(self) -> None:
        if self.acquired is not None:
            self.under += monotonic() - self.acquired
            self.acquired = None

    def where(self) -> str:
        return "writer" if self.acquired is not None else "after" if self.took_writer else "before"

    @contextlib.contextmanager
    def stage(self, kind: str, name: str):
        now = monotonic()
        if self.stack:  # the outer stage's clock stops here: an interval belongs to the innermost stage alone
            self.stack[-1].seconds += now - self.stack[-1].resumed
        stage = Stage(kind, name, self.where(), now)
        self.stack.append(stage)
        state = "measured"
        try:
            yield stage
        except BaseException as exc:
            state = "stopped"
            if self.stopped is None:
                self.stopped = {"kind": stage.kind, "name": stage.name, "where": stage.where}
                self.problem = str(exc)
            raise
        finally:
            now = monotonic()
            stage.seconds += now - stage.resumed
            self.stack.pop()
            if self.stack:
                self.stack[-1].resumed = now
            self._row(stage.kind, stage.name, stage.where, state, stage.seconds)

    def _row(self, kind, name, where, state, seconds=None, why=None) -> None:
        row = next((r for r in self.rows if (r["kind"], r["name"], r["where"]) == (kind, name, where)), None)
        if row is None:
            row = {"kind": kind, "name": name, "where": where, "state": state}
            self.rows.append(row)
        if state == "skipped":
            if row["state"] == "skipped":
                row["why"] = why
            return
        if row["state"] == "skipped":  # it ran after all
            row.pop("why", None)
            row["state"] = state
        elif state == "stopped":
            row["state"] = "stopped"
        row["seconds"] = round(row.get("seconds", 0.0) + seconds, 3)
        row["times"] = row.get("times", 0) + 1

    def skip(self, kind: str, name: str, why: str) -> None:
        """The attempt has no work of this stage, and here is why: not a measurement of zero, and not a gap."""
        self._row(kind, name, self.where(), "skipped", why=why)

    def identify(self, **fields) -> None:
        self.phase.update({k: v for k, v in fields.items() if v is not None})

    def note_landed(self, how: str) -> None:
        """The line has the work from here: a later problem leaves the landing incomplete, not refused."""
        self.landed = how

    def _outcome(self) -> str:
        if self.outcome:
            return self.outcome
        if self.problem:
            return "landed-incomplete" if self.landed else "stopped" if self.continues else "refused"
        if self.landed:
            return "nothing-to-land" if self.landed.startswith("nothing to land") else "landed"
        return "continued" if self.continues else "no landing"

    def summary(self) -> dict:
        """The attempt as it stands: its record once it is closed, and before that what is known so far."""
        now = monotonic()
        under = self.under + (now - self.acquired if self.acquired is not None else 0.0)
        waiting = self.waiting + (now - self.asked if self.asked is not None else 0.0)
        total = now - self.opened
        outside = total - under - waiting
        rows = [dict(r) for r in self.rows]
        measured = lambda where: sum(r.get("seconds", 0.0) for r in rows if (r["where"] == "writer") == where)  # noqa: E731
        outcome = self._outcome()
        by_kind = {}
        for kind in (*KINDS, *sorted({r["kind"] for r in rows} - set(KINDS))):
            mine = [r for r in rows if r["kind"] == kind]
            ran = [r for r in mine if r["state"] != "skipped"]
            if ran:
                names = {}
                for r in ran:
                    names[r["name"]] = round(names.get(r["name"], 0.0) + r["seconds"], 3)
                by_kind[kind] = {"state": "measured", "seconds": round(sum(names.values()), 3), "stages": names}
            elif mine:
                by_kind[kind] = {"state": "skipped", "why": "; ".join(dict.fromkeys(r["why"] for r in mine))}
            else:
                by_kind[kind] = {"state": "not reached" if self.problem else "not measured"}
        out = {"schema": SCHEMA, "attempt": self.id, **({"continues": True} if self.continues else {}),
               "run": self.run, **({"workspace": self.workspace} if self.workspace else {}),
               **({"phase": self.phase} if self.phase else {}),
               "opened": self.opened_at, "outcome": outcome, **({"detail": self.detail} if self.detail else {}),
               "tookWriter": self.took_writer,
               "waitingForWriterSeconds": round(waiting, 3) if self.took_writer or waiting else None,
               "underWriterSeconds": round(under, 3) if self.took_writer else None,
               "outsideWriterSeconds": round(outside, 3),
               "stages": rows, "byKind": by_kind,
               "overhead": {"underWriterSeconds": round(under - measured(True), 3) if self.took_writer else None,
                            "outsideWriterSeconds": round(outside - measured(False), 3)},
               **({"stopped": {**self.stopped, "problem": (self.problem or "")[:600]}} if self.stopped else
                  {"stopped": {"problem": self.problem[:600]}} if self.problem else {})}
        out["slowest"] = slowest(out)
        return out

    def close(self, outcome: str | None = None, detail: str | None = None) -> dict:
        if self.record is not None:
            return self.record
        self.released()
        self.outcome = outcome or self._outcome()
        self.detail = detail or self.detail or (self.problem or "")[:600] or self.landed
        self.record = self.summary()
        self.record["closed"] = wall()
        if self.directory is not None:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                with open(self.directory / FILE, "a") as f:
                    f.write(json.dumps(self.record, sort_keys=True) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                self.record["file"] = str(self.directory / FILE)
            except OSError as exc:
                self.record["recordProblem"] = f"the attempt's timing could not be kept: {exc}"
        return self.record


# The attempt being made, for the thread making it: a landing is one at a time by its writer, but two threads of one
# process may each be asking for that writer, and each has its own record.
_OPEN = threading.local()


def active() -> Attempt | None:
    return getattr(_OPEN, "attempt", None)


@contextlib.contextmanager
def attempt(directory, *, run: str, workspace: str | None = None, phase: dict | None = None, following: bool = False):
    """The record of the landing attempt under way, opened here unless a caller further out opened it (the queue's
    land step around landing.land): then it is theirs, and they close it. FOLLOWING: a later step's work for the
    landing this run made last (a review's publication, the checkpoint), kept as a second line of that attempt."""
    outer = active()
    if outer is not None:
        outer.workspace = outer.workspace or workspace
        outer.identify(**(phase or {}))
        yield outer
        return
    try:
        last = (read(directory) or [None])[-1] if following and directory else None
    except Exception:  # a record that cannot be read is not continued: a new attempt's line, and the step goes on
        last = None
    mine = _OPEN.attempt = Attempt(directory, run=run, workspace=workspace or (last or {}).get("workspace"),
                            phase={**((last or {}).get("phase") or {}), **(phase or {})},
                            attempt=(last or {}).get("attempt"), continues=bool(last))
    try:
        yield mine
    except BaseException as exc:
        if mine.problem is None:
            mine.problem = str(exc)
        # A refusal is a Problem (run_common's, a tool's own). Anything else is an error, and is called one.
        mine.close(None if type(exc).__name__ == "Problem" or mine.landed else "failed")
        raise
    else:
        if mine.stopped is not None:  # a stage's problem that its caller handled: the stage stays marked, the attempt went on
            mine.stopped = mine.problem = None
        mine.close()
    finally:
        _OPEN.attempt = None


@contextlib.contextmanager
def stage(kind: str, name: str):
    """A stage of the attempt under way; nothing at all when no attempt is open (a function of landing.py called
    alone)."""
    current = active()
    if current is None:
        yield Stage(kind, name, "writer", 0.0)
        return
    with current.stage(kind, name) as s:
        yield s


def skip(kind: str, name: str, why: str) -> None:
    if active() is not None:
        active().skip(kind, name, why)


def identify(**fields) -> None:
    if active() is not None:
        active().identify(**fields)


def note_landed(how: str) -> None:
    if active() is not None:
        active().note_landed(how)


def slowest(record: dict) -> dict | None:
    """The stage an attempt spent most of its time in, or what no stage accounts for when that is more."""
    ran = [{"kind": r["kind"], "name": r["name"], "where": r["where"], "seconds": r["seconds"]}
           for r in record.get("stages", []) if r.get("seconds") is not None]
    for where, key in (("writer", "underWriterSeconds"), ("outside the writer", "outsideWriterSeconds")):
        left = (record.get("overhead") or {}).get(key)
        if left:
            ran.append({"kind": "overhead", "name": "no stage accounts for it", "where": where, "seconds": left})
    return max(ran, key=lambda r: r["seconds"], default=None)


def brief(record: dict) -> dict:
    """What a caller prints or logs of an attempt: its totals and each kind in a word, not every stage."""
    return {"attempt": record["attempt"], "outcome": record["outcome"],
            "waitingForWriterSeconds": record["waitingForWriterSeconds"],
            "underWriterSeconds": record["underWriterSeconds"], "outsideWriterSeconds": record["outsideWriterSeconds"],
            "byKind": {k: v["seconds"] if v["state"] == "measured" else v["state"] for k, v in record["byKind"].items()},
            "overhead": record["overhead"], "slowest": record.get("slowest"),
            **({"stopped": record["stopped"]} if record.get("stopped") else {}),
            **({k: record[k] for k in ("file", "recordProblem") if k in record})}


def lines(directory: Path | str) -> list[dict]:
    try:
        text = (Path(directory) / FILE).read_text()
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line cut off by a crash is no attempt
        if isinstance(row, dict) and row.get("schema") == SCHEMA and whole(row):
            out.append(row)
    return out


def whole(row: dict) -> bool:
    """Whether a line has what its readers index: one written by other code, or by hand, with the schema's name and
    without a field is no attempt, and reading it must not fail the landing step that looks at the last one."""
    overhead = row.get("overhead")
    return (isinstance(row.get("attempt"), str) and isinstance(row.get("stages"), list) and isinstance(row.get("byKind"), dict)
            and all(isinstance(s, dict) and {"kind", "name", "where"} <= set(s) for s in row["stages"])
            and all(isinstance(k, dict) and "state" in k and (k["state"] != "measured" or isinstance(k.get("stages"), dict))
                    for k in row["byKind"].values())
            and isinstance(row.get("outsideWriterSeconds"), (int, float)) and isinstance(overhead, dict)
            and isinstance(overhead.get("outsideWriterSeconds"), (int, float)))


def read(directory: Path | str) -> list[dict]:
    """A run's attempts in order, each with what later steps added to it (`continued`), its stages and kinds summed
    over all of its lines."""
    folded: dict[str, dict] = {}
    for row in lines(directory):
        first = folded.get(row["attempt"])
        if first is None or not row.get("continues"):
            folded[row["attempt"]] = {**row, "continued": 0}
            continue
        first["continued"] += 1
        first["closed"] = row.get("closed", first.get("closed"))
        first["outsideWriterSeconds"] = round(first["outsideWriterSeconds"] + row["outsideWriterSeconds"], 3)
        first["overhead"]["outsideWriterSeconds"] = round(first["overhead"]["outsideWriterSeconds"] + row["overhead"]["outsideWriterSeconds"], 3)
        first["stages"] = first["stages"] + [{**s, "where": "after"} for s in row["stages"]]
        for kind, said in row["byKind"].items():
            had = first["byKind"].get(kind, {"state": "not measured"})
            if said["state"] == "measured":
                stages = {**(had.get("stages") or {})}
                for name, seconds in said["stages"].items():
                    stages[name] = round(stages.get(name, 0.0) + seconds, 3)
                first["byKind"][kind] = {"state": "measured", "seconds": round(sum(stages.values()), 3), "stages": stages}
            elif had["state"] != "measured" and said["state"] == "skipped":
                first["byKind"][kind] = said
        if row.get("stopped") and not first.get("stopped"):
            first["stopped"] = row["stopped"]
            first["after"] = "stopped"
        first["slowest"] = slowest(first)
    return list(folded.values())


def wave(root: Path | str = REPO, runs: list[str] | None = None, since: str | None = None) -> list[dict]:
    """Every attempt on record in a checkout, oldest first: of the runs named, or of all of them."""
    base = Path(root) / "llm-dlc" / "loop-summaries"
    folders = [base / f"single-{name}" for name in runs] if runs else sorted(base.glob("single-*"))
    found = [a for folder in folders for a in read(folder)]
    return sorted((a for a in found if not since or a["opened"] >= since), key=lambda a: a["opened"])


def across(attempts: list[dict]) -> dict:
    """A set of attempts as one: each kind's seconds over the attempts that measured it and how many did not, the
    slowest stage anywhere, and the attempt that held the writer longest."""
    kinds = {}
    for kind in dict.fromkeys([*KINDS, *(k for a in attempts for k in a["byKind"])]):
        said = [a["byKind"].get(kind, {"state": "not measured"}) for a in attempts]
        measured = [s["seconds"] for s in said if s["state"] == "measured"]
        kinds[kind] = {"seconds": round(sum(measured), 3), "measuredIn": len(measured),
                       **{state.replace(" ", "_"): n for state in ("skipped", "not reached", "not measured")
                          if (n := sum(1 for s in said if s["state"] == state))}}
    stages = [{**a["slowest"], "run": a["run"], "attempt": a["attempt"]} for a in attempts if a.get("slowest")]
    held = [a for a in attempts if a.get("underWriterSeconds") is not None]
    return {"attempts": len(attempts), "outcomes": {o: sum(1 for a in attempts if a["outcome"] == o)
                                                    for o in dict.fromkeys(a["outcome"] for a in attempts)},
            "waitingForWriterSeconds": round(sum(a.get("waitingForWriterSeconds") or 0 for a in attempts), 3),
            "underWriterSeconds": round(sum(a["underWriterSeconds"] for a in held), 3),
            "outsideWriterSeconds": round(sum(a["outsideWriterSeconds"] for a in attempts), 3),
            "unaccountedSeconds": round(sum((a["overhead"]["underWriterSeconds"] or 0) + a["overhead"]["outsideWriterSeconds"]
                                            for a in attempts), 3),
            "byKind": kinds, "slowestStage": max(stages, key=lambda s: s["seconds"], default=None),
            "longestUnderWriter": (lambda a: {"run": a["run"], "attempt": a["attempt"], "seconds": a["underWriterSeconds"]})(
                max(held, key=lambda a: a["underWriterSeconds"])) if held else None}


def seconds(value) -> str:
    return "-" if value is None else f"{value:.1f}s"


def shown(attempts: list[dict]) -> str:
    if not attempts:
        return "no landing attempt is on record here (llm-dlc/loop-summaries/single-*/landings.jsonl)"
    out = []
    for a in attempts:
        phase = a.get("phase") or {}
        who = " ".join(filter(None, [a["run"], phase.get("stage") and f"({phase['stage']} phase)", phase.get("entry") and f"of {phase['entry']}"]))
        kinds = ", ".join(f"{k} {seconds(a['byKind'][k]['seconds']) if a['byKind'][k]['state'] == 'measured' else a['byKind'][k]['state']}"
                          for k in dict.fromkeys([*KINDS, *a["byKind"]]) if k in a["byKind"])
        slow = a.get("slowest")
        out.append(f"{a['opened']}  {who}: {a['outcome']}; waited {seconds(a['waitingForWriterSeconds'])} for the writer, "
                   f"held it {seconds(a['underWriterSeconds'])}, {seconds(a['outsideWriterSeconds'])} outside it\n"
                   f"    {kinds}; no stage accounts for {seconds(a['overhead']['underWriterSeconds'])} under the writer and "
                   f"{seconds(a['overhead']['outsideWriterSeconds'])} outside it\n"
                   + (f"    slowest: {slow['kind']}/{slow['name']} {seconds(slow['seconds'])}\n" if slow else "")
                   + (f"    stopped in {a['stopped'].get('kind', 'no stage')}/{a['stopped'].get('name', '')}: "
                      f"{a['stopped']['problem'].splitlines()[0][:200] if a['stopped']['problem'] else ''}\n" if a.get("stopped") else ""))
    whole = across(attempts)
    slow = whole["slowestStage"]
    out.append(f"{whole['attempts']} attempt(s): " + ", ".join(f"{n} {o}" for o, n in whole["outcomes"].items())
               + f"; {seconds(whole['underWriterSeconds'])} under the writer, {seconds(whole['waitingForWriterSeconds'])} waiting for it\n"
               + "    " + ", ".join(f"{k} {seconds(v['seconds'])} in {v['measuredIn']}" for k, v in whole["byKind"].items())
               + (f"\n    slowest stage: {slow['kind']}/{slow['name']} {seconds(slow['seconds'])}, in {slow['run']}" if slow else ""))
    return "\n".join(out)


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("runs", nargs="*", metavar="RUN")
    p.add_argument("--json", action="store_true")
    p.add_argument("--since", metavar="TIME", help="attempts opened at or after this time (2026-12-04T10:00:00Z)")
    a = p.parse_args(argv)
    found = wave(root, a.runs or None, a.since)
    print(json.dumps({"attempts": found, "across": across(found)}, indent=1) if a.json else shown(found))
    return 0


if __name__ == "__main__":
    sys.exit(main())
