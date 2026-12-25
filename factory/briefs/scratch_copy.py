"""Copies of a run's scratch, because what an agent has only there is lost with the folder.

A run's scratch is the TMPDIR that its agent is given, a folder outside the checkout. The loop copies it at each compaction
and at the end of each turn, and `single_run.py stop --now` copies it before it interrupts. Every run has a Git store of its
own for that, in a private folder that the proof storage hands out and registers (jobs/storage.md). It stays until somebody
has reviewed and released it there. Each copy is compared with the run's last commit (scratch_newer.py).

**A copy can hold details of a possible security problem.** Its store has no remote, and logs, events and answers give
counts and never a file's name, only the folders that hold newer work. Build folders, compiled code, programs, repositories
and files over 20 MB are left out. The copy itself lists them with their sizes.

    python3 -m factory.briefs.scratch_copy RUN-DIRECTORY WHEN

makes a copy and waits a minute for it at most. `single_run.py scratch NAME` lists a run's copies and restores one.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid

from factory.base.problem import Problem
from factory.briefs import conductor, scratch_newer

if (jobs := str(Path(__file__).resolve().parents[2] / "jobs")) not in sys.path:
    sys.path.append(jobs)  # for the proof storage. A test's small checkout doesn't have it, so it's imported where it's used

LIMIT, GIVE_UP = 60, 900  # seconds that a run waits for a copy, and that a copy may take
LARGE, SPARE = 20 * 10**6, 30 * 10**9  # bytes of the largest file that is copied, and of what stays free on the volume
COMPILED = {".a", ".class", ".dll", ".dylib", ".jar", ".o", ".pyc", ".rlib", ".rmeta", ".so"}
APART = {".git": "repository", ".jj": "repository", "__pycache__": "compiled", "node-compile-cache": "compiled"}  # the last is the client's own
BUILD = {"CACHEDIR.TAG", ".fingerprint"}


# -- which files

def look(folder: Path) -> tuple[list[str], list[tuple[str, int, str]]]:
    """The files of FOLDER to copy, and what is left out: why, its bytes, and its path. Links are copied as links."""
    keep, left, todo = [], [], [""]
    while todo:
        inside = todo.pop()
        try:
            entries = sorted(os.scandir(folder / inside), key=lambda e: e.name)
        except OSError:
            left.append(("unreadable", 0, inside))
            continue
        if inside and BUILD & {e.name for e in entries}:
            left.append(("build folder", weight(folder / inside), inside))
            continue
        for e in entries:
            path = f"{inside}/{e.name}" if inside else e.name
            if not inside and e.name.startswith("feature-loop."):
                continue  # the loop's own
            try:
                if e.is_symlink():
                    keep.append(path)
                elif e.is_dir() and e.name not in APART:
                    todo.append(path)
                elif why := APART.get(e.name) or unwanted(e):
                    left.append((why, weight(Path(e.path)), path))
                else:
                    keep.append(path)
            except FileNotFoundError:
                pass  # gone meanwhile
    return keep, left


def unwanted(entry: os.DirEntry) -> str | None:
    if not entry.is_file():
        return "no file"
    now = entry.stat()
    if os.path.splitext(entry.name)[1] in COMPILED:
        return "compiled"
    if now.st_size > LARGE:
        return "over 20 MB"
    try:
        if now.st_mode & stat.S_IXUSR or now.st_size > 200_000:
            with open(entry.path, "rb") as file:
                return "program" if file.read(4) == b"\x7fELF" else None
        return None if os.access(entry.path, os.R_OK) else "unreadable"
    except PermissionError:
        return "unreadable"


def weight(path: Path) -> int:
    """The bytes of a file, or of all files in a folder."""
    if not path.is_dir():
        return path.lstat().st_size
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except FileNotFoundError:
                pass
    return total


# -- the store

class Store:
    """The Git store of one run. No setting of the user's and no attribute file inside a copy changes what it keeps."""

    def __init__(self, path: Path):
        self.path = path
        if not (path / "info/attributes").exists():
            subprocess.run(["git", "init", "--quiet", "--bare", "--template=", "--initial-branch=copies", path], env=self.env(), check=True)
            with (path / "config").open("a") as config:
                config.write("[core]\n\tlooseCompression = 1\n[gc]\n\tautoDetach = false\n[pack]\n\tthreads = 2\n\twindow = 0\n")
            (path / "info").mkdir(exist_ok=True)
            (path / "info/attributes").write_text("* -text !eol -ident !filter !working-tree-encoding\n")

    def env(self, **more) -> dict:
        return {"PATH": os.environ["PATH"], "HOME": str(self.path), "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull, **more}

    def git(self, *args, feed: bytes | None = None, work: Path | None = None, index: str = "index", borrow: str | None = None) -> bytes:
        """BORROW: a repository whose contents this one call can read too."""
        env = self.env(GIT_DIR=str(self.path), GIT_INDEX_FILE=str(self.path / index), **({"GIT_WORK_TREE": str(work)} if work else {}),
                       **({"GIT_ALTERNATE_OBJECT_DIRECTORIES": f"{borrow}/objects"} if borrow else {}))
        r = subprocess.run(["git", *args], input=feed, env=env, cwd=work or self.path, capture_output=True)
        if r.returncode:
            # Its words can name a file.
            (self.path / "error.txt").write_bytes(r.stderr)
            raise GitError(f"`git {args[0]}` failed, see error.txt in the store", r.stderr)
        return r.stdout

    def latest(self) -> str | None:
        return self.git("for-each-ref", "--format=%(objectname)", "refs/heads/copies").decode().strip() or None

    def copies(self) -> list[dict]:
        """The newest first."""
        if not self.latest():
            return []
        rows = self.git("log", "--format=%H%x09%cI%x09%s", "copies").decode().splitlines()
        return [dict(zip(("copy", "at", "when"), row.split("\t"), strict=True)) for row in rows]

    def add(self, folder: Path, keep: list[str], left: list[tuple[str, int, str]], when: str) -> dict:
        """One more copy of FOLDER, which holds the files KEEP and lists what is LEFT out."""
        (self.path / "index.lock").unlink(missing_ok=True)  # of a copy that was killed: only one runs at a time
        now, held = {os.fsencode(path) for path in keep}, set(filter(None, self.git("ls-files", "-z").split(b"\0")))
        for _ in range(20):
            if gone := held - now:
                self.git("update-index", "--force-remove", "-z", "--stdin", feed=lines(gone), work=folder)
                held -= gone
            try:
                self.git("update-index", "--add", "--remove", "--replace", "-z", "--stdin", feed=lines(now), work=folder)
                break
            except GitError as e:  # one file that shrinks while it is read would end the copy of all
                path = e.said.partition(b"Unable to process path ")[2].strip()
                if path not in now:
                    raise
                now.remove(path)
                left = [*left, ("changed while it was read", 0, os.fsdecode(path))]
        else:
            raise Problem("too many files changed while they were read")
        listed = b"".join(f"{size}\t{why}\t{path!r}\n".encode() for why, size, path in sorted(left, key=lambda row: (-row[1], row[2])))
        blob = self.git("hash-object", "-w", "--stdin", feed=listed).decode().strip()
        tree = self.git("mktree", feed=f"100644 blob {blob}\tleft-out.tsv\n040000 tree {self.git('write-tree').decode().strip()}\tscratch\n".encode())
        before, tree = self.latest(), tree.decode().strip()
        same = before and self.git("rev-parse", f"{before}^{{tree}}").decode().strip() == tree
        copy = before if same else self.git("-c", "user.name=itl", "-c", "user.email=itl@localhost", "commit-tree", tree,
                                            *(["-p", before] if before else []), "-m", when).decode().strip()
        changed = len(now) if not before else self.git("diff-tree", "-r", "-z", "--name-only", f"{before}:scratch", f"{copy}:scratch").count(b"\0")
        if not same:
            self.git("update-ref", "refs/heads/copies", copy)
            with contextlib.suppress(GitError):  # packing only saves space
                self.git("gc", "--auto", "--quiet")
        return {"copy": copy, "files": len(now), "changed": changed, "leftOut": len(left), "leftOutBytes": sum(size for _, size, _ in left)}


class GitError(Problem):
    def __init__(self, text: str, said: bytes):
        super().__init__(text)
        self.said = said


def lines(paths) -> bytes:
    return b"".join(path + b"\0" for path in sorted(paths))


# -- a run's copies

def folder_of(run) -> Path:
    """The TMPDIR of the run's agent. Codex and Antigravity get one for each session (agent_client.child_env)."""
    from factory.clients import agent_client
    data = run.read()
    return agent_client.tmp_of(data.get("session") if data.get("client") in ("codex", "agy") else run.name)


def has_storage(root: Path) -> bool:
    """Whether the checkout that owns the run has the proof storage. A made-up one has none, and never reaches the real one."""
    return (root / "jobs/storage.py").is_file()


def store_of(run, make: bool = False) -> Store | None:
    """The run's store, as the register has it. MAKE: allocate one if there is none, or none any more."""
    import storage
    volume, kept = storage.configured(), run.read(strict=True).get("scratch")  # else each copy would allocate another store
    try:
        if volume and kept:
            with volume.reader() as db:
                row = db.execute("SELECT * FROM allocations WHERE id=? AND state='live'", (kept["id"],)).fetchone()
            if row:
                return Store(volume.live(row))
        if not make or not volume:
            return None
        made = volume.allocate("scratch", run.loop, "copies of the run's scratch (single_run.py scratch NAME)", run.name)
    except storage.Held as e:
        raise Problem(f"the proof storage: {e}") from None
    run.update(scratch={"id": made["id"], "generation": made["generation"]})
    return Store(Path(made["path"]))


def copy(run, when: str) -> dict | None:
    """Copy the run's scratch as it is now. None if there is nothing to copy, or no volume to copy it to."""
    folder = folder_of(run)
    with (run.dir / "scratch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # two copies never overlap
        keep, left = look(folder) if folder.is_dir() else ([], [])
        if not keep and not left or not (store := store_of(run, make=True)):
            return None
        if shutil.disk_usage(store.path).free < SPARE:
            raise Problem("less than 30 GB are free on its volume")
        done = store.add(folder, keep, left, when)
        try:
            return {**done, **scratch_newer.compare(store, folder, run.folder)}
        except Exception as e:  # the copy stands
            return {**done, "notCompared": type(e).__name__}


def restore(run, target: Path, copy: str | None = None) -> dict:
    """Put a copy, the latest one unless named, into the empty folder TARGET. Never inside a checkout, where it could be
    committed. The beginning of a name is enough if only one copy has it."""
    import storage
    target = target.absolute()
    try:
        storage.check_folder(target)
    except storage.Held as e:
        raise Problem(f"{target}: {e}".replace("storage ", "")) from None
    store = store_of(run)  # once, because the run can get another store meanwhile
    had = [row["copy"] for row in store.copies()] if store else []
    found = had[:1] if copy is None else [name for name in had if copy and name.startswith(copy)]
    if len(found) != 1:
        raise Problem((f"{len(found)} copies of the run {run.name} begin like that" if found else f"the run {run.name} has no such copy of its scratch")
                      + f". `single_run.py scratch {run.name}` lists them with their whole names")
    copy, = found
    index, before = f"restore-{uuid.uuid4().hex}", os.umask(0o077)
    try:
        target.mkdir(parents=True, exist_ok=True)
        if any(target.iterdir()):
            raise Problem(f"{target} is not empty")
        store.git("read-tree", copy, index=index)
        store.git("checkout-index", "--all", index=index, work=target)
        files = store.git("ls-files", "-z", index=index).count(b"\0") - 1
    finally:
        os.umask(before)
        (store.path / index).unlink(missing_ok=True)
    return {"restored": copy, "to": str(target / "scratch"), "files": files, "leftOut": str(target / "left-out.tsv")}


def copies(run) -> list[dict]:
    """The run's copies, the newest first."""
    store = store_of(run)
    return store.copies() if store else []


# -- for the loop, the watcher and the queue

def last(directory: Path, which=lambda event: True) -> dict:
    """The run's last event of a copy, made or failed."""
    return next((e for e in reversed(conductor.read_events(directory)) if e.get("type") == "scratch-copy" and which(e)), {})


def told(event: dict) -> str:
    """An event of a copy in a line for a log."""
    if event.get("failed"):
        return f"the scratch is not copied ({event['when']}): {event['failed']}"
    return (f"scratch copied ({event['when']}): {event['files']} files, {event['changed']} changed since the copy before, {event['leftOut']} left out"
            + (f". It could not be compared with the last commit ({event['notCompared']})" if event.get("notCompared") else ""))


def now(directory: Path, when: str) -> str | None:
    """Copy the scratch of the run with this DIRECTORY, and wait a minute for it at most. It goes on by itself after that.
    The answer is a line for the caller's log, None if there was nothing to copy. This never raises: the caller goes on to
    interrupt the run or to ask about it, whatever became of the copy."""
    directory = Path(directory).resolve()
    if len(directory.parents) < 3 or not has_storage(directory.parents[2]):
        return None
    try:
        before = last(directory).get("n")
        with (directory / "scratch-copy.log").open("a") as log:  # a copy that goes on would hold the caller's own output open
            status = subprocess.Popen([sys.executable, "-B", "-m", "factory.briefs.scratch_copy", "--work", str(directory), when],
                                      cwd=Path(__file__).resolve().parents[2], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                      start_new_session=True).wait(LIMIT)
        event = last(directory)
        if event.get("n") != before and event["when"] == when:  # and not that of another copy
            return told(event)
        if status == 0:
            return None
        why = f"its process ended with status {status}"  # killed, say, before it could tell
    except subprocess.TimeoutExpired:
        why = f"it takes over {LIMIT} s and goes on in the background"
    except Exception as e:
        why = reason(e)
    with contextlib.suppress(Exception):
        failed(directory, when, why)
    return told({"when": when, "failed": why})


def failed(directory: Path, when: str, why: str) -> None:
    conductor.append_event(directory, type="scratch-copy", when=when, failed=why)


def reason(error: BaseException) -> str:
    """An ERROR in words that name no file. Only the text of a Problem is passed on."""
    return str(error) if isinstance(error, Problem) else f"{type(error).__name__}: {getattr(error, 'strerror', None) or 'unexpected'}"


def newer(directory: Path, checkout: Path | None = None) -> list[dict]:
    """The newer work that the last copy found (scratch_newer.py). None once the run has committed again in CHECKOUT: only
    the next copy tells what is left of it."""
    event = last(directory, compared)
    commit = scratch_newer.last_commit(checkout) if event.get("newer") else None
    return [] if commit and commit["commit"] != event["since"] else event.get("newer", [])


def compared(event: dict) -> bool:
    return "since" in event


def handover(run) -> str | None:
    """What to know of an ended run's scratch when its work is taken as it was committed. The copy is a fresh one: a loop that
    was killed made none of its last turn, and somebody may have committed by hand since. It blocks nothing, so no error
    leaves here. The text also holds once the work has landed."""
    now(run.dir, "the handover")
    try:
        event, rows = last(run.dir), newer(run.dir, run.folder)
        said = [told(event) + "."] if event.get("failed") or event.get("notCompared") else []
        if rows:
            said += [scratch_newer.words(rows, time.time()), f"`single_run.py scratch {run.name} --restore FOLDER --copy "
                     f"{last(run.dir, compared)['copy'][:12]}` gives it to you"]
    except Exception as e:
        said = [f"its scratch could not be looked at ({reason(e)})"]
    return f"{run.name}: {' '.join(said)}" if said else None


def work(directory: Path, when: str) -> int:
    began = time.monotonic()

    def gave_up(*_):
        raise Problem(f"it gave up after {GIVE_UP // 60} minutes")
    signal.signal(signal.SIGALRM, gave_up)
    signal.alarm(GIVE_UP)
    os.nice(10)
    try:
        from factory.briefs import run_record
        done = copy(run_record.Run(directory.parents[2], directory.name.removeprefix("single-")), when)
    except (Exception, SystemExit) as e:
        failed(directory, when, reason(e))
        return 1
    if done:
        conductor.append_event(directory, type="scratch-copy", when=when, seconds=round(time.monotonic() - began, 1), **done)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Copy the scratch of a run, for its loop.")
    p.add_argument("--work", action="store_true", help=argparse.SUPPRESS)  # the copy itself, in a process of its own
    p.add_argument("directory", type=Path)
    p.add_argument("when")
    args = p.parse_args(argv)
    if args.work:
        return work(args.directory, args.when)
    if line := now(args.directory, args.when):
        print(time.strftime("[%F %T]"), line, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
