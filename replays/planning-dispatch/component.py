"""Which limits or missing evidence explain a shortage in a signed window?"""
from factory.rules import planning_dispatch

WATCH = [planning_dispatch]


def history():
    return iter(())  # The joint reader only runs in a disposable journal.


def answer(given):
    return planning_dispatch.shortage(**given)
