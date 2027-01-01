"""Entry points for the proof-storage journal."""
import contextlib
import json
import sqlite3

from factory.base import decided
import storage
import storage_capacity


def register(sub, pipeline):
    parser = sub.add_parser("storage", help="resolve, inspect and review proof storage")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("init", help="bind the configured empty volume and journal")
    p = commands.add_parser("bind-copy", help="verify a drained copy and rebind allocations and trimmed job folders",
                            description="Compare both volumes, then bind the verified copy including its trimmed exports. "
                                        "Finish interrupted trims first. Retry an interrupted switch with the same paths.")
    p.add_argument("--from", dest="previous", required=True)
    p.add_argument("--copy", action="store_true", help="copy missing members under the drain lock before verifying all areas")
    p = commands.add_parser("scratch", help="allocate reviewable scratch")
    p.add_argument("--owner", required=True)
    p.add_argument("--purpose", required=True)
    p.add_argument("--case", required=True)
    p = commands.add_parser("explain")
    search = p.add_mutually_exclusive_group(required=True)
    for flag in ("key", "project", "job"):
        search.add_argument("--" + flag)
    p.add_argument("--pr")
    p = commands.add_parser("restore", help="restore an ordinary input by its published key")
    p.add_argument("key")
    for action in ("plan", "recover-leases", "reconcile", "drill"):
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
    access = storage.ORDINARY
    action = args.action

    def eligibility(row):
        if row["kind"] == "inputs":
            if not row["archive"]:
                return "durable input requires verified archive custody"
            storage.checked_archive(row["id"], row["archive"])
            return None
        if row["kind"] != "work":
            return "unknown producer"
        if config["keep_workdirs"] == "always":
            return "runner retains every work directory"
        attempt = pipeline.attempts.find(config["state_dir"], row["id"])
        if not attempt:
            return "unknown runner attempt"
        archive = pipeline.open_archive()
        try:
            occurrences = (attempt.record.get("capture") or {}).get("occurrences") or {}
            statuses = archive.occurrence_states(occurrences.values()) if archive and occurrences else {}
            if occurrences:
                missing = [key for key, oid in occurrences.items() if statuses.get(oid, {}).get("state") != "remote_verified"]
                if missing:
                    return "originals awaiting verified custody: " + ", ".join(sorted(missing))
            return pipeline.attempt_refusal(attempt, pipeline.collected_receipt(attempt.job),
                                            pipeline.staged_attempt(config["state_dir"], attempt.job), statuses)
        finally:
            if archive:
                archive.close()

    @contextlib.contextmanager
    def kept(**asked):
        """Yields what the step looks at. Its answer is kept with that, whether it was done or what held it."""
        looked = {"asked": asked}
        with decided.answering(pipeline.decision_folder(config["state_dir"]), "storage/" + action, args.allocation, looked,
                               no=storage.Held) as answer:
            yield looked
            answer["done"] = True

    try:
        if action == "init":
            result = router.initialize()
        elif action == "bind-copy":
            result = router.bind_copy(args.previous, copy=args.copy)
        elif action == "scratch":
            result = router.allocate("scratch", args.owner, args.purpose, args.case, access=access)
        elif action == "explain":
            result = router.explain(allocation=args.key, project=args.project, pr=args.pr, job=args.job, access=access)
            known = {item["key"] for item in result}
            for ref in storage.published_refs(pipeline.ROOT, access):
                if (ref["key"] in known or args.key and ref["key"] != args.key or args.project and ref["project"] != router.canonical(args.project)
                        or args.job and ref["producer"]["job"] != args.job or args.pr and str(ref.get("pr")) != args.pr):
                    continue
                import replay_storage
                replay_storage.verified_receipt(replay_storage.artifacts.Reader(), ref)
                # The durable map can associate another case with a generation already present here.
                # Project membership comes from Git; local availability always comes from this journal.
                local = router.explain(allocation=ref["key"], access=access)
                pins = ref.get("pins") or {}
                reference = {"project": ref["project"], "pr": str(ref.get("pr") or ""), "job": ref["producer"].get("job") or "",
                             "assessment": "", "task": ref.get("task", ""), "parent": pins.get("parent", ""), "landed": pins.get("fix", "")}
                item = {**ref, **(local[0] if local else {"owner": "resolver", "local": "absent", "next": "restore"}),
                        "archiveState": "verified"}
                if reference not in item.get("references", []):
                    item["references"] = [*item.get("references", []), reference]
                result.append(item)
            with router.reader() as db:
                paths = []
                for hit in result:
                    if hit["local"] in ("live", "quarantined"):
                        row = router.get(db, hit["key"], access)
                        paths.append(router.live(row) if hit["local"] == "live" else router.bin(row))
            if args.project:
                mirror = router.mirror(args.project)
                if mirror.is_dir():
                    paths.append(mirror)
            result = {"items": result, "occupancy": storage_capacity.footprint(paths, ownership=True)}
        elif action == "restore":
            import replay_storage
            ref = next((r for r in storage.published_refs(pipeline.ROOT, access) if r["key"] == args.key), None)
            if not ref:
                raise storage.Held("no accessible durable reference")
            result = {"key": args.key, "path": str(replay_storage.restore(router, ref, replay_storage.artifacts.Reader()))}
        elif action == "plan":
            plan = router.plan(eligibility, access=access)
            result = {"allocations": plan, "capacity": storage_capacity.accounting(router, plan)}
        elif action == "drill":
            import storage_drill
            result = storage_drill.run(router, pipeline.ROOT)
        elif action == "review":
            result = router.record_review(args.allocation, args.disposition, access)
        elif action == "release":
            with kept(generation=args.generation) as seen:
                result = router.release(args.allocation, args.generation, eligibility, access=access, seen=seen)
        elif action == "undo":
            result = router.undo(args.allocation, access)
        elif action == "reconcile":
            inventory = router.reconcile(pipeline.attempts.every(config["state_dir"])) or {}
            import replay_storage
            result = {**inventory, **replay_storage.reconcile_refs(router, storage.published_refs(pipeline.ROOT, access))}
        elif action == "recover-leases":
            result = router.reconcile_leases(lambda aid: pipeline.attempts.find(config["state_dir"], aid))
        elif action == "project-rename":
            result = router.rename_project(args.old, args.new)
        else:
            enabled = config.get("storage_purge") is True
            with kept(enabled=enabled) as seen:
                result = router.purge(args.allocation, enabled=enabled, eligible=eligibility, access=access, seen=seen)
        print(json.dumps(result if result is not None else {"completed": action}, indent=2))
    except (storage.Held, OSError, sqlite3.Error) as exc:
        print("storage held:", exc)
        return 1
    return 0
