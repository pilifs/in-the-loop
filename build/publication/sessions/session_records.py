"""Private, process-local record variants for the session rehearsal. No host policy discovery."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import sys

import agy_transcript
import cache_files
import codex_rollout
import detections
import redaction_rules
import redactor
import trace_cut

from factory.services import session_events as events


class Refused(ValueError):
    """No verified result. Reasons must never include provider data or policy inputs."""


# The authority pins what its worker actually loaded, never just a version read back from disk.
_MODULES = (trace_cut, codex_rollout, agy_transcript)
_SOURCES = tuple(Path(m.__file__).read_bytes() for m in _MODULES)
_CODE = cache_files.loaded_code(sys._getframe().f_code)


def loaded_normalizer():
    version = sha256(sys.version.encode() + _CODE + b"".join(_SOURCES))
    for module in _MODULES:
        for value in vars(module).values():
            if getattr(value, "__module__", None) == module.__name__:
                for fn in (vars(value).values() if isinstance(value, type) else [value]):
                    if hasattr(fn, "__code__"):
                        version.update(cache_files.loaded_code(fn.__code__))
    return version.digest()


NORMALIZER = loaded_normalizer()
SCANNER = sha256(sys.version.encode() + _CODE + detections.EXECUTION + b"".join(detections.LOADED)).digest()


@dataclass(frozen=True, repr=False)
class Policy:
    """A complete effective snapshot supplied privately by the owner, including negative decisions.

    Allocate a fresh edition on each change, including a rollback. Neither it nor scope is a
    fingerprint of a value. 'reviewed' holds effective finding IDs in either accepted form.
    """
    scope: str
    edition: str
    literals: tuple
    user: str
    marker: bytes
    approved: frozenset
    reviewed: frozenset
    normalizer: bytes = NORMALIZER
    scanner: bytes = SCANNER

    def __post_init__(self):
        if not (events._opaque(self.scope) and events._opaque(self.edition)
                and type(self.literals) is tuple and all(type(item) is tuple for item in self.literals)
                and isinstance(self.user, str) and type(self.marker) is bytes and len(self.marker) >= 16
                and type(self.approved) is frozenset and type(self.reviewed) is frozenset
                and all(kind in redaction_rules.REVIEW_KINDS and isinstance(value, str)
                        for kind, value in self.approved)
                and all(isinstance(fid, str) for fid in self.reviewed)):
            raise Refused("incomplete policy")
        hash(self)  # mutable input cannot be part of a snapshot

    def check(self):
        if (self.normalizer != NORMALIZER or self.scanner != SCANNER or detections.rules_changed()
                or any(Path(m.__file__).read_bytes() != old for m, old in zip(_MODULES, _SOURCES))):
            raise Refused("worker code differs from the pinned reader or scanner")

    def domain(self):
        return self.scope, self.normalizer, self.scanner, self.literals, self.user, self.marker


@dataclass
class Work:
    compared: int = 0
    normalized: int = 0
    redacted: int = 0
    scanned: int = 0
    scanned_bytes: int = 0
    hashed: int = 0
    verified: int = 0
    replayed: int = 0


@dataclass(frozen=True, repr=False)
class _Variant:
    text: str
    domain: tuple
    data: bytes
    consulted: tuple
    hits: tuple


class _Rules(redactor.Redactor):
    """Record the actual approval questions, including overlaps and later marking passes."""

    def __init__(self, policy):
        super().__init__((policy.literals, policy.user), dict.fromkeys(policy.reviewed),
                         (policy.marker.hex(), policy.approved, policy.reviewed))
        self.questions = {}

    def _approved(self, kind, value):
        answer = super()._approved(kind, value)
        self.questions[kind, value] = answer
        return answer

    def matches(self, variant):
        return all(super(_Rules, self)._approved(*question) == answer for question, answer in variant.consulted)


class Records:
    """One qualified pass. The protected cache contains observations, never permission."""

    def __init__(self, policy, variants, work, *, full=False):
        self.full = audit_requested(full)
        self.domain = policy.domain()
        if self.domain not in variants:
            variants.clear()
        self.table = {} if self.full else variants.setdefault(self.domain, {})
        self.work = work
        self.policy = policy
        self.rules = None
        self.public = {None: None}

    def render(self, text):
        if self.rules is None:
            self.rules = _Rules(self.policy)
        rules = self.rules
        variants = self.table.get(text, ())
        variant = next((v for v in variants if v.domain == self.domain and v.text == text and rules.matches(v)), None)
        if variant is None:
            # Use the single-line engine in this process. A pool would hide the questions.
            rules.questions.clear()
            rules.marked.clear()
            data = redaction_rules.Rules.__call__(rules, text)
            self.work.redacted += 1
            leaks, review = rules.hits_of_line(data.decode().removesuffix("\n"))
            self.work.scanned += 1
            self.work.scanned_bytes += len(data)
            if redaction_rules.query_hashes_in_log(data):
                raise Refused("unresolved query transformation")
            variant = _Variant(text, self.domain, data, tuple(rules.questions.items()), tuple(leaks + review))
            if not self.full:
                self.table[text] = (*variants, variant)
        # Decisions about detector hits can change even if the rendering questions did not.
        if any(rules._unreviewed(*hit) for hit in variant.hits):
            raise Refused("unresolved detector result")
        return variant.data


def audit_requested(full):
    return full or bool(os.getenv("LLM_TRACES_FULL"))


def normalize(raw, start, parser, work):
    """The caller owns raw including the pending tail. Return only the provider-safe prefix."""
    try:
        rows, offsets = trace_cut.complete(raw[start:])
        ends = [start + n for n in offsets]
        cursor = trace_cut.Cursor(raw, ends, parser)
        try:
            visible, safe = trace_cut.normalize(rows, cursor=cursor)
        except trace_cut.ReplayRequired:
            if not start:
                raise Refused("provider needs a new checkpoint") from None
            work.replayed += 1
            return normalize(raw, 0, None, work)
        work.normalized += len(visible)
        texts = [trace_cut.serialize(row) for row in visible if row is not None]
        boundary = ends[safe - 1] if safe else start
        return start, boundary, cursor.checkpoint(safe), texts
    except (TypeError, ValueError, KeyError, AttributeError, IndexError, RuntimeError) as error:
        if isinstance(error, Refused):
            raise
        raise Refused("invalid provider record or checkpoint") from None
