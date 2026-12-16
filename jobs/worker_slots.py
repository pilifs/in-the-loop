"""The local runner's worker-count gate, shared with the offline reader."""
import re

SCHEMA = "itl-worker-slots/v1"


def room(occupied, workers, early=False):
    """Early setup leaves the last slot available to foreground work."""
    return occupied + int(early) < workers


def assignment(instance, sequence, active, early):
    """Called under the runner lock before its exclusive claim. No other job names."""
    return dict(schema=SCHEMA, instance=instance, sequence=sequence, active=sorted(active), early=early)


def checked(record):
    instance, number = record["instance"], record["sequence"]
    active, early = record["active"], record["early"]
    if (record["schema"] != SCHEMA or not re.fullmatch("[0-9a-f]{32}", instance)
            or type(number) is not int or number < 1 or type(early) is not bool
            or not isinstance(active, list) or any(type(i) is not int or not 1 <= i < number for i in active)
            or active != sorted(set(active))):
        raise ValueError("invalid worker assignment")
    return assignment(instance, number, active, early)
