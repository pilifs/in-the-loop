"""A bounded, private history copy. No defaults for input, approvals, archives or journals."""
from contextlib import contextmanager, suppress
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile

from factory.landing import session_inventory as inventory
from factory.services import session_events, session_history as history, session_page_index as index
from factory.services.session_history import Incomplete, digest, encode, require

FORM = 2
READER = 1
PAGE = 64 << 10
RECORD = 64 << 10
RELEASE_RECORD = 4 << 20
OBJECT = 512 << 20
COPY = 8 << 30
MAX_PAGES = 1 << 20
MAX_ROWS = 2_000_000
SECTIONS = ("events", "revisions", "occurrences", "links", "grants", "pages", "pricing")
RULES = digest(encode(session_events.DECLARATIONS))


@dataclass(frozen=True)
class Streams:
    """Single-pass iterables of bounded JSON values. Split long commit lists into link rows."""

    events: object
    revisions: object
    occurrences: object
    links: object
    grants: object
    pages: object
    pricing: object


@dataclass(frozen=True)
class Pin:
    """Retained by the independent inventory owner. The head is the original recording head."""

    repo: str
    revision: str
    head: str
    seq: int
    prefix: str
    census: str
    grants: str
    edition: str
    counts: tuple
    lengths: tuple
    form: int = FORM
    reader: int = READER
    rules: str = RULES

    def check(self, current):
        require(type(self.form) is type(self.reader) is int and
                (self.form, self.reader, self.rules) == (FORM, READER, RULES), "unsupported reader")
        require(session_events._opaque(self.repo) and history.GIT.fullmatch(self.revision) and inventory.label(self.head))
        require(len(self.counts) == len(self.lengths) == len(SECTIONS))
        require(all(inventory.natural(n) and n <= MAX_ROWS for n in self.counts))
        require(all(inventory.natural(n) for n in self.lengths) and sum(self.lengths) <= COPY)
        require(inventory.natural(self.seq) and self.counts[0] == self.seq)
        require(all(inventory.DIGEST.fullmatch(d) for d in (self.prefix, self.census, self.grants, self.edition)))
        try:
            selected = current()
        except Exception:
            raise Incomplete("unavailable") from None
        require(selected is not None, "unavailable")
        require(type(selected) is Pin and selected == self and encode(asdict(selected)) == encode(asdict(self)), "stale")


@dataclass(frozen=True)
class Receipt:
    """The producer's physical commitment. Keep apart from the copied file."""

    pin: Pin
    page_bytes: int
    pages: int
    size: int
    manifest: str


@dataclass
class Work:
    pages: int = 0
    bytes: int = 0
    objects: int = 0
    decoded: int = 0
    records: int = 0
    scratch: int = 0
    lookup_pages: int = 0
    lookup_bytes: int = 0

    def reset(self):
        self.__dict__.update(vars(Work()))
        return self


@contextmanager
def _safe():
    try:
        yield
    except FileNotFoundError:
        raise Incomplete("missing") from None
    except (OSError, sqlite3.OperationalError, RuntimeError):
        raise Incomplete("unavailable") from None
    except (session_events.Gap, KeyError):
        raise Incomplete("missing") from None
    except (sqlite3.IntegrityError, session_events.Conflict):
        raise Incomplete("conflicting evidence") from None
    except history.INVALID:
        raise Incomplete("unknown") from None


def _chunks(lines, size):
    pending = bytearray()
    for line in lines:
        data = memoryview(line)
        while data:
            n = min(size - len(pending), len(data))
            pending.extend(data[:n])
            data = data[n:]
            if len(pending) == size:
                yield bytes(pending)
                pending.clear()
    if pending:
        yield bytes(pending)


def _lines(chunks, limit=RECORD):
    """Decode only complete records. A page can split any UTF-8 sequence."""
    tail = bytearray()
    for data in chunks:
        start = 0
        while (end := data.find(b"\n", start)) >= 0:
            require(len(tail) + end - start < limit, "unsupported record")
            tail.extend(data[start:end])
            yield bytes(tail)
            tail.clear()
            start = end + 1
        tail.extend(data[start:])
        require(len(tail) < limit, "unsupported record")
    require(not tail, "truncated record")


def _json(raw):
    doc = json.loads(raw.decode("utf-8"))
    require(encode(doc) == raw)
    return doc


def _record(value):
    """Bound encoding even when a producer offers a single enormous list or string."""
    left = RECORD

    def visit(item, depth):
        nonlocal left
        left -= 1
        require(left >= 0 and depth <= 32, "unsupported record")
        if isinstance(item, str):
            left -= len(item)
            require(left >= 0, "unsupported record")
        elif isinstance(item, dict):
            for key, child in item.items():
                require(isinstance(key, str))
                visit(key, depth + 1)
                visit(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                visit(child, depth + 1)
        else:
            require(type(item) in (int, bool, float, type(None)))

    visit(value, 0)
    raw = encode(value)
    require(len(raw) < RECORD, "unsupported record")
    return raw


def _capture(repo, revision, head, seq, streams, db=None, writer=None):
    """Hash the logical event export in v1 byte order, independently of frame boundaries."""
    require(inventory.natural(seq) and seq <= MAX_ROWS, "unsupported count")
    counts, lengths, hashes = [], [], {}
    for section in SECTIONS:
        hasher = sha256()
        count, length = 0, 0
        if section == "events":
            hasher.update(b'{"events":[')

        def rows():
            nonlocal count, length
            for value in getattr(streams, section):
                raw = _record(value)
                require(count < MAX_ROWS and length + len(raw) + 1 <= COPY, "unsupported count")
                if section == "events":
                    if count:
                        hasher.update(b",")
                    hasher.update(raw)
                else:
                    hasher.update(raw + b"\n")
                count += 1
                length += len(raw) + 1
                if db is not None:
                    db.add(section, value)
                yield raw + b"\n"

        if writer is None:
            for _ in rows():
                pass
        else:
            writer.section(section, _chunks(rows(), writer.width))
        if section == "events":
            require(count == seq, "missing")
            hasher.update(b'],' + encode(dict(form=session_events.FORM, repo=repo, seq=seq))[1:])
        counts.append(count)
        lengths.append(length)
        hashes[section] = hasher.hexdigest()
    require(counts[-1] == 1 and counts[2], "missing")
    return Pin(repo, revision, head, seq, hashes["events"],
               digest(encode([hashes[k] for k in ("revisions", "occurrences", "links")])),
               hashes["grants"], digest(encode([hashes["pages"], hashes["pricing"]])), tuple(counts), tuple(lengths))


def pin(repo, revision, head, seq, expected):
    """Use only independently audited observations here. Never discover evidence from a candidate."""
    with _safe():
        result = _capture(repo, revision, head, seq, expected)
        result.check(lambda: result)
        return result


class _Frames:
    """Each payload has a canonical range header. A fixed-size aggregate commits to the ordered headers."""

    def __init__(self, file, pin, width, work, *, writing):
        require(type(width) is int and 64 <= width <= PAGE, "unsupported page")
        self.file, self.width, self.work, self.writing = file, width, work, writing
        self.hash = sha256()
        self.control(dict(selection=asdict(pin), width=width))

    def control(self, value):
        data = encode(value) + b"\n"
        if self.writing:
            self.file.write(data)
        else:
            raw = self.file.read(len(data))
            require(len(raw) == len(data), "missing")
            require(raw == data, "stale")
        self.work.bytes += len(data)
        self.hash.update(data)
        require(self.work.bytes <= COPY, "unsupported copy")

    def section(self, name, chunks):
        offset = 0
        for data in chunks:
            require(self.work.pages < MAX_PAGES and 0 < len(data) <= self.width, "unsupported page")
            self.control([self.work.pages, name, offset, offset + len(data), len(data), digest(data)])
            self.file.write(data)
            self.work.pages += 1
            self.work.bytes += len(data)
            require(self.work.bytes <= COPY, "unsupported copy")
            offset += len(data)

    def read(self, name, size, *, lookup=None):
        number = self.work.pages if lookup is None else lookup
        for start in range(0, size, self.width):
            require(number < MAX_PAGES, "unsupported page")
            header = self.file.readline(512)
            require(header.endswith(b"\n"), "missing")
            n = min(self.width, size - start)
            data = self.file.read(n)
            require(len(data) == n, "missing")
            require(header == encode([number, name, start, start+n, n, digest(data)]) + b"\n", "stale")
            if lookup is None:
                self.hash.update(header)
                self.work.pages += 1
                self.work.bytes += len(header) + n
            else:
                self.work.lookup_pages += 1
                self.work.lookup_bytes += len(header) + n
            number += 1
            yield data

    def checkpoint(self, db):
        self.control(dict(checkpoint=self.hash.hexdigest(), pages=self.work.pages, bytes=self.work.bytes,
                          inventory=db.inventory, coverage=db.coverage))

    def finish(self, pin):
        work = self.work
        self.control(dict(end=self.hash.hexdigest(), pages=work.pages, through=work.bytes,
                          objects=work.objects, decoded=work.decoded, records=work.records))
        return Receipt(pin, self.width, work.pages, work.bytes, self.hash.hexdigest())


def _blocks(src, length, width):
    """The caller supplies a read-only binary stream that honors bounded read(size)."""
    while length:
        n = min(length, width)
        chunk = src.read(n)
        require(type(chunk) is bytes and 0 < len(chunk) <= n, "missing")
        length -= len(chunk)
        yield chunk
    require(src.read(1) == b"", "stale")


def _verified(db, sha, size, chunks, work):
    prefixes = db.sql("SELECT size,previous FROM prefix WHERE sha=? ORDER BY size,previous", (sha,))
    prior = next(prefixes, None)
    checksum, length, count = sha256(), 0, 0
    for line in _lines(chunks, RELEASE_RECORD):
        row = json.loads(line.decode("utf-8"))
        require(isinstance(row, dict) and isinstance(row.get("type"), str))
        raw = line + b"\n"
        checksum.update(raw)
        length += len(raw)
        count += 1
        while prior and prior[0] <= length:
            require(prior == (length, checksum.hexdigest()), "stale")
            prior = next(prefixes, None)
        yield raw
    require(count and prior is None and length == size and checksum.hexdigest() == sha, "stale")
    work.decoded += length
    work.records += count
    work.objects += 1
    db.sql("UPDATE release SET lines=? WHERE sha=?", (count, sha))


def _objects(db, frames, check, open_object=None):
    sha = ""
    while row := db.sql("SELECT sha,size FROM release WHERE sha>? ORDER BY sha LIMIT 1", (sha,)).fetchone():
        sha, size = row
        require(0 < size <= OBJECT, "unsupported object")
        check()
        if frames.writing:
            with open_object(sha) as stream:
                lines = _verified(db, sha, size, _blocks(stream, size, frames.width), frames.work)
                frames.section(sha, _chunks(lines, frames.width))
        else:
            db.sql("UPDATE release SET position=?,page=? WHERE sha=?",
                   (frames.file.tell(), frames.work.pages, sha))
            for _ in _verified(db, sha, size, frames.read(sha, size), frames.work):
                pass
        check()
    require(frames.work.objects == db.one("SELECT COUNT(*) FROM release"), "missing")


def _folder(path):
    folder = path.parent
    require(path.is_absolute() and folder.resolve() == folder)
    info = folder.stat()
    require(info.st_uid == os.getuid() and stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o077, "unavailable")
    return folder


def _checkpoint(db, frames, selection, current, progress):
    db.reconcile(selection.revision)
    selection.check(current)
    if progress:
        progress("before checkpoint")
    frames.checkpoint(db)
    if progress:
        progress("after checkpoint")
    selection.check(current)


def produce(path: Path, selection: Pin, current, streams: Streams, open_object, *,
            page_bytes=PAGE, progress=None, work=None):
    """Create one new private file. Incomplete attempts never replace a previously selected copy."""
    with _safe():
        selection.check(current)
        folder = _folder(path)
        work = work.reset() if work else Work()
        installed = None
        try:
            with index.scratch(folder, selection.repo, work) as db, tempfile.NamedTemporaryFile(dir=folder) as out:
                frames = _Frames(out, selection, page_bytes, work, writing=True)
                actual = _capture(selection.repo, selection.revision, selection.head, selection.seq, streams, db, frames)
                require(actual == selection, "stale")
                _checkpoint(db, frames, selection, current, progress)
                _objects(db, frames, lambda: selection.check(current), open_object)
                receipt = frames.finish(selection)
                out.flush()
                os.fsync(out.fileno())
                selection.check(current)
                original = os.fstat(out.fileno())
                os.link(out.name, path)
                installed = original
            selection.check(current)
            return receipt
        except BaseException:
            # Do not strand this attempt on a failed final check, or remove
            # an unrelated file if the destination existed or was replaced.
            with suppress(FileNotFoundError):
                if installed and os.path.samestat(installed, path.lstat()):
                    path.unlink()
            raise


def _source(frames, pin):
    def rows(name, length):
        for line in _lines(frames.read(name, length)):
            yield _json(line)
    return Streams(*(rows(k, n) for k, n in zip(SECTIONS, pin.lengths, strict=True)))


def _stamp(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not info.st_mode & 0o077
            and info.st_uid == os.getuid(), "unavailable")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def read(path: Path, receipt: Receipt, current, permit, *, revision=None, occurrence=None,
         work=None, progress=None, approval_bytes=None):
    """Cold verification, private coverage and optionally one historical lookup. Always rebuild the index."""
    with _safe():
        selection = receipt.pin
        selection.check(current)
        if approval_bytes is None:
            approval_bytes = index.APPROVAL_BYTES
        require(inventory.natural(approval_bytes) and 0 < approval_bytes <= history.LIMIT,
                "unsupported whole-session approval")
        folder = _folder(path)
        stamp = _stamp(path)
        require(inventory.natural(receipt.size) and inventory.natural(receipt.pages)
                and 0 < receipt.pages <= MAX_PAGES and 0 < receipt.size <= COPY
                and inventory.DIGEST.fullmatch(receipt.manifest) and stamp[2] == receipt.size, "stale")
        work = work.reset() if work else Work()
        with index.scratch(folder, selection.repo, work) as db, path.open("rb") as src:
            frames = _Frames(src, selection, receipt.page_bytes, work, writing=False)
            actual = _capture(selection.repo, selection.revision, selection.head, selection.seq,
                              _source(frames, selection), db)
            require(actual == selection, "stale")
            _checkpoint(db, frames, selection, current, progress)
            _objects(db, frames, lambda: selection.check(current))
            require(frames.finish(selection) == receipt and not src.read(1), "stale")
            selection.check(current)
            if progress:
                progress("verified")
            answer = db.answer(selection, revision, occurrence, frames, permit,
                               lambda: selection.check(current), approval_bytes)
        require(_stamp(path) == stamp, "stale")
        selection.check(current)
        return answer
