"""The first question of any session."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3

from .. import ROOT
from ..areas import load
from ..run import Answer, command


@command("now", replaces=["brief_queue.py status", "pipeline.py status", "single_run.py list"])
def now():
    """What is running, what waits, and what needs somebody.

    Use `python3 llm-dlc/tools/sync.py writer upcoming` for the integration service's private forecast.
    """
    from . import jobs, queue, runs
    at = datetime.now(timezone.utc)
    briefs = queue.view()
    with live_checks(at) as checked:
        work = jobs.view(for_now=True)
        activity = runs.known()
        checks = checked()
    return assemble(briefs, work, activity, checks)


@contextmanager
def live_checks(at, *, root=None):
    """Keep the job reader on the caller. Join the independent checks even when a job read fails."""
    with ThreadPoolExecutor(max_workers=1) as worker:
        if root is not None:
            # The store guards disclosure before and after the whole read.
            yield worker.submit(live, at, root=root).result
            return

        # Ordinary now still asks for waiting holds after the jobs. If an upstream
        # case became hidden or visible during the overlap, read that section anew.
        from . import results, upstream
        holds = load("held_results").holds

        def policy():
            # Include releases and identities. The same case can be held again during a read.
            return [(row["id"], row["case"], row["state"]) for row in holds(ROOT)]

        before = policy()
        pending = worker.submit(_sections, at)

        def collect():
            checks = pending.result()
            held = results.waiting()
            if policy() != before:
                checks["told"] = upstream.view()
            return dict(checks, held=held)

        yield collect


def live(at, landed=None, *, root=None):
    """These checks are always live, including when comparing providers at one clock."""
    if root is not None and root.resolve() != ROOT:
        raise ValueError("briefing scope differs from the live checkout")
    from . import results
    return dict(_sections(at, landed), held=results.waiting())


def _sections(at, landed=None):
    from . import changes, dark, upstream
    from ..base import decided
    backup = load("factory.services.backup")
    if landed is None:
        landed = changes.line()
    gaps, told = decided.lately(decided.folder(ROOT), at), upstream.view()
    try:
        unsaved = backup.overdue(backup.known(), backup.archived(), at)
    except (OSError, sqlite3.Error) as error:
        unsaved = [f"cannot check the daily backup of itl's journals ({getattr(error, 'strerror', None) or error})"]
    beside, beside_jobs = (load("factory.services." + area).known() for area in ("dark_run", "dark_queue"))
    return dict(at=at, landed=landed, gaps=gaps, told=told, unsaved=unsaved, beside=beside,
                beside_jobs=beside_jobs, dark_lines=dark.line(beside, at, beside_jobs))


def assemble(briefs, work, activity, checks):
    from .. import words
    with words.at(checks["at"]):
        return _answer(briefs, work, activity, **checks)


def _answer(briefs, work, activity, *, at, landed, gaps, held, told, unsaved, beside, beside_jobs, dark_lines):
    from . import changes, jobs, queue, results, runs, upstream
    # A run can appear in both lists. Its own message includes the action to take.
    reported = {row["name"] for row in activity if row.get("needs")}
    remaining = [row for row in briefs["needsAPerson"] if row["run"] not in reported]
    parts = [("Queue", queue.said({**briefs, "needsAPerson": remaining}, short=True)), ("Runs", runs.at_work(activity)),
             ("Jobs", jobs.said(work, groups=3)), ("Changes", changes.said_line(landed)),
             ("Held", results.said(held)), ("Upstream", [upstream.short(told)]), ("Backup", [f"needs a person: {said}" for said in unsaved]),
             ("Record", [gaps] if gaps else []), ("Dark run", dark_lines)]
    lines = [line for _, said in parts for line in said if line.startswith("needs a person")]
    for title, said in parts:
        rest = [line for line in said if not line.startswith("needs a person")]
        lines += [f"{title if i == 0 else '':8} {line}" for i, line in enumerate(rest)]
    return Answer(lines, {"queue": briefs, "runs": activity, "jobs": jobs.open_jobs(work), "line": landed, "held": held, "upstream": upstream.plain(told),
                          "runner": work["runner"], "drain": work.get("drain"), "sources": work.get("sources"), "backup": "\n".join(unsaved) or None, "record": gaps or None,
                          "darkRun": beside, "darkRunJobs": beside_jobs})
