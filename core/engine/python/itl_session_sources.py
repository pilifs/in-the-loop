"""Discover root streams in one frozen, invented producer store. See session-sources.md."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import stat
from urllib.parse import unquote, urlsplit

if __package__:
    from . import itl_codex, itl_jsonl as jsonl
    from .itl_session_types import native_handle, session_handle
else:
    import itl_codex
    import itl_jsonl as jsonl
    from itl_session_types import native_handle, session_handle


@dataclass(frozen=True)
class Root:
    client: str
    session: str
    worktree: str
    source: str          # pass to the reader as stream=
    stream: str          # resulting reader handle
    generation: int
    policy: str          # resulting reader policy handle
    retention_days: int | str | None
    physical: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Selection:
    roots: tuple[Root, ...]
    excluded: int
    gaps: tuple[tuple[str, str], ...]
    logging_off: tuple[str, ...]
    next_generation: int
    missing: tuple[tuple[str, str, str], ...]  # client, session handle, stream handle

    @property
    def complete(self):
        """Unknown cleanup settings alone do not make enumeration incomplete."""
        return all(reason == "unknown-retention" for _, reason in self.gaps)


class _Gap(Exception):
    pass


def _directory(path):
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise _Gap("indirect-store")
    return path


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise _Gap("indirect-input")
    if info.st_size > jsonl._MAX_BYTES:
        raise _Gap("source-too-large")
    data = path.read_bytes()
    if _stamp(info) != _stamp(path.lstat()) or len(data) != info.st_size:
        raise _Gap("changed-input")
    return native_handle("physical", str(info.st_dev), str(info.st_ino)), data


def _owner(location, trees):
    # Match lexically before checking directories. Never follow a link in the supplied name.
    if not isinstance(location, str) or not Path(location).is_absolute() or "\0" in location:
        raise _Gap("unknown-owner")
    path = Path(location)
    if ".." in path.parts:
        raise _Gap("unknown-owner")
    matches = [tree for tree in trees if path.is_relative_to(tree)]
    if len(matches) > 1:
        raise _Gap("ambiguous-owner")
    if matches and not path.is_relative_to(matches[0] / ".scratch"):
        folder = matches[0]
        for part in path.relative_to(folder).parts:
            try:
                folder = _directory(folder / part)
            except FileNotFoundError:
                # A removed subdirectory cannot supply evidence of a link or a different owner.
                raise _Gap("unknown-owner") from None
        return matches[0]
    return None


def _entries(folder, client, gaps):
    try:
        return sorted(_directory(folder).iterdir())
    except _Gap as error:
        gaps.append((client, str(error)))
    except OSError:
        gaps.append((client, "unavailable-inventory"))
    return []


def _claude(home, trees, gaps):
    projects = _directory(home / "projects")
    names = defaultdict(list)
    for tree in trees:
        names[re.sub("[^A-Za-z0-9]", "-", str(tree))].append(tree)
    for name, owners in sorted(names.items()):
        if len(owners) != 1:
            gaps.append(("claude", "ambiguous-owner"))
            continue
        for path in _entries(projects / name, "claude", gaps):
            if path.suffix == ".jsonl":
                yield path.stem, owners[0], path


_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def _codex(home, trees, gaps):
    def dates(folder, depth):
        for path in _entries(folder, "codex", gaps):
            if depth and path.name.isdecimal():
                yield from dates(path, depth - 1)
            elif not depth and path.name.startswith("rollout-") and path.suffix == ".jsonl":
                yield path.stem[-36:], None, path

    yield from dates(home / "sessions", 3)


def _agy(home, trees, gaps):
    # A frozen summary is an inventory, never the separate S3 steps database.
    _, image = _read(home / "conversation_summaries.db")
    if not image or not hasattr(sqlite3.Connection, "deserialize"):
        raise _Gap("unavailable-inventory")
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(image)
        db.execute("PRAGMA query_only = ON")
        children = set()
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='conversation_parents'").fetchone():
            children.update(row[0] for row in db.execute("SELECT conversation_id FROM conversation_parents"))
        rows = db.execute("SELECT conversation_id, workspace_uris, parent_conversation_id "
                          "FROM conversation_summaries").fetchall()
    children.update(sid for sid, _, parent in rows if parent is not None)
    for sid, encoded, _ in rows:
        if sid in children:
            continue
        yield sid, encoded, home


def _agy_owner(encoded, trees):
    folders = json.loads(encoded)
    if not isinstance(folders, list) or not folders:
        raise _Gap("unknown-owner")
    matches = set()
    for uri in folders:
        if not isinstance(uri, str) or not uri.startswith("file:///"):
            raise _Gap("unknown-owner")
        parts = urlsplit(uri)
        if parts.query or parts.fragment:
            raise _Gap("unknown-owner")
        matches.add(_owner(unquote(parts.path, errors="strict"), trees))
    if len(matches) != 1:
        raise _Gap("ambiguous-owner")
    return matches.pop()


def _companion(home, sid):
    logs = home
    for name in ("brain", sid, ".system_generated", "logs"):
        logs = _directory(logs / name)
    full = logs / "transcript_full.jsonl"
    try:
        full.lstat()
    except FileNotFoundError:
        return logs / "transcript.jsonl"
    return full


def _check(client, sid, data, tree, trees):
    """Check ownership, including late contradictions. No tool or commit required."""
    end = data.rfind(b"\n") + 1
    if not end:
        raise _Gap("missing-record")
    confirmed = False
    for n, row in enumerate(jsonl._rows(data, 0, end)):
        if n >= jsonl._MAX_ROWS:
            raise _Gap("too-many-rows")
        if not isinstance(row, dict):
            raise _Gap("invalid-record")
        if client == "codex":
            payload = row.get("payload")
            if not isinstance(payload, dict):
                raise _Gap("invalid-record")
            if n == 0:
                if row.get("type") != "session_meta" or payload.get("id") != sid:
                    raise _Gap("unknown-session")
                tree = _owner(payload.get("cwd"), trees)
                if tree is None:
                    return None
                origin = payload.get("source")
                if (origin == "subagent" or isinstance(origin, dict) and "subagent" in origin
                        or payload.get("session_id") not in (None, sid)):
                    return None
            elif row.get("type") == "session_meta":
                raise _Gap("ambiguous-session")
            for fields in (row, payload):
                if "cwd" in fields and _owner(fields["cwd"], trees) != tree:
                    raise _Gap("ambiguous-owner")
                if fields.get("thread_id", sid) != sid or itl_codex._inherited(fields, sid):
                    raise _Gap("uncertain-root")
        elif client == "claude":
            if (row.get("sessionId", sid) != sid or row.get("isSidechain", False) is not False
                    or any(row.get(k) is not None for k in ("agentId", "parent_tool_use_id", "parentSessionId"))
                    or row.get("type") in ("derived-from", "fork-context-ref")):
                raise _Gap("uncertain-root")
            if "cwd" in row:
                if _owner(row["cwd"], trees) != tree:
                    raise _Gap("ambiguous-owner")
                confirmed = True
        elif (row.get("conversation_id", sid) != sid or row.get("root_conversation_id", sid) != sid
              or row.get("parent_id") is not None):
            raise _Gap("uncertain-root")
    if client == "claude" and not confirmed:
        # Project folder encoding is lossy even when just one worktree is authorized.
        raise _Gap("unknown-owner")
    return tree


def _root(client, sid, tree, path, physical, data, repository, rules, days, old, generation_floor):
    owner = native_handle("worktree", repository, str(tree))
    session = session_handle(client, sid)
    source = native_handle("source", owner, str(path))
    stream = native_handle("stream", session, source)
    prior = old.get(stream)
    generation = prior.generation if prior else generation_floor
    if prior and (physical != prior.physical or len(data) < prior.size
                  or sha256(memoryview(data)[:prior.size]).hexdigest() != prior.sha256):
        generation += 1
    return Root(client, session, owner, source, stream, generation, rules, days,
                physical, len(data), sha256(data).hexdigest())


def discover(project: Path, *, repository: str, worktrees, policy: str, retention_days: dict,
             excluded, previous: Selection | None = None, hint=None) -> Selection:
    """Scan only the explicitly named stores under project/producer. Hints have no authority.

    Supply the preceding selection for the same scope to detect rotations. An
    incomplete discovery must not replace an earlier selection or imply a withdrawal.
    """
    stores = {"claude": _claude, "codex": _codex, "agy": _agy}
    if (not isinstance(project, Path) or not isinstance(worktrees, (tuple, list))
            or not all(isinstance(t, Path) for t in worktrees) or type(retention_days) is not dict
            or type(excluded) not in (tuple, list, set, frozenset)
            or any(type(s) is not str or not re.fullmatch("[A-Za-z0-9_-]+", s) for s in excluded)):
        raise ValueError("invalid discovery inputs")
    trees = tuple(worktrees)
    denied = {s.lower() if _UUID.fullmatch(s.lower()) else s for s in excluded}
    rules = native_handle("policy", policy)
    if (not rules or not native_handle("repository", repository) or not trees
            or not project.is_absolute() or ".." in project.parts
            or any(tree.parent != project or tree.name in ("producer", "..") for tree in trees)
            or len(set(trees)) != len(trees) or not stores.keys() >= retention_days.keys()
            or previous is not None and type(previous) is not Selection):
        raise ValueError("invalid discovery scope")
    old = {r.stream: r for r in previous.roots} if previous else {}
    generation_floor = previous.next_generation if previous else 0
    gaps, roots, disabled = [], [], []
    skipped = 0
    for client in sorted(retention_days):
        days = retention_days[client]
        if days == "logging-off":
            disabled.append(client)
            continue
        if days != "cleanup-off" and (type(days) is not int or days <= 0):
            days = None
            gaps.append((client, "unknown-retention"))
        try:
            for folder in (*reversed(project.parents), project, *trees, project / "producer"):
                _directory(folder)
            home = _directory(project / "producer" / client)
            for sid, tree, path in stores[client](home, trees, gaps):
                if not isinstance(sid, str) or not (re.fullmatch("[A-Za-z0-9_-]+", sid)
                                                    if client == "claude" else _UUID.fullmatch(sid)):
                    gaps.append((client, "unknown-session"))
                    continue
                if _UUID.fullmatch(sid.lower()) and sid != sid.lower():
                    gaps.append((client, "noncanonical-session"))
                    continue
                if sid in denied:
                    skipped += 1
                    continue
                try:
                    if client == "agy":
                        tree = _agy_owner(tree, trees)
                        if tree is None:
                            continue
                        path = _companion(path, sid)
                    physical, data = _read(path)
                    tree = _check(client, sid, data, tree, trees)
                    if tree is None:
                        continue
                except (_Gap, jsonl.ReadGap) as error:
                    gaps.append((client, str(error)))
                    continue
                except (ValueError, TypeError, RecursionError):
                    gaps.append((client, "invalid-metadata"))
                    continue
                except OSError:
                    gaps.append((client, "unavailable-input"))
                    continue
                roots.append(_root(client, sid, tree, path, physical, data, repository, rules, days,
                                   old, generation_floor))
        except _Gap as error:
            gaps.append((client, str(error)))
        except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError):
            gaps.append((client, "unavailable-inventory"))

    return _selection(roots, skipped, gaps, disabled, generation_floor, previous, denied, retention_days)


def _selection(roots, skipped, gaps, disabled, generation_floor, previous, denied, retention_days):
    counts = Counter((r.client, r.worktree, r.session) for r in roots)
    for (client, _, _), count in counts.items():
        if count > 1:
            gaps.append((client, "ambiguous-session"))
    selected = tuple(sorted((r for r in roots if counts[r.client, r.worktree, r.session] == 1),
                            key=lambda r: r.stream))
    # A closed gate reveals no previous stream. One counter is enough to prevent a
    # returning stream from accidentally resuming its old generation.
    next_generation = max([generation_floor, *(r.generation + 1 for r in selected)])
    absent = set(previous.missing) if previous else set()
    if previous:
        absent.update((r.client, r.session, r.stream) for r in previous.roots)
    seen = {r.stream for r in selected}
    denied_sessions = {session_handle(client, sid) for client in retention_days for sid in denied}
    missing = tuple(sorted((client, session, stream) for client, session, stream in absent
                           if stream not in seen and session not in denied_sessions
                           and client in retention_days and client not in disabled))
    gaps.extend((client, "missing-source") for client, _, _ in missing)
    return Selection(selected, skipped, tuple(sorted(gaps)), tuple(disabled), next_generation, missing)
