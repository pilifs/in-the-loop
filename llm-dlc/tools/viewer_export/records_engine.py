"""Continuous incremental records-lane exporter backed by writer ledger and pinned Git checkpoints."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any, Callable, Sequence

from . import ledger_reader
from . import outbox as _outbox
from . import readers
from . import store as _store
from . import wire


def _default_traces_state_root() -> Path:
    xdg = __import__("os").environ.get("XDG_STATE_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "state"
    return base / "llm-traces"


def _default_originals_home() -> Path:
    env = __import__("os").environ.get("ITL_ORIGINALS_HOME")
    if env:
        return Path(env)
    xdg = __import__("os").environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "in-the-loop" / "originals"


@dataclasses.dataclass
class RecordsCycleResult:
    status: str  # "emitted" | "noop" | "paused" | "dry-run"
    batch_id: str | None = None
    seq_from: int | None = None
    seq_to: int | None = None
    scanned_events: int = 0
    recovered_batches: list[str] = dataclasses.field(default_factory=list)
    source_pin_sha: str | None = None
    paused_reason: str | None = None
    notes: list[str] = dataclasses.field(default_factory=list)
    planned_upserts: int = 0
    planned_deletions: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "batchId": self.batch_id,
            "from": self.seq_from,
            "to": self.seq_to,
            "scannedEvents": self.scanned_events,
            "recoveredBatches": self.recovered_batches,
            "sourcePinSha": self.source_pin_sha,
            "pausedReason": self.paused_reason,
            "plannedUpserts": self.planned_upserts,
            "plannedDeletions": self.planned_deletions,
            "notes": self.notes,
        }


class RecordsEngine:
    """Drives the records lane: seed adoption, ledger scan, checkpoint diffing, runtime refresh, atomic outbox."""

    def __init__(
        self,
        *,
        repo_root: Path,
        outbox: _outbox.Outbox,
        records_store: _store.RecordsStore,
        watcher_root: Path | None = None,
        traces_state_root: Path | None = None,
        originals_home: Path | None = None,
        allow_dev_only: bool = False,
        home_dir: str | None = None,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.outbox = outbox
        self.store = records_store
        self.watcher_root = readers.resolve_watcher_root(self.repo_root, watcher_root)
        self.traces_state_root = (
            Path(traces_state_root) if traces_state_root is not None else _default_traces_state_root()
        )
        self.originals_home = (
            Path(originals_home) if originals_home is not None else _default_originals_home()
        )
        self.allow_dev_only = allow_dev_only
        self.home_dir = home_dir

    def init_from_seed(
        self,
        seed_dir: Path,
        *,
        destinations: Sequence[str] = (),
        accept_incomplete: bool = False,
        dry_run: bool = False,
        now: str | None = None,
        before_rename_hook: Callable[[Path], None] | None = None,
        after_rename_hook: Callable[[Path], None] | None = None,
    ) -> dict[str, Any]:
        seed = wire.load_seed_dir(seed_dir, allow_dev_only=self.allow_dev_only)
        if dry_run:
            return {
                "status": "dry-run",
                "seedId": seed.seed_id,
                "epoch": seed.epoch,
                "rows": len(seed.rows),
                "source": seed.source,
                "coverage": seed.coverage,
                "incomplete": seed.incomplete,
                "resume": seed.resume,
            }
        stored, newly_adopted = self.store.adopt_seed(
            seed,
            destinations=destinations,
            accept_incomplete=accept_incomplete,
            allow_dev_only=self.allow_dev_only,
            now=now,
        )
        materialized = self.outbox.materialize_batch(
            stored,
            before_rename_hook=before_rename_hook,
            after_rename_hook=after_rename_hook,
        )
        self.store.mark_batch_ready(stored.batch_id, at=now)
        return {
            "status": "adopted" if newly_adopted else "noop",
            "seedId": seed.seed_id,
            "epoch": seed.epoch,
            "batchId": stored.batch_id,
            "from": stored.seq_from,
            "to": stored.seq_to,
            "materialized": materialized,
            "shadowMode": self.store.shadow_mode(),
            "pausedReason": self.store.paused_reason(),
        }

    def run_once(
        self,
        *,
        dry_run: bool = False,
        force_reconcile: bool = False,
        scan_limit: int = 500,
        now: str | None = None,
        before_rename_hook: Callable[[Path], None] | None = None,
        after_rename_hook: Callable[[Path], None] | None = None,
    ) -> RecordsCycleResult:
        """Execute one bounded, restart-safe records export cycle."""
        ts = now or wire.utc_now_ms()
        notes: list[str] = []

        if not self.store.is_initialized():
            raise wire.ExportError("records lane not initialized; run init --seed first")

        recovered: list[str] = []
        if not dry_run:
            recovered = self.outbox.recover_pending(
                self.store,
                before_rename_hook=before_rename_hook,
                after_rename_hook=after_rename_hook,
            )

        paused = self.store.paused_reason()
        if paused:
            return RecordsCycleResult(
                status="paused",
                recovered_batches=recovered,
                source_pin_sha=self.store.source_pin()["sha"],
                paused_reason=paused,
                notes=["records lane is paused; run reconcile --reanchor after verifying authority"],
            )

        # 1. Short read-only authority & ledger snapshot (closed before any Git/disk work!).
        auth = ledger_reader.read_authority_snapshot(self.repo_root)
        stored_seq, stored_event_id = self.store.ledger_cursor()
        stored_baseline = self.store.baseline_identity()
        events, anchor = ledger_reader.read_ledger_batch(
            auth.ledger_path, after_seq=stored_seq, limit=scan_limit
        )

        # 2. Verify baseline identity, journal ancestry, and cursor event ID on restart.
        pause_reason = ledger_reader.verify_history_continuity(
            self.repo_root,
            auth,
            stored_baseline=stored_baseline,
            stored_seq=stored_seq,
            stored_event_id=stored_event_id,
            anchor_event=anchor,
        )
        if pause_reason:
            if not dry_run:
                self.store.set_paused(pause_reason)
            return RecordsCycleResult(
                status="paused",
                recovered_batches=recovered,
                source_pin_sha=self.store.source_pin()["sha"],
                paused_reason=pause_reason,
                notes=[pause_reason],
            )

        # 3. Coalesce scanned bursts and persist cursor + durable invalidations together.
        new_dirty = ledger_reader.coalesce_ledger_events(events) if events else []
        new_seq = int(events[-1]["seq"]) if events else stored_seq
        new_event_id = str(events[-1]["id"]) if events else stored_event_id

        if events and not dry_run:
            self.store.record_scan_progress(
                ledger_seq=new_seq,
                ledger_event_id=new_event_id,
                writer_journal=auth.journal_oid,
                dirty_items=new_dirty,
                now=ts,
            )

        # Gather active dirty work (including newly scanned items for dry-run).
        dirty_rows = self.store.list_dirty()
        if dry_run and new_dirty:
            for k, t, d in new_dirty:
                dirty_rows.append({"id": -1, "kind": k, "target": t, "detail": d})

        # 4. Determine public checkpoint target (NEVER release uncheckpointed local landings!).
        prev_pin = self.store.source_pin()["sha"]
        prev_pin_at = self.store.source_pin()["at"] or ts
        assert prev_pin is not None

        checkpoint_dirty = [r for r in dirty_rows if r["kind"] == "checkpoint"]
        target_pin_sha = prev_pin
        checkpoint_advanced = False
        resolved_dirty_ids: list[int] = []

        if checkpoint_dirty:
            cand = checkpoint_dirty[-1]["detail"].get("after")
            if isinstance(cand, str) and len(cand) == 40:
                if cand == prev_pin:
                    resolved_dirty_ids.extend(r["id"] for r in checkpoint_dirty if r["id"] > 0)
                elif ledger_reader.is_ancestor(self.repo_root, prev_pin, cand):
                    target_pin_sha = cand
                    checkpoint_advanced = True
                    resolved_dirty_ids.extend(r["id"] for r in checkpoint_dirty if r["id"] > 0)
                    # Clear landed pending-checkpoint markers now covered by this checkpoint.
                    resolved_dirty_ids.extend(
                        r["id"] for r in dirty_rows if r["kind"] == "landed" and r["id"] > 0
                    )
                else:
                    reason = (
                        f"confirmed checkpoint {cand[:12]} is not a descendant of "
                        f"exported source pin {prev_pin[:12]}"
                    )
                    if not dry_run:
                        self.store.set_paused(reason)
                    return RecordsCycleResult(
                        status="paused",
                        scanned_events=len(events),
                        recovered_batches=recovered,
                        source_pin_sha=prev_pin,
                        paused_reason=reason,
                        notes=[reason],
                    )

        # 5. Execute data dependencies on pinned Git commit + runtime sources.
        git = readers.GitPinned(self.repo_root, target_pin_sha)
        pin_commit_at = git.commit_at() if checkpoint_advanced else prev_pin_at
        coverage = dict(self.store.coverage())
        upserts: dict[tuple[str, str], tuple[dict[str, Any], str]] = {}
        explicit_deletions: dict[tuple[str, str], str] = {}
        complete_types: set[str] = set()
        allow_seed_prune_types: set[str] = set()

        # Track whether any non-checkpoint runtime/trace/view trigger exists.
        view_dirty = [r for r in dirty_rows if r["kind"] == "view"]
        trace_dirty = [r for r in dirty_rows if r["kind"] == "trace"]
        runtime_dirty = [r for r in dirty_rows if r["kind"] == "runtime"]

        diff_paths: list[str] = []
        changed_cats: set[str] = set()
        if checkpoint_advanced:
            diff_paths = git.diff_paths(prev_pin, target_pin_sha)
            changed_cats = ledger_reader.classify_changed_paths(diff_paths)
            notes.append(
                f"checkpoint advanced {prev_pin[:12]}..{target_pin_sha[:12]} ({len(diff_paths)} changed paths)"
            )

        # 5a. Runtime queue/family/case (read with explicit presence check!).
        q_bundle = readers.read_queue_bundle(
            git,
            self.watcher_root,
            include_dev_only=self.allow_dev_only,
            home_dir=self.home_dir,
        )
        notes.extend(q_bundle["notes"])
        queue_sessions: dict[str, Any] = {}
        if q_bundle["available"]:
            queue_sessions = q_bundle["sessions"]
            if q_bundle["queue"] is not None:
                qk, qd = q_bundle["queue"]
                upserts[("queue", qk)] = (qd, ts)
                coverage["queue"] = "complete"
                complete_types.add("queue")
            for fk, fd in q_bundle["families"]:
                upserts[("family", fk)] = (fd, ts)
            coverage["family"] = "complete"
            complete_types.add("family")
            allow_seed_prune_types.add("family")
            for ck, cd in q_bundle["cases"]:
                upserts[("case", ck)] = (cd, ts)
            coverage["case"] = "complete"
            complete_types.add("case")
            allow_seed_prune_types.add("case")
        else:
            # Missing/corrupt queue.json: NEVER infer deletions, keep unrelated valid data available!
            coverage["queue"] = "unavailable"
            coverage["family"] = "unavailable"
            coverage["case"] = "unavailable"

        # 5b. Briefs (when queue/cases or brief paths changed or force_reconcile).
        if force_reconcile or checkpoint_advanced or q_bundle["available"] or ("brief" in changed_cats):
            if q_bundle["available"] or checkpoint_advanced or force_reconcile:
                br_rows, br_cov, br_notes = readers.read_briefs(
                    git,
                    q_bundle["cases"] if q_bundle["available"] else [
                        (r.key, r.data) for r in self.store.list_records("case")
                    ],
                    home_dir=self.home_dir,
                )
                notes.extend(br_notes)
                if br_rows or br_cov == "complete":
                    coverage["brief"] = br_cov
                    for bk, bd in br_rows:
                        upserts[("brief", bk)] = (bd, pin_commit_at)
                    if br_cov == "complete":
                        complete_types.add("brief")

        # 5c. Verified changes (rebuilds whole affected change across assessments & examples).
        if force_reconcile or ("change" in changed_cats):
            existing_changes = self.store.list_records("change")
            existing_verified_at = {r.key: r.data.get("verifiedAt") for r in existing_changes}
            if force_reconcile:
                ch_rows, ch_cov, ch_notes = readers.read_changes(
                    git,
                    existing_verified_at=existing_verified_at,
                    include_dev_only=self.allow_dev_only,
                    home_dir=self.home_dir,
                )
                notes.extend(ch_notes)
                if ch_rows or ch_cov == "complete":
                    coverage["change"] = ch_cov
                    for ck, cd in ch_rows:
                        upserts[("change", ck)] = (cd, pin_commit_at)
                    if ch_cov == "complete":
                        complete_types.add("change")
            else:
                affected_cids = readers.affected_change_ids_from_paths(git, diff_paths)
                if affected_cids:
                    ch_rows, _ch_cov, ch_notes = readers.read_changes(
                        git,
                        only_change_ids=affected_cids,
                        existing_verified_at=existing_verified_at,
                        include_dev_only=self.allow_dev_only,
                        home_dir=self.home_dir,
                    )
                    notes.extend(ch_notes)
                    found_cids = {ck for ck, _cd in ch_rows}
                    for ck, cd in ch_rows:
                        upserts[("change", ck)] = (cd, pin_commit_at)
                    # Only explicitly delete a non-seed change if all its reviews/examples vanished.
                    if coverage.get("change") == "complete":
                        for gone_cid in sorted(affected_cids - found_cids):
                            rec = self.store.get_record("change", gone_cid)
                            if rec is not None and rec.origin != "seed":
                                explicit_deletions[("change", gone_cid)] = pin_commit_at

        # 5d. Review candidates & findings register (pinned review_candidates.joined).
        if force_reconcile or ("issue" in changed_cats):
            iss_rows, iss_cov, iss_notes = readers.read_issues(
                git, include_dev_only=self.allow_dev_only, home_dir=self.home_dir
            )
            notes.extend(iss_notes)
            if iss_cov == "complete":
                coverage["issue"] = "complete"
                for ik, idata in iss_rows:
                    upserts[("issue", ik)] = (idata, pin_commit_at)
                complete_types.add("issue")
                allow_seed_prune_types.add("issue")

        # 5e. Sessions, usage-day attribution, trace-archive & withdrawal fences!
        # Also detect newly created withdrawal fences on disk even if no Git commit or ledger event ran!
        fenced_sessions = self._detect_newly_fenced_sessions()
        changed_session_ids: set[str] = set(fenced_sessions)
        for p in diff_paths:
            if p.startswith("llm-dlc/traces/") and p.endswith(("/manifest.json", "/metrics.json")):
                parts = p.split("/")
                if len(parts) >= 4:
                    changed_session_ids.add(parts[2])
        for td in trace_dirty:
            sid = td["detail"].get("session")
            if isinstance(sid, str) and sid:
                changed_session_ids.add(sid)
        # Dependent session.queue join updates: check sessions whose queue.worked changed.
        if q_bundle["available"]:
            for sid in queue_sessions.keys():
                rec = self.store.get_record("session", sid)
                if rec is not None:
                    changed_session_ids.add(sid)

        if force_reconcile or changed_session_ids or trace_dirty or any(
            v["target"] == "projection/metrics" for v in view_dirty
        ):
            full_sess_scan = force_reconcile or (
                not changed_session_ids and any(v["target"] == "projection/metrics" for v in view_dirty)
            )
            sb = readers.read_sessions_bundle(
                git,
                queue_sessions=queue_sessions,
                state_root=self.traces_state_root,
                originals_home=self.originals_home,
                ledger_path=auth.ledger_path,
                only_session_ids=None if full_sess_scan else changed_session_ids,
                include_dev_only=self.allow_dev_only,
                home_dir=self.home_dir,
            )
            if full_sess_scan:
                for sk, sd in sb["sessions"]:
                    upserts[("session", sk)] = (sd, pin_commit_at if checkpoint_advanced else ts)
                for uk, ud in sb["usageDays"]:
                    upserts[("usage-day", uk)] = (ud, pin_commit_at if checkpoint_advanced else ts)
                ak, ad = sb["archive"]
                upserts[("trace-archive", ak)] = (ad, pin_commit_at if checkpoint_advanced else ts)
                coverage["session"] = "complete"
                coverage["usage-day"] = "complete"
                coverage["trace-archive"] = "complete"
                complete_types.update(("session", "usage-day", "trace-archive"))
                if not dry_run:
                    for sid, contribs in sb["contributions"].items():
                        self.store.replace_session_usage(sid, contribs)
                    with self.store.transaction() as db:
                        self.store._set_meta(db, "usage_index_primed", "1")
            else:
                # Incremental session update: update changed sessions, recompute old + new usage-day buckets,
                # and recompute trace-archive from the indexed session table!
                affected_buckets: set[str] = set()
                # Ensure session_usage table is primed from existing sessions if empty and we are updating usage.
                if not dry_run:
                    self._ensure_usage_index_primed(prev_pin if checkpoint_advanced else target_pin_sha)
                    for sid, contribs in sb["contributions"].items():
                        affected_buckets.update(self.store.replace_session_usage(sid, contribs))
                    # Also handle deleted sessions (absent at new_pin).
                    found_sids = {sk for sk, _sd in sb["sessions"]}
                    for sid in sorted(changed_session_ids - found_sids):
                        rec = self.store.get_record("session", sid)
                        if rec is not None and rec.origin != "seed" and coverage.get("session") == "complete":
                            explicit_deletions[("session", sid)] = pin_commit_at
                            affected_buckets.update(self.store.replace_session_usage(sid, []))

                for sk, sd in sb["sessions"]:
                    item_at = pin_commit_at if checkpoint_advanced else ts
                    upserts[("session", sk)] = (sd, item_at)

                if affected_buckets and not dry_run:
                    agg = self.store.aggregate_usage_buckets(sorted(affected_buckets))
                    for bk, val in agg.items():
                        if val is None:
                            if coverage.get("usage-day") == "complete":
                                explicit_deletions[("usage-day", bk)] = pin_commit_at if checkpoint_advanced else ts
                        else:
                            upserts[("usage-day", bk)] = (val, pin_commit_at if checkpoint_advanced else ts)

                # Recompute trace-archive from existing indexed sessions merged with updated sessions.
                if sb["sessions"]:
                    archive_data = self._recompute_trace_archive(
                        updated_sessions=dict(sb["sessions"]),
                        deleted_sessions={k for t, k in explicit_deletions if t == "session"},
                        default_base=sb["archive"][1]["publicBase"],
                    )
                    upserts[("trace-archive", "archive")] = (
                        archive_data,
                        pin_commit_at if checkpoint_advanced else ts,
                    )

        # 5f. Commit-day (strictly counted once per unique commit on confirmed public checkpoint!).
        if force_reconcile:
            for dk, dd in readers.read_commit_days(git):
                upserts[("commit-day", dk)] = (dd, pin_commit_at)
            coverage["commit-day"] = "complete"
            complete_types.add("commit-day")
        elif checkpoint_advanced:
            existing_cd = {r.key: r.data for r in self.store.list_records("commit-day")}
            for dk, dd in readers.read_commit_days(
                git, since_sha=prev_pin, existing_days=existing_cd
            ):
                upserts[("commit-day", dk)] = (dd, pin_commit_at)

        # 5g. Jobs (layout-aware, lifecycle facets, NEVER rescan full job tree on heartbeat!).
        if force_reconcile:
            j_rows, j_cov, j_notes = readers.read_jobs(
                git, include_dev_only=self.allow_dev_only, home_dir=self.home_dir
            )
            notes.extend(j_notes)
            if j_rows or j_cov == "complete":
                coverage["job"] = j_cov
                for jk, jd in j_rows:
                    upserts[("job", jk)] = (jd, pin_commit_at)
                if j_cov == "complete":
                    complete_types.add("job")
        elif "job" in changed_cats:
            affected_jids = readers.affected_job_ids_from_paths(diff_paths)
            if affected_jids:
                j_rows, _j_cov, j_notes = readers.read_jobs(
                    git,
                    only_job_ids=affected_jids,
                    include_dev_only=self.allow_dev_only,
                    home_dir=self.home_dir,
                )
                notes.extend(j_notes)
                for jk, jd in j_rows:
                    upserts[("job", jk)] = (jd, pin_commit_at)

        # 5h. Incremental landings (truncation/rotation aware, complete lines, continuation folding).
        existing_cursors: dict[str, dict[str, Any]] = {}
        if not force_reconcile:
            base_dir = self.watcher_root / "llm-dlc" / "loop-summaries"
            if base_dir.is_dir():
                for child in sorted(base_dir.iterdir()):
                    lp = child / "landings.jsonl"
                    if lp.is_file():
                        rel = lp.relative_to(self.watcher_root).as_posix()
                        cur = self.store.get_file_cursor(rel)
                        if cur is not None:
                            existing_cursors[rel] = cur
        l_rows, new_cursors, l_cov, l_notes = readers.read_landings(
            self.watcher_root,
            file_cursors=existing_cursors,
            include_dev_only=self.allow_dev_only,
            home_dir=self.home_dir,
        )
        notes.extend(l_notes)
        if l_cov == "complete":
            coverage["landing"] = "complete"
            for lk, ld in l_rows:
                upserts[("landing", lk)] = (ld, ts)
            if not dry_run:
                for rel, cinfo in new_cursors.items():
                    self.store.set_file_cursor(
                        rel,
                        inode=cinfo["inode"],
                        size=cinfo["size"],
                        offset=cinfo["offset"],
                        state=cinfo["state"],
                    )

        # 5i. Site copy (pinned llm-dlc/site/copy.json when present; never silently delete seed).
        if force_reconcile or ("site-copy" in changed_cats):
            sc_rows, sc_cov, sc_notes = readers.read_site_copy(git, home_dir=self.home_dir)
            notes.extend(sc_notes)
            if sc_cov == "complete":
                coverage["site-copy"] = "complete"
                for sk, sd in sc_rows:
                    upserts[("site-copy", sk)] = (sd, pin_commit_at)
                complete_types.add("site-copy")
                allow_seed_prune_types.add("site-copy")
            elif force_reconcile and not self.store.list_records("site-copy"):
                coverage["site-copy"] = "unavailable"

        # Mark resolved runtime/trace/view dirty entries.
        resolved_dirty_ids.extend(r["id"] for r in trace_dirty if r["id"] > 0)
        resolved_dirty_ids.extend(r["id"] for r in runtime_dirty if r["id"] > 0)
        resolved_dirty_ids.extend(
            r["id"]
            for r in view_dirty
            if r["id"] > 0
            and (
                not r["detail"].get("revision")
                or ledger_reader.is_ancestor(self.repo_root, r["detail"]["revision"], target_pin_sha)
            )
        )

        upsert_list = [(t, k, d, item_at) for (t, k), (d, item_at) in sorted(upserts.items())]
        del_list = [(t, k, del_at) for (t, k), del_at in sorted(explicit_deletions.items())]

        if dry_run:
            # Compute how many rows would actually change without writing anything.
            changed_u = 0
            for t, k, d, _at in upsert_list:
                rec = self.store.get_record(t, k)
                if rec is None or rec.logical_hash != wire.logical_hash(d):
                    changed_u += 1
            return RecordsCycleResult(
                status="dry-run",
                scanned_events=len(events),
                source_pin_sha=target_pin_sha,
                planned_upserts=changed_u,
                planned_deletions=len(del_list),
                notes=notes,
            )

        batch_source = {
            "sha": target_pin_sha,
            "at": pin_commit_at if checkpoint_advanced else ts,
        }
        stored_batch = self.store.apply_changes(
            source=batch_source,
            coverage=coverage,
            upserts=upsert_list,
            complete_types=sorted(complete_types),
            allow_seed_prune_types=sorted(allow_seed_prune_types),
            explicit_deletions=del_list,
            clear_dirty_ids=sorted(set(resolved_dirty_ids)),
            update_source_pin=checkpoint_advanced,
            allow_dev_only=self.allow_dev_only,
            now=ts,
        )
        if stored_batch is None:
            return RecordsCycleResult(
                status="noop",
                scanned_events=len(events),
                recovered_batches=recovered,
                source_pin_sha=target_pin_sha,
                notes=notes,
            )

        self.outbox.materialize_batch(
            stored_batch,
            before_rename_hook=before_rename_hook,
            after_rename_hook=after_rename_hook,
        )
        self.store.mark_batch_ready(stored_batch.batch_id, at=ts)
        return RecordsCycleResult(
            status="emitted",
            batch_id=stored_batch.batch_id,
            seq_from=stored_batch.seq_from,
            seq_to=stored_batch.seq_to,
            scanned_events=len(events),
            recovered_batches=recovered,
            source_pin_sha=target_pin_sha,
            planned_upserts=len(upsert_list),
            planned_deletions=len(del_list),
            notes=notes,
        )

    def _ensure_usage_index_primed(self, base_sha: str) -> None:
        """Prime session_usage from base_sha once so incremental attribution changes update both old and new buckets."""
        if self.store.get_meta("usage_index_primed") == "1":
            return
        base_git = readers.GitPinned(self.repo_root, base_sha)
        sb = readers.read_sessions_bundle(
            base_git,
            queue_sessions={},
            state_root=self.traces_state_root,
            originals_home=self.originals_home,
            include_dev_only=self.allow_dev_only,
            home_dir=self.home_dir,
        )
        for sid, contribs in sb["contributions"].items():
            self.store.replace_session_usage(sid, contribs)
        with self.store.transaction() as db:
            self.store._set_meta(db, "usage_index_primed", "1")

    def _detect_newly_fenced_sessions(self) -> set[str]:
        """Scan publication-fences/*.withdrawn against indexed sessions not yet withheld."""
        fdir = self.originals_home / "publication-fences"
        if not fdir.is_dir():
            return set()
        fence_stems = {
            p.name[: -len(".withdrawn")]
            for p in fdir.iterdir()
            if p.is_file() and p.name.endswith(".withdrawn")
        }
        if not fence_stems:
            return set()
        affected: set[str] = set()
        # Check every indexed session whose archiveState is not already withheld.
        pub_facts, resealed = readers._load_publication_facts(self.traces_state_root)
        git_pin = self.store.source_pin()["sha"]
        git = readers.GitPinned(self.repo_root, git_pin) if git_pin else None
        for rec in self.store.list_records("session"):
            if rec.data.get("archiveState") == "withheld":
                continue
            sid = rec.key
            sha = None
            log_obj = rec.data.get("log")
            if isinstance(log_obj, dict) and log_obj.get("sha256"):
                sha = str(log_obj["sha256"])
            elif git is not None:
                m = git.read_json(f"llm-dlc/traces/{sid}/manifest.json")
                if isinstance(m, dict) and isinstance(m.get("log"), dict) and m["log"].get("sha256"):
                    sha = str(m["log"]["sha256"])
            if not sha:
                continue
            rep = resealed.get((sid, sha), sha)
            if (
                readers.trace_destination(sid, sha) in fence_stems
                or readers.trace_destination(sid, rep) in fence_stems
            ):
                affected.add(sid)
        return affected

    def _recompute_trace_archive(
        self,
        *,
        updated_sessions: dict[str, dict[str, Any]],
        deleted_sessions: set[str],
        default_base: str,
    ) -> dict[str, Any]:
        existing_archive = self.store.get_record("trace-archive", "archive")
        base = (
            existing_archive.data.get("publicBase", default_base)
            if existing_archive
            else default_base
        )
        all_sessions: dict[str, dict[str, Any]] = {
            r.key: r.data for r in self.store.list_records("session")
        }
        for k in deleted_sessions:
            all_sessions.pop(k, None)
        all_sessions.update(updated_sessions)
        latest_gzip = sum(
            int((s.get("log") or {}).get("gzipBytes") or 0)
            for s in all_sessions.values()
            if isinstance(s.get("log"), dict)
        )
        return {
            "sessions": len(all_sessions),
            "latestGzipBytes": latest_gzip,
            "publicBase": base,
        }
