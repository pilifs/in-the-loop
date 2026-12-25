"""Read a fresh work board at a natural break. No cursor, consumer or private note access."""
from dataclasses import replace
import re
import time

from engine.python.itl_work import Work
from factory.base import pairing
from factory.base.refs import key
from factory.rules import pair_updates as updates, pairs
from factory.services import pair_evidence as evidence

MAX_AGE_MS = 60_000
POLL_SECONDS = 15


def now_ms():
    return time.time_ns() // 1_000_000


def unavailable(problem):
    return dict(schema="factory.pairs.updates/v1", observedAt=now_ms(), cut=None, problems=[problem], updates=None)


def range_problems(authority, cut):
    """Distinguish unreadable ancestry from a known contradiction for this exact range."""
    problems = {}
    for handoff in pairs.handoffs(cut.events):
        if handoff.base and handoff.base != handoff.revision:
            try:
                if not authority.ancestor(handoff.base, handoff.revision):
                    problems[handoff.base, handoff.revision] = "unrelated"
            except evidence.UNREADABLE:
                problems[handoff.base, handoff.revision] = "unreadable"
    return problems


def capture(work, authority, path, repository):
    """Bracket the writer pins with the same work head, including eventless owner changes."""
    for attempt in range(2):
        started, observed = time.monotonic(), now_ms()
        try:
            journal, counts = evidence.history(work, repository, None)
            bindings = tuple(evidence.bindings(work, journal, counts))
            evidence.require(all(e.id == key(["assignment", e.seat, e.team, e.round])
                                 for e in journal.events if e.kind == "PairAssigned"))
            evidence.require(all(b.active_generation > 0 for b in bindings))
            cut = updates.prepare(replace(journal, bindings=bindings))
            line = evidence.writer(authority, *updates.writer_inputs(cut))
            issues = {} if line.problem else range_problems(authority, cut)
            _, _, (status,) = evidence.ask(work, [{"status": {}}], cut)
            evidence.require(status["events"] == cut.seq and status["paused"] is cut.paused)
            if path.read_text().strip() != repository:
                return unavailable("repository-changed")
            if not attempt and line.problem == "writer-moved":
                continue
            result = updates.board(cut, line, observed, issues)
            if not (0 <= now_ms() - observed < MAX_AGE_MS and 0 <= time.monotonic() - started < MAX_AGE_MS / 1000):
                return unavailable("observation-expired")
            return result
        except evidence.Moved:
            continue
    return unavailable("journal-moved")


def read(root):
    try:
        path = pairing.common_dir(root) / "itl/repository"
        repository = path.read_text().strip()
        evidence.require(re.fullmatch("[0-9a-f]{32}", repository))
        work = Work(root, timeout=5, attempts=1)
        return capture(work, evidence.LocalAuthority(root), path, repository)
    except evidence.UNREADABLE:
        return unavailable("source-unavailable")


def watch(root, name, seconds):
    """Read again even at equal event sequence. Never carry a previous answer across a failure."""
    end = time.monotonic() + seconds
    prior = None
    while True:
        result = read(root)
        rows = result["updates"]
        if name and rows:
            rows = [r for r in rows if name in r["open"] or name in r["uncertain"]]
            result = dict(result, updates=rows)
        if not seconds:
            return result
        stamp = tuple(r["material"] for r in rows or ())
        remaining = end - time.monotonic()
        if result["problems"] or any(r["kind"] == "check" for r in rows):
            reason = "check"
        elif not rows:
            reason = "no-assignment"
        elif rows[0]["kind"] in ("blocked", "included"):
            reason = rows[0]["kind"]
        elif prior is not None and stamp != prior:
            reason = "changed"
        elif remaining <= 0:
            reason = "timeout"
        else:
            prior = stamp
            time.sleep(min(POLL_SECONDS, remaining))
            continue
        return dict(result, wait=reason)
