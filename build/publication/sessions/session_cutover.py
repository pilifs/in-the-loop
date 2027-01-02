"""Off-line migration of a bounded, externally pinned rehearsal range. No host or transfer client."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re
import sqlite3

from factory.services import session_events as events
from factory.services.session_archive_store import digest, encode


BATCH = 32
ROW = 64 << 10
FORM = "session-cutover/1"
STORES = ("private", "archive", "sessions", "legacy", "replacement")


class Stop(ValueError):
    """The operator sees a reason from the rehearsal, never an input value."""


def need(condition, why):
    if not condition:
        raise Stop(why)


def _hash(rows):
    running = sha256()
    for raw in rows:
        running.update(len(raw).to_bytes(8))
        running.update(raw)
    return running.hexdigest()


@dataclass(frozen=True)
class Boundary:
    base: str
    revision: str
    repository: str
    export: str                 # Independent legacy index, including every source and policy position.
    rules: str
    generations: tuple         # Ordered as STORES. A location and a generation for each.
    journal: str
    event_head: str
    positions: tuple           # Count and ordered digest of each import stream.

    def pin(self):
        return digest(encode([FORM, asdict(self)]))


class Range:
    """Protected metadata only. Preserve the older evidence without inventing native events."""

    def __init__(self, base, revision, export, rules, generations, legacy, prefix):
        need(all(re.fullmatch("[0-9a-f]{40}", x) for x in (base, revision)), "unpinned Git")
        need(all(re.fullmatch("[0-9a-f]{64}", x) for x in (export, rules)), "unpinned input")
        need(len(generations) == len(STORES)
             and all(type(name) is str and name and type(n) is int and n > 0 for name, n in generations)
             and len({name for name, _ in generations}) == len(STORES), "aliased destinations")
        need(legacy.keys() == {"protection", "catalog", "receipts"} and
             all(type(rows) in (list, tuple) and 0 < len(rows) <= 8192
                 and all(type(r) in (dict, list) and r for r in rows) for rows in legacy.values()),
             "missing inventory")
        self.rows = {}
        used = 0
        need(0 <= prefix.seq <= events.LIMIT, "unsupported journal extent")
        for name in ("protection", "catalog", "receipts", "events"):
            values = prefix.view.events.values() if name == "events" else legacy[name]
            prepared = []
            for value in values:
                raw = encode(value)
                used += len(raw)
                need(len(raw) <= ROW and used <= 16 << 20, "oversize evidence")
                prepared.append(raw)
            self.rows[name] = tuple(prepared)
        need(prefix.seq == len(self.rows["events"]) and prefix.head, "incomplete event prefix")
        positions = tuple((name, len(rows), _hash(rows)) for name, rows in self.rows.items())
        origin = asdict(prefix._origin) if hasattr(prefix, "_origin") else [events.FORM, prefix.view.repo]
        self.boundary = Boundary(base, revision, prefix.view.repo, export, rules, tuple(generations),
                                 digest(encode(origin)), prefix.head, positions)

    def pin(self):
        return self.boundary.pin()

    def stream(self):
        for name, rows in self.rows.items():
            for seq, raw in enumerate(rows):
                yield name, seq, raw


@contextmanager
def _validated():
    try:
        yield
    except Stop:
        raise
    except (sqlite3.Error, TypeError, KeyError, IndexError, ValueError, RecursionError, OverflowError):
        raise Stop("invalid projection") from None


def _boundary(raw):
    bound = Boundary(**json.loads(raw))
    need(encode(asdict(bound)) == raw and [row[0] for row in bound.positions] ==
         ["protection", "catalog", "receipts", "events"], "invalid boundary")
    return bound


class Import:
    """Only one private SQLite projection. Check each durable batch again before resuming."""

    def __init__(self, db, *, create=False):
        self.db = db
        if create:
            db.executescript("""
                CREATE TABLE imported (n INTEGER PRIMARY KEY, area TEXT, seq INTEGER, body BLOB,
                                       UNIQUE(area, seq));
                CREATE TABLE boundary (id INTEGER PRIMARY KEY CHECK(id=1), doc BLOB, ready INTEGER);
            """)

    def _check(self, source, pin):
        need(source.pin() == pin, "keeper pin changed")
        boundary = source.boundary
        saved = self.db.execute("SELECT doc,ready FROM boundary").fetchone()
        if saved:
            old = asdict(_boundary(saved[0]))
            fixed = asdict(boundary)
            for k in ("positions", "event_head"):
                fixed.pop(k)
            need(all(encode(old[k]) == encode(value) for k, value in fixed.items()), "input changed")
            # The legacy export is immutable. Only the same native journal may grow.
            for name, count, mark in old["positions"]:
                rows = source.rows[name]
                need((count == len(rows) or name == "events" and count < len(rows))
                     and _hash(rows[:count]) == mark, "broken input continuity")
            same_count = old["positions"][-1][1] == len(source.rows["events"])
            need(same_count == (old["event_head"] == boundary.event_head), "different journal head")
        for name, count, mark in boundary.positions:
            need(len(source.rows[name]) == count and _hash(source.rows[name]) == mark, "input moved")
        stream = source.stream()
        count = 0
        for n, area, seq, raw in self.db.execute("SELECT * FROM imported ORDER BY n"):
            need(saved and n == count and next(stream, None) == (area, seq, raw), "damaged batch")
            count += 1
        return stream, count, saved

    @_validated()
    def advance(self, source, pin, *, limit=BATCH, budget=ROW*BATCH, interrupt=lambda: None):
        need(type(limit) is int and 0 < limit <= BATCH, "invalid batch")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            stream, count, _ = self._check(source, pin)
            self.db.execute("INSERT OR REPLACE INTO boundary VALUES(1,?,0)", (encode(asdict(source.boundary)),))
            used = 0
            for _ in range(limit):
                item = next(stream, None)
                if item is None:
                    break
                area, seq, raw = item
                used += len(raw)
                need(used <= budget, "scratch exhausted")
                self.db.execute("INSERT INTO imported VALUES(?,?,?,?)", (count, area, seq, raw))
                count += 1
            interrupt()
            return dict(rows=count, scratch=used, lag=sum(map(len, source.rows.values())) - count)

    @_validated()
    def finish(self, source, pin, current):
        """The caller holds its input fence through this transaction. Check the cutoff at both ends."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            need(current() == pin, "catch up")
            stream, _, saved = self._check(source, pin)
            need(saved and saved[0] == encode(asdict(source.boundary)) and next(stream, None) is None,
                 "incomplete import")
            self._view(source.boundary.repository)
            need(current() == pin, "catch up")
            self.db.execute("UPDATE boundary SET ready=1")

    def _view(self, repo):
        rows = self.db.execute("SELECT body FROM imported WHERE area='events' ORDER BY seq")
        return events.replay(repo, (json.loads(raw) for raw, in rows))

    @_validated()
    def read(self, current, *, include_metadata=False):
        """Validate the independent current head and every imported byte, also after a restore."""
        with self.db:
            self.db.execute("BEGIN")
            row = self.db.execute("SELECT doc,ready FROM boundary").fetchone()
            need(row and row[1], "import paused")
            bound = _boundary(row[0])
            pin = current()
            need(bound.pin() == pin, "stale projection")
            counts = {}
            for name, count, mark in bound.positions:
                rows = self.db.execute("SELECT seq,body FROM imported WHERE area=? ORDER BY seq", (name,))
                def checked():
                    counts[name] = 0
                    for seq, raw in rows:
                        need(counts[name] == seq, "incomplete batch")
                        counts[name] += 1
                        yield raw
                need(_hash(checked()) == mark and counts[name] == count, "damaged projection")
            need(sum(counts.values()) == self.db.execute("SELECT count(*) FROM imported").fetchone()[0],
                 "unknown rows")
            view = self._view(bound.repository)
            if include_metadata:
                metadata = {name: [json.loads(raw) for raw, in self.db.execute(
                    "SELECT body FROM imported WHERE area=? ORDER BY seq", (name,))]
                    for name in counts if name != "events"}
                need(current() == pin, "catch up")
                return view, counts, metadata
            need(current() == pin, "catch up")
            return view, counts


@dataclass(frozen=True)
class Action:
    stream: str
    identity: str
    state: str
    target: str


def decisions(view):
    """Only the ITL projection supplies this side of the shadow. No effect dispatch."""
    for key, event in view.events.items():
        if event["kind"] in ("CutSealed", "CutRevised"):
            cut = view.cut(key)
            yield Action("capture", key, "sealed", digest(encode(cut)))
        if event["kind"] == "CutGap":
            yield Action("gap", key, "reported", digest(encode(event["data"])))
        if event["kind"] == "CutCorrected":
            yield Action("correction", key, "corrected", digest(encode(event["data"])))
        if event["kind"] == "CutEffectAttempted" and event["data"]["result"] != "performed":
            yield Action("attempt", key, event["data"]["result"], digest(encode(event["data"])))
    for attempt, key in view.prepared.items():
        data = view.events[key]["data"]
        result = view.git.get(attempt)
        state = view.events[result]["data"]["outcome"] if result else "pending"
        if state == "refused" or not result or data["revision"] not in view.bindings:
            yield Action("preparation", attempt, state, digest(encode(data["pins"])))
    for rev in view.bindings:
        yield Action("commit", rev, "accepted", digest(encode(view.required(rev)["pins"])))
    for (cut, access), decision in view.permissions.items():
        grant = view.events[decision]
        if grant["kind"] == "CutWithdrawn":
            yield Action(access, cut, "withdrawn", decision)
        else:
            target = grant["data"]["target"]
            state = view.status(cut, access, target["purpose"])
            yield Action(access, cut, state, digest(encode([view.requests.get(decision), target])))


class Shadow:
    """No landing counters. A changed rule, form or scope starts a separate observation period."""

    def __init__(self):
        self.rule = None
        self.seen = {}
        self.failures = set()

    def compare(self, rule, sample, observed, view, *, complete, lag, coverage):
        if self.rule != rule:
            self.rule, self.seen, self.failures = rule, {}, set()
        actual, proposed = Counter(observed), Counter(decisions(view))
        missing, extra = actual - proposed, proposed - actual
        complete = complete is True and bool(actual) and not view.gaps
        clean = complete and lag == 0 and not missing and not extra
        claims = {(view.repo, a.stream, a.identity): coverage[a.stream, a.identity]
                  for a in actual if (a.stream, a.identity) in coverage}
        fingerprint = digest(encode([sorted((tuple(vars(a).values()), n) for a, n in actual.items()),
                                     sorted(claims.items())]))
        if clean and sample in self.seen and self.seen[sample][0] != fingerprint:
            self.seen.pop(sample)
            self.failures.add(sample)
            raise Stop("sample changed")
        if clean:
            self.failures.discard(sample)
            self.seen[sample] = fingerprint, claims
        else:
            self.seen.pop(sample, None)
            if lag == 0 and (missing or extra):
                self.failures.add(sample)
        credited = {}
        for _, rows in self.seen.values():
            for key, label in rows.items():
                need(credited.setdefault(key, label) == label, "ambiguous coverage")
        totals = Counter(credited.values())
        return dict(form=FORM, rules=rule, complete=complete, lag=lag, missing=missing.total(), extra=extra.total(),
                    unexplained=len(self.failures), effects=dict(Counter(a.stream for a in actual.elements())),
                    coverage=dict(totals), fixtureSamples=len(self.seen), liveSamples=0, status="pending live evidence")


STAGES = ("capture", "transfer", "readers", "commits", "release")
READERS = {"legacy": {"legacy"}, "compat": {"legacy", "events"}, "events": {"legacy", "events"}}


class Switches:
    """Local owner epochs and idempotent receipts. Does not operate any external writer or route."""

    def __init__(self, db, *, create=False):
        self.db = db
        if create:
            with db:
                db.executescript("""
                    CREATE TABLE owners (stage TEXT PRIMARY KEY, owner TEXT, epoch INTEGER, pending TEXT);
                    CREATE TABLE moves (id TEXT PRIMARY KEY, intent BLOB, done INTEGER);
                    CREATE TABLE accepted (position INTEGER PRIMARY KEY, tip TEXT UNIQUE);
                """)
                db.executemany("INSERT INTO owners VALUES(?, 'legacy', 0, NULL)", [(s,) for s in STAGES])

    def state(self, stage):
        row = self.db.execute("SELECT owner,epoch,pending FROM owners WHERE stage=?", (stage,)).fetchone()
        need(row, "unknown stage")
        return row

    def guard(self, stage, owner, epoch):
        need(self.state(stage) == (owner, epoch, None), "paused or fenced")
        self._ordered(stage, owner)
        need(not self.tip() or owner != "legacy", "incompatible reader")

    def _ordered(self, stage, target):
        if target == "legacy":
            for later in STAGES[STAGES.index(stage)+1:]:
                owner, _, pending = self.state(later)
                need(owner == "legacy" and pending is None, "dependent owner active")
        else:
            for earlier in STAGES[:STAGES.index(stage)]:
                owner, _, pending = self.state(earlier)
                need(owner != "legacy" and pending is None, "prerequisite paused")

    def tip(self):
        row = self.db.execute("SELECT tip FROM accepted ORDER BY position DESC LIMIT 1").fetchone()
        return row and row[0]

    def accept(self, epoch, prior, revision):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.guard("commits", "events", epoch)
            need(prior == self.tip() and re.fullmatch("[0-9a-f]{40}", revision), "different accepted tip")
            self.db.execute("INSERT INTO accepted(tip) VALUES(?)", (revision,))

    def pause(self, operation, stage, epoch, target, tip, evidence, *, obligations,
              supersedes=None, authorize=None):
        """Persist the old-owner fence before attempting to drain anything."""
        need(target in READERS and operation and evidence, "unbound move")
        need(obligations and set(obligations) <= READERS["compat"], "unknown obligations")
        intent = encode([stage, epoch, target, tip, evidence, sorted(obligations), supersedes])
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute("SELECT intent FROM moves WHERE id=?", (operation,)).fetchone()
            if old:
                need(old[0] == intent, "reused operation")
                return
            owner, actual, pending = self.state(stage)
            need((actual, pending, self.tip()) == (epoch, supersedes, tip), "stale owner")
            if supersedes is None:
                need(owner != target, "unchanged owner")
            else:
                # Supersession leaves the old writer fenced, even on a return to the same mode.
                need(authorize and authorize() == evidence, "unapproved supersession")
                changed = self.db.execute("UPDATE moves SET done=-1 WHERE id=? AND done=0", (supersedes,))
                need(changed.rowcount == 1, "different pending move")
            self.db.execute("INSERT INTO moves VALUES(?,?,0)", (operation, intent))
            self.db.execute("UPDATE owners SET pending=? WHERE stage=?", (operation, stage))

    def finish(self, operation, current, reconcile, *, approved, before=lambda: None):
        """Fresh destination checks run under the fixture fence. Lost replies retry this same operation."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT intent,done FROM moves WHERE id=?", (operation,)).fetchone()
            need(row, "unknown move")
            (stage, epoch, target, tip, evidence, obligations, _), done = json.loads(row[0]), row[1]
            need(done in (0, 1), "superseded move")
            if done:
                return epoch + 1
            need(self.state(stage)[1:] == (epoch, operation) and self.tip() == tip, "stale switch")
            need(approved is True and current() == evidence, "no current authorization")
            required = set(obligations) | ({"events"} if tip else set())
            need(required and required <= READERS[target], "incompatible reader")
            self._ordered(stage, target)
            need(reconcile() is True, "unknown effects")
            before()
            need(current() == evidence and self.tip() == tip, "moved at switch")
            self.db.execute("UPDATE owners SET owner=?,epoch=?,pending=NULL WHERE stage=?",
                            (target, epoch + 1, stage))
            self.db.execute("UPDATE moves SET done=1 WHERE id=?", (operation,))
            return epoch + 1
