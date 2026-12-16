"""Project both historical runner identities and the scheduler that made each decision."""
from . import runner_inventory


SCHEDULER = "jobs/scheduling.py"


def project(inventory):
    if inventory is None or SCHEDULER not in inventory.files:
        return dict(scheduler=None, digests=[])
    return dict(scheduler=inventory.files[SCHEDULER], digests=inventory.digests)


def read_many(tree, commits):
    keys = dict.fromkeys(c for c in commits if isinstance(c, str))
    inventories = runner_inventory.read(tree, keys, sources=(SCHEDULER,))
    return {key: project(inventories.get(key)) for key in keys}


def read(tree, commit):
    if not isinstance(commit, str):
        return project(None)
    return read_many(tree, [commit])[commit]
