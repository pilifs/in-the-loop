"""Compare invented native records with the tool IDs that ITL's hooks assigned to the same work."""
import json
from pathlib import Path
import sys

code: Path  # The replay runner supplies the checkout being asked, including for --code.
sys.path.insert(0, str(code))  # noqa: F821
try:
    from engine.python import itl_events, itl_sessions
    from factory.clients import session_tools
    from factory.services import session_comparison
    WATCH = [session_tools, itl_sessions, itl_events, session_comparison]
    if hasattr(itl_sessions, "read_jsonl"):
        from core.engine.python import itl_claude, itl_codex, itl_jsonl, itl_session_types
        WATCH.extend([itl_claude, itl_codex, itl_jsonl, itl_session_types])
finally:
    sys.path.pop(0)


def history():
    # Real native rows contain private content. Only invented inputs are eligible here.
    return iter(())


def answer(given):
    if given.get("cut"):
        reader = session_comparison.READERS[given["client"]]
        return session_comparison.summarize(reader(given["session"], given["records"]), given["report"])
    if given.get("resume"):
        data = b"".join(json.dumps(row).encode() + b"\n" for row in given["records"])
        source = dict(stream="example/worktree-a/root", generation=1, policy="example/v1")

        def observe(raw, previous=None):
            return itl_sessions.read_jsonl(given["client"], given["session"], raw, previous=previous, **source)

        first = observe(data[:-1])
        last = observe(data, first)
        return dict(before=itl_sessions.compare(first.snapshot, given["report"])["counts"],
                    after=itl_sessions.compare(last.snapshot, given["report"]),
                    withoutHooks=itl_sessions.compare(last.snapshot)["counts"],
                    repeat=observe(data, last) == last, clean=observe(data) == last)
    read = {"claude": session_tools.claude, "codex": session_tools.codex}[given["client"]]
    return itl_sessions.compare(read(given["session"], given["records"]), given["report"])
