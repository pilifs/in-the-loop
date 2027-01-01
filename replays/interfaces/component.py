"""Read export declarations without executing sample code."""
from factory.services import interfaces

WATCH = [interfaces]


def history():
    return iter(())


def answer(given):
    return {name: interfaces.exports(source) for name, source in given.items()}
