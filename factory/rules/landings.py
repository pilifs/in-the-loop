"""What a landing asks for: generated pages, reviews with new evidence, and what a landed job result asks of people."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Iterator, TypedDict

from factory.landing.writer_ledger import fact_document
from factory.rules import reviews as review_rules
from promotion_records import layout

JOBS = str(Path(__file__).resolve().parents[2] / "jobs")
if JOBS not in sys.path:
    sys.path.append(JOBS)
import job_attention


ENGINE_COST_INPUT = re.compile(r"engine/(?:(?!target/)[^/]+/)?(?:Cargo\.toml|(?:src|tests)/.+\.rs)")
SESSION_INPUT = re.compile(
    r"llm-dlc/(?:traces/([A-Za-z0-9_-]+)/(?:manifest\.json|runs/[^/]+\.md)|session-notes/([A-Za-z0-9_-]+)\.md)$"
)
SHARED_INPUTS = {
    "llm-dlc/pricing.json", "llm-dlc/standing-sessions.json",
    "llm-dlc/summary-template.md", "llm-dlc/traces-readme-template.md",
    "factory/older/sync.py", "llm-dlc/tools/codex_rollout.py", "llm-dlc/tools/agy_transcript.py",
    "llm-dlc/tools/metrics.py", "llm-dlc/tools/trace_publisher.py", "llm-dlc/tools/session_table.py",
    "llm-dlc/tools/redaction_rules.py", "llm-dlc/tools/redactor.py",
}


def script_paths(authority, revisions, paths, *, limit=150):
    """Match jobs/script_inventory.py:scripts, including the old side of a removal or mode change."""
    eligible = {p for p in paths if p.startswith("verification/")
                and not p.startswith(("verification/jobs/", "verification/results/"))}
    scripts = {p for p in eligible if p.endswith((".py", ".sh"))}
    candidates = eligible - scripts
    for revision in filter(None, revisions):
        for name, (mode, kind, _) in review_rules.entries(authority, revision, candidates, limit=limit):
            if mode == b"100755" and kind == b"blob":
                scripts.add(name)
    return scripts


def _is_verification_script(authority, revisions, path):
    return path in script_paths(authority, revisions, [path])


def session_changes(before, after):
    """Offline metrics scheduling by the selected inputs, even at a stationary Git tip."""
    return ({sid for sid, stamp in after.items() if before.get(sid) != stamp},
            before.keys() - after.keys())


def wanted(authority, event):
    """The reviews and projections that a landing asks for, and what it leaves unclear. This reads the landed files and
    changes nothing, so a recorded landing can be asked again (`replays/landings`)."""
    revision = event["after"]
    paths = event["evidence"].get("changedPaths", [])
    projection = event.get("submission", "").startswith("projection/")
    reviews, consumers, registrations = [], set(), []
    if not projection and script_paths(authority, (revision, event.get("before")), paths):
        consumers.add("script-inventory")
    for path in paths:
        if (found := layout.result_id_of(path)) and found[1] == "result.json":
            # An output below the receipt directory may itself be named result.json.
            job = found[0]
            blob = authority.command("cat-file", "blob", revision + ":" + path)
            if blob.returncode:
                if not authority.call("ls-tree", revision, "--", path):
                    continue  # removed from this revision
                raise ValueError("cannot read the landed result at " + path)
            raw = blob.stdout
            result = json.loads(raw)
            if result.get("id") != job:
                raise ValueError("collector path and receipt identify different jobs")
            spec = (result.get("job") or {}).get("spec", {})
            labels = spec.get("labels") or {}
            # A policy fork reruns the pinned worker, including its original
            # output layout. Its receipt belongs to the experiment alone.
            capabilities = labels.get("capability") if isinstance(labels, dict) else None
            if isinstance(capabilities, list) and "factory-policy-review" in capabilities:
                continue
            # What a release says about a case is no new evidence for its review.
            cases = {
                name.split("/runs/")[0]
                for out in result.get("outputs", ())
                if (name := out.get("path", "")).startswith("verification/projects/") and "/runs/" in name
                and not name.endswith("/release.json")
            }
            declared = labels.get("proof-case", []) if isinstance(labels, dict) else []
            for name in [declared] if isinstance(declared, str) else declared:
                if isinstance(name, str) and name.startswith("verification/projects/"):
                    cases.add(name)
            # Nested caller outputs belong to their assessment. Carry the
            # original identity even when the receipt precedes registration.
            receipt = hashlib.sha256(raw).hexdigest()
            linked = {case: str(parent) for case in cases if (parent := review_rules.linked_assessment(case))}
            for case in sorted(cases.difference(linked.values())):
                record = {"case": linked.get(case, case), "job": job, "receipt": receipt}
                if case in linked:
                    record.update(caller=case, callerEntry=spec.get("case"))
                reviews.append(record)
        elif path.startswith("verification/projects/") and path.endswith(("/comparison.json", "/plan.json")):
            registrations.append(path)
        if projection:
            # Number allocation can change VF-065 citations independently of the original landing.
            if path == "verification/findings.md":
                consumers.add("candidate-page")
            continue
        if path.startswith(("verification/test-costs/", "lib/tests/")) or ENGINE_COST_INPUT.fullmatch(path):
            consumers.add("test-costs")
        if (path in ("verification/review-candidates.json", "verification/findings.md")
                or path.startswith("verification/projects/") and path.endswith(("/review.json", "/comparison.json", "/plan.json", "/judgments.json", "/release.json"))):
            consumers.add("candidate-page")
        if path == "verification/findings.md":
            consumers.add("finding-numbers")
        if SESSION_INPUT.fullmatch(path) or path in SHARED_INPUTS:
            consumers.add("metrics")
    changed, problems = review_rules.changed_cases(authority, event, registrations)
    reviews.extend(changed)
    # Additional caller, control and observation files are named by approved decisions.
    # Do not reschedule the renderer for its own output or for every job collection.
    if not projection and "candidate-page" not in consumers and any(
            path.startswith(("verification/", "examples/", "jobs/", "llm-dlc/loops/"))
            for path in paths):
        content = authority.call("ls-tree", revision, "--", "verification/review-candidates.json")
        if content and content.startswith((b"100644 blob ", b"100755 blob ")):
            doc = json.loads(authority.call("cat-file", "blob", revision + ":verification/review-candidates.json"))
            named = {p for d in (doc.get("decisions") or {}).values() if isinstance(d, dict)
                     for a in (d.get("assessments") or [])[-1:] for p in a["binding"]["files"]}
            if named.intersection(paths):
                consumers.add("candidate-page")
    return reviews, consumers, problems


class Collection(TypedDict, total=False):
    conflicts: bool | None


class Attention(TypedDict, total=False):
    """The collected branch of job_attention.reasons reads only these fields."""

    status: str | None
    finishedAt: str | None
    problem: bool | None
    collected: Collection | None
    attention: list[str] | None


@dataclass(frozen=True)
class Receipt:
    path: str
    job: str
    digest: str
    fields: Attention


def logs(event) -> list[dict]:
    """The states of session logs that a landing rests on. The private archive has to have each of them. It has a withheld one already,
    because nothing lands without that."""
    return [{"session": cut["session"], "log": cut["sha256"]} for cut in event["evidence"].get("bindings") or [] if cut.get("disposition") != "withheld"]


def project_receipt(path: str, job: str, blob: bytes) -> Receipt:
    raw = json.loads(blob)
    if raw.get("id") != job:
        raise ValueError("landed result and job key disagree")

    # Preserve absence, nulls and note order. Only truth is used for problems
    # and conflicts. Keep malformed shapes for v1's own short-circuiting.
    fields = {k: raw[k] for k in ("status", "finishedAt", "attention", "problem", "collected") if k in raw}
    if fields.get("problem") is not None:
        fields["problem"] = bool(fields["problem"])
    collected = fields.get("collected")
    if isinstance(collected, dict):
        fields["collected"] = {}
        if "conflicts" in collected:
            value = collected["conflicts"]
            fields["collected"]["conflicts"] = None if value is None else bool(value)
    return Receipt(path, job, hashlib.sha256(blob).hexdigest(), fields)


def landed_receipts(authority, revision: str, paths: list[str]) -> Iterator[Receipt]:
    """Read one at a time. A failure on the next path must leave the previous fact durable."""
    for path in paths:
        if not (found := layout.result_id_of(path)) or found[1] != "result.json":
            continue
        blob = authority.command("cat-file", "blob", revision + ":" + path)
        if blob.returncode:
            if not authority.call("ls-tree", revision, "--", path):
                continue
            raise ValueError("cannot read the landed result at " + path)
        yield project_receipt(path, found[0], blob.stdout)


def receipt_fact(repository: str, revision: str, receipt: Receipt) -> dict:
    """Pure v1 decision. The ledger still checks the identity against prior bytes."""
    job, source = receipt.job, receipt.digest
    observations = job_attention.reasons({"id": job, "state": "collected", "result": receipt.fields}, {}, {})
    return fact_document(
        repository, "JobReceiptObserved", "job/" + job, source,
        {"job": job, "receipt": source, "revision": revision, "observations": observations},
    )
