"""Explicit synthetic client stores for the commit rehearsal. No host or hook discovery."""
from dataclasses import dataclass
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

import agy_transcript as agy
import codex_rollout as codex
from factory.services.session_events import Conflict, Gap


@dataclass(frozen=True, repr=False)
class Input:
    path: Path
    client: str
    session: str
    role: str

    @property
    def restricted(self):
        return self.role in ("helper", "tool-output")


def stamp(path):
    info = path.stat()
    if not path.is_file() or info.st_nlink != 1 or path.resolve() != path:
        raise Gap("indirect provider source")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


class Providers:
    """Only a new producer directory created by the caller's disposable rehearsal."""

    def __init__(self, root, workspace, *, excluded=(), existing=False):
        self.root, self.workspace = root, workspace.resolve()
        self.excluded = frozenset(excluded)
        self.claude = root / "claude/projects" / re.sub("[^A-Za-z0-9]", "-", str(workspace))
        self.codex = root / "codex/sessions"
        self.agy = root / "agy"
        self.offline = root / "offline"
        for folder in (self.claude, self.codex, self.agy, self.offline):
            # A reopening owner looks at the places it was given. A producer that is gone stays gone.
            if not existing:
                folder.mkdir(parents=True)

    def _ours(self, path):
        if not path or not Path(path).is_absolute():
            return False
        location = Path(path).resolve()
        return location.is_relative_to(self.workspace) and not location.is_relative_to(self.workspace / ".scratch")

    def _conversations(self):
        db = self.agy / "conversation_summaries.db"
        if not db.exists():
            return
        stamp(db)
        # A missing child must be observable even when the native path adapter omits it.
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
            rows = list(con.execute("SELECT conversation_id, workspace_uris, parent_conversation_id "
                                    "FROM conversation_summaries"))
            links = list(con.execute("SELECT conversation_id, parent_id FROM conversation_parents")) if con.execute(
                "SELECT 1 FROM sqlite_master WHERE name='conversation_parents'").fetchone() else []
        for sid, folders, parent in rows:
            if parent or not any(self._ours(agy._uri_to_path(p)) for p in json.loads(folders or "[]")):
                continue
            yield agy.transcript_for(sid, self.agy), sid, "main"
            children = {c for c, _, p in rows if p == sid} | {c for c, p in links if p == sid}
            for child in sorted(children):
                yield agy.transcript_for(child, self.agy), sid, "child"

    def list(self):
        inputs, mains = {}, set()

        def add(path, client, sid, role):
            if not path or not path.is_relative_to(self.root) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
                raise Gap("missing provider input")
            stamp(path)
            name = str(path.relative_to(self.root))
            if name in inputs or (role == "main" and sid in mains):
                raise Conflict("ambiguous provider input")
            if role == "main":
                mains.add(sid)
            inputs[name] = Input(path, client, sid, role)

        for path in sorted(self.claude.glob("*.jsonl")):
            sid = codex.session_id(path)
            add(path, "claude", sid, "main")
            for _, child in agy.subagent_files(path, sid):
                add(child, "claude", sid, "child")
        for path in sorted(self.claude.glob("*/**/tool-results/**/*")):
            if path.is_file() and len(path.relative_to(self.claude).parts) >= 3:
                add(path, "claude", path.relative_to(self.claude).parts[0], "tool-output")
        for path in sorted(self.codex.glob("*/*/*/rollout-*.jsonl")):
            stamp(path)
            sid = codex.session_id(path)
            if sid in self.excluded or not self._ours(codex.rollout_cwd(path)):
                continue
            with path.open("rb") as src:
                meta = json.loads(src.readline())["payload"]
            if meta.get("id", sid) != sid:
                raise Gap("rollout identity changed")
            parent = meta.get("session_id")
            origin = meta.get("source")
            helper = (origin == "subagent" or isinstance(origin, dict) and "subagent" in origin
                      or parent is not None and parent != sid)
            add(path, "codex", sid, "helper" if helper else "main")
        for path, sid, role in self._conversations():
            add(path, "agy", sid, role)
        return inputs
