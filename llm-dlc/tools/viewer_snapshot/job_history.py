"""Reconcile receipts before asking the current job reader for its public projection.

An index is a cross-check, never an attempt. Only an actual collected result
supplies the status. A resolver's failure explains a gap without filling it.
"""
from collections import Counter, defaultdict
import json
import re

from viewer_export import readers, wire
import layout  # verification/layout.py, on sys.path through readers

INDEX = re.compile(r"verification/results/(?:(?:\d{4}/\d{2}/\d{2}|undated)/)?index.json")
ATTEMPT = re.compile(r"verification/assembly/attempts/([^/]+)/([^/]+)/(manifest|spec|receipt)\.json")
JOB = ("verification-job/v1", "itl-job/v2")
RESULT = ("verification-result/v1", "itl-job-result/v2")


def _decode(raw):
    try:
        doc = json.loads(raw)
        if isinstance(doc, dict):
            return doc
    except ValueError:
        pass
    return {}


def _indexes(git, audit, paths):
    rows = defaultdict(list)
    for path, raw in git.read_many(sorted(paths)).items():
        doc = _decode(raw)
        if doc.get("schema") != "verification-results-index/v1" or not isinstance(doc.get("results"), list):
            audit.input("job", path, raw, "unsupported" if doc else "invalid", format="index")
            audit.partial("job", f"unreadable result index {path}")
            continue
        source = audit.input("job", path, raw, format=doc["schema"])
        for i, item in enumerate(doc["results"]):
            key = item.get("id") if isinstance(item, dict) else None
            if not isinstance(key, str) or not key or "/" in key:
                audit.partial("job", f"invalid result index entry {path}#{i}")
                continue
            rows[key].append((path, item, source))
    return rows


def submission_turn(job):
    """Optional launcher claim for private audits. Never infer a turn from the queue."""
    submitted = job.get("submitted")
    if not isinstance(submitted, dict) or "turn" not in submitted:
        return None
    turn = submitted["turn"]
    session = submitted.get("session")
    if (type(turn) is not dict or set(turn) != {"leg", "cycle"}
            or any(type(n) is not int or not 1 <= n <= 999999999 for n in turn.values())
            or not isinstance(submitted.get("run"), str) or not submitted["run"]
            or session is not None and not isinstance(session, str)):
        raise ValueError("invalid submission turn")
    return dict(turn, sessionSha256=wire.logical_hash(["job-session/v1", session]) if session else None)


def _identity(job, result):
    """The pipeline hashes sorted JSON, independently of source layout and indentation."""
    binding = result.get("job", {})
    if not isinstance(binding, dict) or not isinstance(binding.get("path"), str) or not job.get("id"):
        return False
    # Dict equality would allow a leg or cycle of 1 to become true or 1.0.
    encoded = json.dumps(job, sort_keys=True)
    return (job.get("id") == result.get("id") == layout.job_id_of(binding.get("path", ""))
            and json.dumps(binding.get("spec"), sort_keys=True) == encoded
            and binding.get("sha256") == wire.sha256_hex(encoded.encode()))


def _attempts(audit, key, groups, blobs, summary, job, result):
    """Sealed assembly attempts are evidence, including prior attempts superseded by collection."""
    sources = []
    for attempt, files in sorted(groups.items()):
        manifest, spec, receipt = (_decode(blobs[files[name]]) if name in files else {}
                                   for name in ("manifest", "spec", "receipt"))
        valid = (manifest.get("schema") == "proof-line-attempt/v1"
                 and manifest.get("job") == key and manifest.get("attempt") == attempt
                 and type(manifest.get("number")) is int and manifest["number"] > 0
                 and receipt.get("schema") in RESULT and isinstance(receipt.get("status"), str)
                 and receipt.get("status") == manifest.get("status")
                 and receipt.get("sourceCommit") == manifest.get("source")
                 and isinstance(receipt.get("attempt"), dict)
                 and receipt["attempt"].get("id") == attempt
                 and receipt["attempt"].get("number") == manifest.get("number")
                 and _identity(spec, receipt)
                 and json.dumps(spec, sort_keys=True) == json.dumps(job, sort_keys=True)
                 and manifest.get("specSha256") == wire.sha256_hex(blobs[files["spec"]])
                 and manifest.get("receiptSha256") == wire.sha256_hex(blobs[files["receipt"]]))
        current = (result.get("attempt") or {}).get("id") == attempt
        if current and any(receipt.get(k) != result.get(k) for k in ("status", "sourceCommit", "attempt")):
            valid = False
        disposition = "invalid" if not valid else "superseded" if result and not current else "imported"
        for name, path in sorted(files.items()):
            ref = audit.input("job", path, blobs[path], disposition, key=key, format="assembly-" + name)
            if valid:
                sources.append(ref)
        if not valid:
            audit.partial("job", f"unverified assembly attempt {attempt}")
        summary["attempts"].append(dict(job=key, attempt=attempt, disposition=disposition,
                                        status=receipt.get("status") if valid else None))
    return sources


def _resolve(audit, key, specs, results, indexes, blobs, summary):
    """Quarantine disagreeing copies. Exclude a receipt whose own identity disagrees."""
    job = _decode(blobs[specs[0]]) if specs else {}
    result = _decode(blobs[results[0]]) if results else {}
    reason = None
    embedded = False
    if not specs and results:
        # Collection can precede a proof workspace landing. The public receipt itself
        # contains a frozen spec. Never consult the workspace or a private source ref.
        binding = result.get("job")
        candidate = binding.get("spec") if isinstance(binding, dict) else None
        if (isinstance(candidate, dict) and indexes
                and all("sourceCommit" in row and "result" in row for _, row, _ in indexes)
                and result.get("schema") == "itl-job-result/v2"
                and candidate.get("schema") == "itl-job/v2"
                and re.fullmatch("[a-f0-9]{40}", str(result.get("sourceCommit")))
                and _identity(candidate, result)):
            job, embedded = candidate, True
    if not specs and not embedded:
        reason = "missing specification"
        if results:
            summary["orphanReceipts"].append(key)
    elif any(len({blobs[p] for p in group}) > 1 for group in (specs, results)):
        reason = "divergent copies"
    elif job.get("schema") not in JOB or job.get("id") != key:
        reason = "invalid specification or unsupported schema"
    elif results and (result.get("schema") not in RESULT or not _identity(job, result)
                      or not isinstance(result.get("status"), str)
                      or not isinstance(result.get("attempt", {}), dict)):
        reason = "invalid receipt, identity or unsupported schema"
    elif results and any(
        row.get("status") != result["status"]
        or "sourceCommit" in row and row["sourceCommit"] != result.get("sourceCommit")
        or "result" in row and f"{layout.RESULTS}/{row['result']}" not in results
        for _, row, _ in indexes
    ):
        reason = "index disagrees with receipt"
    sources = []
    for paths, doc, versions in ((specs, job, JOB), (results, result, RESULT)):
        for i, path in enumerate(paths):
            disposition = "duplicate" if i else "imported"
            if reason:
                disposition = "unsupported" if doc.get("schema") and doc["schema"] not in versions else "invalid"
            sources.append(audit.input("job", path, blobs[path], disposition, key=key, reason=reason,
                                       format=str(doc.get("schema", "unknown"))))
    if reason:
        summary["conflicts"][key] = reason
        audit.partial("job", f"{key} {reason}")
        return None
    if embedded:
        summary["embeddedSpecs"].append(key)
        sources.append(audit.input("job", results[0] + "#/job/spec", json.dumps(job, sort_keys=True).encode(),
                                   format="embedded itl-job/v2", key=key))
    if results and not indexes:
        summary["unindexed"].append(key)
        audit.partial("job", f"no index entry for {key}")
    if indexes and not results:
        location = specs[0].replace(layout.JOBS, layout.RESULTS, 1).removesuffix(".json")
        audit.input("job", location + "/result.json", None, "missing", key=key, reason="only index evidence")
        audit.partial("job", f"index entry without receipt for {key}")
    if result and any(p == layout.RESULTS + "/index.json" for p, row, ref in indexes):
        summary["flatMatches"][key] = result["status"]
    sources.extend(ref for _, _, ref in indexes)
    return job, result, sources


def _investigate(git, audit, summary, needs, resolvers):
    """Report only digest-matched outputs of the prerequisite's own job."""
    reasons = summary["unknown"]
    keys = sorted({n for values in needs.values() for n in values})
    observations = {key: [] for key in keys}
    entries = [(k, *record) for k in keys for record in resolvers.get(k, ())]
    for start in range(0, len(entries), 16):
        batch = entries[start:start + 16]
        blobs = git.read_many([entry[3] for entry in batch if entry[3]])
        for key, resolver, status, path, digest in batch:
            item = {"job": resolver, "status": status}
            observations[key].append(item)
            if path:
                raw = blobs.get(path)
                receipt = _decode(raw) if raw else {}
                valid = (raw and wire.sha256_hex(raw) == digest and receipt.get("key") == key
                         and receipt.get("schema") == "itl-readiness-receipt/v1")
                ref = audit.input("job", path, raw, "imported" if valid else "invalid" if raw else "missing",
                                  key=resolver, format="readiness-receipt")
                if valid:
                    item.update(source=ref, readiness=receipt.get("state"), stage=receipt.get("stage"),
                                outcome=receipt.get("outcome"))
    for job, keys in needs.items():
        history = [item for k in keys for item in observations[k]]
        if history and all(observations[k] for k in keys) and all(item.get("readiness") == "failed" for item in history):
            reasons[job] = "no job receipt, failed readiness recorded"
        elif history and all(item.get("readiness") == "ready" for item in history):
            reasons[job] = "no job receipt, readiness recorded"
        elif history and all(item["status"] == "failed" for item in history):
            reasons[job] = "no job receipt, failed resolver recorded"
        else:
            reasons[job] = "no job receipt"
    summary.update(readiness=observations, prerequisites=needs,
                   unknownReasons=dict(Counter(reasons.values())))


def reconciled(git, audit, *, only=None):
    """Yield bounded batches of checked source records before any viewer projection.

    Exhaust the iterator for the coverage account, including excluded identities.
    """

    specs, results, attempts = defaultdict(list), defaultdict(list), defaultdict(dict)
    index_paths = []
    paths = set(git.list_paths(layout.JOBS, layout.RESULTS, "verification/assembly/attempts"))
    for path in sorted(paths):
        if key := layout.job_id_of(path):
            specs[key].append(path)
        elif INDEX.fullmatch(path):
            index_paths.append(path)
        elif match := ATTEMPT.fullmatch(path):
            key, attempt, name = match.groups()
            attempts[key].setdefault(attempt, {})[name] = path
        elif (parsed := layout.result_id_of(path)) and parsed[1] == "result.json":
            results[parsed[0]].append(path)
    indexes = _indexes(git, audit, index_paths)
    ids = sorted(set(specs) | set(results) | set(attempts) | set(indexes))
    if only is not None:
        ids = sorted(set(ids) & only)
    if ids:
        audit.complete("job")
    summary = dict(embeddedSpecs=[], flatMatches={}, unknown={}, orphanReceipts=[], conflicts={}, attempts=[],
                   unindexed=[], specifications=len(specs), receipts=len(results), derived=0)
    needs, resolvers = {}, defaultdict(list)
    # Bound memory even when historical receipts contain thousands of output descriptions.
    for start in range(0, len(ids), 128):
        group = ids[start:start + 128]
        blobs = git.read_many([p for key in group for p in specs[key] + results[key]]
                              + [p for key in group for files in attempts[key].values() for p in files.values()])
        verified = {}
        refs = {}
        for key in group:
            specs[key].sort(key=len)
            results[key].sort(key=len)
            pair = _resolve(audit, key, specs[key], results[key], indexes[key], blobs, summary)
            job, result, sources = pair or ({}, {}, [])
            sources.extend(_attempts(audit, key, attempts[key], blobs, summary, job, result))
            if not pair:
                continue
            try:
                turn = submission_turn(job)
            except ValueError:
                audit.partial("job", f"invalid submission turn for {key}")
            else:
                if turn:
                    summary.setdefault("submissionTurns", {})[key] = turn
            refs[key] = sources
            verified[key] = (job, result or None)
            if not result:
                needs[key] = [n["readiness"] for n in job.get("needs", [])
                              if isinstance(n, dict) and isinstance(n.get("readiness"), str)]
                continue
            path = results[key][0]
            for readiness in (job.get("labels") or {}).get("readiness", []):
                if not isinstance(readiness, str) or not re.fullmatch("[0-9a-f]{64}", readiness):
                    continue
                output = next((o for o in result.get("outputs", []) if o.get("path") ==
                               f"verification/readiness/receipts/{readiness}.json"), None)
                location = None
                if output:
                    suffix = "outputs/" + output["path"]
                    location = path.removesuffix("result.json") + suffix
                    # Assembly sometimes keeps the sole public copy next to the sealed attempt.
                    attempt = result.get("attempt", {}).get("id")
                    if location not in paths and isinstance(attempt, str) and attempt in attempts[key]:
                        candidate = f"verification/assembly/attempts/{key}/{attempt}/{suffix}"
                        if candidate in paths:
                            location = candidate
                resolvers[readiness].append((key, result["status"], location, (output or {}).get("sha256")))
        yield verified, refs
    _investigate(git, audit, summary, needs, resolvers)
    summary["flatCounts"] = dict(Counter(summary["flatMatches"].values()))
    audit.detail("jobs", summary)

def collect(git, audit, *, only=None, include_dev_only=False, home_dir=None):
    derived = 0
    for verified, refs in reconciled(git, audit, only=only):
        for key, row in readers.project_verified_jobs(verified, include_dev_only, home_dir):
            derived += int(row["derived"])
            audit.row("job", key, row, refs[key])
    audit.details["jobs"]["derived"] = derived
