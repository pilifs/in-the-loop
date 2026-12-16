"""Follow a warning to a committed assembly inbox. Reading or acting on it remains unobserved."""
import json
import re

from inbox_policy import flagged
from . import ROOT, digest, encode


def compare(row, fact):
    """Hold other messages and integration conflicts fixed only for the same worker request."""
    before = after = None
    evidence = row["evidence"]
    if fact and evidence.get("status") and not row["violations"]:
        other, conflicts = fact["otherAttention"], fact["conflicts"]
        if any(type(n) is not int or n < 0 for n in (other, conflicts)):
            raise ValueError("invalid inbox counts")
        if type(evidence.get("warning")) is bool:
            before = flagged(evidence["status"], other + evidence["warning"], conflicts)
        warning = row["after"].get("warning")
        if not row["open"] and row["outcome"] != "unknown" and type(warning) is bool:
            after = flagged(evidence["status"], other + warning, conflicts)
    pending = before is None or after is None
    return dict(before=before, after=after, changed=None if pending else before != after, open=pending)


def capture(history):
    """Accept only the collected attempt, its sealed inputs and the exact notification to its owner."""
    import assembly_records
    import immutable
    from viewer_snapshot import job_history
    from viewer_snapshot.snapshot_inventory import Audit
    from .capture import LocalTree, project

    if not re.fullmatch("[0-9a-f]{40}", history["revision"]):
        raise ValueError("inbox evidence needs a pinned commit")
    git = LocalTree(ROOT, history["revision"])
    jobs = {j["id"]: j for j in history["jobs"] if j.get("attempt") and not j.get("gap")}
    prefix = "verification/assembly/notifications"
    paths = [p for p in git.list_paths(prefix) if re.fullmatch(prefix + r"/[\w.-]+/[\w.-]+\.json", p)]
    notices = git.read_many(paths)
    selected = set()
    for raw in notices.values():
        notice = job_history._decode(raw)
        if isinstance(key := notice.get("job"), str) and key in jobs:
            selected.add(key)
    if not selected:
        return {}

    facts, audit = {}, Audit()
    for batch, refs in job_history.reconciled(git, audit, only=selected):
        # The viewer has already verified the manifest, spec, receipt and attempt identity.
        # 'imported' excludes superseded attempts of the very same job.
        sources = {key: [audit.inputs[r] for r in refs[key]] for key in batch}
        attempts = {key: {s["format"]: s["locator"] for s in group if s["disposition"] == "imported"
                          and s["format"] in ("assembly-manifest", "assembly-receipt")}
                    for key, group in sources.items()}
        blobs = git.read_many([p for group in attempts.values() for p in group.values()])
        for key, attempt in attempts.items():
            job, result = batch[key]
            if not result or not result.get("attempt"):
                continue
            try:
                scope = assembly_records.identity(job)
                raw_manifest = blobs[attempt["assembly-manifest"]]
                manifest = json.loads(raw_manifest)
                if not scope or any(manifest.get(k) != v for k, v in scope.items()):
                    continue
                if (manifest["attempt"] != result["attempt"]["id"]
                        or manifest["receiptSha256"] != result["collected"]["staged"]):
                    continue
                locators = [dict(path=s["locator"], sha256=s["sha256"]) for s in sources[key]
                            if not s["format"].startswith("assembly-")]
                sealed = json.loads(blobs[attempt["assembly-receipt"]])
                observed = project(job, result, {}, locators)
                original = project(job, sealed, {}, locators)
                original["collectedAt"] = observed["collectedAt"]
                if not (encode(original) == encode(observed) == encode(dict(jobs[key], lineage=None))):
                    continue
                attention, conflicts = result["attention"], result["collected"]["conflicts"]
                raw = notices[f"{prefix}/{scope['producer']}/{manifest['attempt']}.json"]
                if (not isinstance(attention, list) or not isinstance(conflicts, list)
                        or not set(sealed["attention"]) <= set(attention)
                        or sum(a.startswith("took ") and "× the estimate" in a for a in attention) > 1
                        or raw != immutable.encoded(dict(manifest, attention=attention, integration=conflicts))):
                    continue
                facts[key] = dict(notificationSha256=digest(raw), manifestSha256=digest(raw_manifest),
                                  receiptSha256=manifest["receiptSha256"],
                                  otherAttention=len(attention) - int(jobs[key]["warning"]), conflicts=len(conflicts))
            except (KeyError, ValueError, TypeError, AttributeError, IndexError, OverflowError):
                continue  # No inference from an incomplete or conflicting delivery.
    return facts
