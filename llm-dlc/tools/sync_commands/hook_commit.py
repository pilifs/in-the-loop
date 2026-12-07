"""The `sync.py hook-commit` command."""
from __future__ import annotations

import sys
import json


def run(sync) -> None:
    """PostToolUse on Bash: a commit made without `sync.py commit` gets the same treatment, so it
    carries this session's trailer and its manifest whichever way it was made. It reopens the new
    commit as @, syncs into it exactly as `sync.py commit` does, and returns to the working copy."""
    try:
        payload = json.load(sys.stdin)
        transcript = sync.Path(payload["transcript_path"])
        if not sync.PLAIN_COMMIT.search(payload.get("tool_input", {}).get("command", "")) or not sync.has_jj():
            return
        at = sync.jj_commits("@")[0]
        parents = sync.jj_commits("parents(@)")
        if len(parents) != 1 or parents[0]["immutable"] or sync.commit_summary(parents[0]["description"]) is None:
            return
        if any(s == sync.sid_of(transcript) and sha for s, sha in sync.session_trailers(parents[0]["description"])):
            return  # already recorded, for example by `sync.py commit`
        try:
            lock = sync.Operation("hook-commit", wait=sync.HOOK_LOCK_WAIT).__enter__()
        except sync.Busy as e:
            sync.log(f"hook-commit: {e} held the repository; the next sync records {parents[0]['change_id'][:12]}")
            return
        try:
            sync.hook_commit(transcript, at, parents[0])
        finally:
            lock.__exit__(*sys.exc_info())
    except Exception:
        sync.log(sync.traceback.format_exc())
