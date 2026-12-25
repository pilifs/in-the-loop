"""What the uploader can decide between passes, without taking a lock or waiting."""
import artifacts

WATCH = [artifacts]


def history():
    # The archive retains outcomes, not snapshots of the queue and loaded code at every wait.
    return iter(())


def answer(given):
    return {name: (artifacts.handover_due(**data) if "installed" in data else artifacts.drain_wait(**data))
            for name, data in given.items()}
