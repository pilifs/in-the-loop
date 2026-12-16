"""Turn one unsupported request into a reviewable input to the ordinary job queue.

Only a local checkout can produce this draft. No command is taken from a review,
and neither producing nor checking the draft submits, commits or runs a job.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tempfile

from . import ROOT, branch_result, capture, digest, encode, files, observation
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
    if not observation.ID.fullmatch(job["id"]):
        raise ValueError("not a loop test branch")
    wanted = draft(saved, row, original, job["id"][:15])
    actual = {k: v for k, v in job.items() if k not in ("$schema", "submitted")}
    if encode(actual) != encode(wanted):
        raise ValueError("job differs from the reviewed branch")


def test_step(git, job, result, refs):
    """Reconcile one isolated test and its complete log without running any part of it."""
    import evidence
    import layout

    key = job["id"]
    sources = {s["format"]: s for s in refs if s["disposition"] == "imported"}
    if not {"itl-job-result/v2", "verification-results-index/v1"} <= sources.keys():
        raise ValueError("branch needs a collected result and matching index")
    result_path = sources["itl-job-result/v2"]["locator"]
    fact = capture.project(job, result, {}, [])
    if len(result["steps"]) != 1:
        raise ValueError("branch has no single recorded test step")
    step, = result["steps"]
    spec, = job["steps"]
    if (step.get("cwd") != spec.get("cwd", ".") or step["network"].get("mode") != "none"
            or step["network"].get("enforced") is not True or result["outputs"]):
        raise ValueError("branch isolation or command context differs")
    log = step["log"]
    if set(spec["promises"]["tests"]) != {"min"}:
        raise ValueError("expected a test count measured from the log alone")
    if log["truncated"] is not False or not re.fullmatch(r"logs/[a-z0-9-]+\.log", log["path"]):
        raise ValueError("full branch log required")
    path = result_path.removesuffix("result.json") + log["path"]
    if layout.result_id_of(path) != (key, log["path"]):
        raise ValueError("unrelated branch log")
    raw = git.read_many([path]).get(path)
    if raw is None or digest(raw) != log["sha256"]:
        raise ValueError("branch log digest mismatch")
    base = Path.home() / ".cache/in-the-loop"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as folder:
        copy = Path(folder) / "log"
        copy.write_bytes(raw)
        tests = evidence.tests(spec["promises"]["tests"], Path(folder), copy)
    if step["status"] in ("passed", "failed") and encode(step.get("evidence")) != encode([tests]):
        raise ValueError("test count differs from the branch log")
    return sources, fact, path, raw, tests


def collect(git, saved, row, original, key):
    """Check the fresh occurrence without supplying a historical answer to a different request."""
    job, result, refs = recorded(git, key)
    check(job, saved, row, original)
    if not result:
        raise ValueError("no collected branch result in this tree")
    sources, fact, path, _, tests = test_step(git, job, result, refs)
    result_path = sources["itl-job-result/v2"]["locator"]
    step, = result["steps"]
    spec, = job["steps"]
    log = step["log"]
    return dict(schema=observation.SCHEMA, revision=git.sha, links=job["links"],
                embedded="embedded itl-job/v2" in sources,
                resultPath=result_path, logPath=path, receiptSha256=sources["itl-job-result/v2"]["sha256"],
                fact=fact, test=dict(executed=tests["executed"], skipped=tests["skipped"], failed=tests["failed"],
                                    errors=tests["errors"], source=tests["source"], unmet=bool(tests["unmet"]),
                                    minimum=spec["promises"]["tests"]["min"]),
                worker=dict(logSha256=log["sha256"], status=step["status"], exit=step["exitCode"],
                            network="none", fulfillment=result["fulfillment"]["state"],
                            overran=step["overranTimeout"], stoppedFor=step["stoppedFor"],
                            cpu=step["cpuSeconds"], peakBytes=step["peakMemoryBytes"]))


def from_git(revision, saved, row, original, key):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("supply the exact collector revision")
    packet = collect(capture.LocalTree(ROOT, revision), saved, row, original, key)
    observation.check(packet, saved, row)
    return packet


def run(args):
    if bool(args.result) != bool(args.rev or args.wait is not None) or args.result and not args.out:
        raise ValueError("return a branch with --result ID (--rev COMMIT or --wait SECONDS) --out FILE")
    if args.expect is not None:
        from . import scope_branch
        return scope_branch.run(args)
    if args.attempt is not None or args.question is not None or args.pick:
        raise ValueError("use --expect SHA256 with a signed question review")
    saved, row, original = selected(args.receipt, args.job)
    if args.check_job:
        job = json.loads(args.check_job.read_bytes())
        check(job, saved, row, original)
        print("Job matches the reviewed branch ·", job["id"])
        return 0
    if args.out.resolve().is_relative_to(ROOT):
        raise ValueError("write the draft outside the checkout, separate from the queue")
    if args.result:
        rev = branch_result.revision(args, lambda stamp: draft(saved, row, original, stamp))
        packet = from_git(rev, saved, row, original, args.result)
        sha = files.save(args.out, packet)
        print("Private branch observation · SHA-256", sha)
        observation.describe(packet, source=True)
        return 0
    job = draft(saved, row, original, datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    files.put(args.out, json.dumps(job, indent=2).encode() + b"\n")
    r = job["resources"]
    print(f"Draft only · {job['id']} · source {job['source']['revision']}")
    print(f"{r['cpus']:g} CPU · {r['memory']} estimated peak · {r['duration']} estimated duration · "
          f"{r['timeout']} stall threshold · network none · no output patch")
    print("Review the command and source before submitting through the job queue. Nothing was submitted.")
    return 0
