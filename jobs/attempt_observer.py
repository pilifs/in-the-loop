"""Import selected local runner records. A recorded attempt does not establish that any step ran."""
import argparse
from contextlib import contextmanager, ExitStack
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
sys.path.insert(0, str(CHECKOUT / "jobs"))
import attempts
from job_events import spec_digest
from itl_events import Events, event, identity

# Historical receipts predate the current timestamp-and-slug producer.
# A selected ID must still be one safe directory name.
JOB = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}")
FOLDER = re.compile(r"([0-9]{3,9})-([a-f0-9]{6})")
MAX_RECORDS = 256
MAX_BYTES = 1 << 20


@contextmanager
def _directory(name, parent=None):
    fd = os.open(name, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def _read(base, name):
    # Follow neither the attempt's storage router nor a symlink to another record.
    with _directory(name, base) as folder:
        before = os.stat(attempts.RECORD, dir_fd=folder, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("expected a regular file")
        fd = os.open(attempts.RECORD, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=folder)
        with os.fdopen(fd, "rb") as stream:
            meta = os.fstat(fd)
            if not os.path.samestat(before, meta) or meta.st_size > MAX_BYTES:
                raise ValueError("invalid attempt file")
            raw = stream.read(MAX_BYTES + 1)
            if len(raw) != meta.st_size or os.fstat(fd).st_mtime_ns != meta.st_mtime_ns:
                raise ValueError("changed attempt file")
            return raw


def _object(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("duplicate attempt property")
    return obj


def _time(value):
    # attempts.now() always writes UTC at second resolution.
    if datetime.strptime(value, "%Y-%m-%dT%H:%M:%S%z").isoformat() != value or not value.endswith("+00:00"):
        raise ValueError("invalid attempt timestamp")
    return value


def _rows(job, name, raw):
    r = json.loads(raw, object_pairs_hook=_object)
    attempt = attempts.Attempt(name, r)  # Do not call state(), which probes the local PID.
    number, token = attempt.number, r["token"]
    if (r["schema"] != attempts.SCHEMA or attempt.job != job or type(number) is not int or number <= 0
            or not isinstance(token, str) or name != f"{number:03d}-{token}" or attempt.id != f"{job}.{number:03d}.{token}"
            or r["source"] is not None and not re.fullmatch("[0-9a-f]{40}", r["source"])):
        raise ValueError("attempt identity mismatch")
    previous = r["previous"]
    if previous is not None:
        match = re.fullmatch(re.escape(job) + r"\.([0-9]{3,9})\.[0-9a-f]{6}", previous)
        if not match or not 0 < int(match[1]) < number:
            raise ValueError("invalid predecessor")

    source, key = "runner-attempts/" + job, attempt.id
    base = dict(job=job, attempt=key)
    yield event(source, key, "RunnerAttemptOpened",
                dict(**base, number=number, previous=previous, sourceCommit=r["source"]), occurred=_time(r["startedAt"]))
    inputs = [identity(source, key)]
    if "spec" in r:
        if r["spec"]["id"] != job:
            raise ValueError("wrong job specification")
        yield event(source, key + "/spec", "RunnerAttemptSpecified",
                    dict(**base, spec=spec_digest(r["spec"])), inputs=inputs)
        inputs.append(identity(source, key + "/spec"))

    state, status = r["state"], r["status"]
    if state == "finished":
        if status not in ("passed", "failed", "error", "cancelled", "timeout", "out-of-memory") or "interruptedSeenAt" in r:
            raise ValueError("invalid completion")
        end = _time(r["finishedAt"])
    elif state in ("running", "interrupted") and status is None and r["finishedAt"] is None:
        end = _time(r["interruptedSeenAt"]) if state == "interrupted" else None
        if not end and "interruptedSeenAt" in r:
            raise ValueError("inconsistent interruption")
    else:
        raise ValueError("invalid runner state")
    if end:
        kind = "RunnerAttemptFinished" if state == "finished" else "RunnerAttemptInterrupted"
        yield event(source, key + "/end", kind, dict(**base, status=status), inputs=inputs, occurred=end)
        inputs.append(identity(source, key + "/end"))

    # Each replacement is a separate observation. Recovery can change capture
    # after completion. Sealed here is the runner's report, never archive verification.
    capture = r["capture"]["state"]
    if capture not in ("pending", "off", "failed", "sealed", "recovered"):
        raise ValueError("invalid capture")
    if "pipelineError" in r and not isinstance(r["pipelineError"], dict):
        raise ValueError("invalid pipeline error")
    data = dict(**base, recordSha256=hashlib.sha256(raw).hexdigest(), state=state,
                capture=capture, pipelineError="pipelineError" in r)
    if capture != "pending":
        data["captureAt"] = _time(r["capture"]["at"])
    if "runnerRoles" in r:
        roles = r["runnerRoles"]
        prep, interpretation = roles["preparation"]["state"], roles["interpretation"]["state"]
        if (roles["source"] != r["source"] or prep not in ("started", "completed", "stopped", "failed")
                or interpretation not in ("not reached", "started", "completed", "failed")):
            raise ValueError("invalid runner roles")
        data.update(preparation=prep, interpretation=interpretation)
    yield event(source, key + "/" + data["recordSha256"], "RunnerAttemptObserved", data, inputs=inputs)


def observe(state, jobs, history):
    """Read only the named jobs under STATE/attempts. Append at most one bounded group."""
    state = Path(state)
    if (not state.is_absolute() or ".." in state.parts or isinstance(jobs, (str, bytes))
            or not 1 <= len(jobs) <= 64 or not all(isinstance(job, str) and JOB.fullmatch(job) for job in jobs)
            or len(set(jobs)) != len(jobs)):
        raise ValueError("expected an absolute runner state and 1–64 distinct job IDs")
    rows, gaps, count = [], [], 0
    with ExitStack() as stack:
        parent = None
        for part in (*state.parts, attempts.FOLDER):
            parent = stack.enter_context(_directory(part, parent))
        for job in jobs:
            try:
                with _directory(job, parent) as base, os.scandir(base) as entries:
                    names = []
                    for entry in entries:
                        count += 1
                        if count > MAX_RECORDS:
                            raise ValueError("too many attempts selected")
                        if FOLDER.fullmatch(entry.name):
                            names.append(entry.name)
                        else:
                            gaps.append(dict(job=job, reason="unrecognized attempt folder"))
                    if not names:
                        gaps.append(dict(job=job, reason="no attempt records"))
                    for name in sorted(names, key=lambda n: (int(n.split("-")[0]), n)):
                        try:
                            batch = list(_rows(job, name, _read(base, name)))
                        except (OSError, ValueError, KeyError, TypeError, RecursionError):
                            gaps.append(dict(job=job, reason="invalid or unavailable attempt"))
                        else:
                            rows.extend(batch)
            except OSError:
                gaps.append(dict(job=job, reason="unavailable job directory"))
    # Import only. No launcher, attribution, dispatch or guesses about live processes.
    added = history.append(rows) if rows else []
    return dict(attempts=sum(r["kind"] == "RunnerAttemptOpened" for r in rows), added=len(added), gaps=gaps)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--state", type=Path, required=True, help="absolute runner state directory containing attempts/")
    parser.add_argument("--itl", type=Path, required=True, help="absolute ITL executable for the current checkout")
    parser.add_argument("--job", action="append", required=True, help="exact job ID, repeat to select more")
    args = parser.parse_args(argv)
    if not args.itl.is_absolute() or not args.itl.is_file() or not os.access(args.itl, os.X_OK):
        parser.error("expected an absolute ITL executable")
    try:
        result = observe(args.state, args.job, Events(Path.cwd(), args.itl, timeout=10))
    except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Attempt import unconfirmed ({type(error).__name__}). Check selection and journal.\n")
    print(json.dumps(result))
    return 1 if result["gaps"] else 0


def finished(attempt, history):
    """Use the same finish as a later scan. Pin the runner copy before collection changes it."""
    folder = attempt.folder
    rows = list(_rows(attempt.job, folder.name, (folder / attempts.RECORD).read_bytes()))
    finish, = (row for row in rows if row["kind"] == "RunnerAttemptFinished")
    raw = (folder / "result.json").read_bytes()
    result = json.loads(raw, object_pairs_hook=_object)
    if (result["id"] != attempt.job or result["attempt"]["id"] != attempt.id
            or result["status"] != finish["data"]["status"] or result["sourceCommit"] != rows[0]["data"]["sourceCommit"]
            or finish["data"]["attempt"] != attempt.id):
        raise ValueError("runner result and attempt disagree")
    source = finish["source"]
    rows.append(event(source, attempt.id + "/stage", "RunnerResultStaged",
                      dict(**finish["data"], stagedSha256=hashlib.sha256(raw).hexdigest()),
                      inputs=[identity(source, finish["key"])], occurred=finish["occurred"]))
    return history.append(rows)


def matches(finish, result):
    """A digest alone cannot move the claim to a different job, source or attempt."""
    return bool(finish.get("stagedSha256") and finish["stagedSha256"] == result.get("stagedSha256")
                and finish["attempt"] == result["attempt"].get("id")
                and finish["sourceCommit"] == result["sourceCommit"] and finish["status"] == result["status"]
                and finish["spec"] in (None, result["spec"]))


def project(rows, entry, results, on_gap):
    """A staged result proves no admission. Link to collector bytes only through an exact pin."""
    opened, specified, finished_by_id = {}, {}, {}
    for row in rows:
        source, kind, data, refs = row["source"], row["kind"], row["data"], row["inputs"]
        try:
            name, token = data["job"], data["attempt"]
            if (not JOB.fullmatch(name) or not re.fullmatch(re.escape(name) + r"\.[0-9]{3,9}\.[a-f0-9]{6}", token)
                    or row["id"] != identity(source, row["key"])):
                raise ValueError
            if kind == "CollectedStageRecorded":
                pin = row["key"].removesuffix("/stage")
                if (source != "collector/" + name or refs != [identity(source, pin)] or row["key"] != pin + "/stage"
                        or not re.fullmatch("[0-9a-f]{64}", data["stagedSha256"])):
                    raise ValueError
                result = results.get((source, refs[0]))
                if result:
                    if result["attempt"].get("id") != token:
                        raise ValueError
                    result["stagedSha256"] = data["stagedSha256"]
                continue
            if source != "runner-attempts/" + name:
                raise ValueError
            start = identity(source, token)
            if kind == "RunnerAttemptOpened" and row["key"] == token and not refs:
                opened[start] = data["sourceCommit"]
            elif kind == "RunnerAttemptSpecified" and row["key"] == token + "/spec" and refs == [start]:
                specified[start] = data["spec"]
            elif kind == "RunnerAttemptFinished" and row["key"] == token + "/end":
                expected = [start] + ([identity(source, token + "/spec")] if start in specified else [])
                if refs != expected or data["status"] not in ("passed", "failed", "error", "cancelled", "timeout", "out-of-memory"):
                    raise ValueError
                item = dict(event=row["id"], attempt=token, status=data["status"], finishedAt=row["occurred"],
                            sourceCommit=opened[start], spec=specified.get(start))
                finished_by_id[row["id"]] = item
                entry(name).setdefault("runnerFinishes", []).append(item)
            elif (kind == "RunnerResultStaged" and row["key"] == token + "/stage"
                  and refs == [identity(source, token + "/end")] and finished_by_id[refs[0]]["status"] == data["status"]
                  and re.fullmatch("[0-9a-f]{64}", data["stagedSha256"])):
                finished_by_id[refs[0]].update(stage=row["id"], stagedSha256=data["stagedSha256"])
            else:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            if on_gap is None:
                raise ValueError("invalid runner or collector observation") from None
            on_gap(row)
    for (source, ref), result in results.items():
        if "stagedSha256" in result:
            name = source.removeprefix("collector/")
            token = result["attempt"]["id"]
            finish = finished_by_id.get(identity("runner-attempts/" + name, token + "/end"))
            if finish and matches(finish, result):
                result["runnerFinish"] = finish["event"]
                finish.setdefault("receipts", []).append(ref)


if __name__ == "__main__":
    sys.exit(main())
