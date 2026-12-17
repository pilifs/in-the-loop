"""A local observer of factory decisions. Only capture, packaging and explicit source verification read Git."""
import hashlib
import json
from pathlib import Path
import sys
from zipimport import zipimporter

PORTABLE = isinstance(__loader__, zipimporter)
ROOT = None if PORTABLE else Path(__file__).resolve().parents[3]
if not PORTABLE:
    sys.path.insert(0, str(ROOT / "jobs"))


# Reuse the immutable configuration. JSONEncoder creates the per-document
# cycle check and output buffers inside encode, including on concurrent calls.
_canonical = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False)


def encode(value):
    try:
        return _canonical.encode(value).encode("ascii")
    except RecursionError:
        raise ValueError("review nesting exceeds 128 containers") from None


def same(left, right):
    """Exact JSON identity, including Boolean, integer, float and signed zero."""
    return encode(left) == encode(right)


def needs_depth_check(raw):
    # A quick upper bound for a freshly encoded record. Delimiters in
    # strings can only overestimate the depth, never bypass the check.
    return len(raw) >= 258 and raw.count(b"[") + raw.count(b"{") > 128


def _bounded(value, depth):
    if depth > 128:
        raise ValueError("review nesting exceeds 128 containers")
    for child in value.values() if isinstance(value, dict) else value:
        if type(child) in (dict, list):
            _bounded(child, depth + 1)


def decode(raw):
    """Read one canonical value, without framing. Round-trip the original
    bytes before returning anything so even identical duplicate keys fail.
    """
    try:
        value = json.loads(raw)
        if type(value) in (dict, list) and needs_depth_check(raw):
            _bounded(value, 1)
    except RecursionError:
        raise ValueError("review nesting exceeds 128 containers") from None
    if encode(value) != raw:
        raise ValueError("expected canonical review data")
    return value


def digest(raw):
    return hashlib.sha256(raw).hexdigest()
