"""Canonical job and receipt documents from one admission. Only the changed names supply new bytes."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from factory.base.refs import encoded, OID
from git_objects import git_blob_id
from records import layout, spec_digest
from factory.operational import database, source
from factory.operational.project import JOB, SHA, _match, _when

VERSION = {"jobs": "job_versions", "results": "result_versions"}
KINDS = {"jobs": "jobs", "results": "results", "job_versions": "jobs", "result_versions": "results"}
SCHEMAS = {"verification-job/v1": "verification-result/v1", "itl-job/v2": "itl-job-result/v2"}
PURPOSES = ("resolve", "build", "test", "verify", "maintenance")
STATUSES = ("passed", "failed", "timeout", "out-of-memory", "error", "cancelled")
FIELDS = {"jobs": ("purpose", "submitted_at", "supersedes"),
          "results": ("status", "finished_at", "source_commit", "fulfillment")}
BUCKET = {"invalid": "invalid", "conflict": "conflicts", "missing-job": "missing_jobs", "mismatch": "mismatches"}
TOTALS = ("jobs", "results", "dependencies", *BUCKET.values())
SEMANTIC = ("catalog_counts", "job_dependencies", "jobs", "results")


def _invalid_number(value):
    raise ValueError


def _distinct(pairs):
    doc = dict(pairs)
    if len(doc) != len(pairs):
        raise ValueError
    return doc


def _require(condition):
    if not condition:
        raise ValueError


def _need(kind, target):
    return (kind in ("job", "supersedes") and _match(JOB, target)) or kind == "readiness" and _match(SHA, target)


def _check(kind, copy):
    if copy is None:
        return
    _require(_match(OID, copy["blob"]) and _match(SHA, copy["digest"]))
    if set(copy) == {"blob", "digest"}:
        return  # Unreadable document. Its exact bytes still distinguish replacements and conflicts.
    keys = {"blob", "digest", "schema", "spec_sha256", *FIELDS[kind]}
    _require(_match(SHA, copy["spec_sha256"]))
    if kind == "jobs":
        needs = copy["needs"]
        _require(set(copy) == keys | {"needs"} and isinstance(needs, list))
        _require(all(isinstance(pair, list) and len(pair) == 2 and pair[0] in ("job", "readiness") and _need(*pair)
                     for pair in needs))
        _require(copy["supersedes"] is None or _match(JOB, copy["supersedes"]))
        _require(copy["schema"] in SCHEMAS and (copy["purpose"] in PURPOSES if copy["schema"] == "itl-job/v2"
                                                 else copy["purpose"] is None))
        when = copy["submitted_at"]
    else:
        _require(set(copy) == keys and copy["schema"] in SCHEMAS.values() and copy["status"] in STATUSES)
        _require(_match(OID, copy["source_commit"]) and copy["fulfillment"] in (None, "fulfilled", "unfulfilled", "undetermined"))
        when = copy["finished_at"]
    _require(when is None or isinstance(when, str) and _when(when))


def _parse(kind, job, blob, raw):
    if not isinstance(raw, bytes) or not _match(OID, blob) or git_blob_id(raw, len(blob)) != blob:
        raise source.Gap("catalog-blob-mismatch")
    identity = dict(blob=blob, digest=hashlib.sha256(raw).hexdigest())
    try:
        row = json.loads(raw, object_pairs_hook=_distinct, parse_constant=_invalid_number)
        _require(row["id"] == job)
        copy = dict(identity, schema=row["schema"])
        if kind == "jobs":
            needs = []
            _require(isinstance(row.get("needs", []), list))
            _require(len(row.get("needs", [])) <= 512)
            for need in row.get("needs", []):
                (name, target), = need.items()
                _require(name in ("job", "readiness") and _need(name, target))
                needs.append([name, target])
            copy.update(spec_sha256=spec_digest(row), purpose=row.get("purpose"),
                        submitted_at=row.get("submitted", {}).get("at"), supersedes=row.get("supersedes"), needs=needs)
        else:
            ran = row["job"]
            spec = ran["spec"]
            _require(layout.job_id_of(ran["path"]) == job and spec["id"] == job and SCHEMAS[spec["schema"]] == row["schema"])
            _require(spec_digest(spec) == ran["sha256"])
            copy.update(spec_sha256=ran["sha256"], status=row["status"], finished_at=row["finishedAt"],
                        source_commit=row["sourceCommit"], fulfillment=row.get("fulfillment", {}).get("state"))
        _check(kind, copy)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return identity
    # Two layouts can coexist. Leave room in the 16 KiB document for both projections. One job with too many
    # prerequisites keeps its exact identity and counts as invalid. A gap would stop every later landing and action.
    return copy if len(encoded(copy)) <= 6144 else identity


def _projection(kind, flat, shard):
    copy = flat or shard
    if not copy:
        state = "removed"
    elif flat and shard and flat != shard:
        state, copy = "conflict", None
    else:
        state = "valid" if "spec_sha256" in copy else "invalid"
    return dict(state=state, **{k: (copy or {}).get(k) for k in ("blob", "digest", "spec_sha256", "schema", *FIELDS[kind])})


def association(spec, receipt):
    """A receipt can authenticate its own embedded specification while its current job has changed."""
    if not spec or spec["state"] == "removed":
        return "missing-job"
    if spec["state"] != "valid" or spec["spec_sha256"] != receipt["spec_sha256"]:
        return "mismatch"
    return "valid"


def _current(kind, job, at, copies, spec=None):
    doc = dict(type=kind, version=1, repository=at["repository"], job=job, seq=at["seq"], line=at["line"],
               **copies, **_projection(kind, **copies))
    if kind == "results" and doc["state"] == "valid":
        doc["state"] = association(spec, doc)
    return doc


def _validate(table, doc, repo):
    _require(doc["repository"] == repo and doc["type"] == table and doc["version"] == 1 and type(doc["version"]) is int)
    base = {"type", "version", "repository"}
    if table == "catalog_counts":
        _require(set(doc) == base | {"last", *TOTALS})
        _require(all(type(doc[k]) is int and 0 <= doc[k] < 2**63 for k in ("last", *TOTALS)))
        _require(sum(doc[k] for k in BUCKET.values()) <= doc["jobs"] + doc["results"])
        return
    _require(_match(JOB, doc["job"]))
    if table == "job_dependencies":
        _require(set(doc) == base | {"job", "kind", "target"} and _need(doc["kind"], doc["target"]))
        return
    kind = KINDS[table]
    _require(type(doc["seq"]) is int and 0 < doc["seq"] < 2**63 and _match(OID, doc["line"]))
    _check(kind, doc["flat"])
    _check(kind, doc["shard"])
    view = _projection(kind, doc["flat"], doc["shard"])
    _require(set(doc) == base | {"job", "flat", "shard", "seq", "line", *view})
    if kind == "results" and view["state"] == "valid" and doc["state"] in ("missing-job", "mismatch"):
        view["state"] = doc["state"]
    _require(table != kind or doc["state"] != "removed")
    _require(all(doc[k] == v for k, v in view.items()))


def decode(table, raw, repo):
    try:
        doc = json.loads(raw, object_pairs_hook=_distinct)
        _validate(table, doc, repo)
        return doc
    except (KeyError, TypeError, ValueError, RecursionError, AttributeError):
        raise database.Error("bad-catalog-document") from None


def get(db, table, repo, job):
    assert table in database.CATALOG_TABLES
    row = db.execute(f"SELECT doc FROM {table} WHERE key=?", (repo + ":" + job,)).fetchone()
    if row:
        doc = decode(table, row[0], repo)
        if table in VERSION and doc["job"] != job:
            raise database.Error("bad-catalog-key")
        return doc


def counts(db, repo):
    return get(db, "catalog_counts", repo, "")


def _dependencies(doc):
    if doc and doc["type"] == "jobs" and doc["state"] == "valid":
        needs = {tuple(item) for item in (doc["flat"] or doc["shard"])["needs"]}
        if doc["supersedes"]:
            needs.add(("supersedes", doc["supersedes"]))
        for name, target in sorted(needs):
            suffix = f"{doc['job']}:{name}:{target}"
            yield suffix, dict(type="job_dependencies", version=1, repository=doc["repository"],
                               job=doc["job"], kind=name, target=target)


def _count(totals, doc, sign):
    if doc and doc["state"] != "removed":
        totals[doc["type"]] += sign
        if doc["state"] in BUCKET:
            totals[BUCKET[doc["state"]]] += sign
        totals["dependencies"] += sign * sum(1 for _ in _dependencies(doc))


def _name(path):
    if job := layout.job_id_of(path):
        kind = "jobs"
        flat = path == layout.job_rel(job)
    elif (inside := layout.result_id_of(path)) and inside[1] == "result.json":
        job, kind = inside[0], "results"
        flat = path == layout.result_rel(job) + "/result.json"
    else:
        raise source.Gap("invalid-catalog-path")
    if not _match(JOB, job):
        raise source.Gap("invalid-catalog-id")
    return job, kind, "flat" if flat else "shard"


@dataclass
class Prepared:
    totals: dict
    changes: list


def prepare(db, at, entries, *, fresh=False):
    """Consume one admission before BEGIN IMMEDIATE. Discard raw bytes after each projection."""
    repo = at["repository"]
    totals = (None if fresh else counts(db, repo)) or dict(type="catalog_counts", version=1, repository=repo,
                                                            **dict.fromkeys(TOTALS, 0))
    totals["last"] = at["seq"]
    edits, size, links = {}, 0, 0
    for path, before, after, raw in entries:
        job, kind, form = _name(path)
        updates = edits.setdefault(job, {}).setdefault(kind, {})
        if form in updates or before == after or (after is None) != (raw is None):
            raise source.Gap("invalid-catalog-delta")
        copy = _parse(kind, job, after, raw) if after is not None else None
        updates[form] = before, copy
        size += 256 + len(encoded(copy))
        links += len((copy or {}).get("needs", ()))
        # A fresh listing holds every job there is, so only an admission has a bound.
        if not fresh and (size > 24 << 20 or len(edits) > 16384 or links > 32768):
            raise source.Gap("catalog-admission-too-large")
    changes = []
    for job, edits_by_kind in edits.items():
        spec = None
        for kind in ("jobs", "results"):
            prior = None if fresh else get(db, kind, repo, job)
            copies = {form: prior and prior[form] for form in ("flat", "shard")}
            for form, (before, copy) in edits_by_kind.get(kind, {}).items():
                if (copies[form] and copies[form]["blob"]) != before:
                    raise source.Gap("catalog-predecessor-mismatch")
                copies[form] = copy
            doc = _current(kind, job, at, copies, spec)
            if kind == "jobs":
                spec = doc
            # A job arriving after its receipt can resolve the association without another receipt.
            if kind not in edits_by_kind and (not prior or doc["state"] == prior["state"]):
                continue
            _count(totals, prior, -1)
            _count(totals, doc, 1)
            changes.append(doc)
    try:
        _validate("catalog_counts", totals, repo)
    except ValueError:
        raise database.Error("bad-catalog-counts") from None
    return Prepared(totals, changes)


def _write(db, suffix, doc, *, append=False):
    table = doc["type"]
    assert table in database.CATALOG_TABLES
    key = doc["repository"] + ":" + suffix
    query = f"INSERT INTO {table}(key,doc) VALUES(?,?)"
    if not append:
        query += " ON CONFLICT(key) DO UPDATE SET doc=excluded.doc"
    db.execute(query, (key, encoded(doc)))


def apply(db, at, prepared):
    """The caller has checked predecessor and instance inside the same write transaction."""
    assert db.in_transaction and prepared.totals["last"] == at["seq"] and prepared.totals["repository"] == at["repository"]
    for doc in prepared.changes:
        kind, job = doc["type"], doc["job"]
        if doc["state"] == "removed":
            db.execute(f"DELETE FROM {kind} WHERE key=?", (at["repository"] + ":" + job,))
        else:
            _write(db, job, doc)
        _write(db, f"{job}:{at['seq']:019}", dict(doc, type=VERSION[kind]), append=True)
        if kind == "jobs":
            prefix = at["repository"] + ":" + job
            db.execute("DELETE FROM job_dependencies WHERE key>=? AND key<?", (prefix + ":", prefix + ";"))
            for suffix, dependency in _dependencies(doc):
                _write(db, suffix, dependency, append=True)
    _write(db, "", prepared.totals)


def _semantic(doc):
    return {k: v for k, v in doc.items() if k not in ("seq", "line", "last")}


def expected(prepared):
    """Semantic contents of a fresh tree. A single tree cannot provide the historical admission pins."""
    repo = prepared.totals["repository"]
    rows = [("catalog_counts", repo + ":", prepared.totals)]
    for doc in prepared.changes:
        rows.append((doc["type"], repo + ":" + doc["job"], doc))
        rows.extend(("job_dependencies", repo + ":" + suffix, dep) for suffix, dep in _dependencies(doc))
    for table, key, doc in sorted(rows):
        yield table, key, _semantic(doc)


def snapshot(db, repo):
    for table in SEMANTIC:
        rows = db.execute(f"SELECT key,doc FROM {table} WHERE key>=? AND key<? ORDER BY key", (repo + ":", repo + ";"))
        for key, raw in rows:
            yield table, key, _semantic(decode(table, raw, repo))
