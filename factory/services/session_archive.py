"""Private rendered cuts. No default service, destination, credentials or production caller."""
from dataclasses import dataclass
import gzip
from hashlib import sha256
import json
import re
from secrets import token_hex

from factory.services import session_events as cuts
from factory.services.session_archive_store import (
    PART, METADATA, Denied, Layout, LostReply, digest, encode,
)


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
    legacy_closed: object         # digest -> bool (including permanent withdrawals)
    sessions_closed: object       # digest -> bool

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


class Reader:
    """Service reader. A complete readback is separate from the ITL decision to release a cut."""

    def __init__(self, layout, origin, reader, authority):
        if (type(layout) is not Layout or origin.location != layout.sessions or reader is not origin.reader):
            raise Denied("reader is not scoped to the approved sessions store")
        self._origin, self._reader = origin, reader
        self._authority = authority
        self._where = layout.sessions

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
        """Backwards metadata pass keeps only references. Read parts forwards, one at a time."""
        chain = []
        s = subject
        while True:
            _require(len(chain) < cuts.LIMIT, "too many ancestors")
            doc, receipt = self._record(s, proof=proof or bool(chain))
            if chain:
                _require(receipt["inventory"] == chain[-1][1]["inventory"])
            chain.append((s, doc["parent"], receipt["inventory"]))
            if doc["parent"] is None:
                return reversed(chain)
            old = _subject(self._authority().view, doc["parent"]["request"], self._where)
            _require(_compatible(old["occurrence"], s["occurrence"])
                     and old["target"]["length"] == doc["start"])
            s = old

    def _blocks(self, subject, *, proof=True):
        running = sha256()
        for s, _, pin in self._chain(subject, proof=proof):
            doc, receipt = self._record(s, proof=proof or s != subject)
            _require(receipt["inventory"] == pin)
            for part in doc["parts"]:
                data = self._get(_key(s, "parts", part["sha256"]))
                _require(len(data) == part["bytes"] and digest(data) == part["sha256"], "part mismatch")
                running.update(data)
                yield data
            _require(running.hexdigest() == s["target"]["digest"], "prefix mismatch")

    def _verify(self, s, *, proof=True):
        for _ in self._blocks(s, proof=proof):
            pass
        return self._record(s, proof=proof)[1]

    def verified(self, request):
        """The observer requires both the current ITL receipt and the remote inventory and bytes."""
        s = self._admit(request, read=True)
        receipt = self._verify(s)
        self._admit(request, read=True, pinned=s)
        return receipt

    def restore(self, request, out, *, compressed=False):
        """Preflight before exposing bytes. A caller discards an interrupted output."""
        s = self._admit(request, read=True)
        self._verify(s)
        self._admit(request, read=True, pinned=s)
        if compressed:
            with gzip.GzipFile(fileobj=out, filename="", mode="wb", mtime=0) as packed:
                self._copy(s, packed)
        else:
            self._copy(s, out)
        self._admit(request, read=True, pinned=s)

    def _copy(self, s, out):
        for block in self._blocks(s):
            self._admit(s["request"], read=True, pinned=s)
            _require(out.write(block) == len(block), "short restore write")


class Writer(Reader):
    def __init__(self, layout, origin, reader, writer, authority):
        super().__init__(layout, origin, reader, authority)
        if writer is not origin.writer or writer is reader:
            raise Denied("separate scoped writer required")
        self._writer = writer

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
            if self._origin.get(self._reader, key)[0] != data:
                raise
        _require(self._get(key) == data, "readback mismatch")

    def _predecessor(self, s, key):
        raw, version = self._origin.get(self._reader, key)
        cut = s["occurrence"]
        if raw is None:
            _require("previous" not in cut, "missing predecessor")
            return None, None, 0
        head = _decode(raw)
        prior = _subject(self._authority().view, head["request"], self._where)
        if prior["occurrence"]["stream"] != cut["stream"]:
            raise cuts.Conflict("wrong stream")
        if prior["request"] == s["request"]:
            return None, version, head["generation"]
        old = prior["occurrence"]["cut"]
        renewed = old == cut["cut"] and prior["target"]["permission"] < s["target"]["permission"]
        if old != cut.get("previous") and not renewed:
            raise cuts.Conflict("head has advanced")
        _, receipt = self._record(prior)
        _require(head["inventory"] == receipt["inventory"])
        return receipt, version, head["generation"]

    def transfer(self, request, source, lease):
        """One attempt, outside the commit path. A durable inventory permits a source-free retry."""
        s = self._admit(request)
        self._origin.fence(self._writer, lease)
        cut = s["occurrence"]
        receipt_key = _key(s, "receipts", request)
        if self._origin.inventory(self._reader, receipt_key) is not None:
            result = self._verify(s)
            self._admit(request, pinned=s)
            return result

        # A correction is historical. It cannot displace the current stream head.
        move = "revises" not in cut
        head_key = _key(s, "current", [cut["stream"], s["target"]["encoding"]])
        prior, version, generation = self._predecessor(s, head_key) if move else (None, None, 0)
        key = _key(s, "cuts", s["target"]["descriptor"])
        if self._origin.inventory(self._reader, key) is not None:
            receipt = self._verify(s, proof=False)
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
            self._put(s, lease, key, raw)
            receipt = _receipt(s, raw)

        if move:
            if prior is None and version is not None:
                # Crash after moving, before the immutable receipt.
                raw, now = self._origin.get(self._reader, head_key)
                _require(now == version and _decode(raw)["inventory"] == receipt["inventory"])
            else:
                head = dict(schema="session-current/v1", generation=generation + 1, nonce=token_hex(16),
                            owner=lease.generation, request=request, inventory=receipt["inventory"])
                self._put(s, lease, head_key, encode(head), pointer=True, expected=version)
        self._put(s, lease, receipt_key, encode(receipt))
        self._origin.fence(self._writer, lease)
        self._admit(request, pinned=s)
        return receipt
