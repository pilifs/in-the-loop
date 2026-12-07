"""The `sync.py hook` command."""
from __future__ import annotations

from sync_interfaces import Services

from pathlib import Path
import traceback

import sys
import json


def run(services: Services) -> None:
    try:
        payload = json.load(sys.stdin)
        if services.traces.langfuse_config() is None:  # before reading and redacting the whole transcript
            return
        transcript = Path(payload["transcript_path"])
        if not transcript.exists():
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
