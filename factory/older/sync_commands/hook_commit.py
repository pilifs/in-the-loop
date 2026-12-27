"""The `sync.py hook-commit` command."""
from __future__ import annotations

from sync_interfaces import Services

from contextlib import suppress
from pathlib import Path
import traceback

import sys
import json


def _transcript_path(payload: dict) -> Path | None:
    raw = payload.get("transcript_path") or payload.get("transcriptPath")
    if not raw:
        return None
    p = Path(raw)
    if p.name == "transcript.jsonl":
        full = p.with_name("transcript_full.jsonl")
        if full.is_file():
            return full
    return p


def _command_of(payload: dict) -> str:
    # Claude Code / Codex: {"tool_input": {"command": "..."}}
    if isinstance(payload.get("tool_input"), dict):
        return str(payload["tool_input"].get("command") or "")
    # Antigravity (agy): {"toolCall": {"name": "run_command", "args": {"CommandLine": "..."}}}
    call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    return str(args.get("CommandLine") or args.get("command") or "")


def _log(services: Services, text: str) -> None:
    """Tell the private log if it can be written. The commit is made either way, so a failure of the log is nobody's concern here."""
    with suppress(Exception):
        services.state.log(text)


def run(services: Services) -> None:
    is_agy, missed = False, []
    try:
        payload = json.load(sys.stdin)
        is_agy = isinstance(payload, dict) and ("hookEventName" in payload or "transcriptPath" in payload or "toolCall" in payload)
        transcript = _transcript_path(payload) if isinstance(payload, dict) else None
        if transcript is None or not services.state.PLAIN_COMMIT.search(_command_of(payload)) or not services.repo.has_jj():
            return
        at = services.repo.jj_commits("@")[0]
        parents = services.repo.jj_commits("parents(@)")
        if len(parents) != 1 or parents[0]["immutable"] or services.repo.commit_summary(parents[0]["description"]) is None:
            return
        if any(s == services.traces.sid_of(transcript) and sha for s, sha in services.repo.session_trailers(parents[0]["description"])):
            return  # already recorded, for example by `sync.py commit`
        from factory.landing.writer_workspace import configured
        if authority := configured(getattr(services.repo, "REPO", None)):
            from factory.landing.writer_commit import after_plain_commit
            after_plain_commit(services, authority, transcript, parents[0], at, missed)
            return
        try:
            lock = services.state.Operation("hook-commit", wait=services.state.HOOK_LOCK_WAIT).__enter__()
        except services.state.Busy as e:
            _log(services, f"hook-commit: {e} held the repository; the next sync records {parents[0]['change_id'][:12]}")
            return
        try:
            services.operations.hook_commit(transcript, at, parents[0])
        finally:
            lock.__exit__(*sys.exc_info())
    except Exception:
        _log(services, traceback.format_exc())
    finally:
        if is_agy:
            print("{}")
        elif missed:  # a hook's stderr is shown to nobody
            print(json.dumps({"systemMessage": missed[0], "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": missed[0]}}))
