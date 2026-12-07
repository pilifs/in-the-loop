"""Trace manifest views, snapshot paths and durable upload receipts. Publication facts and writes are supplied by callers."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
import threading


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
        with self.lock:
            key = f"{sid}/{sha}"
            if state is None and key not in self.entries:
                return
            if state is None:
                del self.entries[key]
            else:
                self.entries[key] = {"state": state, "at": datetime.now().isoformat(timespec="seconds")}
            self.write(self.path, json.dumps(self.entries, indent=1, sort_keys=True) + "\n", private=True)
