"""The local runner's worker-count gate."""
SCHEMA = "itl-worker-slots/v1"


def room(occupied, workers, early=False):
    """Early setup leaves the last slot available to foreground work."""
    return occupied + int(early) < workers


def assignment(instance, sequence, active, early):
    """Called under the runner lock before its exclusive claim. No other job names."""
    return dict(schema=SCHEMA, instance=instance, sequence=sequence, active=sorted(active), early=early)
