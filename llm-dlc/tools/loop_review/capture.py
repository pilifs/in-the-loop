"""Pin a cohort and project only the fields needed by the decision reader."""
import re

from brief_lifecycle import _date as date
from viewer_snapshot import job_history
from viewer_snapshot.snapshot_inventory import Audit
from . import ROOT, digest, encode, lineage, native, projection, rules
from .engine import PURPOSES, number
from .files import HISTORY
from .pinned import LocalTree
from .lineage import JOB_ID
from .turn_protocol import identity


def _seconds(value):
    if type(value) is bool:
        raise ValueError("boolean duration")
    value = rules.parse_seconds(value)
    if not number(value):
        raise ValueError("invalid duration")
    return value


def _time(value):
    if value is not None and not number(value):
        raise ValueError("invalid time observation")
    return value


def _identifier(value, pattern):
    if value is not None and not (isinstance(value, str) and re.fullmatch(pattern, value)):
        raise ValueError("invalid identifier")
    return value


def _observations(job, receipt):
    estimate = _time(receipt["estimate"]["durationSeconds"])
    resources = job.get("resources", {})
    if "duration" in resources and _seconds(resources["duration"]) != estimate:
        raise ValueError("estimate differs from request")
    steps = []
    previous = 0
    for step in receipt["steps"]:
        index = step["index"]
        if type(index) is not int or index < 0:
            raise ValueError("invalid step position")
        if index == 0 or step["status"] == "skipped":
            continue  # runner preparation or no worker call
        if not previous < index <= len(job["steps"]):
            raise ValueError("ambiguous step")
        previous = index
        spec = job["steps"][index - 1]
        if spec["run"] != step["run"]:
            raise ValueError("step request differs")
        row = dict(index=index, timeout=_time(step.get("timeoutSeconds")), wall=_time(step.get("wallSeconds")),
                   explicit=_seconds(spec["timeout"]) if spec.get("timeout") else None)
        if "timeoutJournal" in step:
            trace = step["timeoutJournal"]
            # Never carry arbitrary strings or extra fields from a worker diagnostic.
            if (trace["schema"] != rules.JOURNAL or type(trace["truncated"]) is not bool
                    or not isinstance(trace["samples"], list) or len(trace["samples"]) > 512):
                raise ValueError("unknown timeout journal")
            observed = dict(row, journal=trace, stoppedFor=step["stoppedFor"],
                            overranTimeout=step["overranTimeout"])
            row.update(rules.recording(observed))
            if trace["truncated"]:
                # The private capture retains the reported outcome separately
                # even though this journal cannot establish it.
                _time(trace["lastPoll"])
                row.update(stoppedFor=step["stoppedFor"], overranTimeout=step["overranTimeout"])
        if "stallPreview" in step:
            preview = step["stallPreview"]
            config = receipt["runner"]["stallPreview"]
            if (type(config.get("polls", False)) is not bool or ("polls" in preview) != config.get("polls", False)
                    or preview["schema"] != "stall-preview/v1" or "timeout" in resources
                    or (job.get("purpose") or "legacy") not in config["purposes"]
                    or not all(number(config[k]) and config[k] > 0 for k in ("multiplier", "floor"))):
                raise ValueError("unexpected stall preview")
            ceiling = receipt["runner"]["maxTimeoutSeconds"]
            expected = rules.job_limit(estimate, {}, ceiling, multiplier=config["multiplier"], floor=config["floor"])
            if preview["timeoutSeconds"] != expected:
                raise ValueError("preview differs from observer settings")
            row["preview"] = rules.preview(row, dict(preview, timeout=preview["timeoutSeconds"]),
                                           ceiling, receipt["runner"]["stallWindowSeconds"])
        steps.append(row)
    runner = receipt.get("runner") or {}
    rules.check_recordings((s, runner.get("maxTimeoutSeconds"), runner.get("stallWindowSeconds")) for s in steps)
    return dict(estimate=estimate, timeout=_time(receipt["limits"]["timeoutSeconds"]),
                explicit=_seconds(resources["timeout"]) if "timeout" in resources else None,
                steps=steps)


def project(job, receipt, runs, sources):
    submitted = job.get("submitted") or {}
    run = _identifier(submitted.get("run"), r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}")
    purpose = job.get("purpose") or "legacy"
    if purpose not in PURPOSES:
        raise ValueError("unsupported job purpose")
    row = dict(id=job["id"], purpose=purpose, run=run,
               lineage=runs.get(run), sources=sources)
    if turn := job_history.submission_turn(job):
        row["submissionTurn"] = turn
        # The wrapper observes the client's thread. Its logical --session
        # and the audit reader's job-session digest have different meanings.
        if submitted.get("session"):
            row["submissionThreadSha256"] = identity("thread", submitted["session"])
    if not receipt:
        return dict(row, gap="missing receipt")
    runner = receipt.get("runner") or {}
    code = runner.get("code") or {}
    attempt = receipt.get("attempt") or {}
    queue = (receipt.get("timing") or {}).get("queue") or {}
    # Hash the full recorded request context in place. No scripts, paths to private
    # inputs, machine names, environment, diagnostic prose or session bodies.
    context = {k: receipt.get(k) for k in ("sourceCommit", "runner", "runnerRoles", "environment",
                                           "attempt", "readiness", "limits", "startedAt")}
    context["spec"] = receipt["job"]["sha256"]
    if receipt["status"] not in projection.STATUSES:
        raise ValueError("unknown worker status")
    row.update(status=receipt["status"], sourceCommit=_identifier(receipt.get("sourceCommit"), "[0-9a-f]{40}"),
               attempt=_identifier(attempt.get("id"), r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,200}"),
               contextSha256=digest(encode(context)), specSha256=context["spec"],
               runnerDigest=_identifier(code.get("digest"), "[0-9a-f]{64}"),
               runnerCommit=_identifier(code.get("commit"), "[0-9a-f]{40}"),
               ceiling=_time(runner.get("maxTimeoutSeconds")), stall=_time(runner.get("stallWindowSeconds")),
               wall=_time(receipt.get("wallSeconds")), ratio=_time((receipt.get("usage") or {}).get("durationOfEstimate")),
               warning=any(s.startswith("took ") and "× the estimate" in s for s in receipt["attention"])
               if isinstance(receipt.get("attention"), list) else None,
               startedAt=date(receipt.get("startedAt")), finishedAt=date(receipt.get("finishedAt")),
               collectedAt=date((receipt.get("collected") or {}).get("at")),
               **{k: date(queue.get(k)) for k in ("writtenAt", "announcedAt", "seenAt", "admittedAt")})
    row.update(_observations(job, receipt))
    return row


def capture(git, *, observe=None, audit=None, project_batch=None):
    """Project optional evidence while the reconciled source batch is still available."""
    # A stale engine is a reader failure, never a gap in every job with
    # a recorded clock. Check it outside the per-job validation boundary.
    native.library()
    runs, audit, rows = lineage.by_run(git), audit or Audit(), []
    for batch, refs in job_history.reconciled(git, audit):
        start = len(rows)
        for key, (job, receipt) in batch.items():
            if observe:
                observe(job, receipt)
            sources = [dict(path=s["locator"], sha256=s["sha256"]) for ref in refs[key]
                       if not (s := audit.inputs[ref])["format"].startswith("assembly-")]
            try:
                rows.append(project(job, receipt, runs, sources))
            except (KeyError, TypeError, IndexError, AttributeError, ValueError, OverflowError):
                rows.append(dict(id=key, sources=sources, gap="invalid time evidence", invalid=True))
        if project_batch:
            project_batch(batch, refs, rows[start:])
    for key, reason in audit.details["jobs"]["conflicts"].items():
        rows.append(dict(id=key, gap=reason, invalid=True, sources=[]))
    if not rows:
        raise ValueError("no factory jobs in the selected tree")
    if any(not JOB_ID.fullmatch(row["id"]) for row in rows):
        raise ValueError("unsupported job identifier in cohort")
    return dict(schema=HISTORY, revision=git.sha, jobs=sorted(rows, key=lambda row: row["id"]),
                sourceGaps=len(audit.gaps["job"]))


def tree(revision=None):
    if revision is None:
        from records import head
        revision = head(ROOT)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./~-]*", revision):
        raise ValueError("expected a commit or branch")
    return LocalTree(ROOT, revision)


def at(revision=None):
    return capture(tree(revision))
