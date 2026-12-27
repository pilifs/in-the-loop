"""Synthetic dispositions only. A live history belongs to the protected owner."""
from factory.services import session_redaction

WATCH = [session_redaction]


def history():
    return iter(())


def answer(given):
    return [session_redaction.refusal(**row) for row in given]
