"""Opt-in continuation of the disposable session journal. No persistent index is an input."""
from contextlib import contextmanager
from copy import copy
from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import groupby, islice
import re
import shutil

from factory.base.refs import key
from factory.services import dark_box, session_events as cuts, session_journal, session_parts, session_scale_index as index

FORM, READER = 2, 1
PAGE = 128
MARK = "session/continuation-v2"
CODE = "session-continuation-v2"
RECORDER = "session-rehearsal"


def _check(ok):
    cuts._require(ok, "inconsistent session continuation", cuts.Gap)


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


@dataclass(frozen=True)
class _Origin:
    form: int
    reader: int
    repo: str
    journal: str
    generation: str
    recorder: str
    declarations: str
    policy: str
    entries: int


@dataclass(frozen=True)
class _End:
    seq: int
    head: str
    digest: str
    batches: int

    def batch(self, events):
        # Include the exact predecessor even when the same facts occur in another generation.
        digest = key([asdict(self), events])
        return f"{CODE}:{self.head}:{digest}", digest


@dataclass(frozen=True)
class Prefix:
    _origin: _Origin
    _end: _End
    view: index.View

    @property
    def head(self):
        return self._end.head

    @property
    def seq(self):
        return self._end.seq


def position(prefix):
    """Q174 can pin this opaque record outside the state being recovered."""
    return {**asdict(prefix._origin), **asdict(prefix._end)}


def extends(point, prefix):
    """Only a complete, verified request can be a predecessor."""
    if type(point) is not dict or type(point.get("seq")) is not int or not 0 <= point["seq"] <= prefix.seq:
        return False
    end = _known(prefix.view.db, point["seq"])
    if not end:
        return False
    expected = {**asdict(prefix._origin), **asdict(end)}
    return point == expected and all(type(point[k]) is type(v) for k, v in expected.items())


def _repository(work):
    file = work._directory / ".git/itl/repository"
    _check(not file.is_symlink() and file.is_file())
    return file.read_text(encoding="ascii").strip()


def _rules(work):
    directory = work._directory / ".itl/events"
    _check(not directory.parent.is_symlink() and not directory.is_symlink())
    declarations = {p.name: sha256(p.read_bytes()).hexdigest() for p in (cuts.KINDS, session_parts.KINDS)}
    _check({p.name for p in directory.iterdir()} == declarations.keys())
    for name, digest in declarations.items():
        path = directory / name
        _check(not path.is_symlink() and path.is_file() and sha256(path.read_bytes()).hexdigest() == digest)
    return key(declarations)


def _remember(db, end):
    db.execute("INSERT INTO checkpoints VALUES(?,?,?,?)", (end.seq, end.head, end.digest, end.batches))


def _known(db, seq):
    row = db.execute("SELECT * FROM checkpoints WHERE seq=?", (seq,)).fetchone()
    return _End(*row) if row else None


def _origin(work, repo, policy, generation, entries):
    # 'kinds check' compares the actual registered definitions, including nested fields.
    rules = _rules(work)
    code, _, _ = work._run([work._program, "work", "kinds", "check"], b"", work._directory, work._timeout)
    _check(code == 0)
    journal = _repository(work)
    _check(cuts._opaque(repo) and cuts._opaque(journal) and _digest(generation) and _digest(policy)
           and type(entries) is int and entries > 0)
    return _Origin(FORM, READER, repo, journal, generation, RECORDER, rules, policy, entries)


class _Journal:
    """One reader per connection. Independent writers use independent indexes and ITL's CAS."""

    def __init__(self, work, origin, db):
        self._work, self._origin, self._db = work, origin, db
        self.repo = origin.repo
        self._end = _End(0, origin.generation, key(asdict(origin)), 0)
        with db:
            _remember(db, self._end)

    def _page(self, after):
        _check(self._origin.journal == _repository(self._work) and self._origin.declarations == _rules(self._work))
        try:
            result = self._work.ask({"value": MARK}, {"list": {"after": after, "limit": PAGE}})
        except dark_box.client().Refused as error:
            raise cuts.Gap("journal no longer covers the selected prefix") from error
        marker, page = result["answers"]
        seq, head = result["seq"], result["head"]
        _check(type(seq) is int and seq >= after and _digest(head) and marker["name"] == MARK)
        if seq == 0:
            _check(marker == dict(name=MARK, generation=0, value=None) and head == self._origin.generation)
            end = _End(0, head, key(asdict(self._origin)), 0)
        else:
            _check(type(marker["generation"]) is int and 0 < marker["generation"] <= seq and _digest(marker["value"]))
            end = _End(seq, head, marker["value"], marker["generation"])
        rows = page["events"]
        _check(len(rows) == min(PAGE, seq - after) and page["after"] == (after + PAGE if len(rows) == PAGE else None))
        for n, row in enumerate(rows, after + 1):
            _check(type(row["seq"]) is int and row["seq"] == n and row["consumers"] == [] and "command" not in row)
            _check(row["recorded"].get("code") == CODE
                   and row["recorded"]["by"] == dark_box.client().service(self._origin.recorder))
        return end, rows

    def _rows(self, end, rows):
        while True:
            yield from rows
            after = rows[-1]["seq"]
            if after == end.seq:
                return
            current, rows = self._page(after)
            cuts._require(current == end, "journal moved between pages", cuts.Conflict)

    def _follow(self, end, rows):
        """Read each missing event once. Keep intermediate checkpoints private until the end agrees."""
        view = index.View(self._db, self.repo, self._end.seq, writing=True)
        digest, batches = self._end.digest, self._end.batches
        for request, group in groupby(self._rows(end, rows), lambda r: r["recorded"]["request"]):
            batch = list(islice(group, PAGE + 1))
            _check(len(batch) <= PAGE and all(row["recorded"] == batch[0]["recorded"] for row in batch))
            words = request.split(":")
            _check(len(words) == 3 and _digest(words[1]))
            previous = _End(view.seq, words[1], digest, batches)
            if previous.seq == self._end.seq:
                _check(previous == self._end)
            else:
                _remember(self._db, previous)
            events = [row["event"] for row in batch]
            actual, digest = previous.batch(events)
            _check(request == actual)
            for event in events:
                _check(view.add(event) is not None)
            batches += 1
        _check(_End(view.seq, end.head, digest, batches) == end)
        # A non-event request also moves the head. Never mistake that for the last batch.
        status = self._work.status()
        cuts._require(status["head"] == end.head, "journal moved during read", cuts.Conflict)
        _check(status["requests"] == self._origin.entries + batches)
        _remember(self._db, end)

    def read(self):
        end, rows = self._page(self._end.seq)
        if rows:
            with self._db:
                self._follow(end, rows)
            self._end = end
        else:
            _check(end == self._end)
        return Prefix(self._origin, end, index.View(self._db, self.repo, end.seq))

    def append(self, *events, expect=None):
        """Preflight the whole bounded batch. Verify ITL's actual records before exposing a view."""
        cuts._require(len(events) <= PAGE, "session batch too large")
        itl = dark_box.client()
        cuts._require(self._work._by == itl.service(self._origin.recorder), "consumer cannot append")
        before = self.read()
        view = index.View(self._db, self.repo, before.seq, writing=True)
        with self._db:
            fresh, pieces = [], set()
            for event in events:
                item = view.add(event)
                if event["kind"] == session_parts.PART:
                    cuts._require(event["id"] not in pieces, "repeated binding part", cuts.Conflict)
                    pieces.add(event["id"])
                if item is not None:
                    fresh.append(item)
            if not fresh:
                return before
            cuts._require(expect is None or expect == before.head, "journal head moved", cuts.Conflict)
            request, digest = self._end.batch(fresh)
            try:
                receipt = self._work.apply(*({"record": row} for row in fresh),
                                           itl.put(MARK, digest, self._end.batches),
                                           id=request, expect=before.head)
            except (itl.Refused, itl.Conflict) as error:
                raise cuts.Conflict("journal write refused or moved") from error
            end, rows = self._page(before.seq)
            accepted = _End(view.seq, receipt["head"], digest, self._end.batches + 1)
            if end.seq > accepted.seq:
                # Another writer followed our successful CAS before readback. Check both requests
                # in order, and require the exact boundary in the receipt, even on a repeated write.
                self._db.rollback()
                self._follow(end, rows)
                _check(_known(self._db, accepted.seq) == accepted)
            else:
                cuts._require(end == accepted and all(r["recorded"]["request"] == request for r in rows)
                              and [r["event"] for r in rows] == fresh, "journal write changed or moved", cuts.Conflict)
                _remember(self._db, end)
        self._end = end
        return Prefix(self._origin, end, index.View(self._db, self.repo, end.seq))

    def resume(self, point, *, catch_up=False):
        fixture = session_journal._Rehearsal(self._work, self.repo)
        return resume(fixture, point, policy=self._origin.policy, catch_up=catch_up)


@contextmanager
def resume(fixture, point, *, policy, catch_up=False):
    """Cold start from an independently pinned position and the surviving disposable ITL journal.

    Require the same end unless the caller explicitly requests a verified extension.
    No local projection, prior owner object or archive permissions are restored from the pin.
    """
    _check(type(fixture) is session_journal._Rehearsal and type(point) is dict and type(catch_up) is bool)
    work = copy(fixture._work)
    work._code = CODE
    origin = _origin(work, fixture.repo, policy, point.get("generation"), point.get("entries"))
    _check(all(point.get(k) == v and type(point[k]) is type(v) for k, v in asdict(origin).items()))
    with index.index() as db:
        other = _Journal(work, origin, db)
        prefix = other.read()
        audit = work._call("audit")
        cuts._require(prefix.head == audit["head"], "journal moved during audit", cuts.Conflict)
        _check(audit["entries"] == origin.entries + other._end.batches and extends(point, prefix)
               and (catch_up or point["seq"] == prefix.seq))
        yield other


@contextmanager
def rehearsal(repo, *, policy):
    """Only a freshly created disposable repository can enter this path."""
    cuts._require(_digest(policy), "expected a policy digest")
    with session_journal.rehearsal(repo) as fixture, index.index() as db:
        work = fixture._work
        shutil.copyfile(session_parts.KINDS, work._directory / ".itl/events" / session_parts.KINDS.name)
        code, _, _ = work._run([work._program, "work", "kinds", "update", "--by", "service:" + RECORDER],
                               b"", work._directory, work._timeout)
        _check(code == 0)
        work._code = CODE
        audit = work._call("audit")
        origin = _origin(work, repo, policy, audit["head"], audit["entries"])
        journal = _Journal(work, origin, db)
        _check(journal.read().seq == 0)
        yield journal
