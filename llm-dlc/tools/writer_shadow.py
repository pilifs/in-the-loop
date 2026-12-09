"""Compare a pinned migration baseline with the receipt reader, with action execution disabled."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from commit_writer import Authority, key
import git_objects
import promotion
import queue_state


def inventory(services, revision, base=None, *, queue_root=None):
    authority = Authority(services.repo.REPO)
    sha = authority.call("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    files = authority.call("ls-tree", "-r", "-l", "-z", sha, "--", "llm-dlc/traces", "changes/traces", "traces")
    manifests, metrics = {}, {}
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
    urls, successors = promotion.published_urls(services), promotion.resealed(services)
    dispositions = promotion.publications(services)
    counts, delta = Counter(), Counter()
    rows, multiple = {}, 0
    for oid, size, data in git_objects.blobs(authority.root, list(manifests)):
        doc = json.loads(data)
        for sid in manifests[oid, size]:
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
    cuts, old_links = set(), 0
    for i in range(0, len(history) - 1, 2):
        msg = history[i + 1].decode(errors="replace")
        pairs = services.repo.session_trailers(msg)
        cuts.update((s, d) for s, d in pairs if d)
        old_links += int("LLM-Trace-Log:" in msg and not any(d for _, d in pairs))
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
        "dispositions": dict(counts),
        "explainedDifferences": dict(delta),
        "metricFiles": len(metrics),
        "perSessionMetricBlobsSha256": key(metrics),
        "releaseTags": len(promotion.release_tags(services)),
        "executedEffects": 0,
    }
    if base:
        doc = promotion.inventory(services, base, sha, archive=False, test=None)
        result["promotionRange"] = {"base": base, "expected": doc["expected"], "membershipSha256": key(doc["members"])}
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
            "sourceChoices": choices,
            "hold": bool(data.get("hold")),
            "notificationStateSha256": key(data.get("watchSaid")),
        }
    return result
