"""Logical withdrawal scope without a live graph, journal or credential."""
from types import SimpleNamespace

from factory.services import session_release


WATCH = [session_release]


def history():
    return iter(())  # Never import private control-plane evidence.


def answer(given):
    members = [SimpleNamespace(original=source[0], aliases=(source[0],), sources=source, item=SimpleNamespace(key=target))
               for source, target in given["representations"]]
    return [sorted(session_release.affected(members, [key])) for key in given["withdrawals"]]
