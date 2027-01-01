#!/usr/bin/env python3
"""TEMPORARY. Delete this tool when jobs no longer unpack a repository of their own (itl).

Every proof job unpacks the whole repository, and its folder stays on the proof drive. This tool removes from the folders of
finished jobs the files that Git holds byte for byte. Logs, outputs, prepared inputs, whatever the job made or changed and
whatever a record of this repository names stay where they are.

  python3 jobs/job_copies_until_itl.py               check eligibility and estimate the space recoverable
  python3 jobs/job_copies_until_itl.py trim [N]      trim them all, or the N oldest. It can be stopped and started again
  python3 jobs/job_copies_until_itl.py restore JOB   recover the files trimmed from this job
  python3 jobs/repository_cleanup.py report [ATTEMPT]   inspect automatic cleanup and its additional admission checks

The runner already compared each file with the commit. Trim consults that inventory, samples the candidates and
reads files with a newer change time in the file or a parent directory. A durable note beside work records the plan.
Restore checks the Git bytes and stops on conflicts. Keep other programs out of the selected folders.
The journal excludes new leases, release and volume changes during a trim or restore.

A running or uncollected job stays whole. Manual trim needs a copy off this machine too: on GitHub, as the local
origin/develop ref says, or on the writer's line as the newest verified backup holds it. The estimate names the folders that
rely on the line. The archive must have verified the recorded originals. Outputs that were never created are exempt.
Only the separate automatic local-bundle mode can use a private, rehearsed copy on the proof volume.
"""
from __future__ import annotations

import collections
import contextlib
import functools
import hashlib
import itertools
import json
import os
import random
import re
import select
import stat
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/
sys.path[:0] = [str(ROOT / "jobs"), str(ROOT / "verification")]
import attempts
import capture
import pipeline
import repository_bundle
import storage
import storage_copy
import repository_source
from factory.base.refs import LINE

NOTE = storage_copy.NOTE
PUSHED = "refs/remotes/origin/develop"
WORKERS = 8   # mostly waiting for the disk, at the lowest priority
SPOT_CHECK = 50
READERS = 4   # for a whole folder: one took 107 to 125 s, four took 40 s (a busy drive, 24 December 2026)


def git(*args, **options) -> bytes:
    env = options.pop("env", os.environ)
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=ROOT, capture_output=True, check=True,
                          env={**env, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}, **options).stdout


@functools.lru_cache(maxsize=2)
def tree(commit: str) -> dict[str, tuple]:
    """A commit's regular files: whether each is executable, its digest and its length. Links are left to the folder."""
    return regular_files(git("ls-tree", "-rlz", commit))


def regular_files(listing):
    files = {}
    for row in listing.split(b"\0"):
        if row.startswith(b"100"):
            meta, _, path = row.partition(b"\t")
            mode, _, digest, size = meta.split()
            if not size.isdigit():
                raise storage.Held(f"missing or unreadable source blob {digest.decode()}")
            files[os.fsdecode(path)] = (mode == b"100755", digest.decode(), int(size))
    return files


def blocks(length: int) -> int:
    return -(-length // 4096) * 4096


def note_of(folder) -> dict:
    return storage_copy.read_note(folder)[0]


def write_note(path, note):
    if note["schema"] == repository_bundle.SCHEMA:
        note = {**note, "planSha256": repository_bundle.plan_digest(note)}
    attempts.write_durably(path, note)


def commits(*revs) -> set[str]:
    return set(git("rev-list", *revs).decode().split())


def unpushed() -> set[str]:
    """The commits on the writer's line that GitHub's develop lacks."""
    return commits(LINE, "^" + PUSHED) if git("for-each-ref", LINE) else set()


def relying(router) -> list[tuple[str, str]]:
    """The folders trimmed wholly or in part whose commit GitHub's develop lacks: the commit and the attempt. The writer can replace
    a part of its line and then keeps the old commits under refs of its own, so the line itself may not have them any more."""
    pushed, found = commits(PUSHED), []
    with router.reader() as db:
        rows = db.execute("SELECT id, rel FROM allocations WHERE kind='work' AND state='live' ORDER BY id").fetchall()
    for row in rows:
        with contextlib.suppress(OSError, ValueError):   # an unreadable note is a matter for `folders`
            note = note_of(router.root / row["rel"])
            if note.get("state") in ("trimming", "trimmed") and not note.get("localBundle") and note.get("source") not in pushed:
                found.append((note.get("source") or "no commit", row["id"]))
    return found


def folders(router, state_dir, *, target=None, automatic=False, backup_cache=None, local_bundle=False) -> tuple[list[dict], collections.Counter]:
    """The job folders that can be trimmed, oldest first, and how many stay whole for which reason."""
    with router.reader() as db:
        rows = db.execute("SELECT * FROM allocations WHERE kind='work' AND state='live' AND access='ordinary' "
                          "AND (? IS NULL OR id=?) ORDER BY id", (target, target)).fetchall()
        busy = {r[0] for r in db.execute("SELECT allocation FROM leases")}
        collected = {r[0] for r in db.execute("SELECT subject FROM events WHERE action='collection complete'")}
        lists = {r["key"][len("review/"):]: r for r in db.execute(
            "SELECT s.key, a.* FROM settings s JOIN allocations a ON a.id=s.value WHERE s.key LIKE 'review/%' AND a.state='live'")}
    found, stay = [], collections.Counter()
    for row in rows:
        folder = router.root / row["rel"]
        if row["rel"] != f"work/{row['owner']}/{row['id']}" or folder.resolve() != folder:
            stay["allocation path changed"] += 1
            continue
        try:
            note = note_of(folder)
            state = note.get("state")
        except (OSError, ValueError, AttributeError):
            stay["unreadable trim note"] += 1
            continue
        if state and state != "trimming":
            stay[state] += 1
            continue
        if note.get("localBundle") and not (automatic and local_bundle):
            stay["interrupted local-bundle trim needs that mode or restore"] += 1
            continue
        here = Path(state_dir) / attempts.FOLDER / row["owner"] / row["id"][len(row["owner"]) + 1:].replace(".", "-")
        try:
            record = json.loads((here / attempts.RECORD).read_text())
        except FileNotFoundError:
            stay["no record of the job"] += 1
            continue
        except (OSError, ValueError):
            stay["unreadable attempt"] += 1
            continue
        if row["id"] in busy or record.get("state") != "finished" or row["id"] not in collected or row["id"] not in lists:
            stay["not finished and collected"] += 1
            continue
        original = record.get("capture") or {}
        review = lists[row["id"]]
        if review["id"] in busy:
            stay["review in use"] += 1
            continue
        if (record.get("job") != row["owner"] or record.get("id") != row["id"]
                or not re.fullmatch("[0-9a-f]{40}", record.get("source") or "")
                or (record.get("storage") or {}).get("generation") != row["generation"]
                or review["kind"] != "scratch" or review["owner"] != row["owner"] or row["access"] != review["access"]
                or original.get("state") not in ("sealed", "recovered")
                or "logs" not in (original.get("occurrences") or {})
                or (record.get("status") != "passed" and "workdir" not in original["occurrences"])):
            stay["attempt or capture does not match the allocation"] += 1
            continue
        try:
            work_id = storage.identity(folder / "work")
        except (OSError, storage.Held):
            stay["work folder missing or replaced"] += 1
            continue
        found.append({"id": row["id"], "job": row["owner"], "folder": str(folder), "source": record["source"],
                      "router": router, "generation": row["generation"], "work": work_id, "number": record["number"],
                      "result": str(here / "result.json"),
                      "review": review["id"], "list": str(router.root / review["rel"] / "review.json"),
                      "finished": record["finishedAt"], "status": record["status"],
                      "originals": original.get("occurrences") or {}, "prior": note.get("schema"),
                      "localBundle": note.get("localBundle")})
    if not found:
        return found, stay
    pushed = commits(PUSHED)
    line = unpushed() if backup_cache is not None or not automatic else set()
    archive = pipeline.open_archive()
    if archive is None:
        return [], stay + collections.Counter({"the archive's journal can't be read": len(found)})
    with contextlib.closing(archive):
        states = archive.occurrence_states([oid for job in found for oid in job["originals"].values()])
        backup = repository_source.verified_backup(archive, backup_cache) if any(job["source"] in line for job in found) else None
    saved = commits(backup["line"]) & line if backup and backup["line"] in line else set()
    local = set()
    if automatic and local_bundle:
        sources = {j["source"] for j in found if j["source"] not in pushed or j["localBundle"]}
        if sources:
            listing = git("cat-file", "--batch-check=%(objectname) %(objecttype)", input=("\n".join(sources) + "\n").encode())
            local = {row.split()[0] for row in listing.decode().splitlines() if row.endswith(" commit")}
    ready = []
    for job in found:
        if pipeline.verified(states, job["originals"], job["job"], job["number"], never_captured=lambda: None):
            stay["originals not verified in the archive"] += 1
        elif automatic and any(states[oid]["attempt"] != job["number"] or states[oid]["kind"] != "job-" + part
                               for part, oid in job["originals"].items()):
            stay["original belongs to another attempt or kind"] += 1
        elif job["source"] in pushed and not job["localBundle"]:
            ready.append({**job, "published": True, "ref": PUSHED})
        elif automatic and local_bundle:
            if job["prior"] and not job["localBundle"]:
                stay["interrupted earlier trim needs its original mode or restore"] += 1
            elif job["source"] not in local:
                stay["source commit unavailable locally"] += 1
            else:
                ready.append({**job, "published": False, "ref": None})
        elif automatic and backup_cache is None:
            stay["source is not on local origin/develop"] += 1
        elif job["source"] in saved and (not automatic or backup["occurrence"]):
            ready.append({**job, "published": False, "ref": LINE, "dailyBackup": backup})
        elif job["source"] in line:
            stay["commit on the local writer line, but not in a verified backup yet"] += 1
        else:
            stay["commit not reachable from local origin/develop or the writer line"] += 1
    return ready, stay


def named(root=ROOT) -> dict[str, set]:
    """By attempt, the paths in its repository copy that a file of this repository names. A log's text does not count."""
    pattern = re.compile(rb"proof-data/work/[\w.@+-]+/([\w.@+-]+)/work/([^\s\"'`<>|,;:)\]}\\]+)")
    search = subprocess.run(["git", "grep", "-lzF", "proof-data/work/", "--", ".", ":!llm-dlc/traces"], cwd=root, capture_output=True)
    if search.returncode not in (0, 1) or search.stderr:
        raise ValueError("could not check which files the repository names")
    found = collections.defaultdict(set)
    for name in filter(None, search.stdout.split(b"\0")):
        for attempt, path in pattern.findall((Path(root) / os.fsdecode(name)).read_bytes()):
            found[attempt.decode()].add(os.fsdecode(path).rstrip("./"))
    return found


def check_lease(db, attempt):
    if db.execute("SELECT 1 FROM leases WHERE allocation=?", (attempt,)).fetchone():
        raise ValueError("work allocation now in use")


def checked_work(router, attempt, generation, work_id, review=None, *, restore_note=None):
    """The queue may have taken a lease or the allocation may have moved since the initial inventory."""
    with router.reader() as db:
        row = db.execute("SELECT * FROM allocations WHERE id=? AND kind='work' AND state='live'", (attempt,)).fetchone()
        if not row or row["generation"] != generation or row["rel"] != f"work/{row['owner']}/{attempt}":
            raise ValueError("work allocation changed")
        folder = router.live(row)
        router.check_inode(row, folder)
        work = folder / "work"
        if restore_note is not None:
            work_id = storage_copy.verify_export(db, router, row, folder, *restore_note)
        if storage.identity(work) != work_id or work_id[0] != row["dev"] or any(p.is_relative_to(work) for p in storage.mounts()):
            raise ValueError("work folder replaced or contains a mount")
        if review:
            scratch = router.get(db, review, row["access"])
            if scratch["state"] != "live" or scratch["rel"] != f"scratch/{row['owner']}/{review}":
                raise ValueError("review allocation changed")
            router.check_inode(scratch, router.live(scratch))
        check_lease(db, attempt)
    return work


@contextlib.contextmanager
def directory(work, subdir, *, create=False, mode=None):
    """Resolve each directory at the point of use. A link substituted since planning must never redirect a write."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(work, flags)
    try:
        for part in subdir.split("/") if subdir else ():
            if part in ("", ".", ".."):
                raise ValueError("invalid directory in commit")
            made = False
            if create:
                with contextlib.suppress(FileExistsError):
                    os.mkdir(part, 0o777 if mode is None else mode, dir_fd=fd)
                    made = True
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            if made and mode is not None:
                os.fchmod(fd, mode)
        yield fd
    finally:
        os.close(fd)


def plan(job: dict, keep: set = frozenset(), *, verify_all=False, modes=None) -> tuple[dict, list, list]:
    """What can go from a job's repository copy: the files, the folders that are then empty unless the job put something there, and
    which of the commit's files are not there any more."""
    work = checked_work(job["router"], job["id"], job["generation"], job["work"], job["review"])
    listed = json.loads(Path(job["list"]).read_text())
    result = json.loads(Path(job["result"]).read_text())
    review = result["storage"]["review"]
    if (listed["schema"] != "attempt-scratch-review/v1" or (listed["attempt"], listed["source"]) != (job["id"], job["source"])
            or (result["attempt"]["id"], result["sourceCommit"]) != (job["id"], job["source"])
            or review["allocation"] != job["review"] or review["members"] != len(listed["members"])):
        raise ValueError("the runner's list or result does not match the attempt")
    changed = {member["path"] for member in listed["members"]}
    ended = datetime.fromisoformat(result["finishedAt"]).timestamp()
    unpacked = int(git("show", "-s", "--format=%ct", job["source"])) * 10**9   # the time `git archive` gives every file
    root, files = os.lstat(work), tree(job["source"])
    real, held = {"": True}, set(keep)
    if verify_all:
        spec = (result.get("job") or {}).get("spec") or {}
        held.update((item["path"] if isinstance(item, dict) else item).rstrip("/") for item in spec.get("outputs", []))
        for item in spec.get("resultInputs", []):
            for layout in ("flat", "shards"):
                held.add(pipeline.layout.result_rel(item["job"], layout))
    # Moving a whole directory updates its ctime but leaves its children's timestamps alone.
    moved = {""} if root.st_ctime >= ended else set()

    def is_real(folder):   # a link in the place of a folder leads out of this job's folder: nothing below it is touched
        if folder not in real:
            above = folder.rpartition("/")[0]
            real[folder] = is_real(above)
            if real[folder]:
                try:
                    look = os.lstat(f"{work}/{folder}")
                    real[folder] = stat.S_ISDIR(look.st_mode) and look.st_dev == root.st_dev
                    if above in moved or look.st_ctime >= ended:
                        moved.add(folder)
                except FileNotFoundError:
                    real[folder] = False
            if above in held:
                held.add(folder)
        return real[folder]

    go, absent, read = {}, [], []
    for path, (executable, _, length) in files.items():
        above = path.rpartition("/")[0]
        try:
            look = os.lstat(f"{work}/{path}") if is_real(above) else None
        except FileNotFoundError:
            look = None
        if look is None:
            absent.append(path)
        elif (path not in changed and path not in held and above not in held and stat.S_ISREG(look.st_mode) and look.st_nlink == 1
              and look.st_size == length and bool(look.st_mode & 0o100) == executable and look.st_mtime_ns == unpacked):
            if modes is not None:
                # Remember the extraction permissions across a change of umask.
                # Keep atypical or individually chmod'ed files in the export.
                mode = stat.S_IMODE(look.st_mode)
                key = "executable" if executable else "file"
                if mode not in repository_bundle.MODES[key] or modes.setdefault(key, mode) != mode:
                    continue
            go[path] = look.st_ino, look.st_ctime_ns
            if verify_all or above in moved or look.st_ctime >= ended:
                read.append(path)

    def differ(paths):
        return [path for path in paths if capture._git_blob(work / path) != files[path][1]]
    with ThreadPoolExecutor(READERS if verify_all else 1) as pool:
        for path in itertools.chain.from_iterable(pool.map(differ, itertools.batched(read, 256))):
            del go[path]
    for path in (() if verify_all else random.sample(list(go), min(SPOT_CHECK, len(go)))):
        if capture._git_blob(Path(work, path)) != files[path][1]:
            raise ValueError(f"not what the runner's list says, nothing was removed: {path}")
    return go, sorted((f for f in real if f and real[f] and f not in held), key=lambda f: -f.count("/")), absent


exclusive = storage.directory_lock


def trim(job: dict, keep: set = frozenset(), *, authorize=None, bundle=None) -> dict:
    with job["router"].edit_export(job["id"], job["generation"], job["review"]) as folder:
        if folder != Path(job["folder"]):
            raise ValueError("work allocation changed")
        return trim_locked(job, keep, authorize, bundle)


def trim_locked(job, keep, authorize, bundle=None):
    """Remove from one job's folder what its commit holds. Its note is on disk before the first file goes."""
    began, note = time.monotonic(), Path(job["folder"]) / NOTE
    identity = {"schema": repository_bundle.SCHEMA if bundle else "repository-copy/v2", "attempt": job["id"], "source": job["source"],
                "generation": job["generation"], "work": job["work"]}
    if bundle:
        if not authorize or job["ref"] is not None:
            raise storage.Held("local bundle requires explicit automatic authorization")
        identity["localBundle"] = bundle
    before = note_of(job["folder"])
    if before and (before["state"] != "trimming" or any(before[k] != v for k, v in identity.items())):
        raise ValueError("existing trim record does not belong to this operation")
    saved = set(before["kept"]) if before else set()
    modes = dict(before.get("modes", {})) if bundle else None
    go, folders, absent = plan(job, keep | saved, verify_all=authorize is not None, modes=modes)
    files = tree(job["source"])
    # Record the small complement of the removal list. This also excludes edits, named files and links on restore.
    gone = set(go)
    if before:
        gone.update(set(absent) - saved)
    # A job may have emptied a directory on purpose. Only remove directories we emptied ourselves, including on retry.
    touched = {os.path.dirname(path) for path in gone}
    emptied = []
    for folder in folders:
        if folder in touched:
            if bundle:
                mode = stat.S_IMODE((note.parent / "work" / folder).lstat().st_mode)
                if mode not in repository_bundle.MODES["directory"] or modes.setdefault("directory", mode) != mode:
                    continue
            emptied.append(folder)
            touched.add(os.path.dirname(folder))
    text = {**identity, "state": "trimming",
            "why": "Git holds the removed files byte for byte. What the job made or changed is still here.",
            "restore": f"python3 jobs/job_copies_until_itl.py restore {job['job']}", "kept": sorted(files.keys() - gone)}
    if bundle:
        verified = repository_bundle.check(job["router"].root, job["source"], bundle)
        text["modes"] = modes
    if authorize:
        authorize(job)
    if not bundle:
        git("merge-base", "--is-ancestor", job["source"], job["ref"])
    if job.get("dailyBackup"):
        text["dailyBackup"] = job["dailyBackup"]
    work = checked_work(job["router"], job["id"], job["generation"], job["work"], job["review"])
    write_note(note, text)
    storage.sync_dir(note.parent)
    if bundle:
        repository_bundle.unchanged(job["router"].root, job["source"], verified)
    with job["router"].reader() as db:
        for batch in itertools.batched(go, 256):
            check_lease(db, job["id"])
            for parent, paths in itertools.groupby(batch, key=os.path.dirname):
                with directory(work, parent) as fd:
                    for path in paths:
                        name = os.path.basename(path)
                        current = os.stat(name, dir_fd=fd, follow_symlinks=False)
                        if (current.st_ino, current.st_ctime_ns) != go[path]:
                            raise ValueError(f"file changed since planning: {path}")
                        os.unlink(name, dir_fd=fd)
        for batch in itertools.batched(emptied, 256):
            check_lease(db, job["id"])
            for folder in batch:
                with directory(work, os.path.dirname(folder)) as fd, contextlib.suppress(OSError):
                    os.rmdir(os.path.basename(folder), dir_fd=fd)
    size = sum(blocks(files[path][2]) for path in gone)
    write_note(note, {**text, "state": "trimmed", "at": attempts.now(), "files": len(gone), "bytes": size})
    removed = go if authorize else gone
    return {"files": len(removed), "bytes": sum(blocks(files[path][2]) for path in removed), "seconds": time.monotonic() - began}


def restore_blob(stream, fd, path, entry, unpacked, permissions=None):
    executable, digest, length = entry
    if stream.readline() != f"{digest} blob {length}\n".encode():
        raise ValueError(f"Git could not restore {path}")
    # Follow capture._git_blob as we stream, avoiding a second read of the entire export.
    check = hashlib.sha1(b"blob %d\0" % length)
    mode = 0o775 if executable else 0o664
    # Until linkat publishes the file, even a hard stop leaves no name or extra link in the allocation.
    with os.fdopen(os.open(".", os.O_TMPFILE | os.O_WRONLY, mode, dir_fd=fd), "wb") as out:
        while length:
            data = stream.read(min(length, 1 << 20))
            if not data:
                raise ValueError(f"incomplete blob for {path}")
            check.update(data)
            out.write(data)
            length -= len(data)
        if stream.read(1) != b"\n" or check.hexdigest() != digest:
            raise ValueError(f"incorrect blob for {path}")
        out.flush()
        if permissions is not None:
            os.fchmod(out.fileno(), permissions)
        os.utime(out.fileno(), (unpacked, unpacked))
        os.link(f"/proc/self/fd/{out.fileno()}", os.path.basename(path), dst_dir_fd=fd, follow_symlinks=True)


def put_back(work, note, *, repo=None):
    """Read just the planned blobs. Link a complete, checked file into an empty spot. A retry checks prior results too."""
    source = note["source"]
    if not re.fullmatch("[0-9a-f]{40}", source):
        raise ValueError("invalid source in trim record")
    if repo is None:
        files = tree(source)
        unpacked = int(git("show", "-s", "--format=%ct", source))
    else:
        # Never share the checkout's tree cache or object search path.
        files = regular_files(repository_bundle.git(repo, "ls-tree", "-rlz", source))
        unpacked = int(repository_bundle.git(repo, "show", "-s", "--format=%ct", source))
    saved = set(note["kept"])
    modes = note.get("modes") if repo else None
    with tempfile.TemporaryFile(dir=repo) as requests:
        missing = []
        for path, (executable, digest, _) in files.items():
            if path in saved:
                continue
            permissions = modes["executable" if executable else "file"] if modes is not None else None
            target = work / path
            try:
                look = target.lstat()
            except FileNotFoundError:
                missing.append((path, permissions))
                requests.write(digest.encode() + b"\n")
                continue
            if (not stat.S_ISREG(look.st_mode) or bool(look.st_mode & 0o100) != executable or look.st_mtime_ns != unpacked * 10**9
                    or (permissions is not None and stat.S_IMODE(look.st_mode) != permissions)
                    or target.resolve() != target or capture._git_blob(target) != digest):
                raise ValueError(f"restore stopped at a different file: {path}")
        if not missing:
            return
        requests.seek(0)
        command = ["git", "--no-replace-objects", "cat-file", "--batch"]
        with subprocess.Popen(command, cwd=repo or ROOT, env=repository_bundle.environment() if repo else None,
                              stdin=requests, stdout=subprocess.PIPE) as git_files, git_files.stdout as stream:
            for parent, paths in itertools.groupby(missing, key=lambda row: os.path.dirname(row[0])):
                with directory(work, parent, create=True, mode=modes.get("directory") if modes else None) as fd:
                    for path, permissions in paths:
                        restore_blob(stream, fd, path, files[path], unpacked, permissions)
            if git_files.wait():
                raise ValueError("Git failed during restore")


def prepare_bundle(job, floor):
    source = job["source"]
    files = tree(source)
    unpacked = int(git("show", "-s", "--format=%ct", source))

    def exercise(repo, work):
        if (regular_files(repository_bundle.git(repo, "ls-tree", "-rlz", source)) != files
                or int(repository_bundle.git(repo, "show", "-s", "--format=%ct", source)) != unpacked):
            raise storage.Held("local recovery tree differs from the source")
        if work is not None:
            work.mkdir()
            trial = {"source": source, "kept": []}
            put_back(work, trial, repo=repo)
            for path, (executable, digest, length) in files.items():
                entry = work / path
                info = entry.lstat()
                if (not stat.S_ISREG(info.st_mode) or bool(info.st_mode & 0o100) != executable
                        or info.st_size != length or info.st_mtime_ns != unpacked * 10**9 or capture._git_blob(entry) != digest):
                    raise storage.Held("written bundle recovery differs from the source")

    return repository_bundle.prepare(ROOT, job["router"], source, files, floor, exercise, job["localBundle"])


def restore(router, name: str) -> int:
    """Put back what trim removed. Existing edits and a job's deletions stay as they are."""
    with router.reader() as db:
        rows = db.execute("SELECT * FROM allocations WHERE kind='work' AND state='live' AND (owner=? OR id=?)", (name, name)).fetchall()
    found, failed = False, False
    for row in rows:
        try:
            if row["access"] != storage.ORDINARY or not note_of(router.live(row)):
                continue
            with router.edit_export(row["id"], row["generation"]) as folder:
                note, digest = storage_copy.read_note(folder)
                if note.get("state") not in ("trimming", "trimmed"):
                    continue
                found = True
                work = checked_work(router, row["id"], row["generation"], None, restore_note=(note, digest))
                if note.get("schema") == repository_bundle.SCHEMA:
                    with repository_bundle.reader(router.root, note) as repo:
                        put_back(work, note, repo=repo)
                else:
                    put_back(work, note)
                # Without this the durable note can say "restored" while the new files are only in memory, and a crash empties them.
                subprocess.run(["sync", "-f", work], check=True)
                write_note(folder / NOTE, {**note, "state": "restored"})
                print(f"{work}: restored the repository files. `trim` leaves it whole from now on")
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
            print(f"restore incomplete for {row['id']}: {e}", file=sys.stderr)
            failed = True
    if not found and not failed:
        print(f"no trimmed folder of a job called {name}", file=sys.stderr)
    return int(failed or not found)


def check(ready: list[dict], stay: collections.Counter, trimmed: list[tuple[str, str]]) -> None:
    sources = [job["source"] for job in ready]
    trimmed = [one for one in trimmed if one[1] not in {job["id"] for job in ready}]   # an interrupted trim that can go on
    sample = collections.Counter(sources[::max(1, len(sources) // 6)])
    with ThreadPoolExecutor(4) as pool:
        sizes = pool.map(lambda commit: sum(blocks(length) for *_, length in tree.__wrapped__(commit).values()), sample)
        size = sum(count * length for count, length in zip(sample.values(), sizes)) / sample.total() * len(ready) if sample else 0
    print(f"{len(ready)} job folders can be trimmed" + (f", about {size / 1e9:.0f} GB: python3 jobs/job_copies_until_itl.py trim" if ready else ""))
    for reason, n in stay.most_common():
        print(f"{n:6} {reason}")
    local = [(job["source"], job["id"]) for job in ready if job["ref"] == LINE]
    for what, some in (("can be trimmed rely on the local writer line until the next push", local),
                       ("are trimmed rely on the local writer line or on commits that were replaced there", trimmed)):
        if some:
            print(f"{len(some)} that {what}. If this machine's Git objects are lost, only a backup has them:")
            for commit, attempt in some:
                print(f"       {commit[:12]} {attempt}")


def follow(main: int) -> None:
    """End a worker with the program that started it, however that ended. Stopping is safe at any point."""
    # A dead process can keep its /proc entry until its own parent collects it.
    try:
        parent = os.pidfd_open(main)
    except ProcessLookupError:
        os._exit(1)

    def watch():
        poll = select.poll()
        poll.register(parent, select.POLLIN)
        poll.poll()
        os._exit(1)
    threading.Thread(target=watch, daemon=True).start()


def trim_all(ready: list[dict]) -> int:
    if not ready:
        print("no eligible folders selected")
        return 0
    try:
        keep = named()
    except (OSError, ValueError) as e:
        print(f"nothing trimmed: {e}", file=sys.stderr)
        return 1
    began, done, files, size, failed = time.monotonic(), 0, 0, 0, 0
    with ProcessPoolExecutor(WORKERS, initializer=follow, initargs=(os.getpid(),)) as pool:
        runs = {pool.submit(trim, job, keep.get(job["id"], frozenset())): job for job in ready}
        try:
            for run in as_completed(runs):
                try:
                    result = run.result()
                    done, files, size = done + 1, files + result["files"], size + result["bytes"]
                except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
                    failed += 1
                    print(f"TRIM INCOMPLETE: {runs[run]['id']}: {e}", file=sys.stderr)
                if (done + failed) % 20 == 0:
                    print(f"{done + failed} of {len(ready)} folders, {size / 1e9:.0f} GB, {time.monotonic() - began:.0f} s", flush=True)
        except KeyboardInterrupt:
            pool.shutdown(cancel_futures=True)
            print("stopped. Start it again to go on", file=sys.stderr)
            return 130
    print(f"{done} folders trimmed: {files} files, {size / 1e9:.1f} GB, in {time.monotonic() - began:.0f} s" + (f". {failed} incomplete" if failed else ""))
    return int(bool(failed))


def main(args: list[str]) -> int:
    router = storage.configured()
    if router is None:
        print("this machine has no proof drive configured", file=sys.stderr)
        return 1
    restoring = args[:1] == ["restore"] and len(args) == 2
    if not restoring and (args[:1] not in ([], ["trim"]) or len(args) > 2 or not all(a.isdecimal() for a in args[1:])):
        print(__doc__)
        return 1
    if not args:
        check(*folders(router, pipeline.load_config()["runner"]["state_dir"]), relying(router))
        return 0
    if restoring:   # it holds this job's folder, and need not wait for a trim of others
        return restore(router, args[1])
    try:
        with exclusive(router.root / "work"):
            os.nice(10)
            subprocess.run(["ionice", "-c3", "-p", str(os.getpid())], check=False)
            ready, _ = folders(router, pipeline.load_config()["runner"]["state_dir"])
            return trim_all(ready[:int(args[1])] if len(args) == 2 else ready)
    except BlockingIOError:
        print("another trim is at work", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
