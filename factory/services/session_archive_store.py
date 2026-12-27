"""Private, disposable object transport. No network, credentials or production store factory."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import RLock
import time

from factory.base.places import scratch
from factory.services.session_events import Conflict, Gap, Invalid
import artifacts


PART = 1 << 20
METADATA = 256 << 10


def digest(data):
    return sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("ascii")


class Denied(Invalid):
    """Neither a digest nor a caller-supplied bucket grants access."""


class Retry(Gap):
    """Yield to the caller. There is no sleep or synchronous retry loop."""


class LostReply(Retry):
    """A conditional PUT may have succeeded. Inspect it before doing anything else."""


@dataclass(frozen=True)
class Location:
    destination: str
    environment: str
    generation: int
    bucket: str

    def __post_init__(self):
        if (not all(isinstance(x, str) and re.fullmatch("[0-9a-f]{32}", x)
                    for x in (self.destination, self.environment))
                or type(self.generation) is not int or self.generation <= 0
                or not isinstance(self.bucket, str) or not re.fullmatch("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", self.bucket)):
            raise Denied("invalid private location")

    def matches(self, target):
        return (target["destination"], target["environment"], target["storeGeneration"]) == (
            self.destination, self.environment, self.generation)

    def scope(self, repo):
        return digest(encode([repo, self.destination, self.environment, self.generation, self.bucket, "ordinary"]))


@dataclass(frozen=True)
class Layout:
    """The trusted routing declaration, independent of the requested destination."""
    sessions: Location
    originals: Location
    restricted: Location
    public: Location

    def __post_init__(self):
        routes = (self.sessions, self.originals, self.restricted, self.public)
        if (not all(type(r) is Location for r in routes) or len({r.bucket for r in routes}) != 4
                or len({r.destination for r in routes}) != 4):
            raise Denied("missing or aliased destination")


@dataclass(frozen=True, eq=False)
class _Identity:
    location: Location
    role: str


@dataclass(frozen=True, eq=False)
class Lease:
    generation: int
    expires: float


class _Bucket(artifacts.DirStore):
    """DirStore reads with owner-only, synced fixture writes. Never modify the originals adapter."""

    def install(self, key, data, replace):
        with NamedTemporaryFile(dir=self.root, delete=False) as temp:
            temp.write(data)
            temp.flush()
            os.fsync(temp.fileno())
        path = Path(temp.name)
        if replace:
            os.replace(path, self.root / key)
            artifacts.fsync_dir(self.root)
        elif not artifacts.install(path, self.root / key):
            raise Conflict("conditional creation lost")


class _Origin:
    """One simulated service. All clients of this bucket share its conditional-write lock and fence."""

    def __init__(self, root, location, clock, conditional):
        self.location = location
        self._bucket = _Bucket(root, location.bucket)
        self._bucket.root.mkdir(mode=0o700)
        self.reader, self.writer = (_Identity(location, role) for role in ("read", "write"))
        self._clock, self._lock = clock, RLock()
        self._owner = None
        self._versions = {}
        self.conditional = conditional
        self.available = self.listed = True
        self.counts = Counter()
        self.octets = Counter()
        self.hook = lambda phase, verb, kind: None

    def _check(self, identity, role):
        if identity is not (self.reader if role == "read" else self.writer):
            raise Denied("wrong bucket or service identity")
        if not self.available:
            raise Gap("private origin unavailable")

    def claim(self, identity, seconds):
        with self._lock:
            self._check(identity, "write")
            if type(seconds) is not int or seconds <= 0:
                raise Denied("invalid lease")
            # Explicit handover fences unfinished writes from the preceding owner.
            self._owner = Lease(1 if self._owner is None else self._owner.generation + 1, self._clock() + seconds)
            return self._owner

    def fence(self, identity, lease):
        self._check(identity, "write")
        if not self.conditional:
            raise Gap("conditional pointer writes unavailable")
        if lease is None or self._owner is not lease or self._clock() >= lease.expires:
            raise Conflict("stale archive owner")

    def _request(self, identity, verb, key, size=0):
        self._check(identity, "write" if verb == "PUT" else "read")
        if not re.fullmatch("(parts|cuts|receipts|current)-[a-f0-9]{64}", key):
            raise Denied("unknown object class")
        kind = key.split("-")[0]
        operation = verb + " " + kind
        self.counts[operation] += 1
        self.octets[operation] += size
        self.hook("before", verb, kind)
        return kind

    def _read(self, key, kind):
        limit = PART if kind == "parts" else METADATA
        stream = self._bucket.open(key)
        body = None
        if stream:
            with stream:
                body = stream.read(limit + 1)
            if len(body) > limit:
                raise Gap("oversized object")
        version = None if body is None else digest(body)
        if kind == "current" and self._versions.get(key) != version:
            raise Conflict("current pointer disappeared or rolled back")
        return body, version

    def get(self, identity, key):
        with self._lock:
            kind = self._request(identity, "GET", key)
            body, version = self._read(key, kind)
            self.octets["GET " + kind] += len(body or b"")
            return body, version

    def inventory(self, identity, key):
        """Exact inventory lookup, never a cached answer from another bucket."""
        with self._lock:
            self._request(identity, "HEAD", key)
            if not self.listed:
                raise Gap("inventory unavailable")
            return self._bucket.size(key)

    def unchanged(self, identity, key, expected):
        """Model a conditional HEAD against the immutable version proven by readback.

        Compute the simulated version at the origin. No object body crosses the boundary.
        A real adapter must prove equivalent version semantics or re-read the object.
        """
        with self._lock:
            kind = self._request(identity, "HEAD", key)
            if not self.listed or self._read(key, kind)[1] != expected:
                raise Gap("inherited object missing or changed")

    def put(self, identity, key, body, *, expected, lease, check):
        # If-None-Match: * for every create. If-Match: observed version only on the pointer.
        with self._lock:
            kind = self._request(identity, "PUT", key, len(body))
            self.fence(identity, lease)
            if expected is not None and kind != "current":
                raise Denied("immutable object")
            if len(body) > (PART if kind == "parts" else METADATA):
                raise Gap("object exceeds bound")
            check()
            self.fence(identity, lease)
            if kind == "current":
                _, actual = self._read(key, kind)
                if actual != expected:
                    raise Conflict("conditional pointer write lost")
            self._bucket.install(key, body, expected is not None)
            if kind == "current":
                self._versions[key] = digest(body)
            self.hook("after", "PUT", kind)


@contextmanager
def rehearsal(layout, *, clock=time.monotonic, conditional=True):
    """Only new disposable buckets. No endpoint, binding, domain, existing folder or default identity."""
    if type(layout) is not Layout:
        raise Denied("explicit private routing required")
    with scratch("session-archive-") as name:
        yield _Origin(Path(name), layout.sessions, clock, conditional)
