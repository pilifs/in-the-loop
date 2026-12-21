"""Bounded observations about refused work. Only the runner decides what runs."""
import hashlib
import json
import os
import re
import sys

INPUT_ERRORS = ("reader-inventory", "changed-input", "missing-input")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def reason(state, why):
    if state == "held":
        return "reader-level"
    for prefix, code in (("missing registered project input:", "missing-input"),
                         ("unrecognized registered project input:", "reader-inventory"),
                         ("changed registered project input:", "changed-input")):
        if why.startswith(prefix):
            return code
    return "invalid-job"


def decision(job, source, runner, state, why):
    return dict(state=state, why=why, sourceCommit=source, spec=_digest(job), runner=runner,
                reason=reason(state, why))


def matches(record, job, source):
    return (isinstance(record, dict)
            and record.get("sourceCommit") == source and record.get("spec") == _digest(job))


def last(state, code_digest):
    """Only immutable project input errors survive exit, until a code or runner change."""
    try:
        doc = json.loads((state / "last-admission.json").read_bytes())
        runner = doc["runner"]
        if isinstance(doc["jobs"], dict) and runner and runner == code_digest():
            return {name: {k: row[k] for k in ("state", "why", "runner", "sourceCommit", "spec", "reason")}
                    for name, row in doc["jobs"].items()
                    if isinstance(row, dict) and row.get("runner") == runner and row.get("state") == "invalid"
                    and isinstance(row.get("why"), str) and row.get("reason") in INPUT_ERRORS
                    and reason("invalid", row["why"]) == row["reason"]}
    except (KeyError, TypeError, ValueError, OSError):
        pass
    return {}


def observation(name, item):
    """The event identity excludes raw diagnostics, local paths, PIDs and poll time."""
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}", name)
            or not re.fullmatch("[0-9a-f]{40}", item["sourceCommit"])
            or not all(re.fullmatch("[0-9a-f]{64}", item[k]) for k in ("runner", "spec"))
            or item["state"] not in ("held", "invalid")
            or item["reason"] not in ("reader-level", "missing-input", "reader-inventory",
                                      "changed-input", "invalid-job")
            or (item["state"] == "held") != (item["reason"] == "reader-level")):
        raise ValueError("invalid admission refusal")
    data = dict(job=name, **{k: item[k] for k in ("state", "sourceCommit", "spec", "runner", "reason")})
    return _digest(data), data


def observe(root, refused, sent):
    if not refused or not os.environ.get("ITL_EVENT_CLI") or os.environ.get("ITL_EVENT_INVOCATION"):
        return True
    try:
        import job_events
        rows = []
        for name, item in refused.items():
            try:
                key, data = observation(name, item)
            except (ValueError, TypeError, KeyError):
                print("ITL admission history gap (invalid identity)", file=sys.stderr)
                continue
            if key not in sent:
                rows.append(job_events.event("runner-admission/" + name, key, "JobAdmissionRefused", data))
        if rows:
            job_events.destination(root).append_batches(rows)
            sent.update(row["key"] for row in rows)
        return True
    except Exception as exc:
        print(f"ITL admission history gap ({type(exc).__name__})", file=sys.stderr)
        return False
