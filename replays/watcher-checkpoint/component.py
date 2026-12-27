"""An invented observation of the simulated clock, without a writer or Git."""
from factory.services import watcher_checkpoint

WATCH = [watcher_checkpoint]


def history():
    return iter(())


def answer(given):
    return watcher_checkpoint.schedule(**given)
