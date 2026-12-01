"""Publish a complete record once on a local filesystem, including across processes."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path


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
