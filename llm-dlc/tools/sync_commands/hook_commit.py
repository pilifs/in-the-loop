"""The `sync.py hook-commit` command."""
from __future__ import annotations

from sync_interfaces import Services

from pathlib import Path
import traceback

import sys
import json


def run(services: Services) -> None:
    try:
        payload = json.load(sys.stdin)
        transcript = Path(payload["transcript_path"])
        if not services.state.PLAIN_COMMIT.search(payload.get("tool_input", {}).get("command", "")) or not services.repo.has_jj():
            return
        at = services.repo.jj_commits("@")[0]
        parents = services.repo.jj_commits("parents(@)")
        if len(parents) != 1 or parents[0]["immutable"] or services.repo.commit_summary(parents[0]["description"]) is None:
            return
        if any(s == services.traces.sid_of(transcript) and sha for s, sha in services.repo.session_trailers(parents[0]["description"])):
            return  # already recorded, for example by `sync.py commit`
        try:
            lock = services.state.Operation("hook-commit", wait=services.state.HOOK_LOCK_WAIT).__enter__()
        except services.state.Busy as e:
            services.state.log(f"hook-commit: {e} held the repository; the next sync records {parents[0]['change_id'][:12]}")
            return
        try:
            services.operations.hook_commit(transcript, at, parents[0])
        finally:
            lock.__exit__(*sys.exc_info())
    except Exception:
        services.state.log(traceback.format_exc())
