"""The `sync.py hook` command."""
from __future__ import annotations

import sys
import json


def run(sync) -> None:
    """Stop and SessionEnd: send finished turns to Langfuse, and leave the repo alone. A transcript
    is kept on disk until a commit or a push records it, so nothing depends on this running. Codex's Stop hook
    gives the same payload (`transcript_path` is the session's rollout), and so does agent_client.py after a
    turn it ran."""
    try:
        payload = json.load(sys.stdin)
        if sync.langfuse_config() is None:  # before reading and redacting the whole transcript
            return
        transcript = sync.Path(payload["transcript_path"])
        if not transcript.exists():
            # A session that ended without writing a transcript (one opened and closed with no message, say)
            # has nothing to send, now or later: marking it would leave a warning nothing can clear.
            sync.log(f"langfuse: no transcript at {transcript}, nothing to send")
            return
        # Marked before anything is read, cleared once all was sent: a hook that fails, times out
        # or is killed leaves the mark, which `check` reports and `sync.py langfuse --all` acts on.
        sync.mark_hook_unsent(sync.sid_of(transcript), True)
        sync.hook_export(transcript, sync.Redactor())
        sync.mark_hook_unsent(sync.sid_of(transcript), False)
    except OSError as e:  # Langfuse down: those turns are retried next time
        sync.log(f"langfuse export deferred: {e}")
    except Exception:
        sync.log(sync.traceback.format_exc())
