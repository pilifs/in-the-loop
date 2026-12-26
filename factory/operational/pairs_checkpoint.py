"""A disposable, sealed prefix of selected facts for the next reader.

The writer passes a verified prefix to a new child once. The child replaces that
anonymous file with just the new facts after each successful observation. Only
the writer touches SQLite. No saved bytes are ever a publishable response.
"""
from dataclasses import fields
import hashlib
import json
import os
from operator import attrgetter
import sqlite3

from factory.base.refs import encoded, key
from factory.rules.pairs import Fact, Journal
from . import database, pairs, pairs_board, pairs_policy


FORMAT = 1  # How rows are stored. The reader's `selection` notices by itself when a fact's fields or meaning change.
FACT = attrgetter(*(field.name for field in fields(Fact)))
MAX_APPEND = 64 << 20  # Bound a single handover, not the lifetime of a growing journal.
CHUNK = 7500  # Even doubled by JSON escaping, a document fits the store's 16 KiB limit.
INVALID = (KeyError, ValueError, TypeError, IndexError, OverflowError, RecursionError, OSError)


def identity(directory):
    """ITL appends and packs in place. Restore installs a new home and new end slots."""
    home = os.stat("home", dir_fd=directory, follow_symlinks=False)
    ends = os.stat("ends", dir_fd=directory, follow_symlinks=False)
    return key([home.st_dev, home.st_ino, home.st_ctime_ns, ends.st_dev, ends.st_ino])


def _header(fd):
    line, separator, _ = os.pread(fd, 1024, 0).partition(b"\n")
    pairs.require(separator)
    return json.loads(line), len(line) + 1


def implementation():
    """A partial scan cannot cross a code update, even when the selection is unchanged."""
    from factory import ROOT
    from . import revision

    files = {}
    for name in revision.FILES + revision.PAIR_FILES:
        path = ROOT / name
        for item in path.glob("*.py") if name == "factory/operational" else (path,):
            if item.suffix == ".py" and not item.name.startswith("test_"):
                files[str(item.relative_to(ROOT))] = hashlib.sha256(item.read_bytes()).hexdigest()
    return key(files)


def resume(fd, repository, source, *, code=None, position=None):
    """A finished position or the part of an unfinished reading. On a miss the child reads everything."""
    try:
        header, start = _header(fd)
        pairs.require(header["source"] == source)
        if "implementation" in header:
            pairs.require(code and header["implementation"] == code)
            # Check before decoding the saved facts. A finished checkpoint
            # can follow appends and needs no extra journal request.
            pairs.require(position and position() == tuple(header["target"]))
        pairs.require(os.fstat(fd).st_size == start + header["size"])
        with os.fdopen(os.dup(fd), "rb") as stream:
            stream.seek(start)
            events = tuple(Fact(*row) for line in stream for row in json.loads(line))
        pairs.require(len(events) == header["count"] and 0 < events[-1].seq <= header["seq"])
        return Journal(repository, header["head"], header["seq"], events)
    except INVALID:
        return None


def send(fd, source, previous, cut, *, partial_code=None, target=None):
    """Discard the request before answering. A cold read replaces every old chunk."""
    os.ftruncate(fd, 0)
    if not cut.events:
        return
    offset = len(previous.events) if previous else 0
    header = dict(source=source, seq=cut.seq, head=cut.head, count=len(cut.events), after=offset)
    if partial_code is not None:
        # A target can be ahead of the safe cursor. Never use it for paging.
        pairs.require(target and target[1] >= cut.seq)
        header["target"] = target
        header["implementation"] = partial_code
    line = (encoded(header) + "\n").encode("ascii")
    pairs.require(os.pwrite(fd, line, 0) == len(line))
    at = len(line)
    for i in range(offset, len(cut.events), 128):
        part = (encoded([FACT(e) for e in cut.events[i:i+128]]) + "\n").encode("ascii")
        if at + len(part) > MAX_APPEND:
            os.ftruncate(fd, 0)
            return
        pairs.require(os.pwrite(fd, part, at) == len(part))
        at += len(part)


def _pin(board, repository, header):
    labels = pairs_board.Labels(board["scope"], board["epoch"])
    return labels.opaque("work", repository, header["head"], header["seq"])


class Checkpoint:
    """One per child. Extend the digest in memory without rereading historical chunks.

    A new grant or a changed hold starts another epoch, but neither changes a recorded event. The
    reader decides under the present permit whether the prefix still fits this journal.
    """
    def __init__(self, db, cfg, permit):
        self.file = os.fdopen(os.memfd_create("pairs-checkpoint"), "w+b", buffering=0)
        self.fd = self.file.fileno()
        self.repository = permit.work
        self.reset()
        try:
            manifest = pairs.sealed(db, cfg)
            if "reading" in manifest:
                self._restore(db, manifest, manifest["reading"])
            elif "checkpoint" in manifest:
                self._restore(db, manifest, manifest["checkpoint"])
        except (*INVALID, sqlite3.Error, pairs_policy.Denied, database.Error):
            self.reset()
            os.ftruncate(self.fd, 0)

    def reset(self):
        self.digest = hashlib.sha256()
        self.size = self.chunks = self.count = 0
        self.reading = False

    def _restore(self, db, manifest, h):
        # The publication witness covers this header, including the digest of all the chunks.
        pairs.require(("reading" in manifest) == ("implementation" in h))
        pairs.require(h["format"] == FORMAT and 0 < h["count"] <= h["seq"]
                      and 0 < h["chunks"] <= h["size"] <= 2048 * h["count"]
                      and _pin(manifest, self.repository, h) == manifest["work"])
        header = (encoded(h) + "\n").encode("ascii")
        pairs.require(self.file.write(header) == len(header))
        for name, raw in db.execute("SELECT key,doc FROM pair_checkpoint ORDER BY key"):
            pairs.require(name == f"{self.chunks:08d}" and self.chunks < h["chunks"])
            text = pairs._value("pair_checkpoint", raw)["data"]
            pairs.require(type(text) is str)
            part = text.encode("ascii")
            pairs.require(0 < len(part) <= CHUNK and self.size + len(part) <= h["size"])
            pairs.require(self.file.write(part) == len(part))
            self.digest.update(part)
            self.chunks += 1
            self.size += len(part)
        pairs.require((self.size, self.chunks, self.digest.hexdigest()) == (h["size"], h["chunks"], h["digest"]))
        self.count = h["count"]
        self.reading = "implementation" in h

    def update(self, board):
        """Prepare the append before the publication transaction. A failed publish retires this child."""
        size = os.fstat(self.fd).st_size
        if not size:
            return None
        h, start = _header(self.fd)
        if not h["after"]:
            self.reset()
        if size > MAX_APPEND or h["after"] != self.count:
            return None
        pairs.require(("implementation" in h) == (board is None))
        if board is not None:
            pairs.require(_pin(board, self.repository, h) == board["workPin"])
        else:
            pairs.require(h["count"] > h["after"] and size > start)
        first = self.chunks
        rows = []
        for off in range(start, size, CHUNK):
            part = os.pread(self.fd, CHUNK, off)
            pairs.require(len(part) == min(CHUNK, size-off))
            self.digest.update(part)
            self.size += len(part)
            rows.append((f"{self.chunks:08d}", pairs._document("pair_checkpoint", data=part.decode("ascii"))))
            self.chunks += 1
        self.count = h["count"]
        header = dict(h, format=FORMAT, size=self.size, chunks=self.chunks, digest=self.digest.hexdigest())
        return header, first, rows


def save(db, update):
    _, first, rows = update
    if not first:
        db.execute("DROP TABLE IF EXISTS pair_checkpoint")
        database._create_tables(db, ("pair_checkpoint",))
    db.executemany("INSERT INTO pair_checkpoint VALUES (?,?)", rows)
