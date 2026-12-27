"""Rehearse dependency deferral from invented local questions. No writer, Git or SQLite."""
from factory.landing import watcher_exceptions

WATCH = [watcher_exceptions]


def history():
    return iter(())


def answer(given):
    return watcher_exceptions.deferred(given["records"], given["repository"], given["parents"])
