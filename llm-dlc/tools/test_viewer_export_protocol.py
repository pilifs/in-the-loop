"""Unit-tier protocol, restart-safety, crash-recovery, schema, and privacy tests for viewer_export."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent.parent
for _p in (TOOLS_DIR, REPO_ROOT / "lib" / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

os.environ.setdefault("ITL_ORIGINALS_OFF", "1")

from viewer_export import (  # noqa: E402
    BatchItem,
    LivePublisher,
    LiveStore,
    Outbox,
    RecordsEngine,
    RecordsStore,
    load_seed_dir,
    new_epoch,
    wire,
)


def _runtime_secret(kind: str) -> str:
    """Build made-up secret-shaped test values from pieces at run time (never a literal)."""
    if kind == "aws":
        return "".join(["AK", "IA", "TEST", "0123", "4567", "89AB"])
    if kind == "gh":
        return "gh" + "p_" + ("Ab12" * 9)
    if kind == "anthropic":
        return "-".join(["sk", "ant", "testkey0123456789abcdefgh"])
    if kind == "jwt":
        return ".".join(["eyJ" + "hbGciOiJIUzI1NiJ9", "eyJ" + "zdWIiOiIxMjM0NTY3ODkwIn0", "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"])
    if kind == "pem":
        return "-----BEG" + "IN RSA PRI" + "VATE KEY-----"
    if kind == "assigned":
        return "api_" + "key" + "=" + "FakeVal9876543210xyz"
    raise ValueError(kind)


def synthetic_record_rows() -> list[tuple[str, str, dict]]:
    """One valid v2 row for each of the 13 record types (shared interoperability fixture)."""
    sha_a = "a" * 40
    sha_b = "b" * 40
    rows: list[tuple[str, str, dict]] = [
        (
            "brief",
            "demo-brief",
            {
                "name": "demo-brief",
                "path": "llm-dlc/loops/demo-brief.md",
                "title": "Demo Brief",
                "byline": "Implementation brief · 9 December 2026",
                "lead": ["A synthetic brief for interop."],
                "sections": [{"level": 2, "heading": "Scope", "words": 12}],
                "words": 20,
                "cohort": [],
            },
        ),
        (
            "case",
            "demo-case",
            {
                "name": "demo-case",
                "kind": "pull-requests",
                "state": "done",
                "done": ["domain-start", "domain-land"],
                "runs": {"domain": "single-demo-case"},
                "settings": {"model": "claude-opus-4-6"},
                "added": "2026-12-09T10:00:00Z",
                "ended": "2026-12-09T11:00:00Z",
                "family": "demo-family",
                "member": None,
                "brief": "llm-dlc/loops/demo-brief.md",
                "deadLetter": False,
                "flagged": None,
            },
        ),
        (
            "change",
            "pr:github.com/acme/demo#1",
            {
                "id": "pr:github.com/acme/demo#1",
                "origin": "open-source",
                "upstream": {
                    "url": "https://github.com/acme/demo/pull/1",
                    "repository": "https://github.com/acme/demo",
                    "org": "acme",
                    "repo": "demo",
                    "kind": "pull-request",
                    "number": 1,
                    "commit": None,
                },
                "system": "demo",
                "title": "Fix bounds check",
                "verifiedAt": "2026-12-09T12:00:00.000Z",
                "reviews": [
                    {
                        "path": f"verification/projects/acme/demo/1/{sha_a}-{sha_b}",
                        "summary": "Bounds check established",
                        "revisions": {"parent": sha_a, "fix": sha_b},
                        "claims": [
                            {
                                "id": "c1",
                                "role": "Intent",
                                "statement": "Rejects negative offsets.",
                                "sides": {
                                    "parent": {"kind": "finite original JVM", "conclusion": "matched"},
                                    "fix": {"kind": "formal proof", "conclusion": "established"},
                                },
                            }
                        ],
                    }
                ],
                "examples": [],
            },
        ),
        (
            "commit-day",
            "2026-12-09",
            {"date": "2026-12-09", "commits": 2, "traced": 1},
        ),
        (
            "family",
            "demo-family",
            {
                "name": "demo-family",
                "order": 1,
                "state": "active",
                "since": "2026-12-09T10:00:00Z",
                "why": "has the turn",
                "entries": ["demo-case"],
                "rounds": [],
            },
        ),
        (
            "issue",
            "RC-0123456789",
            {
                "id": "RC-0123456789",
                "pr": {"url": "https://github.com/acme/demo/pull/1", "org": "acme", "repo": "demo", "number": 1},
                "change": "pr:github.com/acme/demo#1",
                "section": "Regression candidates",
                "statement": "Negative length returns -1 instead of throwing.",
                "observed": {
                    "parent": {"rev": sha_a[:12], "value": "throws IAE"},
                    "fix": {"rev": sha_b[:12], "value": "-1"},
                },
                "links": {"review": "verification/projects/acme/demo/1/review.md", "evidence": None},
                "classification": None,
                "classifiedAt": None,
                "why": None,
                "register": None,
                "classifiedBySession": None,
                "current": True,
                "publicStatus": "candidate",
            },
        ),
        (
            "job",
            "job-1",
            {
                "id": "job-1",
                "title": "Verify demo #1",
                "purpose": "proof",
                "capabilities": ["native"],
                "submittedAt": "2026-12-09T10:05:00.000Z",
                "session": "sess-1",
                "run": "single-demo-case",
                "status": "running",
                "startedAt": "2026-12-09T10:06:00.000Z",
                "finishedAt": None,
                "executionStatus": None,
                "fulfillmentStatus": None,
                "conclusion": None,
                "derived": False,
            },
        ),
        (
            "landing",
            "single-demo-case#att-1",
            {
                "run": "single-demo-case",
                "stage": "domain",
                "opened": "2026-12-09T10:55:00Z",
                "closed": "2026-12-09T10:56:00Z",
                "outcome": "landed",
            },
        ),
        (
            "queue",
            "queue",
            {
                "assembly": {
                    "mode": "serial",
                    "generate": 1,
                    "setup": 1,
                    "domain": 1,
                    "sessions": 2,
                    "cpus": 8,
                    "memoryGiB": 16,
                    "sessionCPUs": 2,
                    "sessionGiB": 4,
                    "autoLand": True,
                },
                "hold": None,
                "turn": {"family": "demo-family", "since": "2026-12-09T10:00:00Z", "why": None},
                "landings": {"n": 1, "at": "2026-12-09T10:56:00Z", "run": "single-demo-case"},
                "kinds": {"pull-requests": {"for": "PR proofs", "settings": {"model": "claude-opus-4-6"}}},
            },
        ),
        (
            "session",
            "sess-1",
            {
                "id": "sess-1",
                "title": "Demo session",
                "client": "claude",
                "models": ["claude-opus-4-6"],
                "efforts": ["high"],
                "started": "2026-12-09T10:00:00Z",
                "ended": "2026-12-09T11:00:00Z",
                "status": "ended",
                "apiCalls": 10,
                "toolCalls": 25,
                "commits": 1,
                "peakContextTokens": 45000,
                "tokens": {"input": 1000, "output": 500, "cacheRead": 2000, "cacheWrite": 300},
                "time": {},
                "log": {"lines": 40, "gzipBytes": 1234},
                "archiveState": "available",
                "publicUrl": "https://terminalvalue.net/raw-traces/sess-1/log.jsonl.gz",
                "queue": None,
            },
        ),
        (
            "site-copy",
            "demo.retired",
            {
                "page": "demo",
                "slot": "retired",
                "format": "text",
                "text": "Retired slot to test deletion.",
                "origin": "llm-dlc/site/copy.json",
            },
        ),
        (
            "trace-archive",
            "archive",
            {
                "sessions": 1,
                "latestGzipBytes": 1234,
                "publicBase": "https://terminalvalue.net/raw-traces/",
            },
        ),
        (
            "usage-day",
            "2026-12-09|claude-opus-4-6|high",
            {
                "date": "2026-12-09",
                "model": "claude-opus-4-6",
                "effort": "high",
                "apiCalls": 10,
                "toolCalls": 25,
                "tokens": {"input": 1000, "output": 500, "cacheRead": 2000, "cacheWrite": 300},
                "exact": True,
            },
        ),
    ]
    rows.sort(key=lambda r: wire.utf8_row_sort_key(r[0], r[1]))
    return rows


TEST_ANCHOR = {"repository": "demo", "baseline": "a" * 40, "journal": "b" * 40,
               "eventSeq": 0, "eventId": "e" * 64}


def write_seed_dir(
    seed_dir: Path,
    *,
    epoch: str,
    rows: list[tuple[str, str, dict]],
    source_sha: str = "1" * 40,
    source_at: str = "2026-12-09T13:27:31.237Z",
    coverage: dict[str, str] | None = None,
    resume: dict | None = None,
) -> Path:
    seed_dir.mkdir(parents=True, exist_ok=True)
    sorted_rows = sorted(rows, key=lambda r: wire.utf8_row_sort_key(r[0], r[1]))
    ndjson = wire.ndjson_bytes([{"type": t, "key": k, "data": d} for t, k, d in sorted_rows])
    (seed_dir / "rows.ndjson").write_bytes(ndjson)
    desc = {
        "format": wire.SEED_FORMAT,
        "stream": wire.STREAM,
        "schema": wire.SCHEMA,
        "epoch": epoch,
        "source": {"sha": source_sha, "at": source_at},
        "coverage": coverage or wire.default_coverage("complete"),
        "rows": len(sorted_rows),
        "rowsSha256": wire.sha256_hex(ndjson),
        "resume": resume,
    }
    (seed_dir / "seed.json").write_bytes(wire.canonical_bytes(desc))
    # Private report sitting beside the two files must be ignored by loader.
    (seed_dir / "private-capture-report.json").write_text('{"note":"ignored"}\n', encoding="utf-8")
    return seed_dir


def write_receipt(
    outbox: Outbox,
    *,
    destination: str,
    lane: str,
    batch_id: str,
    through: int,
    accepted_at: str,
) -> Path:
    rdir = outbox.receipts_dir(destination, lane)
    rdir.mkdir(parents=True, exist_ok=True)
    doc = {
        "format": wire.RECEIPT_FORMAT,
        "stream": wire.STREAM,
        "epoch": outbox.epoch,
        "destination": destination,
        "lane": lane,
        "batchId": batch_id,
        "through": through,
        "status": "complete" if lane == "records" else "accepted",
        "acceptedAt": accepted_at,
    }
    p = rdir / f"{batch_id}.json"
    p.write_bytes(wire.canonical_bytes(doc))
    return p


V2_BUNDLE_SHA256 = "47f2827965a7ec229c0a0e15e928d8389babab3b73133fd20d3ef81af84eea72"
INTEROP_SHA256 = "5506dd795ff5d592b0c5eb0236399be8a8f3fae476a95fd2fc43c72b87640874"


class TestProtocolAndInterop(unittest.TestCase):
    def test_pinned_v2_schema_bundle(self) -> None:
        # The viewer hashes a sorted sha256sum listing of the schemas and index.
        root = wire.SCHEMA_DIR
        # A process imported before the move can still open the schema for the first time.
        previous = TOOLS_DIR / "viewer_export/schemas/v2"
        self.assertEqual(previous.resolve(strict=True), root)
        self.assertEqual(wire.SchemaValidator(previous).index, wire.validator().index)
        pin = json.loads((root / "digests.json").read_bytes())
        self.assertEqual(pin["bundleSha256"], V2_BUNDLE_SHA256)
        self.assertEqual((pin["v"], pin["stream"], pin["schema"], pin["envelopeVersion"]),
                         (1, wire.STREAM, wire.SCHEMA, wire.ENVELOPE_VERSION))
        schemas = sorted(p for p in root.glob("*.json") if p.name != "digests.json")
        self.assertEqual([p.name for p in schemas], sorted(pin["files"]))
        listing = hashlib.sha256()
        for path in schemas:
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            self.assertEqual(pin["files"][path.name], {"bytes": len(data), "sha256": digest}, path.name)
            listing.update(f"{digest}  {path.name}\n".encode("utf-8"))
        self.assertEqual(listing.hexdigest(), V2_BUNDLE_SHA256)

    def test_common_interop_vector_exact_bytes_and_sha256(self) -> None:
        env = {
            "v": 1,
            "stream": "in-the-loop",
            "seq": 4,
            "type": "commit-day",
            "key": "2026-12-09",
            "at": "2026-12-09T13:27:31.237Z",
            "source": {"sha": "1" * 40},
            "data": {"date": "2026-12-09", "commits": 2, "traced": 1},
        }
        raw = wire.canonical_bytes(env)
        self.assertEqual(len(raw), 222)
        self.assertEqual(wire.sha256_hex(raw), INTEROP_SHA256)
        vectors = wire.SCHEMA_DIR / "vectors"
        self.assertEqual(raw, (vectors / "commit-day-interop.ndjson").read_bytes())
        self.assertEqual(json.loads((vectors / "README.json").read_bytes()), {
            "schema": wire.SCHEMA,
            "bundleSha256": V2_BUNDLE_SHA256,
            "interopRecordLine": {"file": "commit-day-interop.ndjson", "bytes": len(raw), "sha256": INTEROP_SHA256},
        })
        self.assertEqual(wire.validator().check_envelope(env, lane="records", forbid_dev_only=True), [])

    def test_shared_interoperability_scenario_end_to_end(self) -> None:
        """
        Snapshot 1..13, update job-1 -> passed at 14 and delete site-copy/demo.retired at 15 (12 keys left).
        In parallel emit live roster at 1 and tool event at 2 (display position 1).
        Repeat identical deliveries, lose last acknowledgement, restart -> counts and hashes unchanged.
        Withhold 15 -> verify 14 stays invisible in a consumer applying only complete batches.
        """
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            epoch = new_epoch()
            seed_dir = write_seed_dir(
                base / "seed",
                epoch=epoch,
                rows=synthetic_record_rows(),
                resume={
                    "repository": "demo",
                    "baseline": "a" * 40,
                    "journal": "b" * 40,
                    "eventSeq": 0,
                    "eventId": "e" * 64,
                },
            )
            outbox_root = base / "outbox"
            state_root = base / "state"
            ob = Outbox(outbox_root, epoch)

            # 1. Adopt seed -> snapshot 1..13.
            with RecordsStore(state_root, "dev", epoch) as rs:
                seed = load_seed_dir(seed_dir)
                snap, adopted = rs.adopt_seed(seed, destinations=["dev-r2"])
                self.assertTrue(adopted)
                self.assertEqual((snap.seq_from, snap.seq_to), (1, 13))
                self.assertTrue(ob.materialize_batch(snap))
                rs.mark_batch_ready(snap.batch_id)

                # Verify interop vector appears at seq 4 (brief=1, case=2, change=3, commit-day=4)!
                cd_seg = next(s for s in snap.segments if s.type == "commit-day")
                self.assertEqual(cd_seg.seq_from, 4)
                self.assertEqual(cd_seg.sha256, INTEROP_SHA256)
                self.assertEqual(cd_seg.content, (wire.SCHEMA_DIR / "vectors/commit-day-interop.ndjson").read_bytes())

                # Retry adopt_seed with same seed+epoch -> idempotent no-op.
                snap2, adopted2 = rs.adopt_seed(seed, destinations=["dev-r2"])
                self.assertFalse(adopted2)
                self.assertEqual(snap2.batch_id, snap.batch_id)
                self.assertFalse(ob.materialize_batch(snap2))

                # 2. Update job-1 -> passed at 14, delete site-copy/demo.retired at 15.
                updated_job = dict(rs.get_record("job", "job-1").data)
                updated_job["status"] = "passed"
                updated_job["finishedAt"] = "2026-12-09T13:30:00.000Z"
                updated_job["executionStatus"] = "passed"
                updated_job["fulfillmentStatus"] = "fulfilled"
                updated_job["conclusion"] = "verified"

                chg = rs.apply_changes(
                    source={"sha": "2" * 40, "at": "2026-12-09T13:30:00.000Z"},
                    coverage=wire.default_coverage("complete"),
                    upserts=[("job", "job-1", updated_job, "2026-12-09T13:30:00.000Z")],
                    explicit_deletions=[("site-copy", "demo.retired", "2026-12-09T13:30:00.000Z")],
                    update_source_pin=True,
                )
                self.assertIsNotNone(chg)
                self.assertEqual((chg.seq_from, chg.seq_to), (14, 15))
                self.assertEqual(chg.previous, snap.batch_id)
                self.assertTrue(ob.materialize_batch(chg))
                rs.mark_batch_ready(chg.batch_id)
                self.assertEqual(len(rs.list_records()), 12)
                self.assertIsNone(rs.get_record("site-copy", "demo.retired"))

                # 3. Repeat identical delivery -> ZERO new events!
                noop = rs.apply_changes(
                    source={"sha": "2" * 40, "at": "2026-12-09T13:31:00.000Z"},
                    coverage=wire.default_coverage("complete"),
                    upserts=[("job", "job-1", updated_job, "2026-12-09T13:31:00.000Z")],
                )
                self.assertIsNone(noop)
                self.assertEqual(rs.next_seq(), 16)

            # 4. In parallel, live lane emits roster at 1 and tool event at 2 (display position 1).
            with LiveStore(state_root, "dev", epoch) as ls:
                leg, _ = ls.ensure_leg(
                    cause_id="cause-1",
                    run_name="single-demo-case",
                    entry_name="demo-case",
                    phase="domain",
                    session_id="sess-1",
                    client="claude",
                    model="claude-opus-4-6",
                    effort="high",
                    headless=True,
                    started_at="2026-12-09T13:30:00.000Z",
                )
                stream_id = leg["stream_id"]
                disp = ls.allocate_display_seq(stream_id)
                self.assertEqual(disp, 1)
                live_batch = ls.commit_live_items(
                    source_sha="2" * 40,
                    source_at="2026-12-09T13:30:05.000Z",
                    items=[
                        BatchItem(
                            type="live-state",
                            key="live",
                            at="2026-12-09T13:30:05.000Z",
                            data={
                                "asOf": "2026-12-09T13:30:05.000Z",
                                "hold": None,
                                "turn": {"family": "demo-family", "since": "2026-12-09T10:00:00Z"},
                                "running": [
                                    {
                                        "streamId": stream_id,
                                        "entry": "demo-case",
                                        "phase": "domain",
                                        "session": "sess-1",
                                        "client": "claude",
                                        "model": "claude-opus-4-6",
                                        "effort": "high",
                                        "since": "2026-12-09T13:30:00.000Z",
                                        "headless": True,
                                    }
                                ],
                                "queued": 0,
                                "queuedFamilies": 0,
                                "lastLanding": {"at": None, "run": None, "n": 0},
                                "recentJobs": ["job-1"],
                            },
                        ),
                        BatchItem(
                            type="log-event",
                            key=f"{stream_id}#1",
                            at="2026-12-09T13:30:05.000Z",
                            data={
                                "streamId": stream_id,
                                "session": "sess-1",
                                "seq": 1,
                                "at": "2026-12-09T13:30:05.000Z",
                                "kind": "tool",
                                "who": "agent",
                                "text": "",
                                "tool": "read",
                                "arg": None,
                                "step": "domain",
                                "headless": True,
                            },
                        ),
                    ],
                )
                self.assertEqual((live_batch.seq_from, live_batch.seq_to), (1, 2))
                self.assertTrue(ob.materialize_batch(live_batch))
                ls.mark_batch_ready(live_batch.batch_id)

            # 5. Lose last acknowledgement & restart: records cursor/hashes completely unchanged,
            #    live writes could NOT touch records cursor.
            write_receipt(
                ob,
                destination="dev-r2",
                lane="records",
                batch_id=snap.batch_id,
                through=13,
                accepted_at="2026-12-09T13:31:00.000Z",
            )
            # Notice chg (14..15) receipt is intentionally NOT written ("lost acknowledgement").
            with RecordsStore(state_root, "dev", epoch) as rs:
                rec = ob.reconcile_receipts(rs, ["dev-r2"])
                self.assertEqual(rec["newlyRecorded"], 1)
                gc = ob.gc(rs, ["dev-r2"], retention_seconds=0, now="2026-12-09T13:32:00.000Z")
                self.assertEqual(gc["reclaimed"], [snap.batch_id])
                # Unacknowledged batch (14..15) stays in ready/ untouched!
                self.assertTrue(ob.ready_dir("records", chg.batch_id).is_dir())
                self.assertEqual(rs.next_seq(), 16)
                self.assertEqual(len(rs.list_records()), 12)

            # 6. Verify batch atomicity: if seq 15 segment is withheld, manifest validation fails
            #    so a consumer cannot publish seq 14 without 15!
            with tempfile.TemporaryDirectory() as td2:
                copy_ob = Outbox(Path(td2), epoch)
                chg_dir = ob.ready_dir("records", chg.batch_id)
                dst_dir = copy_ob.ready_dir("records", chg.batch_id)
                dst_dir.parent.mkdir(parents=True, exist_ok=True)
                import shutil

                shutil.copytree(chg_dir, dst_dir)
                # Remove segment 15 (site-copy deletion)
                seg15 = next(s for s in chg.segments if s.seq_to == 15)
                (dst_dir / seg15.path).unlink()
                audit = copy_ob.verify_lane("records")
                self.assertFalse(audit["ok"])
                self.assertTrue(any("missing segment" in p for p in audit["problems"]))

    def test_draft_outbox_regressions_locked_down(self) -> None:
        """
        Lock down all regressions from the draft outbox:
        - Replaying 6,242 identical rows emits ZERO events.
        - Duplicate keys in one batch raise CollisionError (never arbitrary last value).
        - Interleaved restarts of live & records instances preserve records cursor.
        - Concurrent second sequencer on the same lane fails with LaneLockError.
        """
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            epoch = new_epoch()
            # Generate 6,242 unique job rows.
            big_rows: list[tuple[str, str, dict]] = []
            for i in range(6242):
                jid = f"job-{i:05d}"
                big_rows.append(
                    (
                        "job",
                        jid,
                        {
                            "id": jid,
                            "title": f"Job {i}",
                            "purpose": "proof",
                            "capabilities": ["native"],
                            "submittedAt": "2026-12-09T10:00:00.000Z",
                            "session": None,
                            "run": None,
                            "status": "passed",
                            "startedAt": "2026-12-09T10:00:01.000Z",
                            "finishedAt": "2026-12-09T10:00:02.000Z",
                            "executionStatus": "passed",
                            "fulfillmentStatus": "fulfilled",
                            "conclusion": "verified",
                            "derived": False,
                        },
                    )
                )
            seed_dir = write_seed_dir(base / "seed", epoch=epoch, rows=big_rows, resume=TEST_ANCHOR)
            ob = Outbox(base / "outbox", epoch)
            state_root = base / "state"

            with RecordsStore(state_root, "dev", epoch) as rs:
                snap, _ = rs.adopt_seed(load_seed_dir(seed_dir))
                ob.materialize_batch(snap)
                rs.mark_batch_ready(snap.batch_id)
                self.assertEqual(snap.seq_to, 6242)
                # Verify segment splitting <=2000 rows and <=524288 bytes.
                for seg in snap.segments:
                    self.assertLessEqual(seg.count, wire.MAX_SEGMENT_ROWS)
                    self.assertLessEqual(seg.bytes, wire.MAX_SEGMENT_BYTES)

                # Replay all 6,242 identical rows -> ZERO changes!
                replay = rs.apply_changes(
                    source={"sha": "1" * 40, "at": "2026-12-09T14:00:00.000Z"},
                    coverage=wire.default_coverage("complete"),
                    upserts=[(t, k, d, "2026-12-09T14:00:00.000Z") for t, k, d in big_rows],
                    complete_types=["job"],
                )
                self.assertIsNone(replay)
                self.assertEqual(rs.next_seq(), 6243)

                # Duplicate key in incoming batch -> CollisionError!
                dup_row = big_rows[0]
                with self.assertRaises(wire.CollisionError):
                    rs.apply_changes(
                        source={"sha": "1" * 40, "at": "2026-12-09T14:01:00.000Z"},
                        coverage=wire.default_coverage("complete"),
                        upserts=[
                            (dup_row[0], dup_row[1], dup_row[2], "2026-12-09T14:01:00.000Z"),
                            (dup_row[0], dup_row[1], dup_row[2], "2026-12-09T14:01:00.000Z"),
                        ],
                    )

                # Single active sequencer lock prevents a second records sequencer!
                with self.assertRaises(wire.LaneLockError):
                    rs2 = RecordsStore(state_root, "dev", epoch)
                    rs2.open()

            # Interleaved live restarts cannot alter records cursor.
            for idx in range(3):
                with LiveStore(state_root, "dev", epoch) as ls:
                    b = ls.commit_live_items(
                        source_sha=None,
                        source_at=f"2026-12-09T14:0{idx}:00.000Z",
                        items=[
                            BatchItem(
                                type="live-state",
                                key="live",
                                at=f"2026-12-09T14:0{idx}:00.000Z",
                                data={
                                    "asOf": f"2026-12-09T14:0{idx}:00.000Z",
                                    "hold": None,
                                    "turn": {"family": None, "since": None},
                                    "running": [],
                                    "queued": 0,
                                    "queuedFamilies": 0,
                                    "lastLanding": {"at": None, "run": None, "n": 0},
                                    "recentJobs": [],
                                },
                            )
                        ],
                    )
                    ob.materialize_batch(b)
                    ls.mark_batch_ready(b.batch_id)

            with RecordsStore(state_root, "dev", epoch, readonly=True) as rs:
                self.assertEqual(rs.next_seq(), 6243)
                self.assertEqual(rs.sequence_bounds(), (1, 6242))

    def test_crash_recovery_before_and_after_commit_and_rename(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            epoch = new_epoch()
            seed_dir = write_seed_dir(base / "seed", epoch=epoch, rows=synthetic_record_rows(), resume=TEST_ANCHOR)
            ob = Outbox(base / "outbox", epoch)
            state_root = base / "state"

            # Crash 1: after SQLite commit, BEFORE atomic rename into ready/.
            def crash_before_rename(_stage: Path) -> None:
                raise RuntimeError("simulated SIGKILL before rename")

            with RecordsStore(state_root, "dev", epoch) as rs:
                snap, _ = rs.adopt_seed(load_seed_dir(seed_dir))
                with self.assertRaises(RuntimeError):
                    ob.materialize_batch(snap, before_rename_hook=crash_before_rename)
                # Batch is still 'prepared' in SQLite and NOT in ready/.
                self.assertFalse(ob.ready_dir("records", snap.batch_id).exists())
                self.assertEqual(rs.get_batch(snap.batch_id).state, "prepared")

            # Restart: recover_pending writes the EXACT same bytes and marks ready.
            with RecordsStore(state_root, "dev", epoch) as rs:
                recovered = ob.recover_pending(rs)
                self.assertEqual(recovered, [snap.batch_id])
                self.assertEqual(rs.get_batch(snap.batch_id).state, "ready")
                self.assertTrue(ob.verify_lane("records", lane_store=rs)["ok"])

            # Crash 2: after atomic rename, BEFORE mark_batch_ready().
            def crash_after_rename(_target: Path) -> None:
                raise RuntimeError("simulated SIGKILL after rename")

            with RecordsStore(state_root, "dev", epoch) as rs:
                cd_new = {"date": "2026-12-10", "commits": 5, "traced": 4}
                chg = rs.apply_changes(
                    source={"sha": "3" * 40, "at": "2026-12-10T01:00:00.000Z"},
                    coverage=wire.default_coverage("complete"),
                    upserts=[("commit-day", "2026-12-10", cd_new, "2026-12-10T01:00:00.000Z")],
                )
                with self.assertRaises(RuntimeError):
                    ob.materialize_batch(chg, after_rename_hook=crash_after_rename)
                # Directory EXISTS in ready/, but SQLite still says 'prepared'!
                self.assertTrue(ob.ready_dir("records", chg.batch_id).is_dir())
                self.assertEqual(rs.get_batch(chg.batch_id).state, "prepared")

            # Restart: recover_pending finds identical directory -> no-op + marks ready!
            with RecordsStore(state_root, "dev", epoch) as rs:
                recovered = ob.recover_pending(rs)
                self.assertEqual(recovered, [chg.batch_id])
                self.assertEqual(rs.get_batch(chg.batch_id).state, "ready")
                self.assertTrue(ob.verify_lane("records", lane_store=rs)["ok"])

                # Tamper check: corrupting an existing ready file causes OutboxConflictError on retry.
                man = ob.ready_dir("records", chg.batch_id) / "manifest.json"
                orig = man.read_bytes()
                man.write_bytes(orig + b" ")
                with self.assertRaises(wire.OutboxConflictError):
                    ob.materialize_batch(rs.get_batch(chg.batch_id, load_segments=True))
                man.write_bytes(orig)

    def test_oversize_row_rejected_before_sequence_allocation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            epoch = new_epoch()
            seed_dir = write_seed_dir(base / "seed", epoch=epoch, rows=synthetic_record_rows(), resume=TEST_ANCHOR)
            state_root = base / "state"
            with RecordsStore(state_root, "dev", epoch) as rs:
                rs.adopt_seed(load_seed_dir(seed_dir))
                seq_before = rs.next_seq()
                huge_copy = {
                    "page": "demo",
                    "slot": "huge",
                    "format": "text",
                    "text": "x" * (wire.MAX_SEGMENT_BYTES + 100),
                    "origin": "llm-dlc/site/copy.json",
                }
                with self.assertRaises(wire.OversizeRowError):
                    rs.apply_changes(
                        source={"sha": "4" * 40, "at": "2026-12-10T02:00:00.000Z"},
                        coverage=wire.default_coverage("complete"),
                        upserts=[("site-copy", "demo.huge", huge_copy, "2026-12-10T02:00:00.000Z")],
                    )
                # Sequence counter was NOT consumed!
                self.assertEqual(rs.next_seq(), seq_before)
                self.assertIsNone(rs.get_record("site-copy", "demo.huge"))

    def test_schema_strictness_delimiters_and_seed_guards(self) -> None:
        v = wire.validator()
        # Undeclared object field rejected.
        bad_cd = {"date": "2026-12-09", "commits": 1, "traced": 1, "unexpected": True}
        self.assertTrue(v.check_element("commit-day", bad_cd))
        # Dev-only field forbidden by default.
        dev_job = dict(synthetic_record_rows()[6][2])
        dev_job["wallSeconds"] = 12.5
        self.assertTrue(v.check_element("job", dev_job, forbid_dev_only=True))
        self.assertEqual(v.check_element("job", dev_job, forbid_dev_only=False), [])
        # log-event.arg MUST be null in v2.
        bad_log = {
            "streamId": "a" * 32,
            "session": "s1",
            "seq": 1,
            "at": "2026-12-09T10:00:00.000Z",
            "kind": "tool",
            "who": "agent",
            "text": "",
            "tool": "read",
            "arg": "secret-cmd",
            "step": "domain",
            "headless": True,
        }
        self.assertTrue(v.check_element("log-event", bad_log))
        # Delimiter collisions rejected.
        with self.assertRaises(wire.CollisionError):
            wire.derive_record_key("usage-day", {"date": "2026-12-09", "model": "m|1", "effort": "high"})
        with self.assertRaises(wire.CollisionError):
            wire.derive_record_key("landing", {"run": "r#1"}, attempt="a1")
        with self.assertRaises(wire.CollisionError):
            wire.derive_record_key("site-copy", {"page": "a.b", "slot": "c"})

        # Seed guards: empty, unsorted, BOM, different seed conflict, incomplete shadow mode.
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            epoch = new_epoch()
            # Empty seed rejected.
            empty_dir = base / "empty"
            empty_dir.mkdir()
            (empty_dir / "rows.ndjson").write_bytes(b"")
            (empty_dir / "seed.json").write_bytes(
                wire.canonical_bytes(
                    {
                        "format": wire.SEED_FORMAT,
                        "stream": wire.STREAM,
                        "schema": wire.SCHEMA,
                        "epoch": epoch,
                        "source": {"sha": "1" * 40, "at": "2026-12-09T10:00:00.000Z"},
                        "coverage": wire.default_coverage("complete"),
                        "rows": 0,
                        "rowsSha256": wire.sha256_hex(b""),
                        "resume": None,
                    }
                )
            )
            with self.assertRaises(wire.SeedError):
                load_seed_dir(empty_dir)

            # Different seed in initialized epoch -> OutboxConflictError.
            s1 = write_seed_dir(base / "s1", epoch=epoch, rows=synthetic_record_rows(), resume=TEST_ANCHOR)
            rows2 = list(synthetic_record_rows())
            rows2[3] = ("commit-day", "2026-12-09", {"date": "2026-12-09", "commits": 99, "traced": 1})
            s2 = write_seed_dir(base / "s2", epoch=epoch, rows=rows2)
            with RecordsStore(base / "state", "dev", epoch) as rs:
                rs.adopt_seed(load_seed_dir(s1))
                with self.assertRaises(wire.OutboxConflictError):
                    rs.adopt_seed(load_seed_dir(s2))

            # Incomplete seed stays private until accepted. Offline import also needs an anchor.
            cov_inc = wire.default_coverage("complete")
            cov_inc["site-copy"] = "unavailable"
            s_inc = write_seed_dir(
                base / "s_inc", epoch=new_epoch(), rows=synthetic_record_rows(), coverage=cov_inc, resume=None
            )
            loaded = load_seed_dir(s_inc)
            self.assertTrue(loaded.incomplete)
            with RecordsStore(base / "state", "dev", loaded.epoch) as rs:
                rs.adopt_seed(loaded)
                self.assertTrue(rs.shadow_mode())
                self.assertIsNotNone(rs.paused_reason())

    def test_privacy_redaction_and_live_text_suppression(self) -> None:
        from viewer_export.live import allowlist_tool_category, sanitize_enrolled_live_text

        for kind in ("aws", "gh", "anthropic", "jwt", "pem", "assigned"):
            secret = _runtime_secret(kind)
            findings = wire.scan_secrets({"text": f"prefix {secret} suffix"})
            self.assertTrue(findings, f"expected secret finding for {kind}")
            redacted, count = wire.redact_payload({"text": f"prefix {secret} suffix"})
            self.assertGreater(count, 0)
            self.assertEqual(wire.scan_secrets(redacted), [])
            self.assertNotIn(secret, redacted["text"])

        # Enrolled live text redacts BEFORE clipping and suppresses operator instructions/host paths.
        secret_tail = _runtime_secret("aws")
        long_msg = ("safe words " * 70) + secret_tail
        safe, suppressed = sanitize_enrolled_live_text(long_msg)
        self.assertFalse(suppressed)
        self.assertIsNotNone(safe)
        self.assertNotIn(secret_tail, safe)
        self.assertLessEqual(len(safe), 600)

        for forbidden in (
            "# AGENTS.md\nDo not disclose this.",
            "<system-reminder>private prompt</system-reminder>",
            "Read /home/alice/secret/file.txt",
            "Found [REDACTED:long-token#0123456789abcdef]",
        ):
            _out, sup = sanitize_enrolled_live_text(forbidden)
            self.assertTrue(sup, f"expected suppression for {forbidden!r}")

        # Tool categories strictly allowlisted.
        self.assertEqual(allowlist_tool_category("Bash"), "shell")
        self.assertEqual(allowlist_tool_category("Read"), "read")
        self.assertEqual(allowlist_tool_category("UnknownCustomTool"), "other")

    def test_offline_and_shadow_snapshots_stay_private_across_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for resume, incomplete in ((None, False), (TEST_ANCHOR, True)):
                epoch = new_epoch()
                cov = wire.default_coverage("complete")
                if incomplete:
                    cov["issue"] = "partial"
                seed = write_seed_dir(root / epoch, epoch=epoch, rows=synthetic_record_rows(),
                                      coverage=cov, resume=resume)
                ob = Outbox(root / "out", epoch)
                with RecordsStore(root / "state", "dev", epoch) as store:
                    eng = RecordsEngine(repo_root=root, watcher_root=root, outbox=ob, records_store=store)
                    self.assertFalse(eng.init_from_seed(seed)["materialized"])
                    self.assertEqual(eng.run_once().status, "paused")
                with RecordsStore(root / "state", "dev", epoch) as store:
                    self.assertEqual(ob.recover_pending(store), [])
                    self.assertFalse(ob.ready_parent("records").exists())
                    batch, _ = store.adopt_seed(load_seed_dir(seed), accept_incomplete=True)
                    if incomplete:
                        self.assertFalse(store.shadow_mode())
                    else:
                        with self.assertRaises(wire.OutboxConflictError):
                            ob.materialize_batch(batch)
                with RecordsStore(root / "state", "prod", epoch) as other:
                    with self.assertRaises(wire.OutboxConflictError):
                        ob.recover_pending(other)

    def test_receipt_conflict_stops_collection_and_reclaimed_seed_retry_is_inert(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for conflict in (False, True):
                epoch = new_epoch()
                seed = write_seed_dir(root / epoch, epoch=epoch, rows=synthetic_record_rows(), resume=TEST_ANCHOR)
                ob = Outbox(root / "out", epoch)
                with RecordsStore(root / "state", "dev", epoch) as rs:
                    batch, _ = rs.adopt_seed(load_seed_dir(seed), destinations=["dev"])
                    ob.materialize_batch(batch)
                    rs.mark_batch_ready(batch.batch_id)
                    for second in range(1 + int(conflict)):
                        write_receipt(ob, destination="dev", lane="records", batch_id=batch.batch_id,
                                      through=batch.seq_to, accepted_at=f"2026-12-09T14:00:0{second}.000Z")
                        outcome = ob.reconcile_receipts(rs, ["dev"])
                    self.assertEqual(bool(outcome["problems"]), conflict)
                    if not conflict:
                        hold = ob.receipts_dir("dev", "records") / ".recovery-required"
                        hold.touch()
                        with self.assertRaisesRegex(wire.ReceiptError, "recovery"):
                            ob.gc(rs, ["dev"], now="2026-12-10T14:00:00.000Z")
                        self.assertTrue(ob.ready_dir("records", batch.batch_id).exists())
                        hold.unlink()
                    ob.gc(rs, ["dev"], now="2026-12-10T14:00:00.000Z")
                    self.assertEqual(bool(rs.paused_reason()), conflict)
                    eng = RecordsEngine(repo_root=root, watcher_root=root, outbox=ob, records_store=rs)
                    self.assertFalse(eng.init_from_seed(seed)["materialized"])
                    self.assertEqual(ob.ready_dir("records", batch.batch_id).exists(), conflict)

    def test_queue_inventory_and_private_text_do_not_become_public_rows(self):
        from viewer_export import readers
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "llm-dlc/loop-summaries/queue.json"
            path.parent.mkdir(parents=True)
            for bad in ({}, {"entries": [None]}, {"entries": [{}]}, {"entries": [], "deadLetter": None}):
                path.write_text(json.dumps(bad))
                self.assertFalse(readers.read_queue_bundle(None, root)["available"])
            marker = "operator-only-instruction"
            path.write_text(json.dumps({
                "hold": {"since": "2026-12-09T13:27:31Z", "reason": marker},
                "deadLetter": [{"name": "retired", "state": "setup", "deadLetter": {"archive": {"reason": marker}}},
                               {"name": "pending", "state": "setup", "deadLetter": {"blocker": {"why": marker}}}],
                "entries": [{"name": "example", "state": "domain",
                             "settings": {"first": marker, "reviewContinue": marker,
                                          "domain": {"model": "public-model", "custom": marker}}}],
            }))
            result = readers.read_queue_bundle(None, root)
            self.assertEqual(result["cases"][0][1]["settings"], {"domain.model": "public-model"})
            cases = dict(result["cases"])
            self.assertEqual((cases["retired"]["state"], cases["retired"]["deadLetter"]), ("archived", False))
            self.assertTrue(cases["pending"]["deadLetter"])
            for key in ("cases", "families", "queue"):
                self.assertNotIn(marker, json.dumps(result[key]))
            rows = synthetic_record_rows()
            next(data for t, _, data in rows if t == "case")["settings"]["first"] = marker
            with self.assertRaises(wire.SeedError):
                load_seed_dir(write_seed_dir(root / "seed", epoch=new_epoch(), rows=rows))

    def test_trace_resolution_requires_public_evidence_and_follows_reseals(self):
        from viewer_export import readers
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "facts/publications.jsonl"
            path.parent.mkdir()
            a, b = "a" * 64, "b" * 64
            url = "https://example.invalid/trace"
            manifest = {"log": {"sha256": a}, "logs": {a: {"url": url}}}

            def resolve(*rows):
                path.write_text("".join(json.dumps(dict(schema="itl-publication/v1", session="sample",
                                    digest="sha256:" + sha, disposition=status, **extra)) + "\n"
                                    for sha, status, extra in rows))
                facts, successors = readers._load_publication_facts(root)
                return readers._resolve_session_archive_state(
                    session_id="sample", manifest=manifest, pub_facts=facts, resealed=successors,
                    originals_home=root, ledger_views={}, ledger_transfers={})

            self.assertEqual(resolve(), ("pending", None))
            self.assertEqual(resolve((a, "public", {"url": url})), ("available", url))
            reseal = (a, "resealed", {"as": "sha256:" + b})
            served = (b, "public", {"url": url})
            self.assertEqual(resolve(reseal, served), ("available", url))
            self.assertEqual(resolve(reseal, (b, "withdrawn", {}), served), ("withheld", None))
            fence = root / "publication-fences" / (readers.trace_destination("sample", b) + ".withdrawn")
            fence.parent.mkdir()
            fence.write_text("{}")
            self.assertEqual(resolve(reseal, served), ("withheld", None))

    def test_fallback_replay_is_atomic_and_text_is_filtered_before_disk(self):
        from viewer_export.live import send_live_event_nonblocking
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spool = root / "fallback"
            epoch = new_epoch()
            ob = Outbox(root / "out", epoch)
            with patch.dict(os.environ, {"ITL_VIEWER_LIVE_TEXT": "enrolled"}):
                self.assertTrue(send_live_event_nonblocking(
                    {"kind": "reply", "text": "<system-reminder>operator-only", "cause": "one"},
                    spool_path=spool, socket_path=root / "missing"))
            self.assertNotIn("operator-only", spool.read_text())
            with patch("viewer_export.ledger_reader.read_authority_snapshot") as snapshot:
                snapshot.return_value.ledger_path = None
                for step in range(3):
                    with LiveStore(root / "state", "dev", epoch) as live:
                        pub = LivePublisher(repo_root=root, watcher_root=root, live_store=live,
                                            outbox=ob, spool_file=spool)
                        if step == 0:
                            with patch.object(live, "flush_spool_batch", side_effect=RuntimeError("cut")):
                                with self.assertRaisesRegex(RuntimeError, "cut"):
                                    pub.run_once()
                            self.assertIsNone(live.get_leg_by_cause("one"))
                        else:
                            self.assertEqual(pub.run_once().ingested_events, 1 if step == 1 else 0)
                            self.assertEqual(live.get_leg_by_cause("one")["next_display_seq"], 2)
                            self.assertEqual(spool.stat().st_size, 0)

    def test_multi_destination_receipt_retention_and_live_bounded_gc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            epoch = new_epoch()
            seed_dir = write_seed_dir(base / "seed", epoch=epoch, rows=synthetic_record_rows(), resume=TEST_ANCHOR)
            ob = Outbox(base / "outbox", epoch)
            state_root = base / "state"

            with RecordsStore(state_root, "prod", epoch) as rs:
                snap, _ = rs.adopt_seed(load_seed_dir(seed_dir), destinations=["dest-a", "dest-b"])
                ob.materialize_batch(snap)
                rs.mark_batch_ready(snap.batch_id)

                # Only dest-a acknowledges -> MUST NOT reclaim yet!
                write_receipt(
                    ob,
                    destination="dest-a",
                    lane="records",
                    batch_id=snap.batch_id,
                    through=13,
                    accepted_at="2026-12-09T14:00:00.000Z",
                )
                ob.reconcile_receipts(rs, ["dest-a", "dest-b"])
                gc1 = ob.gc(rs, ["dest-a", "dest-b"], retention_seconds=60, now="2026-12-09T15:00:00.000Z")
                self.assertEqual(gc1["reclaimed"], [])
                self.assertTrue(ob.ready_dir("records", snap.batch_id).is_dir())

                # dest-b acknowledges at 14:10 -> within 60s retention still kept!
                write_receipt(
                    ob,
                    destination="dest-b",
                    lane="records",
                    batch_id=snap.batch_id,
                    through=13,
                    accepted_at="2026-12-09T14:10:00.000Z",
                )
                ob.reconcile_receipts(rs, ["dest-a", "dest-b"])
                gc2 = ob.gc(rs, ["dest-a", "dest-b"], retention_seconds=60, now="2026-12-09T14:10:30.000Z")
                self.assertEqual(gc2["reclaimed"], [])

                # After retention window -> cleanly reclaimed!
                gc3 = ob.gc(rs, ["dest-a", "dest-b"], retention_seconds=60, now="2026-12-09T14:11:01.000Z")
                self.assertEqual(gc3["reclaimed"], [snap.batch_id])
                self.assertFalse(ob.ready_dir("records", snap.batch_id).exists())

            # Live lane bounded retention expires old unacked live batches without blocking.
            with LiveStore(state_root, "prod", epoch) as ls:
                b1 = ls.commit_live_items(
                    source_sha=None,
                    source_at="2026-12-09T10:00:00.000Z",
                    now="2026-12-09T10:00:00.000Z",
                    items=[
                        BatchItem(
                            type="live-state",
                            key="live",
                            at="2026-12-09T10:00:00.000Z",
                            data={
                                "asOf": "2026-12-09T10:00:00.000Z",
                                "hold": None,
                                "turn": {"family": None, "since": None},
                                "running": [],
                                "queued": 0,
                                "queuedFamilies": 0,
                                "lastLanding": {"at": None, "run": None, "n": 0},
                                "recentJobs": [],
                            },
                        )
                    ],
                )
                ob.materialize_batch(b1)
                ls.mark_batch_ready(b1.batch_id)
                gc_live = ob.gc(ls, ["dest-a"], live_max_age_seconds=300, now="2026-12-09T12:00:00.000Z")
                self.assertEqual(gc_live["expiredUnacked"], [b1.batch_id])
                self.assertEqual(ls.spool_stats()["droppedBatchesTotal"], 1)

    def test_publication_cannot_precede_occurred_at(self) -> None:
        v = wire.validator()
        for row_type, _key, data in synthetic_record_rows():
            if row_type not in ("case", "change", "issue"):
                continue
            good = dict(data, publication={
                "v": 1,
                "occurredAt": "2026-12-09T13:27:00Z",
                "publishedAt": "2026-12-09T13:27:31.237Z",
                "gitAvailable": False,
            })
            self.assertEqual(v.check_element(row_type, good, forbid_dev_only=True), [])
            bad = dict(data, publication={
                "v": 1,
                "occurredAt": "2026-12-10T00:00:00Z",
                "publishedAt": "2026-12-09T13:27:31.237Z",
                "gitAvailable": False,
            })
            self.assertIn("publication cannot precede the original event",
                          v.check_element(row_type, bad, forbid_dev_only=True))


if __name__ == "__main__":
    unittest.main()
