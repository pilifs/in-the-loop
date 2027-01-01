"""Optional submission and receipt observers and a read-only job projection.

No event configuration or destination comes from the manifest. The caller can
also use observe_batch with its own Events instance after a successful submit.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

from batch_observation import Invocation, Observation

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
sys.path.insert(0, str(CHECKOUT / 'engine/python'))
from itl_events import OccurrenceConflict, event, identity
from factory_launch import destination, observe
import job_input_events


def configured():
    attempt = uuid.uuid4().hex
    return Observation(Invocation(os.environ.get("ITL_EVENT_REQUEST") or attempt, attempt,
                                  os.environ.get("ITL_EVENT_INVOCATION")))


@dataclass(frozen=True)
class SubmissionAttempt:
    invocation: Invocation
    event: str | None


def prepare(root, *, job=None, resubmit=False, observation=None):
    """Called only for the explicit attempt opt-in, before publication locks."""
    import job_attempt_events
    inv = (observation if observation is not None else configured()).invocation
    ref = job_attempt_events.before(root, inv, job=job, resubmit=resubmit, observation=observation)
    return SubmissionAttempt(inv, ref)


def _submit(history, rows, inv, attempt):
    if attempt is None:
        return observe(history, rows, invocation=inv.launcher_ref)
    import job_attempt_events
    if attempt.invocation != inv:
        raise ValueError("different submission attempt")
    if attempt.event:
        rows[0]["inputs"].append(attempt.event)
    return job_attempt_events.send(history, rows, inv)


def direct(root, job, disposition, work, *, stored=None, followed=None, attempt=None):
    """Both a new write and reuse are observations of a physical submission."""
    inv = configured().invocation if attempt is None else attempt.invocation
    source = "jobs/direct"
    data = dict(request=inv.request, attempt=inv.attempt, run=(job.get("submitted") or {}).get("run"),
                job=job["id"], needs=job.get("needs", []), supersedes=job.get("supersedes"), work=work,
                **job_input_events.selected(job))
    # The current request can reuse an immutable file written by another run.
    # Only the bytes of the latter can match the collector's specification.
    actual = job if stored is None else stored
    result = dict(returned=dict(job=actual["id"], work=work), file_action=disposition, spec=spec_digest(actual))
    if disposition == "reuse":
        result["storedRun"] = (actual.get("submitted") or {}).get("run")
    if followed is not None:
        result.update(batch=job["batch"]["id"], row=job["batch"]["row"], mapAdvanced=followed)
    _submit(destination(root), [
        event(source, inv.attempt, "JobSubmitted", data,
              occurred=datetime.now(timezone.utc).isoformat()),
        event(source, inv.attempt + "/result", "JobResolved", result,
              inputs=[identity(source, inv.attempt)])], inv, attempt)


def observe_batch(history, seen, jobs, *, attempt=None):
    if seen.map_action is None:
        raise ValueError("batch submission did not complete")
    inv = seen.invocation
    source = "jobs/batch"
    request = event(source, inv.attempt, "BatchSubmitted",
                    dict(request=inv.request, attempt=inv.attempt, batch=seen.batch, run=seen.declared_run,
                         manifest=seen.manifest, before=seen.before, after=seen.after, action=seen.map_action))
    rows = [request]
    requested = {job["batch"]["row"]: job for job in jobs}
    for result in seen.outcomes:
        spec = requested[result.row]
        rows.append(event(source, inv.attempt + "/" + result.row, "JobResolved",
                          dict(batch=seen.batch, requested=asdict(seen.requested[result.row]),
                               needs=spec.get("needs", []), **job_input_events.selected(spec), **asdict(result)),
                          inputs=[identity(source, inv.attempt)]))
    _submit(history, rows, inv, attempt)


def spec_digest(job):
    # The runner hashes normalized JSON. Outcome.spec_sha256 pins the
    # bytes on disk, which can differ even for an identical specification.
    return hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()


def _pinned_retry(root, spec, commit, work):
    """Older retries could add a source pin while retaining a batch registration.

    Require the two specifications and their adjacent entries in the trusted
    copy. Never let the registered work stand in for the specified work.
    """
    import batch
    from records import layout

    invalid = "batch work differs from collected specification"
    registered = spec["batch"]
    name, row = registered["id"], registered["row"]
    job, previous = spec["id"], spec.get("supersedes")
    source = spec.get("source") or {}
    revision = source.get("revision", "")
    if (root is None or not previous or not batch.NAME.fullmatch(name)
            or not re.fullmatch("[0-9a-f]{40}", commit) or revision not in (commit, commit[:12])
            or source != {"revision": revision}
            or batch.work_identity({k: v for k, v in spec.items() if k != "source"}) != registered["work"]):
        raise ValueError(invalid)

    def read(ident):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", ident):
            raise ValueError(invalid)
        path = layout.find_job(root, ident)
        if path is None:
            raise ValueError(invalid)
        return json.loads(path.read_bytes())

    old = read(previous)
    document = batch.read_map(root, name)
    if (old["id"] != previous or old["batch"] != registered or "source" in old
            or batch.work_identity(old) != registered["work"] or spec_digest(read(job)) != spec_digest(spec)
            or not document or document["batch"] != name):
        raise ValueError(invalid)
    history = document["rows"][row]["history"]
    ids = [e["job"] for e in history]
    if ids.count(job) != 1 or ids.count(previous) != 1 or ids.index(job) != ids.index(previous) + 1:
        raise ValueError(invalid)
    index = ids.index(job)
    if any(e["work"] != registered["work"] for e in history[index-1:index+1]):
        raise ValueError(invalid)
    return dict(batch=name, row=row, index=index, registeredWork=registered["work"], specifiedWork=work,
                revision=revision, predecessorSpec=spec_digest(old))


def receipt_events(job, raw, *, root=None):
    """One receipt has the same history regardless of which requests have arrived."""
    receipt = json.loads(raw)
    spec = receipt["job"]["spec"]
    if (job != receipt["id"] or job != spec["id"]
            or receipt["job"]["sha256"] != spec_digest(spec)):
        raise ValueError("receipt, job and normalized specification disagree")
    retry = None
    if spec.get("batch"):
        import batch
        try:
            work = batch.work_identity(spec)
            if spec["batch"]["work"] != work:
                retry = _pinned_retry(root, spec, receipt["sourceCommit"], work)
        except batch.Problem as exc:
            raise ValueError("invalid batch work identity") from exc
    pin = hashlib.sha256(raw).hexdigest()
    source = "collector/" + job
    attempt = receipt.get("attempt") or {}
    data = dict(job=job, attempt={k: attempt[k] for k in ("id", "number", "previous") if k in attempt},
                sourceCommit=receipt["sourceCommit"], spec=receipt["job"]["sha256"],
                needs=spec.get("needs", []), supersedes=spec.get("supersedes"), batch=spec.get("batch"))
    if retry:
        # Older readers also require batch.work before matching a request.
        data.update(batch=None, retryRegistration=retry)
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
    staged = (receipt.get("collected") or {}).get("staged")
    token = attempt.get("id")
    if (isinstance(staged, str) and re.fullmatch("[a-f0-9]{64}", staged) and isinstance(token, str)
            and re.fullmatch(re.escape(job) + r"\.[0-9]{3,9}\.[a-f0-9]{6}", token)):
        yield event(source, pin + "/stage", "CollectedStageRecorded",
                    dict(job=job, attempt=token, stagedSha256=staged), inputs=[identity(source, pin)])
    yield from job_input_events.observations(receipt, pin)


def pin_collection(root, report, layout):
    """Capture only the selected result bytes while the collector owns them."""
    jobs = dict.fromkeys(row["id"] for key in ("collected", "already", "uncommitted") for row in report[key])
    for job in jobs:
        try:
            folder = layout.find_result(root, job)
            if not folder:
                raise ValueError("missing collected receipt")
            yield job, (folder / "result.json").read_bytes()
        except (OSError, ValueError) as exc:
            print(f"{job}: ITL receipt gap ({type(exc).__name__})", file=sys.stderr)


def collection_events(root, receipts):
    """Apply the retained-import checks after unlocking. Never mix different receipt editions."""
    for job, raw in receipts:
        try:
            records = list(receipt_events(job, raw, root=root))
        except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
            print(f"{job}: ITL receipt gap ({type(exc).__name__})", file=sys.stderr)
            continue
        yield from records
        for row in records:
            if row["kind"] != "ReadinessReported" or not any("outputSha256" in op for op in row["data"]["operations"]):
                continue
            try:
                # A runner-only installation may omit the project evidence
                # reader. Load it from the tool checkout, never VERIFY_REPO.
                tools = str(CHECKOUT / "llm-dlc/tools")
                if tools not in sys.path:
                    sys.path.insert(0, tools)
                from project_evidence import JobOutput
                output = JobOutput(root, job)
                if output.raw != raw:
                    raise ValueError("collected receipt changed")
                yield from job_input_events.checked_outputs(row, output)
            except Exception as exc:
                print(f"{job}: ITL readiness output gap ({type(exc).__name__})", file=sys.stderr)


def collection(root, report, layout):
    """Revisiting a receipt after an interrupted collect is an idempotent import."""
    return collection_events(root, pin_collection(root, report, layout))


def keep_request_inputs(history, rows):
    """Recover citations on the earliest collector events, including in Java imports."""
    candidates = {identity(r["source"], r["key"]) for r in rows
                  if r["kind"] in ("JobAdmitted", "JobCollected") and not r["inputs"]
                  and r["source"].startswith("collector/") and r["version"] == 1}
    if not candidates:
        return rows
    prior = history.lookup(candidates)
    # A receipt can cite more resolutions than fit in one lookup. These
    # citations are immutable and each must have preceded its receipt.
    refs = list(dict.fromkeys(ref for row in prior.values() for ref in row["inputs"]))
    resolved = {}
    for start in range(0, len(refs), 4096):
        for ref, row in history.lookup(refs[start:start + 4096]).items():
            if (row["source"] in ("jobs/batch", "jobs/direct") and row["kind"] == "JobResolved"
                    and row["version"] == 1 and isinstance(row["data"].get("returned"), dict)):
                resolved[ref] = row["data"]["returned"].get("job")

    revised = []
    for row in rows:
        old = prior.get(identity(row["source"], row["key"]))
        if (old and old["inputs"] and not row["inputs"] and old["kind"] == row["kind"]
                and all(resolved.get(ref) == row["data"]["job"] for ref in old["inputs"])):
            row = dict(row, inputs=old["inputs"])
        revised.append(row)
    return revised


def append_collection(history, rows):
    added = []
    for start in range(0, len(rows), 512):
        chunk = rows[start:start + 512]
        try:
            fresh = history.append(chunk)
        except OccurrenceConflict:
            revised = keep_request_inputs(history, chunk)
            if revised == chunk:
                raise
            fresh = history.append(revised)
        added.extend(fresh)
    return added


def _strings(data, *keys):
    return all(isinstance(data.get(k), str) and data[k] for k in keys)


def _work(source, data):
    # Direct verification-job/v1 requests have an explicit null work ID.
    # Only the normalized specification can match them to a receipt.
    return (isinstance(data, dict) and _strings(data, "job")
            and (_strings(data, "work") or (source == "jobs/direct" and "work" in data and data["work"] is None)))


def _pins(data):
    # Keep the journal's field order after validating and selecting safe fields.
    return [dict(sorted(pin.items())) for pin in job_input_events.selected(data).get("resultInputs", [])]


def _resolution(row, submissions):
    """Check all fields used for matching before exposing any part of this row."""
    source, data = row["source"], row["data"]
    returned = data.get("returned")
    if not _work(source, returned) or not _strings(data, "file_action"):
        raise ValueError("missing returned job, work or disposition")
    if source == "jobs/batch" and not _strings(data, "batch", "row"):
        raise ValueError("missing batch or row")
    requested = data.get("requested")
    if requested is not None and not (isinstance(requested, dict) and _strings(requested, "job")):
        raise ValueError("missing requested job")
    if data.get("spec") is not None and not _strings(data, "spec"):
        raise ValueError("invalid specification")
    name = returned["job"]
    parent, = row["inputs"]
    request, pins = submissions.get(parent, (None, None))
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
    if "session" in request:  # itl noted whose command submitted it, see itl agents
        item["agentSession"] = request["session"]
    if source == "jobs/direct" and item["action"] == "reuse":
        # Earlier observers only saw the existing job on this path.
        item["storedRun"] = data.get("storedRun", item["run"])
        if "storedRun" not in data:
            item["run"] = None
    if "mapAdvanced" in data:
        item["mapAdvanced"] = data["mapAdvanced"]
    if source == "jobs/batch":
        pins = _pins(data)
    if pins:
        item["requestedResultInputs"] = [dict(pin) for pin in pins]
    return name, item


def request_key(name, request, *, batch_request):
    """A direct resubmit can advance a batch but still returns one exact job file."""
    if batch_request:
        return name, "batch", request["batch"], request["row"], request["work"]
    return name, "spec", request["spec"]


def result_keys(name, result):
    """Exact associations available for a validated specification or receipt."""
    if result["spec"]:
        yield name, "spec", result["spec"]
    batch = result["batch"]
    if batch and batch.get("work"):
        yield name, "batch", batch["id"], batch["row"], batch["work"]


def progress(rows, job=None, *, on_gap=None):
    """Match returned work across independent streams, including late reuse.

    A match is an association, never a claim that a particular request
    launched a worker. With on_gap, report an unreadable submission or
    resolution by row and keep independent observations. Receipt checks
    remain strict.
    """
    jobs = {}
    submissions, admitted, stored = {}, {}, {}
    runner = []
    evidence = []
    sources = {"jobs/batch": "BatchSubmitted", "jobs/direct": "JobSubmitted"}
    matches = {}

    def entry(name):
        return jobs.setdefault(name, dict(job=name, requests=[], results=[]))

    for row in rows:
        source, kind, data = row["source"], row["kind"], row["data"]
        if row["version"] != 1:
            continue
        if source.startswith("runner-admission/") and kind == "JobAdmissionRefused":
            import admission_history
            try:
                name = data["job"]
                pin, expected = admission_history.observation(name, data)
                if (source != "runner-admission/" + name or row["key"] != pin or row["inputs"]
                        or row["id"] != identity(source, pin) or data != expected):
                    raise ValueError("admission refusal does not match its pins")
            except (ValueError, KeyError, TypeError):
                if on_gap is None:
                    raise
                on_gap(row)
                continue
            entry(name).setdefault("refusals", []).append(dict(event=row["id"], **expected))
        elif ((source.startswith("runner-attempts/") and kind in (
                "RunnerAttemptOpened", "RunnerAttemptSpecified", "RunnerAttemptFinished", "RunnerResultStaged"))
                or (source.startswith("collector/") and kind == "CollectedStageRecorded")):
            runner.append(row)
        elif source in sources and kind in (sources[source], "JobResolved"):
            try:
                if kind == sources[source]:
                    direct = source == "jobs/direct"
                    valid = _work(source, data) if direct else _strings(data, "batch")
                    if not valid or not _strings(data, "request", "attempt"):
                        raise ValueError("invalid job submission")
                    submissions[row["id"]] = row, _pins(data) if direct else []
                    continue
                name, item = _resolution(row, submissions)
            except ValueError:
                if on_gap is None:
                    raise
                on_gap(row)
                continue
            entry(name)["requests"].append(item)
        elif source.startswith("collector/") and kind in job_input_events.KINDS:
            evidence.append(row)
        elif source.startswith("collector/") and kind in ("JobAdmitted", "JobCollected", "ReceiptStored"):
            name = data["job"]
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
                if "retryRegistration" in data:
                    item["retryRegistration"] = data["retryRegistration"]
                for key in result_keys(name, item):
                    matches.setdefault(key, []).append(row["id"])

    if runner:
        import attempt_observer
        results = {("collector/" + name, r["event"]): r for name, group in jobs.items() for r in group["results"]}
        attempt_observer.project(runner, entry, results, on_gap)
    for name, group in jobs.items():
        for result in group["results"]:
            result["collectedAt"] = stored.get(result["event"])
        for request in group["requests"]:
            submission, _ = submissions[request["submission"]]
            key = request_key(name, request, batch_request=submission["source"] == "jobs/batch")
            request["results"] = matches.get(key, [])
    job_input_events.connect(jobs.values(), evidence)
    return [group for name, group in jobs.items() if job is None or job == name]
