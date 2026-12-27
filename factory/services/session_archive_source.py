"""One seekable Q103 source. The caller closes it at the end of one Q101 attempt."""
from contextvars import ContextVar
from dataclasses import asdict
import os

from factory.base.refs import encoded
from factory.services import session_archive as archive
from factory.services.session_archive_store import PART, encode
from factory.services.session_capture import Scanner, require
from factory.services.session_segments import Segments


class ArchiveSource:
    def __init__(self, owner, request, authority, location):
        self._owner, self._request = owner, request
        self._authority, self._location = authority, location
        self.returned = 0
        self.closed = False
        with owner.lock:
            subject, row, seal = self._current()
            self._pin, self._row = encode(subject), tuple(row)
            self._segments = Segments(owner.store, row, seal, self._guard, owner.top)
            try:
                self._aliases(row, seal)
                self._segments.verify()
                self.check(subject)
                owner.work["verified"] += seal.length
            except BaseException:
                self.close()
                raise

    def _guard(self):
        # Q174 adds the recovery fence. The original disposable Q103 owner has only its lock.
        if hasattr(self._owner, "guard"):
            self._owner.guard()

    def _aliases(self, row, seal):
        for kind, name, expected in (("session", row["session"], seal.session), ("stream", row["name"], seal.stream),
                                     ("scanner", row["scanner"], seal.redaction),
                                     ("normalizer", self._segments.normalizer, seal.normalizer)):
            found = self._owner.db.execute("SELECT alias FROM names WHERE subject=?", (encoded([kind, name]),)).fetchone()
            require(found and found[0] == expected, "different capture alias")

    def _current(self):
        owner = self._owner
        self._guard()
        auth = self._authority()
        s = archive._subject(auth.view, self._request, self._location)
        auth.check(s)
        current = owner.journal.read().view
        require(auth.view.events == current.events and current.repo == owner.repo
                and s == archive._subject(current, self._request, self._location), "different archive prefix")
        target = s["target"]
        require(current.status(target["cut"], "ordinary") not in ("performed", "verified"), "already delivered")
        scanner = Scanner(owner._state().policy)
        seal = owner.authorize(target["cut"], scanner)
        occurrence = {k: v for k, v in asdict(seal).items() if v is not None}
        require(encode(occurrence) == encode(s["occurrence"]) and seal.repo == s["repo"]
                and seal.decisions == scanner.policy.edition
                and (seal.length, seal.digest) == (target["length"], target["digest"]), "wrong archive occurrence")
        row = owner.db.execute("SELECT * FROM sealed WHERE cut=?", (seal.cut,)).fetchone()
        require(row and row["stream"] == seal.stream, "different capture stream")
        self._guard()
        return s, row, seal

    def check(self, subject=None):
        """Reauthorize after waits, including the origin's conditional write fence."""
        with self._owner.lock:
            require(not self.closed, "closed archive source")
            if subject is not None:
                require(encode(subject) == self._pin, "different archive request")
            current, row, seal = self._current()
            require(encode(current) == self._pin and tuple(row) == self._row, "archive authority moved")
            self._aliases(row, seal)

    def reader(self, subject):
        """Bind to the writer's actual grant before handing out a cursor."""
        self.check(subject)
        return _Cursor(self)

    def close(self):
        self.closed = True
        self._segments.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class _Cursor:
    def __init__(self, source):
        self.source = source
        self._position = 0

    def tell(self):
        require(not self.source.closed, "closed archive source")
        return self._position

    def seek(self, offset, whence=os.SEEK_SET):
        require(type(offset) is int and whence in (os.SEEK_SET, os.SEEK_CUR, os.SEEK_END), "invalid seek")
        position = (0, self.tell(), self.source._segments.length)[whence] + offset
        require(0 <= position <= self.source._segments.length, "seek outside rendered cut")
        self._position = position
        return position

    def read(self, size):
        require(type(size) is int and 0 <= size <= PART, "expected a bounded read")
        with self.source._owner.lock:
            self.source.check()
            data = self.source._segments.read(self._position, min(size, self.source._segments.length - self._position))
            self.source.check()
            self._position += len(data)
            self.source.returned += len(data)
            return data


class Writer(archive.Writer):
    """The Q101 writer with the protected source checked at each existing admission fence."""

    def __init__(self, *args):
        super().__init__(*args)
        self._source = ContextVar("archive_source", default=None)

    def _admit(self, request, *, read=False, pinned=None):
        subject = super()._admit(request, read=read, pinned=pinned)
        if source := self._source.get():
            source.check(subject)
        return subject

    def transfer(self, request, source, lease):
        if source is None:
            return super().transfer(request, None, lease)
        require(type(source) is ArchiveSource, "expected a protected archive source")
        reader = source.reader(self._admit(request))
        token = self._source.set(source)
        try:
            return super().transfer(request, reader, lease)
        finally:
            self._source.reset(token)

    def _inherited(self, parent):
        """Check each exact object version afresh. Repeated parts can share one probe per attempt."""
        seen = set()
        for pin in super()._inherited(parent):
            if pin not in seen:
                yield pin
                if len(seen) < archive.PIN_LIMIT:
                    seen.add(pin)
