"""The local authority's submission, receipt and reconciliation commands."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from factory.base.problem import shown
from factory.landing.commit_writer import Authority, LINE, WriterError, full_sha
from factory.landing.writer_checks import Evidence
from sync_interfaces import Services


def attributed(services, candidate):
    """Colocation and activity trailers do not identify who produced a change."""
    r = services.repo.jj("log", "--no-graph", "-r", candidate, "-T", "change_id")
    if r.returncode:
        return None
    from factory.landing.writer_trace import makers
    sessions = makers(services.state.STATE, r.stdout.strip())
    return sessions[0] if len(sessions) == 1 else None


def check_owners(authority, expected, candidate, phase=None, returning=None):
    """A fresh submission key or a descendant commit must retain its private ancestors' owners."""
    from factory.landing.campaign_line import check
    from factory.landing.commit_writer import PREFIX

    revisions = authority.call("rev-list", candidate, "--not", expected).decode().splitlines()
    if not revisions:
        return
    check(authority, authority.mode(), expected, candidate, returning and returning.campaign)
    if (authority.root / ".jj").exists():
        from factory.landing.writer_workspace import jj

        # evolog follows both inputs to a squash and the predecessors of a
        # rebase. Do not include the original parents of these changes.
        history = jj(authority.root, "evolog", "--no-graph", "-r", f"{expected}..{candidate}",
                     "-T", 'commit.commit_id() ++ "\n"')
        revisions = sorted(set(revisions) | set(history.split()))
        if not phase:
            from factory.briefs import early_setup
            from factory.landing.writer_workspace import review_owner

            heads = jj(authority.root, "workspace", "list", "-T",
                       'name ++ " " ++ target.parents().map(|p| p.commit_id()).join(" ") ++ "\n"')
            for row in heads.splitlines():
                workspace, *parents = row.split()
                if set(parents).intersection(revisions) and (early_setup.is_workspace(workspace)
                                                            or review_owner(authority.root, workspace)):
                    raise WriterError("producer head is reserved for its watcher's scoped landing", reason="owner")
    oids = []
    for start in range(0, len(revisions), 200):
        patterns = [PREFIX + "candidates/" + rev + "/" for rev in revisions[start : start + 200]]
        oids.extend(authority.call("for-each-ref", "--format=%(objectname)", *patterns).decode().splitlines())
    seen = set()
    for oid in oids:
        if oid in seen:
            continue
        seen.add(oid)
        owner = authority.read(oid)[0].get("phase")
        if not owner:
            continue
        if (owner.get("earlySetup") or (phase or {}).get("earlySetup")) and owner != phase:
            raise WriterError("this preparation requires its original setup owner", reason="owner")
        if "domain" in owner and owner != phase:
            raise WriterError("this candidate contains reviewed work reserved for its watcher's queue landing", reason="owner")
        if not phase or ("domain" in phase and "domain" not in owner):
            raise WriterError("this candidate contains a proof phase that needs its watcher's scoped landing", reason="owner")


def submit(
    services,
    authority,
    submission,
    expected,
    candidate,
    *,
    attempt=None,
    paths=None,
    phase=None,
    producer_root=None,
    producer=None,
    fence=None,
    predecessor=None,
    selection=None,
    replaces=None,
    origin=None,
    integration=None,
    returning=None,
):
    candidate = full_sha(candidate)
    check = Evidence(authority, services, producer_root=producer_root)
    # A caller that lost its answer may only know the logical key. An explicitly supplied attempt still has
    # to match its frozen inputs, even if the submission already landed.
    if not attempt and (receipt := authority.receipt(submission)):
        return receipt
    with authority.record.asking(submission, candidate, expected):
        check_owners(authority, expected, candidate, phase, returning)
    request = authority.request(
        submission,
        expected,
        candidate,
        attempt=attempt,
        paths=paths,
        producer=producer or attributed(services, candidate),
        policy=check.policy(candidate),
        phase=phase,
        predecessor=predecessor,
        selection=selection,
        replaces=replaces,
        origin=origin,
        integration=integration,
    )
    def authorize(frozen):
        check_owners(authority, expected, candidate, phase, returning)
        return fence(frozen) if fence else None

    return authority.admit(request["attempt"], check.evaluate, fence=authorize, returning=returning)


def _log_serve(stream, scope, message):
    from datetime import datetime, timezone

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"{stamp} [{scope}] {message}", file=stream, flush=True)


def _prune_heads(writer, *, dry_run=False):
    """Being undescribed or stale is no evidence that a producer's edits are disposable."""
    from factory.landing.writer_workspace import UNOWNED_HEADS, jj, pinned_heads

    with writer.lock():
        tip = writer.ref(LINE)
        if not tip:
            raise WriterError("no canonical writer line is installed")
        eligible = f'({UNOWNED_HEADS}) & empty() & description(exact:"") ~ merges() ~ ::{tip}'
        heads = jj(writer.root, "log", "--no-graph", "-r", eligible, "-T", 'commit_id ++ "\\n"')
        cids = sorted(set(heads.splitlines()).difference(pinned_heads(writer)))
        if not dry_run:
            for i in range(0, len(cids), 100):
                batch = " | ".join(cids[i : i + 100])
                jj(writer.root, "abandon", f"({eligible}) & ({batch})")
            remaining = jj(writer.root, "log", "--no-graph", "-r", "visible_heads()", "-T", 'commit_id ++ "\\n"')
            cids = sorted(set(cids).difference(remaining.splitlines()))
    targets = [{"commit": cid, "kind": "empty-scratch", "description": ""} for cid in cids]
    return {"dryRun": bool(dry_run), "count": len(targets), "pruned": targets}


def offline_capture(services, writer, args):
    """Seal or verify one explicit worker checkpoint. Never expose native diagnostics on failure."""
    from capture_store import CaptureStore, capture_session
    from factory.clients import agent_client, offline_transcript

    if not agent_client.SESSION.fullmatch(args.session):
        raise WriterError("expected an offline session UUID")
    try:
        if args.verify:
            cut_id, sha = args.verify
            store = CaptureStore.producer(writer)
            restored = store.restore(args.session, sha, cut_id, return_plain=False)
            if not restored or restored[0].get("provider", {}).get("client") != args.client:
                raise WriterError("no matching private provider cut")
            cut = restored[0]
            return dict(session=args.session, cuts=[dict(cutId=cut_id, verified=True, **{
                k: cut[k] for k in ("sha256", "lines", "bytes", "sourceEnd", "stream", "provider")})])
        prefix = offline_transcript.provider_prefix(args.client, args.session, writer.root,
                                                    agent_client.state_dir(writer.root), args.cut)
        return capture_session(services, writer, args.session, prefix=prefix, register=False)
    except Exception as exc:
        # Parser errors, file names and database diagnostics can contain source values. Say only the words
        # that stand in the code.
        reason = shown(exc).get("reason")
        raise WriterError("offline capture could not verify the requested checkpoint or stored cut"
                          + (f" ({reason})" if reason else "")) from None


def run(services: Services, argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sync.py writer", description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    from factory.briefs import writer_upcoming
    writer_upcoming.configure(commands)
    init = commands.add_parser("init", help="install an explicitly selected checked integration baseline")
    init.add_argument("--base", required=True)
    init.add_argument("--repository")
    init.add_argument("--binding-index", help="pin a legacy session-to-digests index at this baseline")
    shadow = commands.add_parser(
        "shadow", help="compare a pinned baseline with receipt-based readers without running effects"
    )
    shadow.add_argument("--rev", required=True)
    shadow.add_argument("--base")
    site = commands.add_parser("site", help="read the visible site generation or a selected annotated release")
    site.add_argument("--rev")
    observations = commands.add_parser(
        "observe-operations", help="ingest typed client and queue observations with their provenance"
    )
    observations.add_argument("--client-outcomes", action="append", default=[])
    observations.add_argument("--since")
    observations.add_argument("--until")
    select = commands.add_parser("select-parent", help="qualify a member's selected canonical revision and generation")
    select.add_argument("--run", required=True)
    select.add_argument("--generation", required=True)
    select.add_argument("--rev", required=True)
    replace_brief = commands.add_parser("replace-brief", help="replace an unstarted brief generation explicitly")
    replace_brief.add_argument("--entry", required=True)
    replace_brief.add_argument("--source", required=True)
    replace_brief.add_argument("--expected-digest", required=True)
    land = commands.add_parser("land-candidate", help="merge and admit an unscoped producer from integration")
    land.add_argument("target", metavar="WORKSPACE|REV")
    land.add_argument("--message", "-m", action="append")
    land.add_argument("--pair-request", help="watcher only, consume an exact cleared fast-forward request")
    action = land.add_mutually_exclusive_group()
    action.add_argument("--dry-run", action="store_true",
                        help="merge and check without submitting or archiving logs, with advisory test marker checks")
    action.add_argument("--prepare-on-conflict", action="store_true",
                        help="land clean merges, keeping source conflicts in a separate watcher workspace for resolution")
    send = commands.add_parser("submit", help="pin and evaluate a committed candidate")
    send.add_argument("--submission", required=True)
    send.add_argument("--attempt")
    send.add_argument("--expected", required=True)
    send.add_argument("--rev", required=True)
    send.add_argument("--only", nargs="+")
    resume = commands.add_parser("resume", help="retry an immutable attempt after its blocker clears")
    resume.add_argument("attempt")
    receipt = commands.add_parser("receipt", help="read a logical submission's outcome")
    receipt.add_argument("submission")
    reconcile = commands.add_parser("reconcile", help="index admitted Git descriptors and schedule their deliveries")
    reconcile.add_argument("--from", dest="cursor", help="reconcile after this immutable journal descriptor")
    status = commands.add_parser("status")
    status.add_argument("--event")
    status.add_argument("--commit")
    status.add_argument("--command")
    status.add_argument("--submission")
    status.add_argument("--run")
    status.add_argument("--consumer")
    status.add_argument("--history", type=Path, help="rebuild consumer progress from a private ITL snapshot")
    status.add_argument("--at", metavar="HEAD", help="bound the available writer scans to this ITL revision in --history")
    status.add_argument("--cut", help="select one DeliveriesObserved event ID in --history")
    status.add_argument("--itl", help="absolute path of the trusted itl executable for --history")
    capture = commands.add_parser("capture", help="seal complete records of a known session or a private offline checkpoint")
    capture.add_argument("session")
    capture.add_argument("--pending", action="store_true", help="consume a pending or interrupted client hook")
    capture.add_argument("--client", choices=("opencode", "pi"),
                         help="explicit private offline capture, no hook, publication or provider launch")
    selection = capture.add_mutually_exclusive_group()
    selection.add_argument("--cut", type=int, help="one-based offline transcript checkpoint, default latest")
    selection.add_argument("--verify", nargs=2, metavar=("CUT_ID", "SHA256"),
                           help="verify a stored offline receipt without its original transcript")
    retry = commands.add_parser("retry")
    retry.add_argument("event")
    retry.add_argument("consumer")
    retry.add_argument("--include-leased", action="store_true", help="rescue a stranded lease when no delivery worker is active")
    gc = commands.add_parser("gc", help="retire obsolete private pins at a paused, verified backup")
    gc.add_argument("--dry-run", action="store_true")
    gc.add_argument("--keep-days", type=int, help="days since observing eligibility (default 7)")
    prune = commands.add_parser("prune-heads", help="abandon only unpinned empty, undescribed jj heads off the canonical line")
    prune.add_argument("--dry-run", action="store_true", help="list prunable heads without abandoning them")
    backlog = commands.add_parser("reconcile-backlog", help="retire operator work proven redundant by later receipts")
    backlog.add_argument("--dry-run", action="store_true", help="list superseded and unproven work without settling it")
    backlog.add_argument("--non-cases", action="store_true",
                         help="inspect supporting comparison triggers separately from operator backlog")
    backlog.add_argument("--approve-plan", metavar="SHA256",
                         help="operator approval of the exact --non-cases preview before applying")
    commands.add_parser("rebuild", help="rebuild read-only views from recorded facts without running effects")
    backup = commands.add_parser("backup", help="preserve the paused refs, command ledger and accepted cut bytes")
    backup.add_argument("--to", required=True)
    restore = commands.add_parser("restore", help="restore a verified paused boundary to an empty authority")
    restore.add_argument("--from", dest="source", required=True)
    rollback = commands.add_parser(
        "rollback", help="retire a paused pre-admission writer installation after verifying its backup"
    )
    rollback.add_argument("--backup", required=True)
    commands.add_parser("pause", help="fence admission and new effect leases")
    isolate = commands.add_parser("isolate", help="preview or install the line without a kept collection")
    isolate.add_argument("hold", help="number of a kept result")
    isolate.add_argument("--inventory", required=True, type=Path, help="watcher's private collection inventory")
    isolate.add_argument("--expected", required=True, help="exact current writer tip")
    isolate.add_argument("--base", required=True, help="exact origin/develop commit")
    isolate.add_argument("--collection", metavar="SHA", help="independently rebuilt first collection commit, required to apply")
    isolate.add_argument("--apply", metavar="SHA", help="install this exact preview while paused, keeping the old tip private")
    hand_over = commands.add_parser("hand-over", help="let itl carry out follow-up work after landings, or take it back",
                                    description="Both sides always decide and look. This says which one acts. Without WORK it means all.")
    hand_over.add_argument("work", nargs="*", metavar="WORK", help="uploads or numbers")
    hand_over.add_argument("--to", choices=("itl", "older"), required=True)
    resume_writer = commands.add_parser("activate", help="resume a compatible writer after reconciliation")
    resume_writer.add_argument("--version", type=int, default=1)
    from factory.landing import writer_effects

    work = commands.add_parser("work", help="execute eligible deliveries for one consumer")
    work.add_argument("consumer", choices=writer_effects.CONSUMERS)
    work.add_argument("--limit", type=int, default=1)
    serve = commands.add_parser("serve", help="run an independent consumer between watcher turns")
    serve.add_argument("consumer", choices=(*writer_effects.CONSUMERS, "maintenance"))
    serve.add_argument("--interval", type=float, default=15)
    serve.add_argument("--once", action="store_true")
    serve.add_argument("--handover", action="store_true", help="allow maintenance one checked restart attempt per admitted code version")
    from factory.landing import writer_maintenance
    verification = commands.add_parser("verification", help="inspect or delegate routine verification work",
        description="Verification is watcher-only by default. Shadow compares proposals. Execute delegates only named "
                    "operations for current owners. Watcher revokes all grants. Ordinary polling is independent.")
    verification.add_argument("mode", choices=("status", *writer_maintenance.MODES))
    verification.add_argument("--action", dest="operations", choices=writer_maintenance.ACTIONS, action="append", default=[],
                              help="in execute mode repeat for each operation authorized by the operator")
    poll = commands.add_parser("polling", help="inspect or explicitly configure cross-turn queue authority")
    poll.add_argument("mode", choices=["status", "armed", "watcher-only", "stopped"])
    poll.add_argument("--queue", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "status" and args.history is None:
            for option in ("at", "cut", "itl"):
                if getattr(args, option) is not None:
                    raise ValueError(f"--{option} requires --history")
        if args.action == "status" and args.history:
            if any(value is not None for value in (args.event, args.commit, args.command, args.submission, args.run)):
                raise ValueError("recorded progress supports only --consumer, --at and --cut filters")
            if args.itl is not None and not Path(args.itl).is_absolute():
                raise ValueError("use an absolute path to itl")
            from factory_events import Events
            from writer_events import read_progress

            history = Events(executable="itl" if args.itl is None else args.itl)
            view = read_progress(history, args.consumer, offline=args.history, at=args.at, cut=args.cut)
            print(json.dumps(view, sort_keys=True))
            return 0
        writer = Authority(services.repo.REPO)
        if args.action == "upcoming":
            return writer_upcoming.run(writer, args)
        if args.action == "observe-operations":
            import operation_events
            from factory.briefs import writer_attention
            from factory.briefs import queue_state

            clients = [json.loads(Path(file).read_bytes()) for file in args.client_outcomes]
            result = writer_attention.record_interventions(
                writer,
                operation_events.report(
                    queue_state.journal_rows(queue_state.watcher_root(writer.root)), clients, args.since, args.until
                ),
            )
        elif args.action == "site":
            import writer_projections

            result = writer_projections.visible_site(writer, args.rev)
        elif args.action == "shadow":
            from factory.landing import writer_shadow
            from factory.briefs import queue_state

            result = writer_shadow.inventory(
                services, args.rev, args.base, queue_root=queue_state.watcher_root(writer.root)
            )
        elif args.action == "select-parent":
            from factory.briefs import writer_runs

            result = writer_runs.select_parent(services, writer, args.run, args.generation, full_sha(args.rev))
        elif args.action == "replace-brief":
            from factory.briefs import writer_runs

            if not services.state.person_at_terminal():
                raise WriterError("replacing approved brief instructions requires the operator at their terminal")
            result = writer_runs.replace_brief(
                writer, writer.root, args.entry, Path(args.source).expanduser(), args.expected_digest
            )
        elif args.action == "init":
            from factory.services import writer_migration

            result = writer_migration.install(
                services, writer, full_sha(args.base), args.repository, args.binding_index
            )
        elif args.action in ("submit", "resume", "land-candidate"):
            from factory.landing import landing
            from factory.briefs import queue_state
            from factory.landing.writer_workspace import private_phase, refresh

            integration = queue_state.watcher_root(writer.root).resolve() == writer.root.resolve()
            if not integration and private_phase(writer.root):
                raise WriterError("a private phase submits through its watcher's scoped landing")
            # A receipt can short-circuit the request before admission takes its lock.
            if args.action != "land-candidate" or (integration and not args.dry_run):
                writer.settle_before_retry()
            if args.action == "land-candidate":
                from factory.landing.writer_workspace import land_candidate

                pair_fence = None
                if args.pair_request is not None:
                    from factory.services.pair_merges import fence as pair_fence
                result = land_candidate(services, writer, args.target, args.message, dry_run=args.dry_run,
                                        prepare_on_conflict=args.prepare_on_conflict, pair_request=args.pair_request,
                                        pair_fence=pair_fence)
            elif args.action == "submit":
                result = submit(
                    services, writer, args.submission, args.expected, args.rev, paths=args.only, attempt=args.attempt
                )
            else:
                request, retired = writer.attempt_data(args.attempt)
                if request.get("phase"):
                    raise WriterError("resume this scoped phase through the owning watcher's landing")
                if retired:
                    result = writer.receipt(request["submission"]) or retired
                else:
                    with writer.record.asking(request["submission"], request["candidate"], request["before"]):
                        check_owners(writer, request["before"], request["candidate"])

                    def resume_fence(r):
                        check_owners(writer, r["before"], r["candidate"])
                        if selected := r.get("selection"):
                            from factory.landing.writer_workspace import check_selection
                            return check_selection(writer, selected)

                    result = writer.admit(args.attempt, Evidence(writer, services).evaluate, fence=resume_fence)
            if integration and not getattr(args, "dry_run", False) and result.get("state") in ("accepted", "satisfied"):
                with landing.sync_lock(writer.root):
                    try:
                        checkout = refresh(writer)
                    except WriterError as exc:
                        checkout = {"state": "pending", "reason": str(exc)}
                result = {**result, "workspaceView": checkout}
        elif args.action == "receipt":
            result = (
                writer.receipt(args.submission) or writer.pending_receipt(args.submission)
                if writer.ref(LINE)
                else {"submission": args.submission, "state": "unknown"}
            )
        elif args.action == "work":
            result = {"receipts": writer_effects.consume(services, writer, args.consumer, args.limit)}
        elif args.action == "verification":
            if args.mode == "status":
                if args.operations:
                    raise WriterError("use --action only with execute")
                from factory.services import writer_service
                result = writer_maintenance.status(writer, writer_service.restart_reason)
            else:
                if not services.state.person_at_terminal():
                    raise WriterError("verification delegation requires the operator at their terminal")
                result = writer_maintenance.configure(writer, args.mode, args.operations)
        elif args.action == "polling":
            from factory.briefs import writer_polls

            if args.queue != writer_polls.SCOPE:
                raise WriterError("unknown queue scope")
            if args.mode == "status":
                with writer.ledger() as ledger:
                    result = writer_polls.mode(ledger)
            else:
                if not services.state.person_at_terminal():
                    raise WriterError("changing cross-turn polling authority requires the operator at their terminal")
                result = writer_polls.configure(writer, args.mode, scope=args.queue)
        elif args.action == "serve":
            import time
            from factory.briefs import writer_polls

            import math
            if not math.isfinite(args.interval) or args.interval <= 0:
                raise WriterError("consumer interval must be positive")
            from factory.base import person

            if args.handover and (args.consumer != "maintenance" or args.once):
                raise WriterError("--handover requires continuous maintenance")
            if not args.once:
                _log_serve(sys.stdout, args.consumer, f"started interval={args.interval:g}s")
            # Child commands inherit the service identity. Restore the caller's identity when this pass ends.
            previous = os.environ.get(person.SERVICE)
            person.serve(args.consumer)
            try:
                if args.consumer == "maintenance":
                    from factory.services import writer_service
                    service = writer_service.Service(writer, args.interval, auto=args.handover)
                    # A single pass answers with one JSON document on stdout. What it logs must not stand before that.
                    result = service.run(services, sys.argv, once=args.once,
                                         log=lambda message: _log_serve(sys.stderr if args.once else sys.stdout, args.consumer, message))
                while args.consumer != "maintenance":
                    if args.consumer == "poll" and writer.mode()["mode"] == "active":
                        writer_polls.due(writer, args.interval)
                    rows = writer_effects.consume(services, writer, args.consumer, 1)
                    if args.once:
                        result = {"receipts": rows}
                        break
                    for row in rows:
                        detail = row.get("result") or {}
                        extra = (
                            f"reason={detail['reason'][:160]}"
                            if isinstance(detail, dict) and detail.get("reason")
                            else f"rev={str(detail['revision'])[:12]}"
                            if isinstance(detail, dict) and detail.get("revision")
                            else f"state={detail['state']}"
                            if isinstance(detail, dict) and detail.get("state")
                            else ""
                        )
                        _log_serve(
                            sys.stdout,
                            args.consumer,
                            f"{row['consumer']} event={row['event'][:12]} state={row['state']} try={row['try']}"
                            + (f" {extra}" if extra else ""),
                        )
                    if not rows:
                        time.sleep(args.interval)
            except (KeyboardInterrupt, SystemExit):
                if not args.once:
                    _log_serve(sys.stdout, args.consumer, "stopped")
                raise
            finally:
                if previous is None:
                    os.environ.pop(person.SERVICE, None)
                else:
                    os.environ[person.SERVICE] = previous
        elif args.action == "capture":
            from capture_store import capture_pending, capture_session

            if args.client and args.pending:
                raise WriterError("--pending cannot be used with offline capture")
            if not args.client and (args.cut is not None or args.verify):
                raise WriterError("--cut and --verify require an offline --client")
            writer.baseline()
            if args.client:
                result = offline_capture(services, writer, args)
            else:
                result = (capture_pending if args.pending else capture_session)(services, writer, args.session)
        elif args.action == "hand-over":
            from factory.services import effects

            if not services.state.person_at_terminal():
                raise WriterError("handing work over requires the operator at their terminal")
            result = effects.hand_over(writer, args.work or list(effects.WORKS), args.to)
        elif args.action == "isolate":
            from contextlib import nullcontext
            import queue_lock
            from factory.briefs import queue_state, queue_keeping
            from factory.landing import held_line

            if args.apply and queue_state.watcher_root(writer.root).resolve() != writer.root.resolve():
                raise WriterError("only the integration checkout can replace its line")
            with queue_lock.writer(writer.root) if args.apply else nullcontext():
                if args.apply:
                    queue_keeping.require_clear_keeper(writer.root)
                result = held_line.isolate(writer, args.hold, args.inventory, args.expected, args.base, args.apply,
                                           collection=args.collection)
        elif args.action in ("pause", "activate"):
            if args.action == "pause":
                result = writer.set_mode("paused")
            else:
                from factory.services import writer_migration

                with writer.effect_lock(exclusive=True), writer.ledger() as ledger:
                    writer.reconcile(ledger)
                    writer_migration.import_baseline(writer)
                    result = writer.set_mode("active", args.version)
        elif args.action in ("backup", "restore", "rollback"):
            from factory.services import writer_recovery

            result = (
                writer_recovery.backup(writer, args.to, services.state.STATE)
                if args.action == "backup"
                else writer_recovery.restore(writer, args.source, services.state.STATE)
                if args.action == "restore"
                else writer_recovery.rollback(services, writer, args.backup)
            )
        elif args.action == "reconcile-backlog":
            from factory.services import writer_backlog

            if args.non_cases and not args.dry_run and not services.state.person_at_terminal():
                raise WriterError("retiring historical review triggers requires the operator at their terminal")
            result = writer_backlog.reconcile(writer, dry_run=args.dry_run, non_cases=args.non_cases,
                                              approve_plan=args.approve_plan)
        elif args.action == "gc":
            from factory.services import writer_gc

            days = writer_gc.KEEP_DAYS if args.keep_days is None else args.keep_days
            result = writer_gc.collect(writer, services.state.STATE, dry_run=args.dry_run, keep_days=days)
        elif args.action == "prune-heads":
            result = _prune_heads(writer, dry_run=args.dry_run)
        elif args.action == "status" and not writer.ref(LINE):
            result = {
                "mode": {"mode": "uninitialized"},
                "commit": None,
                "cursor": None,
                "consumers": [],
                "deliveries": [],
            }
        else:
            with writer.ledger() as ledger:
                if args.action == "reconcile":
                    result = writer.reconcile_from(ledger, args.cursor) if args.cursor else writer.reconcile(ledger)
                    writer.record.tend()
                elif args.action == "rebuild":
                    result = {"views": ledger.rebuild(), "externalActions": 0, "cursor": ledger.cursor()}
                elif args.action == "retry":
                    if args.include_leased:
                        # Workers hold a shared lock from claim through settlement.
                        with writer.effect_lock(exclusive=True, wait=False):
                            result = {"retried": ledger.retry(args.event, args.consumer, include_leased=True)}
                    else:
                        result = {"retried": ledger.retry(args.event, args.consumer)}
                else:
                    if args.consumer and args.consumer not in writer_effects.CONSUMERS:
                        raise WriterError("unknown delivery consumer " + args.consumer)
                    filters = {"event": args.event, "commit": args.commit, "run": args.run, "command": args.command}
                    rows = ledger.lookup(**filters, consumer=args.consumer, deliveries=True)
                    result = {
                        "commit": writer.ref(LINE),
                        "cursor": ledger.cursor(),
                        "mode": writer.mode(),
                        "deliveries": rows,
                        "consumers": ledger.consumer_progress(args.consumer),
                    }
                    from publication_guard import current
                    if guard := current(writer.root):
                        view = guard.view()
                        result["public"] = {k: v for k, v in view.items() if k != "paths"}
                    if any(filters.values()):
                        result["observations"] = ledger.lookup(**filters)
                    if args.command:
                        result["command"] = ledger.command(args.command)
                    if args.submission:
                        result["submission"] = writer.receipt(args.submission) or writer.pending_receipt(
                            args.submission
                        )
        print(json.dumps(result, sort_keys=True))
        return 1 if result.get("state") in {"blocked", "stale", "needs-resolution", "needs-admission"} else 0
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        print(f"writer: {exc}", file=sys.stderr)
        return 1
