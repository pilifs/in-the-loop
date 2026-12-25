"""Commit inputs to the per-session sync cache, with the exact rows that were visible."""
import trace_store

WATCH = [trace_store]


def history():
    # No durable record binds each session span to its then-current jj index.
    return iter(())


def answer(given):
    return {name: trace_store.session_commits(given["index"], **session)
            for name, session in given["sessions"].items()}
