"""Recover selected pre-review Java executions from a writer's committed receipts."""
from collections.abc import Iterable
import json
from pathlib import Path
import re
import subprocess

from claim_events import JavaGroup
from factory.landing.commit_writer import full_sha, path_scope
from factory_events import Java, digest, identity, job_events
from project_evidence import JobOutput
from records import layout
from factory.landing.writer_ledger import fact_document
from factory.landing import writer_outputs
from factory.base.places import scratch


def _require(ok):
    if not ok:
        raise ValueError("inconsistent collected execution")


def _recover(authority, landing, fact, root, group):
    """A collector can land before the worktree that registered the comparison."""
    repo, job, receipt = fact["repository"], fact["job"], fact["receipt"]
    revision = full_sha(fact["revision"])
    _require(re.fullmatch("[0-9a-f]{64}", receipt) and fact["aggregate"] == "job/" + job
             and fact["cause"] == receipt
             and fact["id"] == fact_document(repo, "JobReceiptObserved", "job/" + job, receipt, {})["id"]
             and landing["repository"] == repo and landing["state"] == "accepted"
             and landing["candidate"] == landing["after"] == revision)
    receipts = [layout.result_rel(job, shape) + "/result.json" for shape in ("flat", "shards")]
    changed = set(receipts).intersection(landing["evidence"]["changedPaths"])
    _require(changed)
    writer_outputs.materialize(authority, revision, receipts, root)
    output = JobOutput(root, job)
    _require(any((root / p).is_file() for p in changed))
    _require(digest(output.raw) == receipt and len(output.outputs) == len(output.receipt["outputs"])
             and all(digest((root / p).read_bytes()) == receipt for p in receipts if (root / p).exists()))
    source = full_sha(output.receipt["sourceCommit"])
    suffix = "/runs/" + job + "/execution.json"
    candidates = [p for p in output.outputs if p.startswith("verification/projects/") and p.endswith(suffix)]
    if not candidates:
        group.rows.extend(job_events.receipt_events(job, output.raw, root=root))
        return "no-execution"
    member, = path_scope(candidates)
    case = member.removesuffix(suffix)
    writer_outputs.materialize(authority, revision, [member, str(output.directory / "outputs" / member)], root)
    raw = output.output(member)
    execution = json.loads(raw)
    if (any(r["kind"] not in ("finite", "qualified-formal") for r in execution["rows"])
            or (execution.get("measurement") or {}).get("reused")):
        # A target or reused measurement needs additional receipt validation.
        group.rows.extend(job_events.receipt_events(job, output.raw, root=root))
        return "other-evidence"
    paths = [case + "/" + name for name in ("comparison.json", "plan.json", "plan-revisions", "routing.json",
                                              "routing-before.json", "routing-correction.json", "handoff.json")]
    writer_outputs.materialize(authority, source, paths, root)
    comparison = Java(root, root / case)
    route = comparison.plan["route"]["kind"]
    _require(isinstance(route, str) and route and comparison.force["planSha256"] == execution["planSha256"]
             and comparison.handoff_pin == execution["handoffSha256"])
    if route != "public-comparison":
        group.rows.extend(job_events.receipt_events(job, output.raw, root=root))
        return "unsupported-route"
    # The existing adapter checks the spec, work, comparison, revisions, claims and sides.
    comparison.register(group)
    comparison.execution(group, job)
    recorded, = [row for row in group.rows if row["kind"] == "ExecutionRecorded"]
    group.add("writer-execution/" + repo, fact["id"], "CollectedExecutionChecked",
              dict(job=job, revision=revision, sourceCommit=source, receipt=receipt, executionSha256=digest(raw)),
              identity("writer/" + repo, landing["id"]), identity("writer/" + repo, fact["id"]),
              identity(recorded["source"], recorded["key"]))
    return "checked"


def selection(jobs):
    _require(isinstance(jobs, Iterable) and not isinstance(jobs, (str, bytes)))
    selected = set()
    for job in jobs:
        _require(isinstance(job, str) and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", job))
        selected.add(job)
        _require(len(selected) <= 64)
    _require(selected)
    return selected


def observe(authority, records, history, jobs):
    """An explicit selection never imports an unrelated receipt or edits the working tree."""
    selected = selection(jobs)
    result = dict(receipts=0, checked=0, added=0, skipped=[], gaps=[])
    landings, found = {}, set()
    for record in records:
        p = record["payload"]
        if (p["kind"] == "CommitLanded" and isinstance(p.get("after"), str)
                and record["id"] == p["id"] and record["kind"] == p["kind"]):
            landings[p["after"]] = p
        if p["kind"] != "JobReceiptObserved" or not isinstance(p.get("job"), str) or p["job"] not in selected:
            continue
        found.add(p["job"])
        try:
            _require(p["repository"] == authority.baseline()["repository"]
                     and record["id"] == p["id"] and record["kind"] == p["kind"])
            group = JavaGroup(history)
            with scratch("execution-observer-") as tmp:
                landing = landings[p["revision"]]
                state = _recover(authority, landing, p, Path(tmp), group)
            # A receipt can establish a collection before any supported execution exists.
            collected, = [row for row in group.rows if row["kind"] == "JobCollected"]
            group.add("writer-collector/" + p["repository"], p["id"], "CollectedReceiptChecked",
                      dict(job=p["job"], revision=p["revision"], receipt=p["receipt"],
                           sourceCommit=collected["data"]["sourceCommit"]),
                      identity("writer/" + p["repository"], landing["id"]),
                      identity("writer/" + p["repository"], p["id"]),
                      identity(collected["source"], collected["key"]))
            result["added"] += len(group.flush())
            result["receipts"] += 1
            if state == "checked":
                result["checked"] += 1
            else:
                result["skipped"].append(dict(event=p["id"], reason=state))
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, StopIteration,
                RuntimeError, subprocess.SubprocessError):
            result["gaps"].append(dict(event=p["id"], reason="unconfirmed execution"))
    result["gaps"].extend(dict(job=j, reason="no writer receipt") for j in sorted(selected - found))
    return result
