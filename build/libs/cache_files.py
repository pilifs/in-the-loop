"""Atomic files and fingerprinted local caches shared by scanning and byte verification."""
from __future__ import annotations
import fcntl
import hashlib
import json
import marshal
import os
from pathlib import Path
import sys
import threading
from types import CodeType
from typing import Callable


def loaded_code(code):
    """Identify the executing code object independently of its checkout's absolute filename."""
    def portable(value):
        if isinstance(value, CodeType):
            return value.replace(co_filename="", co_consts=tuple(map(portable, value.co_consts)))
        return value
    return hashlib.sha256(marshal.dumps(portable(code))).digest()


LOADED_SOURCE = Path(__file__).read_bytes()
LOADED_CODE = loaded_code(sys._getframe().f_code)

def atomic_write(path: Path, data: str | bytes, private: bool = False) -> None:
    """Replace path with data in one step, as write_text or write_bytes would write it: into a
    temporary file of its own beside path, created exclusively under a name with this process,
    thread and a random part (two writers never share one, and none is left by a failed write),
    then renamed over path. private: readable by its owner only, from the first byte."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.{os.urandom(4).hex()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o666)
    try:
        with open(fd, "w" if isinstance(data, str) else "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def sha256(data) -> str:
    return hashlib.sha256(data).hexdigest()


class LocalCache:
    """A JSON object of entries under a fingerprint of their inputs; one with another fingerprint
    is empty. Saved whole and atomically; when two commands save at once, the later one wins,
    and what the other found is worked out again next time."""

    @staticmethod
    def read(path: Path | None) -> tuple[str | None, dict]:
        if path:
            try:
                stored = json.loads(path.read_text())
                if isinstance(stored["fingerprint"], str) and isinstance(stored["entries"], dict):
                    return stored["fingerprint"], stored["entries"]
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return None, {}

    def __init__(self, path: Path | None, fingerprint: str, trusted: bool = True) -> None:
        self.path, self.fingerprint = path, fingerprint
        version, entries = self.read(path if trusted else None)
        self.entries = entries if version == fingerprint else {}

    def save(self, keep: set[str] | None = None) -> None:
        if self.path is None:
            return
        entries = self.entries if keep is None else {k: v for k, v in self.entries.items() if k in keep}
        text = json.dumps({"fingerprint": self.fingerprint, "entries": entries})
        try:
            atomic_write(self.path, text, private=True)
        except OSError:
            pass  # a cache: the work is done again next time

    def save_merged(self, merge: Callable[[dict], dict]) -> dict:
        """Read the last writer's replacement under the lock, then publish the merged entries."""
        if self.path:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.with_name(self.path.name + ".lock").open("a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    version, entries = self.read(self.path)
                    saved = merge(entries if version == self.fingerprint else {})
                    atomic_write(self.path, json.dumps({"fingerprint": self.fingerprint, "entries": saved}), private=True)
                    return saved
            except OSError:
                pass
        return {}
