"""Opt-in job publication attempts. Never retry an uncertain write or run work here."""
from datetime import datetime, timezone
import json
import os
import sys

import job_events
import factory_launch
from itl_events import InvalidPayload, LaunchUnavailable, OccurrenceConflict, event, identity


def _id(row):
    return identity(row["source"], row["key"])


def _matches(stored, expected):
    # Offset and recording time belong to the store. All event fields,
    # including input order and JSON types (false versus 0), must match.
    def same(row):
        actual = stored.get(_id(row))
        if (not isinstance(actual, dict) or actual.get("id") != _id(row)
                or "stdout" in actual or not row.keys() <= actual.keys()):
            return False
        return json.dumps({k: actual[k] for k in row}, sort_keys=True) == json.dumps(row, sort_keys=True)
    return all(map(same, expected))


def _readback(history, rows, invocation):
    """Check the whole group in one bounded query, including either launch outcome."""
    request = rows[0]
    ambient = [v for v in (invocation.launcher_ref, os.environ.get("ITL_EVENT_INPUT")) if v]
    attributed = dict(request, inputs=list(dict.fromkeys(request["inputs"] + ambient)))
    gap = factory_launch.gap(_id(request))
    stored = history.lookup([_id(r) for r in rows] + [_id(gap)])
    if _matches(stored, [attributed, *rows[1:]]):
        return True
    # A definite launch refusal can leave the locally recorded group and
    # its LaunchUnconfirmed marker. The marker is essential to this check.
    if _matches(stored, [*rows, gap]):
        factory_launch.warn()
        return True
    return False


def send(history, rows, invocation):
    try:
        factory_launch.observe(history, rows, invocation=invocation.launcher_ref)
    except (InvalidPayload, OccurrenceConflict, LaunchUnavailable):
        raise
    except (OSError, ValueError, TypeError, KeyError):
        if not _readback(history, rows, invocation):
            raise


def before(root, invocation, *, job=None, resubmit=False, observation=None):
    """Record only validated intent. A later resolution owns the returned job."""
    if observation is None:
        source, kind = "job-attempts/direct", "JobSubmissionAttempted"
        data = dict(job=job["id"], operation="resubmit" if resubmit else "submit",
                    requestedSpec=job_events.spec_digest(job))
    else:
        source, kind = "job-attempts/batch", "BatchSubmissionAttempted"
        data = dict(batch=observation.batch, manifest=observation.manifest, rows=len(observation.requested))
    row = event(source, invocation.attempt, kind, dict(attempt=invocation.attempt, **data),
                occurred=datetime.now(timezone.utc).isoformat())
    if os.environ.get("ITL_EVENT_ATTEMPT_ROSTER"):
        try:
            from attempt_roster import record as save_attempt
            save_attempt(root, row)
        except Exception as exc:
            row["data"]["rosterError"] = factory_launch.roster_error(exc)
            print("ITL attempt roster gap. Independent record unconfirmed.", file=sys.stderr)
    try:
        send(job_events.destination(root), [row], invocation)
    except Exception:
        # The caller still uses this physical ID at completion. Never
        # attach an unconfirmed input even if the native job succeeds.
        print("ITL submission attempt gap. Observation unconfirmed.", file=sys.stderr)
        return None
    return _id(row)
