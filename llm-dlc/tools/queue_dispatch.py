"""Advance an assembled queue under its handover lock and poll the current queue from a run watcher."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import json
from pathlib import Path
import subprocess
import sys

import families
import proof_line
import queue_lock
import run_common


def advance(root: Path, finished: bool, *, begin, steps, merge_report, acknowledge=None, parked=None, resume_run=None, wait: float | None = None) -> dict:
    """`next`, and the report of all of it: when this process took over from a call that had landed the queue's own
    code (hand_over), what that call did comes first, and `handover` says which code became which. One `next` works
    at a time (handover_lock): a second one waits WAIT seconds at most (a look that only polls gives 0), then says
    who is at work, since when and for what, and has done nothing (`busy`)."""
    try:
        with begin(root, wait) as carried:
            report = steps(root, finished, carried, acknowledge=acknowledge, parked=parked, resume_run=resume_run)
    except queue_lock.Busy as busy:
        return {"busy": busy.holder or {}, "waited": round(busy.waited, 1),
                "next": f"another `next` is at work ({queue_lock.described(busy.holder)}): nothing was done here. "
                        f"What it lands and starts is in its own report; run `next` again when it has ended"}
    if carried:
        report = merge_report(carried["report"], report)
        report["handover"] = {"from": carried.get("from"), "to": carried["to"][-1], "times": len(carried["to"]),
                              "note": "a landing changed the queue's own code: the steps after it were taken by the landed code"}
    return report


def polls(data: dict) -> bool:
    """Whether a look of the queue has something to ask `next` for: an entry in the dispatcher's reach (a phase to
    land, to continue or to start), a brief whose round is out or whose return is due (the seal of a round and the
    brief's return are the queue's own steps, and after a round's last member has landed nothing of it is in the
    dispatcher's reach), or a park whose condition is met."""
    return (any(e.get("wholeBrief") for e in families.live(data)) or
            bool(proof_line.prefix(data["entries"], families.in_scope(data))) or bool(any(e.get("awaiting") and e.get("state") not in ("removed", "done") for e in data["entries"]))
            or any(families.park_met(data, row) for row in families.parks(data).values()))


_IN_PROCESS = ContextVar("queue_poll", default=None)


@contextmanager
def poll_with(dispatch):
    """Use the owning queue's services while it invokes a nested run command in this process."""
    token = _IN_PROCESS.set(dispatch)
    try:
        yield
    finally:
        _IN_PROCESS.reset(token)


def poll(root: Path):
    """Ask for one nonblocking dispatch from the current tools. A code handover can exec only its own process."""
    if (dispatch := _IN_PROCESS.get()) is not None:
        return dispatch(root)
    tool = root / "llm-dlc/tools/brief_queue.py"
    if not tool.is_file():
        tool = Path(__file__).with_name("brief_queue.py")
    call = subprocess.run([sys.executable, str(tool), "--root", str(root), "next", "--poll"], cwd=root,
                          capture_output=True, text=True)
    try:
        report = json.loads(call.stdout)
    except ValueError:
        raise run_common.Problem(f"could not poll the brief queue: {call.stderr.strip()[-400:]}") from None
    if not isinstance(report, dict) or call.returncode and not ("busy" in report or "refused" in report):
        raise run_common.Problem(f"queue poll failed with status {call.returncode}")
    return report
