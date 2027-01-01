"""Viewer rules shared by the live ledger reader and saved ITL history."""
from __future__ import annotations

from typing import Any, Sequence

from factory.base import brief_paths


def session_changes(before, after):
    """Offline metrics scheduling by the selected inputs, even at a stationary Git tip."""
    return ({sid for sid, stamp in after.items() if before.get(sid) != stamp},
            before.keys() - after.keys())


def history_changes(before, after):
    """Recheck session dependents even when the Git path list is empty."""
    refresh, removed = session_changes(before, after)
    categories = {"session", "usage-day", "trace-archive", "issue"} if refresh or removed else set()
    return refresh, removed, categories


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
        elif brief_paths.accepted(p) or p.startswith("llm-dlc/loops/") and p.endswith(".md"):
            cats.add("brief")
        elif p.startswith("verification/jobs/") or p.startswith("verification/results/"):
            cats.add("job")
        elif p.startswith("llm-dlc/site/"):
            cats.add("site-copy")
    return cats


def coalesce_ledger_events(events: Sequence[dict[str, Any]]) -> list[tuple[str, str, dict[str, Any]]]:
    """Combine related observations into invalidations for the viewer.

    Landed paths stay pending until a confirmed DevelopCheckpointPublished
    covers their commit. A replay grants no permission to publish.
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
