"""Which jobs the runner starts next and where every other job stands, as it saved each of its passes."""
from pathlib import Path

import admission_look
from factory.services import dark_jobs, dark_queue
import scheduling
import setup_permits

WATCH = [dark_jobs, scheduling, setup_permits, admission_look]
OUTSIDE_GIT = True


def runner_root(root):
    from pipeline import repo_store

    # The decision journal is shared across jj workspaces. Attempts are local to
    # the runner at the checkout containing that journal, even for a private replay.
    store = repo_store(root)
    if store is not None:
        if store.name != "repo" or store.parent.name != ".jj":
            raise ValueError("cannot locate the runner checkout for this journal")
        root = store.parent.parent
    if not (root / "verification/.state/attempts").is_dir():
        raise FileNotFoundError("job start replay needs the runner's attempt history")
    return root


def history():
    yield from dark_queue.recorded(runner_root(Path(__file__).resolve().parents[2]), "starts")


def answer(given):
    return dark_jobs.answer(**given)
