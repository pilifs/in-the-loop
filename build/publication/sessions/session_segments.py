"""Bounded read-only access to Q103's packed v1 cuts. Scratch contains only indexes."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import sqlite3
from struct import Struct, error as StructError
from tempfile import TemporaryFile

import capture_store
from factory.base.refs import encoded, key
from factory.services.session_capture import require
from factory.services.session_events import Gap, Invalid


BLOCK = 64 << 10
# Rendered position, position within its segment, size, segment identity and block digest.
_PAGE = Struct(">QQI32s32s")


@contextmanager
def _evidence():
    """Treat an unreadable local cut as a gap without disclosing its contents or path."""
    try:
        yield
    except Invalid:
        raise
    except (OSError, sqlite3.Error, KeyError, ValueError, TypeError, OverflowError, RecursionError, StructError):
        raise Gap("unavailable or damaged protected cut") from None


def _metadata(path):
    with path.open("rb") as f:
        raw = f.read(BLOCK + 1)
    require(len(raw) <= BLOCK, "oversize capture metadata")
    doc = json.loads(raw)
    require(type(doc) is dict, "invalid capture metadata")
    return doc


def _items(db, cut, count, order):
    """Walk the packed chain backwards, then visit the pinned rows in rendering order."""
    common = {k: cut[k] for k in ("stream", "generation", "scanner", "normalizer")}

    def observation(head, seq):
        row = db.execute("SELECT previous,start,end,sha,bytes FROM observations WHERE head=?", (head,)).fetchone()
        require(row, "missing capture predecessor")
        return dict(common, sequence=seq, predecessor=row[0], sourceStart=row[1], sourceEnd=row[2],
                    sha256=row[3], bytes=row[4])

    head = cut["head"]
    for seq in reversed(range(count)):
        # Validate the sequence before growing scratch, even on a cyclic or inflated chain.
        item = observation(head, seq)
        require(key(item) == head, "damaged capture observation")
        order.write(bytes.fromhex(head))
        head = item["predecessor"]
    require(head is None, "wrong capture chain length")
    previous = None
    for seq in range(count):
        order.seek(32 * (count - seq - 1))
        head = order.read(32).hex()
        item = observation(head, seq)
        require(item["predecessor"] == previous, "different capture predecessor")
        yield item
        previous = head
    require(previous == cut["head"], "wrong capture head")


def _descriptor(db, cut, identity, order):
    """Hash the original canonical expanded v1 JSON without building the segments array."""
    count = cut["segmentCount"]
    require(type(count) is int and count > 0 and "segments" not in cut, "expected packed cut")
    running = sha256(b"{")
    for i, name in enumerate(sorted((cut.keys() - {"segmentCount"}) | {"segments"})):
        if i:
            running.update(b",")
        running.update(encoded(name).encode() + b":")
        if name != "segments":
            running.update(encoded(cut[name]).encode())
            continue
        running.update(b"[")
        for item in _items(db, cut, count, order):
            if item["sequence"]:
                running.update(b",")
            running.update(encoded(item).encode())
            yield item
        running.update(b"]")
    running.update(b"}")
    require(running.hexdigest() == identity, "damaged capture descriptor")


def _blob(db, digest):
    row = db.execute("SELECT rowid FROM segments WHERE sha=?", (digest,)).fetchone()
    require(row, "missing protected segment")
    return db.blobopen("segments", "data", row[0], readonly=True)


class Segments:
    """Verify fully before exposing a byte. Recheck the exact touched blocks after any seek."""

    @_evidence()
    def __init__(self, store, row, seal, guard, scratch):
        self._store, self._guard = store, guard
        self._directory = store.stream(row["stream"])
        identity = row["descriptor"]
        store.object(identity)  # Validate before use as a filename.
        self._binding = store.root / "bindings" / key([row["session"], seal.digest]) / identity
        self._path = self._directory / "cuts" / identity
        self._ref = dict(stream=row["stream"], cutId=identity)
        self._cut = _metadata(self._path)
        expected = dict(schema=capture_store.FORMAT, session=row["session"], stream=row["stream"],
                        generation=row["generation"], scanner=row["scanner"], sourceEnd=seal.boundary,
                        bytes=seal.length, sha256=seal.digest)
        require(all(self._cut[k] == v for k, v in expected.items()), "different protected cut")
        self.normalizer = self._cut["normalizer"]
        self.length = seal.length
        self._scratch = scratch
        self._pages = TemporaryFile(dir=scratch)
        self._count = 0
        self.octets = 0

    def close(self):
        self._pages.close()

    @contextmanager
    def _snapshot(self):
        with self._store._read_lock(self._directory), closing(
                capture_store.CaptureIndex(self._directory, readonly=True)) as index:
            require(index.db is not None and _metadata(self._binding) == self._ref
                    and _metadata(self._path) == self._cut, "missing or changed capture binding")
            index.db.execute("BEGIN")
            yield index.db

    @_evidence()
    def verify(self):
        running, position = sha256(), 0
        with self._snapshot() as db, TemporaryFile(dir=self._scratch) as order:
            for item in _descriptor(db, self._cut, self._ref["cutId"], order):
                digest = item["sha256"]
                with _blob(db, digest) as body:
                    require(len(body) == item["bytes"], "wrong segment length")
                    part = sha256()
                    for start in range(0, len(body), BLOCK):
                        self._guard()
                        data = body.read(BLOCK)
                        require(data, "short segment")
                        part.update(data)
                        self._pages.write(_PAGE.pack(position, start, len(data), bytes.fromhex(digest),
                                                     sha256(data).digest()))
                        self._count += 1
                        running.update(data)
                        position += len(data)
                    require(part.hexdigest() == digest, "changed segment")
            self.scratch = 32 * self._cut["segmentCount"] + self._pages.tell()
        require(position == self.length and running.hexdigest() == self._cut["sha256"], "wrong rendered cut")

    def _page(self, index):
        self._pages.seek(index * _PAGE.size)
        return _PAGE.unpack(self._pages.read(_PAGE.size))

    @_evidence()
    def read(self, position, size):
        if size == 0:
            return b""
        low, high = 0, self._count
        while low < high:
            mid = (low + high) // 2
            if self._page(mid)[0] <= position:
                low = mid + 1
            else:
                high = mid
        result = bytearray()
        with self._snapshot() as db:
            for index in range(low - 1, self._count):
                self._guard()
                offset, start, length, digest, expected = self._page(index)
                with _blob(db, digest.hex()) as body:
                    body.seek(start)
                    data = body.read(length)
                self.octets += len(data)
                skip = position - offset
                require(0 <= skip < length and len(data) == length and sha256(data).digest() == expected,
                        "changed protected block")
                piece = data[skip:skip + size - len(result)]
                result.extend(piece)
                position += len(piece)
                if len(result) == size:
                    return bytes(result)
        require(False, "incomplete protected source")
