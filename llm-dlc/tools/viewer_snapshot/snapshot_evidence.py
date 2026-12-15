"""Reconcile reported assessments, historical example evidence and VF-065 at one pin."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import posixpath
import re
import tempfile

from viewer_export import readers, wire, finding_records
import finding_confirmation
import review_candidates as candidates

INDEX = "examples/index.json"
COPY = "llm-dlc/site/copy.json"
REVIEWS = {"project-pr-review/v1", "stream-project-review/v1"}
EXTRA = (candidates.DECISIONS, candidates.REGISTER_PAGE, candidates.PAGE)
EXAMPLE_LINKS = {"publicComparison": "public-comparison/v1",
                 "recordedComparison": "recorded-public-comparison/v1", "target": "example-target/v1"}
REVIEW_LINKS = {
    "receipt", "changePlan", "evidence", "specification", "lock", "originalDeployment",
    "pairedReceipt", "parent", "fix", "record", "setupRecord", "firstStopReceipt",
    "registration", "correspondence", "freshBuilds", "request", "plan", "lookup",
    "path", "inputs", "predecessor", "collector", "raw", "basis", "setup", "collectorPath",
    "observer", "deployment", "bindings", "independentCover", "subjectIndex", "output",
    "controlsReceipt", "capture", "targetReceipt", "measurement", "firstAttempt", "provenance",
    "originalRegistration",
}
TARGET_LINKS = {"claim", "path", "packet", "libraryCatalog", "parent", "fix", "landed",
                "memoryOrderContract"}


def _object(raw):
    try:
        obj = json.loads(raw) if raw else None
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


class _Selected:
    """Give A's readers the same validated inputs, excluding unsupported records."""

    def __init__(self, git):
        self.first_added = git.first_added
        self.blobs = {}

    def list_paths(self, prefix):
        return sorted(p for p in self.blobs if p.startswith(prefix + "/"))

    def read_many(self, paths):
        return {p: self.blobs[p] for p in paths if p in self.blobs}


def _json_links(value, fields, field=None):
    """Only follow typed evidence fields. Observed strings may look like filenames."""
    if isinstance(value, list):
        for item in value:
            yield from _json_links(item, fields, field)
    elif isinstance(value, dict):
        for k, item in value.items():
            if k not in {"observation", "observed", "expected", "files"}:
                yield from _json_links(item, fields, k)
    elif (isinstance(value, str) and value.endswith(".json")
          and (field in fields or re.fullmatch("[0-9a-f]{64}", field or ""))):
        yield value


def _reference(owner, ref):
    if not isinstance(ref, str) or not ref or any(c in ref for c in "\r\n\x00"):
        raise ValueError(f"invalid evidence reference in {owner}")
    base = posixpath.dirname(owner)
    path = posixpath.normpath(ref if ref.startswith(("verification/", "jobs/", "examples/", "llm-dlc/"))
                             else posixpath.join(base, ref))
    if owner.startswith("examples/"):
        allowed = (base + "/", "verification/merged-pr-links/")
    else:
        allowed = ("verification/", "jobs/", "llm-dlc/loops/", "examples/")
    if not path.startswith(allowed):
        raise ValueError(f"out-of-scope evidence reference in {owner}")
    return path


def _receipt(doc, expected):
    """A task in the old index names a specific result and claim. Verify the join."""
    example, task, row = expected
    try:
        claim, attempt, conclusion = doc["claim"], doc["attempt"], doc["conclusion"]
        return (claim["example"] == example and claim["statement"]["task"] == task
                and claim["id"] and claim["id"] == attempt["claim"] == conclusion["claim"]
                and attempt["id"] and attempt["id"] == conclusion["attempt"] == row["attempt"]
                and conclusion["status"] == row["status"])
    except (KeyError, TypeError):
        return False


def _sidecars(git, audit, sources, references, receipts, digests, schemas, unsupported):
    """Inventory only referenced files. Preserve example evidence separately from reviews."""
    questions, task_claims, problems = {}, {}, []
    seen = set()
    # Comparison descriptors supply digests for their children. Read them first even
    # if another source has already named the same child.
    while pending := sorted((schemas.keys() - seen) or (references.keys() - seen)):
        for start in range(0, len(pending), 128):
            batch = pending[start:start + 128]
            blobs = git.read_many(batch)
            for path in batch:
                raw = blobs.get(path)
                try:
                    parsed = json.loads(raw) if raw and path.endswith(".json") else None
                except ValueError:
                    parsed = None
                doc = parsed if isinstance(parsed, dict) else {}
                reason = None
                if raw is None:
                    reason = "missing sidecar"
                elif path.endswith(".json") and not isinstance(parsed, (dict, list)):
                    reason = "invalid JSON sidecar"
                elif path in schemas and doc.get("schema") != schemas[path]:
                    reason = "unsupported example sidecar"
                    unsupported.append(path)
                elif path in digests and digests[path] != {wire.sha256_hex(raw)}:
                    reason = "digest mismatch"
                elif path in receipts and not _receipt(doc, receipts[path]):
                    reason = "index and receipt disagree"
                elif doc.get("schema") in ("public-comparison/v1", "recorded-public-comparison/v1") and (
                    not isinstance(doc.get("questions"), list)
                    or any(not (q.get("id") if isinstance(q, dict) else isinstance(q, str) and q)
                           for q in doc["questions"])
                    or not isinstance(doc.get("evidence", {}), dict)
                ):
                    reason = "invalid comparison evidence"
                if reason:
                    problems.append({"path": path, "reason": reason})
                elif path in receipts:
                    task_claims[path] = doc["claim"]["id"]
                elif doc.get("schema") == "example-target/v1":
                    for ref in _json_links(doc, TARGET_LINKS):
                        references[_reference(path, ref)].update(references[path])
                elif doc.get("schema") in ("public-comparison/v1", "recorded-public-comparison/v1"):
                    questions[path] = {
                        "ids": [q["id"] if isinstance(q, dict) else q for q in doc["questions"]],
                        "revisions": doc.get("revisions"),
                    }
                    for ref, digest in doc.get("evidence", {}).items():
                        linked = _reference(path, ref)
                        references[linked].update(references[path])
                        digests[linked].add(digest)
                disposition = ("missing" if raw is None else "unsupported" if path in unsupported
                               else "invalid" if reason else "imported")
                ref_id = audit.input("change", path, raw, disposition, reason=reason,
                                     format="sidecar" if not doc else str(doc.get("schema") or "sidecar"))
                for owner in references[path]:
                    sources[owner].append(ref_id)
                seen.add(path)
    if problems:
        audit.partial("change", f"{len(problems)} missing or conflicting evidence sidecars")
    return {"sidecars": len(seen), "sidecarProblems": problems, "comparisonQuestions": questions,
            "receiptClaimIds": task_claims}


def _viewer_estimate(example):
    """Diagnostic only. Reproduce v1 verdicts.ts without emitting any synthetic claim."""
    if example["origin"] == "constructed":
        return 1
    label = example["verdictLabel"] or ""
    if re.match("not run", label, re.I):
        return 0
    if match := re.search(r"(\d+)\s*/\s*(\d+)[^;]*?predictions? matched", label, re.I):
        return max(map(int, match.groups()))
    return max(1, sum(label.count(mark) for mark in "✓✗⚠"))


def _changes(pin, audit, sources, reviews, details):
    rows, coverage, notes = readers.read_changes(pin)
    if coverage == "complete":
        audit.complete("change")
    for note in notes:
        audit.partial("change", note)
    distinct, mixed, assessments, order_differences = set(), [], {}, []
    raw_claims = estimates = 0
    for key, data in rows:
        refs = []
        for review in data["reviews"]:
            path = review["path"] + "/review.json"
            refs.extend(sources[path])
            revisions = review["revisions"]
            comparison = _object(pin.blobs.get(review["path"] + "/comparison.json")) or {}
            assessments.setdefault(key, []).append({
                "path": path, "id": reviews[path].get("assessment"),
                "revisions": revisions, "submittedAt": comparison.get("submittedAt"),
            })
            for claim in review["claims"]:
                raw_claims += 1
                distinct.add((key, revisions["parent"], revisions["fix"], claim["id"]))
        # Keep the exporter's first-publication order. The candidate join uses submission order.
        dates = [r["submittedAt"] for r in assessments.get(key, [])]
        if all(dates) and dates != sorted(dates):
            order_differences.append(key)
        for example in data["examples"]:
            refs.extend(sources[example["path"] + "/example.json"])
            if not data["reviews"]:
                estimates += _viewer_estimate(example)
        if data["reviews"] and data["examples"]:
            mixed.append(key)
        audit.row("change", key, data, refs)
    audit.detail("evidence", dict(details, changes=len(rows), rawReviewClaims=raw_claims,
                                  distinctReviewClaims=len(distinct), legacyExampleEstimates=estimates,
                                  legacyViewerClaims=len(distinct) + estimates, mixedChanges=mixed,
                                  assessments=assessments, submissionOrderDifferences=order_differences))


def _issues(git, pin, audit, sources, reviews, raw, finding_assessments):
    # A calls review_candidates.joined on a scratch tree of just these pinned blobs.
    # The register is also needed independently to account for unclassified citations.
    refs = []
    for path in EXTRA:
        blob = raw.get(path)
        fmt = "markdown" if path.endswith(".md") else "classifications"
        if path != candidates.PAGE:
            if blob is not None:
                pin.blobs[path] = blob
            elif reviews:
                audit.partial("issue", f"missing {path}")
        refs.append(audit.input("issue", path, blob, "imported" if blob else "missing", format=fmt))
    inputs = finding_records.Inputs()
    rows, coverage, notes = readers.read_issues(
        pin, evidence_git=git, inputs=inputs, finding_assessments=finding_assessments,
        session_lookup=lambda sid: audit.rows.get(("session", sid), {}).get("data"))
    # A report-only edit, control or release receipt can change the public
    # decision even when both observations in the review are identical.
    checked = {}
    checked_paths = sorted(inputs.paths)
    for start in range(0, len(checked_paths), 64):
        batch = checked_paths[start:start + 64]
        bound = git.read_many(sorted(finding_records.regular_paths(git, batch)))
        for path in batch:
            checked[path] = audit.input("issue", path, bound.get(path),
                                        "imported" if path in bound else "missing", format="finding input")
    if coverage == "complete":
        audit.complete("issue")
    for note in notes:
        audit.partial("issue", note)
    decisions = (_object(raw.get(candidates.DECISIONS)) or {}).get("decisions")
    decisions = decisions if isinstance(decisions, dict) else {}
    with tempfile.TemporaryDirectory(dir=readers._cache_tmp_base()) as scratch:
        register = Path(scratch) / candidates.REGISTER_PAGE
        register.parent.mkdir()
        register.write_bytes(raw.get(candidates.REGISTER_PAGE, b""))
        entries = candidates.register_entries(Path(scratch))
    cited = {cid for body in entries.values() for cid in candidates.ID.findall(body)}
    recorded = set(candidates.ID.findall(raw.get(candidates.PAGE, b"").decode("utf-8")))
    recorded.update(f["id"] for d in reviews.values() for f in d.get("findings", [])
                     if isinstance(f, dict) and isinstance(f.get("id"), str))
    joined = dict(rows)
    # Currentness depends on later assessments too, even when they drop the finding.
    pairs = defaultdict(list)

    def pair(d):
        rev = d.get("revisions") or {}
        return d["url"].lower(), rev.get("parent"), rev.get("fix")

    for path, doc in reviews.items():
        pairs[pair(doc)].extend(sources[path])
    for key, data in rows:
        review = inputs.owners[key]
        evidence = refs + pairs[pair(reviews[review])]
        latest = (decisions.get(key) or {}).get("assessments") or []
        if latest:
            evidence.extend(checked[p] for p in latest[-1]["binding"]["files"] if p in checked)
            plan = review.removesuffix("review.json") + "plan.json"
            if plan in checked:
                evidence.append(checked[plan])
        projected = data.get("assessment", {})
        for role in ("discoverySession", "confirmationSession"):
            if sid := projected.get(role):
                evidence.extend(audit.provenance.get("session", {}).get(sid, ()))
        audit.row("issue", key, data, evidence)
    # A citation or a generated-page anchor proves inventory, never public visibility.
    known = joined.keys() | inputs.suppressed
    lost = sorted(recorded - known)
    if lost:
        audit.partial("issue", f"{len(lost)} historical candidates absent from current join")
    audit.detail("findings", {
        "statuses": dict(Counter(d["publicStatus"] for _, d in rows)),
        "confirmed": sorted({a["primary"] for _, d in rows if (a := d.get("assessment"))
                             and a["status"] == "external"}),
        "legacy": sorted(k for k, d in rows if finding_records.legacy_positive(d)),
        "publicHistory": sorted(finding_confirmation.PUBLIC_HISTORY & joined.keys()),
        "suppressed": len(inputs.suppressed),
        "superseded": sorted(k for k, d in rows if d["current"] is False),
        "stale": sorted(k for k, d in rows if d["publicStatus"] == "stale"),
        "lostCandidates": lost, "orphanDecisions": sorted(
            k for k in decisions.keys() - known if not k.startswith("proof-")),
        "orphanCitations": sorted(cited - known), "registerEntries": len(entries),
        "citationsWithoutClassification": sorted(k for k in cited if not isinstance(decisions.get(k), dict)
                                                  or not decisions[k].get("classification")),
    })


def _site_copy(git, audit):
    raw = git.read_many([COPY]).get(COPY)
    rows, coverage, notes = readers.read_site_copy(
        git, lookup=lambda kind, key: audit.rows.get((kind, key), {}).get("data"))
    src = audit.input("site-copy", COPY, raw,
                      "missing" if raw is None else "invalid" if notes else "imported")
    if coverage == "complete":
        audit.complete("site-copy")
    for key, data in rows:
        audit.row("site-copy", key, data, [src])
    placeholders, drafts = {}, []
    from viewer_export.coverage_policy import strings
    candidates = (_object(raw) or {}).get("copy")
    for c in candidates if isinstance(candidates, list) else ():
        if not isinstance(c, dict):
            continue
        key = f"{c.get('page')}.{c.get('slot')}"
        if c.get("draft"):
            drafts.append(key)
        text = c.get("text")
        if c.get("format") == "json" and isinstance(text, str):
            try:
                text = json.loads(text)
            except ValueError:
                continue
        count = sum(len(re.findall(r"\[[^\]\n]{2,}\](?!\()", part)) for part in strings(text))
        if count:
            placeholders[key] = count
    audit.detail("siteCopy", {"slots": len(rows), "drafts": drafts, "placeholders": placeholders,
                              "notes": notes})


def collect(git, audit, *, finding_assessments=False):
    """Normalize the seed using pinned source documents, with a private evidence index."""
    pin = _Selected(git)
    projects = set(git.list_paths("verification/projects"))
    examples = set(git.list_paths("examples"))
    paths = sorted(p for p in projects if p.endswith("/review.json"))
    pairs = {p.removesuffix("review.json") + "comparison.json" for p in paths} & projects
    files = {p for p in examples if re.fullmatch(r"examples/[^/]+/(example|result)\.json", p)}
    raw = git.read_many([*paths, *sorted(pairs), *sorted(files), INDEX, *EXTRA])
    sources, references = defaultdict(list), defaultdict(set)
    reviews, receipts, digests = {}, {}, defaultdict(set)
    identities, unsupported, orphan, schemas = {}, [], [], {}

    def remember(url):
        up = readers.parse_upstream(url)
        if up and up["kind"] == "commit":
            key = readers.change_id(up)
            if identities.setdefault(key, up["commit"]) != up["commit"]:
                raise wire.CollisionError(f"different revisions share change key {key}")
        return bool(up)

    for path in paths:
        review = _object(raw[path])
        schema = (review or {}).get("schema")
        reason = None
        if "/runs/" in path:
            reason = "run-local copy"
        elif schema is not None and (not isinstance(schema, str) or schema not in REVIEWS):
            reason = "unsupported review schema"
            unsupported.append(path)
        elif not review or not isinstance(review.get("claims"), list) or not remember(review.get("url")):
            reason = "invalid review or source"
        elif review.get("state", "reported") != "reported":
            reason = "not reported"
        elif not isinstance(review.get("revisions", {}), dict) or any(
            key in {"parent", "fix"} and value is not None and not isinstance(value, str)
            for key, value in review.get("revisions", {}).items()
        ):
            reason = "invalid revisions"
        elif any(not isinstance(c, dict) or not c.get("id") for c in review["claims"]):
            reason = "missing claim identity"
        elif len({str(c["id"]) for c in review["claims"]}) != len(review["claims"]):
            raise wire.CollisionError(f"duplicate claim in {path}")
        if reason:
            state = ("withheld" if reason in {"run-local copy", "not reported"}
                     else "unsupported" if path in unsupported else "invalid")
            audit.input("change", path, raw[path], state, reason=reason, format=schema or "review")
            if state != "withheld":
                for kind in ("change", "issue"):
                    audit.partial(kind, f"{reason} in {path}")
            continue
        reviews[path] = review
        pin.blobs[path] = raw[path]
        sources[path].append(audit.input("change", path, raw[path], format=schema or "review"))
        pair = path.removesuffix("review.json") + "comparison.json"
        if pair in pairs:
            if _object(raw[pair]) is None:
                audit.input("issue", pair, raw[pair], "invalid", format="comparison")
                audit.partial("issue", f"invalid comparison {pair}")
            else:
                pin.blobs[pair] = raw[pair]
                sources[path].append(audit.input("issue", pair, raw[pair], format="comparison"))
        for ref in _json_links(review, REVIEW_LINKS):
            references[_reference(path, ref)].add(path)

    index = (_object(raw.get(INDEX)) or {}).get("examples")
    has_index = isinstance(index, list)
    index_ref = audit.input("change", INDEX, raw.get(INDEX), "imported" if has_index else
                            "invalid" if INDEX in raw else "missing", format="example-index")
    if not has_index:
        audit.partial("change", "missing or invalid examples/index.json")
    ids, listed, selected = set(), set(), []
    for i, entry in enumerate(index if has_index else []):
        locator = f"{INDEX}#/examples/{i}"
        row_bytes = wire.canonical_bytes(entry)
        if (not isinstance(entry, dict) or not entry.get("id") or not isinstance(entry.get("path"), str)
                or not re.fullmatch(r"(?:examples/)?[^/\r\n]+", entry["path"])):
            audit.input("change", locator, row_bytes, "invalid", format="index-row")
            audit.partial("change", f"missing example identity at {locator}")
            continue
        folder = "examples/" + entry["path"].removeprefix("examples/")
        path, result = folder + "/example.json", folder + "/result.json"
        if str(entry["id"]) in ids or path in listed:
            raise wire.CollisionError(f"repeated example ID or path at {locator}")
        listed.add(path)
        ids.add(str(entry["id"]))
        example = _object(raw.get(path))
        if not example or str(example.get("id")) != str(entry["id"]):
            audit.input("change", locator, row_bytes, "invalid", reason="unmatched example", format="index-row")
            audit.input("change", path, raw.get(path), "invalid" if path in raw else "missing", format="example")
            audit.partial("change", f"unmatched example at {locator}")
            continue
        selected.append(entry)
        pin.blobs[path] = raw[path]
        remember(entry.get("source") or (example.get("source") or {}).get("url"))
        sources[path].append(index_ref)
        sources[path].append(audit.input("change", locator, row_bytes, format="index-row", key=entry["id"]))
        sources[path].append(audit.input("change", path, raw[path], format="example"))
        for field, schema in EXAMPLE_LINKS.items():
            if isinstance(example.get(field), str):
                linked = _reference(path, example[field])
                if schemas.setdefault(linked, schema) != schema:
                    raise wire.CollisionError(f"ambiguous sidecar format for {linked}")
                references[linked].add(path)
        for task, receipt in ((entry.get("target") or {}).get("receipts") or {}).items():
            if isinstance(receipt, dict) and receipt.get("path"):
                linked = _reference(path, receipt["path"])
                if linked in receipts:
                    raise wire.CollisionError(f"two indexed tasks share receipt {linked}")
                receipts[linked] = (entry["id"], task, receipt)
                references[linked].add(path)
        if result in raw:
            listed.add(result)
            doc = _object(raw[result])
            if doc is None:
                audit.input("change", result, raw[result], "invalid", format="result")
                audit.partial("change", f"invalid result {result}")
                continue
            pin.blobs[result] = raw[result]
            sources[path].append(audit.input("change", result, raw[result], format="result"))
            for artifact in (doc.get("bundle") or {}).get("artifacts", []):
                linked = _reference(path, artifact["path"])
                references[linked].add(path)
                digests[linked].add(artifact["sha256"])
    if has_index:
        pin.blobs[INDEX] = wire.canonical_bytes({"examples": selected})
    for path in sorted(files - listed):
        audit.input("change", path, raw[path], "withheld", reason="unindexed example evidence")
        orphan.append(path)
    if orphan:
        audit.partial("change", f"{len(orphan)} unindexed example files")
    details = _sidecars(git, audit, sources, references, receipts, digests, schemas, unsupported)
    _changes(pin, audit, sources, reviews, dict(details, orphanEvidence=orphan, unsupported=unsupported))
    _issues(git, pin, audit, sources, reviews, raw, finding_assessments)
    _site_copy(git, audit)
