"""Bind collector notices to the same pinned, reconciled jobs as the time review."""
from collections import Counter
import json
import re
import sys

from . import capture, digest, encode, native
import assembly_records
import immutable
from viewer_snapshot.snapshot_inventory import Audit

PREFIX = "verification/assembly/notifications"
PATH = re.compile(PREFIX + r"/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)\.json")


def _check(expected, observed):
    if native.library():
        return native.query({"Bindings": [expected, observed]})

    # Independent source-only check. Never let a duplicate overwrite a match.
    left = {r[0]: r for r in expected}
    right = {r[0]: r for r in observed}
    duplicates = {k for rows in (expected, observed) for k, n in Counter(r[0] for r in rows).items() if n > 1}

    def classify(key):
        if not key or key in duplicates:
            return "Ambiguous"
        a, b = left.get(key), right.get(key)
        if b and not (b[1] and b[2]):
            return "Unreadable"
        if a and not (a[1] and a[2]):
            return "Unbound"
        if not b:
            return "Missing"
        if not a:
            return "Unexpected"
        if a[1] != b[1]:
            return "WrongSubject"
        return "Matched" if a[2] == b[2] else "Conflict"

    return [[classify(r[0]) for r in rows] for rows in (expected, observed)]


def _outputs(manifest, sealed, result, conflicts):
    """The collector can report conflicts only on retained writes of this attempt."""
    blobs = manifest["outputs"]
    outputs = sealed.get("outputs", [])
    if (not isinstance(blobs, list) or not isinstance(outputs, list) or len(blobs) != len(outputs)
            or encode(outputs) != encode(result.get("outputs", []))):
        return False
    written, paths = set(), set()
    for blob, output in zip(blobs, outputs):
        path = output["path"]
        if not isinstance(path, str) or not path or path in paths or blob["path"] != path:
            return False
        paths.add(path)
        if output.get("change") == "deleted":
            if blob["sha256"] is not None:
                return False
        else:
            if blob["sha256"] != output["sha256"] or not re.fullmatch("[0-9a-f]{64}", blob["sha256"]):
                return False
            written.add(path)
    return len(conflicts) == len(set(conflicts)) and set(conflicts) <= written


def _expected(job, result, row, scope, parts):
    """Verify what this exact collection should have published. No notice data here."""
    if row.get("gap"):
        return None
    raw = parts["assembly-manifest"]
    manifest = json.loads(raw)
    sealed = json.loads(parts["assembly-receipt"])
    attempt = result["attempt"]
    fields = {"schema", *scope, "job", "attempt", "number", "source", "specSha256", "status", "outputs", "receiptSha256"}
    if (set(manifest) != fields or row["sourceCommit"] is None
            or raw != immutable.encoded(manifest) or parts["assembly-spec"] != immutable.encoded(job)
            or any(manifest[k] != v for k, v in scope.items())
            or manifest["attempt"] != attempt["id"] or type(attempt["number"]) is not int
            or manifest["number"] != attempt["number"]
            or manifest["receiptSha256"] != result["collected"]["staged"]
            or encode(attempt) != encode(sealed["attempt"])
            or not (encode(result["job"]["spec"]) == encode(sealed["job"]["spec"]) == encode(job))):
        return None
    original = capture.project(job, sealed, {}, row["sources"])
    original["collectedAt"] = row["collectedAt"]
    if encode(original) != encode(dict(row, lineage=None)):
        return None
    before, after, conflicts = sealed["attention"], result["attention"], result["collected"]["conflicts"]
    if (any(not isinstance(values, list) or not all(isinstance(s, str) for s in values)
            for values in (before, after, conflicts))
            or not _outputs(manifest, sealed, result, conflicts)
            or after[:len(before)] != before or len(after) != len(before) + bool(conflicts)
            or sum(s.startswith("took ") and "× the estimate" in s for s in after) > 1):
        return None
    notice = immutable.encoded(dict(manifest, attention=after, integration=conflicts))
    return dict(notificationSha256=digest(notice), manifestSha256=digest(raw),
                receiptSha256=manifest["receiptSha256"], otherAttention=len(after) - int(row["warning"]),
                conflicts=len(conflicts))


class Inbox(Audit):
    """Keep only the current reconciliation batch's imported assembly bytes."""
    def __init__(self):
        super().__init__()
        self.parts = {}
        self.expected = []
        self.candidates = {}
        self.jobs = {}

    def input(self, kind, path, raw_bytes, disposition="imported", **kw):
        ref = super().input(kind, path, raw_bytes, disposition, **kw)
        if disposition == "imported" and kw.get("format", "").startswith("assembly-"):
            self.parts[ref] = raw_bytes
        return ref

    def collect(self, batch, refs, rows):
        for row in rows:
            key = row["id"]
            job, result = batch[key]
            try:
                scope = assembly_records.identity(job)
            except ValueError:
                self.jobs[key] = "InvalidScope"
                continue
            if not scope:
                self.jobs[key] = "Unscoped"
                continue
            attempt = (result or {}).get("attempt", {}).get("id")
            if not assembly_records.safe(attempt):
                self.jobs[key] = "NoCurrentAttempt"
                continue
            path = f"{PREFIX}/{scope['producer']}/{attempt}.json"
            parts = {self.inputs[r]["format"]: self.parts[r] for r in refs[key] if r in self.parts}
            try:
                fact = _expected(job, result, row, scope, parts)
            except (KeyError, ValueError, AttributeError, TypeError, OverflowError, IndexError):
                fact = None
            self.expected.append((path, key, fact["notificationSha256"] if fact else None))
            if fact:
                self.candidates[key] = fact
        self.parts.clear()

    def finish(self, history, git):
        observed, prior = [], set()
        earlier = {(a["job"], a["attempt"]) for a in self.details["jobs"]["attempts"]
                   if a["disposition"] == "superseded"}
        paths = sorted(git.list_paths(PREFIX))
        for i in range(0, len(paths), 128):
            batch = paths[i:i + 128]
            blobs = git.read_many([p for p in batch if PATH.fullmatch(p)])
            for path in batch:
                raw = blobs.get(path)
                try:
                    doc = json.loads(raw) if raw else {}
                except (ValueError, RecursionError):
                    doc = {}
                key = doc.get("job") if isinstance(doc, dict) else None
                if not isinstance(key, str) or not capture.JOB_ID.fullmatch(key):
                    key = ""
                elif ((location := PATH.fullmatch(path)) and location[1] == doc.get("producer")
                      and location[2] == doc.get("attempt") and (key, location[2]) in earlier):
                    # An earlier attempt can have a legitimate notification.
                    # Its contents are outside the current receipt comparison.
                    prior.add(path)
                observed.append((path, key, digest(raw) if raw is not None else None))

        needed, found = _check(self.expected, observed)
        facts = {}
        for (_, key, _), status in zip(self.expected, needed, strict=True):
            self.jobs[key] = status
            if status == "Matched":
                facts[key] = self.candidates[key]
        for key in self.details["jobs"]["conflicts"]:
            self.jobs[key] = "Excluded"
        rejected = []
        for (path, key, sha), status in zip(observed, found, strict=True):
            if status == "Matched":
                continue
            if status == "Unexpected" and path in prior:
                status = "EarlierAttemptClaim"
            rejected.append(dict(path=path, sha256=sha, reason=status))
        if len(facts) + len(rejected) != len(paths) or len(self.jobs) != len(history["jobs"]):
            raise ValueError("incomplete notification accounting")
        jobs = Counter(self.jobs.values())
        locations = set(paths)
        absent = [key for path, key, _ in self.expected if path not in locations]
        summary = dict(jobs=len(self.jobs), byJob=dict(jobs), scoped=len(self.expected) + jobs["NoCurrentAttempt"],
                       current=len(self.expected), absent=len(absent),
                       bound=len(self.candidates), linked=len(facts), files=len(paths),
                       rejected=len(rejected), byReason=dict(Counter(r["reason"] for r in rejected)))
        gaps = {k: v for k, v in self.jobs.items() if v not in ("Unscoped", "Matched")}
        return facts, dict(schema="factory-inbox-coverage/v1", revision=git.sha, historySha256=digest(encode(history)),
                           inboxSha256=digest(encode(facts)), summary=summary, gaps=gaps, absent=absent, rejected=rejected)


def at(revision):
    tree = capture.tree(revision)
    audit = Inbox()
    history = capture.capture(tree, audit=audit, project_batch=audit.collect)
    facts, report = audit.finish(history, tree)
    return history, facts, report


def describe(report):
    s = report["summary"]
    print(f"Inbox · {s['linked']:,} linked of {s['current']:,} current attempts across {s['scoped']:,} scoped jobs · "
          f"{s['rejected']:,} of {s['files']:,} files excluded · coverage SHA-256 {digest(encode(report))}",
          file=sys.stderr)
