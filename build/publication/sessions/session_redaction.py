"""Off by default. One protected in-memory stream, no writer, archive or publication path."""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
import re
import secrets
from threading import Lock

from factory.services import session_events as events
from factory.services.session_records import Policy, Records, Refused, Work, normalize


def _name():
    return secrets.token_hex(16)


@dataclass(frozen=True)
class State:
    """Fresh protected authority snapshot for this stream. Sets contain cut IDs or rendered digests."""
    policy: Policy
    withdrawn: frozenset
    published: frozenset

    def __post_init__(self):
        if not all(type(group) is frozenset and all(re.fullmatch(r"[0-9a-f]{32}(?:[0-9a-f]{32})?", key)
                                                     for key in group)
                   for group in (self.withdrawn, self.published)):
            raise Refused("missing disposition history")


@dataclass(frozen=True)
class Seal:
    """The shareable facts. An occurrence, even when its bytes match another, needs its own permission."""
    repo: str
    session: str
    stream: str
    generation: int
    source: str
    boundary: int
    previous: str | None
    observation: str
    cut: str
    normalizer: str
    redaction: str
    decisions: str
    length: int
    digest: str
    revises: str | None = None

    def events(self, *, occurred, actor):
        stamp = dict(repo=self.repo, occurred=occurred, actor=actor)
        version = dict(normalizer=self.normalizer, redaction=self.redaction, decisions=self.decisions,
                       length=self.length, digest=self.digest)
        if self.revises:
            return (events.event("CutRevised", self.cut, revises=self.revises, **stamp, **version),)
        prior = dict(previous=self.previous) if self.previous else {}
        return (events.event("CutObserved", self.observation, session=self.session, stream=self.stream,
                             generation=self.generation, source=self.source, boundary=self.boundary, **stamp, **prior),
                events.event("CutSealed", self.cut, observation=self.observation, **stamp, **version))


@dataclass(frozen=True)
class Withheld:
    revises: str
    reason: str


class _Held(Refused):
    """A disposition of one cut. Damage or a moving authority instead stops the whole batch."""


@dataclass(frozen=True, eq=False, repr=False)
class _Part:
    previous: _Part | None
    text: str
    data: bytes
    size: int
    running: object  # private SHA-256 state, only ever extend copies


@dataclass(frozen=True, repr=False)
class _Entry:
    seal: Seal
    policy: Policy
    raw: bytearray  # append-only, bounded by seal.boundary
    tip: _Part | None


def _identity(tip):
    return (tip.size, tip.running.hexdigest()) if tip else (0, sha256().hexdigest())


def _extend(tip, text, data):
    running = tip.running.copy() if tip else sha256()
    running.update(data)
    return _Part(tip, text, data, (tip.size if tip else 0) + len(data), running)


def _append(tip, text, records, prior=None):
    data = records.render(text)
    if prior and tip is prior.previous and data == prior.data:
        return prior
    records.work.hashed += len(data)
    return _extend(tip, text, data)


def _revise(tip, records, memo, *, public=False):
    """Walk each distinct prefix once, even across forks caused by provider lookahead."""
    path = []
    while tip not in memo:
        path.append(tip)
        tip = tip.previous
    result = memo[tip]
    for part in reversed(path):
        records.work.verified += len(part.data)
        if _identity(_extend(part.previous, part.text, part.data)) != _identity(part):
            raise Refused("damaged earlier record")
        # A published occurrence may gain a mask only if the independent pass over
        # the already public text produces the very same candidate without restoring anything.
        text = part.data.decode() if public else part.text
        result = _append(result, text, records, part)
        memo[part] = result
    return result


def _audit(entry, records):
    _, boundary, _, texts = normalize(entry.raw[:entry.seal.boundary], 0, None, records.work)
    if boundary != entry.seal.boundary:
        raise Refused("lost provider boundary")
    tip = None
    for text in texts:
        tip = _append(tip, text, records)
    return tip


def refusal(cut, digest, family, withdrawn):
    """A decision about reuse only. No answer here can authorize a read."""
    if cut in withdrawn or digest in withdrawn:
        return "withdrawn"
    for previous, before in family:
        if previous in withdrawn or before in withdrawn:
            return "withdrawn rendition"
    return None


class Stream:
    """One authority owns one instance. No imports of persisted caches or caller-supplied verdicts."""

    def __init__(self, repo, session, stream, *, current, permitted):
        if not all(map(events._opaque, (repo, session, stream))):
            raise Refused("expected opaque stream references")
        self._names = repo, session, stream
        self._current, self._permitted = current, permitted
        self._lock = Lock()
        self._aliases, self._variants = {}, {}
        self._entries, self._revisions, self._family = {}, {}, {}
        self._records = None
        self._roots = []
        self._raw, self._source, self._parser = bytearray(), None, None
        self._last = None
        self._position = _name()
        self.work = Work()

    @property
    def position(self):
        return self._position

    @property
    def pending(self):
        return len(self._raw) - (self._last.seal.boundary if self._last else 0)

    def _begin(self, policy):
        self.work = Work()
        state = self._current()
        if type(state) is not State or type(policy) is not Policy or state.policy != policy:
            raise Refused("stale or missing policy")
        policy.check()
        for key in state.published | state.withdrawn:
            if len(key) == 32 and key not in self._entries:
                raise Refused("incomplete stream history")
        return state

    def _finish(self, state):
        state.policy.check()
        if self._current() != state:
            raise Refused("policy or disposition changed during work")

    def _pass(self, policy, full):
        records = Records(policy, self._variants, self.work, full=full)
        if not records.full:
            if self._records and self._records.policy == policy:
                records.rules = self._records.rules
                records.public = self._records.public
            self._records = records
        return records

    def _versions(self, policy):
        def alias(key):
            if key not in self._aliases:
                self._aliases[key] = _name()
            return self._aliases[key]
        return dict(normalizer=alias(policy.normalizer), redaction=alias(policy.domain()), decisions=alias(policy))

    def _entry(self, cut):
        entry = self._entries.get(cut)
        if (not entry or entry.seal.cut != cut
                or _identity(entry.tip) != (entry.seal.length, entry.seal.digest)):
            raise Refused("missing or damaged cut")
        return entry

    def _check(self, entry, state, records):
        seal = entry.seal
        original = seal.revises or seal.cut
        reason = refusal(seal.cut, seal.digest, self._family.get(original, ()), state.withdrawn)
        if reason:
            raise _Held(reason)
        for key, before in self._family.get(original, ()):
            if before != seal.digest and (key in state.published or before in state.published):
                published = self._entry(key)
                masked = _revise(published.tip, records, records.public, public=True)
                if _identity(masked) != (seal.length, seal.digest):
                    raise _Held("cannot establish non-restoring correction")

    def capture(self, policy, source, raw, *, full=False):
        """Frozen whole observation. Compare every old byte, pending tail included."""
        if not events._opaque(source) or type(raw) is not bytes:
            raise Refused("expected a frozen observation")
        with self._lock:
            state = self._begin(policy)
            same = source == self._source and len(raw) >= len(self._raw)
            if same:
                self.work.compared = len(self._raw)
                same = memoryview(raw)[:len(self._raw)] == self._raw
            return self._capture(state, source, raw[len(self._raw):] if same else raw, same, full)

    def append(self, policy, after, data, *, full=False):
        """Extend only this exact private prefix. A stale position must retry with capture()."""
        with self._lock:
            if after != self.position or not self._source or type(data) is not bytes:
                raise Refused("missing or stale append position")
            return self._capture(self._begin(policy), self._source, data, True, full)

    def _capture(self, state, source, data, same, full):
        policy = state.policy
        records = self._pass(policy, full)
        raw = self._raw if same else bytearray()
        length = len(raw)
        old = self._last if same else None
        if old and self._entry(old.seal.cut) is not old:
            raise Refused("changed head")
        raw.extend(data)
        try:
            resume = old and self._parser and not records.full
            start = old.seal.boundary if resume else 0
            start, end, parser, texts = normalize(raw, start, self._parser if resume else None, self.work)
            tip = None
            if start:
                tip = old.tip if policy == old.policy else _revise(old.tip, records, {None: None})
            for text in texts:
                tip = _append(tip, text, records)
            if old and end == old.seal.boundary:
                entry = self._correction(old, tip, state, records)
            elif end:
                previous = self._roots[-1] if self._roots else None
                generation = old.seal.generation if old else 1
                if not old and previous:
                    generation = self._entry(previous).seal.generation + 1
                size, digest = _identity(tip)
                seal = Seal(*self._names, generation, _name(), end, previous, _name(), _name(),
                            **self._versions(policy), length=size, digest=digest)
                entry = _Entry(seal, policy, raw, tip)
                self._check(entry, state, records)
            else:
                entry = None
            self._finish(state)
        except BaseException:
            del raw[length:]
            raise
        if entry:
            self._save(entry)
        self._source, self._raw, self._parser, self._last = source, raw, parser, entry
        if data or not same:
            self._position = _name()
        return entry.seal if entry else None

    def _correction(self, old, tip, state, records):
        root = old.seal.revises or old.seal.cut
        policy = state.policy
        size, digest = _identity(tip)
        existing = self._revisions.get((root, policy))
        if existing:
            entry = self._entry(existing)
            if (size, digest) != (entry.seal.length, entry.seal.digest):
                raise Refused("fresh rendering disagrees with sealed bytes")
        else:
            seal = replace(old.seal, cut=_name(), revises=root, length=size, digest=digest, **self._versions(policy))
            entry = _Entry(seal, policy, old.raw, tip)
        self._check(entry, state, records)
        return entry

    def _save(self, entry):
        seal = entry.seal
        if seal.cut not in self._entries:
            self._entries[seal.cut] = entry
            root = seal.revises or seal.cut
            self._revisions[root, entry.policy] = seal.cut
            self._family.setdefault(root, []).append((seal.cut, seal.digest))
            if not seal.revises:
                self._roots.append(seal.cut)

    def correct(self, policy, *, full=False):
        """Qualify the exact original boundaries. Stage the entire batch before installing any result."""
        with self._lock:
            state = self._begin(policy)
            records = self._pass(policy, full)
            memo, batch = {None: None}, []
            for cut in self._roots:
                old = self._entry(cut)
                tip = _audit(old, records) if records.full else _revise(old.tip, records, memo)
                try:
                    batch.append(self._correction(old, tip, state, records))
                except _Held as why:
                    batch.append(Withheld(cut, str(why)))
            self._finish(state)
            for entry in batch:
                if isinstance(entry, _Entry):
                    self._save(entry)
            if self._last and isinstance(batch[-1], _Entry):
                self._last = batch[-1]
            return tuple(entry.seal if isinstance(entry, _Entry) else entry for entry in batch)

    def read(self, policy, seal, *, purpose, full=False):
        """Private materialization only. The effect owner must still fence delivery and check export."""
        with self._lock:
            state = self._begin(policy)
            entry = self._entry(seal.cut)
            if entry.seal != seal or entry.policy != policy:
                raise Refused("different cut or policy")
            records = self._pass(policy, full)
            self._check(entry, state, records)
            pieces, tip = [], entry.tip
            while tip:
                pieces.append(tip.data)
                tip = tip.previous
            data = b"".join(reversed(pieces))
            self.work.verified = len(data)
            if len(data) != seal.length or sha256(data).hexdigest() != seal.digest:
                raise Refused("damaged rendered bytes")
            if records.full:
                if _identity(_audit(entry, records)) != (seal.length, seal.digest):
                    raise Refused("full audit disagrees")
            if self._permitted(seal, policy.scope, purpose) is not True:
                raise Refused("no permission for this occurrence and purpose")
            self._finish(state)
            return data
