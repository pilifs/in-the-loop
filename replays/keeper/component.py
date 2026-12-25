"""What the keeper of jobs has to do: results to collect, jobs that need a runner, and builds that somebody has to make."""
from pathlib import Path

import admission_history
import batch
from factory.services import dark_jobs, dark_queue

WATCH = [dark_jobs, batch, admission_history]
OUTSIDE_GIT = True


def history():
    yield from dark_queue.recorded(Path(__file__).parents[2], "keeper")


def answer(given):
    return dark_jobs.due(**given)
