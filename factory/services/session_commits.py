"""One explicit session-commit rehearsal. The live sync commands never select this adapter."""
from __future__ import annotations

from collections import Counter
import contextlib
import json
import os
from pathlib import Path
import sys

import artifacts
import checkpoint
from factory.base.refs import LINE, WriterError, encoded, full_sha, key
from factory.landing import commit_origin, writer_checks, writer_commit
from factory.older import sync
from factory.services import session_events as events
from factory.services.session_capture import Scanner, now, opaque, require


def _isolated(owner, authority):
    require(authority.root == owner.workspace and owner.workspace.resolve() == owner.workspace
            and authority.directory.parent == owner.workspace / ".git"
            and artifacts.home() == owner.top / "archive" and not artifacts.off()
            and os.environ.get("ITL_ORIGINALS_STORE") == "dir:" + str(owner.top / "store")
            and os.environ.get("ITL_HOOKS") == "off", "requires isolated writer and archive")
    for name in ("HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "ITL_ORIGINALS_CACHE",
                 "ITL_TRANSFERS_HOME", "ITL_ORIGINALS_HOME", "TMPDIR"):
        path = Path(os.environ.get(name, ""))
        require(path == path.resolve() and path.is_relative_to(owner.top), "unisolated session rehearsal")


def _authored(paths):
    for path in paths:
        if (path.startswith(("llm-dlc/traces/", "traces/", "changes/traces/"))
                and not path.endswith("/notes.md") or
                path in ("llm-dlc/index.json", "llm-dlc/metrics.json", "llm-dlc/sessions.md")):
            raise WriterError("generated session material is outside the rehearsal")


def _message(description, links):
    existing = sync.session_trailers(description)
    if Counter(existing) - Counter(links):
        raise WriterError("missing exact evidence for an earlier activity trailer")
    for sid, digest in links:
        if (sid, digest) not in existing:
            description = description.rstrip("\n") + ("\n" if existing else "\n\n")
            description += f"LLM-Trace: {sid} sha256:{digest}"
            existing.append((sid, digest))
    return description


class Commits:
    """Serialized per disposable owner. Keep the private maker and the public activity set separate."""

    def __init__(self, owner, authority, services):
        _isolated(owner, authority)
        self.owner, self.git, self.services = owner, authority, services
        self.db = owner.db
        self.warnings = []
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS preparations
              (revision TEXT PRIMARY KEY, details TEXT NOT NULL, identity TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts
              (id TEXT PRIMARY KEY, revision TEXT NOT NULL, intent TEXT NOT NULL, event TEXT NOT NULL,
               recorded TEXT, outcome TEXT);
        """)

    def details(self, revision):
        row = self.db.execute("SELECT * FROM preparations WHERE revision=?", (full_sha(revision),)).fetchone()
        require(row, "missing off-tree preparation")
        item = json.loads(row["details"])
        require(item["revision"] == revision and key(item) == row["identity"], "damaged session preparation")
        return item

    def _prepare_event(self, detail, intent):
        attempt = opaque()
        event = events.event("CutBindingPrepared", opaque(), repo=self.owner.repo, actor={"kind": "unknown"},
                             occurred=now(), attempt=attempt, revision=detail["revision"], change=detail["change"],
                             pins=detail["pins"])
        self.db.execute("INSERT INTO attempts VALUES(?,?,?,?,NULL,NULL)",
                        (attempt, detail["revision"], encoded(intent), event["id"]))
        self.owner.record(event)
        return attempt

    def _freeze(self, captures, producer, carry):
        # An old activity may be retained only by an explicit, exact preparation.
        roots = {r.session: r.seal.cut for r in captures if r.role == "main"}
        pins, links = [], []
        for item in sorted(captures, key=lambda row: (row.session, row.role != "main", row.name)):
            seal = item.seal
            pin = dict(cut=seal.cut, activity=seal.session, authors=[], basis="unknown")
            if item.role == "child":
                pin["childOf"] = roots[item.session]
            else:
                links.append([item.session, seal.digest, seal.cut])
            pins.append(pin)
        require(producer in roots, "no producer cut")
        retained = []
        if carry:
            earlier = self.details(carry)
            # A rewrite can retain two activity trailers for the same stream. V1 admits
            # one primary pin per stream. Keep the other occurrence and its whole child
            # set in the protected binding, even if the visible digest is identical.
            for link in earlier["links"]:
                if link not in links:
                    links.append(link)
            streams = {s.seal.stream for s in captures}
            for pin in earlier["pins"] + earlier["retained"]:
                if pin in pins:
                    continue
                stream = self.owner.lookup(pin["cut"]).stream
                if stream in streams or "childOf" in pin and pin["childOf"] not in {p["cut"] for p in pins}:
                    retained.append(pin)
                else:
                    pins.append(pin)
                    streams.add(stream)
        return pins, links, retained

    def prepare(self, snapshot, producer, *, message=None, only=None, private=False, carry=None):
        """Freeze the supplied snapshot (including an ordinary plain commit), never the next edit."""
        with self.owner.lock:
            _isolated(self.owner, self.git)
            snapshot = full_sha(snapshot)
            git, root = self.git, self.git.root
            git.settle_before_retry()
            operation = commit_origin.Operation.start(root)
            writer_commit.check_sizes(git, only)
            parents = git.call("show", "-s", "--format=%P", snapshot).decode().split()
            require(parents, "snapshot needs a checked parent")
            if message is None:
                message = git.call("show", "-s", "--format=%B", snapshot).decode()
            found = writer_commit.changed_in(root, snapshot)
            if len(parents) > 1:
                found += writer_commit.unnamed_deletions(git, snapshot, parents, found)
            own, source = writer_commit.selected(found, only), snapshot
            if only and len(parents) > 1:
                source, held = writer_commit.beside_merge(root, snapshot, parents, own, only)
                require(not held, "selection includes held merge work")
                parents = parents[:1]
            require(only is None or own, "empty selection")
            _authored(own)
            with contextlib.suppress(Exception):
                self.owner.retry_originals()
            captures = self.owner.reconcile(producer=producer)
            pins, links, retained = self._freeze(captures, producer, carry)
            scanner = Scanner(self.owner._state().policy)
            for pin in pins + retained:
                self.owner.authorize(pin["cut"], scanner)
            trailers = list(dict.fromkeys((sid, digest) for sid, digest, _ in links))
            self.owner.fault("before-candidate")
            revision, change, generated = writer_commit.prepare(
                self.services, git, source, parents, own, message, only=only,
                session_cut=lambda text: _message(text, trailers))
            paths = git.changes(parents[0], revision)
            _authored(paths)
            require(len(parents) > 1 or set(paths) <= set(own + generated), "unexpected candidate paths")
            origin = operation.selected(0, snapshot, source, own, generated)
            policy = writer_checks.Evidence(git, self.services).policy(revision)
            self.owner.fault("before-binding")
            with self.db:
                detail = dict(revision=revision, parents=parents, paths=paths, maker=producer, origin=origin,
                              change=self.owner.alias("change", change), nativeChange=change, pins=pins, links=links,
                              retained=retained, policy=policy)
                self.db.execute("INSERT INTO preparations VALUES(?,?,?)", (revision, encoded(detail), key(detail)))
                intent = dict(submission="commit/" + key([snapshot, own, message]), expected=parents[0], private=private)
                attempt = self._prepare_event(detail, intent)
            self.owner.fault("after-binding")
            return self.request(attempt)

    def request(self, attempt):
        """Replay a durable preparation, including a lost answer from the writer's request step."""
        with self.owner.lock:
            _isolated(self.owner, self.git)
            self.owner.flush()
            row = self.db.execute("SELECT * FROM attempts WHERE id=?", (attempt,)).fetchone()
            require(row, "unknown preparation")
            detail, intent = self.details(row["revision"]), json.loads(row["intent"])
            self.check(detail, row)
            if row["recorded"]:
                request = self.git.saved_attempt(attempt)
                require(key(request) == row["recorded"], "wrong writer request")
                if intent["private"]:
                    self.warnings = self._after()
                return request
            request = self.git.request(intent["submission"], intent["expected"], detail["revision"],
                                       attempt=attempt, producer=detail["maker"], policy=detail["policy"],
                                       origin=detail["origin"], prepared=intent["private"],
                                       paths=detail["paths"] if intent["expected"] == detail["parents"][0] else None,
                                       replaces=intent.get("replaces"))
            require(request["attempt"] == attempt, "writer replaced attempt")
            self.owner.fault("after-request")
            with self.db:
                self.db.execute("UPDATE attempts SET recorded=? WHERE id=?", (key(request), attempt))
            if intent["private"]:
                self.warnings = self._after()
            return request

    def check(self, detail, row, view=None, *, custody=True):
        """Check both the journal and the exact candidate. No lookup by current head or digest alone."""
        view = view or self.owner.journal.read().view
        revision = detail["revision"]
        require(view.prepared.get(row["id"]) == row["event"] and
                view.events[row["event"]]["data"] == dict(repo=self.owner.repo, attempt=row["id"], revision=revision,
                                                         change=detail["change"], pins=detail["pins"]),
                "preparation differs from the journal")
        body = self.git.call("show", "-s", "--format=%B", revision).decode()
        require(sorted(sync.session_trailers(body)) == sorted({(sid, digest) for sid, digest, _ in detail["links"]}),
                "incomplete activity links")
        require(self.git.call("show", "-s", "--format=%P", revision).decode().split() == detail["parents"],
                "candidate parents changed")
        scanner = Scanner(self.owner._state().policy)
        for pin in detail["pins"] + detail["retained"]:
            seal = self.owner.authorize(pin["cut"], scanner)
            occurrence = view.cut(seal.cut)
            require(all(occurrence.get(k) == v for k, v in vars(seal).items()), "wrong occurrence")
            if custody:
                self.owner.verify(seal.cut)
        for sid, digest, cut in detail["links"]:
            seal = self.owner.lookup(cut)
            require(seal.digest == digest and self.db.execute(
                "SELECT 1 FROM sealed WHERE cut=? AND session=?", (cut, sid)).fetchone(), "wrong session")

    def _after(self):
        """The Q94 hook comes before any caller can refresh the workspace, also on receipt retries."""
        missed = []
        writer_commit.archive_run_records(self.services, self.git.root, missed)
        try:
            count = self.db.execute("SELECT count(*) FROM owed").fetchone()[0]
        except Exception:
            count = "unknown"
        if count:
            warning = (f"{count} private original(s) NOT archived yet. The commit stands. "
                       "Keep the inputs unchanged until the next reconciliation verifies them.")
            missed.append(warning)
            with contextlib.suppress(OSError, ValueError):
                print(warning, file=sys.stderr)
        return missed

    def admit(self, attempt):
        """Only the disposable writer may decide. A private preparation is never a submission."""
        with self.owner.lock:
            _isolated(self.owner, self.git)
            row = self.db.execute("SELECT * FROM attempts WHERE id=?", (attempt,)).fetchone()
            require(row and row["recorded"] and not json.loads(row["intent"])["private"], "not submitted")
            request = self.git.saved_attempt(attempt)
            require(key(request) == row["recorded"], "wrong pinned request")
            if self.git.receipt(request["submission"]):
                with contextlib.suppress(Exception):
                    self.owner.retry_originals()
            self.owner.fault("before-admission")
            receipt = self.git.admit(attempt, Evidence(self).evaluate)
            self.owner.fault("after-admission")
            if receipt["state"] in ("accepted", "satisfied"):
                self.warnings = self._after()
                return receipt, self.warnings
            return receipt, []


class Evidence(writer_checks.Evidence):
    """Only the binding lookup changes. Use the writer's scope, policy, scan and custody checks."""

    def __init__(self, book):
        super().__init__(book.git, book.services)
        self.book = book
        self.inventory = {}

    def manifest(self, revision, session):
        # A bounded, in-memory projection for the legacy trailer validator. No pages or file adoption.
        return {"logs": self.inventory.get(session, {})}

    def bindings(self, old, new, commits, paths):
        _authored(paths)
        owner = self.book.owner
        view = owner.journal.read().view
        rows = {}
        for revision in commits:
            detail = self.book.details(revision)
            row = owner.db.execute("SELECT * FROM attempts WHERE revision=? AND recorded IS NOT NULL ORDER BY rowid",
                                   (revision,)).fetchone()
            require(row and key(self.authority.saved_attempt(row["id"])) == row["recorded"], "missing writer request")
            self.book.check(detail, row, view, custody=False)
            for pin in detail["pins"] + detail["retained"]:
                seal = owner.lookup(pin["cut"])
                record = owner.db.execute("SELECT * FROM sealed WHERE cut=?", (seal.cut,)).fetchone()
                sid = record["session"]
                log = dict(cutId=record["descriptor"], bytes=seal.length,
                           generation=record["generation"], stream=record["stream"])
                if "childOf" not in pin:
                    self.inventory.setdefault(sid, {})[seal.digest] = log
                # One custody check per occurrence, including children and byte-identical cuts.
                rows[seal.cut] = sid, seal.digest, log, detail["policy"]
        _, legacy = super().bindings(old, new, commits, paths)
        return list(rows.values()), legacy
