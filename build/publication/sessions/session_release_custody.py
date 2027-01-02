"""Disposable private custody for the release rehearsal. No reader grants public access."""
from contextlib import contextmanager
import gzip
from io import BytesIO
import zlib

from factory.services import session_archive as archive, session_archive_store as store, session_events as cuts


def _require(ok):
    if not ok:
        raise ValueError("missing or inconsistent private custody")


def _ref(*parts):
    return store.digest(store.encode(["release-fixture/v1", *parts]))[:32]


def _check(data, digest, length):
    _require(type(data) is bytes and type(length) is int and len(data) == length and store.digest(data) == digest)


class _Whole:
    """One in-memory destination. Receipts are separate from the immutable objects they name."""

    def __init__(self, repo, location):
        self.scope = (repo, location.destination, location.environment, location.generation, location.bucket)
        self.objects = {}
        self.receipts = {}

    def keep(self, name, packed, digest, length, encoded_digest):
        _require(type(packed) is bytes and packed.startswith(b"\x1f\x8b") and store.digest(packed) == encoded_digest)
        receipt = _ref(self.scope, name, digest, length, encoded_digest, len(packed))
        self.objects.setdefault(receipt, memoryview(packed).tobytes())
        self._readback(receipt, digest, length, encoded_digest, len(packed))
        self.receipts[receipt] = (encoded_digest, len(packed))
        return receipt

    def _readback(self, receipt, digest, length, encoded_digest, size):
        packed = self.objects.get(receipt)
        _check(packed, encoded_digest, size)
        try:
            with gzip.GzipFile(fileobj=BytesIO(packed)) as source:
                data = source.read(length + 1)
        except (EOFError, OSError, OverflowError, zlib.error):
            raise ValueError("invalid private snapshot") from None
        _check(data, digest, length)
        return data

    def read(self, name, receipt, digest, length):
        proof = self.receipts.get(receipt)
        _require(proof and receipt == _ref(self.scope, name, digest, length, *proof))
        return self._readback(receipt, digest, length, *proof)


class _Custody:
    def __init__(self, repo, events, layout, origin):
        self._repo, self._events, self._location = repo, events, layout.sessions
        self._classes = {}
        self._old_closed, self._new_closed = set(), set()
        self._reader = archive.Reader(layout, origin, origin.reader, self._current)
        self._writer = archive.Writer(layout, origin, origin.reader, origin.writer, self._current)
        self._legacy = _Whole(repo, layout.originals)
        self._restricted = _Whole(repo, layout.restricted)
        self._pins = {}

    def _current(self):
        _require(self._events is not None)
        view = cuts.replay(self._repo, self._events)
        return archive.Authority(view, self._classes, self._old_closed.__contains__, self._new_closed.__contains__)

    def put(self, cut, data, *, previous=None):
        """Seed a first private archive grant only for a cut pinned by an accepted binding."""
        view = self._current().view
        sealed = view.cut(cut)
        _require(cut not in self._pins and (cut, "ordinary") not in view.permissions)
        _require(previous is None or previous == sealed.get("previous"))
        _check(data, sealed["digest"], sealed["length"])
        binding = next((view.bindings[rev] for rev in view.bindings
                        if any(p["cut"] == cut for p in view.required(rev)["pins"])), None)
        _require(binding is not None)
        where = self._location
        occurred = view.events[binding]["occurred"]
        stamp = dict(repo=self._repo, occurred=occurred, actor={"kind": "unknown"})

        def operation(kind):
            return _ref(self._repo, cut, binding, kind)

        target = dict(cut=cut, access="ordinary", purpose="archive", permission=1,
                      descriptor=operation("descriptor"), representation=operation("representation"),
                      encoding="rendered", length=len(data), digest=sealed["digest"], receiptFormat="v1",
                      destination=where.destination, environment=where.environment, storeGeneration=where.generation)
        decision, request, receipt = operation("grant"), operation("request"), operation("receipt")
        rows = [cuts.event("CutPermission", decision, **stamp, binding=binding, allow=True,
                           authority=operation("authority"), target=target),
                cuts.event("CutEffectRequested", request, **stamp, decision=decision, descriptor=target["descriptor"])]
        cuts.replay(self._repo, [*self._events, *rows])
        self._classes[target["descriptor"]] = "ordinary"
        self._events.extend(rows)
        done = self._writer.perform(request, BytesIO(data), self._writer.claim(60),
                                    attempt=operation("attempt"), receipt=receipt, occurred=occurred)
        verified = cuts.replay(self._repo, [*self._events, *done])
        _require(verified.verification(target) == receipt)
        self._events.extend(done)
        self._pins[cut] = request, receipt

    def whole(self, name, data):
        """Legacy logs and job originals have an independent whole-object receipt."""
        _require(isinstance(name, str) and name and name not in self._pins and name not in self._current().view.events)
        _require(type(data) is bytes)
        packed = gzip.compress(data, mtime=0)
        self._pins[name] = None, self._legacy.keep(name, packed, store.digest(data), len(data), store.digest(packed))

    def read(self, name, digest, length):
        """A missing segmented receipt cannot fall back to a matching legacy digest."""
        _require(name in self._pins and type(length) is int and length >= 0)
        request, receipt = self._pins[name]
        view = self._current().view
        if request is None:
            _require(name not in view.events and digest not in self._old_closed)
            return self._legacy.read(name, receipt, digest, length)
        _require(receipt in view.events and view.events[receipt]["kind"] == "CutReceipt")
        target = view.events[receipt]["data"]["target"]
        _require(target["cut"] == name and target["digest"] == digest and target["length"] == length
                 and view.verification(target) == receipt)
        out = BytesIO()
        try:
            self._reader.restore(request, out)
        except (OSError, KeyError, TypeError):
            raise ValueError("private restore failed") from None
        data = out.getvalue()
        _check(data, digest, length)
        return data

    def preserve(self, name, digest, length, encode, encoded_digest):
        """After eviction, recover the precise approved representation from authorized private bytes."""
        data = self.read(name, digest, length)
        packed = encode(data)
        _require(self.read(name, digest, length) == data)
        return self._restricted.keep(name, packed, digest, length, encoded_digest)

    def lose(self, name):
        """Remove a fixture's receipt while leaving its bytes in place."""
        _require(name in self._pins)
        request, receipt = self._pins[name]
        if request is None:
            self._legacy.receipts.pop(receipt, None)
        else:
            self._pins[name] = request, None


@contextmanager
def rehearsal(repo, events):
    """Only a fresh synthetic origin, with no endpoint or credential option."""
    _require(type(events) is list)
    cuts.replay(repo, events)
    layout = store.Layout(*(store.Location(_ref(repo, role), _ref(repo, "fixture"), 1, "fixture-" + role)
                            for role in ("sessions", "originals", "restricted", "public")))
    with store.rehearsal(layout) as origin:
        custody = _Custody(repo, events, layout, origin)
        try:
            yield custody
        finally:
            custody._events = custody._legacy = custody._restricted = None
            custody._pins.clear()
