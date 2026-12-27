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
from factory.base.refs import JOURNAL, LINE, PREFIX, WriterError, encoded, full_sha, key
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

    def _in_git(self, row):
        """Consult the request pin even when the SQLite acknowledgment was lost."""
        attempt = row["id"]
        return (row["recorded"] or self.git.ref(PREFIX + "attempts/" + key(attempt))
                or self.git.retired_attempt(attempt))

    def _obsolete(self, row):
        if row["outcome"] == "superseded":
            return True
        if self._in_git(row):
            return False
        detail = self.details(row["revision"])
        if detail["policy"] == writer_checks.Evidence(self.git, self.services).policy(row["revision"]):
            return False
        # Never register a superseded intent. There was no refusal or landing to project.
        with self.db:
            self.db.execute("UPDATE attempts SET outcome='superseded' WHERE id=?", (row["id"],))
        return True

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
            submission = "commit/" + key([snapshot, own, message])
            saved = self.db.execute("SELECT * FROM attempts WHERE json_extract(intent,'$.submission')=? "
                                    "ORDER BY rowid DESC LIMIT 1", (submission,)).fetchone()
            if saved and self._obsolete(saved):
                saved = None
            if saved and saved["outcome"] != "refused" and not self.git.record.answer_to(saved["id"]):
                require(json.loads(saved["intent"])["private"] == private and
                        self.details(saved["revision"])["maker"] == producer, "different preparation owner")
                return self.request(saved["id"])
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
                intent = dict(submission=submission, expected=parents[0], private=private)
                if saved:
                    intent["replaces"] = saved["id"]
                attempt = self._prepare_event(detail, intent)
            self.owner.fault("after-binding")
            return self.request(attempt)

    def request(self, attempt):
        """Replay a durable preparation, including a lost answer from the writer's request step."""
        with self.owner.lock:
            _isolated(self.owner, self.git)
            flushed = self.owner.flush()
            row = self.db.execute("SELECT * FROM attempts WHERE id=?", (attempt,)).fetchone()
            require(row and row["outcome"] != "superseded", "unknown or superseded preparation")
            detail, intent = self.details(row["revision"]), json.loads(row["intent"])
            historical = bool(self._in_git(row))
            self.check(detail, row, flushed.view if flushed else None, historical=historical)
            if historical:
                request = self.git.saved_attempt(attempt)
                require(request["attempt"] == attempt and request["candidate"] == detail["revision"]
                        and request["parents"] == detail["parents"] and request["producer"] == detail["maker"]
                        and request["policy"] == detail["policy"] and request["submission"] == intent["submission"]
                        and request["before"] == intent["expected"] and row["recorded"] in (None, key(request)),
                        "wrong writer request")
                if not row["recorded"]:
                    with self.db:
                        self.db.execute("UPDATE attempts SET recorded=? WHERE id=?", (key(request), attempt))
                if intent["private"]:
                    with contextlib.suppress(Exception):
                        self.owner.retry_originals()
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

    def check(self, detail, row, view=None, *, custody=True, historical=False):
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
        scanner = None if historical else Scanner(self.owner._state().policy)
        for pin in detail["pins"] + detail["retained"]:
            seal = self.owner.lookup(pin["cut"]) if historical else self.owner.authorize(pin["cut"], scanner)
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
            if self.owner.work["unnoted"]:
                count = "unconfirmed"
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
            require(row["outcome"] != "refused", "a refused attempt requires an explicit retry")
            prior = self.git.receipt(request["submission"])
            require(not prior or prior["attempt"] == attempt, "different attempt already satisfied this submission")
            state = self.owner._state()
            self.owner.fault("before-admission")
            receipt = self.git.admit(attempt, Evidence(self).evaluate, fence=lambda _:
                                     "session authority moved" if self.owner._state() != state else None)
            self.owner.fault("after-admission")
            if receipt["state"] in ("accepted", "satisfied"):
                require(receipt["candidate"] == row["revision"] and receipt["attempt"] == attempt,
                        "receipt belongs to a different preparation")
                if prior or receipt["state"] == "satisfied":
                    with contextlib.suppress(Exception):
                        self.owner.retry_originals()
                self.warnings = self._after()
                return receipt, self.warnings
            return receipt, []

    def _member(self, revision, *, attempt=None):
        """Prefer a private pin, then a pending ordinary request. Git can be ahead of the outbox."""
        rows = self.db.execute("SELECT * FROM attempts WHERE revision=? AND recorded IS NOT NULL "
                               "AND outcome IS NOT 'refused' AND (? IS NULL OR id=?) "
                               "ORDER BY json_extract(intent,'$.private') DESC, rowid DESC",
                               (revision, attempt, attempt))
        for row in rows:
            if self.git.record.answer_to(row["id"]):
                continue
            require(key(self.git.saved_attempt(row["id"])) == row["recorded"], "wrong writer request")
            return row
        raise events.Gap("missing eligible merge preparation")

    def submit_prepared(self, revision, *, replaces=None):
        """Explicitly request this exact revision against the current line. Never re-use a refused attempt."""
        with self.owner.lock:
            _isolated(self.owner, self.git)
            detail = self.details(revision)
            intent = dict(submission="commit/" + key([revision, opaque()]), expected=self.git.ref(LINE), private=False)
            if replaces:
                prior = self.db.execute("SELECT * FROM attempts WHERE id=?", (replaces,)).fetchone()
                require(prior and prior["revision"] == revision and prior["outcome"] == "refused",
                        "retry requires a confirmed refusal")
                intent["replaces"] = replaces
            with self.db:
                attempt = self._prepare_event(detail, intent)
            return self.request(attempt)

    def recover(self):
        """Finish saved preparations and project durable writer answers. Never ask Git to land anything."""
        with self.owner.lock:
            _isolated(self.owner, self.git)
            self.git.settle_before_retry()
            self.owner.flush()
            for row in list(self.db.execute("SELECT * FROM attempts WHERE recorded IS NULL AND outcome IS NULL")):
                if not self._obsolete(row):
                    self.request(row["id"])
            view = self.owner.journal.read().view
            answers = {}
            for row in self.db.execute("SELECT * FROM attempts WHERE outcome IS NULL ORDER BY rowid"):
                intent = json.loads(row["intent"])
                if intent["private"]:
                    continue
                request = self.git.saved_attempt(row["id"])
                require(key(request) == row["recorded"] and request["candidate"] == row["revision"],
                        "writer request differs")
                receipt = self.git.receipt(request["submission"])
                if not receipt or receipt["attempt"] != row["id"]:
                    # A new preparation may win a previously refused submission.
                    # Its receipt cannot answer the earlier attempt.
                    if self.git.record.answer_to(row["id"]):
                        answers[row["id"]] = (row, {"outcome": "refused"})
                    continue
                require(receipt["candidate"] == row["revision"]
                        and receipt["parents"] == request["parents"] and receipt["tree"] == request["tree"]
                        and receipt["before"] == request["before"] and receipt["state"] in ("accepted", "satisfied")
                        and self.git.ancestor(receipt["descriptor"], self.git.ref(JOURNAL))
                        and self.git.ancestor(row["revision"], receipt["after"]), "wrong writer outcome")
                proof = dict(landing=receipt["descriptor"], line=receipt["after"])
                answers[row["id"]] = (row, dict(proof, outcome=receipt["state"]))
                # The receipt pins the exact member chosen before Git moved. Never
                # reselect from today's set of attempts or claim a separate landing.
                for member in checkpoint.outgoing_commits(self.services, receipt["candidate"], [receipt["before"]]):
                    if member == row["revision"] or member in view.bindings:
                        continue
                    chosen = receipt["evidence"]["sessionMembers"].get(member)
                    parent = self.db.execute("SELECT * FROM attempts WHERE revision=? AND id=?",
                                             (member, chosen)).fetchone()
                    require(parent and key(self.git.saved_attempt(chosen)) == parent["recorded"],
                            "missing pinned merge member")
                    # An ordinary side request has its own eventual answer, possibly
                    # stale. Scope membership to the merge so both facts can survive.
                    alias = chosen if json.loads(parent["intent"])["private"] else key([receipt["descriptor"], chosen])[:32]
                    answers[alias] = (parent, dict(proof, outcome="satisfied"))
            with self.db:
                for attempt, (row, facts) in answers.items():
                    rev = row["revision"]
                    if facts["outcome"] != "refused":
                        self.check(self.details(rev), row, view, historical=True)
                    if attempt != row["id"]:
                        source = view.events[row["event"]]
                        self.owner.record(events.event("CutBindingPrepared", opaque(), occurred=source["occurred"],
                                                       actor=source["actor"], **dict(source["data"], attempt=attempt)))
                    event = events.event("CutGitObserved", opaque(), occurred=now(), actor={"kind": "unknown"},
                                         repo=self.owner.repo, attempt=attempt, revision=rev, **facts)
                    self.owner.record(event)
                    self.db.execute("UPDATE attempts SET outcome=? WHERE id=?", (facts["outcome"], attempt))
            self.owner.fault("before-outcome")
            snapshot = self.owner.flush() or self.owner.journal.read()
            joins = list(snapshot.view.joins())
            if not joins:
                return snapshot
            self.owner.fault("before-join")
            updated = self.owner.journal.append(*joins, expect=snapshot.head)
            self.owner.fault("after-join")
            return updated

    def archive_source(self, request, authority, location):
        """A Q101 service may fetch this one source only under its independent current grant."""
        from io import BytesIO
        from factory.services import session_archive
        with self.owner.lock:
            def check_current():
                auth = authority()
                subject = session_archive._subject(auth.view, request, location)
                auth.check(subject)
                current = self.owner.journal.read().view
                require(auth.view.events == current.events and current.repo == self.owner.repo,
                        "different archive prefix")
                target = subject["target"]
                require(current.status(target["cut"], "ordinary") not in ("performed", "verified"),
                        "already delivered")
                seal = self.owner.authorize(target["cut"], Scanner(self.owner._state().policy))
                require(target["digest"] == seal.digest and target["length"] == seal.length, "wrong archive bytes")
                return seal
            seal = check_current()
            data = self.owner.verify(seal.cut, materialize=True)
            require(check_current() == seal, "archive authority moved")
            return BytesIO(data)


class Evidence(writer_checks.Evidence):
    """Only the binding lookup changes. Use the writer's scope, policy, scan and custody checks."""

    def __init__(self, book):
        super().__init__(book.git, book.services)
        self.book = book
        self.inventory = {}

    def evaluate(self, request, satisfied):
        self.attempt = request["attempt"]
        self.members = {}
        return dict(super().evaluate(request, satisfied), sessionMembers=self.members)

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
            row = self.book._member(revision, attempt=self.attempt if revision == new else None)
            if revision != new:
                self.members[revision] = row["id"]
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
