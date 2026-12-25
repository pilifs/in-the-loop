"""The writer's names in Git, its refusal, and how it identifies things. Every recorded ID is a digest of what `encoded`
returns, so these bytes never change."""
from __future__ import annotations

import hashlib
import json
import re

from .problem import Problem

PREFIX = "refs/itl/writer/v1/"
LINE, JOURNAL, BASE = (PREFIX + name for name in ("line", "journal", "base"))
CONTROL = PREFIX + "control"
PLACES = (("the line", LINE), ("develop", "refs/remotes/origin/develop"), ("main", "refs/remotes/origin/main"))
OID = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"
_ENCODED = json.JSONEncoder(ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode


class WriterError(Problem, ValueError):
    reason = None  # one word for the landing record, if this refuses a landing

    def __init__(self, *said, reason=None):
        super().__init__(*said)
        self.reason = reason or self.reason


def encoded(value):
    return _ENCODED(value)


def key(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def full_sha(value):
    if not isinstance(value, str) or not re.fullmatch(OID, value):
        raise WriterError("the writer requires a full immutable Git object ID")
    return value


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}", value):
        raise WriterError("invalid logical identifier")
    return value


def path_scope(paths):
    """Collect exactly the paths we validate, including when given a one-shot iterator."""
    scope = set()
    for p in paths:
        if (not isinstance(p, str) or not p or p.startswith("/") or "\\" in p
                or any(ord(c) < 32 for c in p)
                or any(c in ("", ".", "..", ".git", ".jj") for c in p.split("/"))):
            raise WriterError("scope must contain repository-relative paths")
        scope.add(p)
    return sorted(scope)
