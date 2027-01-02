"""Opt-in local observations. The live pipeline owns the decision, the ledger owns admissions."""

from __future__ import annotations

from contextlib import contextmanager
import json
import socket
import sqlite3
import time

from factory.base.refs import encoded, key
from factory.operational import attempt_history, catalog, database, disclosure, local_inputs, local_views as views, observe, project, source


def scope_of(root, repo):
    return repo + ":" + key([socket.gethostname(), str(root.resolve())])


@contextmanager
def checked():
    """Keep all local paths, runner diagnostics and untrusted source content inside the observer."""
    try:
        yield
    except (KeyError, TypeError, ValueError, OSError, AttributeError, RecursionError, OverflowError, sqlite3.Error):
        raise database.Error("local-unavailable") from None


def _anchor(db, repo):
    position = project.get(db, "positions", repo)
    if not position or project.get(db, "gaps", repo):
        raise database.Error("writer-incomplete")
    counts = catalog.counts(db, repo) if database.version(db) >= 2 else None
    if counts is None:
        raise database.Error("rebuild-required")
    return database.instance(db), position["line"], counts["last"]


def _bound(header, anchor):
    return (header["instance"], header["line"], header["observation"]) == anchor


def _project(root, scope, cut, at, *, last=None, order=None):
    view = observe.read(root, cut.heads, at=at, sides=cut.changes, last=last, order=order)
    return views.project_view(scope, cut, view)


def _jobs(db, scope):
    return {views.decode("jobs_by_state", scope, row[0])["job"] for row in db.execute(
        "SELECT doc FROM jobs_by_state WHERE key>=? AND key<?", (scope + ":", scope + ";"))}


WARN_AFTER = 3


def discards(db, scope):
    row = db.execute("SELECT doc FROM metadata WHERE key=?", ("discards:" + scope,)).fetchone()
    if row:
        try:
            doc = json.loads(row[0])
            if not isinstance(doc, dict):
                raise ValueError
        except (ValueError, RecursionError):
            raise database.Error("bad-document") from None
        if doc.get("instance") == database.instance(db):
            count = doc.get("discarded")
            if type(count) is not int or count < 1:
                raise database.Error("bad-document")
            return count
    return 0


def warning(count):
    return dict(warning="repeated-discards", discarded=count) if count >= WARN_AFTER else {}


class Session:
    """Own transient watches only while ingesting. A liveness check never replays the job tree."""

    def __init__(self, root, repo, tracker, *, follow=False, briefing=False, max_age=60):
        self.root, self.repo, self.tracker = root, repo, tracker
        self.scope = scope_of(root, repo)
        self.jobs, self.paths = set(), []
        self.deadline = None
        self.started = False
        self.follow, self.last = follow, {}
        self.briefing, self.activity_stamp = briefing, None
        self.order = None
        if briefing:
            from factory.operational.job_order import Order
            self.order = Order(self.scope)
        self.withheld = None  # why the last pass left the briefing's own records out
        self.max_age = max_age
        self.resume_at = self.tried_at = 0
        self.tried_anchor = None
        self.discarded = 0

    def remaining(self):
        delay = max(0, self.resume_at - time.monotonic())
        # Bypass the pause once for a newly due collection window, even after a failed reading.
        if self.deadline is not None and self.deadline > self.tried_at:
            delay = min(delay, max(0, self.deadline - time.time()))
        return delay

    def wait_time(self, interval):
        if self.briefing:
            interval = min(interval, self.max_age / 2)
        if delay := self.remaining():
            return min(interval, delay)
        if self.deadline is None:
            return interval
        return max(0, min(interval, self.deadline - time.time()))

    def refresh(self, db, *, check=lambda **_: None):
        """One observation is atomic. If its inputs moved, leave the prior cut wholly visible."""
        with checked():
            self.withheld = None
            if self.briefing:
                database.enable_briefing(db)
                self._records(lambda: self._events(db, check))
            return self._refresh(db, check)

    def _events(self, db, check):
        from factory.operational import activity_events
        try:
            activity_events.catch_up(db, self.root, self.repo, project.get(db, "positions", self.repo), check=check)
        except source.Gap:
            raise database.Error("activity-gap") from None

    def _records(self, ask):
        """Only the briefing needs briefs, runs and their events. A fault in them withholds the briefing and leaves
        the jobs observed. Its reader refuses by itself, since the saved cut names another job observation or position."""
        if not self.briefing or self.withheld:
            return None
        try:
            return ask()
        except database.Error as error:
            if str(error) == "restart-required":
                raise
            self.withheld, self.activity_stamp = str(error), None
            return None

    def _stamp(self):
        def ask():
            from factory.operational import activity  # only when asked for: nothing watches its code for a follower of the jobs alone
            return activity.stamp(self.root)
        return self._records(ask)

    def _documents(self, stamp):
        def ask():
            from factory.operational import activity, briefing
            docs = briefing.prepare(self.root, self.scope, self.last, self.tracker.result_owners)
            docs["job_order"] = self.order.rows
            if activity.stamp(self.root) != stamp:
                raise database.Error("activity-changed")
            return docs
        return self._records(ask)

    def _paths(self, cut, jobs):
        def ask():
            from factory.operational import activity
            return activity.paths(self.root)
        return [*cut.paths, *attempt_history.paths(cut.state, jobs), *(self._records(ask) or ())]

    def _refresh(self, db, check):
        anchor = _anchor(db, self.repo)
        if self.remaining() and anchor == self.tried_anchor:
            return None  # No probe or change to the pending warning during a pause.
        database.enable_local(db)
        scope = self.scope
        previous = views.get(db, "workspaces", scope)
        if not self.started:
            self.jobs = _jobs(db, scope)
        at, began = time.time(), time.monotonic()
        cut = self.tracker.probe()
        if (self.started and not self.discarded and previous and _bound(previous, anchor) and previous["stamp"] == cut.stamp
                and (self.deadline is None or at < self.deadline)):
            attempts = attempt_history.prepare(db, scope, cut.state, jobs=self.jobs)
            if not attempts.changed:
                stamp = self._stamp()
                if stamp and stamp != self.activity_stamp:
                    # A run writes its record every few seconds. The jobs were just found unchanged, so read only the records.
                    with self._pausing(began):
                        self.tried_anchor, self.tried_at = anchor, at
                        self._reread(db, previous, at, stamp, check, cut.fixed_inputs)
                elif stamp and self.follow:
                    from factory.operational import briefing
                    check()
                    briefing.rechecked(db, scope, previous, stamp, at, self.max_age)
                self.paths = self._paths(cut, self.jobs)
                return False

        self.tried_anchor, self.tried_at = anchor, at
        with self._pausing(began):
            return self._read(db, check, anchor, previous, at, cut)

    @contextmanager
    def _pausing(self, began):
        try:
            yield
        finally:
            if self.follow:
                end = time.monotonic()
                self.resume_at = end + min(15.0, max(1.0, 3 * (end - began)))

    def _reread(self, db, previous, at, stamp, check, fixed_inputs):
        """Join new brief and run records to the job observation that still holds. Records that move meanwhile wait for the next look."""
        from factory.operational import briefing
        docs = self._documents(stamp)
        if docs is None:
            return
        check()
        with db:
            db.execute("BEGIN IMMEDIATE")
            if previous != views.get(db, "workspaces", self.scope):
                raise project.Moved
            briefing.publish(db, self.scope, docs, encoded(previous), stamp, verified=at, fixed_inputs=fixed_inputs)
        self.activity_stamp = stamp

    def _read(self, db, check, anchor, previous, at, cut):
        scope = self.scope
        before = views.snapshot(db, scope)
        if self.order:
            self.order.begin()
        after, jobs, deadline = _project(self.root, scope, cut, at, last=self.last, order=self.order)
        if self.order:
            self.order.finish()
        selection = self.jobs | jobs if self.started else None
        attempts = attempt_history.prepare(db, scope, cut.state, jobs=selection)
        # After the jobs, which take most of the time: a run that writes its record meanwhile does not cost the reading.
        stamp = self._stamp()
        docs = self._documents(stamp)
        paths = self._paths(cut, jobs)
        if cut.stamp != self.tracker.probe().stamp or deadline is not None and time.time() >= deadline:
            with db:
                db.execute("BEGIN IMMEDIATE")
                self.discarded = discards(db, scope) + 1
                doc = dict(type="metadata", version=1, instance=anchor[0], discarded=self.discarded)
                db.execute("INSERT OR REPLACE INTO metadata VALUES (?,?)", ("discards:" + scope, encoded(doc)))
            raise database.Error("inputs-moved")
        check(force=True)  # The stamp can name code that landed after the last look at it. This process still has the old rules.
        instance, line, last = anchor
        header = views.document("workspaces", scope, instance=instance, line=line, observation=last,
                                full_scan=previous["full_scan"] if selection is not None else at,
                                observed=at, stamp=cut.stamp, fingerprint=key(after), deadline=deadline,
                                total=sum(views.decode("jobs_by_state", scope, v)["state"] in views.OPEN
                                          for v in after["jobs_by_state"].values()),
                                heads=len(cut.heads), sides=len(cut.sides))
        with db:
            db.execute("BEGIN IMMEDIATE")
            if _anchor(db, self.repo) != anchor or previous != views.get(db, "workspaces", scope):
                raise project.Moved
            views.replace(db, before, after)
            if docs is not None and not self.withheld:
                from factory.operational import briefing
                briefing.publish(db, scope, docs, header, stamp, fixed_inputs=cut.fixed_inputs)
            attempts.apply(db)
            db.execute("INSERT OR REPLACE INTO workspaces VALUES (?,?)", (scope + ":", header))
            db.execute("DELETE FROM metadata WHERE key=?", ("discards:" + scope,))
        self.discarded = 0
        self.jobs, self.deadline, self.started = jobs, deadline, True
        self.paths, self.activity_stamp = paths, None if self.withheld else stamp
        return True


def header(db, scope):
    return views.get(db, "workspaces", scope) if database.has_local(db) else None


def _coverage(row, max_age, *, now):
    age = round(now - row["observed"], 3)
    expired = row["deadline"] is not None and now >= row["deadline"]
    return dict(state="deadline-reached" if expired else "stale" if age < 0 or age > max_age else "observed",
                observed_at=row["observed"], age_seconds=age, line=row["line"], catalog_position=row["observation"])


def summary(db, root, repo, cfg):
    scope = scope_of(root, repo)
    row = header(db, scope)
    count = discards(db, scope)
    if not row:
        return {"state": "local-unread", "discarded": count, **warning(count)} if count else None
    result = _coverage(row, cfg.max_age_seconds, now=time.time())
    result.update(discarded=count)
    result.update(warning(count))
    try:
        if not _bound(row, _anchor(db, repo)):
            result["state"] = "inputs-changed"
    except database.Error:
        result["state"] = "unverified"
    return result


def _compare(root, cfg, repo):
    scope = scope_of(root, repo)
    with database.reader(cfg) as db:
        db.execute("BEGIN")
        saved = header(db, scope)
        if not saved:
            raise database.Error("local-unread")
        if not _bound(saved, _anchor(db, repo)):
            raise database.Error("inputs-changed")
        stored = views.snapshot(db, scope)
        retained = attempt_history.stored_stamp(db, scope)
        db.execute("COMMIT")
    with local_inputs.Tracker(root) as tracker:
        cut = tracker.probe()
        if cut.stamp != saved["stamp"]:
            raise database.Error("inputs-changed")
        fresh, _, _ = _project(root, scope, cut, saved["observed"])
        with database.reader(cfg) as db:
            seen = attempt_history.prepare(db, scope, cut.state).stamp
            if (header(db, scope) != saved or not _bound(saved, _anchor(db, repo))
                    or tracker.probe().stamp != cut.stamp):
                raise database.Error("inputs-moved")
    different = [table for table in views.OBSERVED if stored[table] != fresh[table]]
    if (key(fresh) != saved["fingerprint"] or saved["total"] != sum(
            views.decode("jobs_by_state", scope, row)["state"] in views.OPEN
            for row in fresh["jobs_by_state"].values())):
        different.append("workspaces")
    if retained != seen:
        different.append("attempts")
    return dict(state="different" if different else "agrees", compared_at=saved["observed"], differences=different)


def compare(root):
    try:
        with checked():
            policy = disclosure.read(root)
            result = _compare(root, database.config(root), source.repository(root))
            if disclosure.read(root).stamp != policy.stamp:
                return {"state": "policy-changed"}
            return {"state": result["state"], "restricted": True} if policy.restricted else result
    except database.Error as error:
        return {"state": str(error)}
    except disclosure.Unavailable:
        return {"state": "policy-unavailable"}
    except (source.Gap, source.Unavailable):
        return {"state": "source-unavailable"}
