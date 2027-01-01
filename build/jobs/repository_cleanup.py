#!/usr/bin/env python3
"""Background maintenance of finished proof exports. Delete with job_copies_until_itl.

The existing collection events are the durable requests. Any receipt, archive,
publication or worker delay simply leaves an attempt for a subsequent pass.
"""
from __future__ import annotations

import argparse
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
import repository_bundle
import repository_source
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


def candidates(router, state, mode, target=None, *, backup_cache=None):
    if mode == "protected":
        repository_source.require_clear(copies.ROOT)
    jobs, reasons = copies.folders(router, state, target=target, automatic=True,
                                  local_bundle=mode in ("local-bundle", "report-local"),
                                  backup_cache=backup_cache if mode == "protected" else None)
    if target and not jobs and not reasons:
        reasons["no live work allocation"] += 1
    ready = []
    known = set(admitted(jobs))
    for job in jobs:
        if job["id"] not in known:
            reasons["matching collected receipt is not admitted"] += 1
        else:
            ready.append(job)
    return ready, reasons


def trim_one(job, state, mode, keep, backup_cache, floor):
    router = job["router"]
    inventory = Path(job["list"])
    if inventory.resolve() != inventory:
        raise storage.Held("review list path changed")
    digest = storage.digest_file(inventory)

    def authorize(selected):
        # The worker may have spent time reading a large export. Recheck under
        # the directory locks, immediately before making a durable plan.
        ready, why = candidates(router, state, mode, selected["id"], backup_cache=backup_cache)
        if not ready:
            raise storage.Held(next(iter(why)))
        if ready != [selected] or storage.digest_file(inventory) != digest:
            raise storage.Held("attempt or review changed during planning")
        if mode == "protected":
            repository_source.require_clear(copies.ROOT)
        if pipeline.repository_copy_mode() != mode or mode not in pipeline.TRIM_MODES:
            raise storage.Held("automatic trim disabled or mode changed")

    bundle = copies.prepare_bundle(job, floor) if mode == "local-bundle" and not job["published"] else None
    return copies.trim(job, keep, authorize=authorize, bundle=bundle)


def bundle_report(router):
    """A retained or quarantined export may still need its source. Count without opening packs."""
    base = router.root / storage.EXPORT_BUNDLES
    bundles = {}
    if base.exists():
        for folder in repository_bundle.store(router.root).iterdir():
            if repository_bundle.COMMIT.fullmatch(folder.name):
                repository_bundle.private(folder, base.stat().st_dev, directory=True)
                bundles[folder.name] = repository_bundle.private(folder / repository_bundle.BUNDLE, base.stat().st_dev).st_size
    needed, unknown = set(), 0
    if bundles:
        with router.reader() as db:
            for row in db.execute("SELECT * FROM allocations WHERE kind='work' AND state!='purged' AND access='ordinary'"):
                try:
                    if row["state"] not in ("live", "quarantined"):
                        raise storage.Held("allocation in transition")
                    path = router.live(row) if row["state"] == "live" else router.bin(row)
                    router.check_inode(row, path)
                    note = copies.note_of(path)
                    if note.get("localBundle") and note["state"] != "restored":
                        needed.add(note["source"])
                except ERRORS:
                    unknown += 1
    return {"count": len(bundles), "bytes": sum(bundles.values()), "unknown": unknown,
            "unreferenced": None if unknown else len(bundles.keys() - needed)}


def run_pass(router, state, mode, *, target=None, generation=None, watch=False, floor=(0, 0)):
    """The same inspection drives a dry report, a fenced single attempt and the watching runner."""
    began = time.monotonic()
    backup_cache = {}
    ready, reasons = candidates(router, state, mode, target, backup_cache=backup_cache)
    result = {"at": attempts.now(), "mode": mode, "eligible": len(ready), "held": reasons,
              "backedUp": sum(bool(j.get("dailyBackup")) for j in ready),
              "needBundle": sum(j.get("ref") is None and not j["published"] for j in ready),
              "oldestCandidate": min((job["finished"] for job in ready), default=None), "trimmed": [], "errors": []}
    if target:
        with router.reader() as db:
            row = db.execute("SELECT generation FROM allocations WHERE id=? AND kind='work' AND access='ordinary' AND state='live'",
                             (target,)).fetchone()
        if row:
            result["generation"] = row[0]
    if generation is not None and (not target or not ready or generation != ready[0]["generation"]):
        raise storage.Held(next(iter(reasons), "allocation generation changed"))
    if mode in ("report", "report-local"):
        if generation is not None:
            raise storage.Held("report mode cannot trim")
        result["bundles"] = bundle_report(router)
        result["abandonedTrials"] = repository_bundle.abandoned(router)
        return result
    if mode not in pipeline.TRIM_MODES or pipeline.repository_copy_mode() != mode:
        raise storage.Held("automatic trim disabled or mode changed")
    if target and generation is None:
        raise storage.Held("missing allocation generation")
    result["removedTrials"] = repository_bundle.abandoned(router, remove=True)["count"]
    status = router.control / STATUS
    retry = {}
    if watch and status.is_file():
        retry = json.loads(status.read_bytes()).get("retryAfter", {})
    now = time.time()
    result["retryAfter"] = {j["id"]: retry[j["id"]] for j in ready if retry.get(j["id"], 0) > now}
    due = [j for j in ready if j["id"] not in result["retryAfter"]][:LIMIT]
    kept = None
    for job in due:
        key = job["id"]
        try:
            if pipeline.repository_copy_mode() != mode:
                raise storage.Held("automatic trim disabled or mode changed")
            if kept is None:
                kept = copies.named(copies.ROOT)
            trimmed = trim_one(job, state, mode, kept.get(key, set()), backup_cache, floor)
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
    report = commands.add_parser("report", help="explain eligibility without trimming")
    report.add_argument("attempt", nargs="?")
    report.add_argument("--local-bundle", action="store_true", help="include unpublished candidates without creating bundles")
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
    mode = pipeline.repository_copy_mode() if args.command != "report" else ("report-local" if args.local_bundle else "report")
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
                          generation=getattr(args, "generation", None), watch=watching,
                          floor=(runner["disk_floor"], runner["disk_inode_floor"]))
        if watching:
            attempts.write_durably(router.control / STATUS, result)
            if result["trimmed"] or result["errors"] or result.get("removedTrials"):
                with (router.control / "repository-cleanup.jsonl").open("a") as history:
                    print(json.dumps(result), file=history)
        else:
            print(json.dumps(result, indent=2))
        return int(bool(result["errors"]) or (args.command == "trim" and not result["trimmed"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ERRORS as error:
        sys.exit(f"repository cleanup held: {error}")
