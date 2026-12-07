"""The `sync.py hook-commit` command."""
from __future__ import annotations

from pathlib import Path
import traceback

import sys
import json


def run(*, Busy, HOOK_LOCK_WAIT, Operation, PLAIN_COMMIT, commit_summary, has_jj, hook_commit, jj_commits, log,
        session_trailers, sid_of) -> None:
    try:
        payload = json.load(sys.stdin)
        transcript = Path(payload["transcript_path"])
        if not PLAIN_COMMIT.search(payload.get("tool_input", {}).get("command", "")) or not has_jj():
            return
        at = jj_commits("@")[0]
        parents = jj_commits("parents(@)")
        if len(parents) != 1 or parents[0]["immutable"] or commit_summary(parents[0]["description"]) is None:
            return
        if any(s == sid_of(transcript) and sha for s, sha in session_trailers(parents[0]["description"])):
            return  # already recorded, for example by `sync.py commit`
        try:
            lock = Operation("hook-commit", wait=HOOK_LOCK_WAIT).__enter__()
        except Busy as e:
            log(f"hook-commit: {e} held the repository; the next sync records {parents[0]['change_id'][:12]}")
            return
        try:
            hook_commit(transcript, at, parents[0])
        finally:
            lock.__exit__(*sys.exc_info())
    except Exception:
        log(traceback.format_exc())
