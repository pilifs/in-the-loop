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
import timeout_policy as rules  # noqa: E402


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()
