"""Process-local pairing for an invented briefing. The rehearsal broker serializes every call."""
from collections import deque
from dataclasses import dataclass, field
import hashlib
import re
import secrets


MINUTE = 60_000
IDLE = 30 * MINUTE
LIFETIME = 120 * MINUTE
MAX_TIME = (1 << 53) - 1
MAX_PROOFS = 32
MAX_SESSIONS = 64


class AuthError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _origin(value):
    match = type(value) is str and re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})", value)
    if not match or int(match[1]) > 65535:
        raise AuthError("withheld")
    return value


def _digest(value):
    if type(value) is not str or not re.fullmatch("[0-9a-f]{64}", value) or value == "0" * 64:
        raise AuthError("unpaired")
    return hashlib.sha256(value.encode("ascii")).digest()


@dataclass
class _Session:
    read_only: bool
    expires: int
    idle: int
    reads: deque[int] = field(default_factory=deque)


class Gate:
    """Keep only digests of proofs and sessions. Each gate belongs to one origin."""

    def __init__(self, origin=None, *, reads_per_minute=120):
        if type(reads_per_minute) is not int or reads_per_minute < 1:
            raise ValueError("invalid read limit")
        self._origin = None if origin is None else _origin(origin)
        self._limit = reads_per_minute
        self._last = 0
        self._proofs = {}
        self._sessions = {}

    def _advance(self, now):
        if type(now) is not int or not 0 < now <= MAX_TIME or now < self._last:
            raise AuthError("withheld")
        self._last = now
        for digest, (until, _) in list(self._proofs.items()):
            if now >= until:
                del self._proofs[digest]
        for digest, session in list(self._sessions.items()):
            if now >= min(session.expires, session.idle):
                del self._sessions[digest]

    def _new(self):
        # Keep the proof live while selecting its replacement to exclude reuse.
        for _ in range(4):
            value = secrets.token_hex(32)
            if value != "0" * 64:
                digest = _digest(value)
                if digest not in self._proofs and digest not in self._sessions:
                    return value, digest
        raise AuthError("withheld")

    def issue(self, now, read_only=False):
        self._advance(now)
        if type(read_only) is not bool or now + MINUTE > MAX_TIME:
            raise AuthError("withheld")
        if len(self._proofs) >= MAX_PROOFS:
            raise AuthError("limited")
        proof, digest = self._new()
        self._proofs[digest] = (now + MINUTE, read_only)
        return proof

    def exchange(self, proof, origin, now):
        self._advance(now)
        digest = _digest(proof)
        if digest not in self._proofs:
            raise AuthError("unpaired")
        origin = _origin(origin)
        if (self._origin is not None and self._origin != origin) or now + LIFETIME > MAX_TIME:
            raise AuthError("withheld")
        if len(self._sessions) >= MAX_SESSIONS:
            raise AuthError("limited")
        token, token_digest = self._new()
        _, read_only = self._proofs.pop(digest)
        self._origin = origin
        self._sessions[token_digest] = _Session(read_only, now + LIFETIME, now + IDLE)
        capabilities = ["briefing.read"]
        if not read_only:
            capabilities.append("briefing.refresh")
        return dict(session=token, capabilities=capabilities, expiresAtMs=now + LIFETIME)

    def _session(self, token, now):
        self._advance(now)
        session = self._sessions.get(_digest(token))
        if session is None:
            raise AuthError("unpaired")
        return session

    def check(self, token, origin, now, *, read=False):
        """Only a bodyless read may omit Origin. A read never moves the idle deadline."""
        session = self._session(token, now)
        if type(read) is not bool or (origin is None and not read):
            raise AuthError("withheld")
        if origin is not None and _origin(origin) != self._origin:
            raise AuthError("withheld")
        if read:
            while session.reads and session.reads[0] <= now - MINUTE:
                session.reads.popleft()
            if len(session.reads) >= self._limit:
                raise AuthError("limited")
            session.reads.append(now)
        return session.read_only

    def current(self, token, now):
        """Recheck disclosure after reading without counting a second request."""
        return self._session(token, now).read_only

    def accepted(self, token, now):
        """Called only for a newly admitted review. Never roll the absolute deadline."""
        session = self._session(token, now)
        if session.read_only:
            raise AuthError("withheld")
        session.idle = min(session.expires, now + IDLE)

    def end(self, token):
        self._sessions.pop(_digest(token), None)

    def reset(self):
        self._sessions.clear()
        self._proofs.clear()
