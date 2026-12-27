"""Disposable replay and reconciliation state for the offline page reader only."""
from collections import Counter
from contextlib import contextmanager, closing
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace

from factory.landing import session_inventory as inventory
from factory.services import session_events as events, session_history as history
from factory.services.session_history import digest, encode, require

INDEX_LIMIT = 512 << 20
LOOKUP_LINKS = 128
# The existing approval callback needs a whole derived row, including its summary.
APPROVAL_BYTES = 4 << 20
APPROVAL_LINES = 16384
APPROVAL_LINKS = 8192
APPROVAL_METADATA = 16 << 20


class _Table:
    """The event rules use string and tuple keys. Store only their indexed state on disk."""

    def __init__(self, db, name):
        self.db = db
        self.name = name

    def __getitem__(self, key):
        row = self.db.execute("SELECT value FROM facts WHERE scope=? AND id=?", (self.name, encode(key))).fetchone()
        if row is None:
            raise KeyError(key)
        value = json.loads(row[0])
        return tuple(value) if self.name in ("_winners", "representations") else value

    def __contains__(self, key):
        return self.db.execute("SELECT 1 FROM facts WHERE scope=? AND id=?", (self.name, encode(key))).fetchone() is not None

    def __setitem__(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO facts VALUES(?,?,?)", (self.name, encode(key), encode(value)))

    def items(self):
        for key, value in self.db.execute("SELECT id,value FROM facts WHERE scope=?", (self.name,)):
            yield json.loads(key), json.loads(value)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def pop(self, key, default):
        self.db.execute("DELETE FROM facts WHERE scope=? AND id=?", (self.name, encode(key)))

    def add(self, key):
        self[key] = True


class _Window(dict):
    """One transition's prerequisite events. Older facts are fetched by exact ID on demand."""

    def __init__(self, prior):
        super().__init__()
        self.prior = prior

    def __missing__(self, key):
        require(len(self) < events.LIMIT - 1, "unsupported event dependencies")
        self[key] = value = self.prior[key]
        return value

    def __contains__(self, key):
        return super().__contains__(key) or key in self.prior


class _Replay(events.View):
    """Use v1's validation and transitions in a bounded window. Never call its whole-prefix joins."""

    def __init__(self, db, repo):
        super().__init__(repo)
        for name, initial in vars(self).copy().items():
            if isinstance(initial, (dict, set)):
                setattr(self, name, _Table(db, name))
        self.journal = self.events

    def append(self, event):
        self.events = _Window(self.journal)
        try:
            require(event["id"] not in self.journal, "duplicate event")
            require(self._add(event), "duplicate event")
            # Keep prerequisite facts, never the event envelopes. Cuts and
            # corrections already have dedicated state. Their IDs still count.
            kind = event["kind"]
            needed = {} if kind in ("CutSealed", "CutRevised", "CutCorrected") else event["data"]
            self.journal[event["id"]] = dict(kind=kind, data=needed)
        finally:
            self.events = self.journal


_SCHEMA = """
CREATE TABLE facts(scope TEXT, id BLOB, value BLOB, PRIMARY KEY(scope,id)) WITHOUT ROWID;
CREATE TABLE revision(id TEXT PRIMARY KEY);
CREATE TABLE occurrence(n INTEGER PRIMARY KEY, name TEXT UNIQUE, sid TEXT, cut TEXT UNIQUE, selected INTEGER,
                        stream TEXT, kind TEXT, state TEXT, rendered TEXT, data BLOB);
CREATE UNIQUE INDEX current ON occurrence(sid) WHERE selected=1;
CREATE INDEX sessions ON occurrence(sid,n);
CREATE TABLE link(name TEXT, revision TEXT, PRIMARY KEY(name,revision));
CREATE INDEX by_revision ON link(revision,name);
CREATE INDEX by_occurrence ON link(name);
CREATE TABLE change_group(handle TEXT PRIMARY KEY, representative TEXT);
CREATE TABLE expected(cut TEXT, revision TEXT, parent TEXT, PRIMARY KEY(cut,revision));
CREATE TABLE grant_row(name TEXT PRIMARY KEY, alias TEXT, sha TEXT, size INTEGER, data BLOB);
CREATE TABLE page(name TEXT PRIMARY KEY, data BLOB);
CREATE TABLE alias(sid TEXT PRIMARY KEY, public TEXT UNIQUE);
CREATE TABLE denied(sid TEXT, sha TEXT, PRIMARY KEY(sid,sha));
CREATE TABLE target(cut TEXT, sha TEXT, PRIMARY KEY(cut,sha));
CREATE TABLE helper(sid TEXT, stream TEXT, UNIQUE(sid,stream));
CREATE TABLE pending(revision TEXT PRIMARY KEY);
CREATE TABLE fallback(name TEXT PRIMARY KEY);
CREATE TABLE release(sha TEXT PRIMARY KEY, size INTEGER, position INTEGER, page INTEGER, lines INTEGER);
CREATE TABLE prefix(sha TEXT, size INTEGER, previous TEXT, PRIMARY KEY(sha,size,previous));
"""


@contextmanager
def scratch(folder, repo, work):
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "index"
        path.touch(mode=0o600)
        with closing(sqlite3.connect(path)) as db:
            # Rebuild from the beginning on every open. No checkpoint trusts this database.
            db.execute("PRAGMA journal_mode=OFF")
            db.execute("PRAGMA synchronous=OFF")
            db.execute("PRAGMA cache_size=-2048")
            db.execute("PRAGMA mmap_size=0")
            size = db.execute("PRAGMA page_size").fetchone()[0]
            db.execute(f"PRAGMA max_page_count={INDEX_LIMIT // size}")
            db.executescript(_SCHEMA)
            try:
                yield Index(db, repo)
            finally:
                work.scratch = db.execute("PRAGMA page_count").fetchone()[0] * size


def _metadata(page, grant):
    require(digest(encode(page)) == grant["metadata"], "stale")
    require(page.keys() - {"prior"} == {"title", "note", "status", "policy", "approval", "gzipBytes", "brief"})
    require(inventory.DIGEST.fullmatch(page["approval"]))
    if "prior" in page:
        require(page["prior"].keys() == {"source", "summary"} and
                inventory.DIGEST.fullmatch(page["prior"]["source"]) and isinstance(page["prior"]["summary"], str))
    require(all(isinstance(page[k], str) for k in ("title", "note", "status")))
    require(inventory.natural(page["policy"]) and inventory.natural(page["gzipBytes"]))
    require(page["brief"] is None or history.ALIAS.fullmatch(page["brief"]))


class Index:
    def __init__(self, db, repo):
        self.sql = db.execute
        self.view = _Replay(db, repo)
        self.pricing = None

    def one(self, query, *params):
        row = self.sql(query, params).fetchone()
        return row[0] if row else None

    def add(self, section, row):
        view = self.view
        if section == "events":
            view.append(row)
            kind, data = row["kind"], row["data"]
            if kind == "CutBindingAccepted":
                revision = view.events[data["preparation"]]["data"]["revision"]
                bound = view.required(revision)
                for item in bound["pins"]:
                    self.sql("INSERT INTO expected VALUES(?,?,?)", (item["cut"], revision, item.get("childOf")))
            if kind == "CutPermission" and data["target"]["access"] == "public":
                target = data["target"]
                self.sql("INSERT OR IGNORE INTO target VALUES(?,?)", (target["cut"], target["digest"]))
        elif section == "revisions":
            require(history.GIT.fullmatch(row))
            self.sql("INSERT INTO revision VALUES(?)", (row,))
        elif section == "occurrences":
            inventory.capture(row)
            require(row.keys() == inventory.IDENTITY | {"origin", "cut", "state", "visibility", "current"})
            require(type(row["current"]) is bool and history.ALIAS.fullmatch(row["occurrence"]))
            require(row["visibility"] in ("public", "pending", "held", "withdrawn", "private",
                                          "unrelated", "excluded", "absent"))
            require(row["state"] in ("verified", "excluded", "absent"), "unavailable")
            cut = row["cut"]
            if cut is None:
                require(row["origin"] in (*inventory.LAYOUTS, "providers", "raw"))
                require(row["origin"] != "raw" or row["access"] == "restricted")
            else:
                require(row["origin"] == "itl")
                fact = view.cut(cut)
                require(all(row[k] == fact[k] for k in ("session", "stream", "generation")))
                require((row["sha256"], row["bytes"]) == (fact["digest"], fact["length"]))
            self.sql("INSERT INTO occurrence VALUES(NULL,?,?,?,?,?,?,?,?,?)", (
                row["occurrence"], row["session"], cut, row["current"], row["stream"],
                row["kind"], row["visibility"], row["sha256"], encode(row)))
        elif section in ("links", "grants", "pages"):
            require(type(row) is list and len(row) == 2 and history.ALIAS.fullmatch(row[0]))
            name, value = row
            if section == "links":
                require(history.GIT.fullmatch(value))
                self.sql("INSERT INTO link VALUES(?,?)", (name, value))
            elif section == "grants":
                require(inventory.natural(value["bytes"]))
                self.sql("INSERT INTO grant_row VALUES(?,?,?,?,?)",
                         (name, value["id"], value["sha256"], value["bytes"], encode(value)))
            else:
                self.sql("INSERT INTO page VALUES(?,?)", (name, encode(value)))
        else:
            require(section == "pricing" and self.pricing is None and isinstance(row["models"], dict))
            self.pricing = row

    def _range(self, revision):
        view = self.view
        require(self.one("SELECT 1 FROM revision WHERE id=?", revision) and self.one("SELECT 1 FROM occurrence"), "missing")
        require(not any(view.gaps.items()), "unavailable")
        for stream, obs in view.observed.items():
            require(stream in view.heads and view.cut(view.heads[stream])["observation"] == obs, "unavailable")
        for rev, _ in view._winners.items():
            require(rev in view.bindings, "unavailable")
        for attempt, key in view.git.items():
            if view.events[key]["data"]["outcome"] != "refused":
                require(attempt in view.prepared, "unavailable")
        for attempt, key in view.prepared.items():
            if attempt not in view.git:
                self.sql("INSERT OR IGNORE INTO pending VALUES(?)", (view.events[key]["data"]["revision"],))
        for cut, _ in view._cuts.items():
            require(self.one("SELECT 1 FROM occurrence WHERE cut=?", cut), "missing")
        require(not self.one("""SELECT 1 FROM occurrence o WHERE NOT EXISTS
                              (SELECT 1 FROM occurrence WHERE sid=o.sid AND selected=1)"""), "missing")
        require(not self.one("""SELECT 1 FROM link l LEFT JOIN revision r ON r.id=l.revision
                              LEFT JOIN occurrence o ON o.name=l.name LEFT JOIN expected e
                              ON o.cut=e.cut AND e.revision=l.revision WHERE r.id IS NULL OR o.n IS NULL
                              OR (o.cut IS NOT NULL AND e.cut IS NULL)"""), "missing")
        require(not self.one("""SELECT 1 FROM expected e JOIN occurrence o ON e.cut=o.cut
                              LEFT JOIN link l ON l.name=o.name AND l.revision=e.revision
                              LEFT JOIN occurrence p ON p.cut=e.parent WHERE l.name IS NULL OR
                              (e.parent IS NOT NULL AND (o.kind!='helper' OR p.kind='helper' OR
                              (o.state='public' AND p.sid!=o.sid)))"""), "missing")
        for name in ("grant_row", "page"):
            require(not self.one(f"SELECT 1 FROM {name} LEFT JOIN occurrence USING(name) WHERE n IS NULL"), "missing")

    def _selection(self):
        view = self.view
        for stream, key in view.heads.items():
            fact = view.cut(key)
            if self.one("SELECT kind FROM occurrence WHERE cut=?", key) == "helper":
                continue
            name, cut = self.sql("SELECT name,cut FROM occurrence WHERE sid=? AND selected=1",
                                 (fact["session"],)).fetchone()
            require(cut and view.cut(cut)["stream"] == stream, "stale")
            observation = view.cut(cut)["observation"]
            while fact["observation"] != observation:
                tail = self.one("SELECT data FROM occurrence WHERE cut=?", fact["cut"])
                row = json.loads(tail)
                require(row["kind"] == "tail" and row["visibility"] == "pending" and fact.get("previous")
                        and history._pending_release(view, fact["cut"]), "stale")
                self.sql("INSERT OR IGNORE INTO fallback VALUES(?)", (name,))
                fact = view.cut(fact["previous"])

    def _approve(self, row, grant, page):
        name, sid, cut = row["occurrence"], row["session"], row["cut"]
        bound = self.one("SELECT 1 FROM link WHERE name=?", name)
        state = history._authorize(self.view, dict(row, commits=bool(bound)), grant)
        if state != "public":
            require(page is None)
            self.sql("INSERT OR IGNORE INTO denied VALUES(?,?)", (sid, row["sha256"]))
            self.sql("INSERT OR IGNORE INTO denied SELECT ?,sha FROM target WHERE cut=?", (sid, cut))
            return
        require(page is not None, "missing")
        _metadata(page, grant)
        self.sql("INSERT OR IGNORE INTO alias VALUES(?,?)", (sid, grant["id"]))
        require(self.one("SELECT public FROM alias WHERE sid=?", sid) == grant["id"])
        if row["kind"] == "helper":
            require(not row["current"] and self.one("""SELECT 1 FROM occurrence
                    WHERE sid=? AND selected=1 AND kind!='helper' AND state='public'""", sid))
            self.sql("INSERT INTO helper VALUES(?,?)", (sid, row["stream"]))
            if cut:
                require(self.view.cut(self.view.heads[row["stream"]])["observation"] == self.view.cut(cut)["observation"])
        # Match v1's required objects. Keep separate, verified receipts for
        # historical links without copying every version of a growing log.
        if not row["current"] and row["kind"] != "helper":
            return
        sha, size = grant["sha256"], grant["bytes"]
        self.sql("INSERT OR IGNORE INTO release(sha,size) VALUES(?,?)", (sha, size))
        require(self.one("SELECT size FROM release WHERE sha=?", sha) == size)
        if cut:
            self._prefix(self.view.cut(cut), sha)

    def _prefix(self, fact, sha):
        """A release that uses both unchanged renderings must extend the previous prefix."""
        if sha != fact["digest"] or "revises" in fact:
            return
        while "previous" in fact:
            old = self.view.cut(fact["previous"])
            if any(old[k] != fact[k] for k in ("generation", "normalizer", "redaction", "decisions")):
                break
            earlier = self.one("SELECT sha FROM grant_row JOIN occurrence USING(name) WHERE cut=?", old["cut"])
            if earlier == old["digest"]:
                self.sql("INSERT OR IGNORE INTO prefix VALUES(?,?,?)", (sha, old["length"], earlier))
            fact = old

    def reconcile(self, revision):
        """Complete every join and every veto before asking for even the first released byte."""
        self._range(revision)
        self._selection()
        states, selected, origins, helpers = Counter(), Counter(), Counter(), Counter()
        legacy = 0
        for raw, grant, page in self.sql("""SELECT o.data,g.data,p.data FROM occurrence o
                LEFT JOIN grant_row g USING(name) LEFT JOIN page p USING(name)"""):
            row = json.loads(raw)
            legacy += row["cut"] is None and row["cutId"] is None
            self._approve(row, json.loads(grant) if grant else None, json.loads(page) if page else None)
            state = row["visibility"]
            states[state] += 1
            if row["current"]:
                selected[state] += 1
            if row["kind"] == "helper":
                helpers[state] += 1
            origins[row["origin"]] += 1
        require(not self.one("""SELECT 1 FROM grant_row g JOIN occurrence o USING(name)
                  WHERE EXISTS(SELECT 1 FROM denied d WHERE d.sid=o.sid AND d.sha IN (g.sha,o.rendered))"""), "held")
        for name, in self.sql("SELECT name FROM grant_row ORDER BY name"):
            for rev, in self.sql("SELECT revision FROM link WHERE name=? ORDER BY rowid", (name,)):
                if rev in self.view.bindings:
                    self.sql("INSERT OR IGNORE INTO change_group VALUES(?,?)", (self.view.required(rev)["change"], rev))
        prior = self.one("SELECT COUNT(*) FROM fallback JOIN grant_row USING(name)")
        self.coverage = dict(occurrences=states.total(), sessions=selected.total(), visible=selected["public"], prior=prior,
                             pendingHelpers=helpers["pending"], withheldHelpers=helpers["held"] + helpers["withdrawn"],
                             states=dict(selected))
        self.inventory = dict(origins=dict(origins), visibility=dict(states), helpers=dict(helpers),
                              links=self.one("SELECT COUNT(*) FROM link"), grants=states["public"],
                              events=self.one("SELECT COUNT(*) FROM facts WHERE scope='events'"),
                              legacyWithoutCut=legacy)

    def _check_session(self, pin, sid, frames, permit, check, approval_bytes):
        """Reconstruct only the bounded session required for the original Q104 approval."""
        from factory.services import session_views

        # A historical receipt can outlive the current public page. As in
        # History.trace, only the exact still-granted link is available then.
        if not self.one("SELECT 1 FROM occurrence WHERE sid=? AND selected=1 AND state='public'", sid):
            check()
            return
        records, grants, pages, children, changes = {}, {}, {}, [], {}
        root = None
        metadata, links = APPROVAL_METADATA, APPROVAL_LINKS
        for name, row, grant, page in self.sql("""SELECT o.name,o.data,g.data,p.data FROM occurrence o
                JOIN grant_row g USING(name) JOIN page p USING(name) WHERE o.sid=? ORDER BY o.n""", (sid,)):
            metadata -= len(row) + len(grant) + len(page)
            require(metadata >= 0 and len(records) < APPROVAL_LINKS, "unsupported whole-session approval")
            records[name], grants[name], pages[name] = json.loads(row), json.loads(grant), json.loads(page)
            if records[name]["current"]:
                root = name
            if records[name]["kind"] == "helper":
                children.append(name)
            commits = records[name]["commits"] = []
            for rev, in self.sql("SELECT revision FROM link WHERE name=? ORDER BY rowid", (name,)):
                links -= 1
                require(links >= 0, "unsupported whole-session approval")
                commits.append(rev)
                if rev in self.view.bindings:
                    changes[rev] = self.one("SELECT representative FROM change_group WHERE handle=?",
                                            self.view.required(rev)["change"])
        require(root is not None, "held")
        alias = grants[root]["id"]
        entries, budget = 0, approval_bytes
        for name in (root, *children):
            size, count = self.sql("SELECT size,lines FROM release WHERE sha=?", (grants[name]["sha256"],)).fetchone()
            budget -= size
            entries += count
        require(budget >= 0 and entries <= APPROVAL_LINES, "unsupported whole-session approval")

        def load(name):
            sha = grants[name]["sha256"]
            size, position, number = self.sql("SELECT size,position,page FROM release WHERE sha=?", (sha,)).fetchone()
            frames.file.seek(position)
            raw = b"".join(frames.read(sha, size, lookup=number))
            require(len(raw) == size and digest(raw) == sha, "stale")
            return raw

        selected = SimpleNamespace(pin=pin, _selected={alias: root}, _helpers={alias: children}, _changes=changes,
                                   _records=records, _grants=dict(sorted(grants.items())), _pages=pages,
                                   _pricing=self.pricing, _load=load)
        check()
        (_, inputs), = session_views._inputs(selected)
        result = session_views._build(selected, alias, inputs, permit)
        require(session_views._allowed_row(permit, alias, result), "held")
        check()

    def answer(self, pin, revision, occurrence, frames, permit, check, approval_bytes):
        """Return private counts and membership. Only a verified, currently permitted link gets a URL."""
        require(callable(permit), "unavailable")
        partial = self.coverage["prior"] or self.coverage["pendingHelpers"] or self.coverage["states"].get("pending")
        answer = dict(coverage=self.coverage, inventory=self.inventory, partial=bool(partial))
        if occurrence is not None:
            require(history.ALIAS.fullmatch(occurrence))
            row = self.one("SELECT data FROM occurrence WHERE name=?", occurrence)
            if row is None:
                answer["occurrence"] = dict(visibility="unknown")
            else:
                item = json.loads(row)
                answer["occurrence"] = dict(visibility=item["visibility"], origin=item["origin"],
                                            current=item["current"], hasCut=bool(item["cut"] or item["cutId"]),
                                            bindings=self.one("SELECT COUNT(*) FROM link WHERE name=?", occurrence))
                if revision is not None:
                    answer["occurrence"]["linked"] = bool(self.one(
                        "SELECT 1 FROM link WHERE name=? AND revision=?", occurrence, revision))
        if revision is None:
            return answer
        require(history.GIT.fullmatch(revision))
        rows, owners = [], set()
        for n, (sid, state, rendered, grant) in enumerate(self.sql("""SELECT o.sid,o.state,o.rendered,g.data
                FROM link l JOIN occurrence o USING(name) LEFT JOIN grant_row g USING(name)
                WHERE l.revision=? ORDER BY o.n LIMIT ?""", (revision, LOOKUP_LINKS + 1))):
            require(n < LOOKUP_LINKS, "unsupported revision width")
            if grant:
                public = json.loads(grant)
                owners.add(sid)
                rows.append(dict(session=public["id"], binding=rendered, representation=public["sha256"],
                                 publicUrl=public["url"], state="available"))
            elif state in ("held", "withdrawn", "absent", "pending"):
                rows.append(dict(state=state))
        states = {r["state"] for r in rows}
        state = next(iter(states)) if len(states) == 1 else "partial" if rows else "unbound"
        if not rows and self.one("SELECT 1 FROM pending WHERE revision=?", revision):
            state = "pending"
        elif not self.one("SELECT 1 FROM revision WHERE id=?", revision):
            state = "unknown"
        answer["trace"] = dict(schema="itl-trace-view/v1", revision=revision, change=None,
                               madeBy=[], asOf=pin.revision, state=state, bindings=rows)
        for sid in sorted(owners):
            self._check_session(pin, sid, frames, permit, check, approval_bytes)
        return answer
