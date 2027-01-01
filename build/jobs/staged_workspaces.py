"""Keep track of possible staged results across changes of runner workspace.

The runner lock names the most recent workspace. The original roots file remains
readable by earlier versions. The index adds the last complete list of possible
jobs in each workspace, including the current one. Never turn a failed read into
an empty inventory. Only the owner of a result can collect it.
"""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile

ROOTS = "verification-staged.json"
INDEX = "verification-staged-index.json"
LOCK = "verification-runner.lock"
GUARD = "verification-staged.lock"
HISTORY = "verification-staged-retired.jsonl"


@contextmanager
def locked(store):
    """Serialize changes to the index, independently of the lifetime of the running process."""
    with (store / GUARD).open("a+b") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        yield


def write(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write((json.dumps(value, sort_keys=True) + "\n").encode())
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            tmp.unlink(missing_ok=True)


def read(path, default):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        if path.is_symlink():
            raise
        return default


def named(store):
    try:
        text = (store / LOCK).read_text().strip()
    except FileNotFoundError:
        return None
    if not text:
        return None
    match = re.fullmatch(r"pid (\d+), (/[^\n]+)", text)
    if not match or "\0" in text:
        raise ValueError(f"unreadable runner lock at {store / LOCK}")
    return int(match[1]), match[2]


def state_for(root):
    return str(Path(root) / "verification/.state")


def entries(store):
    """The union also covers an interruption between the two atomic replacements."""
    pointer = read(store / ROOTS, {"roots": []})
    book = read(store / INDEX, {})
    if (not isinstance(pointer, dict) or not isinstance(pointer.get("roots"), list)
            or not isinstance(book, dict)):
        raise ValueError("invalid staging index")
    for path in pointer["roots"]:
        if not isinstance(path, str) or not Path(path).is_absolute() or "\0" in path:
            raise ValueError("invalid workspace")
        book.setdefault(path, {"state": state_for(path), "jobs": None})
    for path, record in book.items():
        if (not Path(path).is_absolute() or "\0" in path or not isinstance(record, dict)
                or not isinstance(record.get("state"), str) or not Path(record["state"]).is_absolute()
                or "\0" in record["state"]):
            raise ValueError("invalid staging location")
        jobs = record.get("jobs")
        if jobs is not None and (not isinstance(jobs, list) or not all(isinstance(j, str) and j for j in jobs)):
            raise ValueError("invalid staged job list")
    return book


def with_last(store):
    """An older checkout may have run since the last index update, even with the same PID."""
    book = entries(store)
    last = named(store)
    if last:
        pid, root = last
        entry = book.setdefault(root, {"state": state_for(root)})
        if entry.get("lock") != [pid, (store / LOCK).stat().st_mtime_ns]:
            # Earlier runners do not reserve jobs. The lock identifies only the
            # last of them, so any of the saved inventories could be stale.
            for record in book.values():
                record["jobs"] = None
    return last, book


def scan(state, *, full=False, optional=False):
    """None for an unknown directory, None at a key for an unknown receipt."""
    results = {}
    try:
        folders = list((Path(state) / "results").iterdir())
    except FileNotFoundError:
        # A checkout which never had a runner need not have a local results directory.
        return {} if optional and not (Path(state) / "results").is_symlink() else None
    except OSError:
        return None
    for path in sorted(folders):
        try:
            data = json.loads((path / "result.json").read_bytes())
            if (not isinstance(data, dict) or data.get("id", path.name) != path.name
                    or data.get("status") not in ("passed", "failed", "timeout", "out-of-memory", "error", "cancelled")):
                raise ValueError("bad staged receipt")
            if full:
                results[path.name] = data
            elif data["status"] != "cancelled":
                results[path.name] = {k: data.get(k) for k in ("status", "summary", "finishedAt")}
        except (FileNotFoundError, NotADirectoryError):
            # A stray plain file cannot hold a result. Empty job directories
            # occur before staging and during collection.
            if (path / "result.json").is_symlink() or path.is_symlink():
                results[path.name] = None
        except (OSError, ValueError):
            results[path.name] = None
    return results


def publish(store, book, active):
    write(store / INDEX, book)
    roots = sorted(root for root in book if root != active)
    if roots:
        write(store / ROOTS, {"roots": roots})
    else:
        (store / ROOTS).unlink(missing_ok=True)


def handover(store, here, state, lock):
    """The lifetime lock is held. Preserve its old name until the way back is durable."""
    here = str(here)
    with locked(store):
        _, book = with_last(store)
        book[here] = {"state": str(state), "jobs": None}
        for root, entry in list(book.items()):
            found = scan(entry["state"])
            if found is not None:
                if not found and root != here:
                    del book[root]
                else:
                    entry["jobs"] = sorted(found)
        publish(store, book, here)
        lock.seek(0)
        lock.truncate(0)
        lock.write(f"pid {os.getpid()}, {here}\n")
        lock.flush()
        book[here]["lock"] = [os.getpid(), os.fstat(lock.fileno()).st_mtime_ns]
        write(store / INDEX, book)


def reserve(store, here, job):
    """Before work can start, make the next owner aware that this job may leave a result."""
    with locked(store):
        last, book = with_last(store)
        entry = book.get(str(here))
        if last != (os.getpid(), str(here)) or not entry or entry.get("jobs") is None:
            raise ValueError("no usable local staging inventory")
        if job not in entry["jobs"]:
            entry["jobs"].append(job)
            write(store / INDEX, book)


def inspect(store, here):
    """Supply the view and runner with the same finished results and outstanding uncertainty."""
    here = str(here)
    last, book = with_last(store)
    ready, uncertain, unknown = {}, {}, []
    for root, entry in book.items():
        if root == here:
            continue
        found = scan(entry["state"])
        if found is None:
            if entry.get("jobs") is None:
                unknown.append(root)
                continue
            found = dict.fromkeys(entry["jobs"])
        for job, row in found.items():
            if row is None:
                uncertain.setdefault(job, root)
            else:
                ready.setdefault(job, {**row, "root": root})
    return last, book, ready, uncertain, unknown


def holds(unreadable, specs):
    """Unknown work includes a predecessor which a possible passing replacement would close."""
    by_job = dict(unreadable.get("jobs", {}))
    unknown = unreadable.get("workspaces", [])
    if unknown:
        by_job.update(dict.fromkeys(specs, ", ".join(unknown)))
    for job, root in list(by_job.items()):
        while isinstance(earlier := specs.get(job, {}).get("supersedes"), str) and earlier and earlier not in by_job:
            by_job[earlier] = root
            job = earlier
    return by_job


def unresolved(observation, settled, local, here):
    """A directory may go away after the results we could still find there were collected."""
    missing = (observation or {}).get("unreadable", {})
    jobs = {job: root for job, root in missing.get("jobs", {}).items() if job not in settled}
    unknown = list(missing.get("workspaces", []))
    if local is None:
        unknown.append(str(here))
    else:
        jobs.update({job: str(here) for job, result in local.items() if result is None and job not in settled})
    return {"jobs": jobs, "workspaces": unknown} if unknown or jobs else {}


def locations(missing):
    return ", ".join(sorted({*missing["workspaces"], *missing["jobs"].values()}))


def retire(store, root, reason, at):
    """Drop one unreachable route by explicit operator decision. Never touch any result."""
    if not reason.strip() or not Path(root).is_absolute():
        raise ValueError("give the absolute workspace path and a reason")
    with locked(store):
        last, book = with_last(store)
        if root not in book:
            raise ValueError("no such retained staging workspace")
        found = scan(book[root]["state"])
        if found is not None and (not found or any(row is not None for row in found.values())):
            raise ValueError("the workspace can be read. Collect any readable results there first")
        # An earlier lock name is also a pointer. Clear it only if the named runner has left.
        with (store / LOCK).open("a+") as lock:
            retiring_last = last and last[1] == root
            if retiring_last:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise ValueError("the workspace still owns the runner lock") from None
            decision = {"root": root, "reason": reason, "at": at}
            with (store / HISTORY).open("a") as stream:
                stream.write(json.dumps(decision) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            del book[root]
            publish(store, book, None if retiring_last else last and last[1])
            if retiring_last:
                lock.truncate(0)
