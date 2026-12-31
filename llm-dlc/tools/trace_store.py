"""Trace manifest views, snapshot paths and durable upload receipts. Publication facts and writes are supplied by callers."""
from __future__ import annotations

from datetime import datetime
import fcntl
import json
from pathlib import Path
import re
import threading


class TraceInputError(ValueError):
    """A computation cannot be completed from the logs of this manifest."""


def session_dir(traces: Path, sid: str) -> Path:
    return traces / sid


def log_path(traces: Path, sid: str, sha: str) -> Path:
    return session_dir(traces, sid) / "logs" / f"{sha}.jsonl.gz"


def manifest_path(traces: Path, sid: str) -> Path:
    return session_dir(traces, sid) / "manifest.json"


def load_manifest(sid: str, path: Path, *, with_publications) -> dict:
    return with_publications(sid, json.loads(path.read_text())) if path.exists() else {}


def with_publications(sid: str, m: dict, *, publications) -> dict:
    """A session's manifest as read, with the URL of each log that is on record as public and whose manifest does not
    say so yet. A promotion used to write the URL into the manifest in a commit of its own; one that moves `main` to
    the commit itself writes none, and a log's publication is a recorded fact and a release tag in Git (promotion.py,
    published_urls). Every reader of a manifest then sees one answer, whichever writer published the log, and the
    session's next sync, or `sync.py release render`, writes it down. A withdrawn log is never given a URL."""
    logs = m.get("logs")
    if isinstance(logs, dict) and any(isinstance(i, dict) and not i.get("url") and not i.get("withdrawn") for i in logs.values()):
        try:
            urls, again = publications()
        except Exception:
            return m
        for sha, info in list(logs.items()):
            if isinstance(info, dict) and not info.get("url") and not info.get("withdrawn"):
                if url := urls.get((sid, sha)):
                    info["url"] = url
                elif (new := again.get((sid, sha))) and (url := urls.get((sid, new))) and not sealed_again(logs, sha):
                    # Sealed again before its upload, by a release that changes no workspace: the manifest learns here
                    # which log it was published as, and that log's URL.
                    info["resealed"] = new
                    other = logs.setdefault(new, {"bytes": None, "lines": None, "gzip_bytes": None, "url": None})
                    if isinstance(other, dict) and not other.get("withdrawn"):
                        other["url"] = url
    return m


def sealed_again(logs, sha: str | None) -> str | None:
    """The log a session's manifest says this one was sealed again as before its upload (Uploader.sealed_again):
    `logs[sha]["resealed"]`, the name of another log of the session. The log a commit names is then never public
    itself: it stays in the private archive, and the other one is what was published in its place."""
    info = logs.get(sha) if isinstance(logs, dict) and sha else None
    new = info.get("resealed") if isinstance(info, dict) else None
    return new if isinstance(new, str) and re.fullmatch(r"[0-9a-f]{64}", new) and new != sha else None


def published_as(logs, sha: str | None) -> tuple[str | None, str | None]:
    """(log, URL) of what is public for a log a commit or a manifest names: the log itself, or the one it was sealed
    again as. (None, None) when neither is."""
    for name in (sha, sealed_again(logs, sha)):
        info = logs.get(name) if isinstance(logs, dict) and name else None
        if isinstance(info, dict) and info.get("url"):
            return name, info["url"]
    return None, None


def save_manifest(path: Path, m: dict, *, write_if_changed) -> None:
    write_if_changed(path, json.dumps(m, indent=2, ensure_ascii=False) + "\n")


def all_manifests(traces: Path, *, with_publications) -> dict[str, dict]:
    return {p.parent.name: with_publications(p.parent.name, json.loads(p.read_text())) for p in sorted(traces.glob("*/manifest.json"))}


MADE_MARGIN = 120  # seconds either side of the session, including both endpoints


def session_commits(index: list[dict], manifest: dict, current: bool, trailer: str) -> list:
    """Conservative inputs to the sync cache. Membership does not attribute a commit to a session.

    Match the substring revset even for overlapping session IDs. Mutable
    commit IDs change on a rewrite, so only immutable IDs enter the key.
    """
    span = None
    if manifest.get("started") and manifest.get("ended"):
        span = [datetime.fromisoformat(manifest[k].replace("Z", "+00:00")).timestamp() for k in ("started", "ended")]
    return sorted(([c["change_id"], c["immutable"], c["commit_id"] if c["immutable"] else None, c["empty"],
                    c["at"], c["description"]] for c in index
                   if trailer in c["description"] or (current and c["at"])
                   or (span and not c["immutable"] and span[0] - MADE_MARGIN <= c["author"] <= span[1] + MADE_MARGIN)),
                  key=json.dumps)


class SessionChecks:
    """Host verdicts keyed by all session inputs. Older digest-cache writers never prune these."""

    def __init__(self, directory, write):
        self.directory, self.write = directory, write

    def path(self, key):
        _, sid, digest = key.split(":", 2)
        if not re.fullmatch(r"[A-Za-z0-9_-]+", sid) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid session verdict key")
        return self.directory / sid / (digest + ".json")

    def get(self, key):
        try:
            record = json.loads(self.path(key).read_bytes())
            if record["key"] == key:
                return record["result"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def put(self, key, result):
        path = self.path(key)
        try:
            self.write(path, json.dumps({"key": key, "result": result}), private=True)
            variants = sorted(path.parent.glob("*.json"), key=lambda p: p.stat().st_mtime_ns)
            for old in variants[:-8]:
                old.unlink(missing_ok=True)
        except OSError:
            pass  # losing a cache entry only costs a recheck


class SessionFiles:
    """Checked metadata on disk, or the blobs in one immutable revision for a landing."""

    def __init__(self, git_objects, repo, traces, notes, commit=None):
        self.git = git_objects
        self.repo, self.traces, self.notes = repo, traces, notes
        self.blobs = None
        self.runs = {}
        if commit is None:
            return
        result = git_objects.git(repo, "ls-tree", "-rz", commit, "--", str(traces.relative_to(repo)),
                                 str(notes.relative_to(repo)))
        if result.returncode:
            raise ValueError(f"cannot list trace inputs at {commit}")
        self.blobs = {}
        for row in filter(None, result.stdout.split(b"\0")):
            meta, name = row.split(b"\t", 1)
            mode, kind, oid = meta.split()
            path = repo / name.decode()
            if kind != b"blob" or mode not in (b"100644", b"100755"):
                raise ValueError(f"unexpected trace input at {commit}: {path}")
            self.blobs[path] = oid.decode()
            if path.parent.name == "runs" and path.suffix == ".md":
                self.runs.setdefault(path.parent.parent, []).append(path)

    def manifests(self, with_publications):
        paths = [p for p in self.blobs if p.name == "manifest.json" and p.parent.parent == self.traces]
        data = self.git.blobs(self.repo, [(self.blobs[p], None) for p in paths])
        return {p.parent.name: with_publications(p.parent.name, json.loads(content))
                for p, (_, _, content) in zip(paths, data, strict=True)}

    def run_files(self, directory):
        return sorted(directory.glob("*.md") if self.blobs is None else self.runs.get(directory.parent, []))

    def read(self, path):
        if self.blobs is not None and path not in self.blobs:
            return None
        try:
            data = path.read_bytes() if self.blobs is None or (path.resolve() == path and path.is_file()) else None
        except FileNotFoundError:
            data = None
        if self.blobs is None:
            return data
        oid = self.blobs.get(path)
        if oid is None:
            return None
        if data is not None and self.git.git_blob_id(data, len(oid)) == oid:
            return data
        blob = self.git.git(self.repo, "cat-file", "blob", oid)
        if blob.returncode:
            raise ValueError(f"cannot read checked trace input {oid} for {path}")
        return blob.stdout

    def identity(self, path):
        if self.blobs is not None:
            return self.blobs.get(path)
        data = self.read(path)
        return self.git.git_blob_id(data, 40) if data is not None else None


class UploadRecord:
    """The durable upload record, on this machine only: for each log ("SESSION/SHA256") a push
    started to upload, "attempted" (written before wrangler starts: the object may be in R2) or
    "verified" (the CDN served the log's content afterwards), with the time. A log not in it was
    never attempted from here. Written through on every change, atomically, so an interrupted push
    leaves it accurate. It tells the cases apart for a person and for the next push, which says
    which logs an interrupted one may have uploaded; what is uploaded is still decided by the
    manifests and the CDN, which also cover uploads from other machines."""

    def __init__(self, path: Path, *, write) -> None:
        self.path, self.lock = path, threading.Lock()
        self.write = write
        try:
            entries = json.loads(self.path.read_text())
            self.entries = entries if isinstance(entries, dict) else {}
        except (OSError, ValueError):
            self.entries = {}

    def state(self, sid: str, sha: str) -> str | None:
        return (self.entries.get(f"{sid}/{sha}") or {}).get("state")

    def mark(self, sid: str, sha: str, state: str | None) -> None:
        """Record a log's new state (None: forget it, as after `unpublish`), durably, before returning."""
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.lock, self.path.with_suffix(".lock").open("ab") as lock:
            # Independent delivery processes and take-downs share this file. Merge under a stable lock inode.
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                self.entries = json.loads(self.path.read_bytes())
            except FileNotFoundError:
                self.entries = {}
            if not isinstance(self.entries, dict):
                raise TraceInputError("invalid upload receipt file")
            key = f"{sid}/{sha}"
            if state is None and key not in self.entries:
                return
            if state is None:
                del self.entries[key]
            else:
                self.entries[key] = {"state": state, "at": datetime.now().isoformat(timespec="seconds")}  # noqa: DTZ005  Local time, for a person.
            self.write(self.path, json.dumps(self.entries, indent=1, sort_keys=True) + "\n", private=True)
