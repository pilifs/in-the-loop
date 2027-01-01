"""Compare invented native records with the tool IDs that ITL's hooks assigned to the same work."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from engine.python import itl_events, itl_sessions
    from factory.clients import session_tools
finally:
    sys.path.pop(0)

WATCH = [session_tools, itl_sessions, itl_events]


def history():
    # Real native rows contain private content. Only invented inputs are eligible here.
    return iter(())


def answer(given):
    read = {"claude": session_tools.claude, "codex": session_tools.codex}[given["client"]]
    return itl_sessions.compare(read(given["session"], given["records"]), given["report"])
