"""The local authority's submission, receipt and reconciliation commands."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import checkpoint
from commit_writer import Authority, LINE, WriterError, full_sha
from writer_checks import Evidence
from sync_interfaces import Services


def attributed(services, candidate):
    """Colocation and activity trailers do not identify who produced a change."""
    r = services.repo.jj("log", "--no-graph", "-r", candidate, "-T", "change_id")
    if r.returncode:
        return None
    try:
        records = (json.loads(line) for line in (services.state.STATE / "commits-made.jsonl").read_text().splitlines())
        sessions = {
            item["session"] for item in records if item.get("change") == r.stdout.strip() and item.get("session")
        }
    except (OSError, ValueError):
        return None
    return sessions.pop() if len(sessions) == 1 else None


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
    fence=None,
):
    candidate = full_sha(candidate)
    check = Evidence(authority, services, producer_root=producer_root)
    # A caller that lost its answer may only know the logical key. An explicitly supplied attempt still has
    # to match its frozen inputs, even if the submission already landed.
    if not attempt and (receipt := authority.receipt(submission)):
        return receipt
    request = authority.request(
        submission,
        expected,
        candidate,
        attempt=attempt,
        paths=paths,
        producer=attributed(services, candidate),
        policy=check.policy(candidate),
        phase=phase,
    )
    return authority.admit(request["attempt"], check.evaluate, fence=fence)


def run(services: Services, argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sync.py writer", description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init", help="install an explicitly selected checked integration baseline")
    init.add_argument("--base", required=True)
    init.add_argument("--repository")
    init.add_argument("--binding-index", help="pin a legacy session-to-digests index at this baseline")
    shadow = commands.add_parser(
        "shadow", help="compare a pinned baseline with receipt-based readers without running effects"
    )
    shadow.add_argument("--rev", required=True)
    shadow.add_argument("--base")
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
    commands.add_parser("reconcile", help="index admitted Git descriptors and schedule their deliveries")
    status = commands.add_parser("status")
    status.add_argument("--event")
    status.add_argument("--commit")
    status.add_argument("--command")
    status.add_argument("--submission")
    status.add_argument("--run")
    capture = commands.add_parser("capture", help="seal complete public records of a known provider session")
    capture.add_argument("session")
    retry = commands.add_parser("retry")
    retry.add_argument("event")
    retry.add_argument("consumer")
    commands.add_parser("rebuild", help="rebuild read-only views from recorded facts without running effects")
    backup = commands.add_parser("backup", help="preserve the paused refs, command ledger and accepted cut bytes")
    backup.add_argument("--to", required=True)
    restore = commands.add_parser("restore", help="restore a verified paused boundary to an empty authority")
    restore.add_argument("--from", dest="source", required=True)
    commands.add_parser("pause", help="fence admission and new effect leases")
    resume_writer = commands.add_parser("activate", help="resume a compatible writer after reconciliation")
    resume_writer.add_argument("--version", type=int, default=1)
    import writer_effects

    work = commands.add_parser("work", help="execute eligible deliveries for one consumer")
    work.add_argument("consumer", choices=writer_effects.CONSUMERS)
    work.add_argument("--limit", type=int, default=1)
    serve = commands.add_parser("serve", help="run an independent consumer between watcher turns")
    serve.add_argument("consumer", choices=writer_effects.CONSUMERS)
    serve.add_argument("--interval", type=float, default=15)
    serve.add_argument("--once", action="store_true")
    poll = commands.add_parser("polling", help="inspect or explicitly configure cross-turn queue authority")
    poll.add_argument("mode", choices=["status", "armed", "watcher-only", "stopped"])
    poll.add_argument("--queue", required=True)
    args = parser.parse_args(argv)
    try:
        writer = Authority(services.repo.REPO)
        if args.action == "observe-operations":
            import operation_events
            import writer_attention
            import queue_state

            clients = [json.loads(Path(file).read_bytes()) for file in args.client_outcomes]
            result = writer_attention.record_interventions(
                writer,
                operation_events.report(
                    queue_state.journal_rows(queue_state.watcher_root(writer.root)), clients, args.since, args.until
                ),
            )
        elif args.action == "shadow":
            import writer_shadow
            import queue_state

            result = writer_shadow.inventory(
                services, args.rev, args.base, queue_root=queue_state.watcher_root(writer.root)
            )
        elif args.action == "select-parent":
            import writer_runs

            result = writer_runs.select_parent(services, writer, args.run, args.generation, full_sha(args.rev))
        elif args.action == "replace-brief":
            import writer_runs

            if not services.state.person_at_terminal():
                raise WriterError("replacing approved brief instructions requires the operator at their terminal")
            result = writer_runs.replace_brief(
                writer, writer.root, args.entry, Path(args.source).expanduser(), args.expected_digest
            )
        elif args.action == "init":
            folder = services.repo.jj("workspace", "root", "--name", "default")
            if folder.returncode or Path(folder.stdout.strip()).resolve() != writer.root.resolve():
                raise WriterError("initialize the authority from its integration workspace")
            current = checkpoint.resolve(services, "@-")
            if current["commit"] != args.base or current["conflict"]:
                raise WriterError("initialization needs the exact conflict-free parent of the integration workspace")
            result = writer.initialize(args.base, args.repository, args.binding_index)
        elif args.action == "submit":
            from run_common import workspaces

            if any(
                p and p.resolve() == writer.root.resolve() and name.startswith("proof-line-")
                for name, p in workspaces(writer.root).items()
            ):
                raise WriterError("a proof phase submits through its watcher's scoped landing")
            result = submit(
                services, writer, args.submission, args.expected, args.rev, paths=args.only, attempt=args.attempt
            )
        elif args.action == "resume":
            if writer.saved_attempt(args.attempt).get("phase"):
                raise WriterError("resume this scoped phase through the owning watcher's landing")
            result = writer.admit(args.attempt, Evidence(writer, services).evaluate)
        elif args.action == "receipt":
            result = writer.receipt(args.submission) or writer.pending_receipt(args.submission)
        elif args.action == "work":
            result = {"receipts": writer_effects.consume(services, writer, args.consumer, args.limit)}
        elif args.action == "polling":
            import writer_polls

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
            import writer_polls

            if args.interval <= 0:
                raise WriterError("consumer interval must be positive")
            while True:
                if args.consumer == "poll" and writer.mode()["mode"] == "active":
                    writer_polls.due(writer, args.interval)
                rows = writer_effects.consume(services, writer, args.consumer, 1)
                if args.once:
                    result = {"receipts": rows}
                    break
                if not rows:
                    time.sleep(args.interval)
        elif args.action == "capture":
            from capture_store import capture_session

            writer.baseline()
            result = capture_session(services, writer, args.session)
        elif args.action in ("pause", "activate"):
            with writer.ledger() as ledger:
                writer.reconcile(ledger)
            result = writer.set_mode("paused" if args.action == "pause" else "active", getattr(args, "version", 1))
        elif args.action in ("backup", "restore"):
            import writer_recovery

            result = (
                writer_recovery.backup(writer, args.to, services.state.STATE)
                if args.action == "backup"
                else writer_recovery.restore(writer, args.source, services.state.STATE)
            )
        else:
            with writer.ledger() as ledger:
                if args.action == "reconcile":
                    result = writer.reconcile(ledger)
                elif args.action == "rebuild":
                    result = {"views": ledger.rebuild(), "externalActions": 0, "cursor": ledger.cursor()}
                elif args.action == "retry":
                    result = {"retried": ledger.retry(args.event, args.consumer)}
                else:
                    rows = ledger.status(args.event)
                    if args.commit or args.run or args.command:
                        events = {
                            row["id"]: json.loads(row["payload"])
                            for row in ledger.db.execute("SELECT id,payload FROM events")
                        }

                        def matches(row):
                            fact = events[row["event"]]
                            return (
                                (
                                    not args.commit
                                    or args.commit
                                    in (fact.get("after"), fact.get("revision"), fact.get("payload", {}).get("target"))
                                )
                                and (not args.run or fact.get("run", fact.get("payload", {}).get("run")) == args.run)
                                and (not args.command or fact.get("command") == args.command)
                            )

                        rows = [row for row in rows if matches(row)]
                    result = {
                        "commit": writer.ref(LINE),
                        "cursor": ledger.cursor(),
                        "mode": writer.mode(),
                        "deliveries": rows,
                    }
                    if args.command:
                        result["command"] = ledger.command(args.command)
                    if args.submission:
                        result["submission"] = writer.receipt(args.submission) or writer.pending_receipt(
                            args.submission
                        )
        print(json.dumps(result, sort_keys=True))
        return 1 if result.get("state") in {"blocked", "stale"} else 0
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        print(f"writer: {exc}", file=sys.stderr)
        return 1
