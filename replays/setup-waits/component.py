"""Which jobs a setup waits for, from the marker and the queue at each look."""
from factory.briefs import queue_keeping

WATCH = [queue_keeping]


def history():
    # The marker is mutable. The queue at the time of that read is not recorded with it.
    return iter(())


def answer(given):
    decisions = []
    for look in given["looks"]:
        batch = queue_keeping.marked_batch(given["marker"], look["status"], look["leg"], look["generation"])
        decisions.append([batch and batch["batch"], queue_keeping.left(look["status"], batch=batch)])
    return decisions
