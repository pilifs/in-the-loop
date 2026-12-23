"""The guarded Viewer reads one authorized projection, never the writer's private line.

The only Git identity sent to the Viewer is the last verified public checkpoint.
New records can arrive before their Git links. Runtime files are eligible only if
the projection explicitly contains those bytes, never by reading a live checkout.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path
import subprocess
import tempfile

from publication_guard import current
from . import ledger_reader, wire


QUEUE = "llm-dlc/loop-summaries/queue.json"
RUNTIME = {"queue", "family", "case", "landing"}
EVIDENCE = {"change", "issue", "site-copy"}
TRACES = {"session", "trace-archive", "usage-day"}


def selection(repo, sha=None):
    guard = current(repo)
    if guard is None:
        return None
    view = guard.view()
    if not view["active"]:
        raise wire.AuthorityPausedError("waiting for a current authorized projection")
    if sha is not None and sha != view["boundary"]:
        raise wire.AuthorityPausedError("select the confirmed public checkpoint")
    return view


def assert_current(repo, view):
    if selection(repo) != view:
        raise wire.AuthorityPausedError("disclosure changed, discard this selection and retry")


def _publication(data, paths, view):
    selected = [view["paths"][path] for path in paths if path in view["paths"]]
    if selected:
        latest = max(selected, key=lambda p: wire.parse_iso_datetime(p["publishedAt"]))
        occurred = latest["occurredAt"]
        published = latest["publishedAt"]
        if wire.parse_iso_datetime(occurred) > wire.parse_iso_datetime(published):
            # Previously stored paths might have rounded a future occurrence down to milliseconds.
            published = occurred
        data["publication"] = dict(v=1, occurredAt=occurred, publishedAt=published,
                                   gitAvailable=all(p["gitAvailable"] for p in selected))


def _decorate(row, view):
    kind, data = row["type"], row["data"]
    if kind == "change":
        paths = [r["path"] + "/review.json" for r in data["reviews"]]
        paths += [e["path"] + "/example.json" for e in data["examples"]]
        _publication(data, paths, view)
    elif kind == "case":
        _publication(data, [QUEUE], view)
    elif kind == "issue":
        paths = [*data["links"].values(), *(data.get("assessment") or {}).get("receipts", {}).values()]
        _publication(data, paths, view)
        if not data.get("publication", {}).get("gitAvailable", True):
            data["links"] = dict(review=None, evidence=None)
            if data.get("assessment"):
                data["assessment"]["receipts"] = dict(parent=None, fix=None)
    elif kind == "job":
        # Running IDs can refer to an independently protected transcript or case.
        data.update(session=None, run=None)
    wire.validator().validate_element(kind, data, forbid_dev_only=True)


def read(inputs, types, view):
    """Use the same closed input set for the direct reader, incremental path and clean seed."""
    from . import readers
    wanted = set(types) if types is not None else set(wire.RECORD_TYPES)
    if inputs.include_dev_only:
        raise wire.ValidationError("protected export has no development-only fields")
    git = readers.GitPinned(inputs.repo_root, view["commit"])
    # Only the authorized tree can supply runtime snapshots. Never fall back to
    # a watcher, a sibling workspace or a private journal when they are absent.
    with tempfile.TemporaryDirectory(dir=readers._cache_tmp_base()) as folder:
        root = Path(folder)
        if wanted & (RUNTIME | {"brief"}):
            files = [p for p in git.list_paths("llm-dlc/loop-summaries")
                     if p == QUEUE or p.endswith("/landings.jsonl")]
            for name, content in git.read_many(sorted(git.regular_paths(files))).items():
                target = wire.safe_relpath(root, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        bundle = readers._read_bundle(dataclasses.replace(
            inputs, git_sha=git.sha, watcher_root=root), wanted, projected=True)
    released = []
    for row in bundle.rows:
        data = row["data"]
        if row["type"] == "brief" and not view["paths"].get(data["path"], {}).get("gitAvailable", True):
            # A brief is itself a Git document. Do not emit a broken or stale link.
            continue
        if row["type"] == "case" and not view["paths"].get(data.get("brief"), {}).get("gitAvailable", True):
            data["brief"] = None
        if row["type"] == "session" and data.get("publicUrl"):
            # A URL is eligible only with a verified unfenced archive receipt.
            from factory.older.sync import log_url
            url = data["publicUrl"]
            digest = url.rsplit("/", 1)[-1].removesuffix(".jsonl.gz")
            if (not inputs.originals_home or not inputs.state_root or not wire._HEX64_RE.fullmatch(digest)
                    or url != log_url(data["id"], digest)):
                raise wire.ValidationError("unverified public trace destination")
        _decorate(row, view)
        released.append(row)
    assert_current(inputs.repo_root, view)
    return dataclasses.replace(bundle, git_sha=view["boundary"], rows=tuple(released))


def resume(repo):
    auth = ledger_reader.read_authority_snapshot(repo)
    if auth.mode != "active" or auth.reconciliation_lag or not auth.latest_event_id:
        raise wire.AuthorityPausedError("waiting for a reconciled writer")
    return dict(repository=auth.repository, baseline=auth.baseline_oid, journal=auth.journal_oid,
                eventSeq=auth.latest_seq, eventId=auth.latest_event_id)


def checked_anchor(repo, cursor):
    if not cursor:
        raise wire.SeedError("protected seed needs a writer cursor")
    auth = ledger_reader.read_authority_snapshot(repo)
    _, anchor = ledger_reader.read_ledger_batch(auth.ledger_path, after_seq=cursor["eventSeq"], limit=1)
    reason = ledger_reader.verify_history_continuity(
        repo, auth, stored_baseline=cursor, stored_seq=cursor["eventSeq"],
        stored_event_id=cursor["eventId"], anchor_event=anchor)
    if reason:
        raise wire.AuthorityPausedError(reason)


def inventory(repo, view, finding_assessments, types=None, *, state=None, originals=None):
    """A complete inventory is always scoped to independently approved inputs."""
    from . import readers
    inputs = readers.SourceInputs(repo_root=repo, git_sha=view["boundary"],
                                  finding_assessments=finding_assessments,
                                  state_root=state, originals_home=originals,
                                  ledger_path=ledger_reader.read_authority_snapshot(repo).ledger_path
                                  if originals else None)
    bundle = read(inputs, types, view)
    # Absence in the authorized tree is meaningful. In contrast, parse failures
    # must not be interpreted as a complete, empty replacement.
    if (any(bundle.coverage[k] == "partial" for k in ("job", "brief")) or
            any(n.startswith(("unreadable ", "review_candidates.joined failed", "queue.json unreadable",
                              "invalid or ambiguous site copy")) for n in bundle.diagnostics)):
        raise wire.ExportError("unreadable approved Viewer inputs")
    return bundle


def capture(repo, *, epoch, view):
    return dict(sha=view["boundary"], epoch=epoch, schema=wire.SCHEMA,
                source=dict(sha=view["boundary"], at=wire.format_protocol_ts(view["publishedAt"])),
                resume=resume(repo), line=view["commit"], disclosure=view, watermarks={},
                gaps=[], watcher=None, dependencies=[])


def recover(outbox, store):
    """Finish an interrupted rename, or undo its private reservation and re-render.

    No unsigned retained bytes are ever copied. A stale plan whose rename did
    not happen can be replaced without consuming public sequence numbers.
    """
    pending = store.get_meta_json("release_pending")
    if not pending:
        if store.list_batches(states=("prepared",)):
            raise wire.AuthorityPausedError("unprotected prior deliveries require a fresh epoch")
        return []
    batch = store.get_batch(pending["batch"])
    target = outbox.ready_dir(batch.lane, batch.batch_id)
    if target.exists():
        outbox._verify_existing_dir(target, batch)
        with store.transaction() as db:
            store.mark_batch_ready(batch.batch_id)
            store._set_meta(db, "release_pending", None)
        return [batch.batch_id]
    with store.transaction() as db:
        if batch.kind == "snapshot":
            db.execute("DELETE FROM records")
            db.execute("DELETE FROM dirty")
        else:
            db.execute("DELETE FROM records WHERE updated_seq>=?", (batch.seq_from,))
            db.executemany("INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?,?,?)", pending["prior"])
        db.execute("DELETE FROM batch_segments WHERE batch_id=?", (batch.batch_id,))
        db.execute("DELETE FROM batches WHERE batch_id=?", (batch.batch_id,))
        db.execute("DELETE FROM meta")
        db.executemany("INSERT INTO meta VALUES (?,?)", pending["meta"])
    return []


def _inputs(engine):
    return dict(assessments=engine.finding_assessments,
                fences=engine._stamp(engine.originals_home / "publication-fences"),
                publications=engine._stamp(engine.traces_state_root / "facts/publications.jsonl"))


def _publish(engine, view, apply, touched, before, after, inputs):
    store, outbox = engine.store, engine.outbox
    guard = current(engine.repo_root)
    guard.renderer()  # Fail before allocating even private sequence reservations without custody.
    if outbox.repo_root != engine.repo_root:
        raise wire.OutboxConflictError("outbox authority does not match the protected repository")
    with store.transaction() as db:
        meta = [list(row) for row in db.execute("SELECT k,v FROM meta")]
        prior = [list(row) for key in touched for row in db.execute(
            "SELECT * FROM records WHERE type=? AND key=?", key)]
        batch = apply(db)
        store._set_meta_json(db, "release", dict(generation=view["generation"], boundary=view["boundary"],
                                                 commit=view["commit"], paths=wire.logical_hash(view["paths"])))
        if batch is None:
            return None
        store._set_meta_json(db, "release_pending", dict(batch=batch.batch_id, meta=meta, prior=prior))
    authorization = guard.authorize(outbox.destination(batch), outbox.outputs(batch),
                                    generation=view["generation"], commit=view["commit"])

    def recheck(stage):
        if before:
            before(stage)
        if inputs != _inputs(engine):
            raise wire.AuthorityPausedError("trace custody changed, retry publication")

    outbox.materialize_batch(batch, authorization=authorization, before_rename_hook=recheck,
                             after_rename_hook=after)
    with store.transaction() as db:
        store.mark_batch_ready(batch.batch_id)
        store._set_meta(db, "release_pending", None)
    return batch


def initialize(engine, seed, destinations, view, dry_run, before, after):
    """Never adopt an arbitrary or previously signed seed under the current policy."""
    store, repo = engine.store, engine.repo_root
    checked_anchor(repo, seed.resume)
    inputs = _inputs(engine)
    bundle = inventory(repo, view, engine.finding_assessments,
                       state=engine.traces_state_root, originals=engine.originals_home)
    if (seed.incomplete or seed.source["at"] != wire.format_protocol_ts(view["publishedAt"])
            or wire.sha256_hex(wire.ndjson_bytes(bundle.rows)) != seed.descriptor["rowsSha256"]):
        raise wire.SeedError("seed differs from this authorized inventory, regenerate the snapshot")
    result = dict(epoch=seed.epoch, seedId=seed.seed_id, source=seed.source)
    if dry_run:
        return dict(result, status="dry-run")
    recover(engine.outbox, store)
    if store.is_initialized():
        if store.get_meta("seed_id") != seed.seed_id or not store.get_meta("release"):
            raise wire.SeedError("guarded publication requires a fresh epoch")
        return dict(result, status="noop", batchId=store.get_meta("snapshot_batch_id"))

    def apply(db):
        store._set_meta_json(db, "release_inputs", inputs)
        return store.adopt_seed(seed, destinations=destinations)[0]

    batch = _publish(engine, view, apply, (), before, after, inputs)
    return dict(result, status="adopted", batchId=batch.batch_id, materialized=True)


def update(engine, view, dry_run, force, ts, before, after):
    from . import readers
    from .records_engine import RecordsCycleResult
    store, repo = engine.store, engine.repo_root
    recovered = [] if dry_run else recover(engine.outbox, store)
    previous = store.get_meta_json("release")
    if not previous or store.publication_blocked():
        raise wire.AuthorityPausedError("initialize a fresh, authorized epoch")
    anchor = resume(repo)
    seq, identity = store.ledger_cursor()
    checked_anchor(repo, dict(store.baseline_identity(), eventSeq=seq, eventId=identity))
    fingerprint = _inputs(engine)
    result = RecordsCycleResult(status="dry-run" if dry_run else "noop", source_pin_sha=view["boundary"],
                                recovered_batches=recovered)
    kinds = set()
    if force or store.get_meta_json("release_inputs") != fingerprint:
        kinds.update(wire.RECORD_TYPES)
    if (previous["paths"] != wire.logical_hash(view["paths"]) or previous["boundary"] != view["boundary"]):
        kinds.update(EVIDENCE | {"case", "brief"})
    if previous["commit"] != view["commit"]:
        git = readers.GitPinned(repo, view["commit"])
        try:
            paths = git.diff_paths(previous["commit"])
        except (subprocess.CalledProcessError, wire.ExportError):
            # A superseded projection can be collected. Rebuild only from the current approved tree.
            kinds.update(wire.RECORD_TYPES)
        else:
            kinds.update(ledger_reader.classify_changed_paths(paths))
            kinds.add("commit-day")
            if any(p.startswith("verification/assembly/attempts/") for p in paths):
                kinds.add("job")
            if any(p.startswith(("llm-dlc/loops/", "llm-dlc/loop-summaries/")) for p in paths):
                kinds.update(RUNTIME | {"brief"})
    if anchor["eventSeq"] != seq:
        # Trace publication can change at a stationary Git pin.
        with current(repo).authority.ledger() as ledger:
            if ledger.db.execute("""SELECT 1 FROM events WHERE seq>? AND seq<=?
                                    AND kind IN ('TracePublished','TraceWithdrawn') LIMIT 1""",
                                 (seq, anchor["eventSeq"])).fetchone():
                kinds.update(TRACES | {"issue"})
    if not kinds:
        if not dry_run and (seq != anchor["eventSeq"] or previous["generation"] != view["generation"]):
            with store.transaction() as db:
                store._set_meta_json(db, "release", dict(previous, generation=view["generation"]))
                store.record_scan_progress(ledger_seq=anchor["eventSeq"], ledger_event_id=anchor["eventId"],
                                           writer_journal=anchor["journal"], dirty_items=[], now=ts)
        return result
    bundle = inventory(repo, view, engine.finding_assessments, kinds,
                       state=engine.traces_state_root, originals=engine.originals_home)
    old = {(kind, row.key): row.logical_hash for kind in kinds for row in store.list_records(kind)}
    rows = {(r["type"], r["key"]): r["data"] for r in bundle.rows}
    changed = [(t, k, d, ts) for (t, k), d in rows.items() if old.get((t, k)) != wire.logical_hash(d)]
    deleted = [(t, k, ts) for t, k in sorted(old.keys() - rows.keys())]
    result.planned_upserts = len(changed)
    result.planned_deletions = len(deleted)
    if dry_run:
        return result

    def apply(db):
        store._set_meta_json(db, "release_inputs", fingerprint)
        store.record_scan_progress(ledger_seq=anchor["eventSeq"], ledger_event_id=anchor["eventId"],
                                   writer_journal=anchor["journal"], dirty_items=[], now=ts)
        return store.apply_changes(source=dict(sha=view["boundary"], at=ts), update_source_pin=True,
                                   coverage=wire.default_coverage("complete"), upserts=changed,
                                   explicit_deletions=deleted, now=ts)

    batch = _publish(engine, view, apply, [r[:2] for r in changed + deleted], before, after, fingerprint)
    if batch:
        result.status = "emitted"
        result.batch_id, result.seq_from, result.seq_to = batch.batch_id, batch.seq_from, batch.seq_to
    return result


def rehearsal(root, repo, *, phase="domain", now=None):
    """Only for a local, already guarded fixture. Keep all state under the supplied private root."""
    from argparse import Namespace
    from viewer_snapshot import files, snapshot_command
    from . import live, outbox, records_engine, store
    from .activity import summary

    root, repo = Path(root).resolve(), Path(repo).resolve()
    guard = current(repo)
    guard.renderer()  # ephemeral rehearsal capability, never a real deployment
    view = selection(repo)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    epoch_path = root / "epoch"
    if not epoch_path.is_file():
        epoch_path.write_text(wire.new_epoch())
    epoch = epoch_path.read_text()
    ob = outbox.Outbox(root / "outbox", epoch, repo_root=repo)
    ts = now or wire.utc_now_ms()
    with store.LiveStore(root / "state", "dev", epoch, repo_root=repo) as ls:
        relay = live.LivePublisher(repo_root=repo, watcher_root=root / "watcher", outbox=ob, live_store=ls)
        inputs = [dict(mirror="itl-viewer-mirror/1", activity=summary(phase, ts))] if phase else []
        activity = relay.run_once(now=ts, extra_events=inputs).as_dict()
    dest = root / ("cut-" + str(view["generation"]))
    args = Namespace(command="capture", rev=view["boundary"], repo=repo, epoch=epoch,
                     watcher_root=None, state_root=None, originals_home=None, finding_assessments=True)
    with files.private(dest):
        snapshot_command.run(dest, args)
        args.command = "build"
        snapshot_command.run(dest, args)
        args.command = "verify"
        snapshot_command.run(dest, args)
    seed_dir = dest / "build/seed"
    with store.RecordsStore(root / "state", "dev", epoch, repo_root=repo) as rs:
        eng = records_engine.RecordsEngine(
            repo_root=repo, records_store=rs, outbox=ob, watcher_root=root / "watcher",
            originals_home=root / "originals", traces_state_root=root / "traces", finding_assessments=True)
        records = (eng.run_once(now=ts).as_dict() if rs.is_initialized() else
                   eng.init_from_seed(seed_dir, destinations=["dev"]))
        if {(r.type, r.key): r.data for r in wire.load_seed_dir(seed_dir).rows} != {
                (r.type, r.key): r.data for r in rs.list_records()}:
            raise wire.ExportError("clean snapshot differs from incremental release")
    return dict(epoch=epoch, outbox=str(ob.outbox_root), snapshot=str(seed_dir), records=records, live=activity)
