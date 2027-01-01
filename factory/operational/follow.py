"""One owner streams from the ledger. Subscribers read independently and release every snapshot."""

from __future__ import annotations

from contextlib import nullcontext
import time

from factory.operational.revision import Code
from factory.operational import database, disclosure, project, query, source, wake


def ingest(root, *, follow=False, local=False, briefing=False, pairs=False):
    """The supervising process may restart us only after all SQLite and lock handles have closed."""
    try:
        cfg = database.config(root)
        if "writer" not in cfg.sources:
            raise database.Error("writer-not-requested")
        briefing = briefing or "briefing" in cfg.sources
        local = local or briefing or "local" in cfg.sources
        pairs = pairs or "pairs" in cfg.sources
        code = Code(root, local=local, briefing=briefing, pairs=pairs) if follow else None
        path, repo = source.path(root), source.repository(root)
        pair_monitor = nullcontext()
        if pairs:
            from factory.operational.pairs_refresh import Refresh
            pair_monitor = Refresh(root, cfg, repo)
        if local:
            from factory.operational import local_inputs
            from factory.operational.local import Session, warning
        monitor = local_inputs.Tracker(root) if local else nullcontext()
        with database.writer(cfg, code.revision if code else "local", follow) as db, monitor as tracker, pair_monitor as board:
            session = Session(root, repo, tracker, follow=follow, briefing=briefing,
                              max_age=cfg.max_age_seconds) if local else None
            first, retries, woken, problem, withheld = True, 0, False, None, None
            while True:
                paused = session and session.remaining() > 0
                if follow and session and not paused:
                    try:
                        paths = session.paths or local_inputs.watch(root)
                    except database.Error:
                        paths = ()
                    watched = wake.watch(path, paths, extra_fd=lambda: tracker.fd)
                else:
                    watched = wake.watch(path) if follow else nullcontext()
                with watched as wait:
                    if code:
                        code.verify(force=True)
                    before = db.total_changes
                    try:
                        check = code.verify if code else lambda **_: None
                        if board:
                            board.tick(db, once=not follow, check=check)
                        # The first catch-up can outlast a board's entire validity window, here and for the briefing's events.
                        progress = board.between_events(db, check) if board and follow else check
                        project.catch_up(db, root, repo, check=progress)
                        if session:
                            try:
                                refreshed = session.refresh(db, check=progress)
                                if refreshed is not None and problem:
                                    first, problem = True, None
                                if follow and session.withheld != withheld and (session.withheld or refreshed is not None):
                                    withheld = session.withheld
                                    yield {"state": withheld} if withheld else query.read(root)
                            except database.Error as error:
                                # Local observations can be unavailable while the ledger still advances.
                                if not follow or str(error) == "restart-required":
                                    raise
                                note = warning(session.discarded)
                                key = (str(error), bool(note))
                                if problem != key:
                                    problem = key
                                    yield {"state": str(error), **note}
                    except (project.Moved, source.Unavailable):
                        if retries >= 3:
                            raise database.Error("source-busy") from None
                        time.sleep(0.025 * 2**retries)
                        retries += 1
                        continue
                    retries = 0
                    if db.total_changes != before:
                        database.checkpoint(db)
                    if not follow:
                        break
                    if first and not problem:
                        yield query.read(root)
                        first = False
                    if session and (paused != bool(session.remaining()) or
                                    not paused and not problem and paths != session.paths):
                        # Discoveries such as a new spool or attempt need a watch before we can sleep.
                        # During a pause only the ledger should wake us. Check all local inputs when due.
                        continue
                    # An early WAL write can signal before COMMIT. Check once more after it settles.
                    interval = 0.2 if woken else wake.LIVENESS
                    if session and session.remaining():
                        interval = session.wait_time(interval)  # still 0.2 s after a wake: the ledger goes on during a pause
                    elif problem:
                        interval = min(1.0, interval)
                    elif session:
                        interval = session.wait_time(interval)
                    if board:
                        interval = board.wait_time(interval)
                    woken = wait(interval)
        if board and board.state != "published":
            raise database.Error("pairs-reading" if board.state == "reading" else "pairs-unavailable")
        if session and session.withheld:
            raise database.Error(session.withheld)  # asked for with --briefing. The jobs are saved all the same.
        yield query.read(root)
    except database.Error as error:
        yield {"state": str(error)}
    except source.Gap:
        yield {"state": "gap"}
    except (source.Unavailable, OSError):
        yield {"state": "source-unavailable"}


def changes(root, *, after=None, limit=25, follow=False, job=None):
    """Arm before reading. A blocked consumer holds neither a WAL read transaction nor the writer lock."""
    def read_page():
        if job is not None:
            return query.read(root, "result", job=job, history=True, after=after, limit=limit)
        return query.read(root, "changes", after=after, limit=limit)

    if not follow:
        yield read_page()
        return
    try:
        path = database.config(root).path
        first, woken = True, False
        while True:
            with wake.watch(path, disclosure.watch(root)) as wait:
                result = read_page()
                page = result.get("record", result)
                if "after" not in page or result["state"] in ("gap", "unverified"):
                    yield result
                    return
                if first or page["after"] != after:
                    yield result
                    first = False
                after = page["after"]
                if not page["more"]:
                    woken = wait(0.2 if woken else wake.LIVENESS)
    except database.Error as error:
        yield {"state": str(error)}
    except disclosure.Unavailable:
        yield {"state": "policy-unavailable"}
