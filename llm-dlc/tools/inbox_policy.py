"""A watcher decision on one assembly notification, independent of delivery or acknowledgement."""


def flagged(status, attention, conflicts):
    return status != "passed" or bool(attention) or bool(conflicts)
