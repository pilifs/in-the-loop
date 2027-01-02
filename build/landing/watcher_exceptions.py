"""Local exception history for a trusted watcher. No intake, admission, messaging or live default."""
from __future__ import annotations

from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

from factory.base.refs import encoded, full_sha, key


# Kind, next owner, next action, independent evidence required. No caller-supplied prose.
ROUTES = {
    "authored": ("watcher", "recheck-conflict", "clean-preview-or-receipt"),
    "generated": ("pair", "repair-generator-inputs", "regeneration-verified"),
    "trace": ("watcher", "reconcile-trace-inputs", "custody-verified"),
    "check": ("pair", "diagnose-failed-check", "check-passed"),
    "review": ("reviewer", "review-exact-scope", "current-clear-verdict"),
    "policy": ("Filip", "decide-policy", "recorded-person-decision"),
    "release": ("Filip", "decide-release", "recorded-person-decision"),
    "hold": ("Filip", "follow-hold-procedure", "authoritative-hold-release"),
    "unknown-effect": ("watcher", "reconcile-attempt", "verified-writer-outcome"),
}
# A source repair remains the watcher's responsibility. A committed resolution re-enters
# the ordinary runner as new work. A notice can never make a revision eligible.
STEPS = {
    "prepared": ("watcher", "resolve-pinned-parents", "verified-resolution"),
    "generated-pending": ROUTES["generated"],
    "dirty": ("watcher", "preserve-and-inspect-edits", "clean-workspace-and-receipt"),
    "committed": ("watcher", "return-delta-to-runner", "delta-checked-reviewed-and-gated"),
    "moved": ("watcher", "recheck-current-line", "fresh-preview"),
    "reconcile": ROUTES["unknown-effect"],
    "blocked": ("watcher", "recheck-prerequisites", "fresh-gates"),
    "edited": ("watcher", "verify-and-commit-whole-merge", "verified-resolution"),
    "retained": ("watcher", "inspect-later-edits", "clean-workspace-and-receipt"),
}
REASONS = {
    "authored": ("source-conflict",),
    "generated": ("generator-pending", "render-failed"),
    "trace": ("missing-input", "conflicting-input"),
    "check": ("failed", "incomplete"),
    "review": ("missing", "changes", "conditional", "withdrawn", "undecided", "stale", "conflict"),
    "policy": ("decision-required",),
    "release": ("decision-required",),
    "hold": ("held",),
    "unknown-effect": ("receipt-unknown", "outcome-uncertain"),
}
FINAL = {"recheck", "accepted", "satisfied"}
LABEL = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}"


def require(ok, reason="invalid watcher evidence"):
    if not ok:
        raise ValueError(reason)


def _text(value, pattern):
    require(isinstance(value, str) and re.fullmatch(pattern, value))
    return value


def digest(value):
    return _text(value, r"[a-f0-9]{64}")


def member(row):
    """Select the common v1 fields from a trusted observation. Ignore all messages and suggestions."""
    require(type(row) is dict and type(row.get("version")) is int and row["version"] == 1)
    require({"repository", "assignment", "reviewers", "handoff", "scope", "edition", "base",
             "revision", "expectedLine", "evidence"} <= row.keys(), "incomplete watcher evidence")
    fields = {k: _text(row.get(k), LABEL) for k in ("team", "round", "phase")}
    edition = row["edition"]
    fields.update(base=full_sha(row["base"]), edition=digest(edition) if edition is not None else None)
    require(row["scope"] == key(fields), "scope does not match its basis")
    reviewers = row["reviewers"]
    require(type(reviewers) is list and len(reviewers) <= 32)
    require([digest(r) for r in reviewers] == sorted(set(reviewers)))
    worker, handoff = row["assignment"], row["handoff"]
    require(worker not in reviewers)
    return dict(version=1, **fields, repository=_text(row["repository"], "[a-f0-9]{32}"),
                assignment=digest(worker) if worker is not None else None, reviewers=list(reviewers),
                handoff=_text(handoff, "[a-f0-9]{32}([a-f0-9]{32})?") if handoff is not None else None,
                scope=row["scope"], revision=full_sha(row["revision"]), expectedLine=full_sha(row["expectedLine"]),
                evidence=digest(row["evidence"]))


def identity(pin, kind, subject):
    """Same question on the same worker revision survives a tip move or a changed verdict."""
    require(isinstance(kind, str) and kind in ROUTES)
    return key([pin["repository"], pin["assignment"], pin["scope"], pin["revision"], kind, digest(subject)])


def deferred(records, repository, parents):
    """Return only exclusions, never a list cleared to land. PARENTS is the runner's verified DAG."""
    blocked = {}
    for row in records:
        # A retained, dirty checkout needs attention even though its receipt is proven.
        if row["member"]["repository"] == repository and row["disposition"] not in FINAL | {"retained"}:
            for revision in (row["member"]["revision"], row.get("repair", {}).get("candidate")):
                if revision:
                    blocked.setdefault(revision, set()).add(row["id"])
    changed = True
    while changed:
        changed = False
        for revision, prior in parents.items():
            reasons = set().union(*(blocked.get(p, ()) for p in prior))
            if not reasons.issubset(blocked.get(revision, set())):
                blocked.setdefault(revision, set()).update(reasons)
                changed = True
    return {sha: sorted(ids) for sha, ids in blocked.items() if sha in parents}


def _notice(row):
    # Never expose paths, diffs, labels, report text, case data, Git IDs or a supplied reason.
    return {k: row[k] for k in ("id", "notice", "kind", "reason", "owner", "next", "clears")}


class Book:
    """One private directory, one append-only history. Readers must already have watcher access."""

    def __init__(self, directory, *, create=False):
        home = Path(directory)
        require(home.is_absolute() and home.resolve() == home, "private absolute folder required")
        if create:
            home.mkdir(mode=0o700, exist_ok=True)
        info = home.stat()
        require(info.st_uid == os.getuid() and not info.st_mode & 0o077, "private folder required")
        self.path = home / "exceptions.sqlite"
        flags = os.O_RDWR | os.O_NOFOLLOW | (os.O_CREAT | os.O_EXCL if create else 0)
        fd = os.open(self.path, flags, 0o600)
        try:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                    and not info.st_mode & 0o077, "private history required")
            self._file = info.st_dev, info.st_ino
        finally:
            os.close(fd)
        with closing(self._db()) as db:
            if create:
                db.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE history (seq INTEGER PRIMARY KEY, issue TEXT NOT NULL, body TEXT NOT NULL);
                    CREATE INDEX latest ON history(issue, seq);
                    CREATE TABLE seen (notice TEXT PRIMARY KEY);
                    PRAGMA user_version=1;
                    COMMIT;
                """)
            require(db.execute("PRAGMA user_version").fetchone() == (1,), "unknown history format")
            db.execute("SELECT seq, issue, body, notice FROM history, seen LIMIT 0")

    def _db(self):
        info = self.path.lstat()
        require((info.st_dev, info.st_ino) == self._file and info.st_nlink == 1 and not info.st_mode & 0o077,
                "history changed")
        return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, isolation_level=None)

    def history(self, issue):
        with closing(self._db()) as db:
            return [json.loads(body) for body, in db.execute(
                "SELECT body FROM history WHERE issue=? ORDER BY seq", (digest(issue),))]

    @staticmethod
    def _latest(db, issue):
        last = db.execute("SELECT body FROM history WHERE issue=? ORDER BY seq DESC LIMIT 1", (issue,)).fetchone()
        return json.loads(last[0]) if last else None

    def get(self, issue):
        with closing(self._db()) as db:
            return self._latest(db, digest(issue))

    def outstanding(self, *, notices=False):
        with closing(self._db()) as db:
            db.execute("BEGIN")
            result = []
            for body, in db.execute("SELECT body FROM history WHERE seq IN "
                                    "(SELECT max(seq) FROM history GROUP BY issue) ORDER BY seq"):
                row = json.loads(body)
                if row["disposition"] in FINAL:
                    continue
                if not notices:
                    result.append(row)
                elif not db.execute("SELECT 1 FROM seen WHERE notice=?", (row["notice"],)).fetchone():
                    result.append(_notice(row))
            return result

    def seen(self, issue, notice):
        """Acknowledge one exact outbox item. No implication for the underlying question."""
        with closing(self._db()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._latest(db, digest(issue))
            require(row and row["notice"] == digest(notice), "notice changed")
            db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (notice,))
            db.commit()

    def report(self, observation, kind, subject, *, reason=None, previous=None):
        """Open or refresh a single question. SUBJECT identifies the check, decision or attempt."""
        pin = member(observation)
        return self._append(pin, kind, subject, "open", previous, reason=reason)

    def _append(self, pin, kind, subject, state, previous, *, reason=None, repair=None, proof=None):
        issue = identity(pin, kind, subject)
        if reason is None:
            reason = REASONS[kind][0]
        require(reason in REASONS[kind], "unknown exception reason")
        route = STEPS.get(state, ROUTES[kind])
        body = dict(id=issue, member=pin, kind=kind, subject=subject, reason=reason, disposition=state,
                    owner=route[0], next=route[1], clears=route[2])
        if state in FINAL:
            body.update(owner="runner", next="repeat-gates" if state == "recheck" else "inspect-receipt",
                        clears="verified-outcome")
        if repair:
            body["repair"] = repair
        if proof:
            body["proof"] = digest(proof)
        with closing(self._db()) as db:
            db.execute("BEGIN IMMEDIATE")
            old = self._latest(db, issue)
            if old:
                if state == "open":
                    # A collector refresh cannot lose a prepared workspace, reopen
                    # a settled question on replay or cancel reconciliation.
                    if old["member"] == pin and old["reason"] == reason:
                        return old
                    if old["disposition"] not in FINAL:
                        body = {**old, "member": pin, "reason": reason}
                        del body["notice"], body["token"]
                    else:
                        require(old["disposition"] == "recheck", "writer outcome is final")
                        prior = db.execute("SELECT body FROM history WHERE issue=?", (issue,))
                        require(all(json.loads(body)["member"]["evidence"] != pin["evidence"] for body, in prior),
                                "new evidence required")
                if all(old.get(k) == body.get(k) for k in old.keys() | body.keys() if k not in ("token", "notice")):
                    return old
                require(previous == old["token"], "exception changed")
            else:
                require(previous is None and state == "open", "missing exception")
            # A tip-only refresh remains in history without waking someone for the same decision.
            def material(row):
                return {k: v for k, v in row.items() if k not in ("token", "notice", "member")} | {
                    "member": {k: v for k, v in row["member"].items() if k != "expectedLine"}}

            body["token"] = key([previous, body])
            body["notice"] = old["notice"] if old and material(old) == material(body) else body["token"]
            db.execute("INSERT INTO history(issue,body) VALUES (?,?)", (issue, encoded(body)))
            db.commit()
            return body

    def recheck(self, issue, previous, read):
        """A trusted evidence reader can return ordinary questions to the gates. Never release a person stop."""
        row = self.get(issue)
        require(row and row["token"] == previous and row["disposition"] not in FINAL, "exception changed")
        require(row["kind"] in ("check", "review", "generated", "trace"), "separate authority required")
        if row["kind"] == "review":
            pin = row["member"]
            require(pin["assignment"] and pin["reviewers"] and pin["handoff"], "incomplete review basis")
        answer = read(issue, previous)
        require(type(answer) is dict and answer == dict(id=issue, token=previous, result=row["clears"],
                                                       evidence=digest(answer.get("evidence"))),
                "missing scoped verification")
        return self._append(row["member"], row["kind"], row["subject"], "recheck", previous, reason=row["reason"],
                            proof=answer["evidence"])
