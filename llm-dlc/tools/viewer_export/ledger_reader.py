"""Bounded, read-only reader for the commit writer's descriptor journal and SQLite ledger."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

from . import wire

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import writer_ledger  # noqa: E402

REF_BASE = "refs/itl/writer/v1/base"
REF_LINE = "refs/itl/writer/v1/line"
REF_JOURNAL = "refs/itl/writer/v1/journal"
REF_CONTROL = "refs/itl/writer/v1/control"
WRITER_FORMAT = "itl-commit-writer/v1"


@dataclasses.dataclass(frozen=True)
class AuthoritySnapshot:
    configured: bool
    git_common_dir: Path | None
    writer_dir: Path | None
    ledger_path: Path | None
    repository: str | None
    baseline_oid: str | None
    baseline_after: str | None
    journal_oid: str | None
    line_sha: str | None
    mode: str  # "active" | "paused" | "uninitialized"
    mode_generation: int
    ledger_cursor_oid: str | None
    reconciliation_lag: bool
    latest_seq: int
    latest_event_id: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "configured": self.configured,
            "repository": self.repository,
            "baseline": self.baseline_oid,
            "baselineAfter": self.baseline_after,
            "journal": self.journal_oid,
            "line": self.line_sha,
            "mode": self.mode,
            "modeGeneration": self.mode_generation,
            "ledgerCursor": self.ledger_cursor_oid,
            "reconciliationLag": self.reconciliation_lag,
            "latestSeq": self.latest_seq,
            "latestEventId": self.latest_event_id,
        }


def _git(repo_root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = {"GIT_OPTIONAL_LOCKS": "0", **{k: v for k, v in dict(__import__("os").environ).items() if k != "GIT_DIR" and k != "GIT_WORK_TREE"}}
    return subprocess.run(
        ["git", "-C", str(repo_root), "--no-replace-objects", *args],
        text=True,
        capture_output=True,
        check=check,
        env=env,
    )


def git_common_dir(repo_root: Path) -> Path | None:
    proc = _git(repo_root, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False)
    if proc.returncode != 0:
        return None
    out = proc.stdout.strip()
    return Path(out) if out else None


def git_ref(repo_root: Path, ref_name: str) -> str | None:
    proc = _git(repo_root, "rev-parse", "--verify", "--quiet", ref_name, check=False)
    if proc.returncode != 0:
        return None
    val = proc.stdout.strip()
    return val or None


def is_ancestor(repo_root: Path, older: str, newer: str) -> bool:
    if not older or not newer:
        return False
    if older == newer:
        return True
    proc = _git(repo_root, "merge-base", "--is-ancestor", older, newer, check=False)
    return proc.returncode == 0


def read_descriptor(repo_root: Path, oid: str) -> tuple[dict[str, Any], list[str]]:
    proc = _git(repo_root, "cat-file", "commit", oid, check=True)
    header, _, body = proc.stdout.partition("\n\n")
    parents = [line.split(" ", 1)[1] for line in header.splitlines() if line.startswith("parent ")]
    doc = json.loads(body)
    if not isinstance(doc, dict) or doc.get("schema") != WRITER_FORMAT:
        raise wire.ExportError(f"descriptor {oid} does not match {WRITER_FORMAT}")
    return doc, parents


def read_authority_snapshot(repo_root: Path) -> AuthoritySnapshot:
    """Take a short, read-only snapshot of writer refs and ledger metadata, then close SQLite."""
    common = git_common_dir(repo_root)
    if common is None:
        return AuthoritySnapshot(
            configured=False,
            git_common_dir=None,
            writer_dir=None,
            ledger_path=None,
            repository=None,
            baseline_oid=None,
            baseline_after=None,
            journal_oid=None,
            line_sha=None,
            mode="uninitialized",
            mode_generation=0,
            ledger_cursor_oid=None,
            reconciliation_lag=False,
            latest_seq=0,
            latest_event_id=None,
        )
    writer_dir = common / "itl-writer-v1"
    ledger_path = writer_dir / "events.sqlite"

    base_oid = git_ref(repo_root, REF_BASE)
    if base_oid is None:
        return AuthoritySnapshot(
            configured=False,
            git_common_dir=common,
            writer_dir=writer_dir,
            ledger_path=ledger_path if ledger_path.exists() else None,
            repository=None,
            baseline_oid=None,
            baseline_after=None,
            journal_oid=None,
            line_sha=None,
            mode="uninitialized",
            mode_generation=0,
            ledger_cursor_oid=None,
            reconciliation_lag=False,
            latest_seq=0,
            latest_event_id=None,
        )

    base_doc, _ = read_descriptor(repo_root, base_oid)
    journal_oid = git_ref(repo_root, REF_JOURNAL)
    line_sha = git_ref(repo_root, REF_LINE)
    control_oid = git_ref(repo_root, REF_CONTROL)
    if control_oid is not None:
        ctrl_doc, _ = read_descriptor(repo_root, control_oid)
        mode = str(ctrl_doc.get("mode", "active"))
        mode_gen = int(ctrl_doc.get("generation", 0))
    else:
        mode = "active"
        mode_gen = 0

    ledger_cursor: str | None = None
    latest_seq = 0
    latest_event_id: str | None = None
    if ledger_path.exists():
        with writer_ledger.Ledger(ledger_path, readonly=True) as ledger:
            ledger.db.execute("BEGIN")
            ledger_cursor = ledger.cursor()
            last = ledger.last_event()
            if last is not None:
                latest_seq = last["seq"]
                latest_event_id = last["id"]

    return AuthoritySnapshot(
        configured=True,
        git_common_dir=common,
        writer_dir=writer_dir,
        ledger_path=ledger_path if ledger_path.exists() else None,
        repository=str(base_doc.get("repository") or ""),
        baseline_oid=base_oid,
        baseline_after=str(base_doc.get("after") or ""),
        journal_oid=journal_oid,
        line_sha=line_sha,
        mode=mode,
        mode_generation=mode_gen,
        ledger_cursor_oid=ledger_cursor,
        reconciliation_lag=(journal_oid is not None and ledger_cursor != journal_oid),
        latest_seq=latest_seq,
        latest_event_id=latest_event_id,
    )


def read_ledger_batch(
    ledger_path: Path | None,
    *,
    after_seq: int,
    limit: int = 500,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """
    Open events.sqlite strictly read-only, check anchor at after_seq, read up to limit
    subsequent events in seq order, and close SQLite before returning.
    """
    if ledger_path is None or not ledger_path.exists():
        return [], None
    with writer_ledger.Ledger(ledger_path, readonly=True) as ledger:
        ledger.db.execute("BEGIN")
        anchor = ledger.event_at(after_seq) if after_seq > 0 else None
        events = ledger.scan_events(after_seq=after_seq, limit=limit)
    return events, anchor


def confirmed_checkpoint(snapshot: AuthoritySnapshot) -> dict | None:
    """Look up the last confirmed transition at or before the captured event boundary."""
    if not snapshot.ledger_path:
        return None
    with writer_ledger.Ledger(snapshot.ledger_path, readonly=True) as ledger:
        row = ledger.db.execute(
            "SELECT payload FROM events WHERE seq<=? AND kind='DevelopCheckpointPublished' ORDER BY seq DESC LIMIT 1",
            (snapshot.latest_seq,),
        ).fetchone()
    return json.loads(row["payload"]) if row else None


def read_ledger_views(
    ledger_path: Path | None,
    *,
    prefix: str | None = None,
    aggregates: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Short read-only snapshot of materialized views in events.sqlite."""
    if ledger_path is None or not ledger_path.exists():
        return {}
    with writer_ledger.Ledger(ledger_path, readonly=True) as ledger:
        if aggregates is None:
            return ledger.views_snapshot(prefix=prefix)
        rows = ledger.db.execute(
            "SELECT aggregate,seq,payload FROM views WHERE aggregate IN (SELECT value FROM json_each(?))",
            (json.dumps(sorted(aggregates)),),
        )
        return {r["aggregate"]: {"seq": r["seq"], "payload": json.loads(r["payload"])} for r in rows}


def read_public_transfer_states(ledger_path: Path | None, *, aggregates: set[str] | None = None) -> dict[str, dict[str, Any]]:
    """Short read-only snapshot of latest PublicTransferRequested delivery per destination aggregate."""
    if ledger_path is None or not ledger_path.exists():
        return {}
    if aggregates is not None and not aggregates:
        return {}
    out: dict[str, dict[str, Any]] = {}
    conn = sqlite3.connect(
        f"file:{ledger_path}?mode=ro", uri=True, timeout=10, isolation_level=None
    )
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only=ON")
        rows = conn.execute(
            """
            SELECT e.seq, e.payload, d.state, d.detail
            FROM events e
            JOIN deliveries d ON d.event = e.id
            WHERE e.kind = 'PublicTransferRequested'
              AND (? IS NULL OR json_extract(e.payload,'$.aggregate') IN (SELECT value FROM json_each(?)))
            ORDER BY e.seq
            """, (None, None) if aggregates is None else (1, json.dumps(sorted(aggregates)))
        ).fetchall()
        for r in rows:
            payload = json.loads(r["payload"])
            agg = payload.get("aggregate")
            if isinstance(agg, str) and agg:
                out[agg] = {
                    "state": r["state"],
                    "detail": json.loads(r["detail"]) if r["detail"] else None,
                    "seq": int(r["seq"]),
                }
    finally:
        conn.close()
    return out


def verify_history_continuity(
    repo_root: Path,
    snapshot: AuthoritySnapshot,
    *,
    stored_baseline: dict[str, Any] | None,
    stored_seq: int,
    stored_event_id: str | None,
    anchor_event: dict[str, Any] | None,
) -> str | None:
    """
    Re-check baseline identity, journal ancestry, and cursor event ID on restart.
    Returns a pause reason string when divergence or restoration is detected, else None.
    """
    if stored_baseline is None:
        return None
    if not snapshot.configured:
        return "writer authority refs are missing or uninitialized relative to stored baseline"
    if stored_baseline.get("repository") and snapshot.repository != stored_baseline["repository"]:
        return (
            f"writer repository changed from {stored_baseline['repository']!r} "
            f"to {snapshot.repository!r}"
        )
    if stored_baseline.get("baseline") and snapshot.baseline_oid != stored_baseline["baseline"]:
        return (
            f"writer baseline changed from {stored_baseline['baseline']!r} "
            f"to {snapshot.baseline_oid!r} (restored or reinitialized authority)"
        )
    stored_journal = stored_baseline.get("journal")
    if not snapshot.journal_oid or not snapshot.line_sha or not snapshot.ledger_path:
        return "writer journal, canonical line or ledger unavailable"
    if stored_journal and snapshot.journal_oid:
        if not is_ancestor(repo_root, stored_journal, snapshot.journal_oid):
            return (
                f"writer journal diverged: stored journal {stored_journal[:12]} "
                f"is not an ancestor of {snapshot.journal_oid[:12]}"
            )
    if stored_seq > 0:
        if anchor_event is None:
            return (
                f"ledger cursor seq={stored_seq} no longer exists in events.sqlite "
                "(restored or truncated ledger)"
            )
        if stored_event_id and anchor_event["id"] != stored_event_id:
            return (
                f"ledger cursor identity mismatch at seq={stored_seq}: "
                f"expected {stored_event_id[:16]}, found {anchor_event['id'][:16]}"
            )
    return None


def classify_changed_paths(paths: Sequence[str], *, issue_inputs: Sequence[str] = ()) -> set[str]:
    """Map changed repository paths to affected viewer record categories."""
    cats: set[str] = set()
    # The previous projection names each bound receipt, control and artifact.
    # Revisit changes to any of those paths, even outside the owning PR folder.
    if not set(issue_inputs).isdisjoint(paths):
        cats.add("issue")
    for p in paths:
        if p.startswith("verification/projects/") and (
            p.endswith("/review.json") or p.endswith("/comparison.json") or p.endswith("/plan.json")
        ):
            cats.add("change")
            cats.add("issue")
        elif p.startswith("examples/") and (
            p == "examples/index.json"
            or p.endswith("/example.json")
            or p.endswith("/result.json")
        ):
            cats.add("change")
        elif p in (
            "verification/review-candidates.json",
            "verification/review-candidates.md",
            "verification/findings.md",
        ):
            cats.add("issue")
        elif p.startswith("llm-dlc/traces/") and (
            p.endswith("/manifest.json") or p.endswith("/metrics.json")
        ):
            cats.add("session")
            cats.add("usage-day")
            cats.add("trace-archive")
        elif p.startswith("llm-dlc/loops/rounds/") and "/members/" in p and p.endswith(".json"):
            cats.add("family")
        elif p.startswith(("llm-dlc/loops/", "briefs/accepted/")) and p.endswith(".md"):
            cats.add("brief")
        elif p.startswith("verification/jobs/") or p.startswith("verification/results/"):
            cats.add("job")
        elif p.startswith("llm-dlc/site/"):
            cats.add("site-copy")
    return cats


def coalesce_ledger_events(events: Sequence[dict[str, Any]]) -> list[tuple[str, str, dict[str, Any]]]:
    """
    Coalesce bursts of ledger events into durable typed invalidations for records.sqlite.

    Crucial invariant: CommitLanded records candidate paths only — public Git evidence
    is NOT released until a confirmed DevelopCheckpointPublished covers that commit.
    """
    dirty: dict[tuple[str, str], dict[str, Any]] = {}
    landed_paths: set[str] = set()
    landed_commits: list[str] = []
    latest_checkpoint: dict[str, Any] | None = None

    for row in events:
        seq = int(row["seq"])
        kind = row["kind"]
        payload = row["payload"]

        if kind == "CommitLanded":
            after = payload.get("after")
            ev_paths = (payload.get("evidence") or {}).get("changedPaths") or payload.get("paths") or []
            if isinstance(after, str):
                landed_commits.append(after)
            for p in ev_paths:
                if isinstance(p, str):
                    landed_paths.add(p)

        elif kind == "ViewPublished":
            agg = str(payload.get("aggregate") or "")
            handler = str(payload.get("handler") or "")
            if agg:
                dirty[("view", agg)] = {
                    "seq": seq,
                    "eventId": row["id"],
                    "handler": handler,
                    "revision": payload.get("revision"),
                    "files": sorted((payload.get("files") or {}).keys()),
                }

        elif kind == "DevelopCheckpointPublished":
            after = payload.get("after")
            before = payload.get("before")
            if isinstance(after, str) and len(after) == 40:
                latest_checkpoint = {
                    "seq": seq,
                    "eventId": row["id"],
                    "before": before,
                    "after": after,
                    "receiptSha256": payload.get("receiptSha256"),
                }

        elif kind in ("TracePublished", "TraceWithdrawn"):
            agg = str(payload.get("aggregate") or row["id"])
            dirty[("trace", agg)] = {
                "seq": seq,
                "eventId": row["id"],
                "kind": kind,
                "session": payload.get("session"),
                "sha256": payload.get("sha256"),
            }

        elif kind in (
            "QueueModeChanged",
            "ContinueRun",
            "AgentLegStarted",
            "AgentLegEnded",
            "RunFinishObserved",
            "JobReceiptObserved",
            "ReviewEvidenceAvailable",
        ):
            dirty[("runtime", kind)] = {
                "seq": seq,
                "eventId": row["id"],
                "aggregate": payload.get("aggregate"),
                "run": payload.get("run") or (payload.get("payload") or {}).get("run"),
            }

    if landed_commits:
        cats = sorted(classify_changed_paths(sorted(landed_paths)))
        dirty[("landed", "pending-checkpoint")] = {
            "commits": landed_commits[-50:],
            "count": len(landed_commits),
            "categories": cats,
            "samplePaths": sorted(landed_paths)[:200],
        }

    if latest_checkpoint is not None:
        dirty[("checkpoint", "remote/origin/develop")] = latest_checkpoint

    return [(k[0], k[1], v) for k, v in sorted(dirty.items())]
