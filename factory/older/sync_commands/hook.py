"""The `sync.py hook` command: a turn or session has ended, so its log can be captured."""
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
        from factory.landing.writer_workspace import configured
        authority = configured(getattr(getattr(services, "repo", None), "REPO", None))
        if authority and isinstance(payload, dict) and (observed := _transcript_path(payload)) and observed.exists():
            from capture_store import request_capture
            sid = services.traces.sid_of(observed)
            # Hooks identify the stream. The capture worker resolves its source through the provider registry.
            if services.traces.transcript_of(sid).resolve() == observed.resolve():
                request_capture(authority, sid, observed)
    except Exception:
        services.state.log(traceback.format_exc())
    finally:
        if is_agy:
            print("{}")
