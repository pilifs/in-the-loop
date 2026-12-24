"""Which jobs the runner starts next and where every other job stands, as it saved each of its passes."""
from pathlib import Path

import admission_look
from factory.services import dark_jobs, dark_queue
import scheduling
import setup_permits

WATCH = [dark_jobs, scheduling, setup_permits, admission_look]
OUTSIDE_GIT = True


def history():
    yield from dark_queue.recorded(Path(__file__).parents[2], "starts")


def answer(given):
    return dark_jobs.answer(**given)
