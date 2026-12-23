"""Session handover rule shared by the watcher and historical review."""
from __future__ import annotations


def handover_decision(setting: str, context: int | None, threshold: int, compacted: bool = False) -> tuple[str, str]:
    """Decide how a domain or review run should continue a session given the last measured context."""
    if setting == "off":
        return "nothing", "handover=off: nothing is measured"
    if compacted:
        return "nothing", "the session was compacted after its last model call"
    if context is None:
        return "nothing", "the session's context is unknown"
    limit = f"the {threshold:,}-token threshold at launch"
    if context < threshold:
        return "nothing", f"{context:,} tokens of context, under {limit}"
    near = f"{context:,} tokens of context, at or over {limit}"
    if setting == "new":
        return "new-session", f"{near}. The run starts a new session and this one is left as it is"
    return "compact-first", f"{near}. The queue requests compaction before the first text. The loop records the outcome"
