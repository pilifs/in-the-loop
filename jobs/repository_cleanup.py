#!/usr/bin/env python3
"""Background maintenance of finished proof exports. Delete with job_copies_until_itl.

The existing collection events are the durable requests. Any receipt, archive,
publication or worker delay simply leaves an attempt for a subsequent pass.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import attempts
import job_copies_until_itl as copies
import pipeline
import storage

LIMIT = 3
STATUS = "repository-cleanup.json"
ERRORS = (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error, subprocess.SubprocessError)


def admitted(jobs):
    """Bind the canonical collected receipt back to these exact staged bytes, including after a rerun."""
    files = {}
    for job in jobs:
        folder = pipeline.layout.find_result(pipeline.ROOT, job["job"])
        if folder:
            files[job["job"]] = folder / "result.json"
    current = pipeline.admitted_receipts(files)
    for job in jobs:
        raw = current.get(job["job"])
        if not raw:
            continue
        receipt = json.loads(raw)
        allocation = receipt.get("storage") or {}
        if (receipt.get("id") == job["job"] and receipt.get("sourceCommit") == job["source"]
                and receipt.get("status") == job["status"] and (receipt.get("attempt") or {}).get("id") == job["id"]
                and allocation.get("generation") == job["generation"] and allocation.get("allocation") == job["id"]
                and (allocation.get("review") or {}).get("allocation") == job["review"]
                and (receipt.get("collected") or {}).get("staged") == storage.digest_file(Path(job["result"]))):
            yield job["id"]


def candidates(router, state, mode, target=None):
    jobs, reasons = copies.folders(router, state, target=target, automatic=True)
    if target and not jobs and not reasons:
        reasons["no live work allocation"] += 1
    ready = []
    known = set(admitted(jobs))
    for job in jobs:
        if job["id"] not in known:
            reasons["matching collected receipt is not admitted"] += 1
        elif not job["published"]:
            reasons["source is not on local origin/develop"] += 1
        else:
            ready.append(job)
    return ready, reasons


def trim_one(job, state, mode, keep):
    router = job["router"]
    inventory = Path(job["list"])
    if inventory.resolve() != inventory:
        raise storage.Held("review list path changed")
    digest = storage.digest_file(inventory)

    def authorize(selected):
        # The worker may have spent time reading a large export. Recheck under
        # the directory locks, immediately before making a durable plan.
        ready, why = candidates(router, state, mode, selected["id"])
        if not ready:
            raise storage.Held(next(iter(why)))
        if ready != [selected] or storage.digest_file(inventory) != digest:
            raise storage.Held("attempt or review changed during planning")
        if pipeline.repository_copy_mode() != mode or mode != "published":
            raise storage.Held("automatic trim disabled or mode changed")
        return {}

    return copies.trim(job, keep, authorize=authorize)


def run_pass(router, state, mode, *, target=None, generation=None, watch=False):
    """The same inspection drives a dry report, a fenced single attempt and the watching runner."""
    began = time.monotonic()
    ready, reasons = candidates(router, state, mode, target)
    result = {"at": attempts.now(), "mode": mode, "eligible": len(ready), "held": reasons,
              "oldestEligible": min((job["finished"] for job in ready), default=None), "trimmed": [], "errors": []}
    if target and ready:
        result["generation"] = ready[0]["generation"]
    if generation is not None and (not target or not ready or generation != ready[0]["generation"]):
        raise storage.Held(next(iter(reasons), "allocation generation changed"))
    if mode == "report":
        if generation is not None:
            raise storage.Held("report mode cannot trim")
        return result
    if mode != "published" or pipeline.repository_copy_mode() != mode:
        raise storage.Held("automatic trim disabled or mode changed")
    if target and generation is None:
        raise storage.Held("missing allocation generation")
    status = router.control / STATUS
    retry = {}
    if watch and status.is_file():
        retry = json.loads(status.read_bytes()).get("retryAfter", {})
    now = time.time()
    result["retryAfter"] = {j["id"]: retry[j["id"]] for j in ready if retry.get(j["id"], 0) > now}
    due = [j for j in ready if j["id"] not in result["retryAfter"]][:LIMIT]
    kept = copies.named(copies.ROOT) if due else {}
    for job in due:
        key = job["id"]
        try:
            if pipeline.repository_copy_mode() != mode:
                raise storage.Held("automatic trim disabled or mode changed")
            trimmed = trim_one(job, state, mode, kept.get(key, set()))
            result["trimmed"].append({"attempt": key, **trimmed})
        except ERRORS as exc:
            if target:
                raise
            result["errors"].append({"attempt": key, "why": str(exc)})
            result["retryAfter"][key] = time.time() + 300
    result["seconds"] = round(time.monotonic() - began, 3)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("report", help="explain eligibility without trimming").add_argument("attempt", nargs="?")
    trim = commands.add_parser("trim", help="trim only this attempt and generation in an enabled mode")
    trim.add_argument("attempt")
    trim.add_argument("generation")
    watch = commands.add_parser("watch", help="one bounded pass for the running pipeline")
    watch.add_argument("parent", type=int)
    watch.add_argument("code")
    watch.add_argument("state_dir", type=Path)
    watch.add_argument("mode")
    args = parser.parse_args(argv)
    watching = args.command == "watch"
    runner = pipeline.load_config(args)["runner"]
    router = storage.Router.from_runner(runner)
    if not router or runner["keep_workdirs"] == "always":
        raise storage.Held("no configured volume or explicit retention of all work directories")
    mode = pipeline.repository_copy_mode() if args.command != "report" else "report"
    state = runner["state_dir"]
    if watching:
        if os.getppid() != args.parent or args.mode != mode:
            return 0
        copies.follow(args.parent)
        record = pipeline.runner_record(state, args.parent)
        if (not record or record["code"]["digest"] != args.code or pipeline.code_digest() != args.code
                or not pipeline.code_committed() or pipeline.ROOT != copies.ROOT):
            raise storage.Held("runner or committed code changed")
    os.nice(10)
    subprocess.run(["ionice", "-c3", "-p", str(os.getpid())], check=True)
    with copies.exclusive(router.root / "work"):
        result = run_pass(router, state, mode, target=getattr(args, "attempt", None),
                          generation=getattr(args, "generation", None), watch=watching)
        if watching:
            attempts.write_durably(router.control / STATUS, result)
            if result["trimmed"] or result["errors"]:
                with (router.control / "repository-cleanup.jsonl").open("a") as history:
                    print(json.dumps(result), file=history)
        else:
            print(json.dumps(result, indent=2))
        return int(bool(result["errors"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ERRORS as error:
        sys.exit(f"repository cleanup held: {error}")
