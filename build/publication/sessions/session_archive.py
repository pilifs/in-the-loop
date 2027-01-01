"""Private rendered cuts. No default service, destination, credentials or production caller."""
from dataclasses import dataclass
import gzip
from hashlib import sha256
import json
import re
from secrets import token_hex
from typing import Callable
import zlib

from factory.services import session_events as cuts
from factory.services.session_archive_store import (
    PART, METADATA, Denied, Layout, LostReply, digest, encode,
)


CACHE = 2 << 20                   # Encoded inventories retained only during one restore.
PIN_LIMIT = 8192
MAX_PARTS = 1024                    # Per delta, never per stream.
CONTINUITY = ("session", "stream", "generation", "normalizer", "redaction", "decisions")


def _require(ok, message="invalid archive evidence"):
    if not ok:
        raise cuts.Gap(message)


def _decode(body):
    try:
        value = json.loads(body)
        _require(type(value) is dict and encode(value) == body)
        return value
    except (TypeError, ValueError, RecursionError):
        raise cuts.Gap("missing or invalid metadata") from None


@dataclass(frozen=True)
class Authority:
    """A fresh trusted service snapshot. Missing classification or either closure check denies access."""
    view: cuts.View
    classes: dict                 # descriptor -> approved input class
    legacy_closed: Callable[[str], bool]         # digest -> bool (including permanent withdrawals)
    sessions_closed: Callable[[str], bool]       # digest -> bool

    def check(self, subject, *, read=False):
        target = subject["target"]
        key = target["cut"], target["access"]
        if (self.view.repo != subject["repo"] or self.view.permissions.get(key) != subject["decision"]
                or self.view.status(*key) in ("held", "unauthorized", "withdrawn")
                or self.classes.get(target["descriptor"]) != "ordinary"
                or self.legacy_closed(target["digest"]) is not False
                or self.sessions_closed(target["digest"]) is not False
                or (read and not self.view.verification(target))):
            raise Denied("cut is not available")


def _subject(view, request, location, *, legacy=False):
    """Resolve via the immutable permission, never via a digest or today's stream tip."""
    operation = view.events.get(request)
    if not operation or operation["kind"] != "CutEffectRequested":
        raise Denied("unknown archive request")
    decision = operation["data"]["decision"]
    grant = view.events[decision]["data"]
    t = grant["target"]
    if (not grant["allow"] or not location.matches(t) or t["access"] != "ordinary"
            or t["purpose"] != "archive" or t["encoding"] != "rendered"
            or t["receiptFormat"] != ("legacy-v1" if legacy else "v1")):
        raise Denied("wrong representation or store")
    return dict(repo=view.repo, scope=location.scope(view.repo), request=request, decision=decision,
                binding=grant["binding"], target=dict(t), occurrence=view.cut(t["cut"]))


def _key(s, kind, name):
    return kind + "-" + digest(encode([s["scope"], name]))


def _receipt(s, inventory):
    return dict(schema="session-archive-receipt/v1", **s, inventory=digest(inventory), bytes=len(inventory))


def _compatible(old, new):
    return (old["cut"] == new.get("previous") and old["length"] <= new["length"]
            and all(old[f] == new[f] for f in CONTINUITY))


def _block(source, size):
    data = source.read(size)
    _require(type(data) is bytes and len(data) == size, "incomplete source")
    return data


def _plan(subject, source, prior):
    """Compare actual bytes, including a partial final block. No unverified input leaves the writer."""
    cut = subject["occurrence"]
    running = sha256()
    start = 0
    parent = None
    if prior and _compatible(prior["occurrence"], cut):
        old = prior["occurrence"]
        source.seek(0)
        while start < old["length"]:
            data = _block(source, min(PART, old["length"] - start))
            running.update(data)
            start += len(data)
        if running.hexdigest() == old["digest"]:
            parent = dict(request=prior["request"], inventory=prior["inventory"])
        else:
            start, running = 0, sha256()
    _require(cut["length"] - start <= MAX_PARTS * PART, "delta too large")
    source.seek(start)
    parts = []
    offset = start
    while offset < cut["length"]:
        data = _block(source, min(PART, cut["length"] - offset))
        parts.append(dict(offset=offset, bytes=len(data), sha256=digest(data)))
        running.update(data)
        offset += len(data)
    _require(source.read(1) == b"" and running.hexdigest() == cut["digest"], "wrong rendered source")
    return dict(schema="session-archive-cut/v1", **subject, start=start, parent=parent, parts=parts)


class _GzipDestination:
    """GzipFile counts input bytes. Check the actual writes, including its header and trailer."""

    def __init__(self, out):
        self.out = out
        self.aborted = False

    def write(self, data):
        size = len(data)
        if not size or self.aborted:
            return size
        try:
            count = self.out.write(data)
        except OSError as error:
            error.add_note("Discard the partial compressed restore.")
            raise
        _require(type(count) is int and count == size, "short restore write or invalid byte count. Please discard partial gzip output.")
        return count

    def flush(self):
        """GzipFile flushes its file object too. Only the caller flushes the underlying destination."""


class Reader:
    """Service reader. A complete readback is separate from the ITL decision to release a cut."""

    def __init__(self, layout, origin, reader, authority):
        if (type(layout) is not Layout or origin.location != layout.sessions or reader is not origin.reader):
            raise Denied("reader is not scoped to the approved sessions store")
        self._origin, self._reader = origin, reader
        self._authority = authority
        self._where = layout.sessions
        self._old = layout.originals

    def _admit(self, request, *, read=False, pinned=None):
        authority = self._authority()
        s = _subject(authority.view, request, self._where)
        authority.check(s, read=read)
        if pinned is not None and encode(s) != encode(pinned):
            raise Denied("archive request changed")
        return s

    def _get(self, key):
        body, _ = self._origin.get(self._reader, key)
        _require(body is not None, "archive object unavailable")
        return body

    def _record(self, s, *, proof=True):
        key = _key(s, "cuts", s["target"]["descriptor"])
        size = self._origin.inventory(self._reader, key)
        _require(size is not None, "cut inventory missing")
        raw = self._get(key)
        _require(len(raw) == size)
        receipt = _receipt(s, raw)
        if proof:
            _require(self._get(_key(s, "receipts", s["request"])) == encode(receipt), "receipt mismatch")
        doc = _decode(raw)
        parts, start, parent = doc.get("parts"), doc.get("start"), doc.get("parent")
        _require(encode(dict(schema="session-archive-cut/v1", **s, parts=parts, start=start, parent=parent)) == raw)
        _require(type(parts) is list and len(parts) <= MAX_PARTS and type(start) is int and start >= 0)
        if parent is None:
            _require(start == 0)
        else:
            _require(type(parent) is dict and parent.keys() == {"request", "inventory"}
                     and type(parent["request"]) is str and type(parent["inventory"]) is str)
        pos = start
        for part in parts:
            _require(type(part) is dict and part.keys() == {"offset", "bytes", "sha256"}
                     and type(part["offset"]) is int and part["offset"] == pos
                     and type(part["bytes"]) is int and 0 < part["bytes"] <= PART
                     and type(part["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", part["sha256"]))
            pos += part["bytes"]
        _require(pos == s["target"]["length"])
        return doc, receipt

    def _chain(self, subject, *, proof):
        """Walk back once. Keep bounded metadata per call, never payload or a cross-request cache."""
        chain = []
        s, pin, budget = subject, None, CACHE
        while True:
            _require(len(chain) < cuts.LIMIT, "too many ancestors")
            doc, receipt = self._record(s, proof=proof or bool(chain))
            if pin is not None:
                _require(receipt["inventory"] == pin)
            budget -= receipt["bytes"]
            chain.append((s, receipt, doc["parts"] if budget >= 0 else None))
            if doc["parent"] is None:
                return chain
            pin = doc["parent"]["inventory"]
            old = _subject(self._authority().view, doc["parent"]["request"], self._where)
            _require(_compatible(old["occurrence"], s["occurrence"])
                     and old["target"]["length"] == doc["start"])
            s = old

    def _blocks(self, chain):
        running = sha256()
        for s, receipt, parts in reversed(chain):
            if parts is None:
                doc, fetched = self._record(s)
                _require(fetched == receipt)
                parts = doc["parts"]
            for part in parts:
                data = self._get(_key(s, "parts", part["sha256"]))
                _require(len(data) == part["bytes"] and digest(data) == part["sha256"], "part mismatch")
                running.update(data)
                yield data
            _require(running.hexdigest() == s["target"]["digest"], "prefix mismatch")

    def _verify(self, s, *, proof=True):
        chain = self._chain(s, proof=proof)
        for _ in self._blocks(chain):
            pass
        return chain

    def readback(self, request, receipt_id, occurred):
        """Recover a performed attempt independently, without a producer, cache or write identity."""
        s = self._admit(request)
        view = self._authority().view
        attempt = view.attempts.get(request)
        if view.status(s["target"]["cut"], "ordinary") != "performed" or not attempt:
            raise cuts.Conflict("no performed attempt awaiting verification")
        self._verify(s)
        self._admit(request, pinned=s)
        if self._authority().view.attempts.get(request) != attempt:
            raise cuts.Conflict("a later attempt superseded this readback")
        return _verified_event(s, attempt, receipt_id, occurred)

    def verified(self, request):
        """The observer requires both the current ITL receipt and the remote inventory and bytes."""
        s = self._admit(request, read=True)
        receipt = self._verify(s)[0][1]
        self._admit(request, read=True, pinned=s)
        return receipt

    def restore(self, request, out, *, compressed=False):
        """Preflight before exposing bytes. A caller discards an interrupted output."""
        s = self._admit(request, read=True)
        chain = self._verify(s)
        self._admit(request, read=True, pinned=s)
        if compressed:
            destination = _GzipDestination(out)
            with gzip.GzipFile(fileobj=destination, filename="", mode="wb", mtime=0) as packed:
                try:
                    self._copy(s, chain, packed)
                    # Drain buffered input while a failed write can still abort the copy. Z_NO_FLUSH
                    # preserves the compressed stream and leaves the final deflate block to close().
                    packed.flush(zlib.Z_NO_FLUSH)
                except BaseException:
                    # Close drains gzip's buffers even on failure. Discard those bytes while the original error propagates.
                    destination.aborted = True
                    raise
        else:
            self._copy(s, chain, out)
        self._admit(request, read=True, pinned=s)

    def restore_legacy(self, request, out, resolve):
        """Use only the protected legacy resolver for this exact grant. Never fall back on a failed v1 read.

        The old custodian checks the pinned occurrence, complete receipt, inventory and withdrawals
        under its existing rules. It supplies a verified whole-log gzip in a seekable context.
        """
        auth = self._authority()
        s = _subject(auth.view, request, self._old, legacy=True)
        auth.check(s, read=True)
        target = s["target"]
        with resolve(self._old, request, dict(target)) as source:
            running, length = sha256(), 0
            with gzip.GzipFile(fileobj=source, mode="rb") as decoded:
                while data := decoded.read(PART):
                    length += len(data)
                    _require(length <= target["length"])
                    running.update(data)
            _require((length, running.hexdigest()) == (target["length"], target["digest"]))
            source.seek(0)
            while data := source.read(PART):
                self._authority().check(s, read=True)
                _require(out.write(data) == len(data), "short restore write")
        self._authority().check(s, read=True)

    def _copy(self, s, chain, out):
        for block in self._blocks(chain):
            self._admit(s["request"], read=True, pinned=s)
            _require(out.write(block) == len(block), "short restore write")


def _verified_event(s, attempt, receipt_id, occurred):
    return cuts.event("CutReceipt", receipt_id, repo=s["repo"], occurred=occurred, actor={"kind": "unknown"},
                      request=s["request"], attempt=attempt, target=s["target"], observed="verified")


class Writer(Reader):
    def __init__(self, layout, origin, reader, writer, authority):
        super().__init__(layout, origin, reader, authority)
        if writer is not origin.writer or writer is reader:
            raise Denied("separate scoped writer required")
        self._writer = writer
        self._prefix = (None, ())

    @staticmethod
    def _versions(s, receipt, parts):
        yield _key(s, "cuts", s["target"]["descriptor"]), receipt["inventory"]
        yield _key(s, "receipts", s["request"]), digest(encode(receipt))
        for part in parts:
            yield _key(s, "parts", part["sha256"]), part["sha256"]

    def _inherited(self, parent):
        """One bounded, location-specific version list. Never trust the list for object presence."""
        if parent is None:
            return
        inventory, pins = self._prefix
        if parent["inventory"] == inventory:
            yield from pins
            return
        prior = _subject(self._authority().view, parent["request"], self._where)
        chain = self._chain(prior, proof=True)
        _require(chain[0][1]["inventory"] == parent["inventory"])
        for s, receipt, parts in chain:
            if parts is None:
                doc, fetched = self._record(s)
                _require(fetched == receipt)
                parts = doc["parts"]
            yield from self._versions(s, receipt, parts)

    def _check_prefix(self, parent):
        pins = []
        for key, version in self._inherited(parent):
            self._origin.unchanged(self._reader, key, version)
            if len(pins) <= PIN_LIMIT:
                pins.append((key, version))
        return pins

    def claim(self, seconds):
        return self._origin.claim(self._writer, seconds)

    def _put(self, s, lease, key, data, *, pointer=False, expected=None):
        """Inspect ambiguous outcomes. Never turn a failed condition into an unconditional write."""
        if not pointer and self._origin.inventory(self._reader, key) is not None:
            if self._get(key) != data:
                raise cuts.Conflict("immutable object differs")
            return
        try:
            self._origin.put(self._writer, key, data, expected=expected, lease=lease,
                             check=lambda: self._admit(s["request"], pinned=s))
        except (LostReply, cuts.Conflict):
            self._origin.fence(self._writer, lease)
            if self._origin.get(self._reader, key)[0] != data:
                raise
        _require(self._get(key) == data, "readback mismatch")

    def _local(self, view, cut):
        decision = view.permissions.get((cut, "ordinary"))
        if not decision:
            raise cuts.Gap("missing predecessor disposition")
        if view.status(cut, "ordinary") in ("held", "withdrawn"):
            return None
        target = view.events[decision]["data"]["target"]
        if not self._where.matches(target) or target["receiptFormat"] != "v1":
            return None
        _require(decision in view.requests, "predecessor has no request")
        return _subject(view, view.requests[decision], self._where)

    def _predecessor(self, s, key):
        """Pin the actual pointer and reconcile required cuts in journal order, including skipped locations."""
        cut = s["occurrence"]
        if "revises" in cut:
            return None, False, None, 0, None
        view = self._authority().view
        raw, version = self._origin.get(self._reader, key)
        current, generation = None, 0
        if raw is not None:
            head = _decode(raw)
            prior = _subject(view, head["request"], self._where)
            current, generation = prior["target"]["cut"], head["generation"]
            if prior["occurrence"]["stream"] != cut["stream"]:
                raise cuts.Conflict("wrong stream")
            if prior["request"] == s["request"]:
                return None, True, version, generation, head["inventory"]
            if current == cut["cut"]:
                _require(prior["target"]["permission"] < s["target"]["permission"])
                return None, True, version, generation, None
            # Backfill or renew an older occurrence without displacing its successor.
            ancestor = None if current == cut.get("previous") else view.cut(current).get("previous")
            while ancestor:
                if ancestor == cut["cut"]:
                    return None, False, None, 0, None
                ancestor = view.cut(ancestor).get("previous")

        # When several cuts are already requested, store every inventory and proof,
        # then update the pointer once. A retry must still find the earlier receipts.
        newest = view.heads[cut["stream"]]
        decision = view.permissions.get((newest, "ordinary"))
        move = (newest == cut["cut"] or decision not in view.requests
                or self._local(view, newest) is None)
        parent = None
        previous = cut.get("previous")
        while previous:
            local = self._local(view, previous)
            if local is not None:
                _require(view.verification(local["target"]), "earlier local cut not yet verified")
                _, pinned = self._record(local)
                if previous == current and local["request"] == head["request"]:
                    _require(pinned["inventory"] == head["inventory"])
                if previous == cut.get("previous"):
                    parent = pinned
            if previous == current:
                break
            previous = view.cut(previous).get("previous")
        _require(previous == current, "unexpected current predecessor")
        return parent, move, version, generation, None

    def perform(self, request, source, lease, *, attempt, receipt, occurred):
        """Return Q100 facts to append against the caller's pinned prefix. No journal writes here."""
        s = self._admit(request)
        view = self._authority().view
        t = s["target"]
        state = view.status(t["cut"], "ordinary")
        if state == "verified":
            self.verified(request)
            return ()
        if state == "performed":
            return (self.readback(request, receipt, occurred),)
        previous = view.attempts.get(request)
        prior = dict(previous=previous) if previous else {}
        tried = cuts.event("CutEffectAttempted", attempt, repo=s["repo"], occurred=occurred, actor={"kind": "unknown"},
                           request=request, descriptor=t["descriptor"], result="performed", **prior)
        readback = _verified_event(s, attempt, receipt, occurred)
        if attempt == receipt or attempt in view.events or receipt in view.events:
            raise cuts.Conflict("event identifier already allocated")
        proof = self.transfer(request, source, lease)
        if encode(proof["target"]) != encode(t) or self._authority().view.attempts.get(request) != previous:
            raise cuts.Conflict("request moved during transfer")
        return tried, readback

    def transfer(self, request, source, lease):
        """One attempt, outside the commit path. A durable inventory permits a source-free retry."""
        s = self._admit(request)
        self._origin.fence(self._writer, lease)
        cut = s["occurrence"]
        receipt_key = _key(s, "receipts", request)
        if self._origin.inventory(self._reader, receipt_key) is not None:
            result = self._verify(s)[0][1]
            self._admit(request, pinned=s)
            return result

        # A correction is historical. It cannot displace the current stream head.
        head_key = _key(s, "current", [cut["stream"], s["target"]["encoding"]])
        prior, move, version, generation, resumed = self._predecessor(s, head_key)
        key = _key(s, "cuts", s["target"]["descriptor"])
        if self._origin.inventory(self._reader, key) is not None:
            receipt = self._verify(s, proof=False)[0][1]
            pins = None
        else:
            _require(source is not None, "no rendered source or inventory")
            doc = _plan(s, source, prior)
            raw = encode(doc)
            _require(len(raw) <= METADATA)
            source.seek(doc["start"])
            for part in doc["parts"]:
                body = _block(source, part["bytes"])
                _require(digest(body) == part["sha256"], "source changed")
                self._put(s, lease, _key(s, "parts", part["sha256"]), body)
            pins = self._check_prefix(doc["parent"])
            self._put(s, lease, key, raw)
            receipt = _receipt(s, raw)

        if move:
            if resumed is not None:
                # Crash after moving, before the immutable receipt.
                raw, now = self._origin.get(self._reader, head_key)
                _require(now == version and resumed == receipt["inventory"])
            else:
                head = dict(schema="session-current/v1", generation=generation + 1, nonce=token_hex(16),
                            owner=lease.generation, request=request, inventory=receipt["inventory"])
                self._put(s, lease, head_key, encode(head), pointer=True, expected=version)
        self._put(s, lease, receipt_key, encode(receipt))
        self._origin.fence(self._writer, lease)
        self._admit(request, pinned=s)
        if pins is not None:
            pins.extend(self._versions(s, receipt, doc["parts"]))
            if len(pins) <= PIN_LIMIT:
                self._prefix = (receipt["inventory"], tuple(pins))
        return receipt
