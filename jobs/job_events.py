"""Optional observer for the common manifest submission path.

No event configuration or destination comes from the manifest. The caller can
also use observe_batch with its own Events instance after a successful submit.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import uuid

from batch_observation import Invocation, Observation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine/python'))
from itl_events import Events, event, identity


def configured():
    attempt = uuid.uuid4().hex
    return Observation(Invocation(os.environ.get("ITL_EVENT_REQUEST") or attempt, attempt,
                                  os.environ.get("ITL_EVENT_INVOCATION")))


def destination(root):
    cli = Path(os.environ["ITL_EVENT_CLI"])
    if not cli.is_absolute():
        raise ValueError("ITL_EVENT_CLI must be an absolute path")
    return Events(root, cli)


def inputs(inv):
    return list(dict.fromkeys(i for i in (inv.launcher_ref, os.environ.get("ITL_EVENT_INPUT")) if i))


def direct(root, job, disposition, work):
    """Both a new write and reuse are observations of a physical submission."""
    inv = configured().invocation
    source = "jobs/direct"
    data = dict(request=inv.request, attempt=inv.attempt, run=(job.get("submitted") or {}).get("run"),
                job=job["id"], needs=job.get("needs", []), supersedes=job.get("supersedes"), work=work)
    destination(root).append([
        event(source, inv.attempt, "JobSubmitted", data, inputs=inputs(inv),
              occurred=datetime.now(timezone.utc).isoformat()),
        event(source, inv.attempt + "/result", "JobResolved",
              dict(returned=dict(job=job["id"], work=work), file_action=disposition),
              inputs=[identity(source, inv.attempt)])])


def observe_batch(history, seen, jobs):
    if seen.map_action is None:
        raise ValueError("batch submission did not complete")
    inv = seen.invocation
    source = "jobs/batch"
    request = event(source, inv.attempt, "BatchSubmitted",
                    dict(request=inv.request, attempt=inv.attempt, batch=seen.batch, run=seen.declared_run,
                         manifest=seen.manifest, before=seen.before, after=seen.after, action=seen.map_action),
                    inputs=inputs(inv))
    rows = [request]
    needs = {job["batch"]["row"]: job.get("needs", []) for job in jobs}
    for result in seen.outcomes:
        rows.append(event(source, inv.attempt + "/" + result.row, "JobResolved",
                          dict(batch=seen.batch, requested=asdict(seen.requested[result.row]),
                               needs=needs[result.row], **asdict(result)),
                          inputs=[identity(source, inv.attempt)]))
    history.append(rows)

