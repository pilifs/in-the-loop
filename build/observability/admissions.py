"""Verify canonical writer admissions. Only open the new job specifications and receipts."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess

import git_objects
from local_tree import blobs
from records import layout
from factory.operational import source

MAX_BYTES = 4 << 20  # Includes older receipts above today's limit.
MAX_OBJECTS = 512


@dataclass(frozen=True)
class Delta:
    # Path and Git object IDs on either side of one admission. Only the new side needs bytes.
    entries: Iterable[tuple[str, str | None, str | None, bytes | None]]


class _Objects:
    """The same object store for a jj workspace and the integrated checkout. Never fetch missing objects."""
    def __init__(self, root):
        self.git = [*git_objects.git_command(root), "--no-replace-objects"]
        self.env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
        self.env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")

    def command(self, *args, data=None, timeout=30):
        try:
            result = subprocess.run([*self.git, *args], env=self.env, input=data, capture_output=True, timeout=min(30, timeout))
        except (OSError, subprocess.SubprocessError):
            raise source.Unavailable("git-unavailable") from None
        if result.returncode or result.stderr:
            raise source.Gap("missing-git-input")
        return result

    def _git_bytes(self, *args, input_bytes=None):
        return self.command(*args, data=input_bytes).stdout


def _record(path):
    if layout.job_id_of(path):
        return True
    result = layout.result_id_of(path)
    return result and result[1] == "result.json"


def _file(mode, oid):
    if mode == b"000000" and not oid.strip(b"0"):
        return None
    if mode not in (b"100644", b"100755"):
        raise source.Gap("nonregular-record")
    return source._oid(oid.decode("ascii"))


def _deltas(git, changes):
    """Bound the bytes of both the Git response and decoded records, even for the initial inventory.

    Group nearby blob reads across a single ledger window. Never combine the admissions themselves.
    Deletions need no read. A move or a second copy reuses the immutable object when possible.
    """
    wanted = dict.fromkeys(new.encode() for rows in changes.values() for _, _, new in rows if new)
    pages, index = [], {}
    if wanted:
        check = git._git_bytes("cat-file", "--batch-check", input_bytes=b"\n".join(wanted) + b"\n")
        used = 0
        for oid, header in zip(wanted, check.splitlines(), strict=True):
            fields = header.split()
            if len(fields) != 3 or fields[:2] != [oid, b"blob"]:
                raise source.Gap("missing-record")
            size = int(fields[2])
            if size > MAX_BYTES:
                raise source.Gap("oversized-record")
            if not pages or len(pages[-1]) == MAX_OBJECTS or used + size > MAX_BYTES:
                pages.append({})
                used = 0
            index[oid] = len(pages) - 1
            pages[-1][oid] = size
            used += size

    loaded = {}

    def entries(rows):
        nonlocal loaded
        for path, old, new in rows:
            if new is None:
                yield path, old, None, None
                continue
            oid = new.encode()
            if oid not in loaded:
                try:
                    loaded = blobs(git, pages[index[oid]])
                except ValueError:
                    raise source.Gap("invalid-record-blob") from None
            yield path, old, new, loaded[oid]

    return {seq: Delta(entries(rows)) for seq, rows in changes.items()}


def snapshot(root: Path, line: str) -> Delta:
    """All records at exactly one commit. The baseline exists even when neither folder does."""
    with source._guard():
        git = _Objects(root)
        listing = git._git_bytes("ls-tree", "-r", "-z", source._oid(line), "--", layout.JOBS, layout.RESULTS)
        rows, offset = [], 0
        while offset < len(listing):
            end = listing.index(b"\0", offset)
            meta, name = listing[offset:end].split(b"\t", 1)
            offset = end + 1
            path = os.fsdecode(name)
            if _record(path):
                mode, _, oid = meta.split()
                rows.append((path, None, _file(mode, oid)))
        return _deltas(git, {0: rows})[0]


def _verify(git, events):
    """Every journal row must be the Git descriptor, down to its single parent and all its fields."""
    oids = [event["descriptor"] for event in events.values()]
    try:
        commits = git_objects.commit_objects(git.command, oids, MAX_OBJECTS)
        for event, (oid, header, body) in zip(events.values(), commits, strict=True):
            parents = [line[7:] for line in header.splitlines() if line.startswith("parent ")]
            doc = json.loads(body)
            if (parents != [event["previous"] or event["after"]] or not isinstance(doc, dict)
                    or {**doc, "descriptor": oid, "id": event["id"]} != event
                    or (event["kind"] == "WriterInitialized") != (event["before"] is None)
                    or (event["kind"] == "SubmissionSatisfied") != (event["before"] == event["after"])):
                raise source.Gap("changed-descriptor")
    except (RuntimeError, ValueError):
        raise source.Gap("invalid-descriptor") from None


def _trees(git, events):
    lines = dict.fromkeys(line for event in events.values() for line in (event["before"], event["after"]) if line)
    names = "".join(f"{line}\n{line}^{{tree}}\n" for line in lines)
    reply = git._git_bytes("cat-file", "--batch-check", input_bytes=names.encode()).decode().splitlines()
    if len(reply) != len(lines) * 2:
        raise source.Gap("missing-line")
    trees = {}
    for i, line in enumerate(lines):
        if reply[i * 2].split()[:2] != [line, "commit"]:
            raise source.Gap("missing-line")
        tree, kind, _ = reply[i * 2 + 1].split()
        if kind != "tree":
            raise source.Gap("missing-tree")
        trees[line] = source._oid(tree)
    return trees


def _changes(git, events, trees):
    """Compare exact trees. The line may have advanced by a merge or by more than one Git commit."""
    pairs = {seq: f"{trees[e['before']]} {trees[e['after']]}\n".encode() for seq, e in events.items()
             if e["before"] and trees[e["before"]] != trees[e["after"]]}
    if not pairs:
        return {}
    # Tree pairs, unlike commit pairs, have a header even for an empty diff. An empty final
    # pair detects a truncated reply at any record boundary.
    tree = next(iter(trees.values()))
    sentinel = f"{tree} {tree}\n".encode()
    raw = git._git_bytes("diff-tree", "--stdin", "-r", "--raw", "-z", "--no-abbrev", "--no-renames",
                         "--no-color", "--ignore-submodules=none", "--", layout.JOBS, layout.RESULTS,
                         input_bytes=b"".join(pairs.values()) + sentinel)
    changed, offset = {}, 0
    for seq, header in pairs.items():
        if not raw.startswith(header, offset):
            raise source.Gap("missing-tree-diff")
        offset += len(header)
        while raw.startswith(b":", offset):
            split = raw.index(b"\0", offset)
            end = raw.index(b"\0", split + 1)
            old_mode, mode, prior, oid, _ = raw[offset + 1:split].split()
            path = os.fsdecode(raw[split + 1:end])
            offset = end + 1
            if _record(path):
                old, new = _file(old_mode, prior), _file(mode, oid)
                if old != new:
                    changed.setdefault(seq, []).append((path, old, new))
    if raw[offset:] != sentinel:
        raise source.Gap("missing-tree-diff")
    return changed


def deltas(root, events):
    """Verified journal events keyed by ledger sequence, from a single bounded input window."""
    if not events:
        return {}
    git = _Objects(root)
    _verify(git, events)
    trees = _trees(git, events)
    found = _deltas(git, _changes(git, events, trees))
    for seq, event in events.items():
        if event["kind"] == "WriterInitialized":
            found[seq] = snapshot(root, event["after"])
    return found
