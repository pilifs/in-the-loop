"""Publish a complete record once on a local filesystem, including across processes."""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

NAME = re.compile(r"[A-Za-z0-9_.-]+\Z")


def safe(name) -> bool:
    """Whether NAME is one plain part of a path."""
    return isinstance(name, str) and name not in (".", "..") and bool(NAME.fullmatch(name))


@contextlib.contextmanager
def publication_lock(folder):
    """One process at a time publishes under FOLDER."""
    path = Path(folder) / "publication.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def checkout_lock(store):
    """Held by a collection and by a landing without the canonical writer while they write the default checkout. Its
    folder keeps the name it had with the assembly line, so that a process of an older version waits for the same lock."""
    return publication_lock(Path(store) / "assembly-writer")


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def publish(path: Path, data: bytes) -> bool:
    """True on creation. Equal redelivery is harmless. Keep competing bytes for inspection."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".partial-", delete=False) as fp:
        partial = Path(fp.name)
        try:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
            try:
                os.link(partial, path)
            except FileExistsError:
                if path.read_bytes() == data:
                    return False
                competing = path.parent / (path.name + ".conflict-" + digest(data))
                try:
                    os.link(partial, competing)
                except FileExistsError:
                    if competing.read_bytes() != data:
                        raise ValueError(f"damaged integrity record {competing}")
                raise ValueError(f"immutable identity {path} has different bytes, retained at {competing}")
            return True
        finally:
            partial.unlink(missing_ok=True)
            directory = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
