"""An advance whose reply was lost, a repeat and an unconfirmed request."""
import sys

code: str
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.rules import campaign_restore
finally:
    sys.path.pop(0)

WATCH = [campaign_restore]


def history():
    return iter(())


def answer(given):
    return campaign_restore.reconcile(given["pending"], given["advances"])
