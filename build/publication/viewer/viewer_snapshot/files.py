"""Private, content-checked stage directories. No writer or exporter state here."""

import contextlib
import fcntl
import json
import os
import tempfile
from pathlib import Path

from viewer_export import wire

VERSION = "itl-viewer-snapshot/1"


def put(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as file:
        file.write(data if isinstance(data, bytes) else wire.canonical_bytes(data))
        file.flush()
        os.fsync(file)


def load(path):
    return json.loads(path.read_bytes())


def sync_dir(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextlib.contextmanager
def private(root):
    """Reject checkouts, shared output directories and active exporter trees."""
    root = Path(root).absolute()
    if root.resolve() != root or any(
        path.name in {".git", ".jj", "itl-writer-v1"} or any(
            (path / marker).exists() for marker in (".git", ".jj", ".state-owner", "ready", "receipts")
        ) for path in (root, *root.parents)
    ):
        raise ValueError("use a separate private directory outside repositories and outboxes")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = root.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError("output root must be private (mode 0700)")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield root
    finally:
        os.close(fd)


def hashes(folder):
    result = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError("symlink inside private stage")
        if path.is_file() and path != folder / "receipt.json":
            result[path.relative_to(folder).as_posix()] = wire.sha256_hex(path.read_bytes())
    return result


def checked(folder, inputs=None):
    if (folder.is_symlink() or (folder / "receipt.json").is_symlink()
            or not (folder / "receipt.json").is_file()):
        raise ValueError(f"missing {folder.name} stage or evidence, run its source backfill first")
    receipt = load(folder / "receipt.json")
    if receipt["tool"] != VERSION or (inputs is not None and receipt["inputs"] != inputs):
        raise ValueError(f"inputs changed for {folder.name}, select a new output root")
    if receipt["files"] != hashes(folder):
        raise ValueError(f"{folder.name} digest mismatch or missing evidence, source backfill required")
    return wire.logical_hash(receipt)


def stage(folder, inputs, write):
    """Reuse only finished stages. An interruption before rename cannot expose partial files."""
    if folder.exists():
        return checked(folder, inputs)
    with tempfile.TemporaryDirectory(prefix=".building-", dir=folder.parent) as temp:
        tmp = Path(temp) / folder.name
        tmp.mkdir(mode=0o700)
        write(tmp)
        receipt = {"tool": VERSION, "inputs": inputs, "files": hashes(tmp)}
        put(tmp / "receipt.json", receipt)
        for path in sorted(tmp.rglob("*"), reverse=True):
            if path.is_dir():
                sync_dir(path)
        sync_dir(tmp)
        tmp.rename(folder)
        sync_dir(folder.parent)
    return wire.logical_hash(receipt)
