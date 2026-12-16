"""Locate a committed receipt for one already authorized request. Never read a staged result."""
import json
import os
import re
import sys
import time
from types import SimpleNamespace

from . import ROOT, capture, encode, observation


def _at(head, job, expected, layout):
    """Inspect the two standard locations only. Look through later changes to unrelated jobs."""
    if not re.fullmatch("[0-9a-f]{40}", head):
        raise ValueError("expected a committed queue revision")
    tree = capture.LocalTree(ROOT, head)
    if tree.sha != head:
        raise ValueError("queue head differs from the pinned commit")
    specs = [layout.job_rel(job, mode) for mode in ("flat", "shards")]
    results = [layout.result_rel(job, mode) + "/result.json" for mode in ("flat", "shards")]
    paths = tree.regular_paths(specs + results)
    records = tree.read_many(sorted(paths))
    declared = False
    for path in specs:
        if path in records:
            job_data = json.loads(records[path])
            if encode({k: v for k, v in job_data.items() if k not in ("$schema", "submitted")}) != encode(expected):
                raise ValueError("committed job differs from the reviewed branch")
            declared = True
    found = [path for path in results if path in records]
    if not found:
        return declared, None
    if len(found) != 1:
        raise ValueError("ambiguous branch receipt layout")
    path, = found
    # The packet names the revision that wrote the receipt. This makes the same
    # collection reproducible as the head advances or the waiter is restarted.
    revision = tree._git_text("--literal-pathspecs", "log", "-1", "--format=%H", head, "--", path).strip()
    if (not re.fullmatch("[0-9a-f]{40}", revision)
            or capture.LocalTree(ROOT, revision).read_many([path]).get(path) != records[path]):
        raise ValueError("cannot bind the collected receipt to a commit")
    return declared, (revision, records[path])


def _committed(pipeline, job, expected):
    heads = [pipeline.canonical_result_tip(), pipeline.records.head(ROOT)]
    declared, candidate = False, None
    for head in dict.fromkeys(heads):
        if not head:
            continue
        known, result = _at(head, job, expected, pipeline.layout)
        declared |= known
        if result:
            if candidate and candidate[1] != result[1]:
                raise ValueError("conflicting branch receipts in the writer and checkout")
            candidate = candidate or result
    if candidate:
        return candidate[0]
    if not declared:
        raise ValueError("no matching job committed here or on the writer line")
    return None


def _wait(pipeline, job, expected, seconds):
    deadline = time.monotonic() + seconds
    notified = False
    previous = None
    while True:
        if revision := _committed(pipeline, job, expected):
            return revision
        if time.monotonic() >= deadline:
            raise ValueError(f"no committed result for {job} within the wait, check jobs/pipeline.py status {job}")
        view = pipeline.view_of(SimpleNamespace(ids=[job]))
        rows = [row for row in view["jobs"] if row["id"] == job]
        if view["idle"] is None or len(rows) != 1:
            raise ValueError(f"cannot confirm the queue state for {job}")
        row, = rows
        state, result = row["state"], row["result"] or {}
        if state != previous:
            print("Waiting for committed result ·", job, "·", state, file=sys.stderr, flush=True)
            previous = state
        if result.get("problem") or state in ("held", "blocked", "unschedulable", "invalid", "uncommitted"):
            raise ValueError(f"branch cannot progress, check jobs/pipeline.py status {job}")
        # Match the pipeline's cross-workspace batch wait. A single advisory
        # timestamp can wake the keeper. Collection remains the keeper's job.
        if (not notified and state == "finished" and result.get("where") == "staged-elsewhere"
                and time.monotonic() < deadline and (store := pipeline.repo_store(ROOT))):
            notified = True
            try:
                (store / pipeline.COLLECT_THROUGH).touch()
            except OSError:
                pass
        time.sleep(max(0, min(10, deadline - time.monotonic())))


def revision(args, draft):
    if args.rev:
        return args.rev
    if not observation.ID.fullmatch(args.result) or args.wait < 0:
        raise ValueError("use a loop test ID and a nonnegative wait in seconds")
    expected = draft(args.result[:15])
    if expected["id"] != args.result:
        raise ValueError("job ID differs from the reviewed request")
    import pipeline
    if pipeline.ROOT.resolve() != ROOT:
        raise ValueError("branch and queue must use the same checkout")
    # The pipeline view reads Git as well as the pinned object reader.
    overrides = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}
    prior = {k: os.environ.get(k) for k in overrides}
    try:
        os.environ.update(overrides)
        return _wait(pipeline, args.result, expected, args.wait)
    finally:
        for name, value in prior.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
