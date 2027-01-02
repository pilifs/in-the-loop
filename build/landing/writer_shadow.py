"""Compare a pinned migration baseline with the receipt reader, with action execution disabled."""

from collections import Counter
import contextlib
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from factory.landing.commit_writer import Authority, key
import git_objects
import promotion
from factory.briefs import queue_state
import artifacts
import trace_publisher
from factory.base.places import scratch


def metrics_parity(services, authority, schemas, objects):
    """Run the existing metrics reader against the same pinned files in bounded batches."""
    matched, skipped, differences = {}, [], []
    with scratch("writer-metric-shadow-") as tmp:
        root = Path(tmp)
        bound = replace(services, traces=replace(services.traces, session_dir=lambda sid: root / sid))
        batch = {}
        expected = {}

        def compare():
            for manifest, actual in trace_publisher.metrics_files(bound, manifests=batch):
                sid = manifest["session_id"]
                if key(actual) != expected[sid]:
                    differences.append(sid)
                matched[sid] = key(actual)
            batch.clear()
            expected.clear()

        for oid, size, raw in git_objects.blobs(authority.root, list(objects)):
            for sid in objects[oid, size]:
                manifest = schemas.get(sid)
                if not manifest or manifest["schema"] != services.traces.SCHEMA:
                    skipped.append(sid)
                    continue
                folder = root / sid
                folder.mkdir(exist_ok=True)
                (folder / "metrics.json").write_bytes(raw)
                expected[sid] = key(json.loads(raw))
                batch[sid] = manifest
                if len(batch) == 16:
                    compare()
        compare()
    return {
        "same": len(matched) - len(differences),
        "different": differences,
        "legacySchema": skipped,
        "sessionValuesSha256": key(matched),
    }


def archive_counts():
    path = artifacts.home() / "journal.sqlite"
    if not path.is_file():
        return {"state": "no local archive journal"}
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return {
            state: {"occurrences": n, "bytes": size or 0}
            for state, n, size in db.execute("SELECT state,count(*),sum(raw_bytes) FROM occurrences GROUP BY state")
        }


def inventory(services, revision, base=None, *, queue_root=None):
    authority = Authority(services.repo.REPO)
    sha = authority.call("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    files = authority.call("ls-tree", "-r", "-l", "-z", sha, "--", "llm-dlc/traces", "changes/traces", "traces")
    manifests, metrics, metric_objects, schemas = {}, {}, {}, {}
    for raw in filter(None, files.split(b"\0")):
        meta, path = raw.split(b"\t", 1)
        parsed = re.fullmatch(
            r"(?:llm-dlc/traces|changes/traces|traces)/([^/]+)/(manifest|metrics)\.json", path.decode()
        )
        if not parsed:
            continue
        _, _, oid, size = meta.decode().split()
        if parsed[2] == "manifest":
            manifests.setdefault((oid, int(size)), []).append(parsed[1])
        else:
            metrics[parsed[1]] = oid
            metric_objects.setdefault((oid, int(size)), []).append(parsed[1])
    urls, successors = promotion.published_urls(services), promotion.resealed(services)
    dispositions = promotion.publications(services)
    counts, delta = Counter(), Counter()
    rows, multiple = {}, 0
    for oid, size, data in git_objects.blobs(authority.root, list(manifests)):
        doc = json.loads(data)
        for sid in manifests[oid, size]:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
                raise ValueError("invalid session name in the pinned inventory")
            schemas[sid] = {"schema": doc.get("schema"), "session_id": sid, "started": doc.get("started")}
            logs = doc.get("logs") or {}
            multiple += int(len(logs) > 1)
            for digest, info in logs.items():
                if not isinstance(info, dict):
                    continue
                old = "withdrawn" if info.get("withdrawn") else "available" if info.get("url") else "pending"
                fact = dispositions.get((sid, "sha256:" + digest), {})
                rep = successors.get((sid, digest), digest)
                current = (
                    "withdrawn"
                    if info.get("withdrawn") or fact.get("disposition") == "withdrawn"
                    else "available"
                    if (sid, rep) in urls
                    else "pending"
                )
                counts[current] += 1
                if old != current:
                    reason = (
                        "verified receipt or release tag"
                        if current == "available"
                        else "withdrawal"
                        if current == "withdrawn"
                        else "historical locator alone"
                    )
                    delta[old + " to " + current + " (" + reason + ")"] += 1
                rows[sid + "/" + digest] = [rep, current, info.get("bytes")]
    history = authority.call("log", "--format=%H%x00%B%x00", sha, "--grep=^LLM-Trace").split(b"\0")
    cuts, old_links, old_trailers = set(), 0, 0
    for i in range(0, len(history) - 1, 2):
        msg = history[i + 1].decode(errors="replace")
        pairs = services.repo.session_trailers(msg)
        cuts.update((s, d) for s, d in pairs if d)
        old_links += int("LLM-Trace-Log:" in msg and not any(d for _, d in pairs))
        old_trailers += int(any(not digest for _, digest in pairs))
    result = {
        "schema": "itl-writer-shadow/v1",
        "revision": sha,
        "commits": int(authority.call("rev-list", "--count", sha)),
        "manifests": sum(map(len, manifests.values())),
        "sessionsWithSeveralBindings": multiple,
        "bindings": len(rows),
        "bindingInventorySha256": key(rows),
        "reachableTrailerBindings": len(cuts),
        "reachableUnlisted": sum(s + "/" + d not in rows for s, d in cuts),
        "oldLinkOnlyCommits": old_links,
        "commitsWithUndigestedTrailers": old_trailers,
        "dispositions": dict(counts),
        "explainedDifferences": dict(delta),
        "metricFiles": len(metrics),
        "perSessionMetricBlobsSha256": key(metrics),
        "metricsReaderComparison": metrics_parity(services, authority, schemas, metric_objects),
        "archiveObligations": archive_counts(),
        "releaseTags": len(promotion.release_tags(services)),
        "executedEffects": 0,
    }
    if base:
        doc = promotion.inventory(services, base, sha, archive=False, test=None)
        expected = set(authority.call("rev-list", sha, "--not", base).decode().splitlines())
        observed = {c["commit"] for c in doc["members"]["commits"]}
        result["promotionRange"] = {"base": base, "expected": doc["expected"], "membershipSha256": key(doc["members"])}
        result["promotionRange"]["commitDifferences"] = sorted(expected.symmetric_difference(observed))
    if queue_root is not None:
        data = queue_state.read(Path(queue_root))
        choices = []
        for entry in data.get("entries", []):
            if entry.get("approvedBrief") or entry.get("state") in ("done", "reported", "removed"):
                continue
            copy = entry.get("copy")
            if not copy:
                continue
            own = (Path(queue_root) / copy).resolve()
            outside = Path(entry.get("source") or copy).expanduser()
            outside = outside if outside.is_absolute() else Path(queue_root) / outside
            outside = outside.resolve()
            if not own.is_relative_to(Path(queue_root).resolve()) or not own.is_file():
                choices.append(
                    {"entry": entry["name"], "generation": entry.get("generation"), "reason": "queued copy unavailable"}
                )
                continue
            if own == outside:
                continue
            if (
                outside.suffix.lower() not in (".md", ".txt")
                or not outside.is_file()
                or not any(
                    outside.is_relative_to(p)
                    for p in (Path(queue_root).resolve(), Path.home() / "code/scripts/analysis")
                )
            ):
                choices.append(
                    {
                        "entry": entry["name"],
                        "generation": entry.get("generation"),
                        "reason": "external source requires operator selection",
                    }
                )
            elif hashlib.sha256(own.read_bytes()).digest() != hashlib.sha256(outside.read_bytes()).digest():
                choices.append(
                    {
                        "entry": entry["name"],
                        "generation": entry.get("generation"),
                        "reason": "source and queued copy differ",
                    }
                )
        result["queue"] = {
            "entries": len(data.get("entries", [])),
            "byState": dict(Counter(e.get("state", "unknown") for e in data.get("entries", []))),
            "selectedRuns": sorted(
                {
                    name
                    for e in data.get("entries", [])
                    if e.get("state") not in ("done", "landed", "reported", "removed")
                    for name in (e.get("runs") or {}).values()
                    if isinstance(name, str)
                }
            ),
            "sourceChoices": choices,
            "hold": bool(data.get("hold")),
            "notificationStateSha256": key(data.get("watchSaid")),
        }
    return result
