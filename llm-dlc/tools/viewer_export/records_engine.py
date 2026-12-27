"""Continuous incremental records-lane exporter backed by writer ledger and pinned Git checkpoints."""

from __future__ import annotations

import dataclasses
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable, Sequence

from . import disclosure, ledger_reader
from . import outbox as _outbox
from . import readers, coverage_policy, finding_records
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
    work: dict[str, int] = dataclasses.field(default_factory=dict)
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
            "work": self.work,
        }


def check_assessment_mode(seed, enabled):
    if not enabled and any(r.type == "issue" and "assessment" in r.data for r in seed.rows):
        raise wire.SeedError("this seed contains finding assessments and requires --finding-assessments")


class HistoryRecords:
    """Disposable records projection. No writer ledger, outbox, host lookup or delivery."""

    def __init__(self, git, repository, history, previous=None):
        from viewer_invalidations import history_changes

        self._history = history
        if previous is not None and previous._history.pin.repo != repository:
            previous = None
        self._versions = history.versions()
        changed, removed, categories = history_changes(previous._versions if previous else {}, self._versions)
        # Pending evidence can change coverage without changing any public row.
        if previous is None or previous._history.partial != history.partial:
            categories.update(("session", "usage-day", "trace-archive"))
        selected = changed if previous else None
        batch = readers.read_sessions_bundle(git, history=history, repository=repository, only_session_ids=selected)
        sessions = dict(previous._sessions) if previous else {}
        contributions = dict(previous._contributions) if previous else {}
        for sid in removed:
            del sessions[sid], contributions[sid]
        sessions.update(batch["sessions"])
        contributions.update(batch["contributions"])
        if sessions.keys() != self._versions.keys() or contributions.keys() != sessions.keys():
            raise wire.ValidationError("incomplete session projection")
        self._sessions, self._contributions = sessions, contributions
        self._days = readers._usage_days(contributions)
        self._archive = dict(batch["archive"][1], sessions=len(sessions),
                             latestGzipBytes=sum(s["log"]["gzipBytes"] for s in sessions.values()))
        self.invalidated = categories
        self.work = dict(sessionRowsRead=len(batch["sessions"]), removed=len(removed),
                         fullSessionScans=int(previous is None))
        history.check()

    def read(self):
        result = {"session": self._sessions, "usage-day": dict(self._days), "trace-archive": {"archive": self._archive}}
        for kind, records in result.items():
            for key, data in records.items():
                wire.validate_record_key(kind, key, data)
                wire.validator().validate_element(kind, data, forbid_dev_only=True)
                wire.assert_no_secrets(data, label=kind)
        self._history.check()
        return deepcopy(result)

    @property
    def coverage(self):
        self._history.check()
        return "partial" if self._history.partial else "complete"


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
        finding_assessments: bool = False,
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
        self.finding_assessments = finding_assessments
        self.home_dir = home_dir
        self._case_history = None

    def recovery_allowed(self):
        """Check the durable cursor before exposing a retained batch, including on CLI recovery."""
        if not self.store.is_initialized() or self.store.publication_blocked():
            return False
        if disclosure.selection(self.repo_root):
            return bool(self.store.get_meta("release"))
        auth = ledger_reader.read_authority_snapshot(self.repo_root)
        seq, identity = self.store.ledger_cursor()
        _, anchor = ledger_reader.read_ledger_batch(auth.ledger_path, after_seq=seq, limit=1)
        reason = ledger_reader.verify_history_continuity(
            self.repo_root, auth, stored_baseline=self.store.baseline_identity(),
            stored_seq=seq, stored_event_id=identity, anchor_event=anchor)
        if not reason and not ledger_reader.is_ancestor(self.repo_root, self.store.source_pin()["sha"], auth.line_sha):
            reason = "snapshot is outside the canonical writer line"
        if reason:
            self.store.set_paused(reason)
            return False
        return auth.mode == "active" and not auth.reconciliation_lag

    def init_from_seed(
        self,
        seed_dir: Path,
        *,
        destinations: Sequence[str] = (),
        decision: dict | None = None,
        dry_run: bool = False,
        now: str | None = None,
        before_rename_hook: Callable[[Path], None] | None = None,
        after_rename_hook: Callable[[Path], None] | None = None,
    ) -> dict[str, Any]:
        seed = wire.load_seed_dir(seed_dir, allow_dev_only=self.allow_dev_only)
        check_assessment_mode(seed, self.finding_assessments)
        if view := disclosure.selection(self.repo_root, seed.source["sha"]):
            return disclosure.initialize(self, seed, destinations, view, dry_run, before_rename_hook, after_rename_hook)
        if decision is not None:
            coverage_policy.authorize(seed, decision, self.store.environment, destinations, self.repo_root)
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
        self.outbox.claim(self.store.owner)
        with self.store.transaction() as db:
            stored, newly_adopted = self.store.adopt_seed(
                seed, destinations=destinations, accept_incomplete=decision is not None,
                allow_dev_only=self.allow_dev_only, now=now)
            if decision is not None:
                self.store._set_meta_json(db, "coverage_decision", decision)
        materialized = False
        if stored.state != "reclaimed" and self.recovery_allowed():
            materialized = self.outbox.materialize_batch(
                stored, before_rename_hook=before_rename_hook, after_rename_hook=after_rename_hook)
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
        reanchor: bool = False,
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

        if view := disclosure.selection(self.repo_root):
            return disclosure.update(self, view, dry_run, force_reconcile or reanchor, ts,
                                     before_rename_hook, after_rename_hook)
        if self.store.get_meta("release"):
            raise wire.AuthorityPausedError("protected epoch lost its publication authority")
        recovered: list[str] = []
        paused = self.store.paused_reason()
        decision = self.store.get_meta_json("coverage_decision", None)
        if decision and wire.parse_iso_datetime(ts) >= wire.parse_iso_datetime(decision["expires"]):
            raise wire.ExportError("coverage authorization expired, take a fresh cut")
        if self.store.shadow_mode() or (paused and not reanchor):
            return RecordsCycleResult(
                status="paused", source_pin_sha=self.store.source_pin()["sha"],
                paused_reason=paused or "incomplete seed in shadow mode",
                notes=["Resolve coverage and verify a fresh seed before publication."],
            )
        if reanchor:
            force_reconcile = True

        # 1. Short read-only authority & ledger snapshot (closed before any Git/disk work!).
        auth = ledger_reader.read_authority_snapshot(self.repo_root)
        stored_seq, stored_event_id = self.store.ledger_cursor()
        stored_baseline = self.store.baseline_identity()
        events, anchor = ledger_reader.read_ledger_batch(
            auth.ledger_path, after_seq=stored_seq, limit=scan_limit
        )

        events = [event for event in events if event["seq"] <= auth.latest_seq]

        # 2. Verify baseline identity, journal ancestry, and cursor event ID on restart.
        pause_reason = ledger_reader.verify_history_continuity(
            self.repo_root,
            auth,
            stored_baseline=stored_baseline,
            stored_seq=stored_seq,
            stored_event_id=stored_event_id,
            anchor_event=anchor,
        )
        if reanchor:
            if (not auth.configured or not auth.repository or not auth.baseline_oid or not auth.line_sha
                    or not auth.journal_oid or not auth.ledger_path or auth.reconciliation_lag
                    or auth.mode != "active"):
                raise wire.ExportError("re-anchor requires an active, reconciled writer")
            checkpoint = ledger_reader.confirmed_checkpoint(auth)
            if not checkpoint:
                raise wire.ExportError("no confirmed develop checkpoint for recovery")
            target = wire.validate_sha40(checkpoint.get("after"))
            if not ledger_reader.is_ancestor(self.repo_root, target, auth.line_sha):
                raise wire.ExportError("confirmed checkpoint is outside the canonical line")
            pause_reason = None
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

        if auth.mode != "active" or auth.reconciliation_lag:
            return RecordsCycleResult(status="paused", source_pin_sha=self.store.source_pin()["sha"],
                                      paused_reason="waiting for active, reconciled writer")
        if (not reanchor and self.store.get_meta("checked_line") != auth.line_sha
                and not ledger_reader.is_ancestor(self.repo_root, self.store.source_pin()["sha"], auth.line_sha)):
            reason = "exported checkpoint is outside the canonical writer line"
            if not dry_run:
                self.store.set_paused(reason)
            return RecordsCycleResult(status="paused", paused_reason=reason)
        if not dry_run and not reanchor:
            recovered = self.outbox.recover_pending(
                self.store, before_rename_hook=before_rename_hook, after_rename_hook=after_rename_hook)

        # 3. Coalesce scanned bursts and persist cursor + durable invalidations together.
        new_dirty = ledger_reader.coalesce_ledger_events(events) if events else []
        new_seq = int(events[-1]["seq"]) if events else stored_seq
        new_event_id = str(events[-1]["id"]) if events else stored_event_id

        if events and not dry_run and not reanchor:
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
        if reanchor:
            checkpoint_dirty = [{"id": -1, "detail": checkpoint}]
        elif force_reconcile and new_seq == auth.latest_seq:
            # Repair a missed invalidation without skipping unscanned ledger positions.
            latest = ledger_reader.confirmed_checkpoint(auth)
            if latest and ledger_reader.is_ancestor(self.repo_root, prev_pin, latest.get("after")):
                checkpoint_dirty.append({"id": -1, "detail": latest})
        target_pin_sha = prev_pin
        checkpoint_advanced = False
        resolved_dirty_ids = [r["id"] for r in dirty_rows] if reanchor else []

        if checkpoint_dirty:
            cand = checkpoint_dirty[-1]["detail"].get("after")
            if isinstance(cand, str) and len(cand) == 40:
                if cand == prev_pin:
                    resolved_dirty_ids.extend(r["id"] for r in checkpoint_dirty if r["id"] > 0)
                elif (ledger_reader.is_ancestor(self.repo_root, prev_pin, cand)
                      and ledger_reader.is_ancestor(self.repo_root, cand, auth.line_sha)):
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
        queue_path = self.watcher_root / "llm-dlc/loop-summaries/queue.json"
        landing_paths = sorted(queue_path.parent.glob("*/landings.jsonl"))
        landing_stamp = wire.logical_hash([(p.parent.name, self._stamp(p)) for p in landing_paths])
        landing_changed = landing_stamp != self.store.get_meta("landing_stamp")
        queue_stamp = self._stamp(queue_path)
        queue_changed = queue_stamp != self.store.get_meta("queue_stamp")
        facts_stamp = self._stamp(self.traces_state_root / "facts" / "publications.jsonl")
        facts_changed = facts_stamp != self.store.get_meta("facts_stamp")
        prior_fences = set(self.store.get_meta_json("fences", []))
        fence_stamp = self._stamp(self.originals_home / "publication-fences")
        fences = (self._fences() if force_reconcile or self.store.get_meta("fence_stamp") != fence_stamp
                  else prior_fences)
        fence_sessions = self.store.sessions_for_destinations(fences ^ prior_fences)
        prime = self.store.get_meta("usage_index_primed") != "3"
        # Rebuild on either edge of the opt-in, even at a stationary checkpoint.
        issue_mode = "assessment-v1" if self.finding_assessments else "legacy-v2"
        issue_mode_changed = issue_mode != self.store.get_meta("issue_mode")
        journal_changed = self._case_history is None or auth.journal_oid != self.store.get_meta("queue_journal")
        dirty_cases = self._case_history.changed() if self._case_history else set()
        work = {"sessionRowsRead": 0, "fullSessionScans": 0, "briefScans": 0, "landingFilesRead": 0,
                "changedFences": len(fences ^ prior_fences)}
        if (not (prime or issue_mode_changed or journal_changed or dirty_cases or force_reconcile
                 or checkpoint_advanced or queue_changed or landing_changed
                 or facts_changed or fences != prior_fences or resolved_dirty_ids)
                and all(r["kind"] == "landed" for r in dirty_rows)):
            return RecordsCycleResult(status="dry-run" if dry_run else "noop", scanned_events=len(events),
                                      recovered_batches=recovered, source_pin_sha=prev_pin, work=work)
        usage = {}
        destinations = {}
        reset_index = False
        git = readers.GitPinned(self.repo_root, target_pin_sha)
        pin_commit_at = git.commit_at() if checkpoint_advanced else prev_pin_at
        coverage = dict(self.store.coverage())
        upserts: dict[tuple[str, str], tuple[dict[str, Any], str]] = {}
        explicit_deletions: dict[tuple[str, str], str] = {}
        complete_types: set[str] = set()
        allow_seed_prune_types: set[str] = set()

        gaps, inspected = {}, {}
        def gap(scope, key, reason, trigger, expected, identity):
            gaps[scope + "/" + key] = dict(scope=scope, key=key, reason=reason, input=identity,
                retry=trigger, expected=expected, owner="factory", disposition="withhold")
        old_gaps = self.store.get_meta_json("coverage_exceptions", {})

        # Track whether any non-checkpoint runtime/trace/view trigger exists.
        view_dirty = [r for r in dirty_rows if r["kind"] == "view"]
        trace_dirty = [r for r in dirty_rows if r["kind"] == "trace"]
        runtime_dirty = [r for r in dirty_rows if r["kind"] == "runtime"]

        diff_paths: list[str] = []
        changed_cats: set[str] = set()
        if checkpoint_advanced:
            diff_paths = git.diff_paths(prev_pin, target_pin_sha)
            changed_cats = ledger_reader.classify_changed_paths(
                diff_paths, issue_inputs=self.store.get_meta_json("issue_paths", []))
            notes.append(
                f"checkpoint advanced {prev_pin[:12]}..{target_pin_sha[:12]} ({len(diff_paths)} changed paths)"
            )

        # 5a. Runtime queue/family/case (read with explicit presence check!).
        refresh_queue = queue_changed or journal_changed or force_reconcile or "brief" in changed_cats or any(
            p.startswith("llm-dlc/loops/") for p in diff_paths)
        q_bundle = readers.read_queue_bundle(
            git if refresh_queue else None,
            self.watcher_root,
            history=False,  # use only validated journal events from the replay below
            include_dev_only=self.allow_dev_only,
            home_dir=self.home_dir,
        )
        notes.extend(q_bundle["notes"])
        queue_sessions: dict[str, Any] = {}
        if q_bundle["available"]:
            queue_sessions = q_bundle["sessions"]
        if refresh_queue and q_bundle["available"]:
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
            coverage["case"] = "complete"
            complete_types.add("case")
            allow_seed_prune_types.add("case")
        elif not q_bundle["available"]:
            # Missing/corrupt queue.json: NEVER infer deletions, keep unrelated valid data available!
            coverage["queue"] = "unavailable"
            coverage["family"] = "unavailable"
            coverage["case"] = "unavailable"

        history = self._case_history
        if refresh_queue or dirty_cases:
            from brief_lifecycle import History
            history = History(self.watcher_root) if history is None or force_reconcile else history.fork()
        if refresh_queue:
            # Use the same pinned journal, assembly witnesses and round checks as the seed.
            from viewer_snapshot.snapshot_inventory import Audit
            from viewer_snapshot.watcher_history import _queue
            inspected.update(queue=None, family=None)
            audit = Audit()
            if q_bundle["available"]:
                cases, _, _ = _queue(git, readers.GitPinned(self.repo_root, auth.line_sha), audit,
                                     self.watcher_root, history=history)
                if audit.coverage["case"] == "unavailable":
                    coverage["case"] = "unavailable"
                    complete_types.discard("case")
                    allow_seed_prune_types.discard("case")
                for ck, cd in cases:
                    upserts[("case", ck)] = (cd, ts)
                if queue_stamp != self._stamp(queue_path):
                    raise wire.ExportError("queue moved during replay, retry this cycle")
                report = audit.details["queue"]
                for kind, field in (("queue", "differences"), ("family", "roundDifferences")):
                    coverage[kind] = audit.coverage[kind]
                    if coverage[kind] != "complete":
                        complete_types.discard(kind)
                        allow_seed_prune_types.discard(kind)
                        for diff in report[field] or [{"why": "invalid inventory"}]:
                            gap(kind, wire.logical_hash(diff), diff.get("why", "mismatch"),
                                "queue or journal", "matching replay", auth.journal_oid)
                if coverage["queue"] != "complete":
                    coverage["case"] = "partial"
                    complete_types.discard("case")
                    allow_seed_prune_types.discard("case")
            else:
                gap("queue", "queue", "missing watcher inventory", "queue", "valid snapshot", queue_stamp)
                coverage["brief"] = "partial" if self.store.list_records("brief") else "unavailable"

        elif dirty_cases and q_bundle["available"]:
            # A new leg or completed turn can arrive with no change to the
            # queue, public checkpoint, or landing history.
            data = q_bundle["raw"]
            for entry in data["entries"] + data.get("deadLetter", []):
                name = entry["name"]
                if name not in dirty_cases:
                    continue
                facts, _ = wire.redact_payload(history.case(entry), home=self.home_dir)
                if old := self.store.get_record("case", name):
                    # Preserve pinned flags, rounds and labels, unavailable on a Git-free turn.
                    upserts[("case", name)] = ({**old.data, "lifecycle": facts}, ts)
            if queue_stamp != self._stamp(queue_path):
                raise wire.ExportError("queue moved during lifecycle projection, retry this cycle")

        # 5b. Briefs (when queue/cases or brief paths changed or force_reconcile).
        if refresh_queue and (q_bundle["available"] or checkpoint_advanced or force_reconcile):
            work["briefScans"] += 1
            br_rows, br_cov, br_notes = readers.read_briefs(
                git,
                q_bundle["cases"] if q_bundle["available"] else [
                    (r.key, r.data) for r in self.store.list_records("case")
                ],
                home_dir=self.home_dir,
            )
            notes.extend(br_notes)
            inspected["brief"] = None
            by_key = {k: d["path"] for k, d in br_rows}
            for name, item in q_bundle.get("cases", []):
                if item.get("brief") and by_key.get(name) != item["brief"]:
                    gap("brief", name, "brief pending publication", "checkpoint", item["brief"], target_pin_sha)
            if not q_bundle["available"]:
                br_cov = "partial" if br_rows else "unavailable"
            coverage["brief"] = br_cov
            if br_rows or br_cov == "complete":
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

        # 5d. Sessions, usage-day attribution, trace-archive & withdrawal fences!
        # Also detect newly created withdrawal fences on disk even if no Git commit or ledger event ran!
        changed_session_ids: set[str] = set(fence_sessions)
        queue_hashes = self.store.get_meta_json("queue_sessions", {})
        if q_bundle["available"] and (queue_changed or force_reconcile):
            latest = {sid: wire.logical_hash(row) for sid, row in queue_sessions.items()}
            changed_session_ids.update(sid for sid in queue_hashes.keys() | latest.keys()
                                       if latest.get(sid) != queue_hashes.get(sid))
            queue_hashes = latest
        for p in diff_paths:
            if p.startswith("llm-dlc/traces/") and p.endswith(("/manifest.json", "/metrics.json")):
                parts = p.split("/")
                if len(parts) >= 4:
                    changed_session_ids.add(parts[2])
        for td in trace_dirty:
            sid = td["detail"].get("session")
            if isinstance(sid, str) and sid:
                changed_session_ids.add(sid)
        for view in view_dirty:
            if (view["target"] == "projection/metrics" and
                    (not view["detail"].get("revision") or ledger_reader.is_ancestor(
                        self.repo_root, view["detail"]["revision"], target_pin_sha))):
                for path in view["detail"].get("files", []):
                    if path.startswith("llm-dlc/traces/") and path.endswith("/metrics.json"):
                        changed_session_ids.add(path.split("/")[2])

        full_sess_scan = force_reconcile or prime or facts_changed
        if full_sess_scan or changed_session_ids:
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
            work["sessionRowsRead"] = len(sb["sessions"])
            work["fullSessionScans"] = int(full_sess_scan)
            checked = None if full_sess_scan else changed_session_ids
            inspected["session"] = inspected["usage-day"] = checked
            pending = set(sb["pending"])
            if not full_sess_scan:
                pending.update(g["key"] for g in old_gaps.values() if g["scope"] == "session"
                               and g["status"] != "resolved" and g["key"] not in changed_session_ids)
            for sid, issue in sb["pending"].items():
                for kind in ("session", "usage-day"):
                    gap(kind, sid, issue["reason"], "metrics checkpoint", issue["log"], issue["digest"])
                old = self.store.get_record("session", sid)
                if old and old.data.get("publicUrl") and old.data["publicUrl"] != issue["url"]:
                    # Keep the dated coherent figures. Never carry an old location forward.
                    state = "withheld" if issue["state"] == "withheld" else "pending"
                    upserts["session", sid] = (dict(old.data, publicUrl=None, archiveState=state), old.observed_at)
            for sk, sd in sb["sessions"]:
                upserts["session", sk] = (sd, pin_commit_at if checkpoint_advanced else ts)
            coverage["session"] = coverage["usage-day"] = "partial" if pending else "complete"
            if full_sess_scan and not pending:
                for uk, ud in sb["usageDays"]:
                    upserts["usage-day", uk] = (ud, pin_commit_at if checkpoint_advanced else ts)
                complete_types.update(("session", "usage-day"))
                reset_index = True
            if full_sess_scan or sb["pending"] or any(
                    g["scope"] == "session" and g["key"] in changed_session_ids and g["status"] != "resolved"
                    for g in old_gaps.values()):
                # A pending session contributes to archive size but has no numeric session row.
                # Rebuild size from the pinned manifests on that uncommon boundary.
                archive = sb if full_sess_scan else readers.read_sessions_bundle(git)
                upserts["trace-archive", "archive"] = (archive["archive"][1], pin_commit_at)
                coverage["trace-archive"] = "complete"
            elif sb["sessions"]:
                archive_data = self._recompute_trace_archive(
                    updated_sessions=dict(sb["sessions"]), deleted_sessions=set(),
                    default_base=sb["archive"][1]["publicBase"])
                upserts["trace-archive", "archive"] = (archive_data, pin_commit_at)
            usage.update(sb["contributions"])
            destinations.update(sb["destinations"])

        # 5e. Use the same public session state as the current batch. New,
        # withdrawn and re-published sessions may change at a stationary Git pin.
        issue_inputs = None
        linked_sessions = set(self.store.get_meta_json("issue_sessions", []))
        if (force_reconcile or issue_mode_changed or "issue" in changed_cats or
                (linked_sessions and (full_sess_scan or linked_sessions & changed_session_ids))):
            def session_lookup(sid):
                if ("session", sid) in upserts:
                    return upserts["session", sid][0]
                if full_sess_scan or sid in changed_session_ids:
                    return None
                rec = self.store.get_record("session", sid)
                return rec.data if rec else None

            issue_inputs = finding_records.Inputs()
            iss_rows, iss_cov, iss_notes = readers.read_issues(
                git, include_dev_only=self.allow_dev_only, home_dir=self.home_dir,
                finding_assessments=self.finding_assessments, session_lookup=session_lookup, inputs=issue_inputs)
            notes.extend(iss_notes)
            if iss_cov == "complete":
                changed_cats.add("issue")
                coverage["issue"] = "complete"
                for ik, idata in iss_rows:
                    upserts[("issue", ik)] = (idata, pin_commit_at)
                complete_types.add("issue")
                allow_seed_prune_types.add("issue")
            elif self.store.list_records("issue"):
                # Never advance or discard dependency invalidations on an unreadable decision.
                raise wire.ExportError("cannot resolve the pinned issue inventory: " + "; ".join(iss_notes))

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
                if j_notes:
                    coverage["job"] = "partial"
                for jk, jd in j_rows:
                    upserts[("job", jk)] = (jd, pin_commit_at)

        # 5h. Incremental landings (truncation/rotation aware, complete lines, continuation folding).
        new_cursors = {}
        if landing_changed or force_reconcile:
            existing_cursors = {}
            if not force_reconcile:
                for path in landing_paths:
                    rel = path.relative_to(self.watcher_root).as_posix()
                    cursor = self.store.get_file_cursor(rel)
                    if cursor:
                        existing_cursors[rel] = cursor
            l_rows, new_cursors, l_cov, l_notes = readers.read_landings(
                self.watcher_root, file_cursors=existing_cursors,
                include_dev_only=self.allow_dev_only, home_dir=self.home_dir,
            )
            notes.extend(l_notes)
            work["landingFilesRead"] = len(new_cursors)
            if l_cov == "complete":
                coverage["landing"] = "complete"
                for lk, ld in l_rows:
                    upserts[("landing", lk)] = (ld, ts)
            else:
                new_cursors = {}

        # 5i. Site copy (pinned llm-dlc/site/copy.json when present; never silently delete seed).
        if force_reconcile or prime or changed_cats & {"site-copy", "change", "issue"}:
            def lookup(kind, key):
                if (kind, key) in upserts:
                    return upserts[kind, key][0]
                if kind not in complete_types and (kind, key) not in explicit_deletions:
                    rec = self.store.get_record(kind, key)
                    return rec.data if rec else None
            sc_rows, sc_cov, sc_notes = readers.read_site_copy(git, home_dir=self.home_dir, lookup=lookup)
            inspected["site-copy"] = None
            supplied = dict(sc_rows)
            if sc_cov == "complete":
                retired = (git.read_json(coverage_policy.COPY) or {}).get("retired", [])
                removed = {r.key for r in self.store.list_records("site-copy")} - supplied.keys()
                if not isinstance(retired, list) or not removed.issubset(retired):
                    sc_cov = "partial"
                    sc_notes.append("missing explicit retirement")
            coverage["site-copy"] = sc_cov
            if sc_cov == "complete":
                for sk, sd in sc_rows:
                    upserts["site-copy", sk] = (sd, pin_commit_at)
                complete_types.add("site-copy")
                allow_seed_prune_types.add("site-copy")
            for note in sc_notes:
                gap("site-copy", note.split(":")[0], note, "copy checkpoint", "approved slot", target_pin_sha)
            notes.extend(sc_notes)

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
                notes=notes, work=work,
            )

        batch_source = {
            "sha": target_pin_sha,
            "at": pin_commit_at if checkpoint_advanced else ts,
        }
        # All source reads are complete. Only private SQLite work happens in this transaction.
        with self.store.transaction() as db:
            self.store._set_meta_json(db, "coverage_exceptions", coverage_policy.observe(
                old_gaps, inspected, gaps, ts, target_pin_sha))
            if force_reconcile:
                self.store._set_meta(db, "last_audit", ts)
            if refresh_queue:
                self.store._set_meta(db, "queue_journal", auth.journal_oid)
            if reanchor:
                self.store.reanchor(repository=auth.repository, baseline=auth.baseline_oid,
                                    journal=auth.journal_oid, ledger_seq=auth.latest_seq,
                                    ledger_event_id=auth.latest_event_id, clear_pause=True)
            if reset_index:
                db.execute("DELETE FROM session_usage")
            if full_sess_scan:
                self.store._set_meta(db, "usage_index_primed", "3")
            affected = set()
            for sid, contributions in usage.items():
                affected.update(self.store.replace_session_usage(sid, contributions))
            self.store.replace_destinations(destinations, reset=reset_index)
            if not reset_index:
                for key, row in self.store.aggregate_usage_buckets(sorted(affected)).items():
                    if row is not None:
                        upsert_list.append(("usage-day", key, row, batch_source["at"]))
                    elif coverage.get("usage-day") == "complete":
                        del_list.append(("usage-day", key, batch_source["at"]))
            for rel, cursor in new_cursors.items():
                self.store.set_file_cursor(rel, **cursor)
            if issue_inputs is not None and iss_cov == "complete":
                self.store._set_meta(db, "issue_mode", issue_mode)
                self.store._set_meta_json(db, "issue_paths", sorted(issue_inputs.paths))
                self.store._set_meta_json(db, "issue_sessions", sorted(issue_inputs.sessions))
            self.store._set_meta(db, "checked_line", auth.line_sha)
            self.store._set_meta(db, "landing_stamp", landing_stamp)
            self.store._set_meta(db, "queue_stamp", queue_stamp)
            self.store._set_meta(db, "facts_stamp", facts_stamp)
            if queue_changed or force_reconcile:
                self.store._set_meta_json(db, "queue_sessions", queue_hashes)
            self.store._set_meta_json(db, "fences", sorted(fences))
            self.store._set_meta(db, "fence_stamp", fence_stamp)
            stored_batch = self.store.apply_changes(
                source=batch_source, coverage=coverage, upserts=upsert_list,
                complete_types=sorted(complete_types), allow_seed_prune_types=sorted(allow_seed_prune_types),
                explicit_deletions=del_list, clear_dirty_ids=sorted(set(resolved_dirty_ids)),
                update_source_pin=checkpoint_advanced, allow_dev_only=self.allow_dev_only, now=ts,
            )
        self._case_history = history
        if reanchor:
            recovered = self.outbox.recover_pending(self.store, before_rename_hook=before_rename_hook,
                                                    after_rename_hook=after_rename_hook)
        if stored_batch is None:
            return RecordsCycleResult(
                status="noop",
                scanned_events=len(events),
                recovered_batches=recovered,
                source_pin_sha=target_pin_sha,
                notes=notes, work=work,
            )

        if not reanchor:
            self.outbox.materialize_batch(
                stored_batch, before_rename_hook=before_rename_hook, after_rename_hook=after_rename_hook)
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
            notes=notes, work=work,
        )

    @staticmethod
    def _stamp(path):
        try:
            st = path.stat()
        except FileNotFoundError:
            return "absent"
        return f"{st.st_dev}/{st.st_ino}/{st.st_size}/{st.st_mtime_ns}/{st.st_ctime_ns}"

    def _fences(self):
        folder = self.originals_home / "publication-fences"
        return {p.stem for p in folder.glob("*.withdrawn")} if folder.is_dir() else set()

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
        def size(session):
            return int((session.get("log") or {}).get("gzipBytes") or 0)

        if existing_archive is None:
            prior = {r.key: r.data for r in self.store.list_records("session")}
            prior.update(updated_sessions)
            for sid in deleted_sessions:
                prior.pop(sid, None)
            count, latest_gzip = len(prior), sum(map(size, prior.values()))
        else:
            count = existing_archive.data["sessions"]
            latest_gzip = existing_archive.data["latestGzipBytes"]
            for sid in updated_sessions.keys() | deleted_sessions:
                old = self.store.get_record("session", sid)
                if old:
                    count -= 1
                    latest_gzip -= size(old.data)
                if sid in updated_sessions:
                    count += 1
                    latest_gzip += size(updated_sessions[sid])
        return {"sessions": count, "latestGzipBytes": latest_gzip, "publicBase": base}
