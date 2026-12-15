"""CLI for continuous factory export: init, once, serve, status, reconcile, check."""

from __future__ import annotations

import argparse
import contextvars
import json
import os
import signal
import sys
import time
import threading
from collections import deque
from pathlib import Path
from typing import Any, Sequence

from . import ledger_reader
from . import live as _live
from . import outbox as _outbox
from . import readers
from . import records_engine
from . import store as _store
from . import wire


def _default_state_root() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "state"
    return base / "in-the-loop" / "viewer-export"


def _default_outbox_root() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "in-the-loop" / "viewer-outbox"


def _oldest_age_seconds(batches: Sequence[_store.StoredBatch], now_ts: str) -> float | None:
    pending = [b for b in batches if b.state in ("prepared", "ready")]
    if not pending:
        return None
    now_dt = wire.parse_iso_datetime(now_ts)
    oldest = min(wire.parse_iso_datetime(b.created_at) for b in pending)
    return round(max(0.0, (now_dt - oldest).total_seconds()), 3)


def build_status(
    *,
    repo_root: Path,
    outbox_root: Path,
    state_root: Path,
    environment: str,
    epoch: str,
    destinations: Sequence[str] = (),
    now: str | None = None,
) -> dict[str, Any]:
    """Build a strictly redacted operational status report across both lanes."""
    ts = now or wire.utc_now_ms()
    auth = ledger_reader.read_authority_snapshot(repo_root)
    ob = _outbox.Outbox(outbox_root, epoch, repo_root=repo_root)
    cli_dests = sorted(set(wire.validate_slug(d, label="destination") for d in destinations))

    rec_status: dict[str, Any] = {
        "initialized": False,
        "seedId": None,
        "shadowMode": False,
        "pausedReason": None,
        "conflictingIdentities": [],
        "firstSeq": None,
        "finalSeq": None,
        "nextSeq": 1,
        "lastBatchId": None,
        "sourcePin": {"sha": None, "at": None},
        "cursor": {"seq": 0, "eventId": None, "lag": None},
        "dirtyCount": 0,
        "pendingBatches": 0,
        "oldestPendingAgeSeconds": None,
        "pendingBytes": 0,
        "readyDiskBytes": ob.ready_disk_bytes("records"),
        "coverage": wire.default_coverage("unavailable"),
        "recordCounts": {},
        "receipts": {},
    }
    rec_db = Path(state_root).expanduser().resolve() / environment / epoch / "records.sqlite"
    if rec_db.is_file():
        with _store.RecordsStore(
            state_root, environment, epoch, readonly=True, repo_root=repo_root
        ) as rs:
            dests = sorted(set(rs.destinations()) | set(cli_dests))
            issues = list(rs.get_meta_json("coverage_exceptions", {}).values())
            open_since = min((x["first"] for x in issues if x["status"] != "resolved"), default=None)
            first_seq, final_seq = rs.sequence_bounds()
            c_seq, c_eid = rs.ledger_cursor()
            batches = rs.list_batches(load_segments=False)
            pending = [b for b in batches if b.state in ("prepared", "ready")]
            conflicts: list[str] = []
            if rs.paused_reason():
                conflicts.append(rs.paused_reason() or "")
            else:
                # Non-mutating check for live history continuity on status!
                _, anchor = ledger_reader.read_ledger_batch(
                    auth.ledger_path, after_seq=c_seq, limit=1
                )
                div = ledger_reader.verify_history_continuity(
                    repo_root,
                    auth,
                    stored_baseline=rs.baseline_identity(),
                    stored_seq=c_seq,
                    stored_event_id=c_eid,
                    anchor_event=anchor,
                )
                if div:
                    conflicts.append(div)
            lag = max(0, auth.latest_seq - c_seq) if auth.configured else None
            rec_status = {
                "initialized": rs.is_initialized(),
                "seedId": rs.get_meta("seed_id"),
                "shadowMode": rs.shadow_mode(),
                "pausedReason": rs.paused_reason(),
                "conflictingIdentities": conflicts,
                "firstSeq": first_seq,
                "finalSeq": final_seq,
                "nextSeq": rs.next_seq(),
                "lastBatchId": rs.last_batch_id(),
                "sourcePin": rs.source_pin(),
                "baseline": rs.baseline_identity(),
                "cursor": {"seq": c_seq, "eventId": c_eid, "lag": lag},
                "dirtyCount": len(rs.list_dirty()),
                "pendingBatches": len(pending),
                "oldestPendingAgeSeconds": _oldest_age_seconds(batches, ts),
                "pendingBytes": rs.pending_bytes(),
                "readyDiskBytes": ob.ready_disk_bytes("records"),
                "coverage": rs.coverage(),
                "pendingCoverage": rs.get_meta_json("pending_coverage", None),
                "oldestOpen": open_since,
                "recoveryRequired": [d for d in dests if
                                     (ob.receipts_dir(d, "records") / ".recovery-required").exists()],
                "lastAudit": rs.get_meta("last_audit"),
                "exceptions": {state: sum(x["status"] == state for x in issues) for state in ("new", "still open", "resolved", "regressed")},
                "recordCounts": rs.record_counts(),
                "receipts": rs.receipt_summary(dests),
            }
            cli_dests = dests

    live_status: dict[str, Any] = {
        "initialized": False,
        "textMode": "disabled",
        "firstSeq": None,
        "finalSeq": None,
        "nextSeq": 1,
        "activeLegs": 0,
        "legs": [],
        "spoolBytes": 0,
        "queuedEvents": 0,
        "droppedEventsTotal": 0,
        "droppedBatchesTotal": 0,
        "pendingBatches": 0,
        "oldestPendingAgeSeconds": None,
        "readyDiskBytes": ob.ready_disk_bytes("live"),
        "receipts": {},
    }
    live_db = Path(state_root).expanduser().resolve() / environment / epoch / "live.sqlite"
    if live_db.is_file():
        with _store.LiveStore(
            state_root, environment, epoch, readonly=True, repo_root=repo_root
        ) as ls:
            first_seq, final_seq = ls.sequence_bounds()
            batches = ls.list_batches(load_segments=False)
            pending = [b for b in batches if b.state in ("prepared", "ready")]
            spool = ls.spool_stats()
            legs = [
                {
                    "streamId": leg["stream_id"],
                    "entry": leg["entry_name"],
                    "phase": leg["phase"],
                    "session": leg["session_id"],
                    "status": leg["status"],
                    "timeSource": leg["time_source"],
                    "nextDisplaySeq": int(leg["next_display_seq"]),
                    "droppedEvents": int(leg["dropped_events"]),
                }
                for leg in ls.all_legs()
            ]
            live_status = {
                "initialized": True,
                "textMode": ls.get_meta("text_mode", "disabled"),
                "firstSeq": first_seq,
                "finalSeq": final_seq,
                "nextSeq": ls.next_seq(),
                "activeLegs": len(ls.active_legs()),
                "legs": legs,
                "spoolBytes": spool["spoolBytes"],
                "queuedEvents": spool["queuedEvents"],
                "droppedEventsTotal": spool["droppedEventsTotal"],
                "droppedBatchesTotal": spool["droppedBatchesTotal"],
                "pendingBatches": len(pending),
                "oldestPendingAgeSeconds": _oldest_age_seconds(batches, ts),
                "readyDiskBytes": ob.ready_disk_bytes("live"),
                "receipts": ls.receipt_summary(cli_dests),
            }

    raw_report = {
        "asOf": ts,
        "wire": {
            "stream": wire.STREAM,
            "schema": wire.SCHEMA,
            "envelopeVersion": wire.ENVELOPE_VERSION,
            "seedFormat": wire.SEED_FORMAT,
            "batchFormat": wire.BATCH_FORMAT,
            "receiptFormat": wire.RECEIPT_FORMAT,
        },
        "environment": environment,
        "epoch": epoch,
        "destinations": cli_dests,
        "authority": auth.as_dict(),
        "records": rec_status,
        "live": live_status,
    }
    from publication_guard import current
    if guard := current(repo_root):
        view = guard.view()
        raw_report["disclosure"] = {k: view[k] for k in ("generation", "commit", "boundary", "active")}
    redacted, _ = wire.redact_payload(raw_report)
    return redacted


def _build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root directory")
    common.add_argument(
        "--outbox",
        type=Path,
        default=_default_outbox_root(),
        help="Outbox root outside both repositories (batches written to <outbox>/<epoch>/ready/)",
    )
    common.add_argument(
        "--state-root",
        type=Path,
        default=_default_state_root(),
        help="Private SQLite state store root outside the repo and writer backup tree",
    )
    common.add_argument("--env", default="local", help="Environment slug (e.g. local, dev, staging, prod)")
    common.add_argument("--epoch", help="32-char lowercase hex stream epoch (inferred from seed in init)")
    common.add_argument(
        "--destination",
        action="append",
        default=[],
        help="Configured destination slug for receipt reconciliation and GC (repeatable)",
    )
    common.add_argument("--watcher-root", type=Path, default=None, help="Override watcher root")
    common.add_argument("--traces-state-root", type=Path, default=None, help="Override llm-traces state root")
    common.add_argument("--originals-home", type=Path, default=None, help="Override originals archive home")
    common.add_argument("--dry-run", action="store_true", help="Verify/plan only; produce no externally visible work")
    common.add_argument("--json", action="store_true", help="Emit JSON output")
    common.add_argument("--include-dev-only", action="store_true", help="Allow x-dev-only fields (omitted by default)")

    common.add_argument("--finding-assessments", action="store_true",
                        help="Emit the optional public finding assessment only with compatible readers")

    parser = argparse.ArgumentParser(
        prog="viewer_export",
        description="Continuous read-only factory exporter for in-the-loop viewer (in-the-loop@2)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", parents=[common], help="Verify and adopt C's two-file private seed")
    p_init.add_argument("--seed", type=Path, required=True, help="Directory holding seed.json and rows.ndjson")
    p_init.add_argument(
        "--coverage-decision", type=Path,
        help="Private seed-bound authorization for a bounded dev rehearsal",
    )

    p_once = sub.add_parser("once", parents=[common], help="Run one bounded export cycle")
    p_once.add_argument("--lane", choices=("records", "live", "both"), default="both")
    p_once.add_argument("--full-scan", action="store_true", help="Force full pinned reconciliation scan")
    p_once.add_argument("--live-spool", type=Path, default=None, help="Optional NDJSON live spool file")
    p_once.add_argument("--live-socket", type=Path, default=None, help="Optional Unix SOCK_DGRAM socket path")
    p_once.add_argument("--allow-live-text", action="store_true", help="Enroll redacted live reply/task text mode")
    p_once.add_argument("--live-spool-max-bytes", type=int, default=2 * 1024 * 1024)
    p_once.add_argument("--live-spool-max-age", type=int, default=3600)

    p_serve = sub.add_parser("serve", parents=[common], help="Run continuous independent records + live loops")
    p_serve.add_argument("--lane", choices=("records", "live", "both"), default="both")
    p_serve.add_argument("--records-interval", type=float, default=5.0, help="Seconds between records ticks")
    p_serve.add_argument("--live-interval", type=float, default=2.0, help="Seconds between live flushes")
    p_serve.add_argument("--reconcile-interval", type=float, default=60.0, help="Seconds between receipt/GC sweeps")
    p_serve.add_argument("--retention-seconds", type=int, default=86400, help="Retention seconds after all destinations ack")
    p_serve.add_argument("--live-spool", type=Path, default=None, help="Optional NDJSON live spool file")
    p_serve.add_argument("--live-socket", type=Path, default=None, help="Optional Unix SOCK_DGRAM socket path")
    p_serve.add_argument("--allow-live-text", action="store_true", help="Enroll redacted live reply/task text mode")
    p_serve.add_argument("--live-spool-max-bytes", type=int, default=2 * 1024 * 1024)
    p_serve.add_argument("--live-spool-max-age", type=int, default=3600)
    p_serve.add_argument("--live-ready-max-bytes", type=int, default=16 * 1024 * 1024)
    p_serve.add_argument("--live-ready-max-age", type=int, default=3600)
    p_serve.add_argument("--full-scan-interval", type=float, default=3600,
                         help="Seconds between records inventory audits (0 for manual only)")
    p_serve.add_argument("--max-ticks", type=int, default=0, help="Stop cleanly after N loop iterations (0=forever)")

    sub.add_parser("status", parents=[common], help="Print redacted exporter status across both lanes")

    p_rec = sub.add_parser(
        "reconcile",
        parents=[common],
        help="Ingest destination receipts, run GC, and optionally re-anchor or full-scan",
    )
    p_rec.add_argument("--lane", choices=("records", "live", "both"), default="both")
    p_rec.add_argument("--retention-seconds", type=int, default=86400)
    p_rec.add_argument("--live-ready-max-bytes", type=int, default=None)
    p_rec.add_argument("--live-ready-max-age", type=int, default=None)
    p_rec.add_argument(
        "--reanchor",
        action="store_true",
        help="Re-anchor stored writer baseline/journal/ledger cursor to current authority and clear pause",
    )
    p_rec.add_argument("--full-scan", action="store_true", help="Run full pinned reconciliation scan after re-anchoring")

    p_chk = sub.add_parser("check", parents=[common], help="Verify stores, ready batches, schemas, digests, and privacy")
    p_chk.add_argument("--lane", choices=("records", "live", "both"), default="both")

    return parser


def _require_epoch(args: argparse.Namespace) -> str:
    if args.epoch:
        return wire.validate_epoch(args.epoch)
    raise wire.ValidationError("--epoch is required (32 lowercase hex chars)")


def _print_result(data: dict[str, Any], *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False))
        return
    print(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False))


def _cmd_init(args: argparse.Namespace) -> int:
    seed = wire.load_seed_dir(args.seed, allow_dev_only=args.include_dev_only)
    records_engine.check_assessment_mode(seed, args.finding_assessments)
    epoch = wire.validate_epoch(args.epoch) if args.epoch else seed.epoch
    decision = None
    if args.coverage_decision:
        from .coverage_policy import authorize
        decision = json.loads(args.coverage_decision.read_bytes())
        authorize(seed, decision, args.env, args.destination, args.root)
    if epoch != seed.epoch:
        raise wire.OutboxConflictError(f"--epoch {epoch} disagrees with seed.json epoch {seed.epoch}")
    ob = _outbox.Outbox(args.outbox, epoch, repo_root=args.root)
    if args.dry_run:
        res = {
            "status": "dry-run",
            "seedId": seed.seed_id,
            "epoch": seed.epoch,
            "rows": len(seed.rows),
            "source": seed.source,
            "coverage": seed.coverage,
            "incomplete": seed.incomplete,
            "resume": seed.resume,
        }
        _print_result(res, as_json=args.json)
        return 0
    with _store.RecordsStore(args.state_root, args.env, epoch, repo_root=args.root) as rs:
        engine = records_engine.RecordsEngine(
            finding_assessments=args.finding_assessments,
            repo_root=args.root,
            outbox=ob,
            records_store=rs,
            watcher_root=args.watcher_root,
            traces_state_root=args.traces_state_root,
            originals_home=args.originals_home,
            allow_dev_only=args.include_dev_only,
        )
        res = engine.init_from_seed(
            args.seed,
            destinations=args.destination,
            decision=decision,
            dry_run=False,
        )
    _print_result(res, as_json=args.json)
    return 0


def _cmd_once(args: argparse.Namespace) -> int:
    epoch = _require_epoch(args)
    ob = _outbox.Outbox(args.outbox, epoch, repo_root=args.root)
    out: dict[str, Any] = {"epoch": epoch, "environment": args.env}
    exit_code = 0

    if args.lane in ("records", "both"):
        try:
            with _store.RecordsStore(
                args.state_root, args.env, epoch, readonly=args.dry_run, repo_root=args.root
            ) as rs:
                if args.destination and not args.dry_run:
                    rs.set_destinations(list(set(rs.destinations()) | set(args.destination)))
                engine = records_engine.RecordsEngine(
                    finding_assessments=args.finding_assessments,
                    repo_root=args.root,
                    outbox=ob,
                    records_store=rs,
                    watcher_root=args.watcher_root,
                    traces_state_root=args.traces_state_root,
                    originals_home=args.originals_home,
                    allow_dev_only=args.include_dev_only,
                )
                rres = engine.run_once(dry_run=args.dry_run, force_reconcile=getattr(args, "full_scan", False))
                out["records"] = rres.as_dict()
                if rres.status == "paused":
                    exit_code = 2
        except Exception as exc:
            out["records"] = {"status": "error", "error": str(exc)}
            exit_code = 1

    if args.lane in ("live", "both"):
        try:
            live_db = Path(args.state_root).expanduser().resolve() / args.env / epoch / "live.sqlite"
            if args.dry_run and not live_db.is_file():
                out["live"] = {"status": "dry-run", "activeLegs": 0, "ingestedEvents": 0}
            else:
                receiver = _live.LiveDgramReceiver(args.live_socket) if (args.live_socket and not args.dry_run) else None
                try:
                    with _store.LiveStore(
                        args.state_root, args.env, epoch, readonly=args.dry_run, repo_root=args.root
                    ) as ls:
                        if not args.dry_run:
                            ob.claim(ls.owner)
                        if receiver is not None:
                            receiver.open()
                        pub = _live.LivePublisher(
                            repo_root=args.root,
                            outbox=ob,
                            live_store=ls,
                            watcher_root=args.watcher_root,
                            spool_file=args.live_spool,
                            dgram_receiver=receiver,
                            text_mode="enrolled" if args.allow_live_text else "disabled",
                            max_spool_bytes=args.live_spool_max_bytes,
                            max_spool_age_seconds=args.live_spool_max_age,
                            allow_dev_only=args.include_dev_only,
                        )
                        lres = pub.run_once(dry_run=args.dry_run)
                        out["live"] = lres.as_dict()
                finally:
                    if receiver is not None:
                        receiver.close()
        except Exception as exc:
            out["live"] = {"status": "error", "error": str(exc)}
            exit_code = 1

    _print_result(out, as_json=args.json)
    return exit_code


def _serve_lane(args, epoch, lane, stop, errors):
    """Each worker owns its SQLite connection and wakeups, even when a peer is slow."""
    import contextlib

    records = lane == "records"
    store_type = _store.RecordsStore if records else _store.LiveStore
    interval = max(0.1, args.records_interval if records else args.live_interval)
    ob = _outbox.Outbox(args.outbox, epoch, repo_root=args.root)
    with contextlib.ExitStack() as stack:
        store = stack.enter_context(store_type(args.state_root, args.env, epoch, repo_root=args.root))
        ob.claim(store.owner)
        dests = set(args.destination)
        if records:
            dests.update(store.destinations())
            store.set_destinations(sorted(dests))
            engine = records_engine.RecordsEngine(
                finding_assessments=args.finding_assessments,
                repo_root=args.root, outbox=ob, records_store=store, watcher_root=args.watcher_root,
                traces_state_root=args.traces_state_root, originals_home=args.originals_home,
                allow_dev_only=args.include_dev_only,
            )
        else:
            receiver = None
            if args.live_socket:
                receiver = _live.LiveDgramReceiver(args.live_socket)
                receiver.open()
                stack.callback(receiver.close)
            engine = _live.LivePublisher(
                repo_root=args.root, outbox=ob, live_store=store, watcher_root=args.watcher_root,
                spool_file=args.live_spool, dgram_receiver=receiver,
                text_mode="enrolled" if args.allow_live_text else "disabled",
                max_spool_bytes=args.live_spool_max_bytes, max_spool_age_seconds=args.live_spool_max_age,
                allow_dev_only=args.include_dev_only,
            )

        from publication_guard import protected
        wake = ledger_reader.read_authority_snapshot(args.root).ledger_path if records and protected(args.root) else None
        last_wake = 0
        ticks = failures = 0
        sweep = 0
        audit = time.monotonic() + args.full_scan_interval
        while not stop.is_set():
            start = time.monotonic()
            try:
                if start >= sweep:
                    if dests:
                        receipt = ob.reconcile_receipts(store, sorted(dests))
                        if receipt["problems"]:
                            raise wire.ReceiptError(receipt["problems"][0])
                    if records:
                        if dests:
                            ob.gc(store, sorted(dests), retention_seconds=args.retention_seconds)
                    else:
                        ob.gc(store, sorted(dests), retention_seconds=args.retention_seconds,
                              live_max_age_seconds=args.live_ready_max_age, live_max_bytes=args.live_ready_max_bytes)
                    sweep = start + max(1.0, args.reconcile_interval)
                if records:
                    full = args.full_scan_interval > 0 and start >= audit
                    cycle = engine.run_once(force_reconcile=full)
                    if full:
                        audit = time.monotonic() + args.full_scan_interval
                    # A lagging writer index catches up on its own. Only an exporter's
                    # durable pause needs intervention or failure backoff.
                    if cycle.status == "paused" and store.publication_blocked():
                        raise wire.ExportError(cycle.paused_reason or "records paused")
                else:
                    engine.run_once()
                failures = 0
            except Exception as exc:
                errors.append(f"{lane}: {type(exc).__name__}: {exc}")
                failures = min(failures + 1, 6)
            ticks += 1
            if 0 < args.max_ticks <= ticks:
                break
            delay = interval if not failures else max(interval, min(60, 2 ** failures))
            remaining = max(0.05, start + delay - time.monotonic())
            if not wake:
                stop.wait(remaining)
            else:
                # A new decision or public checkpoint interrupts even a failed
                # tick's backoff. Re-open the ledger after a restore.
                with ledger_reader.writer_ledger.Ledger(wake, readonly=True) as reader:
                    seq = max(last_wake, store.ledger_cursor()[0])
                    until = time.monotonic() + remaining
                    while not stop.wait(min(0.25, remaining)):
                        event = reader.db.execute("""SELECT seq FROM events WHERE seq>? AND kind IN
                            ('DisclosureProjected','DevelopCheckpointPublished','TraceWithdrawn',
                             'TracePublished') ORDER BY seq DESC LIMIT 1""", (seq,)).fetchone()
                        if event:
                            last_wake = event[0]
                            break
                        remaining = until - time.monotonic()
                        if remaining <= 0:
                            break
        return ticks, bool(failures)


def _cmd_serve(args: argparse.Namespace) -> int:
    epoch = _require_epoch(args)
    if args.dry_run:
        return _cmd_once(args)
    stop = threading.Event()
    errors = deque(maxlen=20)
    counts = {}
    failed = threading.Event()

    def worker(lane):
        try:
            counts[lane], unresolved = _serve_lane(args, epoch, lane, stop, errors)
            if unresolved:
                failed.set()
        except Exception as exc:
            failed.set()
            errors.append(f"{lane}: {type(exc).__name__}: {exc}")
            print(f"viewer_export: {lane} worker stopped ({type(exc).__name__})", file=sys.stderr)

    lanes = ("records", "live") if args.lane == "both" else (args.lane,)
    # Only the trusted records renderer inherits the isolated rehearsal capability.
    threads = []
    for lane in lanes:
        context = contextvars.copy_context() if lane == "records" else contextvars.Context()
        threads.append(threading.Thread(target=context.run, args=(worker, lane), name="export-" + lane))
    previous = {sig: signal.signal(sig, lambda *_: stop.set()) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        for thread in threads:
            thread.start()
        while any(thread.is_alive() for thread in threads):
            for thread in threads:
                thread.join(timeout=0.2)
    finally:
        stop.set()
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    result = {"status": "stopped", "ticks": max(counts.values(), default=0), "errors": list(errors)}
    _print_result(wire.redact_payload(result)[0], as_json=args.json)
    return int(failed.is_set())


def _cmd_status(args: argparse.Namespace) -> int:
    epoch = _require_epoch(args)
    report = build_status(
        repo_root=args.root,
        outbox_root=args.outbox,
        state_root=args.state_root,
        environment=args.env,
        epoch=epoch,
        destinations=args.destination,
    )
    _print_result(report, as_json=args.json)
    return 0


def _cmd_reconcile(args: argparse.Namespace) -> int:
    epoch = _require_epoch(args)
    ob = _outbox.Outbox(args.outbox, epoch, repo_root=args.root)
    out: dict[str, Any] = {"epoch": epoch, "environment": args.env, "dryRun": bool(args.dry_run)}
    has_problem = False

    if args.lane in ("records", "both"):
        with _store.RecordsStore(
            args.state_root, args.env, epoch, readonly=args.dry_run, repo_root=args.root
        ) as rs:
            dests = sorted(set(rs.destinations()) | set(args.destination))
            if args.destination and not args.dry_run:
                rs.set_destinations(dests)
            rec_out: dict[str, Any] = {}
            if not args.dry_run:
                rec_out["receipts"] = ob.reconcile_receipts(rs, dests)
                if rec_out["receipts"]["problems"]:
                    has_problem = True
                else:
                    if args.reanchor or args.full_scan:
                        eng = records_engine.RecordsEngine(
                            finding_assessments=args.finding_assessments,
                            repo_root=args.root, outbox=ob, records_store=rs,
                            watcher_root=args.watcher_root, traces_state_root=args.traces_state_root,
                            originals_home=args.originals_home, allow_dev_only=args.include_dev_only,
                        )
                        cycle = eng.run_once(force_reconcile=True, reanchor=args.reanchor)
                        rec_out["fullScan"] = cycle.as_dict()
                        rec_out["recovered"] = cycle.recovered_batches
                        if cycle.status == "paused":
                            has_problem = True
                        elif args.reanchor:
                            rec_out["reanchored"] = rs.baseline_identity()
                    else:
                        engine = records_engine.RecordsEngine(
                            finding_assessments=args.finding_assessments,
                            repo_root=args.root, outbox=ob, records_store=rs, watcher_root=args.watcher_root)
                        if engine.recovery_allowed():
                            rec_out["recovered"] = ob.recover_pending(rs)
                        else:
                            rec_out["recovered"] = []
                            has_problem = True
                    if not has_problem:
                        rec_out["gc"] = ob.gc(rs, dests, retention_seconds=args.retention_seconds)
            else:
                rec_out["destinations"] = dests
                rec_out["wouldReanchor"] = bool(args.reanchor)
            out["records"] = rec_out

    if args.lane in ("live", "both"):
        live_db = Path(args.state_root).expanduser().resolve() / args.env / epoch / "live.sqlite"
        if live_db.is_file():
            with _store.LiveStore(
                args.state_root, args.env, epoch, readonly=args.dry_run, repo_root=args.root
            ) as ls:
                live_out: dict[str, Any] = {}
                if not args.dry_run:
                    live_out["recovered"] = ob.recover_pending(ls)
                    live_out["receipts"] = ob.reconcile_receipts(ls, args.destination)
                    if live_out["receipts"]["problems"]:
                        has_problem = True
                    live_out["gc"] = ob.gc(
                        ls,
                        args.destination,
                        retention_seconds=args.retention_seconds,
                        live_max_age_seconds=args.live_ready_max_age,
                        live_max_bytes=args.live_ready_max_bytes,
                    )
                else:
                    live_out["destinations"] = sorted(set(args.destination))
                out["live"] = live_out

    _print_result(out, as_json=args.json)
    return 1 if has_problem else 0


def _cmd_check(args: argparse.Namespace) -> int:
    epoch = _require_epoch(args)
    ob = _outbox.Outbox(args.outbox, epoch, repo_root=args.root)
    results: dict[str, Any] = {"epoch": epoch, "environment": args.env, "ok": True}

    if args.lane in ("records", "both"):
        rec_db = Path(args.state_root).expanduser().resolve() / args.env / epoch / "records.sqlite"
        if rec_db.is_file():
            with _store.RecordsStore(
                args.state_root, args.env, epoch, readonly=True, repo_root=args.root
            ) as rs:
                r = ob.verify_lane("records", lane_store=rs, allow_dev_only=args.include_dev_only)
        else:
            r = ob.verify_lane("records", lane_store=None, allow_dev_only=args.include_dev_only)
        results["records"] = r
        if not r["ok"]:
            results["ok"] = False

    if args.lane in ("live", "both"):
        live_db = Path(args.state_root).expanduser().resolve() / args.env / epoch / "live.sqlite"
        if live_db.is_file():
            with _store.LiveStore(
                args.state_root, args.env, epoch, readonly=True, repo_root=args.root
            ) as ls:
                r = ob.verify_lane("live", lane_store=ls, allow_dev_only=args.include_dev_only)
        else:
            r = ob.verify_lane("live", lane_store=None, allow_dev_only=args.include_dev_only)
        results["live"] = r
        if not r["ok"]:
            results["ok"] = False

    _print_result(results, as_json=args.json)
    return 0 if results["ok"] else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            return _cmd_init(args)
        if args.command == "once":
            return _cmd_once(args)
        if args.command == "serve":
            return _cmd_serve(args)
        if args.command == "status":
            return _cmd_status(args)
        if args.command == "reconcile":
            return _cmd_reconcile(args)
        if args.command == "check":
            return _cmd_check(args)
        parser.error(f"unknown command: {args.command}")
        return 2
    except wire.ExportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
