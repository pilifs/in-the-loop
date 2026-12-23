#!/usr/bin/env python3
"""TEMPORARY. Delete this tool when itl records every agent. VF-147 in verification/findings.md says what goes with it.

It says which raw logs of this project have no complete copy in the private archive, and saves them. A commit saves
only the session that makes it. The logs of Codex helper agents, of sessions that never commit, and what a session
writes after its last commit are on this disk alone until somebody runs this. Nothing runs it by itself.

  python3 llm-dlc/tools/raw_logs_until_itl.py         check: reads only, exit 1 if a log that has ended lacks a complete copy
  python3 llm-dlc/tools/raw_logs_until_itl.py save    save what is missing, the way a commit does

It covers the Claude Code, Codex and Antigravity sessions of this checkout and its workspaces, removed ones too.
Sessions that ran in a scratch folder are left out. The copies are unredacted and restricted (artifacts.py). It touches
no manifest, no redacted log and nothing public.
"""
from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

import agy_transcript
import artifacts
import codex_rollout
import vm_inventory

TRACES = Path(__file__).resolve().parents[1] / "traces"
LOG, OUTPUT = "session-transcript", "tool-output"  # the outputs have a kind of their own, to be found and removed by
MARK = {"what": "a long tool output that Claude Code keeps in a file beside the session's log",
        "keep": "can probably be deleted, the decision is open (VF-147)"}
SPOT = "unpublished-codex-helper-logs"
README = """# Raw logs of Codex helper agents, not published yet

PRIVATE: nothing in here is redacted. One folder for each main session, one file for each helper agent it started.

VF-147 in `verification/findings.md` says what is known about these logs and what publishing them takes.
Each file is a hard link to Codex's own log under `~/.codex/sessions/`: read it, never edit it. The private archive
has a copy of each as `transcripts/codex/FILE`. `llm-dlc/tools/raw_logs_until_itl.py save` made this folder.
"""


def raw_logs() -> dict[str, tuple]:
    """Every raw log and long tool output of this project, by archive key: kind, name in the archive, file, main session."""
    root, found = str(vm_inventory.default_root()), {}

    def ours(folder):
        return bool(folder) and (folder == root or folder.startswith((root + "/", root + "-")))

    def log(path, session=None):
        if key := artifacts.transcript_key(path):  # the real file's key: a helper's log can be linked from a second folder
            found[key] = LOG, f"transcripts/{key}", path, session or key.split("/")[2].removesuffix(".jsonl")

    for project in vm_inventory.claude_projects():
        for path in project.rglob("*.jsonl"):
            log(path)
        for path in project.glob("*/tool-results/**/*"):
            if path.is_file():
                name = path.relative_to(project.parent)
                found[f"tool-outputs/claude/{name}"] = OUTPUT, f"tool-outputs/claude/{name}", path, name.parts[1]
    for path in codex_rollout.SESSIONS.glob("*/*/*/rollout-*.jsonl"):
        try:
            with path.open("rb") as f:
                meta = json.loads(f.readline())["payload"]
        except (ValueError, KeyError):
            print(f"not counted, its first entry cannot be read: {path.name}", file=sys.stderr)
            continue
        if ours(meta.get("cwd")):  # a helper's first entry names its main session
            log(path, meta.get("session_id") or codex_rollout.session_id(path))
    for sid, parent, folders in agy_transcript._query_db(
            "SELECT conversation_id, parent_conversation_id, workspace_uris FROM conversation_summaries"):
        path = agy_transcript.transcript_for(sid)
        if path and any(ours(agy_transcript._uri_to_path(f)) for f in json.loads(folders or "[]")):
            log(path, parent or sid)
    return found


def held() -> tuple[dict, set]:
    """How many bytes of each log are sealed, and the names of those the store has not given back whole yet."""
    journal = artifacts.home() / "journal.sqlite"
    if not journal.exists():
        return {}, set()
    with contextlib.closing(sqlite3.connect(f"file:{journal}?mode=ro", uri=True, timeout=30)) as db:
        return dict(db.execute("SELECT key, offset FROM streams")), {
            name for name, in db.execute("SELECT logical FROM occurrences WHERE state NOT IN ('remote_verified', 'withdrawn')")}


def check() -> int:
    sizes, waiting = held()
    count, size = Counter(), Counter()
    for key, (kind, name, path, _) in raw_logs().items():
        now, have = path.stat(), sizes.get(key, 0)
        state = ("waits for the upload" if name in waiting else "saved") if have == now.st_size else \
            "changed in the last hour" if time.time() - now.st_mtime < 3600 else "NO COMPLETE COPY"
        count[state, kind] += 1
        size[state, kind] += now.st_size if have == now.st_size else now.st_size - have
    for (state, kind), n in sorted(count.items()):
        print(f"{state:25}{n:6} {'tool outputs' if kind == OUTPUT else 'logs':13}{size[state, kind] / 1e6:9.1f} MB")
    lacking = any(state == "NO COMPLETE COPY" for state, _ in count)
    if lacking:
        print("save them: python3 llm-dlc/tools/raw_logs_until_itl.py save")
    return int(lacking)


def save() -> int:
    if artifacts.off():
        print("the archive is switched off here: nothing was saved", file=sys.stderr)
        return 1
    logs, (sizes, _), count, size = raw_logs(), held(), Counter(), 0
    with contextlib.closing(artifacts.Archive()) as archive:
        for key, (kind, name, path, session) in logs.items():
            if path.stat().st_size != sizes.get(key, 0) and \
                    (record := archive.capture_stream(path, key, kind, name, session=session, notes=MARK if kind == OUTPUT else None)):
                count[kind] += 1
                size += record["raw"]["bytes"]
    artifacts.kick()
    gather(logs)
    print(f"{count[LOG]} logs and {count[OUTPUT]} tool outputs sealed, {size / 1e6:.1f} MB. "
          "The upload runs in the background: check again in a few minutes")
    return 0


def gather(logs: dict[str, tuple]) -> None:
    """Link the helper logs that have no published record into one folder, by main session. VF-147 sends its reader there."""
    spot = artifacts.machines_own().parent / SPOT
    spot.mkdir(mode=0o700, parents=True, exist_ok=True)
    (spot / "README.md").write_text(README)
    for key, (_, _, path, session) in logs.items():
        if key.startswith("codex/") and session not in key and not (TRACES / codex_rollout.session_id(path) / "manifest.json").is_file():
            (spot / session).mkdir(exist_ok=True)
            with contextlib.suppress(FileExistsError):
                os.link(path, spot / session / path.name)


if __name__ == "__main__":
    command = {(): check, ("save",): save}.get(tuple(sys.argv[1:]))
    sys.exit(command() if command else __doc__)
