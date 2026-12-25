"""One process owns a disposable export cache and all its readers in the trial."""
from __future__ import annotations

from collections import OrderedDict
import contextlib
from dataclasses import dataclass, field
from pathlib import Path
import shutil
import tempfile
import threading


@dataclass
class Entry:
    folder: Path
    readers: int = 0
    ready: threading.Event = field(default_factory=threading.Event)
    published: bool = False


class Cache:
    """An entry is either being prepared, leased, or available for eviction.

    Only the owner publishes, after its builder has verified the tree. A caller
    seeing None must unpack privately. A new trial always starts with an empty
    cache, so no crash debris becomes a source of evidence.
    """
    def __init__(self, root, slots, build):
        if slots < 1:
            raise ValueError("need at least one slot")
        self.root, self.slots, self.build = root, slots, build
        self.root.mkdir()
        self.entries = OrderedDict()
        self.lock = threading.Lock()
        self.builds = self.joins = self.bypasses = self.failures = 0

    def claim(self, key):
        with self.lock:
            if key in self.entries:
                entry = self.entries[key]
                entry.readers += 1
                self.entries.move_to_end(key)
                self.joins += 1
                return entry, False, None
            victim = None
            if len(self.entries) == self.slots:
                idle = next((k for k, e in self.entries.items() if not e.readers), None)
                if idle is None:
                    self.bypasses += 1
                    return None, False, None
                victim = self.entries.pop(idle)
            entry = Entry(Path(tempfile.mkdtemp(dir=self.root)), readers=1)
            self.entries[key] = entry
            self.builds += 1
            return entry, True, victim

    @contextlib.contextmanager
    def lease(self, source, policy):
        key = source, policy
        entry, owner, victim = self.claim(key)
        if entry is None:
            yield None
            return
        try:
            if owner:
                try:
                    if victim:
                        shutil.rmtree(victim.folder)
                    stage = entry.folder / "partial"
                    stage.mkdir()
                    self.build(source, policy, stage)
                    stage.rename(entry.folder / "tree")
                    entry.published = True
                except OSError:
                    # A filesystem failure can use private unpack. A failed
                    # comparison is evidence of a difference and must surface.
                    with self.lock:
                        self.failures += 1
                finally:
                    entry.ready.set()
            else:
                entry.ready.wait()
            yield entry.folder / "tree" if entry.published else None
        finally:
            with self.lock:
                entry.readers -= 1
                if not entry.readers and not entry.published:
                    del self.entries[key]
                    shutil.rmtree(entry.folder)

    def clear(self):
        with self.lock:
            if any(e.readers for e in self.entries.values()):
                raise RuntimeError("an export is still leased")
            shutil.rmtree(self.root)
            self.entries.clear()
