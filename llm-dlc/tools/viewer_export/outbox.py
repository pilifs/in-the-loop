"""Atomic outbox publication, crash recovery, receipt reconciliation, verification, and GC."""

from __future__ import annotations

import os
import secrets
import shutil
from pathlib import Path
from typing import Any, Callable, Sequence

from publication_guard import current, protected
from . import activity, store as _store
from . import wire


def _fsync_file(path: Path) -> None:
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _fsync_dir(path: Path) -> None:
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_synced(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        view = memoryview(data)
        written = 0
        while written < len(data):
            written += os.write(fd, view[written:])
        os.fsync(fd)
    finally:
        os.close(fd)


def _list_regular_files(root: Path) -> dict[str, Path]:
    """Walk root and return {rel_posix: path}, rejecting any symlinks."""
    if root.is_symlink():
        raise wire.OutboxConflictError(f"symlink rejected at {root}")
    out: dict[str, Path] = {}
    for cur, dirs, files in os.walk(root, followlinks=False):
        cur_p = Path(cur)
        for d in dirs:
            dp = cur_p / d
            if dp.is_symlink():
                raise wire.OutboxConflictError(f"symlink directory rejected at {dp}")
        for f in files:
            fp = cur_p / f
            if fp.is_symlink():
                raise wire.OutboxConflictError(f"symlink file rejected at {fp}")
            rel = fp.relative_to(root).as_posix()
            out[rel] = fp
    return out


class Outbox:
    """Manages R = <outbox>/<epoch> with atomic sibling staging, receipt reads, and GC."""

    def __init__(self, outbox_root: Path, epoch: str, *, repo_root: Path | None = None) -> None:
        wire.validate_epoch(epoch)
        self.repo_root = Path(repo_root or Path.cwd()).resolve()
        self.outbox_root = Path(outbox_root).expanduser().resolve()
        if repo_root is not None:
            repo_res = Path(repo_root).expanduser().resolve()
            try:
                self.outbox_root.relative_to(repo_res)
                raise wire.ValidationError(
                    f"outbox root {self.outbox_root} must be outside repository {repo_res}"
                )
            except ValueError:
                pass
        self.epoch = epoch
        if "itl-writer-v1" in self.outbox_root.parts:
            raise wire.ValidationError("outbox must be outside writer backups")
        self.root = self.outbox_root / epoch
        if self.root.is_symlink():
            raise wire.OutboxConflictError("outbox epoch cannot be a symlink")

    def claim(self, owner: str) -> None:
        """Bind the shared epoch to one state directory across both lane processes."""
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        marker = self.root / ".state-owner"
        if not marker.exists():
            temp = self.root / (".owner-" + secrets.token_hex(12))
            _write_synced(temp, (owner + "\n").encode())
            try:
                try:
                    os.link(temp, marker)
                    _fsync_dir(self.root)
                except FileExistsError:
                    pass
            finally:
                temp.unlink(missing_ok=True)
        if marker.is_symlink() or marker.read_text().strip() != owner:
            raise wire.OutboxConflictError("outbox epoch belongs to another environment or state root")

    def ready_parent(self, lane: str) -> Path:
        if lane not in wire.LANES:
            raise wire.ValidationError(f"invalid lane: {lane!r}")
        return self.root / "ready" / lane

    def staging_parent(self, lane: str) -> Path:
        if lane not in wire.LANES:
            raise wire.ValidationError(f"invalid lane: {lane!r}")
        return self.root / ".staging" / lane

    def ready_dir(self, lane: str, batch_id: str) -> Path:
        wire.validate_sha64(batch_id, label="batchId")
        return self.ready_parent(lane) / batch_id

    def receipts_dir(self, destination: str, lane: str) -> Path:
        wire.validate_slug(destination, label="destination")
        if lane not in wire.LANES:
            raise wire.ValidationError(f"invalid lane: {lane!r}")
        return self.root / "receipts" / destination / lane

    def _verify_existing_dir(self, target: Path, batch: _store.StoredBatch) -> None:
        """Confirm an existing ready batch directory holds the exact persisted bytes."""
        if not target.is_dir() or target.is_symlink():
            raise wire.OutboxConflictError(f"existing ready target is not a directory: {target}")
        files = _list_regular_files(target)
        expected: dict[str, bytes] = {"manifest.json": batch.manifest_bytes}
        for seg in batch.segments:
            expected[seg.path] = seg.content
        if set(files.keys()) != set(expected.keys()):
            raise wire.OutboxConflictError(
                f"existing ready batch {batch.batch_id} file inventory differs "
                f"(found={sorted(files.keys())}, expected={sorted(expected.keys())})"
            )
        for rel, exp_bytes in expected.items():
            actual_bytes = files[rel].read_bytes()
            if wire.sha256_hex(actual_bytes) != wire.sha256_hex(exp_bytes):
                raise wire.OutboxConflictError(
                    f"existing ready batch {batch.batch_id} digest mismatch at {rel}"
                )

    def destination(self, batch):
        home = wire.sha256_hex(str(self.outbox_root).encode())
        return f"viewer/{home}/{self.epoch}/{batch.lane}/{batch.batch_id}"

    @staticmethod
    def outputs(batch):
        return {"manifest.json": batch.manifest_bytes, **{seg.path: seg.content for seg in batch.segments}}

    def materialize_batch(
        self,
        batch: _store.StoredBatch,
        *,
        before_rename_hook: Callable[[Path], None] | None = None,
        after_rename_hook: Callable[[Path], None] | None = None,
        authorization=None,
    ) -> bool:
        """
        Atomically materialize batch into R/ready/<lane>/<batchId>/.

        Returns True if newly renamed into place, False if an identical directory already existed.
        Raises OutboxConflictError if an existing directory differs in digest or structure.
        """
        if batch.epoch != self.epoch or batch.blocked:
            raise wire.OutboxConflictError("batch does not belong to a publishable epoch")
        if batch.state == "reclaimed":
            return False
        if not batch.segments or wire.sha256_hex(batch.manifest_bytes) != batch.batch_id or any(
            len(seg.content) != seg.bytes or wire.sha256_hex(seg.content) != seg.sha256 for seg in batch.segments
        ):
            raise wire.OutboxConflictError(f"invalid retained bytes for {batch.batch_id}")
        self.claim(batch.owner)
        guarded = protected(self.repo_root)
        marker = self.root / ".protected"
        if guarded:
            if marker.is_symlink():
                raise wire.OutboxConflictError("invalid protected epoch marker")
            if not marker.exists():
                marker.touch(mode=0o600, exist_ok=True)
                _fsync_dir(self.root)
            if batch.lane == "live":
                activity.verify(batch)
            elif not authorization:
                raise wire.OutboxConflictError("protected records require a signed release")
        elif marker.exists() or authorization is not None:
            raise wire.OutboxConflictError("protected epoch lost its publication authority")
        ready_parent = self.ready_parent(batch.lane)
        staging_parent = (self.outbox_root.parent / ".private-viewer-staging"
                          if guarded else self.staging_parent(batch.lane))
        ready_parent.mkdir(parents=True, exist_ok=True)
        staging_parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if guarded and (staging_parent.is_symlink() or staging_parent.stat().st_mode & 0o077
                        or staging_parent.stat().st_uid != os.getuid()):
            raise wire.OutboxConflictError("protected staging needs an owner-only directory")
        target = self.ready_dir(batch.lane, batch.batch_id)

        if target.exists() or target.is_symlink():
            self._verify_existing_dir(target, batch)
            return False

        stage = staging_parent / f"{batch.batch_id}.{os.getpid()}.{secrets.token_hex(6)}"
        stage.mkdir(mode=0o700, parents=True, exist_ok=False)
        try:
            synced_dirs: set[Path] = {stage}
            for seg in batch.segments:
                seg_path = wire.safe_relpath(stage, seg.path)
                seg_path.parent.mkdir(parents=True, exist_ok=True)
                _write_synced(seg_path, seg.content)
                cur = seg_path.parent
                while cur != stage and cur not in synced_dirs:
                    synced_dirs.add(cur)
                    cur = cur.parent
            _write_synced(stage / "manifest.json", batch.manifest_bytes)
            for d in sorted(synced_dirs, key=lambda p: len(p.parts), reverse=True):
                _fsync_dir(d)

            if before_rename_hook is not None:
                before_rename_hook(stage)

            def publish():
                os.rename(stage, target)
                _fsync_dir(ready_parent)
                return True

            if guarded != protected(self.repo_root):
                raise wire.OutboxConflictError("publication authority changed during staging")
            if guarded:
                self._verify_existing_dir(stage, batch)
            try:
                if guarded and batch.lane == "records":
                    guard = current(self.repo_root)
                    if not guard or not guard.egress(authorization, self.destination(batch), self.outputs(batch), publish):
                        raise wire.OutboxConflictError("delivery receipt exists without the ready bytes")
                else:
                    publish()
            except OSError:
                if target.exists() or target.is_symlink():
                    self._verify_existing_dir(target, batch)
                    shutil.rmtree(stage, ignore_errors=True)
                    return False
                raise
            if after_rename_hook is not None:
                after_rename_hook(target)
            return True
        except BaseException:
            if stage.exists():
                shutil.rmtree(stage, ignore_errors=True)
            raise

    def cleanup_staging(self, lane: str) -> int:
        sp = self.staging_parent(lane)
        if not sp.exists():
            return 0
        removed = 0
        for child in list(sp.iterdir()):
            if child.is_symlink() or child.is_file():
                child.unlink()
            elif child.is_dir():
                shutil.rmtree(child)
            removed += 1
        return removed

    def recover_pending(
        self,
        lane_store: _store._BaseLaneStore,
        *,
        now: str | None = None,
        before_rename_hook: Callable[[Path], None] | None = None,
        after_rename_hook: Callable[[Path], None] | None = None,
    ) -> list[str]:
        """Materialize any batches committed in SQLite ('prepared') before a crash."""
        if isinstance(lane_store, _store.RecordsStore) and lane_store.publication_blocked():
            return []
        self.claim(lane_store.owner)
        if protected(self.repo_root) and lane_store.lane == "records":
            from .disclosure import recover
            return recover(self, lane_store)
        recovered: list[str] = []
        for batch in lane_store.list_batches(states=("prepared",), load_segments=True):
            if batch.lane == "live" and protected(self.repo_root):
                age = wire.parse_iso_datetime(now or wire.utc_now_ms()) - wire.parse_iso_datetime(batch.source_at)
                if age.total_seconds() >= 120 and not self.ready_dir(batch.lane, batch.batch_id).exists():
                    # A stale, never-delivered heartbeat is no longer a fact about now.
                    # Only the tail of this private single-writer sequence can be unwound.
                    if lane_store.next_seq() != batch.seq_to + 1:
                        raise wire.OutboxConflictError("multiple stale heartbeats require a fresh epoch")
                    with lane_store.transaction() as db:
                        db.execute("DELETE FROM batch_segments WHERE batch_id=?", (batch.batch_id,))
                        db.execute("DELETE FROM batches WHERE batch_id=?", (batch.batch_id,))
                        lane_store._set_meta(db, "next_seq", str(batch.seq_from))
                        lane_store._set_meta(db, "neutral_heartbeat", None)
                    continue
            self.materialize_batch(
                batch,
                before_rename_hook=before_rename_hook,
                after_rename_hook=after_rename_hook,
            )
            lane_store.mark_batch_ready(batch.batch_id)
            recovered.append(batch.batch_id)
        self.cleanup_staging(lane_store.lane)
        return recovered

    def reconcile_receipts(
        self,
        lane_store: _store._BaseLaneStore,
        destinations: Sequence[str],
    ) -> dict[str, Any]:
        """Read and validate B's destination receipts under R/receipts/<dest>/<lane>/."""
        self.claim(lane_store.owner)
        newly_recorded = 0
        already_known = 0
        problems: list[str] = []
        clean_dests = sorted(set(wire.validate_slug(d, label="destination") for d in destinations))

        for dest in clean_dests:
            rdir = self.receipts_dir(dest, lane_store.lane)
            if not rdir.exists():
                continue
            if rdir.is_symlink() or not rdir.is_dir():
                problems.append(f"receipts directory is invalid: {rdir}")
                continue
            if (rdir / ".recovery-required").exists():
                problems.append(f"{dest}/{lane_store.lane}: destination recovery required")
                continue
            for path in sorted(rdir.iterdir()):
                if not path.name.endswith(".json"):
                    continue
                if path.is_symlink() or not path.is_file():
                    problems.append(f"non-regular receipt rejected: {path}")
                    continue
                batch_id = path.name[:-5]
                batch = lane_store.get_batch(batch_id, load_segments=False)
                if batch is None:
                    problems.append(f"receipt for unknown batch {dest}/{lane_store.lane}/{batch_id}")
                    continue
                try:
                    raw = path.read_bytes()
                    doc = wire.validate_receipt(
                        raw,
                        expected_epoch=self.epoch,
                        expected_destination=dest,
                        expected_lane=lane_store.lane,
                        expected_batch_id=batch_id,
                        expected_through=batch.seq_to,
                    )
                    inserted = lane_store.record_receipt(
                        destination=dest,
                        batch_id=batch_id,
                        through_seq=doc["through"],
                        status=doc["status"],
                        accepted_at=doc["acceptedAt"],
                        raw_bytes=raw,
                    )
                    if inserted:
                        newly_recorded += 1
                    else:
                        already_known += 1
                except (wire.ExportError, ValueError, OSError) as exc:
                    problems.append(f"{dest}/{lane_store.lane}/{batch_id}: {exc}")
        if problems and isinstance(lane_store, _store.RecordsStore):
            lane_store.set_paused("receipt conflict: " + problems[0])
        return {
            "newlyRecorded": newly_recorded,
            "alreadyKnown": already_known,
            "problems": problems,
        }

    def gc(
        self,
        lane_store: _store._BaseLaneStore,
        destinations: Sequence[str],
        *,
        retention_seconds: int = 0,
        live_max_age_seconds: int | None = None,
        live_max_bytes: int | None = None,
        now: str | None = None,
    ) -> dict[str, Any]:
        """
        Reclaim acknowledged ready directories (and expired live batches under bounded retention).
        Records batches are ONLY reclaimed when every configured destination has acknowledged them
        and the retention period has elapsed.
        """
        self.claim(lane_store.owner)
        if isinstance(lane_store, _store.RecordsStore):
            if lane_store.publication_blocked():
                return {"reclaimed": [], "expiredUnacked": []}
            destinations = set(destinations) | set(lane_store.destinations())
        clean_dests = sorted(set(wire.validate_slug(d, label="destination") for d in destinations))
        if any((self.receipts_dir(d, lane_store.lane) / ".recovery-required").exists() for d in clean_dests):
            raise wire.ReceiptError(f"{lane_store.lane}: destination recovery required before GC")
        now_dt = wire.parse_iso_datetime(now or wire.utc_now_ms())
        reclaimed: list[str] = []
        expired_unacked: list[str] = []

        ready_batches = lane_store.list_batches(states=("ready",), load_segments=False)

        # Pass 1: destination-acknowledged reclamation (both lanes).
        acked_ids: set[str] = set()
        if clean_dests:
            for batch in ready_batches:
                recs = lane_store.receipts_for_batch(batch.batch_id)
                if not all(d in recs for d in clean_dests):
                    if lane_store.lane == "records":
                        break
                    continue
                latest_ack = max(
                    wire.parse_iso_datetime(recs[d]["accepted_at"]) for d in clean_dests
                )
                if (now_dt - latest_ack).total_seconds() < retention_seconds:
                    if lane_store.lane == "records":
                        break
                    continue
                if any((self.receipts_dir(d, batch.lane) / ".recovery-required").exists() for d in clean_dests):
                    raise wire.ReceiptError(f"{batch.lane}: destination recovery required before GC")
                self._remove_ready_batch(batch.lane, batch.batch_id)
                lane_store.mark_batch_reclaimed(batch.batch_id, at=wire.format_protocol_ts(now_dt))
                reclaimed.append(batch.batch_id)
                acked_ids.add(batch.batch_id)

        # Pass 2: live lane bounded retention (time and bytes), even without destination receipts.
        if lane_store.lane == "live":
            remaining = [b for b in ready_batches if b.batch_id not in acked_ids]
            if live_max_age_seconds is not None:
                kept: list[_store.StoredBatch] = []
                for b in remaining:
                    age = (now_dt - wire.parse_iso_datetime(b.created_at)).total_seconds()
                    if age > live_max_age_seconds:
                        self._remove_ready_batch("live", b.batch_id)
                        lane_store.mark_batch_reclaimed(b.batch_id, at=wire.format_protocol_ts(now_dt))
                        expired_unacked.append(b.batch_id)
                    else:
                        kept.append(b)
                remaining = kept

            if live_max_bytes is not None and remaining:
                sizes = [(b, self._batch_disk_bytes("live", b.batch_id)) for b in remaining]
                total = sum(sz for _b, sz in sizes)
                for b, sz in sizes:
                    if total <= live_max_bytes:
                        break
                    self._remove_ready_batch("live", b.batch_id)
                    lane_store.mark_batch_reclaimed(b.batch_id, at=wire.format_protocol_ts(now_dt))
                    expired_unacked.append(b.batch_id)
                    total -= sz

            if expired_unacked and isinstance(lane_store, _store.LiveStore):
                lane_store.increment_dropped_batches(len(expired_unacked))

        return {
            "reclaimed": reclaimed,
            "expiredUnacked": expired_unacked,
        }

    def _remove_ready_batch(self, lane: str, batch_id: str) -> None:
        target = self.ready_dir(lane, batch_id)
        if target.exists():
            if target.is_symlink():
                raise wire.OutboxConflictError(f"refusing to delete symlink {target}")
            shutil.rmtree(target)
            _fsync_dir(self.ready_parent(lane))

    def _batch_disk_bytes(self, lane: str, batch_id: str) -> int:
        target = self.ready_dir(lane, batch_id)
        if not target.exists():
            return 0
        total = 0
        for p in _list_regular_files(target).values():
            total += p.stat().st_size
        return total

    def ready_disk_bytes(self, lane: str) -> int:
        parent = self.ready_parent(lane)
        if not parent.exists():
            return 0
        total = 0
        for child in parent.iterdir():
            if child.is_dir() and not child.is_symlink():
                for p in _list_regular_files(child).values():
                    total += p.stat().st_size
        return total

    def verify_lane(
        self,
        lane: str,
        *,
        lane_store: _store._BaseLaneStore | None = None,
        allow_dev_only: bool = False,
    ) -> dict[str, Any]:
        """Audit every ready batch directory for lane against protocol, digest, schema, and privacy rules."""
        problems: list[str] = []
        v = wire.validator()
        parent = self.ready_parent(lane)
        manifests: list[tuple[str, dict[str, Any]]] = []

        if parent.exists():
            if parent.is_symlink() or not parent.is_dir():
                problems.append(f"ready/{lane} is not a regular directory")
            else:
                for child in sorted(parent.iterdir()):
                    batch_id = child.name
                    if child.is_symlink() or not child.is_dir():
                        problems.append(f"ready/{lane}/{batch_id}: not a regular directory")
                        continue
                    try:
                        wire.validate_sha64(batch_id, label="batchId")
                    except wire.ValidationError as exc:
                        problems.append(f"ready/{lane}/{batch_id}: {exc}")
                        continue
                    try:
                        files = _list_regular_files(child)
                    except wire.OutboxConflictError as exc:
                        problems.append(f"ready/{lane}/{batch_id}: {exc}")
                        continue
                    man_path = files.get("manifest.json")
                    if man_path is None:
                        problems.append(f"ready/{lane}/{batch_id}: missing manifest.json")
                        continue
                    man_bytes = man_path.read_bytes()
                    actual_id = wire.sha256_hex(man_bytes)
                    if actual_id != batch_id:
                        problems.append(
                            f"ready/{lane}/{batch_id}: manifest digest {actual_id} != folder name"
                        )
                        continue
                    try:
                        man = wire.validate_manifest(
                            wire.parse_json_bytes(man_bytes, "manifest.json"),
                            expected_epoch=self.epoch,
                            expected_lane=lane,
                        )
                    except wire.ValidationError as exc:
                        problems.append(f"ready/{lane}/{batch_id}: {exc}")
                        continue

                    expected_files = {"manifest.json"}
                    for seg in man["segments"]:
                        rel = seg["path"]
                        expected_files.add(rel)
                        try:
                            seg_path = wire.safe_relpath(child, rel)
                        except wire.ValidationError as exc:
                            problems.append(f"ready/{lane}/{batch_id}: {exc}")
                            continue
                        if not seg_path.is_file():
                            problems.append(f"ready/{lane}/{batch_id}: missing segment {rel}")
                            continue
                        raw = seg_path.read_bytes()
                        if len(raw) != seg["bytes"]:
                            problems.append(
                                f"ready/{lane}/{batch_id}/{rel}: bytes {len(raw)} != {seg['bytes']}"
                            )
                        if wire.sha256_hex(raw) != seg["sha256"]:
                            problems.append(
                                f"ready/{lane}/{batch_id}/{rel}: sha256 mismatch"
                            )
                        try:
                            wire.reject_bom(raw, rel)
                            if not raw.endswith(b"\n"):
                                raise wire.ValidationError("segment missing trailing LF")
                            lines = raw.decode("utf-8").split("\n")[:-1]
                        except (wire.ValidationError, UnicodeDecodeError) as exc:
                            problems.append(f"ready/{lane}/{batch_id}/{rel}: {exc}")
                            continue
                        if len(lines) != seg["count"]:
                            problems.append(
                                f"ready/{lane}/{batch_id}/{rel}: row count {len(lines)} != {seg['count']}"
                            )
                            continue
                        expected_seq = seg["from"]
                        seg_type: str | None = None
                        for line_no, line in enumerate(lines, start=1):
                            try:
                                env = wire.parse_json_bytes(line.encode("utf-8"), f"{rel}:{line_no}")
                            except wire.ValidationError as exc:
                                problems.append(f"{batch_id}/{rel}:{line_no}: {exc}")
                                break
                            errs = v.check_envelope(
                                env, lane=lane, forbid_dev_only=not allow_dev_only
                            )
                            if errs:
                                problems.append(f"{batch_id}/{rel}:{line_no}: {errs[0]}")
                                break
                            if env["seq"] != expected_seq:
                                problems.append(
                                    f"{batch_id}/{rel}:{line_no}: seq {env['seq']} != {expected_seq}"
                                )
                                break
                            expected_seq += 1
                            if seg_type is None:
                                seg_type = env["type"]
                            elif env["type"] != seg_type:
                                problems.append(
                                    f"{batch_id}/{rel}:{line_no}: mixed types {seg_type} and {env['type']}"
                                )
                                break
                            if env["source"]["sha"] != man["source"]["sha"]:
                                problems.append(
                                    f"{batch_id}/{rel}:{line_no}: envelope source.sha != batch source.sha"
                                )
                                break
                            if not env.get("deleted"):
                                findings = wire.scan_secrets(env["data"])
                                if findings:
                                    problems.append(
                                        f"{batch_id}/{rel}:{line_no}: privacy failure ({findings[0].kind} at {findings[0].path})"
                                    )
                                    break
                    extra = sorted(set(files.keys()) - expected_files)
                    if extra:
                        problems.append(f"ready/{lane}/{batch_id}: unexpected files {extra}")
                    manifests.append((batch_id, man))

        # Check batch ordering & chaining for records lane.
        manifests.sort(key=lambda pair: pair[1]["from"])
        if lane == "records" and manifests:
            by_id = {bid: man for bid, man in manifests}
            store_batches = (
                {b.batch_id: b for b in lane_store.list_batches(load_segments=False)}
                if lane_store is not None
                else {}
            )
            for idx, (bid, man) in enumerate(manifests):
                if idx == 0:
                    if man["from"] == 1 and man["kind"] != "snapshot":
                        problems.append(f"records batch {bid} starts at 1 but kind is {man['kind']}")
                else:
                    prev_bid, prev_man = manifests[idx - 1]
                    if man["from"] != prev_man["to"] + 1:
                        problems.append(
                            f"records gap between {prev_bid} (to={prev_man['to']}) and {bid} (from={man['from']})"
                        )
                    if man["previous"] != prev_bid:
                        problems.append(
                            f"records batch {bid} previous={man['previous']} != {prev_bid}"
                        )
                if store_batches and bid not in store_batches:
                    problems.append(f"ready batch {bid} is not recorded in {lane}.sqlite")
            # Ensure store's 'ready' batches actually exist on disk.
            for sb in store_batches.values():
                if sb.state == "ready" and sb.batch_id not in by_id:
                    problems.append(f"store marks batch {sb.batch_id} ready but directory is missing")
                if sb.state == "prepared" and not lane_store.publication_blocked():
                    problems.append(f"unmaterialized prepared batch {sb.batch_id} pending recovery")

        return {
            "lane": lane,
            "readyBatches": len(manifests),
            "problems": problems,
            "ok": not problems,
        }
