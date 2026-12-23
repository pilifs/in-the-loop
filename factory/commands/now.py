"""The first question of any session."""
from ..run import Answer, command


@command("now", replaces=["brief_queue.py status", "pipeline.py status", "sync.py writer upcoming"])
def now():
    """What is running, what waits, and what needs somebody."""
    from . import changes, jobs, queue, runs
    briefs, work, landed = queue.view(), jobs.view(), changes.line()
    parts = [("Queue", queue.said(briefs, short=True)), ("Runs", runs.at_work(runs.known())),
             ("Jobs", jobs.said(work, groups=3)), ("Changes", changes.said_line(landed))]
    lines = [line for _, said in parts for line in said if line.startswith("needs a person")]
    for title, said in parts:
        rest = [line for line in said if not line.startswith("needs a person")]
        lines += [f"{title if i == 0 else '':8} {line}" for i, line in enumerate(rest)]
    return Answer(lines, {"queue": briefs, "jobs": jobs.open_jobs(work), "line": landed})
