"""Physical plan operations, separate from reusable claim and registration facts."""

from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "jobs"))
import job_attempt_events
from batch_observation import Invocation
import factory_launch
from itl_events import event, identity


SOURCE = "plan-attempts"


class Attempt:
    """One CLI request or direct revision. A missing outcome can mean interruption."""

    def __init__(self, root, operation):
        self.root = Path(root)
        self.history = factory_launch.destination(root)
        key = uuid.uuid4().hex
        self.invocation = Invocation(key, key, os.environ.get("ITL_EVENT_INVOCATION"))
        self.data = dict(attempt=key, operation=operation)
        self.result = None
        self.roster_error = None
        row = event(SOURCE, key, "PlanOperationAttempted", self.data,
                    occurred=datetime.now(timezone.utc).isoformat())
        job_attempt_events.send(self.history, [row], self.invocation)

    def roster_failed(self, exc):
        # A second check may reuse the same semantic plan fact. Only this
        # physical operation can report what happened to its own receipt.
        self.roster_error = factory_launch.roster_error(exc)

    def finish(self, outcome, directory=None, pin=None, revision=None):
        try:
            key = self.invocation.attempt
            data = dict(self.data, outcome=outcome, exit=2 if outcome in ("rejected", "failed") else 0)
            if self.roster_error:
                data["rosterError"] = self.roster_error
            if directory is not None:
                case = directory.relative_to(self.root).as_posix()
                data["caseSha256"] = sha256(case.encode()).hexdigest()
            if pin is not None:
                # Do not associate the outcome with bytes replaced during validation.
                if sha256((directory / "plan.json").read_bytes()).hexdigest() != pin:
                    raise ValueError("plan changed")
                data["planSha256"] = pin
            if revision is not None:
                data["revision"] = revision
            row = event(SOURCE, key + "/result", "PlanOperationFinished", data,
                        inputs=[identity(SOURCE, key)], occurred=datetime.now(timezone.utc).isoformat())
            job_attempt_events.send(self.history, [row], self.invocation)
        except Exception:
            print("ITL plan outcome gap. Observation unconfirmed.", file=sys.stderr)
