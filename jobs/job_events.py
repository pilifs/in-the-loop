"""Optional submission and receipt observers and a read-only job projection.

No event configuration or destination comes from the manifest. The caller can
also use observe_batch with its own Events instance after a successful submit.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid

from batch_observation import Invocation, Observation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine/python'))
from itl_events import Events, event, identity


def configured():
    attempt = uuid.uuid4().hex
    return Observation(Invocation(os.environ.get("ITL_EVENT_REQUEST") or attempt, attempt,
                                  os.environ.get("ITL_EVENT_INVOCATION")))


def destination(root):
    cli = Path(os.environ["ITL_EVENT_CLI"])
    if not cli.is_absolute():
        raise ValueError("ITL_EVENT_CLI must be an absolute path")
    return Events(root, cli)


def inputs(inv):
    return list(dict.fromkeys(i for i in (inv.launcher_ref, os.environ.get("ITL_EVENT_INPUT")) if i))


def direct(root, job, disposition, work, *, stored=None, followed=None):
    """Both a new write and reuse are observations of a physical submission."""
    inv = configured().invocation
    source = "jobs/direct"
    data = dict(request=inv.request, attempt=inv.attempt, run=(job.get("submitted") or {}).get("run"),
                job=job["id"], needs=job.get("needs", []), supersedes=job.get("supersedes"), work=work)
    # The current request can reuse an immutable file written by another run.
    # Only the bytes of the latter can match the collector's specification.
    actual = job if stored is None else stored
    result = dict(returned=dict(job=actual["id"], work=work), file_action=disposition, spec=spec_digest(actual))
    if disposition == "reuse":
        result["storedRun"] = (actual.get("submitted") or {}).get("run")
    if followed is not None:
        result.update(batch=job["batch"]["id"], row=job["batch"]["row"], mapAdvanced=followed)
    destination(root).append([
        event(source, inv.attempt, "JobSubmitted", data, inputs=inputs(inv),
              occurred=datetime.now(timezone.utc).isoformat()),
        event(source, inv.attempt + "/result", "JobResolved", result,
              inputs=[identity(source, inv.attempt)])])


def observe_batch(history, seen, jobs):
    if seen.map_action is None:
        raise ValueError("batch submission did not complete")
    inv = seen.invocation
    source = "jobs/batch"
    request = event(source, inv.attempt, "BatchSubmitted",
                    dict(request=inv.request, attempt=inv.attempt, batch=seen.batch, run=seen.declared_run,
                         manifest=seen.manifest, before=seen.before, after=seen.after, action=seen.map_action),
                    inputs=inputs(inv))
    rows = [request]
    needs = {job["batch"]["row"]: job.get("needs", []) for job in jobs}
    for result in seen.outcomes:
        rows.append(event(source, inv.attempt + "/" + result.row, "JobResolved",
                          dict(batch=seen.batch, requested=asdict(seen.requested[result.row]),
                               needs=needs[result.row], **asdict(result)),
                          inputs=[identity(source, inv.attempt)]))
    history.append(rows)


def spec_digest(job):
    # The runner hashes normalized JSON. Outcome.spec_sha256 pins the
    # bytes on disk, which can differ even for an identical specification.
    return hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()


def receipt_events(job, raw):
    """One receipt has the same history regardless of which requests have arrived."""
    receipt = json.loads(raw)
    spec = receipt["job"]["spec"]
    if (job != receipt["id"] or job != spec["id"]
            or receipt["job"]["sha256"] != spec_digest(spec)):
        raise ValueError("receipt, job and normalized specification disagree")
    if spec.get("batch"):
        import batch
        try:
            if spec["batch"]["work"] != batch.work_identity(spec):
                raise ValueError("batch work differs from collected specification")
        except batch.Problem as exc:
            raise ValueError("invalid batch work identity") from exc
    pin = hashlib.sha256(raw).hexdigest()
    source = "collector/" + job
    attempt = receipt.get("attempt") or {}
    data = dict(job=job, attempt={k: attempt[k] for k in ("id", "number", "previous") if k in attempt},
                sourceCommit=receipt["sourceCommit"], spec=receipt["job"]["sha256"],
                needs=spec.get("needs", []), supersedes=spec.get("supersedes"), batch=spec.get("batch"))
    admitted = receipt.get("timing", {}).get("queue", {}).get("admittedAt")
    parents = []
    if admitted:
        yield event(source, pin + "/admitted", "JobAdmitted", data, occurred=admitted)
        parents = [identity(source, pin + "/admitted")]
    # Preserve v1's execution finish time. Collection can happen much later.
    yield event(source, pin, "JobCollected",
                dict(**data, receiptSha256=pin, status=receipt["status"], startedAt=receipt["startedAt"]),
                inputs=parents, occurred=receipt["finishedAt"])
    if collected := (receipt.get("collected") or {}).get("at"):
        yield event(source, pin + "/stored", "ReceiptStored", dict(job=job, receiptSha256=pin),
                    inputs=[identity(source, pin)], occurred=collected)


def collection(root, report, layout):
    """Revisiting a receipt after an interrupted collect is an idempotent import."""
    jobs = dict.fromkeys(row["id"] for key in ("collected", "already", "uncommitted") for row in report[key])
    for job in jobs:
        try:
            folder = layout.find_result(root, job)
            if not folder:
                raise ValueError("missing collected receipt")
            records = list(receipt_events(job, (folder / "result.json").read_bytes()))
        except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
            print(f"{job}: ITL receipt gap: {exc}", file=sys.stderr)
            continue
        yield from records


def _keep_request_inputs(history, chunk):
    """The original demo cited the requests known at admission.

    Preserve those citations only on the same receipt. The journal still
    checks every other field for equality when appending the revised batch.
    """
    prior = {row["id"]: row for row in history.read()}
    resolved = {ref: r["data"]["returned"].get("job") for ref, r in prior.items()
                if r["source"] in ("jobs/batch", "jobs/direct") and r["kind"] == "JobResolved"
                and r["version"] == 1 and isinstance(r["data"].get("returned"), dict)}
    revised = []
    for row in chunk:
        old = prior.get(identity(row["source"], row["key"]))
        if (old and old["inputs"] and not row["inputs"] and
                row["kind"] in ("JobAdmitted", "JobCollected") and
                all(resolved.get(ref) == row["data"]["job"] for ref in old["inputs"])):
            row = dict(row, inputs=old["inputs"])
        revised.append(row)
    return revised


def append_collection(history, rows):
    added = []
    for start in range(0, len(rows), 512):
        chunk = rows[start:start + 512]
        try:
            fresh = history.append(chunk)
        except ValueError as error:
            if "conflicting occurrence" not in str(error):
                raise
            revised = _keep_request_inputs(history, chunk)
            if revised == chunk:
                raise
            fresh = history.append(revised)
        added.extend(fresh)
    return added


def progress(rows, job=None):
    """Match returned work across independent streams, including late reuse.

    A match is an association, never a claim that a particular request
    launched a worker. Preserve missing or mismatched records as gaps.
    """
    jobs = {}
    submissions, admitted, stored = {}, {}, {}
    sources = {"jobs/batch": "BatchSubmitted", "jobs/direct": "JobSubmitted"}
    matches = {}

    def entry(name):
        return jobs.setdefault(name, dict(job=name, requests=[], results=[]))

    for row in rows:
        source, kind, data = row["source"], row["kind"], row["data"]
        if row["version"] != 1:
            continue
        if source in sources and kind == sources[source]:
            submissions[row["id"]] = row
        elif source in sources and kind == "JobResolved":
            returned = data["returned"]
            name = returned["job"]
            if job is not None and name != job:
                continue
            parent, = row["inputs"]
            request = submissions.get(parent)
            if not request or request["source"] != source:
                raise ValueError("resolution lacks its matching submission")
            submitted = request["data"]
            if source == "jobs/direct" and (name != submitted["job"] or returned["work"] != submitted["work"]):
                raise ValueError("direct job differs from returned work")
            if source == "jobs/batch" and data["batch"] != submitted["batch"]:
                raise ValueError("resolution belongs to another batch")
            item = dict(event=row["id"], submission=parent, request=submitted["request"],
                        attempt=submitted["attempt"], run=submitted.get("run"), inputs=request["inputs"],
                        action=data["file_action"], work=returned["work"], batch=data.get("batch"),
                        row=data.get("row"), requested=data.get("requested"), spec=data.get("spec"),
                        requestedNeeds=data.get("needs", submitted.get("needs", [])),
                        supersedes=data.get("supersedes") or submitted.get("supersedes"))
            if source == "jobs/direct" and item["action"] == "reuse":
                # Earlier observers only saw the existing job on this path.
                item["storedRun"] = data.get("storedRun", item["run"])
                if "storedRun" not in data:
                    item["run"] = None
            if "mapAdvanced" in data:
                item["mapAdvanced"] = data["mapAdvanced"]
            entry(name)["requests"].append(item)
        elif source.startswith("collector/") and kind in ("JobAdmitted", "JobCollected", "ReceiptStored"):
            name = data["job"]
            if job is not None and name != job:
                continue
            if source != "collector/" + name:
                raise ValueError("collector source and job disagree")
            if kind == "JobAdmitted":
                admitted[source, row["id"]] = row["occurred"]
            elif kind == "ReceiptStored":
                result, = row["inputs"]
                if result != identity(source, data["receiptSha256"]) or row["key"] != data["receiptSha256"] + "/stored":
                    raise ValueError("storage time belongs to another receipt")
                stored[result] = row["occurred"]
            else:
                if data["receiptSha256"] != row["key"]:
                    raise ValueError("collector occurrence differs from receipt pin")
                admission = identity(source, row["key"] + "/admitted")
                item = dict(event=row["id"], receipt=row["key"], status=data["status"],
                            attempt=data["attempt"], sourceCommit=data["sourceCommit"],
                            spec=data["spec"], batch=data["batch"], needs=data["needs"],
                            supersedes=data["supersedes"], startedAt=data["startedAt"],
                            finishedAt=row["occurred"],
                            admittedAt=admitted.get((source, admission)) if admission in row["inputs"] else None)
                entry(name)["results"].append(item)
                if item["spec"]:
                    matches.setdefault((name, "spec", item["spec"]), []).append(row["id"])
                batch = data["batch"]
                if batch and batch.get("work"):
                    matches.setdefault((name, batch["id"], batch["row"], batch["work"]), []).append(row["id"])

    for name, group in jobs.items():
        for result in group["results"]:
            result["collectedAt"] = stored.get(result["event"])
        for request in group["requests"]:
            # A direct resubmit can advance a batch row. It still returned
            # a specific job file, so require that exact normalized spec.
            batch_request = submissions[request["submission"]]["source"] == "jobs/batch"
            key = ((name, request["batch"], request["row"], request["work"]) if batch_request
                   else (name, "spec", request["spec"]))
            request["results"] = matches.get(key, [])
    return list(jobs.values())
