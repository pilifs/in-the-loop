"""Operator and worker entry points for the proof-storage journal."""
import json
import sqlite3

import storage


def register(sub, pipeline):
    parser = sub.add_parser("storage", help="resolve, inspect and review proof storage")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("init", help="bind the configured empty volume and journal")
    p = commands.add_parser("scratch", help="allocate reviewable scratch")
    p.add_argument("--owner", required=True)
    p.add_argument("--purpose", required=True)
    p.add_argument("--case", required=True)
    p = commands.add_parser("explain")
    search = p.add_mutually_exclusive_group(required=True)
    for flag in ("key", "project", "job"):
        search.add_argument("--" + flag)
    p.add_argument("--pr")
    for action in ("plan", "recover-leases"):
        commands.add_parser(action)
    p = commands.add_parser("review")
    p.add_argument("allocation")
    p.add_argument("--disposition", required=True)
    for action in ("release", "undo", "purge"):
        p = commands.add_parser(action)
        p.add_argument("allocation")
        if action == "release":
            p.add_argument("--generation", required=True)
    p = commands.add_parser("project-rename")
    p.add_argument("old")
    p.add_argument("new")
    parser.set_defaults(func=lambda args: run(args, pipeline()))


def run(args, pipeline):
    config = pipeline.load_config()["runner"]
    router = storage.Router.from_runner(config)
    if router is None:
        print("Set runner.data_root and runner.storage_journal in machine configuration.")
        return 1
    worker = pipeline.batch.assembly_records.worker(pipeline.ROOT)
    access = storage.worker_access(worker)
    action = args.action

    def eligibility(row):
        if row["kind"] != "work":
            return "durable input requires verified archive custody"
        attempt = pipeline.attempts.find(config["state_dir"], row["id"])
        if not attempt:
            return "unknown runner attempt"
        archive = pipeline.open_archive()
        try:
            occurrences = (attempt.record.get("capture") or {}).get("occurrences") or {}
            statuses = archive.occurrence_states(occurrences.values()) if archive and occurrences else {}
            return pipeline.attempt_refusal(attempt, pipeline.collected_receipt(attempt.job),
                                            pipeline.staged_attempt(config["state_dir"], attempt.job), statuses)
        finally:
            if archive:
                archive.close()

    try:
        if worker and action not in ("scratch", "explain"):
            raise storage.Held("operator action unavailable in a project worker view")
        if action == "init":
            result = router.initialize()
        elif action == "scratch":
            result = router.allocate("scratch", args.owner, args.purpose, args.case, access=access)
        elif action == "explain":
            result = router.explain(allocation=args.key, project=args.project, pr=args.pr, job=args.job, access=access)
        elif action == "plan":
            result = router.plan(eligibility, access=access)
        elif action == "review":
            result = router.record_review(args.allocation, args.disposition, access)
        elif action == "release":
            result = router.release(args.allocation, args.generation, eligibility, access=access)
        elif action == "undo":
            result = router.undo(args.allocation, access)
        elif action == "recover-leases":
            result = router.reconcile_leases(lambda aid: pipeline.attempts.find(config["state_dir"], aid))
        elif action == "project-rename":
            result = router.rename_project(args.old, args.new)
        else:
            result = router.purge(args.allocation, enabled=config.get("storage_purge") is True, eligible=eligibility, access=access)
        print(json.dumps(result if result is not None else {"completed": action}, indent=2))
    except (storage.Held, OSError, sqlite3.Error) as exc:
        print("storage held:", exc)
        return 1
    return 0
