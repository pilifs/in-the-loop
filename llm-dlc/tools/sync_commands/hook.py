"""The `sync.py hook` command."""
from __future__ import annotations

from sync_interfaces import Services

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


def run(services: Services) -> None:
    is_agy = False
    try:
        payload = json.load(sys.stdin)
        is_agy = isinstance(payload, dict) and ("hookEventName" in payload or "transcriptPath" in payload)
        from writer_workspace import configured
        authority = configured(getattr(getattr(services, "repo", None), "REPO", None))
        if authority and isinstance(payload, dict) and (observed := _transcript_path(payload)) and observed.exists():
            from capture_store import capture_session
            sid = services.traces.sid_of(observed)
            # Hooks identify the stream. The capture worker resolves its source through the provider registry.
            if services.traces.transcript_of(sid).resolve() == observed.resolve():
                capture_session(services, authority, sid)
        if services.traces.langfuse_config() is None:  # before reading and redacting the whole transcript
            return
        transcript = _transcript_path(payload) if isinstance(payload, dict) else None
        if transcript is None or not transcript.exists():
            # A session that ended without writing a transcript (one opened and closed with no message, say)
            # has nothing to send, now or later: marking it would leave a warning nothing can clear.
            services.state.log(f"langfuse: no transcript at {transcript}, nothing to send")
            return
        # Marked before anything is read, cleared once all was sent: a hook that fails, times out
        # or is killed leaves the mark, which `check` reports and `sync.py langfuse --all` acts on.
        services.traces.mark_hook_unsent(services.traces.sid_of(transcript), True)
        services.operations.hook_export(transcript, services.state.Redactor())
        services.traces.mark_hook_unsent(services.traces.sid_of(transcript), False)
    except OSError as e:  # Langfuse down: those turns are retried next time
        services.state.log(f"langfuse export deferred: {e}")
    except Exception:
        services.state.log(traceback.format_exc())
    finally:
        if is_agy:
            print("{}")
