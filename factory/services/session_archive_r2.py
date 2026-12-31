"""The private R2 store of redacted session cuts. Nothing selects it. Guide: factory/session-r2.md

It speaks R2's S3 API over a connection that the caller supplies. This module opens none and reads no credential
file and no environment. It has the methods of the rehearsal's origin (session_archive_store.py), with one difference:
R2 checks a condition only on the object it writes, so an owner holds one stream and not the whole store.
"""
from base64 import b64encode
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import hmac
import http.client
import re
from secrets import token_hex
import time
from urllib.parse import quote
from xml.etree import ElementTree

import artifacts
import transfer_budget
from factory.services import session_archive as archive
from factory.services.session_archive_store import METADATA, PART, Denied, Layout, LostReply, Retry, _Identity, digest, encode
from factory.services.session_events import Conflict, Gap


STORE = "store"             # the one object that says which store a bucket is
TAKEN = {*artifacts.BUCKETS.values(), "llm-traces"}
PATIENCE = 60               # seconds: a signed request that arrives later is refused, and the longest wait for a slot
PAGES = 1000                # of at most 1,000 names each
PAGE = 2 << 20
HOST = re.compile(r"[0-9a-f]{32}(\.(eu|fedramp))?\.r2\.cloudflarestorage\.com")
OBJECT = re.compile("(parts|cuts|receipts|current)-[0-9a-f]{64}")
VERSION = re.compile('"[!#-~]{1,128}"')


@dataclass(frozen=True)
class Key:
    """One access key, handed over by the caller. Its text shows neither half."""
    name: str = field(repr=False)
    secret: str = field(repr=False)

    def __post_init__(self):
        if not all(type(x) is str and re.fullmatch("[!-~]{16,128}", x) for x in (self.name, self.secret)):
            raise Denied("missing access key")


@dataclass(frozen=True)
class Private:
    """Everything the store needs, said explicitly. A reader's process has no writer key."""
    layout: Layout
    repo: str
    host: str = field(repr=False)
    reader: Key
    writer: Key | None = None

    def __post_init__(self):
        if type(self.layout) is not Layout or not re.fullmatch("[0-9a-f]{32}", str(self.repo)):
            raise Denied("explicit private routing required")
        if self.layout.sessions.bucket in TAKEN:
            raise Denied("sessions need a bucket of their own")
        if type(self.host) is not str or not HOST.fullmatch(self.host):
            raise Denied("not a private R2 endpoint")
        if type(self.reader) is not Key or type(self.writer) not in (Key, type(None)):
            raise Denied("missing access key")
        if self.writer and (self.writer.name == self.reader.name or self.writer.secret == self.reader.secret):
            raise Denied("reading and writing need separate keys")


class Lease:
    """One owner's hold on one stream, with the pointer as this owner left it."""

    def __init__(self, key, generation, expires, sequence, body, version, recorded):
        self.key, self.generation, self.expires = key, generation, expires
        self.sequence, self.body, self.version, self.recorded = sequence, body, version, recorded
        self.sent = None

    def moved(self, version):
        self.sequence, self.body, self.version, self.recorded = self.sequence + 1, self.sent, version, False   # None once it was tried
        self.sent = None


def _later(kind, message, after=None):
    """Something to try again. AFTER is the wait in seconds that the store asked for, if it did."""
    error = kind(message)
    error.after = after
    return error


def sign(key, method, host, path, query, headers, at, seconds, region="auto"):
    """The query string of a request that the store itself refuses SECONDS after AT (AWS Signature Version 4)."""
    stamp = datetime.fromtimestamp(at, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    scope = f"{stamp[:8]}/{region}/s3/aws4_request"
    headers = {"host": host, **headers}
    names = ";".join(sorted(headers))
    query = {**query, "X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{key.name}/{scope}", "X-Amz-Date": stamp,
             "X-Amz-Expires": str(seconds), "X-Amz-SignedHeaders": names}
    line = "&".join(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}" for k, v in sorted(query.items()))
    request = "\n".join([method, path, line, *(f"{n}:{headers[n]}" for n in sorted(headers)), "", names, "UNSIGNED-PAYLOAD"])
    secret = ("AWS4" + key.secret).encode()
    for part in (stamp[:8], region, "s3", "aws4_request"):
        secret = hmac.new(secret, part.encode(), hashlib.sha256).digest()
    text = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, digest(request.encode())])
    return line + "&X-Amz-Signature=" + hmac.new(secret, text.encode(), hashlib.sha256).hexdigest()


def _move(key, sequence):
    return "moves-" + digest(encode([key, sequence]))


class Origin:
    """The approved bucket as one repository's private sessions store."""

    def __init__(self, config, connect, *, clock=time.time):
        """CONNECT answers an unused http.client.HTTPSConnection to the configured host. There is no default."""
        if type(config) is not Private or not callable(connect):
            raise Denied("explicit private routing required")
        self.location = where = config.layout.sessions
        self.scope = where.scope(config.repo)
        self.reader = _Identity(where, "read")
        self.writer = _Identity(where, "write") if config.writer else None
        self._config, self._connect, self._clock = config, connect, clock
        self._mark = encode(dict(schema="session-store/v1", repo=config.repo, destination=where.destination, access="ordinary",
                                 environment=where.environment, generation=where.generation, bucket=where.bucket))
        self._known = self._conditional = False

    # What goes over the wire

    def _send(self, method, name="", *, query={}, headers={}, body=None, limit=0, until=None, check=lambda: None):  # noqa: B006  Only read.
        """One request within the host's transfer budget. Answers status, headers and body, or raises what may happen next."""
        write = method == "PUT"
        key = self._config.writer if write else self._config.reader
        path = "/" + self.location.bucket + ("/" + name if name else "")
        uncertain = LostReply if write else Retry
        try:
            slot = transfer_budget.budget().admit("r2:" + self.location.bucket, method if name else "LIST", write=write,
                                                  size=len(body) if write else limit, wait=PATIENCE)
        except transfer_budget.Busy:
            raise _later(Retry, "no transfer slot came free") from None
        with slot:
            slot.record["outcome"] = "not sent"
            # The wait for a slot can be long. What has to hold at the write is asked here, right before it.
            check()
            now = int(self._clock())
            end = now + PATIENCE if until is None else min(until, now + PATIENCE)
            if end <= now:
                raise Conflict("stale archive owner")
            line = sign(key, method, self._config.host, path, query, headers, now, end - now)
            connection = self._connect()
            if not isinstance(connection, http.client.HTTPSConnection) or (connection.host, connection.port) != (self._config.host, 443):
                raise Denied("not a private connection to the configured store")
            slot.record["outcome"] = "retryable"
            try:
                connection.request(method, path + "?" + line, body=body, headers=headers)
                reply = connection.getresponse()
                status, length = reply.status, reply.getheader("content-length") or ""
                bound = limit if status == 200 else 4096
                data = reply.read(bound + 1)
            except (OSError, http.client.HTTPException):
                raise _later(uncertain, "no complete reply from the private store") from None
            finally:
                connection.close()
            slot.record["outcome"] = transfer_budget.classify(status=status)
            if not write:
                slot.record["bytes"] = len(data)
        after = reply.getheader("retry-after") or ""
        after = min(int(after), 3600) if re.fullmatch("[0-9]{1,9}", after) else None
        if status == 429:
            raise _later(Retry, "private store asks to slow down", after)
        if status in (408, 409) or status >= 500 and status != 501:
            raise _later(uncertain, "private store unavailable", after)
        if status in (401, 403):
            # The store has a clock of its own. If the deadline has passed here as well, that is the reason.
            if until is not None and self._clock() >= until:
                raise Conflict("stale archive owner")
            raise Denied("private store refused the access key")
        if status == 404 and method != "HEAD" and b"<Code>NoSuchKey</Code>" not in data:
            raise Denied("private bucket is missing")
        if status not in (200, 404) and not (write and status == 412):
            raise Gap("private store does not support the request")
        if status == 200 and method != "HEAD":
            if len(data) > bound:
                raise Gap("oversized object")
            if not write and str(len(data)) != length:
                raise _later(Retry, "incomplete reply from the private store")
        return status, reply, data

    @staticmethod
    def _version(reply):
        version = reply.getheader("etag") or ""
        if not VERSION.fullmatch(version):
            raise Gap("private store names no exact version")
        return version

    def _get(self, name):
        status, reply, body = self._send("GET", name, limit=PART if name.startswith("parts-") else METADATA)
        return (body, self._version(reply)) if status == 200 else (None, None)

    def _size(self, name):
        status, reply, _ = self._send("HEAD", name)
        if status != 200:
            return None
        size = reply.getheader("content-length") or ""
        if not re.fullmatch("[0-9]{1,15}", size):
            raise Gap("private store names no size")
        return int(size)

    def _put(self, name, body, condition, **how):
        """The new version, or None if the store refused the condition. There is no write without one."""
        (kind, value), = condition.items()
        if (kind, value) != ("if-none-match", "*") and not (kind == "if-match" and VERSION.fullmatch(value or "")):
            raise Denied("unconditional write")
        check = b64encode(hashlib.md5(body, usedforsecurity=False).digest()).decode()
        status, reply, _ = self._send("PUT", name, body=body, headers={
            **condition, "content-md5": check, "content-type": "application/octet-stream"}, limit=4096, **how)
        if status == 404 and kind != "if-match":
            raise Gap("private store does not support the request")
        return self._version(reply) if status == 200 else None      # with If-Match, a missing object is a refused condition too

    # Which store, which duty

    def _duty(self, identity, role):
        if identity is None or identity is not (self.reader if role == "read" else self.writer):
            raise Denied("wrong bucket or service identity")

    def _admit(self, identity, role, key):
        """A wrong duty or name sends nothing. A bucket that isn't the approved store gets one read and nothing else."""
        self._duty(identity, role)
        if type(key) is not str or not OBJECT.fullmatch(key):
            raise Denied("unknown object class")
        if not self._known:
            mark = self._get(STORE)[0]
            if mark != self._mark:
                raise Denied("no approved session store there" if mark is None else "different session store")
            self._known = True
        return key.split("-")[0]

    def prepare(self, identity):
        """Mark an empty bucket as this store, once. This belongs to a person's private trial and to no transfer."""
        self._duty(identity, "write")
        for _ in self._names(""):
            raise Denied("the bucket already holds something")
        if self._put(STORE, self._mark, {"if-none-match": "*"}) is None or self._get(STORE)[0] != self._mark:
            raise Denied("different session store")

    def _conditions(self):
        """See both conditions refused before relying on them. A store that ignores one only gets the bytes it already has."""
        if not self._conditional:
            for condition in ({"if-none-match": "*"}, {"if-match": f'"{token_hex(16)}"'}):
                if self._put(STORE, self._mark, condition) is not None:
                    raise Gap("conditional pointer writes unavailable")
            self._conditional = True

    # The pointer of a stream and its owner

    def _pointer(self, key):
        """The stored pointer, checked against the records of its moves. This needs no memory of an earlier process.

        A record is written after its move. So the record of a later move shows that this pointer is an older one."""
        body, version = self._get(key)
        doc = None
        if body is not None:
            doc = archive._decode(body)
            if (doc.keys() != {"schema", "scope", "pointer", "sequence", "owner", "nonce", "head"} or doc["schema"] != "session-pointer/v1"
                    or (doc["scope"], doc["pointer"]) != (self.scope, key)
                    or not all(type(doc[n]) is int and doc[n] > 0 for n in ("sequence", "owner")) or type(doc["head"]) not in (dict, type(None))):
                raise Gap("invalid current pointer")
        sequence = doc["sequence"] if doc else 0
        if self._size(_move(key, sequence + 1)) is not None:
            if self._get(key) != (body, version):
                raise _later(Retry, "current pointer moved during the read")
            raise Conflict("current pointer disappeared or rolled back")
        record = self._get(_move(key, sequence))[0] if doc else body
        if record not in (None, body):
            raise Conflict("current pointer differs from the record of its move")
        return doc, body, version, record == body

    def _record(self, lease):
        """Write down the last move and read it back. After an uncertain write this looks first, before it writes again."""
        if lease.recorded:
            return
        name, lost = _move(lease.key, lease.sequence), None
        stored = self._get(name)[0] if lease.recorded is None else None
        if stored is None:
            lease.recorded = None
            try:
                self._put(name, lease.body, {"if-none-match": "*"}, until=lease.expires)
            except LostReply as error:
                lost = error
            stored = self._get(name)[0]
        if stored is None:
            raise lost or Gap("the record of a pointer move is missing")
        if stored != lease.body:
            raise Conflict("another owner recorded this move")
        lease.recorded = True

    def _settle(self, lease):
        """Read what the store has. This also finds a move whose reply was lost, and finishes its record."""
        body, version = self._get(lease.key)
        if body is not None and body == lease.sent:
            lease.moved(version)
        if (body, version) != (lease.body, lease.version):
            raise Conflict("stale archive owner")
        self._record(lease)

    def _advance(self, lease, head, check=lambda: None):
        """Replace the pointer against the version that this owner left, then record the move."""
        lease.sent = body = encode(dict(schema="session-pointer/v1", scope=self.scope, pointer=lease.key, sequence=lease.sequence + 1,
                                        owner=lease.generation, nonce=token_hex(16), head=head))
        if len(body) > METADATA:
            raise Gap("object exceeds bound")
        condition = {"if-match": lease.version} if lease.version else {"if-none-match": "*"}
        try:
            version = self._put(lease.key, body, condition, until=lease.expires, check=check)
        except LostReply:
            self._settle(lease)
            if lease.body != body:
                raise
            return
        if version is None:
            raise Conflict("stale archive owner")
        lease.moved(version)
        self._record(lease)

    # The interface that the archive's reader and writer use

    def claim(self, identity, seconds, key):
        """Take over one stream. Its pointer gets a new version here, so the store refuses what an earlier owner still sends."""
        if self._admit(identity, "write", key) != "current" or type(seconds) is not int or seconds <= 0:
            raise Denied("invalid lease")
        self._conditions()
        doc, body, version, recorded = self._pointer(key)
        owner, sequence = (doc["owner"], doc["sequence"]) if doc else (0, 0)
        lease = Lease(key, owner + 1, int(self._clock()) + seconds, sequence, body, version, recorded)
        self._record(lease)         # an earlier owner can have stopped between a move and its record
        self._advance(lease, doc["head"] if doc else None)
        return lease

    def fence(self, identity, lease):
        self._duty(identity, "write")
        if type(lease) is not Lease or self._clock() >= lease.expires:
            raise Conflict("stale archive owner")
        self._admit(identity, "write", lease.key)
        self._settle(lease)

    def get(self, identity, key):
        """The bytes and the store's own version of them. The version is no digest and proves no content."""
        if self._admit(identity, "read", key) != "current":
            return self._get(key)
        doc, _, version, recorded = self._pointer(key)
        if not recorded:
            raise _later(Retry, "the last pointer move is not recorded yet")
        return (encode(doc["head"]) if doc and doc["head"] else None), version

    def inventory(self, identity, key):
        self._admit(identity, "read", key)
        return self._size(key)

    def unchanged(self, identity, key, expected):
        """Read the inherited object again. Nothing here shows that an equal version means equal bytes."""
        self._admit(identity, "read", key)
        body = self._get(key)[0]
        if body is None or digest(body) != expected:
            raise Gap("inherited object missing or changed")

    def put(self, identity, key, body, *, expected, lease, check):
        kind = self._admit(identity, "write", key)
        if type(lease) is not Lease or self._clock() >= lease.expires:
            raise Conflict("stale archive owner")
        if len(body) > (PART if kind == "parts" else METADATA):
            raise Gap("object exceeds bound")
        if kind == "current":
            if (key, expected) != (lease.key, lease.version):
                raise Conflict("conditional pointer write lost")
            self._advance(lease, archive._decode(body), check)
        elif expected is not None:
            raise Denied("immutable object")
        elif self._put(key, body, {"if-none-match": "*"}, until=lease.expires, check=check) is None:
            raise Conflict("conditional creation lost")

    def names(self, identity, kind):
        """Every object of one class with its size. The answer counts only if it is read to its end."""
        self._admit(identity, "read", kind + "-" + "0" * 64)
        return self._names(kind + "-")

    def _names(self, prefix):
        """A missing, repeated or unreadable page leaves a gap, never a shorter list."""
        last, token = "", None
        for _ in range(PAGES):
            query = {"list-type": "2", "prefix": prefix, **({"continuation-token": token} if token else {})}
            status, _, data = self._send("GET", query=query, limit=PAGE)
            try:
                if status != 200 or b"<!" in data:
                    raise ValueError
                root = ElementTree.fromstring(data)
                space = root.tag.removesuffix("ListBucketResult")
                rows = [(item.findtext(space + "Key"), int(item.findtext(space + "Size"))) for item in root.iter(space + "Contents")]
                more = {"true": True, "false": False}[root.findtext(space + "IsTruncated")]
                token = root.findtext(space + "NextContinuationToken") if more else None
                if len(rows) != int(root.findtext(space + "KeyCount")) or more and not (token and rows):
                    raise ValueError
                for name, size in rows:
                    if name <= last or not name.startswith(prefix):
                        raise ValueError
                    last = name
            except (ElementTree.ParseError, KeyError, TypeError, ValueError):
                raise Gap("incomplete inventory") from None
            yield from rows
            if not more:
                return
        raise Gap("inventory over its bound")


def _head(s):
    """The pointer that a transfer of this subject moves (archive.Writer.transfer)."""
    return archive._key(s, "current", [s["occurrence"]["stream"], s["target"]["encoding"]])


class _Bound:
    """A request of another repository sends nothing."""

    def _admit(self, request, **how):
        s = super()._admit(request, **how)
        if s["scope"] != self._origin.scope:
            raise Denied("different repository")
        return s


class Reader(_Bound, archive.Reader):
    pass


class Writer(_Bound, archive.Writer):
    def claim(self, seconds, request):
        """Take over the stream of this request. Another stream needs a claim of its own."""
        return self._origin.claim(self._writer, seconds, _head(self._admit(request)))

    def transfer(self, request, source, lease):
        if type(lease) is not Lease or lease.key != _head(self._admit(request)):
            raise Conflict("lease is for another stream")
        return super().transfer(request, source, lease)
