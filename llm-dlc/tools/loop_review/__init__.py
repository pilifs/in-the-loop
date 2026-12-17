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
    return _canonical.encode(value).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()
