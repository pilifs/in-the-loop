"""Turn one unsupported request into a reviewable input to the ordinary job queue.

Only a local checkout can produce this draft. No command is taken from a review,
and neither producing nor checking the draft submits, commits or runs a job.
"""
from datetime import datetime, timezone
import json
import re

from . import ROOT, capture, digest, encode, files
from viewer_snapshot import job_history
from viewer_snapshot.snapshot_inventory import Audit


def selected(receipt, key):
    saved = json.loads(receipt.read_bytes())
    revision = saved["revision"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("branch requires a review with a pinned source")
    git = capture.LocalTree(ROOT, revision)
    history = capture.capture(git)
    report = files.reproduce(saved, history, digest(encode(history)))
    row = next((r for r in report["rows"] if r["id"] == key), None)
    if not row or not row["open"] or row["outcome"] != "intended" or report["summary"]["violations"]:
        raise ValueError("choose an intended changed worker request on a reproduced baseline")
    job, _, _ = recorded(git, key)
    source = row["evidence"]["sourceCommit"]
    if not source or capture.LocalTree(ROOT, source).sha != source:
        raise ValueError("branch needs the original source commit locally")
    return saved, row, job


def recorded(git, key):
    audit = Audit()
    for batch, refs in job_history.reconciled(git, audit, only={key}):
        if key in batch:
            return *batch[key], [audit.inputs[s] for s in refs[key]]
    raise ValueError("no unambiguous job at this revision")


def draft(saved, row, job, stamp):
    fact = row["evidence"]
    if (job["schema"] != "itl-job/v2" or job["purpose"] != "test" or job.get("workload", "generic") != "generic"
            or set(job) - {"$schema", "schema", "id", "title", "description", "purpose", "labels", "links",
                           "expected", "submitted", "requires", "resources", "steps", "outputs", "environment",
                           "source", "workload", "stopOnFailure"}
            or set(job.get("labels", {})) - {"kind", "capability"}
            or not {"cpus", "memory", "duration"} <= job["resources"].keys()
            or len(job["steps"]) != 1 or len(row["steps"]) != 1
            or job.get("environment", {}).get("network") == "fetch"
            or job["steps"][0].get("network", "none") != "none"):
        raise ValueError("only independent, single-step generic tests without external inputs can branch")
    step, = job["steps"]
    change, = row["steps"]
    if change["before"] == change["after"]:
        raise ValueError("the step already has its own lower limit")
    if "promises" in step:
        tests = step["promises"]["tests"]
        if set(tests) != {"min"} or tests["min"] < 1:
            raise ValueError("branch needs a simple test count from the step log")
    # Keep the exact script and source. Never apply its files to the current checkout,
    # inherit the old producer or supersede the historical job.
    seconds = float(row["after"]["timeout"])
    duration = f"{seconds}s"
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?s", duration):
        raise ValueError("timeout cannot be expressed as a job duration")
    links = dict(jobs=[row["id"]], loopReviews=[saved["reportSha256"]],
                 loopRequests=[row["candidateRequest"]], loopHistories=[saved["historySha256"]])
    intent = dict(schema="itl-job/v2", purpose="test", links=links, source=dict(revision=fact["sourceCommit"]),
                  resources=dict(job["resources"], timeout=duration),
                  environment=dict(job.get("environment", {}), network="none"),
                  steps=[dict(step, promises=step.get("promises", {"tests": {"min": 1}}))])
    for key in ("requires", "labels"):
        if job.get(key):
            intent[key] = job[key]
    effect = digest(encode(["loop-test-branch/v1", intent]))
    return dict(intent, id=f"{stamp}-loop-test-{effect[:20]}",
                title=("Test branch at " + duration + " · " + job["title"])[:200],
                description=f"Run the original test command of {row['id']} at its recorded source. "
                            f"Begin stall checks after {change['after']:g}s instead of {change['before']:g}s. "
                            "Check the worker's own progress and outcome on a fresh attempt with external networking "
                            "disabled. Collect the step log only. The historical job and its outputs remain intact.",
                expected="The worker records the proposed threshold and runs the promised tests successfully.")


def check(job, saved, row, original):
    if not re.fullmatch(r"\d{8}-\d{6}-loop-test-[a-f0-9]{20}", job["id"]):
        raise ValueError("not a loop test branch")
    wanted = draft(saved, row, original, job["id"][:15])
    actual = {k: v for k, v in job.items() if k not in ("$schema", "submitted")}
    if encode(actual) != encode(wanted):
        raise ValueError("job differs from the reviewed branch")


def run(args):
    saved, row, original = selected(args.receipt, args.job)
    if args.check_job:
        job = json.loads(args.check_job.read_bytes())
        check(job, saved, row, original)
        print("Job matches the reviewed branch ·", job["id"])
        return 0
    if args.out.resolve().is_relative_to(ROOT):
        raise ValueError("write the draft outside the checkout, separate from the queue")
    job = draft(saved, row, original, datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    files.put(args.out, json.dumps(job, indent=2).encode() + b"\n")
    r = job["resources"]
    print(f"Draft only · {job['id']} · source {job['source']['revision']}")
    print(f"{r['cpus']:g} CPU · {r['memory']} estimated peak · {r['duration']} estimated duration · "
          f"{r['timeout']} stall threshold · network none · no output patch")
    print("Review the command and source before submitting through the job queue. Nothing was submitted.")
    return 0
