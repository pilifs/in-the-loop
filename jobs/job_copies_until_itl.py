#!/usr/bin/env python3
"""TEMPORARY. Delete this tool when jobs no longer unpack a repository of their own (itl).

Every proof job unpacks the whole repository, and its folder stays on the proof drive. This tool removes from the folders of
finished jobs the files that Git holds byte for byte. Logs, outputs, prepared inputs, whatever the job made or changed and
whatever a record of this repository names stay where they are.

  python3 jobs/job_copies_until_itl.py               check: reads the records only, says how many folders can be trimmed
  python3 jobs/job_copies_until_itl.py trim [N]      trim them all, or the N oldest. It can be stopped and started again
  python3 jobs/job_copies_until_itl.py restore JOB   put a job's repository back as it was

It reads no file contents beyond a spot check: when a job ended, the runner compared every file with the commit and listed what
differs. One look at each file says whether it still is the one that was unpacked: a file that the job wrote again stays, even
with the same content. A trimmed folder has a note beside its `work` folder and is never looked at again. The lock that new jobs
wait for is not taken.

A folder stays whole while its job runs, waits for collection or has originals that the archive has not verified, and when its
commit is not on GitHub's develop.
"""
from __future__ import annotations

import collections
import contextlib
import fcntl
import functools
import json
import os
import random
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "jobs"), str(ROOT / "verification")]
import attempts
import capture
import pipeline
import storage

NOTE = "repository-copy.json"
WORKERS = 8   # mostly waiting for the disk, at the lowest priority
SPOT_CHECK = 50


def git(*args, **options) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True, **options).stdout


@functools.lru_cache(maxsize=2)
def tree(commit: str) -> dict[str, tuple]:
    """A commit's regular files: whether each is executable, its digest and its length. Links are left to the folder."""
    rows = [row.partition(b"\t") for row in git("ls-tree", "-r", "-z", commit).split(b"\0") if row.startswith(b"100")]
    files = [(os.fsdecode(path), *meta.split()) for meta, _, path in rows]
    asked = b"\n".join({digest for *_, digest in files})
    sizes = dict(line.split() for line in git("cat-file", "--batch-check=%(objectname) %(objectsize)", input=asked).splitlines())
    return {path: (mode == b"100755", digest.decode(), int(sizes[digest])) for path, mode, _, digest in files}


def blocks(length: int) -> int:
    return -(-length // 4096) * 4096


def note_of(folder) -> dict:
    try:
        return json.loads((Path(folder) / NOTE).read_text())
    except FileNotFoundError:
        return {}


def folders(router, state_dir) -> tuple[list[dict], collections.Counter]:
    """The job folders that can be trimmed, oldest first, and how many stay whole for which reason."""
    with router.reader() as db:
        rows = db.execute("SELECT id, owner, rel FROM allocations WHERE kind='work' AND state='live' ORDER BY id").fetchall()
        busy = {r[0] for r in db.execute("SELECT allocation FROM leases")}
        collected = {r[0] for r in db.execute("SELECT subject FROM events WHERE action='collection complete'")}
        lists = {r[0][len("review/"):]: r[1] for r in db.execute(
            "SELECT s.key, a.rel FROM settings s JOIN allocations a ON a.id=s.value WHERE s.key LIKE 'review/%' AND a.state='live'")}
    found, stay = [], collections.Counter()
    for row in rows:
        folder = router.root / row["rel"]
        if state := note_of(folder).get("state"):
            if state != "trimming":
                stay[state] += 1
                continue
        here = Path(state_dir) / attempts.FOLDER / row["owner"] / row["id"][len(row["owner"]) + 1:].replace(".", "-")
        try:
            record = json.loads((here / attempts.RECORD).read_text())
        except FileNotFoundError:
            stay["no record of the job"] += 1
            continue
        if row["id"] in busy or record.get("state") != "finished" or row["id"] not in collected or row["id"] not in lists:
            stay["not finished and collected"] += 1
            continue
        found.append({"id": row["id"], "job": row["owner"], "folder": str(folder), "source": record["source"],
                      "result": str(here / "result.json"),
                      "list": str(router.root / lists[row["id"]] / "review.json"),
                      "originals": (record.get("capture") or {}).get("occurrences") or {}})
    if not found:
        return found, stay
    pushed = set(git("rev-list", "origin/develop").decode().split())
    archive = pipeline.open_archive()
    if archive is None:
        return [], stay + collections.Counter({"the archive's journal can't be read": len(found)})
    with contextlib.closing(archive):
        states = archive.occurrence_states([oid for job in found for oid in job["originals"].values()])
    ready = []
    for job in found:
        have = {name: (states.get(oid) or {}).get("state") for name, oid in job["originals"].items()}
        if not have or any(s != "remote_verified" and (name, s) != ("outputs", "missing_input") for name, s in have.items()):
            stay["originals not verified in the archive"] += 1
        elif job["source"] not in pushed:
            stay["commit not on GitHub's develop"] += 1
        else:
            ready.append(job)
    return ready, stay


def named(root=ROOT) -> dict[str, set]:
    """By attempt, the paths in its repository copy that a file of this repository names. A log's text does not count."""
    pattern = re.compile(rb"proof-data/work/[\w.@+-]+/([\w.@+-]+)/work/([^\s\"'`<>|,;:)\]}\\]+)")
    listed = subprocess.run(["git", "grep", "-lzF", "proof-data/work/", "--", ".", ":!llm-dlc/traces"], cwd=root, capture_output=True)
    if listed.returncode > 1:   # 1 means that no file names one
        raise RuntimeError("which paths the records name is not known: " + os.fsdecode(listed.stderr).strip())
    found = collections.defaultdict(set)
    for name in filter(None, listed.stdout.split(b"\0")):
        for attempt, path in pattern.findall((Path(root) / os.fsdecode(name)).read_bytes()):
            found[attempt.decode()].add(os.fsdecode(path).rstrip("./"))
    return found


def plan(job: dict, keep: set = frozenset()) -> tuple[list, list, list]:
    """What can go from a job's repository copy: the files, the folders that are then empty unless the job put something there, and
    which of the commit's files are not there any more."""
    work = job["folder"] + "/work"
    listed = json.loads(Path(job["list"]).read_text())
    if (listed["attempt"], listed["source"]) != (job["id"], job["source"]):
        raise ValueError("the runner's list of changed files is of another attempt")
    changed = {member["path"] for member in listed["members"]}
    ended = datetime.fromisoformat(json.loads(Path(job["result"]).read_text())["finishedAt"]).timestamp()
    unpacked = int(git("show", "-s", "--format=%ct", job["source"])) * 10**9   # the time `git archive` gives every file
    device, files = os.lstat(work).st_dev, tree(job["source"])
    real, held = {"": True}, set(keep)

    def is_real(folder):   # a link in the place of a folder leads out of this job's folder: nothing below it is touched
        if folder not in real:
            above = folder.rpartition("/")[0]
            real[folder] = is_real(above)
            if real[folder]:
                try:
                    look = os.lstat(f"{work}/{folder}")
                    real[folder] = stat.S_ISDIR(look.st_mode) and look.st_dev == device
                except FileNotFoundError:
                    real[folder] = False
            if above in held:
                held.add(folder)
        return real[folder]

    go, absent = [], []
    for path, (executable, digest, length) in files.items():
        above = path.rpartition("/")[0]
        try:
            look = os.lstat(f"{work}/{path}") if is_real(above) else None
        except FileNotFoundError:
            look = None
        if look is None:
            absent.append(path)
        elif (path not in changed and path not in held and above not in held and stat.S_ISREG(look.st_mode) and look.st_nlink == 1
              and look.st_size == length and bool(look.st_mode & 0o100) == executable and look.st_mtime_ns == unpacked
              and (look.st_ctime < ended or capture._git_blob(Path(work, path)) == digest)):
            go.append(path)
    for path in random.sample(go, min(SPOT_CHECK, len(go))):
        if capture._git_blob(Path(work, path)) != files[path][1]:
            raise ValueError(f"not what the runner's list says, nothing was removed: {path}")
    return go, sorted((f for f in real if f and real[f] and f not in held), key=lambda f: -f.count("/")), absent


def trim(job: dict, keep: set = frozenset()) -> dict:
    """Remove from one job's folder what its commit holds. Its note is on disk before the first file goes."""
    began, work, note = time.monotonic(), job["folder"] + "/work", Path(job["folder"]) / NOTE
    go, emptied, absent = plan(job, keep)
    before = note_of(job["folder"]).get("absent")   # a run that was stopped had already removed some
    gone = go + sorted(set(absent) - set(before)) if before is not None else go
    text = {"schema": "repository-copy/v1", "attempt": job["id"], "source": job["source"], "state": "trimming",
            "why": "Git holds the removed files byte for byte. What the job made or changed is still here.",
            "restore": f"python3 jobs/job_copies_until_itl.py restore {job['job']}", "absent": absent if before is None else before}
    attempts.write_durably(note, text)
    for path in go:
        os.unlink(f"{work}/{path}")
    for folder in emptied:
        with contextlib.suppress(OSError):   # it still holds something
            os.rmdir(f"{work}/{folder}")
    files = tree(job["source"])
    size = sum(blocks(files[path][2]) for path in gone)
    attempts.write_durably(note, {**text, "state": "trimmed", "at": attempts.now(), "files": len(gone), "bytes": size})
    return {"files": len(gone), "bytes": size, "seconds": time.monotonic() - began}


def restore(router, name: str) -> int:
    """Put back what `trim` removed. What is in the folder stays as it is, and what the job had deleted stays deleted."""
    with router.reader() as db:
        rows = db.execute("SELECT id, rel FROM allocations WHERE kind='work' AND state='live' AND (owner=? OR id=?)", (name, name)).fetchall()
    found = [(router.root / r["rel"], note) for r in rows if (note := note_of(router.root / r["rel"])).get("state") in ("trimming", "trimmed")]
    if not found:
        print(f"no trimmed folder of a job called {name}", file=sys.stderr)
        return 1
    wrong = 0
    for folder, note in found:
        with tempfile.NamedTemporaryFile("w", errors="surrogateescape") as left_out:
            left_out.write("".join(path + "\n" for path in note["absent"]))
            left_out.flush()
            archive = subprocess.Popen(["git", "archive", "--format=tar", note["source"]], cwd=ROOT, stdout=subprocess.PIPE)
            subprocess.run(["tar", "-x", "--skip-old-files", "--anchored", "--no-wildcards", "-X", left_out.name, "-C", str(folder / "work")],
                           stdin=archive.stdout, check=True)
            archive.stdout.close()
            if archive.wait():
                raise RuntimeError(f"git archive {note['source']} failed")
        absent = set(note["absent"])
        lost = [path for path in tree(note["source"]) if path not in absent and not os.path.lexists(folder / "work" / path)]
        wrong += len(lost)
        attempts.write_durably(folder / NOTE, {**note, "state": "trimming" if lost else "restored"})
        print(f"{folder}/work: " + (f"{len(lost)} files are still missing" if lost else "as it was. `trim` leaves it whole from now on"))
    return int(bool(wrong))


def check(ready: list[dict], stay: collections.Counter) -> None:
    sources = [job["source"] for job in ready]
    sample = sources[::max(1, len(sources) // 6)]
    with ThreadPoolExecutor(len(sample) or 1) as pool:
        sizes = list(pool.map(lambda commit: sum(blocks(length) for *_, length in tree.__wrapped__(commit).values()), sample))
    size = sum(sizes) / len(sizes) * len(ready) if sizes else 0
    print(f"{len(ready)} job folders can be trimmed" + (f", about {size / 1e9:.0f} GB: python3 jobs/job_copies_until_itl.py trim" if ready else ""))
    for reason, n in stay.most_common():
        print(f"{n:6} {reason}")


def follow(main: int) -> None:
    """End a worker with the program that started it, however that ended. Stopping is safe at any point."""
    def watch():
        while os.path.exists(f"/proc/{main}"):
            time.sleep(1)
        os._exit(1)
    threading.Thread(target=watch, daemon=True).start()


def trim_all(ready: list[dict]) -> int:
    began, done, files, size, failed, keep = time.monotonic(), 0, 0, 0, 0, named()
    with ProcessPoolExecutor(WORKERS, initializer=follow, initargs=(os.getpid(),)) as pool:
        runs = {pool.submit(trim, job, keep.get(job["id"], frozenset())): job for job in ready}
        try:
            for run in as_completed(runs):
                try:
                    result = run.result()
                    done, files, size = done + 1, files + result["files"], size + result["bytes"]
                except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
                    failed += 1
                    print(f"LEFT AS IT IS: {runs[run]['id']}: {e}", file=sys.stderr)
                if (done + failed) % 20 == 0:
                    print(f"{done + failed} of {len(ready)} folders, {size / 1e9:.0f} GB, {time.monotonic() - began:.0f} s", flush=True)
        except KeyboardInterrupt:
            pool.shutdown(cancel_futures=True)
            print("stopped. Start it again to go on", file=sys.stderr)
            return 130
    print(f"{done} folders trimmed: {files} files, {size / 1e9:.1f} GB, in {time.monotonic() - began:.0f} s" + (f". {failed} left as they are" if failed else ""))
    return int(bool(failed))


def main(args: list[str]) -> int:
    router = storage.configured()
    if router is None:
        print("this machine has no proof drive configured", file=sys.stderr)
        return 1
    if args[:1] == ["restore"] and len(args) == 2:
        return restore(router, args[1])
    if args[:1] not in ([], ["trim"]) or len(args) > 2 or not all(a.isdigit() for a in args[1:]):
        print(__doc__)
        return 1
    if not args:
        check(*folders(router, pipeline.load_config()["runner"]["state_dir"]))
        return 0
    lock = os.open(router.root / "work", os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another trim is at work", file=sys.stderr)
        return 1
    os.nice(10)
    subprocess.run(["ionice", "-c3", "-p", str(os.getpid())], check=False)
    ready, _ = folders(router, pipeline.load_config()["runner"]["state_dir"])
    return trim_all(ready[:int(args[1])] if len(args) == 2 else ready)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
